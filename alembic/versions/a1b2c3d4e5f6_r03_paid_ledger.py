"""r03 briefing_paid_ledger

Revision ID: a1b2c3d4e5f6
Revises: b7e3f1a9c2d4
Create Date: 2026-12-17 10:20:00.000000

Additive only (R03, audit S1): the durable paid-generation reservation
ledger. One row per (principal, idempotency_key) authorizing at most one
real outbound paid LLM call, written transactionally before egress and
finalized once. No existing table or column is altered; the S03
observation/provenance schema and the S13 response shapes are untouched.
Verified only in the independently provisioned disposable cluster.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | None = "b7e3f1a9c2d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Additive only (R03): the cross-process paid reservation ledger.
    op.create_table(
        "briefing_paid_ledger",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("principal", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("request_digest", sa.String(length=64), nullable=False),
        sa.Column("country_iso3", sa.String(length=3), nullable=False),
        sa.Column("evidence_version", sa.String(length=32), nullable=False),
        sa.Column("model_policy", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("reserved_cost_minor", sa.BigInteger(), nullable=False),
        sa.Column("actual_cost_minor", sa.BigInteger(), nullable=True),
        sa.Column("input_tokens_bound", sa.Integer(), nullable=False),
        sa.Column("output_tokens_bound", sa.Integer(), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=False),
        sa.Column("briefing_run_id", sa.BigInteger(), nullable=True),
        sa.Column("result_prose", sa.Text(), nullable=True),
        sa.Column("result_status", sa.String(length=16), nullable=True),
        sa.Column("result_model", sa.String(length=128), nullable=True),
        sa.Column("result_warning", sa.Text(), nullable=True),
        sa.Column("error_code", sa.String(length=32), nullable=True),
        sa.Column("utc_day", sa.Date(), nullable=False),
        sa.Column(
            "reserved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["briefing_run_id"], ["briefing_runs.id"]),
        sa.UniqueConstraint(
            "principal", "idempotency_key", name="uq_paid_ledger_principal_key"
        ),
    )
    op.create_index("ix_paid_ledger_utc_day", "briefing_paid_ledger", ["utc_day"])
    op.create_index(
        "ix_paid_ledger_principal_day",
        "briefing_paid_ledger",
        ["principal", "utc_day"],
    )
    op.create_index("ix_paid_ledger_status", "briefing_paid_ledger", ["status"])


def downgrade() -> None:
    # Reversible: drop the additive indexes and table only.
    op.drop_index("ix_paid_ledger_status", table_name="briefing_paid_ledger")
    op.drop_index("ix_paid_ledger_principal_day", table_name="briefing_paid_ledger")
    op.drop_index("ix_paid_ledger_utc_day", table_name="briefing_paid_ledger")
    op.drop_table("briefing_paid_ledger")
