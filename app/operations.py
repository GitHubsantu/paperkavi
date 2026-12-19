import re
import secrets
from collections.abc import AsyncIterator, Callable
from typing import Annotated

from fastapi import Depends, FastAPI, Request, Response
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.db.models import Audit, Entry, Login, Order, Shop, Staff, Supply
from app.portal import fields, go
from app.services import business, orders, shop
from app.services.shop import Problem


def mount_operations(
    app: FastAPI,
    engine: Engine,
    view: Callable[..., Response],
    holder: Callable[[Request], str],
    posted: Callable[[Request], AsyncIterator[FormData]],
) -> None:
    Form = Annotated[FormData, Depends(posted)]
    write = engine.execution_options(write=True)

    @app.get("/admin/team")
    def team(request: Request) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), True, "staff")
            return view(
                request,
                "team",
                shop=db.get(Shop, 1),
                members=list(db.scalars(select(Staff))),
                roles=shop.ROLES,
                audit=db.execute(
                    select(Audit, Staff.username)
                    .outerjoin(Staff)
                    .order_by(Audit.id.desc())
                    .limit(40)
                ).all(),
            )

    @app.post("/admin/team")
    def manage(request: Request, form: Form) -> Response:
        data = fields(form)
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), True, "staff")
            name = data.get("username", "").strip().lower()
            role = data.get("role", "")
            password = data.get("password", "")
            if (
                data.get("confirm") != "yes"
                or not re.fullmatch("[a-z][a-z0-9_-]{2,31}", name)
                or name == "owner"
            ):
                raise Problem("Choose a staff login and confirm.", 422)
            member = db.scalar(select(Staff).where(Staff.username == name))
            if data.get("disable") == "yes" and member:
                member.enabled = False
                db.execute(update(Login).where(Login.staff_id == member.id).values(expires=0))
                shop.audit(db, "disable", name)
            elif (
                member
                or role not in {"operator", "cashier", "manager"}
                or not 12 <= len(password.strip()) <= 128
            ):
                raise Problem(
                    "Choose a new login, role and a password of 12 to 128 characters.", 422
                )
            else:
                limits = ",".join(
                    sorted(p for p in shop.ROLES[role] - {"read"} if data.get("deny_" + p))
                )
                db.add(
                    Staff(
                        username=name,
                        password=shop.PASSWORD.hash(password),
                        role=role,
                        restrictions=limits,
                    )
                )
                shop.audit(db, "add-" + role, name)
        return go("/admin/team")

    @app.get("/admin/reports")
    @app.get("/admin/reports.csv")
    def reports(request: Request, period: str = "today") -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), True, "reports")
            if request.url.path.endswith(".csv"):
                return Response(
                    business.export(db, period),
                    media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=counter.csv"},
                )
            return view(
                request,
                "reports",
                shop=db.get(Shop, 1),
                period=period,
                report=business.report(db, period),
                supplies=[
                    db.get(Supply, item) or Supply(item=item, count=0, minimum=0)
                    for item in business.ITEMS
                ],
                entries=list(db.scalars(select(Entry).order_by(Entry.created.desc()).limit(20))),
                entry_key=secrets.token_hex(16),
                stock_key=secrets.token_hex(16),
            )

    @app.post("/admin/entries")
    def entry(request: Request, form: Form) -> Response:
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), True, "reports")
            business.record(db, fields(form))
        return go("/admin/reports")

    @app.post("/admin/orders/{key}/replace/{line_id}")
    def replacement(request: Request, key: str, line_id: int, form: Form) -> Response:
        data = fields(form)
        if data.get("confirm") != "yes":
            raise Problem("Review the replacement and confirm.", 422)
        with Session(write) as db, db.begin():
            orders.replace(db, holder(request), key, line_id, data.get("revision", ""))
        return go("/admin/orders/" + key)

    @app.post("/admin/note/{key}")
    def note(request: Request, key: str, form: Form) -> Response:
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), True)
            order = db.get(Order, key)
            value = fields(form).get("note", "").strip()
            if not order or len(value) > 250:
                raise Problem()
            order.note = value
            shop.audit(db, "note", order.id)
        return go("/admin/orders/" + key)
