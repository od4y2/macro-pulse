"""Current visibility and append-only publication history."""

import sqlalchemy as sa

from alembic import op

revision = "ae410001"
down_revision = "b7e3f1a9c2d4"


def upgrade():
    op.add_column(
        "derived_metrics",
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "metric_publications",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("metric_key", sa.String(64), nullable=False),
        sa.Column("country_iso3", sa.String(3), nullable=False),
        sa.Column("period", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM metric_publications)
        OR EXISTS(SELECT FROM derived_metrics WHERE NOT published) THEN
        RAISE EXCEPTION 'Publication history or hidden rows present. Keep this schema'; END IF; END $$""")
    op.drop_table("metric_publications")
    op.drop_column("derived_metrics", "published")
