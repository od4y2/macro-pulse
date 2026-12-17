"""r04 dataset_generation

Revision ID: c3d4e5f6a7b8
Revises: a1b2c3d4e5f6
Create Date: 2026-12-17 11:40:00.000000

R04 (audit A4/E4): additive snapshot-revision mechanism. ONE new side-table
``dataset_generation`` (single row id=1, monotonic BigInteger generation,
updated_at), seeded at generation 0, plus a PL/pgSQL bump function and
statement-level AFTER INSERT/UPDATE/DELETE/TRUNCATE triggers on the ten
dataset tables. Triggers fire in the SAME writer transaction, so a
committed write always advances the generation before any later reader can
observe the new rows; deletes/truncation are covered too. Operational audit
tables (refresh_runs, briefing_runs, briefing_claims, briefing_paid_ledger)
are deliberately EXCLUDED: they change no research row.

Additive-only: no existing table/column/constraint/index is altered.
PostgreSQL gets the function + triggers; other dialects (SQLite test
databases) get the bare table + seed only, and readers tolerate a missing
seed row as generation 0. The DDL constants below are importable so tests
and the migration rehearsal install the SHIPPED mechanism rather than a
re-implementation. downgrade() is the exact reversal (triggers, function,
table). Verified ONLY in the disposable refactor cluster (never applied to
a pre-existing environment; separate authorization required for that).

Compatibility/locking: concurrent writers serialize on the single
generation row (row lock); increments are monotonic per committed
transaction. Writers touching overlapping rows in different orders may
deadlock under contention (standard PostgreSQL resolution aborts one;
retryable) — documented residual. Old clients are unaffected: no wire
shape changes here; the API layer (api/snapshot.py) adds headers/endpoints.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: str | None = "a1b2c3d4e5f6"
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

# The ten dataset tables whose writes advance the generation (research data
# and its catalog/provenance). Operational audit tables are NOT listed.
TRIGGER_TABLES: tuple[str, ...] = (
    "countries",
    "indicators",
    "source_catalog",
    "release_calendar",
    "raw_observations",
    "normalized_observations",
    "derived_metrics",
    "metric_versions",
    "data_quality_flags",
    "vintage_import_batches",
)

SEED_ROW_SQL = "INSERT INTO dataset_generation (id, generation) VALUES (1, 0)"

BUMP_FUNCTION_SQL = """
CREATE FUNCTION bump_dataset_generation() RETURNS trigger AS $$
BEGIN
    UPDATE dataset_generation
       SET generation = generation + 1,
           updated_at = now()
     WHERE id = 1;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql
"""


def trigger_sql(table: str) -> str:
    """Statement-level trigger DDL for one dataset table (shipped mechanism)."""
    return (
        f"CREATE TRIGGER trg_{table}_dataset_generation "
        f"AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON {table} "
        f"FOR EACH STATEMENT EXECUTE FUNCTION bump_dataset_generation()"
    )


def upgrade() -> None:
    op.create_table(
        "dataset_generation",
        sa.Column("id", sa.Integer(), nullable=False, autoincrement=False),
        sa.Column("generation", sa.BigInteger(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute(SEED_ROW_SQL)
    if op.get_bind().dialect.name == "postgresql":
        op.execute(BUMP_FUNCTION_SQL)
        for table in TRIGGER_TABLES:
            op.execute(trigger_sql(table))


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table in TRIGGER_TABLES:
            op.execute(
                f"DROP TRIGGER IF EXISTS trg_{table}_dataset_generation ON {table}"
            )
        op.execute("DROP FUNCTION IF EXISTS bump_dataset_generation()")
    op.drop_table("dataset_generation")
