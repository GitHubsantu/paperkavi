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


class Owner(Base):
    __tablename__ = "owners"
    id: Mapped[int] = mapped_column(ForeignKey("shops.id"), primary_key=True)
    password: Mapped[str]


class Login(Base):
    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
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


class Quote(Base):
    __tablename__ = "quotes"
    __table_args__ = (CheckConstraint("total > 0", name="positive_total"),)
    id: Mapped[str] = mapped_column(primary_key=True)
    holder: Mapped[str] = mapped_column(ForeignKey("sessions.digest"), index=True)
    version: Mapped[int]
    expires: Mapped[int]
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

    @property
    def subtotal(self) -> int:
        return self.copies * self.pages * self.rate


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
    approved: Mapped[bool] = mapped_column(default=False)
    confirmed: Mapped[bool] = mapped_column(default=False)


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[int] = mapped_column(ForeignKey("owners.id"))
    action: Mapped[str]
    subject: Mapped[str]
    at: Mapped[int]
