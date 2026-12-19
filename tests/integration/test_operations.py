import secrets

import httpx
import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session
from test_orders import field
from test_orders import owner as owner
from test_queue import queued as queued

from app.core.config import Settings
from app.db.engine import connect
from app.db.models import Audit, Order, Payment, PrintJob, Shop
from app.payments import ledger
from app.printing import queue
from app.services import business, orders, shop


@pytest.mark.parametrize(
    "role,work,cash,reports",
    [
        ("operator", True, False, False),
        ("cashier", False, True, False),
        ("manager", True, True, True),
        ("limited", False, True, False),
    ],
)
def test_permissions(
    owner: httpx.Client,
    admin: str,
    migrated: Settings,
    role: str,
    work: bool,
    cash: bool,
    reports: bool,
) -> None:
    csrf = field(owner.get("/admin/team"))
    password = secrets.token_hex(12)
    data = {"csrf": csrf, "username": role, "password": password, "role": role, "confirm": "yes"}
    if role == "limited":
        data.update(role="manager", deny_work="on", deny_reports="on", deny_refund="on")
    assert owner.post("/admin/team", data=data).status_code == 303
    with httpx.Client(base_url=admin, headers={"origin": admin}, trust_env=False) as staff:
        assert (
            staff.post(
                "/login",
                data={"username": role, "password": password, "csrf": field(staff.get("/login"))},
            ).status_code
            == 303
        )
        token = field(staff.get("/admin"))
        assert staff.get("/admin/team").status_code == 403
        assert staff.get("/admin/reports.csv").status_code == (200 if reports else 403)
        assert staff.get("/admin/printers").status_code == (200 if work else 403)
        assert staff.get("/admin/download/missing").status_code == (404 if work else 403)
        assert staff.get("/admin/walk-in").status_code == (200 if work else 403)
        assert staff.get("/admin/receipts/missing").status_code == (404 if cash else 403)
        for task, allowed in [("confirm-payment", cash), ("approve", work), ("collect", cash)]:
            assert staff.post(
                "/admin/orders/missing/" + task, data={"csrf": token, "confirm": "yes"}
            ).status_code == (404 if allowed else 403)
        assert (
            owner.post(
                "/admin/team",
                data={"csrf": csrf, "username": role, "disable": "yes", "confirm": "yes"},
            ).status_code
            == 303
        )
        assert staff.get("/admin").status_code == 401
    engine = connect(migrated)
    with Session(engine) as db:
        assert db.scalar(select(Audit.staff_id).where(Audit.action == "login"))
    engine.dispose()


def test_books_and_pickup(queued: Engine) -> None:
    with Session(queued) as db, db.begin():
        db.get_one(Shop, 1).paused = True
    assert queue.claim(queued) is None
    with Session(queued) as db, db.begin():
        order = db.scalars(select(Order)).one()
        job = db.scalars(select(PrintJob)).one()
        for state in ("queued", "simulated", "uncertain"):
            job.state = state
            with pytest.raises(shop.Problem):
                orders.action(db, order.id, "collect")
        job.state = "ready"
        orders.action(db, order.id, "collect")
        with pytest.raises(shop.Problem):
            orders.action(db, order.id, "collect")
        entry = dict(
            key=secrets.token_hex(16), kind="expense", amount="900", label="=SUM(1)", confirm="yes"
        )
        business.record(db, entry)
        with pytest.raises(shop.Problem):
            business.record(db, entry)
        business.record(db, dict(entry, kind="service", amount="100", key=secrets.token_hex(16)))
        business.record(
            db,
            dict(
                entry,
                kind="stock",
                amount="50",
                label="A4 sheets",
                minimum="10",
                key=secrets.token_hex(16),
            ),
        )
        with pytest.raises(shop.Problem):
            business.record(
                db,
                dict(
                    entry,
                    kind="stock",
                    amount="-51",
                    label="A4 sheets",
                    minimum="10",
                    key=secrets.token_hex(16),
                ),
            )
        ledger.refund(db, db.scalars(select(Payment)).one().id, secrets.token_hex(16), 200)
        for period in ("today", "week", "month"):
            result = business.report(db, period)
            assert result == dict(
                cash=750,
                upi=0,
                refunds=200,
                service=100,
                expense=900,
                net=650,
                estimate=-250,
                orders=1,
                outstanding=0,
                sheets=4,
                sides=6,
            )
            assert "=SUM" not in business.export(db, period)
        assert orders.money(-250) == "-₹2.50"
