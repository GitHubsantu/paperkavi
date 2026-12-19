import secrets
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import Attempt, Line, Order, Printer, PrintJob, Revision
from app.printing.artifact import Manifest, prepare, verify
from app.services.shop import Problem, audit, now


def supports(printer: Printer, line: Line) -> bool:
    return (
        printer.available
        and printer.a4
        and (printer.colour or line.service == "mono")
        and (printer.duplex or line.duplex == "single")
    )


def enqueue(db: Session, key: str, line_id: int, printer_id: str) -> None:
    order = db.get(Order, key)
    line = db.get(Line, line_id)
    printer = db.get(Printer, printer_id)
    if not order or not line or line.quote_id != order.quote_id or not printer:
        raise Problem()
    if not order.approved or not order.confirmed:
        raise Problem("Approve the order and verify payment first.", 409)
    if not supports(printer, line):
        raise Problem("The printer cannot handle these settings.", 409)
    if db.scalar(select(PrintJob).where(PrintJob.line_id == line.id)):
        raise Problem("This item already has a print job.", 409)
    job_id = secrets.token_hex(16)
    db.add(
        PrintJob(id=job_id, line_id=line_id, printer_id=printer_id, state="queued", created=now())
    )
    audit(db, "queued", job_id)


def control(db: Session, job_id: str, task: str, printer_id: str = "") -> str:
    job = db.get(PrintJob, job_id)
    if not job:
        raise Problem()
    line = db.get(Line, job.line_id)
    assert line
    order = db.scalar(select(Order).where(Order.quote_id == line.quote_id))
    assert order
    if task == "retry" and not order.confirmed:
        raise Problem("Unpaid or refunded order.", 409)
    if task == "cancel" and job.state in {"queued", "failed"}:
        job.state = "cancelled"
    elif task == "priority" and job.state == "queued":
        job.priority = 1 - job.priority
    elif task == "retry" and job.state in {"failed", "cancelled", "uncertain"} and job.attempts < 3:
        job.state = "queued"
    elif task == "ready" and job.state in {"dispatched", "uncertain"} and job.printer_id != "fake":
        job.state = "ready"
    elif task == "reassign" and job.state in {"queued", "failed"}:
        device = db.get(Printer, printer_id)
        if not device or not supports(device, line):
            raise Problem("Incompatible printer.", 409)
        job.printer_id = printer_id
    else:
        raise Problem("This action is unavailable for the current job state.", 409)
    audit(db, task, job_id)
    return order.id


@dataclass(frozen=True)
class Work:
    attempt: str
    job: str
    line: Line
    revision: Revision
    printer: Printer
    saved: str


def recover(db: Session) -> None:
    for job in db.scalars(
        select(PrintJob).where(
            PrintJob.state.in_(["preparing", "dispatching"]), PrintJob.lease <= now()
        )
    ):
        attempt = db.scalar(
            select(Attempt).where(Attempt.job_id == job.id, Attempt.number == job.attempts)
        )
        assert attempt
        if job.state == "dispatching":
            job.state = attempt.result = "uncertain"
        else:
            attempt.result = "interrupted"
            job.state = "queued" if job.attempts < 3 else "failed"
        job.lease = 0


def claim(engine: Engine, native: bool = False) -> Work | None:
    with Session(engine.execution_options(write=True), expire_on_commit=False) as db, db.begin():
        from app.db.models import Shop

        recover(db)
        current = db.get(Shop, 1)
        if not current or current.paused:
            return None
        if db.scalar(select(PrintJob.id).where(PrintJob.state.in_(["preparing", "dispatching"]))):
            return None
        job = db.scalar(
            select(PrintJob)
            .where(
                PrintJob.state == "queued",
                PrintJob.printer_id != "fake" if native else PrintJob.printer_id == "fake",
            )
            .order_by(PrintJob.priority.desc(), PrintJob.created, PrintJob.id)
            .limit(1)
        )
        if not job:
            return None
        line = db.get(Line, job.line_id)
        printer = db.get(Printer, job.printer_id)
        assert line and printer
        from app.services.orders import output

        revision = db.get(Revision, output(db, line))
        assert revision
        if not supports(printer, line):
            job.state = "failed"
            return None
        job.state = "preparing"
        job.attempts += 1
        job.lease = now() + 180
        key = secrets.token_hex(16)
        db.add(
            Attempt(id=key, job_id=job.id, started=now(), number=job.attempts, result="preparing")
        )
        return Work(key, job.id, line, revision, printer, job.manifest)


def transition(
    engine: Engine, work: Work, expected: str, state: str, manifest: str = "", reference: str = ""
) -> bool:
    with Session(engine.execution_options(write=True)) as db, db.begin():
        job = db.get(PrintJob, work.job)
        attempt = db.get(Attempt, work.attempt)
        if (
            not job
            or not attempt
            or job.state != expected
            or attempt.number != job.attempts
            or job.lease <= now()
        ):
            return False
        job.state = attempt.result = state
        job.lease = now() + 300 if state == "dispatching" else 0
        attempt.reference = reference
        if manifest:
            job.manifest = manifest
        return True


def simulate(work: Work, manifest: Manifest) -> str:
    if work.printer.id != "fake":
        raise ValueError("Simulation only")
    return "fake-" + work.attempt


def run_one(
    engine: Engine,
    settings: Settings,
    send: Callable[[Work, Manifest], str] = simulate,
    *,
    native: bool = False,
) -> bool:
    work = claim(engine, native)
    if not work:
        return False
    try:
        artifact = (
            Manifest.model_validate_json(work.saved)
            if work.saved
            else prepare(settings, work.attempt, work.line, work.revision)
        )
        verify(settings, artifact)
    except Exception:
        transition(engine, work, "preparing", "failed")
        return True
    if not transition(engine, work, "preparing", "dispatching", artifact.model_dump_json()):
        return True
    # A timeout or process death after this commit can mean paper already moved.
    try:
        reference = send(work, artifact)
    except Exception:
        transition(engine, work, "dispatching", "uncertain")
        return True
    transition(
        engine, work, "dispatching", "dispatched" if native else "simulated", reference=reference
    )
    return True
