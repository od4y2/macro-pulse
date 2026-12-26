"""Fence manual and scheduled refreshes across commits and poolers."""

import sqlalchemy as sa

from alembic import op

revision = "ae410002"
down_revision = "ae410001"


def upgrade():
    op.create_table(
        "refresh_lease",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("epoch", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("refresh_lease")
