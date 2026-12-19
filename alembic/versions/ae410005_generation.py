"""Offline idempotency and fixed-unit reservations."""

import sqlalchemy as sa

from alembic import op

revision = "ae410005"
down_revision = "ae410004"


def upgrade():
    op.create_table(
        "generation_reservations",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("principal", sa.String(128), nullable=False),
        sa.Column("request_key", sa.String(128), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("units", sa.Integer(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("principal", "request_key", name="uq_generation_request"),
        sa.CheckConstraint(
            "units >= 0 AND state IN ('reserved','unknown','completed','released','charged')",
            name="ck_generation_state",
        ),
    )


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM generation_reservations) THEN
        RAISE EXCEPTION 'Reservations present. Keep ledger for reconciliation'; END IF; END $$""")
    op.drop_table("generation_reservations")
