"""Sanitized database sentinel panel (U16.2 requirement 6).

Builds a NON-SECRET identity dict for the database an engine points at, so
local / staging / website evidence can be distinguished by branch metadata
rather than by a matching fingerprint alone. Read-only: the only statements
executed are SELECTs; nothing is ever written to any database.

Sanitization contract:
- NEVER includes passwords, usernames, connection URLs or full host names.
- The host is reduced to its LAST 12 characters (``host_tail``); a Neon
  branch host therefore never appears in full.
- ``alias`` (env ``MACROPULSE_DB_ALIAS``, default ``"local-dev"``) and
  ``branch`` (env ``MACROPULSE_NEON_BRANCH``, default ``""``) are optional
  NON-SECRET labels supplied by the operator.

Fields:
- ``alias``, ``branch``, ``host_tail``, ``dbname`` are always present.
- ``alembic_head`` (the stamped ``alembic_version``), the
  ``normalized_observations`` row count and ``preserved_md5`` are included
  only when cheaply available; each is OMITTED otherwise (missing table,
  non-PostgreSQL dialect, query failure). ``preserved_md5`` reuses the U16
  acceptance definition: md5 over ``id:value`` pairs ordered by id for the
  preserved subset (every indicator except the two U15 series).
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

# Same preserved-subset definition as scripts/u16_acceptance.py (U16 anchor).
_PRESERVED_FILTER = "indicator_id NOT IN ('gdp_real_level','policy_rate_international')"
_PRESERVED_MD5_SQL = (
    "SELECT md5(string_agg(id::text || ':' || coalesce(value::text,'NULL'), "
    "',' ORDER BY id)) FROM normalized_observations "
    f"WHERE {_PRESERVED_FILTER}"
)
_HOST_TAIL_LEN = 12


def _try_scalar(conn, sql: str):
    """One read-only probe; a failure (e.g. missing table) omits the field.

    The rollback keeps the connection usable for the next probe on
    PostgreSQL, where a failed statement aborts the open transaction.
    """
    try:
        return conn.execute(text(sql)).scalar()
    except SQLAlchemyError:
        conn.rollback()
        return None


def build_sentinel(engine: Engine, env: Mapping[str, str] | None = None) -> dict:
    """Return the sanitized sentinel dict for ``engine`` (read-only).

    ``env`` defaults to ``os.environ``; pass an explicit mapping to keep the
    call pure/testable. Only non-secret fields are ever emitted.
    """
    env = os.environ if env is None else env
    url = engine.url  # never str(url): it can embed credentials
    host = url.host or ""
    sentinel: dict = {
        "alias": env.get("MACROPULSE_DB_ALIAS", "local-dev"),
        "branch": env.get("MACROPULSE_NEON_BRANCH", ""),
        "host_tail": host[-_HOST_TAIL_LEN:] if host else "",
        "dbname": url.database or "",
    }
    with engine.connect() as conn:
        head = _try_scalar(conn, "SELECT version_num FROM alembic_version")
        if head:
            sentinel["alembic_head"] = str(head)
        count = _try_scalar(conn, "SELECT count(*) FROM normalized_observations")
        if count is not None:
            sentinel["normalized_observations"] = int(count)
        # md5/string_agg are PostgreSQL functions; elsewhere (or on any
        # failure) the fingerprint is omitted rather than guessed.
        if engine.dialect.name == "postgresql":
            preserved = _try_scalar(conn, _PRESERVED_MD5_SQL)
            if preserved:
                sentinel["preserved_md5"] = str(preserved)
    return sentinel


def configured_sentinel() -> dict:
    """Inspect only the local process configuration on an explicit operator action."""
    from macropulse.db.base import make_engine

    engine = make_engine()
    try:
        return build_sentinel(engine)
    finally:
        engine.dispose()
