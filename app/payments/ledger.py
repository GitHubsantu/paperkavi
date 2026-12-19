import re
import secrets

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.db.models import Line, Order, Payment, PaymentEvent, PrintJob, Quote, Receipt, Refund
from app.payments.providers import Checkout, Notification, Provider, amount, exact
from app.services.shop import Problem, audit, digest, now, require, require_open

MANUAL = {"cash", "upi"}


def find(db: Session, order: Order) -> Payment | None:
    return db.scalar(select(Payment).where(Payment.order_id == order.id))


def record(db: Session, payment: Payment, identity: str) -> None:
    db.add(
        PaymentEvent(
            payment_id=payment.id,
            identity=identity,
            provider=payment.provider,
            status=payment.state,
            received=now(),
        )
    )


def issue(db: Session, payment: Payment) -> None:
    if not db.scalar(select(Receipt.id).where(Receipt.payment_id == payment.id)):
        db.add(Receipt(id=secrets.token_hex(10), payment_id=payment.id, issued=now()))


def confirm(db: Session, order: Order) -> None:
    if order.resolution or find(db, order) or order.confirmed:
        raise Problem("This order has a payment record. Review it before taking payment.", 409)
    quote = db.get_one(Quote, order.quote_id)
    payment = Payment(
        id=secrets.token_hex(12),
        order_id=order.id,
        amount=quote.total,
        provider=order.method,
        merchant="local",
        state="manual",
        created=now(),
        expires=0,
    )
    db.add(payment)
    db.flush()
    order.confirmed = True
    record(db, payment, payment.id)
    issue(db, payment)


def refund(db: Session, key: str, identity: str, paise: int) -> str:
    payment = db.get(Payment, key)
    if not payment or payment.provider not in MANUAL:
        raise Problem()
    order = db.get_one(Order, payment.order_id)
    if not re.fullmatch("[a-f0-9]{32}", identity):
        raise Problem("Refresh the refund form.", 422)
    previous = db.get(Refund, identity)
    if previous:
        exact(previous.payment_id == key and previous.amount == paise)
        return order.id
    if paise <= 0 or paise > payment.amount - payment.refunded:
        raise Problem("Refund exceeds the remaining amount.", 422)
    if db.scalar(
        select(PrintJob.id)
        .join(Line)
        .where(
            Line.quote_id == order.quote_id,
            PrintJob.state.in_(["preparing", "dispatching", "queued", "uncertain"]),
        )
    ):
        raise Problem("Resolve active print jobs before adjusting this payment.", 409)
    db.add(Refund(id=identity, payment_id=key, amount=paise, created=now()))
    payment.refunded += paise
    payment.state = "refunded" if payment.refunded == payment.amount else "partial"
    order.confirmed = False
    record(db, payment, identity)
    audit(db, "manual-refund", identity)
    return order.id


def begin(
    engine: Engine, holder: str, order_id: str, tracking: str, name: str, provider: Provider
) -> Checkout:
    write = engine.execution_options(write=True)
    with Session(write, expire_on_commit=False) as db, db.begin():
        require(db, holder, False)
        require_open(db, False)
        order = db.get(Order, order_id)
        if (
            not order
            or order.resolution
            or order.walk_in
            or order.expires <= now()
            or digest(tracking) != order.tracking
        ):
            raise Problem()
        quote = db.get_one(Quote, order.quote_id)
        if quote.holder != holder or order.confirmed or find(db, order):
            raise Problem("Order already has an attempt or belongs to another session.", 409)
        key = secrets.token_hex(12)
        payment = Payment(
            id=key,
            order_id=order.id,
            amount=quote.total,
            provider=name,
            merchant=provider.merchant,
            created=now(),
            expires=now() + 1800,
            state="initiating",
        )
        db.add(payment)
    # A crash or ambiguous provider response leaves a durable attempt for reconciliation.
    checkout = provider.start(payment)
    with Session(write) as db, db.begin():
        saved = db.get_one(Payment, key)
        if saved.state != "initiating":
            raise Problem("Check the current payment status.", 409)
        saved.external = checkout.external
        saved.state = "pending"
        record(db, saved, digest("start:" + key))
    return checkout


def reconcile(
    engine: Engine, key: str, name: str, provider: Provider, notice: Notification | None = None
) -> str:
    with Session(engine) as db:
        payment = db.get(Payment, key)
        if not payment or payment.provider != name or payment.merchant != provider.merchant:
            raise Problem()
        if notice:
            exact(
                notice.attempt == key
                and notice.price == amount(payment.amount)
                and (not payment.external or payment.external == notice.external)
            )
            previous = db.scalar(
                select(PaymentEvent).where(
                    PaymentEvent.provider == name, PaymentEvent.identity == notice.event
                )
            )
            if previous:
                exact(previous.payment_id == key)
                return payment.order_id
        db.expunge(payment)

    observation = provider.verify(payment)
    if notice:
        exact(payment.external == notice.external or (name == "payu" and key == notice.external))
        if observation.state == "verified":
            exact(observation.transaction == notice.transaction)
        if observation.state == "pending":
            raise Problem("Provider verification is pending.", 503)

    with Session(engine.execution_options(write=True)) as db, db.begin():
        saved = db.get_one(Payment, key)
        identity = (
            notice.event
            if notice
            else digest(f"check:{key}:{observation.state}:{observation.transaction}")
        )
        event = db.scalar(
            select(PaymentEvent).where(
                PaymentEvent.provider == name, PaymentEvent.identity == identity
            )
        )
        if event:
            exact(event.payment_id == key)
            if saved.state in {"pending", "initiating"} and saved.expires <= now():
                saved.state = "expired"
            return saved.order_id
        if saved.external and payment.external:
            exact(saved.external == payment.external)
        saved.external = payment.external or saved.external
        if saved.state == "verified":
            if observation.transaction:
                exact(observation.transaction == saved.transaction)
        elif observation.state == "verified":
            exact(bool(observation.transaction))
            if db.scalar(
                select(Payment.id).where(
                    Payment.provider == name, Payment.transaction == observation.transaction
                )
            ):
                raise Problem("Duplicate transaction.", 409)
            saved.state = observation.state
            saved.transaction = observation.transaction
            issue(db, saved)
        elif observation.state == "pending" and saved.expires <= now():
            saved.state = "expired"
        elif saved.state not in ("failed", "cancelled", "expired"):
            saved.state = observation.state
        record(db, saved, identity)
        if not notice:
            audit(db, "reconcile", key)
        return saved.order_id
