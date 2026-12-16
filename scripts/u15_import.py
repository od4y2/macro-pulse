"""U15 guarded local-DB snapshot import runner (MAIN agent only).

SAFETY: .env.local carries NEON_DATABASE_URL / DATABASE_URL (production Neon).
This runner loads NO env file, forces both DB URLs UNSET so database_url()
falls through to the LOCAL docker default, and asserts a loopback target BEFORE
any write. WB (NY.GDP.MKTP.KN) and BIS (WS_CBPOL) are keyless public services;
no credential is read, printed or passed. No DB URL, credential or raw payload
ever enters argv or any output.

It verifies the dev DB is at the U14 accepted baseline (the U15 preserved set -
every indicator EXCEPT the two new U15 series - is byte-identical: 8764 rows,
md5 f1690d1101d2ca5321f290d0af022137), seeds reference metadata (insert-if-
missing), then imports one current-vintage snapshot per (indicator, country)
via the tested ops.snapshot_import orchestrator (immutable batch manifest,
revision-diff idempotency, generic rollback). Per-series isolation: one failing
series never aborts the others. After import it re-verifies the preserved set
is UNCHANGED and reports sanitized counts.

Prerequisite (main, separate reviewed step): `alembic upgrade head` on the local
DB applies b7e3f1a9c2d4 (additive 'bis' enum value). This runner REFUSES if the
DB is not at that head or the preserved baseline does not match.

Usage:
  PYTHONPATH=src ~/venvs/mp-dev/bin/python scripts/u15_import.py --stamp 20261216a
  PYTHONPATH=src ~/venvs/mp-dev/bin/python scripts/u15_import.py --dry-run
  PYTHONPATH=src ~/venvs/mp-dev/bin/python scripts/u15_import.py \
      --indicators gdp_real_level --countries USA,CHN --stamp 20261216a
"""

from __future__ import annotations

import argparse
import os
import sys
from contextlib import closing
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from sqlalchemy import text
from sqlalchemy.engine import make_url

from macropulse.db.base import database_url, make_engine, make_session_factory
from macropulse.ops.refresh import (
    default_connector_factory,
    ensure_reference_data,
    plan_series,
)
from macropulse.ops.snapshot_import import import_snapshot

_LOOPBACK = {"localhost", "127.0.0.1", "::1"}
_U15_HEAD = "b7e3f1a9c2d4"
_NEW_INDICATORS = ("gdp_real_level", "policy_rate_international")
# The U15 preserved set is the ENTIRE U14 accepted store (every indicator except
# the two new U15 series). It must stay byte-identical before AND after import.
_PRESERVED_FILTER = "indicator_id NOT IN ('gdp_real_level','policy_rate_international')"
_PRESERVED_ROWS = 8764
_PRESERVED_MD5 = "f1690d1101d2ca5321f290d0af022137"
_MD5 = (
    "SELECT md5(string_agg(id::text || ':' || coalesce(value::text,'NULL'), "
    "',' ORDER BY id)) FROM normalized_observations"
)


def _assert_local(url: str) -> None:
    """Refuse any non-loopback target. Print ONLY host/db, never credentials."""
    u = make_url(url)
    host = u.host  # None => unix socket (local)
    if host is not None and host not in _LOOPBACK:
        raise SystemExit(f"REFUSED: non-local DB host {host!r} - import is local-only")
    if u.database != "macropulse":
        raise SystemExit(f"REFUSED: unexpected database {u.database!r}")
    print(f"local DB target confirmed: host={host or 'unix-socket'} db={u.database}")


def _preserved_state(session) -> tuple[int, str]:
    n = session.execute(
        text(f"SELECT count(*) FROM normalized_observations WHERE {_PRESERVED_FILTER}")
    ).scalar()
    md5 = session.execute(text(f"{_MD5} WHERE {_PRESERVED_FILTER}")).scalar()
    return n, md5


def _assert_baseline(session) -> None:
    head = session.execute(text("SELECT version_num FROM alembic_version")).scalar()
    if head != _U15_HEAD:
        raise SystemExit(
            f"REFUSED: alembic head {head!r} != {_U15_HEAD!r}; run `alembic upgrade head` first"
        )
    enum = [
        r[0]
        for r in session.execute(
            text(
                "SELECT enumlabel FROM pg_enum e JOIN pg_type t ON e.enumtypid=t.oid "
                "WHERE t.typname='source_system' ORDER BY e.enumsortorder"
            )
        )
    ]
    if "bis" not in enum:
        raise SystemExit(
            "REFUSED: source_system enum lacks 'bis'; migration not applied"
        )
    n, md5 = _preserved_state(session)
    if n != _PRESERVED_ROWS or md5 != _PRESERVED_MD5:
        raise SystemExit(
            f"REFUSED: preserved baseline mismatch (rows={n}, md5={md5}); "
            f"expected {_PRESERVED_ROWS}/{_PRESERVED_MD5} - existing data is not at the U14 anchor"
        )
    print(f"preserved baseline confirmed: rows={n} md5={md5} (U14 accepted store)")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--dry-run", action="store_true", help="plan only; fetch/write nothing"
    )
    p.add_argument("--indicators", default=",".join(_NEW_INDICATORS))
    p.add_argument(
        "--countries", default=None, help="comma-separated ISO3; default whole panel"
    )
    p.add_argument("--stamp", default=None, help="batch-key stamp; default UTC date")
    args = p.parse_args(argv)

    # Force production DB URLs unset so database_url() uses the local default.
    os.environ.pop("NEON_DATABASE_URL", None)
    os.environ.pop("DATABASE_URL", None)
    _assert_local(database_url())

    if args.stamp is None:
        from datetime import UTC, datetime

        args.stamp = datetime.now(UTC).strftime("%Y%m%d")
    indicators = [s.strip() for s in args.indicators.split(",") if s.strip()]
    countries = (
        [s.strip() for s in args.countries.split(",") if s.strip()]
        if args.countries
        else None
    )

    engine = make_engine(database_url())
    factory = make_session_factory(engine)
    rc = 0
    try:
        with closing(factory()) as session:
            targets = plan_series(indicators, countries)
            if args.dry_run:
                # Truly read-only: no reference seeding, no fetch, no write.
                print(f"planned {len(targets)} snapshot(s); stamp={args.stamp}")
                for t in targets:
                    print(
                        f"  DRY {t.indicator_id}/{t.country_iso3} [{t.system}:{t.code}]"
                    )
                print("dry run: no observations fetched, nothing written")
                return 0

            _assert_baseline(session)
            added = ensure_reference_data(session)
            print(f"reference data seeded: {added}")
            print(f"planned {len(targets)} snapshot(s); stamp={args.stamp}")

            inserted_total = 0
            failed: list[str] = []
            for t in targets:
                key = f"u15-{t.indicator_id}-{t.country_iso3}-{args.stamp}"
                try:
                    res = import_snapshot(
                        session, t, default_connector_factory, batch_key=key
                    )
                    inserted_total += res.n_rows_inserted
                    print(
                        f"  OK {t.indicator_id}/{t.country_iso3}: "
                        f"points={res.n_points_fetched} inserted={res.n_rows_inserted} "
                        f"skipped={res.n_rows_skipped_duplicate} raw={res.n_raw_archived}"
                    )
                except Exception as exc:  # noqa: BLE001 - per-series isolation: one failing series never aborts the others
                    failed.append(f"{t.indicator_id}/{t.country_iso3}")
                    print(
                        f"  FAILED {t.indicator_id}/{t.country_iso3}: {type(exc).__name__}: {exc}"
                    )
                    rc = 1

            # Post-import: the preserved set MUST be byte-identical to the baseline.
            n, md5 = _preserved_state(session)
            preserved_ok = n == _PRESERVED_ROWS and md5 == _PRESERVED_MD5
            print(
                f"preserved set after import: rows={n} md5={md5} UNCHANGED={preserved_ok}"
            )
            new_counts = {
                ind: session.execute(
                    text(
                        "SELECT count(*) FROM normalized_observations WHERE indicator_id=:i"
                    ),
                    {"i": ind},
                ).scalar()
                for ind in _NEW_INDICATORS
            }
            print(
                f"new U15 rows: {new_counts}; total inserted this run={inserted_total}"
            )
            if failed:
                print(f"failed series ({len(failed)}): {failed}")
            if not preserved_ok:
                print("FAIL: preserved set changed - existing data was altered")
                rc = 1
            return rc
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
