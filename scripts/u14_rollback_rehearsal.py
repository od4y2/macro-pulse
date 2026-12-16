"""U14 rollback rehearsal (MAIN only, ISOLATED disposable copy — never dev/Neon).

Proves ops.alfred_history.rollback_import_batch removes EXACTLY what a batch
added and restores the pre-import panel store, and that it REFUSES altered data
(verification before any delete). Runs against a disposable database restored
from the post-import dump; the dev database is never touched here.

The disposable URL is derived from the local database_url() by swapping ONLY
the database name; the host is asserted loopback and the URL is never printed.

  # successful rollback (restore pre-import state):
  PYTHONPATH=src python scripts/u14_rollback_rehearsal.py \
    --database macropulse_u14_restore --mode rollback \
    --batch-keys u14-gdpc1-20261216a-rerun,u14-gdpc1-20261216a

  # refusal path (alter one manifest row, expect PersistError, nothing deleted):
  PYTHONPATH=src python scripts/u14_rollback_rehearsal.py \
    --database macropulse_u14_refuse --mode refuse \
    --batch-keys u14-gdpc1-20261216a
"""

from __future__ import annotations

import argparse
import sys
from contextlib import closing
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from sqlalchemy import text
from sqlalchemy.engine import make_url

from macropulse.connectors.persist import PersistError
from macropulse.db.base import database_url, make_engine, make_session_factory
from macropulse.db.models import NormalizedObservation, VintageImportBatch
from macropulse.ops.alfred_history import rollback_import_batch

_LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def _disposable_url(name: str) -> str:
    u = make_url(database_url()).set(database=name)
    if u.host is not None and u.host not in _LOOPBACK:
        raise SystemExit(
            f"REFUSED: non-local host {u.host!r} - rehearsal is local-only"
        )
    print(f"isolated rehearsal target: host={u.host or 'unix-socket'} db={u.database}")
    # render_as_string(hide_password=False): str(URL) masks the password as '***',
    # which would fail auth. The real URL is never printed (only host/db above).
    return u.render_as_string(hide_password=False)


def _store_state(session) -> dict:
    n = session.execute(text("SELECT count(*) FROM normalized_observations")).scalar()
    md5 = session.execute(
        text(
            "SELECT md5(string_agg(id::text || ':' || coalesce(value::text,'NULL'), "
            "',' ORDER BY id)) FROM normalized_observations"
        )
    ).scalar()
    cal = session.execute(text("SELECT count(*) FROM release_calendar")).scalar()
    raw = session.execute(
        text(
            "SELECT count(*) FROM raw_observations WHERE indicator_id='gdp_real_level_usa'"
        )
    ).scalar()
    batches = session.execute(
        text("SELECT count(*) FROM vintage_import_batches")
    ).scalar()
    return {
        "normalized_rows": n,
        "row_fingerprint": md5,
        "release_calendar_rows": cal,
        "gdpc1_raw_rows": raw,
        "batches": batches,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--database", required=True)
    p.add_argument("--mode", choices=["rollback", "refuse"], required=True)
    p.add_argument("--batch-keys", required=True, help="comma-separated, in order")
    args = p.parse_args(argv)
    keys = [k.strip() for k in args.batch_keys.split(",") if k.strip()]

    engine = make_engine(_disposable_url(args.database))
    factory = make_session_factory(engine)
    try:
        with closing(factory()) as session:
            print(f"before: {_store_state(session)}")
            if args.mode == "rollback":
                for key in keys:
                    res = rollback_import_batch(session, key)
                    print(f"rolled back {key}: {res}")
                after = _store_state(session)
                print(f"after: {after}")
                # Pre-import anchor: 8126 rows, md5 3dfa76d2..., 0 calendar, 0 GDPC1 raw.
                ok = (
                    after["normalized_rows"] == 8126
                    and after["row_fingerprint"] == "3dfa76d23b54c559f3c30236b47c7472"
                    and after["release_calendar_rows"] == 0
                    and after["gdpc1_raw_rows"] == 0
                    and after["batches"] == 0
                )
                print(f"PRE-IMPORT STATE RESTORED: {ok}")
                return 0 if ok else 1
            # refuse: alter one manifest-recorded row, expect PersistError, no delete.
            key = keys[0]
            batch = session.query(VintageImportBatch).filter_by(batch_key=key).one()
            rec = next(r for e in batch.manifest for r in e.get("inserted_rows", []))
            row = session.get(NormalizedObservation, rec["id"])
            original = float(row.value)
            row.value = original + 1.0  # alter the value (manifest mismatch)
            session.commit()
            before_n = session.execute(
                text("SELECT count(*) FROM normalized_observations")
            ).scalar()
            try:
                rollback_import_batch(session, key)
            except PersistError as exc:
                session.rollback()
                after_n = session.execute(
                    text("SELECT count(*) FROM normalized_observations")
                ).scalar()
                still = session.get(NormalizedObservation, rec["id"])
                refused = after_n == before_n and still is not None
                print(f"REFUSED as expected (PersistError): {exc}")
                print(f"nothing deleted: {refused} (rows {before_n} -> {after_n})")
                return 0 if refused else 1
            print("FAIL: rollback did NOT refuse altered data")
            return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
