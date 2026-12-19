import json
from collections.abc import AsyncIterator, Callable
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, Response
from pydantic import ValidationError
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.config import Settings
from app.db.models import Attempt, Line, Login, Order, Printer, PrintJob, Quote, Revision, Shop
from app.payments.routes import context as payment_context
from app.portal import fields, go
from app.printing import queue
from app.services import orders, shop, storage
from app.services.conversion import OFFICE
from app.services.shop import Problem


def prefs(data: dict[str, str]) -> shop.Preferences:
    try:
        return shop.Preferences.model_validate(data)
    except ValidationError as exc:
        raise Problem(
            "Check your shop name, daily hours and rates. Enable at least one service.", 422
        ) from exc


def mount_admin(
    app: FastAPI,
    engine: Engine,
    settings: Settings,
    view: Callable[..., Response],
    holder: Callable[[Request], str],
    set_cookie: Callable[[Response, str], Response],
    posted: Callable[[Request], AsyncIterator[FormData]],
) -> None:
    import secrets

    from app.operations import mount_operations

    mount_operations(app, engine, view, holder, posted)
    write = engine.execution_options(write=True)
    Form = Annotated[FormData, Depends(posted)]

    @app.get("/login")
    @app.get("/setup")
    def access(request: Request) -> Response:
        with Session(engine) as db:
            setup = db.get(Shop, 1) is None
            if setup != (request.url.path == "/setup") or shop.valid(db, holder(request), True):
                return go("/")
            if setup:
                shop.issue_code(settings)
            secret = secrets.token_urlsafe(32)
            return set_cookie(
                view(
                    request,
                    "settings" if setup else "login",
                    secret=secret,
                    setup=setup,
                    rates={},
                    shop=None,
                    folder=settings.data_dir,
                ),
                secret,
            )

    @app.post("/setup")
    def setup(request: Request, form: Form) -> Response:
        data = fields(form)
        with Session(engine) as db:
            if db.get(Shop, 1):
                raise Problem()
        hashed = shop.setup_password(settings, data.pop("code", ""), data.pop("password", ""))
        with Session(write) as db, db.begin():
            shop.configure(db, settings, prefs(data), hashed)
            session = shop.create_login(db, True)
        shop.code_path(settings).unlink(missing_ok=True)
        return set_cookie(go("/admin"), session)

    @app.post("/login")
    def login(request: Request, form: Form) -> Response:
        with Session(engine) as db:
            data = fields(form)
            staff_id = shop.authenticate(
                db,
                data.get("password", ""),
                data.get("username", "owner").strip().lower() or "owner",
            )
        with Session(write) as db, db.begin():
            db.info["staff_id"] = staff_id
            session = shop.create_login(db, True, staff_id)
            shop.audit(db, "login", "staff" if staff_id else "owner")
        return set_cookie(go("/admin"), session)

    @app.post("/logout")
    def logout(request: Request, form: Form) -> Response:
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), True, "read")
            login = db.get(Login, holder(request))
            assert login
            login.expires = 0
            shop.audit(db, "logout", "staff" if login.staff_id else "owner")
        response = go("/login")
        response.delete_cookie("pk_owner")
        return response

    @app.get("/admin/settings")
    def settings_form(request: Request) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), True, "settings")
            return view(
                request, "settings", shop=db.get(Shop, 1), setup=False, rates=shop.rates(db, True)
            )

    @app.post("/admin/settings")
    def save(request: Request, form: Form) -> Response:
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), True, "settings")
            shop.configure(db, settings, prefs(fields(form)))
        return go("/admin")

    @app.get("/admin")
    def dashboard(request: Request, page: int = 1, pickup: str = "") -> Response:
        if not 1 <= page <= 1000000:
            raise Problem()
        with Session(engine) as db:
            shop.require(db, holder(request), True, "read")
            pickup = pickup.strip().upper()
            if pickup and (not pickup.isalnum() or len(pickup) > 10):
                raise Problem("Check your pickup code.", 422)
            rows = db.execute(
                select(Order, Quote)
                .where(Order.pickup.startswith(pickup))
                .join(Quote)
                .order_by(Order.placed.desc(), Order.id)
                .offset(25 * (page - 1))
                .limit(26)
            ).all()
            current = db.get(Shop, 1)
            return view(
                request,
                "dashboard",
                shop=current,
                opened=shop.is_open(current),
                pickup=pickup,
                rows=rows[:25],
                page=page,
                more=len(rows) > 25,
            )

    @app.get("/admin/printers")
    def printers(request: Request) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), True)
            jobs = db.execute(
                select(PrintJob, Order)
                .join(Line, Line.id == PrintJob.line_id)
                .join(Order, Order.quote_id == Line.quote_id)
                .order_by(PrintJob.created.desc())
                .limit(100)
            ).all()
            return view(
                request,
                "printers",
                shop=db.get(Shop, 1),
                printers=list(db.scalars(select(Printer))),
                jobs=jobs,
            )

    @app.post("/admin/queue/{key}/{line_id}")
    def enqueue(request: Request, key: str, line_id: int, form: Form) -> Response:
        data = fields(form)
        if data.get("confirm") != "yes":
            raise Problem("Confirm the printer selection.", 422)
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), True)
            queue.enqueue(db, key, line_id, data.get("printer", ""))
        return go("/admin/orders/" + key)

    @app.post("/admin/jobs/{key}/{task}")
    def control(request: Request, key: str, task: str, form: Form) -> Response:
        data = fields(form)
        if data.get("confirm") != "yes":
            raise Problem("Confirm the job action.", 422)
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), True)
            order_id = queue.control(db, key, task, data.get("printer", ""))
        return go("/admin/orders/" + order_id)

    @app.get("/admin/orders/{key}")
    def detail(request: Request, key: str) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), True, "read")
            order = db.get(Order, key)
            if not order:
                raise Problem()
            lines = orders.lines_for(db, order.quote_id)
            outputs = {line.id: orders.output(db, line) for line in lines}
            versions = {line.revision_id: db.get_one(Revision, line.revision_id) for line in lines}
            versions.update({key: db.get_one(Revision, key) for key in outputs.values()})
            lineage = {key: orders.lineage(db, revision) for key, revision in versions.items()}
            sources = [
                *versions.values(),
                *(item for parents in lineage.values() for item in parents),
            ]
            return view(
                request,
                "detail",
                order=order,
                collected_ready=orders.ready_for_pickup(db, order),
                **payment_context(db, order),
                quote=db.get(Quote, order.quote_id),
                lines=lines,
                lineage=lineage,
                outputs=outputs,
                drafts=orders.draft(db, holder(request)),
                purged={key for key, item in versions.items() if item.size == 0},
                office_sources={
                    item.id for item in sources if json.loads(item.transformation).get("office")
                },
                devices={device.id: device for device in db.scalars(select(Printer))},
                jobs={
                    job.line_id: job
                    for job in db.scalars(
                        select(PrintJob).join(Line).where(Line.quote_id == order.quote_id)
                    )
                },
                attempts=list(
                    db.scalars(
                        select(Attempt)
                        .join(PrintJob)
                        .join(Line)
                        .where(Line.quote_id == order.quote_id)
                        .order_by(Attempt.started)
                    )
                ),
                supports=queue.supports,
                shop=db.get(Shop, 1),
            )

    @app.post("/admin/orders/{key}/{task}")
    def update(request: Request, key: str, task: str, form: Form) -> Response:
        if fields(form) != {"confirm": "yes"}:
            raise Problem("Confirm this action first.", 422)
        with Session(write) as db, db.begin():
            shop.require(
                db,
                holder(request),
                True,
                "cash" if task in {"confirm-payment", "collect"} else "work",
            )
            orders.action(db, key, task)
        return go("/admin/orders/" + key)

    @app.get("/admin/source/{key}")
    def source(request: Request, key: str) -> Response:
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), True)
            item = db.get(Revision, key)
            if not item or not item.submitted:
                raise Problem()
            suffix = json.loads(item.transformation).get("office")
            if suffix not in OFFICE:
                raise Problem()
            path = storage.folder(settings, key) / ("source" + suffix)
            if path.is_symlink() or not path.is_file():
                raise Problem()
            shop.audit(db, "office-download", key)
            return FileResponse(
                path, media_type="application/octet-stream", filename="upload" + suffix
            )

    @app.get("/admin/download/{key}")
    @app.get("/admin/preview/{key}")
    def document(request: Request, key: str) -> Response:
        original = request.url.path.startswith("/admin/download/")
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), True)
            item = db.get(Revision, key)
            if not item or not item.submitted:
                raise Problem()
            path = storage.media(settings, key, original)
            shop.audit(db, "download" if original else "preview", key)
            if original:
                return FileResponse(
                    path,
                    media_type="application/octet-stream",
                    filename=f"document-{key[:8]}.{item.kind}",
                    headers={"Content-Security-Policy": "sandbox"},
                )
            return FileResponse(path, media_type="image/jpeg")
