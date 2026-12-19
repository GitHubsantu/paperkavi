from sqlalchemy import CheckConstraint, String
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
