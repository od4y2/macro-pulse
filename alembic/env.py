"""Alembic environment (unit S03).

Online migrations require DATABASE_URL. Offline SQL needs only the dialect.
"""

from __future__ import annotations

import os

from sqlalchemy import engine_from_config, pool

from alembic import context
from macropulse.db.models import Base

config = context.config

url = os.environ.get("DATABASE_URL", "").strip()
if url:
    # ConfigParser interprets percent escapes even in encoded user info.
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
elif not context.is_offline_mode():
    raise RuntimeError("Set DATABASE_URL before running online migrations.")

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url") if url else None,
        dialect_name="postgresql",
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # Never redirect a local migration to an inherited managed database URL.
    managed = os.environ.get("NEON_DATABASE_URL")
    if managed and managed != config.get_main_option("sqlalchemy.url"):
        raise RuntimeError(
            "Ambiguous migration target. Unset NEON_DATABASE_URL for local work "
            "or explicitly set DATABASE_URL to the same target URL."
        )
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
