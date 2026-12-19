"""Counter operations."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "staff",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String, nullable=False, unique=True),
        sa.Column("role", sa.String, nullable=False),
        sa.Column("password", sa.String, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("restrictions", sa.String, nullable=False),
    )
    for table in ("sessions", "audit"):
        op.execute(f"ALTER TABLE {table} ADD COLUMN staff_id INTEGER REFERENCES staff(id)")
    op.create_table(
        "entries",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("label", sa.String, nullable=False),
        sa.Column("amount", sa.Integer, nullable=False),
        sa.Column("created", sa.Integer, nullable=False, index=True),
    )
    op.create_table(
        "supplies",
        sa.Column("item", sa.String, primary_key=True),
        sa.Column("count", sa.Integer, nullable=False),
        sa.Column("minimum", sa.Integer, nullable=False),
    )
    op.add_column("orders", sa.Column("collected", sa.Integer))
    op.add_column("orders", sa.Column("note", sa.String, nullable=False, server_default=""))
    op.add_column("shops", sa.Column("retention", sa.Integer, nullable=False, server_default="48"))
    op.add_column("shops", sa.Column("paused", sa.Boolean, nullable=False, server_default="0"))
    op.add_column("shops", sa.Column("contact", sa.String, nullable=False, server_default=""))


def downgrade() -> None:
    for table, names in {
        "shops": ["paused", "contact", "retention"],
        "orders": ["note", "collected"],
        "sessions": ["staff_id"],
        "audit": ["staff_id"],
    }.items():
        for name in names:
            op.drop_column(table, name)
    for table in ("staff", "entries", "supplies"):
        op.drop_table(table)
