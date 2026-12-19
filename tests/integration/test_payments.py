import hashlib
import hmac
import json
import secrets
from collections.abc import Iterator
from dataclasses import replace
from unittest.mock import patch
from urllib.parse import urlencode

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.engine import connect
from app.db.models import Order, Payment, PaymentEvent, Quote, Receipt, Refund
from app.payments import ledger
from app.payments.providers import Observation, PayU, Razorpay, providers
from app.services import orders, shop
from app.services.shop import Problem


@pytest.fixture
def purchase(migrated: Settings) -> Iterator[tuple[Engine, str, str]]:
    engine = connect(migrated)
    tracking = secrets.token_urlsafe()
    with Session(engine) as db, db.begin():
        prefs = shop.Preferences(
            name="Test", mono=100, colour=500, enable_mono=True, opens="00:00", closes="23:59"
        )
        shop.configure(db, migrated, prefs, shop.PASSWORD.hash(secrets.token_urlsafe()))
        holder = shop.digest(shop.create_login(db, False))
        db.flush()
        db.add(Quote(id="quoted", holder=holder, total=1250, version=1, expires=shop.now() + 100))
        db.flush()
        db.add(
            Order(
                id="sale",
                quote_id="quoted",
                tracking=shop.digest(tracking),
                pickup="SAMPLE",
                method="cash",
                walk_in=False,
                placed=shop.now(),
                expires=shop.now() + 600,
            )
        )
    yield engine, holder, tracking
    engine.dispose()


def payu() -> PayU:
    return PayU(
        secrets.token_hex(4),
        secrets.token_urlsafe(32),
        "https://example.invalid/api/v1/webhooks/payu",
        "test@example.invalid",
        "0000000000",
    )


def test_manual_refunds(purchase: tuple[Engine, str, str]) -> None:
    engine, _, _ = purchase
    with Session(engine) as db, db.begin():
        orders.action(db, "sale", "confirm-payment")
        payment = db.scalars(select(Payment)).one()
        assert payment.amount == 1250
        token = secrets.token_hex(16)
        for _ in range(2):
            ledger.refund(db, payment.id, token, 250)
        assert payment.refunded == 250 and payment.state == "partial"
        with pytest.raises(Problem):
            orders.action(db, "sale", "confirm-payment")
        with pytest.raises(Problem):
            ledger.refund(db, payment.id, secrets.token_hex(16), 1001)
        ledger.refund(db, payment.id, secrets.token_hex(16), 1000)
        assert payment.state == "refunded"
        assert not db.get_one(Order, "sale").confirmed
        assert db.scalar(select(func.count()).select_from(Refund)) == 2
        assert db.scalar(select(func.count()).select_from(Receipt)) == 1
        assert db.get_one(Quote, "quoted").total == 1250


def test_payu_event(purchase: tuple[Engine, str, str]) -> None:
    engine, holder, tracking = purchase
    adapter = payu()
    result = ledger.begin(engine, holder, "sale", tracking, "payu", adapter)
    fields = result.fields
    key = fields["txnid"]
    assert fields["amount"] == "12.50" and adapter.salt not in str(result)
    assert (
        fields["hash"]
        == hashlib.sha512(
            f"{adapter.key}|{key}|12.50|PaperKavi sandbox|Test|test@example.invalid|||||||||||{adapter.salt}".encode()
        ).hexdigest()
    )
    signature = hashlib.sha512(
        f"{adapter.salt}|success|||||||||||test@example.invalid|Test|PaperKavi sandbox|12.50|{key}|{adapter.key}".encode()
    ).hexdigest()
    payload = {**fields, "status": "success", "mihpayid": "1234", "hash": signature}
    notice = adapter.parse(urlencode(payload).encode(), "", "")
    with pytest.raises(Problem):
        adapter.parse(urlencode({**payload, "amount": "2.00"}).encode(), "", "")
    verification = {
        "transaction_details": {
            key: {
                "txnid": key,
                "status": "success",
                "unmappedstatus": "captured",
                "mihpayid": "1234",
                "amt": "12.50",
            }
        }
    }
    with patch("app.payments.providers.request", return_value=verification) as fetch:
        with pytest.raises(Problem):
            ledger.reconcile(engine, key, "payu", adapter, replace(notice, price="1.00"))
        for _ in range(2):
            ledger.reconcile(engine, key, "payu", adapter, notice)
        assert fetch.call_count == 1
    with patch.object(adapter, "verify", return_value=Observation("failed")):
        ledger.reconcile(engine, key, "payu", adapter)
    with Session(engine) as db, db.begin():
        assert db.get_one(Payment, key).state == "verified"
        assert not db.get_one(Order, "sale").confirmed
        with pytest.raises(Problem):
            orders.action(db, "sale", "confirm-payment")
        with pytest.raises(Problem):
            ledger.refund(db, key, secrets.token_hex(16), 10)
        assert db.scalar(select(func.count()).select_from(PaymentEvent)) == 3


def test_razorpay(purchase: tuple[Engine, str, str]) -> None:
    engine, holder, tracking = purchase
    adapter = Razorpay(
        "rzp_test_" + secrets.token_hex(6),
        secrets.token_urlsafe(),
        secrets.token_urlsafe(),
        "test-merchant",
    )
    with patch("app.payments.providers.request") as request:

        def create(*args: object, **kwargs: dict[str, object]) -> dict[str, object]:
            return {**kwargs["json"], "id": "plink_1", "short_url": "https://rzp.io/i/test"}

        request.side_effect = create
        result = ledger.begin(engine, holder, "sale", tracking, "razorpay", adapter)
    assert result.external == "plink_1"
    with Session(engine) as db:
        key = db.scalars(select(Payment.id)).one()
    link = {
        "reference_id": key,
        "id": "plink_1",
        "status": "paid",
        "amount": 1250,
        "amount_paid": 1250,
        "currency": "INR",
        "order_id": "order_test",
        "payments": [{"status": "captured", "amount": 1250, "payment_id": "pay_1"}],
    }
    data = {
        "event": "payment_link.paid",
        "account_id": adapter.account,
        "payload": {
            "payment_link": {"entity": link},
            "payment": {
                "entity": {
                    "id": "pay_1",
                    "captured": True,
                    "status": "captured",
                    "currency": "INR",
                    "amount": 1250,
                    "order_id": "order_test",
                }
            },
        },
    }
    raw = json.dumps(data).encode()
    signed = hmac.digest(adapter.webhook.encode(), raw, "sha256").hex()
    with pytest.raises(Problem):
        adapter.parse(raw + b" ", signed, "id")
    notification = adapter.parse(raw, signed, "id")
    for change in (
        {"amount": 1},
        {"currency": "USD"},
        {"id": "plink_2"},
        {"reference_id": "other"},
    ):
        with (
            patch("app.payments.providers.request", return_value={**link, **change}),
            pytest.raises(Problem),
        ):
            ledger.reconcile(engine, key, "razorpay", adapter, notification)
    with patch("app.payments.providers.request", return_value=link):
        ledger.reconcile(engine, key, "razorpay", adapter, notification)
    with Session(engine) as db:
        assert db.get_one(Payment, key).transaction == "pay_1"
        assert not db.get_one(Order, "sale").confirmed


def test_interrupted(purchase: tuple[Engine, str, str]) -> None:
    engine, holder, tracking = purchase
    adapter = payu()
    with patch.object(adapter, "start", side_effect=TimeoutError), pytest.raises(TimeoutError):
        ledger.begin(engine, holder, "sale", tracking, "payu", adapter)
    engine.dispose()
    with pytest.raises(Problem):
        ledger.begin(engine, holder, "sale", tracking, "payu", adapter)
    with Session(engine) as db:
        p = db.scalars(select(Payment)).one()
        assert p.state == "initiating"
        key = p.id
    with patch.object(adapter, "verify", return_value=Observation("verified", "12345")):
        ledger.reconcile(engine, key, "payu", adapter)
    with Session(engine) as db:
        assert db.get_one(Payment, key).state == "verified"


def test_disabled(settings: Settings) -> None:
    assert not providers(settings)
    with pytest.raises(Problem):
        Razorpay("live", "unused", "unused", "unused")
