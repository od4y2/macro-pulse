"""u14 vintage_import_batches

Revision ID: f2a9c4e71b38
Revises: c9af6b543047
Create Date: 2026-12-16 07:05:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f2a9c4e71b38"
down_revision: str | None = "c9af6b543047"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Additive only (U14): the immutable provenance record for a deliberate
    # ALFRED vintage-chain import. No existing table is altered.
    op.create_table(
        "vintage_import_batches",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("batch_key", sa.String(length=120), nullable=False),
        sa.Column("indicator_id", sa.String(length=64), nullable=False),
        sa.Column("country_iso3", sa.String(length=3), nullable=False),
        sa.Column("source_system", sa.String(length=20), nullable=False),
        sa.Column("source_code", sa.String(length=64), nullable=False),
        sa.Column("observation_start", sa.Date(), nullable=True),
        sa.Column("observation_end", sa.Date(), nullable=True),
        sa.Column("vintage_start", sa.Date(), nullable=False),
        sa.Column("vintage_end", sa.Date(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("n_vintages_fetched", sa.Integer(), nullable=False),
        sa.Column("n_points_fetched", sa.Integer(), nullable=False),
        sa.Column("n_rows_inserted", sa.Integer(), nullable=False),
        sa.Column("n_rows_skipped_duplicate", sa.Integer(), nullable=False),
        sa.Column("n_raw_archived", sa.Integer(), nullable=False),
        sa.Column("n_release_calendar_entries", sa.Integer(), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_key", name="uq_vintage_import_batch_key"),
    )


def downgrade() -> None:
    # Reversible: drop the additive table only.
    op.drop_table("vintage_import_batches")
