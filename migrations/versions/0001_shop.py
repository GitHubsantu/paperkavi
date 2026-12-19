"""Create the single-shop settings table."""

import sqlalchemy as sa
from alembic import op

revision = "0001_shop"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "shops",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("closed", sa.Boolean, nullable=False),
        sa.CheckConstraint("id = 1", name="single_shop"),
        sa.CheckConstraint("length(trim(name)) BETWEEN 1 AND 80", name="shop_name"),
    )


def downgrade() -> None:
    op.drop_table("shops")
