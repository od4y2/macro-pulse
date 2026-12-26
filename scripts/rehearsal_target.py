"""Restrict the destructive U14/U15 rehearsals to their named local copies."""

from __future__ import annotations

import os

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from macropulse.db.base import database_url

_TARGETS = {
    ("u14", "rollback"): "macropulse_u14_restore",
    ("u14", "refuse"): "macropulse_u14_refuse",
    ("u15", "rollback"): "macropulse_u15_restore",
    ("u15", "refuse"): "macropulse_u15_refuse",
}


def rehearsal_url(unit: str, mode: str, name: str) -> str:
    expected = _TARGETS.get((unit, mode))
    if not expected or name != expected:
        raise SystemExit("REFUSED: select the documented copy for this unit and mode")
    if any(os.getenv(key) for key in ("PGSERVICE", "PGHOSTADDR", "NEON_DATABASE_URL")):
        raise SystemExit("REFUSED: unset PGSERVICE, PGHOSTADDR and NEON_DATABASE_URL")
    try:
        url = make_url(database_url())
    except (ArgumentError, ValueError):
        raise SystemExit("REFUSED: invalid local database URL") from None
    if (
        url.drivername not in {"postgresql", "postgresql+psycopg"}
        or url.host not in {"localhost", "127.0.0.1", "::1"}
        or not url.port
        or url.query
        or url.database == expected
    ):
        raise SystemExit(
            "REFUSED: expected a local PostgreSQL URL with explicit port, "
            "no query overrides and a separate rehearsal copy"
        )
    host = "127.0.0.1" if url.host == "localhost" else url.host
    print(f"isolated rehearsal target: host={host} port={url.port} db={expected}")
    return url.set(host=host, database=expected).render_as_string(hide_password=False)
