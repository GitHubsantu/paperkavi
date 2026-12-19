import io
import os
import secrets
from collections.abc import Iterator

import pytest
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.engine import connect
from app.db.models import Attempt, Line, Printer, PrintJob
from app.printing import native, queue
from app.printing.artifact import Manifest, directory
from app.services import orders, shop, storage
from app.services.shop import Problem


@pytest.fixture
def queued(migrated: Settings) -> Iterator[Engine]:
    engine = connect(migrated)
    prefs = shop.Preferences(
        name="Test", mono=125, colour=750, enable_mono=True, opens="00:00", closes="23:59"
    )
    with Session(engine) as db, db.begin():
        shop.configure(db, migrated, prefs, shop.PASSWORD.hash(secrets.token_urlsafe()))
        holder = shop.digest(shop.create_login(db, True))
    pdf = io.BytesIO()
    writer = PdfWriter()
    for _ in range(5):
        writer.add_blank_page(width=595, height=842)
    writer.write(pdf)
    pdf.seek(0)
    storage.store(engine, migrated, holder, True, [(pdf, ".pdf")])
    with Session(engine) as db, db.begin():
        key = orders.draft(db, holder)[0].id
        quote, lines = orders.quote(
            db,
            holder,
            True,
            {
                "copies_" + key: "2",
                "service_" + key: "mono",
                "range_" + key: "1-5",
                "nup_" + key: "2",
                "duplex_" + key: "long",
            },
        )
        assert quote.total == 750 and lines[0].sheets == 4
        order, _ = orders.submit(db, holder, True, quote.id, "cash")
        db.flush()
        with pytest.raises(Problem):
            queue.enqueue(db, order.id, lines[0].id, "fake")
        orders.action(db, order.id, "approve")
        orders.action(db, order.id, "confirm-payment")
        queue.enqueue(db, order.id, lines[0].id, "fake")
        with pytest.raises(Problem):
            queue.enqueue(db, order.id, lines[0].id, "fake")
    yield engine
    engine.dispose()


def test_simulation(queued: Engine, migrated: Settings) -> None:
    assert queue.run_one(queued, migrated)
    assert not queue.run_one(queued, migrated)
    with Session(queued) as db:
        job = db.scalars(select(PrintJob)).one()
        assert job.state == "simulated"
        result = Manifest.model_validate_json(job.manifest)
        assert len(result.hashes) == 3 and result.copies == 2
        with Image.open(directory(migrated, result.key) / "0.png") as image:
            assert image.mode == "L" and image.size == (1240, 1754)
        assert db.scalars(select(Attempt)).one().reference.startswith("fake-")
        with pytest.raises(Problem):
            queue.control(db, job.id, "retry")


def test_crash(queued: Engine, migrated: Settings) -> None:
    work = queue.claim(queued)
    assert work and not queue.claim(queued)
    with Session(queued) as db, db.begin():
        db.scalars(select(PrintJob)).one().lease = 0
    queued.dispose()
    second = queue.claim(queued)
    assert second and work.attempt != second.attempt
    assert not queue.transition(queued, work, "preparing", "dispatching")
    assert queue.transition(queued, second, "preparing", "dispatching")
    with Session(queued) as db, db.begin():
        db.scalars(select(PrintJob)).one().lease = 0
    queued.dispose()
    assert not queue.claim(queued)
    with Session(queued) as db:
        assert db.scalars(select(PrintJob)).one().state == "uncertain"
        assert set(db.scalars(select(Attempt.result))) == {"interrupted", "uncertain"}


def test_uncertain_and_tampering(queued: Engine, migrated: Settings) -> None:
    def lost(work: queue.Work, manifest: Manifest) -> str:
        raise TimeoutError

    assert queue.run_one(queued, migrated, lost)
    assert not queue.run_one(queued, migrated)
    with Session(queued) as db, db.begin():
        job = db.scalars(select(PrintJob)).one()
        assert job.state == "uncertain"
        key = Manifest.model_validate_json(job.manifest).key
        (directory(migrated, key) / "0.png").write_bytes(b"changed")
        queue.control(db, job.id, "retry")
    assert queue.run_one(queued, migrated)
    with Session(queued) as db:
        assert db.scalars(select(PrintJob)).one().state == "failed"


def test_controls(queued: Engine) -> None:
    with Session(queued) as db, db.begin():
        line = db.scalars(select(Line)).one()
        job = db.scalars(select(PrintJob)).one()
        assert not queue.supports(Printer(a4=True, available=True, duplex=False), line)
        queue.control(db, job.id, "priority")
        assert job.priority == 1
        queue.control(db, job.id, "cancel")
        with pytest.raises(Problem):
            queue.control(db, job.id, "ready")
    assert not queue.claim(queued)


@pytest.mark.skipif(
    os.name != "nt" or not native.AGENT.exists(), reason="Requires built Windows agent"
)
def test_agent(migrated: Settings) -> None:
    assert native.exchange(migrated, {"action": "ping"}) == {"ok": True}
    with pytest.raises((OSError, RuntimeError)):
        native.exchange(migrated, {"action": "ping", "secret": "invalid"})
    with pytest.raises((OSError, RuntimeError)):
        native.exchange(migrated, {"action": "submit"})
