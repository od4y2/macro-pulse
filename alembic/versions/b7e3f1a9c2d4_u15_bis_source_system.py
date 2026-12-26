"""u15 bis source_system enum value

Revision ID: b7e3f1a9c2d4
Revises: f2a9c4e71b38
Create Date: 2026-12-16 09:00:00.000000

Additive only (U15): the BIS international policy-rate pilot adds 'bis' to the
source_system enum (catalog.SOURCE_SYSTEMS). No existing value, table or row is
altered. PostgreSQL has no ALTER TYPE ... DROP VALUE, so the downgrade is a
documented no-op: the additive value is harmless and retained (recreating the
type to remove it would be a destructive migration, which the contract forbids).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b7e3f1a9c2d4"
down_revision: str | None = "f2a9c4e71b38"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # IF NOT EXISTS keeps the migration idempotent. PG 12+ permits ADD VALUE
    # inside a transaction so long as the new value is not USED in the same
    # transaction; this migration only adds it (the import uses it later).
    op.execute("ALTER TYPE source_system ADD VALUE IF NOT EXISTS 'bis'")


def downgrade() -> None:
    # No-op: PostgreSQL cannot drop a single enum value without recreating the
    # type (destructive, forbidden). 'bis' is additive and unused after a code
    # rollback; existing fred/world_bank/ilostat data is untouched.
    pass
