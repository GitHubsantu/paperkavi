import json
import secrets

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Line, Order, Payment, PrintJob, Quote, Replacement, Revision
from app.printing.plan import plan
from app.services.shop import Problem, audit, digest, now, rates, require_open


def money(paise: int) -> str:
    return ("-" if paise < 0 else "") + f"₹{abs(paise) // 100:,}.{abs(paise) % 100:02}"


def lineage(db: Session, item: Revision) -> list[Revision]:
    result = []
    pending = list(json.loads(item.sources))
    seen = {item.id}
    while pending:
        key = pending.pop()
        parent = db.get(Revision, key)
        if key in seen or not parent or parent.holder != item.holder or not parent.archived:
            raise Problem()
        seen.add(key)
        result.append(parent)
        pending.extend(json.loads(parent.sources))
    return result


def draft(db: Session, holder: str) -> list[Revision]:
    return list(
        db.scalars(
            select(Revision)
            .where(
                Revision.holder == holder,
                Revision.submitted.is_(False),
                Revision.archived.is_(False),
            )
            .order_by(Revision.created, Revision.id)
        )
    )


def invalidate(db: Session, holder: str) -> None:
    db.execute(delete(Quote).where(Quote.holder == holder, ~Quote.id.in_(select(Order.quote_id))))


def check_cart(items: list[Revision]) -> None:
    if len(items) > 10 or sum(item.size for item in items) > 100_000_000:
        raise Problem("Each cart can hold up to 10 files and 100 MB.", 413)


def quote(
    db: Session, holder: str, owner: bool, choices: dict[str, str]
) -> tuple[Quote, list[Line]]:
    shop = require_open(db, owner)
    items = draft(db, holder)
    services = rates(db)
    discount = 0
    if "discount" in choices:
        if not owner:
            raise Problem("Discounts require counter authorization.", 403)
        from app.services.shop import require

        require(db, holder, True, "refund")
        choices = dict(choices)
        raw = choices.pop("discount") or "0"
        if not raw.isascii() or not raw.isdigit() or len(raw) > 11:
            raise Problem("Enter a discount in whole paise.", 422)
        discount = int(raw)
    expected = {prefix + item.id for item in items for prefix in ("copies_", "service_")}
    options = {prefix + item.id for item in items for prefix in ("range_", "nup_", "duplex_")}
    if not items or not expected <= choices.keys() or set(choices) - expected - options:
        raise Problem("Your files have changed. Review the cart again.", 409)
    lines = []
    qid = secrets.token_hex(16)
    for item in items:
        count = choices["copies_" + item.id]
        service = services.get(choices["service_" + item.id])
        if (
            not count.isascii()
            or not count.isdecimal()
            or len(count) > 3
            or not 1 <= int(count) <= 100
            or not service
        ):
            raise Problem("Choose an available print mode and 1 to 100 copies.", 422)
        selection = choices.get("range_" + item.id, "").strip().lower() or "all"
        nup = choices.get("nup_" + item.id, "1")
        if not nup.isascii() or not nup.isdigit() or len(nup) > 2:
            raise Problem("Choose a supported N-up layout.", 422)
        layout = plan(
            item.pages, int(count), selection, int(nup), choices.get("duplex_" + item.id, "single")
        )
        lines.append(
            Line(
                quote_id=qid,
                revision_id=item.id,
                service=service.key,
                pages=sum(map(len, layout.groups)),
                nup=layout.nup,
                duplex=layout.duplex,
                selection=selection,
                rate=service.rate,
                copies=int(count),
            )
        )
    invalidate(db, holder)
    total = sum(line.subtotal for line in lines) - discount
    if total <= 0:
        raise Problem("Discount must be less than the order total.", 422)
    result = Quote(
        id=qid,
        holder=holder,
        expires=now() + 600,
        version=shop.version,
        total=total,
        discount=discount,
    )
    db.add(result)
    db.flush()
    db.add_all(lines)
    return result, lines


def lines_for(db: Session, qid: str) -> list[Line]:
    return list(db.scalars(select(Line).where(Line.quote_id == qid).order_by(Line.id)))


def submit(db: Session, holder: str, owner: bool, qid: str, method: str) -> tuple[Order, str]:
    shop = require_open(db, owner)
    q = db.get(Quote, qid)
    if not q or q.holder != holder:
        raise Problem()
    items = draft(db, holder)
    if (
        q.expires <= now()
        or q.version != shop.version
        or not items
        or {line.revision_id for line in lines_for(db, qid)} != {item.id for item in items}
    ):
        raise Problem("Quote changed or expired. Review your current price before ordering.", 409)
    if method != "cash" and not (shop.upi and method == "upi"):
        raise Problem("Select a supported payment method.", 422)
    for item in items:
        item.submitted = True
        for previous in lineage(db, item):
            previous.submitted = True
    token = secrets.token_urlsafe(32)
    result = Order(
        id=secrets.token_hex(16),
        quote_id=q.id,
        pickup=secrets.token_hex(5).upper(),
        tracking=digest(token),
        expires=now() + 7 * 86400,
        placed=now(),
        walk_in=owner,
        method=method,
    )
    db.add(result)
    if owner:
        audit(db, "walk-in", result.id)
        if q.discount:
            audit(db, "discount", result.id)
    return result, token


def ready_for_pickup(db: Session, order: Order) -> bool:

    states = list(
        db.scalars(
            select(PrintJob.state)
            .select_from(Line)
            .outerjoin(PrintJob, PrintJob.line_id == Line.id)
            .where(Line.quote_id == order.quote_id)
        )
    )
    return bool(states) and all(s == "ready" for s in states)


def editable(db: Session, order: Order) -> None:
    if (
        order.resolution
        or order.confirmed
        or order.collected
        or db.scalar(select(Payment.id).where(Payment.order_id == order.id))
        or db.scalar(select(PrintJob.id).join(Line).where(Line.quote_id == order.quote_id))
    ):
        raise Problem("Only active orders without payment attempts or print jobs can change.", 409)


def replace(db: Session, holder: str, order_id: str, line_id: int, revision_id: str) -> None:
    from app.services.shop import require

    require(db, holder, True, "work")
    order = db.get(Order, order_id)
    line = db.get(Line, line_id)
    draft_item = db.get(Revision, revision_id)
    if (
        not order
        or not line
        or line.quote_id != order.quote_id
        or not draft_item
        or draft_item.holder != holder
        or draft_item.archived
        or draft_item.submitted
    ):
        raise Problem()
    editable(db, order)
    original = db.get_one(Revision, line.revision_id)
    if draft_item.pages != original.pages or db.get(Replacement, line.id) is not None:
        raise Problem(
            "Replace once with an equal page count. Use a new order for changes to price or pages.",
            409,
        )
    invalidate(db, holder)
    for item in [draft_item, *lineage(db, draft_item)]:
        item.submitted = True
    order.approved = False
    db.add(Replacement(line_id=line.id, revision_id=revision_id, created=now()))
    audit(db, "replace", revision_id)


def output(db: Session, line: Line) -> str:
    override = db.get(Replacement, line.id)
    return override.revision_id if override else line.revision_id


def action(db: Session, order_id: str, task: str) -> None:
    order = db.get(Order, order_id)
    if not order:
        raise Problem()
    if order.resolution:
        raise Problem("This order is closed.", 409)
    if task in {"reject", "cancel", "correct"}:
        editable(db, order)
        order.resolution = task
        order.resolved = now()
        order.approved = False
    elif (
        task == "collect"
        and not order.collected
        and order.approved
        and order.confirmed
        and ready_for_pickup(db, order)
    ):
        order.collected = now()
    elif task == "approve" and not order.approved:
        order.approved = True
    elif task == "confirm-payment" and not order.confirmed:
        from app.payments.ledger import confirm

        confirm(db, order)
    else:
        raise Problem("Check the current order status.", 409)
    audit(db, task, order.id)
