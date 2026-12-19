import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session
from test_orders import PREFS, cart, field, png
from test_orders import owner as owner
from test_queue import queued as queued

from app.core.config import Settings
from app.db.engine import connect
from app.db.models import Audit, Line, Order, Payment, PrintJob, Quote, Revision, Shop
from app.maintenance import cleanup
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


def test_replacement_and_closure(
    owner: httpx.Client, client: httpx.Client, migrated: Settings
) -> None:
    csrf, key = cart(client)
    args = {"csrf": csrf, "copies_" + key: "2", "service_" + key: "mono"}
    assert client.post("/quote", data=dict(args, discount="10")).status_code == 403
    original = field(client.post("/quote", data=args), "quote")
    tracking = client.post(
        "/orders", data={"csrf": csrf, "quote": original, "method": "cash"}
    ).headers["location"]
    engine = connect(migrated)
    with Session(engine) as db:
        purchase = db.scalars(select(Order)).one()
        path = "/admin/orders/" + purchase.id
        line = db.scalars(select(Line)).one()
    token = field(owner.get("/admin/walk-in"))
    confirmation = {"csrf": token, "confirm": "yes"}
    assert owner.post(path + "/approve", data=confirmation).status_code == 303
    assert (
        owner.post("/uploads", data={"csrf": token}, files={"file": ("new.png", png())}).status_code
        == 303
    )
    new = field(owner.get("/admin/walk-in"), "revision")
    replace = path + "/replace/" + str(line.id)
    assert owner.post(replace, data=dict(confirmation, revision=key)).status_code == 404
    assert owner.post(replace, data=dict(confirmation, revision=new)).status_code == 303
    assert "Print replacement" in owner.get(path).text
    with Session(engine) as db:
        assert orders.output(db, line) == new
        assert db.get_one(Line, line.id).revision_id == key
        assert not db.get_one(Order, purchase.id).approved
        assert db.get_one(Quote, original).total == 398
    assert owner.post(path + "/correct", data=confirmation).status_code == 303
    assert "Correction requested" in client.get(tracking).text
    assert owner.post(path + "/confirm-payment", data=confirmation).status_code == 409
    with Session(engine) as db, db.begin():
        assert business.report(db, "today")["outstanding"] == 0
        db.get_one(Order, purchase.id).resolved = 1
    assert cleanup(migrated, True) == 1
    with Session(engine) as db:
        assert all(db.get_one(Revision, r).size == 0 for r in (key, new))
    engine.dispose()


def test_walkin_discount_and_hold(
    owner: httpx.Client, client: httpx.Client, migrated: Settings
) -> None:
    token = field(owner.get("/admin/walk-in"))
    assert (
        owner.post(
            "/uploads", data={"csrf": token}, files={"file": ("test.png", png())}
        ).status_code
        == 303
    )
    key = field(owner.get("/admin/walk-in"), "revision")
    args = {"csrf": token, "copies_" + key: "1", "service_" + key: "mono"}
    for invalid in ("-1", "199", "777777777777"):
        assert owner.post("/quote", data=dict(args, discount=invalid)).status_code == 422
    quote = owner.post("/quote", data=dict(args, discount="25"))
    assert "Counter discount" in quote.text
    path = owner.post(
        "/orders", data={"csrf": token, "quote": field(quote, "quote"), "method": "cash"}
    ).headers["location"]
    confirmation = {"csrf": token, "confirm": "yes"}
    assert owner.post(path + "/confirm-payment", data=confirmation).status_code == 303
    assert owner.post(path + "/cancel", data=confirmation).status_code == 409
    engine = connect(migrated)
    with Session(engine) as db:
        assert db.scalars(select(Payment)).one().amount == 174
    engine.dispose()
    today = datetime.now(ZoneInfo(migrated.timezone)).date().isoformat()
    assert (
        owner.post("/admin/settings", data=dict(PREFS, csrf=token, holidays=today)).status_code
        == 303
    )
    assert client.get("/api/v1/shop").json()["open"] is False
