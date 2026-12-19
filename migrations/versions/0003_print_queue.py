"""print queue"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "printers",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("colour", sa.Boolean(), nullable=False),
        sa.Column("duplex", sa.Boolean(), nullable=False),
        sa.Column("a4", sa.Boolean(), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False),
        sa.Column("capabilities", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("INSERT INTO printers VALUES ('fake','Simulated printer',1,1,1,1,'{}')")
    op.create_table(
        "print_jobs",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("line_id", sa.Integer(), nullable=False),
        sa.Column("printer_id", sa.String(), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("created", sa.Integer(), nullable=False),
        sa.Column("lease", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("manifest", sa.String(), nullable=False),
        sa.CheckConstraint(
            "state in ('queued','preparing','dispatching','dispatched','failed','cancelled','uncertain','ready','simulated')",
            name="valid_print_state",
        ),
        sa.ForeignKeyConstraint(
            ["line_id"],
            ["quote_lines.id"],
        ),
        sa.ForeignKeyConstraint(
            ["printer_id"],
            ["printers.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("line_id"),
    )
    with op.batch_alter_table("print_jobs", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_print_jobs_state"), ["state"], unique=False)

    op.create_table(
        "print_attempts",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("job_id", sa.String(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("started", sa.Integer(), nullable=False),
        sa.Column("result", sa.String(), nullable=False),
        sa.Column("reference", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["print_jobs.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "number"),
    )
    with op.batch_alter_table("print_attempts", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_print_attempts_job_id"), ["job_id"], unique=False)

    with op.batch_alter_table("quote_lines", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("selection", sa.String(), server_default="all", nullable=False)
        )
        batch_op.add_column(sa.Column("nup", sa.Integer(), server_default="1", nullable=False))
        batch_op.add_column(
            sa.Column("duplex", sa.String(), server_default="single", nullable=False)
        )


def downgrade() -> None:
    with op.batch_alter_table("print_attempts", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_print_attempts_job_id"))

    op.drop_table("print_attempts")
    with op.batch_alter_table("print_jobs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_print_jobs_state"))

    op.drop_table("print_jobs")
    op.drop_table("printers")
    with op.batch_alter_table("quote_lines", schema=None) as batch_op:
        batch_op.drop_column("duplex")
        batch_op.drop_column("nup")
        batch_op.drop_column("selection")
