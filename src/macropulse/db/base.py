"""Database engine and session management (unit S03).

The caller or environment supplies the target. Imports need no credentials.
"""

from __future__ import annotations

import os
import re

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import sessionmaker


def database_url() -> str:
    """Prefer managed configuration, then the standard environment variable."""
    for name in ("NEON_DATABASE_URL", "DATABASE_URL"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    raise RuntimeError("Set DATABASE_URL or NEON_DATABASE_URL before database access.")


def make_engine(url: str | None = None) -> Engine:
    """Create an engine; pooling is left to defaults so managed providers
    can inject their own pooler via the URL parameters.

    ``pool_pre_ping``: managed providers such as Neon suspend idle
    computes, which silently kills pooled connections; a pre-ping
    recycles a dead connection instead of surfacing an operational
    error to the next request.
    """
    resolved = database_url() if url is None else url.strip()
    if not resolved:
        raise RuntimeError("Supply a nonblank database URL.")
    return create_engine(resolved, future=True, pool_pre_ping=True)


def make_session_factory(engine: Engine):
    return sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False, future=True
    )


_LOCAL_TARGETS = {
    "local": (5432, "macropulse"),
    "restore": (5433, "restore"),
    "staging": (5435, "staging"),
}


def audit_target(role: str, value: str | None) -> str:
    """Pin U16 roles before driver creation, including libpq routing overrides."""
    raw = (value or "").strip()
    refused = f"REFUSED: missing or unsafe {role} database configuration"
    if any(os.getenv(k) for k in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")):
        raise SystemExit(refused)
    try:
        url = make_url(raw)
    except (ValueError, TypeError, ArgumentError):
        raise SystemExit(refused) from None
    if url.drivername != "postgresql+psycopg" or set(url.query) - {
        "sslmode",
        "channel_binding",
        "connect_timeout",
    }:
        raise SystemExit(refused)
    if role in _LOCAL_TARGETS:
        valid = (
            url.host in ("localhost", "127.0.0.1", "::1")
            and (url.port, url.database) == _LOCAL_TARGETS[role]
        )
    else:
        host = url.host or ""
        valid = (
            role in ("managed", "unpooled")
            and re.fullmatch(r"(?:[a-z0-9-]+\.)+neon\.tech", host)
            and (role != "unpooled" or "-pooler" not in host)
            and (
                url.port == 5432
                or (url.port is None and os.getenv("PGPORT", "") in ("", "5432"))
            )
            and url.database
            and url.query.get("sslmode") in ("require", "verify-ca", "verify-full")
        )
    if not valid:
        raise SystemExit(refused)
    return raw
