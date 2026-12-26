"""Version the query dataset in the same transaction as its writes."""

import sqlalchemy as sa

from alembic import op
from macropulse.db.revision import TABLES_V1, install_v1

revision = "ae410003"
down_revision = "ae410002"


def upgrade():
    op.create_table(
        "dataset_generation",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("generation", sa.BigInteger(), nullable=False),
        sa.Column("namespace", sa.String(36), nullable=False),
    )
    install_v1(op.execute)


def downgrade():
    for table in TABLES_V1:
        for verb in ("INSERT", "UPDATE", "DELETE", "TRUNCATE"):
            op.execute(f"DROP TRIGGER dataset_{verb} ON {table}")
    op.execute("DROP FUNCTION bump_dataset_v1()")
    op.drop_table("dataset_generation")
