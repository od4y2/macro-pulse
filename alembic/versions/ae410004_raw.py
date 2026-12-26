"""Store one response per retrieval. Leave old JSON archives intact."""

import sqlalchemy as sa

from alembic import op

revision = "ae410004"
down_revision = "ae410003"


def upgrade():
    op.create_table(
        "raw_responses",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.add_column(
        "raw_observations",
        sa.Column("response_id", sa.BigInteger(), sa.ForeignKey("raw_responses.id")),
    )
    op.create_index(
        "ix_raw_observations_response_id", "raw_observations", ["response_id"]
    )


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM raw_responses) THEN
        RAISE EXCEPTION 'Keep raw responses for recovery'; END IF; END $$""")
    op.drop_column("raw_observations", "response_id")
    op.drop_table("raw_responses")
