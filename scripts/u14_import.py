"""U14 guarded local-DB import runner (MAIN agent only).

SAFETY: .env.local carries NEON_DATABASE_URL / DATABASE_URL (production Neon).
This runner loads ONLY FRED_API_KEY from it, forces both DB URLs UNSET so
database_url() falls through to the LOCAL docker default, and asserts a
loopback target BEFORE any write. The key never enters argv or any output;
no credentials, DB URLs or raw payloads are printed.

It seeds reference metadata (the new indicator, insert-if-missing) then
delegates to the tested alfred_history CLI, which builds its own engine on the
same local target. The dry-run still performs ZERO observation/raw/calendar/
batch writes (reference-metadata seeding is a distinct, idempotent step the
engine's indicator-existence precondition requires).

Usage (main, after `alembic upgrade head` on the local DB):
  PYTHONPATH=src ~/venvs/mp-dev/bin/python scripts/u14_import.py \
    --series-id GDPC1 --indicator gdp_real_level_usa --country USA \
    --release-id 53 --vintage-start 2023-01-01 --vintage-end 2026-12-16 \
    --observation-start 2023-01-01 --batch-key u14-gdpc1-<stamp> \
    --include-latest-full-history [--dry-run]
"""

from __future__ import annotations

import os
import sys
from contextlib import closing
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from sqlalchemy.engine import make_url

from macropulse.db.base import database_url, make_engine, make_session_factory
from macropulse.ops import alfred_history
from macropulse.ops.refresh import ensure_reference_data

_LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def _load_fred_key_only(path: str = ".env.local") -> None:
    """Load ONLY FRED_API_KEY; explicitly ignore every other key (esp. any
    *DATABASE_URL*, which would redirect the import to production)."""
    if not os.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            if key.strip() == "FRED_API_KEY":
                os.environ.setdefault("FRED_API_KEY", value.strip())


def _assert_local(url: str) -> None:
    """Refuse any non-loopback target. Print ONLY host/db, never credentials."""
    u = make_url(url)
    host = u.host  # None => unix socket (local)
    if host is not None and host not in _LOOPBACK:
        raise SystemExit(f"REFUSED: non-local DB host {host!r} - import is local-only")
    if u.database != "macropulse":
        raise SystemExit(f"REFUSED: unexpected database {u.database!r}")
    print(f"local DB target confirmed: host={host or 'unix-socket'} db={u.database}")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    _load_fred_key_only()
    # Force production DB URLs unset so database_url() uses the local default.
    os.environ.pop("NEON_DATABASE_URL", None)
    os.environ.pop("DATABASE_URL", None)
    if "FRED_API_KEY" not in os.environ:
        raise SystemExit("missing_config: FRED_API_KEY not available")

    # Guard the EFFECTIVE url the CLI will use (--db-url override or default).
    effective = (
        argv[argv.index("--db-url") + 1] if "--db-url" in argv else database_url()
    )
    _assert_local(effective)

    # Seed reference metadata (the new indicator) on the local DB. Idempotent
    # insert-if-missing; required by the engine's indicator-existence check.
    engine = make_engine(database_url())
    factory = make_session_factory(engine)
    with closing(factory()) as session:
        added = ensure_reference_data(session)
    engine.dispose()
    print(f"reference data seeded: {added}")

    # Delegate to the tested CLI (own engine/session on the same local target).
    return alfred_history.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
