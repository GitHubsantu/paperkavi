from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Shop(Base):
    __tablename__ = "shops"
    __table_args__ = (
        CheckConstraint("id = 1", name="single_shop"),
        CheckConstraint("length(trim(name)) BETWEEN 1 AND 80", name="shop_name"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    timezone: Mapped[str] = mapped_column(String(64))
    closed: Mapped[bool] = mapped_column(default=True)
    opens: Mapped[str] = mapped_column(default="00:00", server_default="00:00")
    closes: Mapped[str] = mapped_column(default="23:59", server_default="23:59")
    upi: Mapped[bool] = mapped_column(default=False, server_default="0")
    version: Mapped[int] = mapped_column(default=1, server_default="1")
    instructions: Mapped[str] = mapped_column(default="", server_default="")

    paused: Mapped[bool] = mapped_column(default=False, server_default="0")
    retention: Mapped[int] = mapped_column(default=48, server_default="48")
    holidays: Mapped[str] = mapped_column(default="", server_default="")
    contact: Mapped[str] = mapped_column(default="", server_default="")


class Staff(Base):
    __tablename__ = "staff"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    role: Mapped[str]
    password: Mapped[str]
    enabled: Mapped[bool] = mapped_column(default=True)
    restrictions: Mapped[str] = mapped_column(default="")


class Entry(Base):
    __tablename__ = "entries"
    id: Mapped[str] = mapped_column(primary_key=True)
    kind: Mapped[str]
    label: Mapped[str]
    amount: Mapped[int]
    created: Mapped[int] = mapped_column(index=True)


class Supply(Base):
    __tablename__ = "supplies"
    item: Mapped[str] = mapped_column(primary_key=True)
    count: Mapped[int] = mapped_column(default=0)
    minimum: Mapped[int] = mapped_column(default=0)


class Owner(Base):
    __tablename__ = "owners"
    id: Mapped[int] = mapped_column(ForeignKey("shops.id"), primary_key=True)
    password: Mapped[str]


class Login(Base):
    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("owners.id"))
    expires: Mapped[int] = mapped_column(index=True)


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (CheckConstraint("rate between 1 and 100000", name="valid_rate"),)
    key: Mapped[str] = mapped_column(primary_key=True)
    rate: Mapped[int]
    enabled: Mapped[bool]


class Revision(Base):
    __tablename__ = "revisions"
    __table_args__ = (CheckConstraint("pages between 1 and 200", name="page_limit"),)
    id: Mapped[str] = mapped_column(primary_key=True)
    holder: Mapped[str] = mapped_column(ForeignKey("sessions.digest"), index=True)
    kind: Mapped[str]
    pages: Mapped[int]
    size: Mapped[int]
    width: Mapped[int]
    height: Mapped[int]
    created: Mapped[int]
    submitted: Mapped[bool] = mapped_column(default=False)
    archived: Mapped[bool] = mapped_column(default=False, server_default="0")
    sources: Mapped[str] = mapped_column(default="[]", server_default="[]")
    transformation: Mapped[str] = mapped_column(default="{}", server_default="{}")


class Quote(Base):
    __tablename__ = "quotes"
    __table_args__ = (CheckConstraint("total > 0", name="positive_total"),)
    id: Mapped[str] = mapped_column(primary_key=True)
    holder: Mapped[str] = mapped_column(ForeignKey("sessions.digest"), index=True)
    version: Mapped[int]
    expires: Mapped[int]
    discount: Mapped[int] = mapped_column(default=0, server_default="0")
    total: Mapped[int]


class Line(Base):
    __tablename__ = "quote_lines"
    __table_args__ = (
        CheckConstraint("copies between 1 and 100", name="valid_copies"),
        UniqueConstraint("quote_id", "revision_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    quote_id: Mapped[str] = mapped_column(ForeignKey("quotes.id", ondelete="CASCADE"), index=True)
    revision_id: Mapped[str] = mapped_column(ForeignKey("revisions.id"))
    service: Mapped[str] = mapped_column(ForeignKey("services.key"))
    copies: Mapped[int]
    pages: Mapped[int]
    rate: Mapped[int]

    selection: Mapped[str] = mapped_column(default="all", server_default="all")
    nup: Mapped[int] = mapped_column(default=1, server_default="1")
    duplex: Mapped[str] = mapped_column(default="single", server_default="single")

    @property
    def sides(self) -> int:
        return (self.pages + self.nup - 1) // self.nup

    @property
    def sheets(self) -> int:
        return self.copies * (self.sides if self.duplex == "single" else (self.sides + 1) // 2)

    @property
    def subtotal(self) -> int:
        return self.copies * self.sides * self.rate


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (CheckConstraint("method in ('cash','upi')", name="manual_method"),)
    id: Mapped[str] = mapped_column(primary_key=True)
    quote_id: Mapped[str] = mapped_column(ForeignKey("quotes.id"), unique=True)
    pickup: Mapped[str] = mapped_column(unique=True)
    tracking: Mapped[str] = mapped_column(unique=True)
    expires: Mapped[int]
    placed: Mapped[int] = mapped_column(index=True)
    walk_in: Mapped[bool]
    method: Mapped[str]
    resolution: Mapped[str] = mapped_column(default="", server_default="")
    resolved: Mapped[int | None]
    collected: Mapped[int | None]
    note: Mapped[str] = mapped_column(default="", server_default="")
    approved: Mapped[bool] = mapped_column(default=False)
    confirmed: Mapped[bool] = mapped_column(default=False)


class Replacement(Base):
    __tablename__ = "replacements"
    line_id: Mapped[int] = mapped_column(ForeignKey("quote_lines.id"), primary_key=True)
    revision_id: Mapped[str] = mapped_column(ForeignKey("revisions.id"), unique=True)
    created: Mapped[int]


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    actor: Mapped[int] = mapped_column(ForeignKey("owners.id"))
    action: Mapped[str]
    subject: Mapped[str]
    at: Mapped[int]


class Printer(Base):
    __tablename__ = "printers"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    colour: Mapped[bool]
    duplex: Mapped[bool]
    a4: Mapped[bool]
    available: Mapped[bool]
    capabilities: Mapped[str]


class PrintJob(Base):
    __tablename__ = "print_jobs"
    __table_args__ = (
        CheckConstraint(
            "state in ('queued','preparing','dispatching','dispatched','failed','cancelled','uncertain','ready','simulated')",
            name="valid_print_state",
        ),
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    line_id: Mapped[int] = mapped_column(ForeignKey("quote_lines.id"), unique=True)
    printer_id: Mapped[str] = mapped_column(ForeignKey("printers.id"))
    state: Mapped[str] = mapped_column(index=True)
    priority: Mapped[int] = mapped_column(default=0)
    created: Mapped[int]
    lease: Mapped[int] = mapped_column(default=0)
    attempts: Mapped[int] = mapped_column(default=0)
    manifest: Mapped[str] = mapped_column(default="")


class Attempt(Base):
    __tablename__ = "print_attempts"
    __table_args__ = (UniqueConstraint("job_id", "number"),)
    id: Mapped[str] = mapped_column(primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("print_jobs.id"), index=True)
    number: Mapped[int]
    started: Mapped[int]
    result: Mapped[str]
    reference: Mapped[str] = mapped_column(default="")


class Payment(Base):
    __tablename__ = "payment_attempts"
    __table_args__ = (
        UniqueConstraint("provider", "external"),
        UniqueConstraint("provider", "transaction"),
        CheckConstraint("amount>0 AND refunded>=0 AND refunded<=amount", name="payment_totals"),
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), unique=True)
    provider: Mapped[str]
    merchant: Mapped[str]
    amount: Mapped[int]
    state: Mapped[str]
    external: Mapped[str | None]
    transaction: Mapped[str | None]
    expires: Mapped[int]
    refunded: Mapped[int] = mapped_column(default=0)
    created: Mapped[int]


class PaymentEvent(Base):
    __tablename__ = "payment_events"
    __table_args__ = (UniqueConstraint("provider", "identity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    payment_id: Mapped[str] = mapped_column(ForeignKey("payment_attempts.id"), index=True)
    identity: Mapped[str]
    provider: Mapped[str]
    status: Mapped[str]
    received: Mapped[int]


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (CheckConstraint("amount>0", name="refund_positive"),)
    id: Mapped[str] = mapped_column(primary_key=True)
    payment_id: Mapped[str] = mapped_column(ForeignKey("payment_attempts.id"), index=True)
    amount: Mapped[int]
    created: Mapped[int]


class Receipt(Base):
    __tablename__ = "receipts"
    id: Mapped[str] = mapped_column(primary_key=True)
    payment_id: Mapped[str] = mapped_column(ForeignKey("payment_attempts.id"), unique=True)
    issued: Mapped[int]
