import csv
import io
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Entry,
    Line,
    Order,
    Payment,
    PrintJob,
    Quote,
    Receipt,
    Refund,
    Shop,
    Supply,
)
from app.payments.ledger import MANUAL
from app.services import shop
from app.services.shop import Problem

ITEMS = ("A4 sheets", "Ink bottles", "Toner cartridges")


def record(db: Session, data: dict[str, str]) -> None:
    key = data.get("key", "")
    label = data.get("label", "").strip()
    raw = data.get("amount", "")
    kind = data.get("kind", "")
    if (
        data.get("confirm") != "yes"
        or not re.fullmatch("[a-f0-9]{32}", key)
        or not re.fullmatch("-?[0-9]{1,10}", raw)
        or not 1 <= len(label) <= 80
        or not label.isprintable()
    ):
        raise Problem("Check the description and amount, then confirm.", 422)
    amount = int(raw)
    if db.get(Entry, key):
        raise Problem("This entry was already saved.", 409)
    if kind == "stock":
        lower = data.get("minimum", "")
        if label not in ITEMS or not re.fullmatch("[0-9]{1,8}", lower):
            raise Problem("Choose a supply and a low stock level.", 422)
        stock = db.get(Supply, label)
        if not stock:
            stock = Supply(item=label, count=0)
            db.add(stock)
        stock.count += amount
        if stock.count < 0:
            raise Problem("Insufficient stock.", 409)
        stock.minimum = int(lower)
    elif kind not in ("expense", "service") or amount <= 0:
        raise Problem("Enter a positive amount in paise.", 422)
    db.add(Entry(id=key, kind=kind, label=label, amount=amount, created=shop.now()))
    shop.audit(db, kind, key)


def report(db: Session, period: str) -> dict[str, int]:
    local = datetime.fromtimestamp(shop.now(), ZoneInfo(db.get_one(Shop, 1).timezone))
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "week":
        start -= timedelta(days=start.weekday())
    elif period == "month":
        start = start.replace(day=1)
    elif period != "today":
        raise Problem("Choose today, week or month.", 422)
    since = int(start.timestamp())
    result = {
        method: int(
            db.scalar(
                select(func.sum(Payment.amount))
                .join(Receipt)
                .where(Receipt.issued >= since, Payment.provider == method)
            )
            or 0
        )
        for method in sorted(MANUAL)
    }
    for kind in ("service", "expense"):
        result[kind] = int(
            db.scalar(
                select(func.sum(Entry.amount)).where(Entry.created >= since, Entry.kind == kind)
            )
            or 0
        )
    result["refunds"] = int(
        db.scalar(select(func.sum(Refund.amount)).where(Refund.created >= since)) or 0
    )
    result["net"] = result["cash"] + result["upi"] + result["service"] - result["refunds"]
    result["estimate"] = result["net"] - result["expense"]
    result["orders"] = int(
        db.scalar(select(func.count(Order.id)).where(Order.placed >= since)) or 0
    )
    result["outstanding"] = int(
        db.scalar(
            select(func.sum(Quote.total))
            .join(Order)
            .outerjoin(Payment)
            .where(Payment.id.is_(None), Order.resolution == "")
        )
        or 0
    )
    result["sheets"] = result["sides"] = 0
    for line in db.scalars(
        select(Line)
        .join(PrintJob)
        .join(Quote)
        .join(Order)
        .where(Order.collected >= since, PrintJob.state == "ready")
    ):
        result["sheets"] += line.sheets
        result["sides"] += line.sides * line.copies
    return result


def export(db: Session, period: str) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(["Period", "Measure", "Amount (paise or units)"])
    for label, value in report(db, period).items():
        writer.writerow(["all open" if label == "outstanding" else period, label, value])
    return output.getvalue()
