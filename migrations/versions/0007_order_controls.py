"""Counter decisions, replacement files and daily exceptions."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("shops", sa.Column("holidays", sa.String, nullable=False, server_default=""))
    op.add_column("quotes", sa.Column("discount", sa.Integer, nullable=False, server_default="0"))
    op.add_column("orders", sa.Column("resolution", sa.String, nullable=False, server_default=""))
    op.add_column("orders", sa.Column("resolved", sa.Integer))
    op.create_table(
        "replacements",
        sa.Column("line_id", sa.Integer, sa.ForeignKey("quote_lines.id"), primary_key=True),
        sa.Column(
            "revision_id", sa.String, sa.ForeignKey("revisions.id"), nullable=False, unique=True
        ),
        sa.Column("created", sa.Integer, nullable=False),
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT 1 FROM replacements) OR EXISTS(SELECT 1 FROM orders WHERE resolved IS NOT NULL) OR EXISTS(SELECT 1 FROM quotes WHERE discount > 0) OR EXISTS(SELECT 1 FROM shops WHERE holidays != '')"
        )
    ):
        raise RuntimeError("Restore a matching snapshot to preserve order history.")
    op.drop_table("replacements")
    op.drop_column("orders", "resolved")
    op.drop_column("orders", "resolution")
    op.drop_column("quotes", "discount")
    op.drop_column("shops", "holidays")
