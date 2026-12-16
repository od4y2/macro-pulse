"""Deliberate ALFRED vintage-chain import (unit U14).

A NEW historical-ingestion path, distinct from the scheduled refresh
(``ops.refresh``). Where refresh stores a revision-diff (a normalized row is
born only when a period is first observed or its value CHANGED), this layer
stores EVERY vintage snapshot of every period in the window - including
same-value vintages. That is a deliberate deviation: U14 must annotate a
republication with an unchanged value as a genuine zero revision, so the
same-value snapshot is evidence and is kept, never diffed away.

Four date kinds stay separate (never conflated):
- ``period``: the observation quarter;
- ``vintage``: the ALFRED ``realtime_start`` visibility date of the snapshot;
- ``release_time``: the CONFIRMED public publication DATE when the vintage
  falls on an official FRED release-calendar date, else the disclosed
  retrieval proxy (archive-only, excluded from official replay);
- ``retrieval_time``: the actual fetch instant.

Confirmed-release convention: the provider calendar publishes DATES, not
timestamps. A confirmed vintage's ``release_time`` is the vintage DATE at
midnight UTC (``dataclasses.replace`` on the normalized record; the S06
normalize retrieval-proxy contract itself is untouched). ``release_time !=
retrieval_time`` then makes the unchanged U10 replay engine treat it as a
confirmed public release automatically. No time-of-day is ever fabricated.

Idempotency anchor: ``uq_observation_identity`` (indicator_id, country_iso3,
period, vintage, source_id). A re-run uses a NEW ``batch_key`` and SKIPS
existing identities (counted), never updates or deletes a stored row.

Safety: one transaction per vintage (raw archive written FIRST, commits with
the vintage); a failing vintage rolls back ITS transaction only, marks the
batch failed and re-raises - earlier vintages stay committed (honest partial
archive). The finished batch counts + manifest are the immutable provenance
record. ``rollback_import_batch`` is a RECOVERY REHEARSAL for an ISOLATED
copy: it removes exactly the manifest-recorded rows and refuses altered data.

Run (main exports the local DB URL explicitly; this module loads no env
files): ``python -m macropulse.ops.alfred_history --series-id GDPC1
--indicator gdp_real_level_usa --country USA --release-id 53
--vintage-start 2023-01-01 --vintage-end 2026-12-16
--observation-start 2023-01-01 --batch-key KEY
[--include-latest-full-history] [--dry-run] [--db-url URL]``.
Exit codes: 0 succeeded, 2 failed. Prints sanitized counts only.
"""

from __future__ import annotations

import argparse
import hashlib
import time
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime

import httpx
from sqlalchemy.exc import SQLAlchemyError

from macropulse.connectors.base import ConnectorError
from macropulse.connectors.fred import FredConnector
from macropulse.connectors.persist import PersistError, persist_raw_series
from macropulse.db.base import database_url, make_engine, make_session_factory
from macropulse.db.models import (
    Country,
    Indicator,
    NormalizedObservation,
    RawObservation,
    ReleaseCalendarEntry,
    SourceCatalogEntry,
    VintageImportBatch,
)
from macropulse.ops.retry import DEFAULT_RETRY_POLICY, SleepFn, fetch_with_retries
from macropulse.ops.runs import FAILURE_REASONS
from macropulse.pipeline.normalize import (
    NormalizationError,
    normalize_series,
    persist_normalized,
)

# Closed batch lifecycle (drift fails tests): running -> succeeded | failed.
BATCH_STATUSES: tuple[str, ...] = ("running", "succeeded", "failed")

# Failure categories reuse the S17 closed vocabulary (ops.runs.FAILURE_REASONS).
_EXIT_CODES = {"succeeded": 0, "failed": 2}


@dataclass(frozen=True)
class VintageFetchPlan:
    """One planned vintage snapshot; ``confirmed_release`` == vintage iff the
    vintage falls on an official release-calendar date, else None (the
    snapshot stays archive-only). Pure plan item - no I/O."""

    vintage: date
    confirmed_release: date | None


@dataclass(frozen=True)
class ImportResult:
    """The auditable outcome of one import (or dry run). Counts are sanitized
    provenance; ``per_vintage`` carries the per-vintage manifest records."""

    batch_key: str
    dry_run: bool
    planned_vintages: int
    n_vintages_fetched: int = 0
    n_points_fetched: int = 0
    n_rows_inserted: int = 0
    n_rows_skipped_duplicate: int = 0
    n_raw_archived: int = 0
    n_release_calendar_entries: int = 0
    per_vintage: tuple[dict, ...] = ()
    failed_vintage: date | None = None


def plan_vintage_import(
    vintage_dates: list[date],
    release_dates: list[date],
    observation_start: date | None,
    observation_end: date | None,
) -> list[VintageFetchPlan]:
    """PURE plan: ascending, deduped vintages mapped to confirmed releases.

    ``confirmed_release`` == the vintage date iff it is an official release
    date, else None. ``observation_start``/``observation_end`` are accepted
    for signature symmetry with the import call; the vintage plan itself is
    independent of observation bounds (those restrict each fetch's periods,
    not which vintages exist). No I/O, no clock - deterministic as data.
    """
    release_set = set(release_dates)
    return [
        VintageFetchPlan(
            vintage=vintage,
            confirmed_release=vintage if vintage in release_set else None,
        )
        for vintage in sorted(set(vintage_dates))
    ]


def _midnight_utc(day: date) -> datetime:
    """The date-precision storage convention: midnight UTC of a date."""
    return datetime(day.year, day.month, day.day, tzinfo=UTC)


def _in_window(period: date, start: date | None, end: date | None) -> bool:
    return (start is None or period >= start) and (end is None or period <= end)


def _calendar_notes(release_id: int, vintage: date) -> str:
    """Documented release_calendar convention (never claims a timestamp)."""
    return (
        f"FRED release {release_id} official calendar date {vintage.isoformat()}: "
        "first confirmed vintage for this period in the imported chain. "
        "Date precision only - the provider calendar publishes dates, not "
        "timestamps; stored at midnight UTC and replayed at UTC-day "
        "granularity. scheduled_release == actual_release: the provider lists "
        "one official calendar date per event; no separate announcement "
        "record is held."
    )


def _failure_category(exc: BaseException) -> str:
    """Classify a vintage failure into the closed S17 reason vocabulary."""
    if isinstance(exc, ConnectorError) and str(exc).startswith("no_api_key"):
        return "no_api_key"
    if isinstance(exc, (ConnectorError, httpx.TransportError)):
        return "fetch_failed"
    if isinstance(exc, NormalizationError):
        return "normalization_error"
    if isinstance(exc, (PersistError, SQLAlchemyError)):
        return "persist_error"
    return "unknown"


def _manifest_row(row: NormalizedObservation) -> dict:
    """Exact per-row provenance recorded for the recovery-rehearsal rollback."""
    return {
        "id": row.id,
        "period": row.period.isoformat(),
        "vintage": row.vintage.isoformat(),
        "value": None if row.value is None else float(row.value),
        "missing_reason": row.missing_reason,
        "release_time": row.release_time.isoformat(),
        "retrieval_time": row.retrieval_time.isoformat(),
    }


def import_vintage_chain(
    session,
    connector,
    *,
    indicator_id: str,
    country_iso3: str,
    series_id: str,
    release_id: int,
    vintage_start: date,
    vintage_end: date,
    observation_start: date | None = None,
    observation_end: date | None = None,
    batch_key: str,
    include_latest_full_history: bool = False,
    dry_run: bool = False,
    sleep: SleepFn = time.sleep,
    progress: Callable[[dict], None] | None = None,
) -> ImportResult:
    """Import the ALFRED vintage chain for one series into the governed store.

    Pinned behavior (see module docstring): reference data must already
    exist; metadata is fetched read-only to build the plan; ``dry_run``
    fetches NO observations and writes NOTHING (returns the plan + zeros);
    a duplicate ``batch_key`` is refused BEFORE any fetch (immutable batches);
    each vintage commits in ONE transaction (raw first), a failing vintage
    rolls back only itself and marks the batch failed; confirmed vintages get
    ``release_time`` = the vintage DATE; existing identities are skipped,
    never updated; release_calendar is insert-if-missing for confirmed
    periods WITHIN the observation window (full-history backfill periods get
    normalized rows but no fabricated first-release date).
    """
    if not batch_key or not batch_key.strip():
        raise ValueError("batch_key must be non-empty")
    if vintage_start > vintage_end:
        raise ValueError("vintage_start must be <= vintage_end")
    if (
        observation_start is not None
        and observation_end is not None
        and observation_start > observation_end
    ):
        raise ValueError("observation_start must be <= observation_end")

    # 1. Reference data is seeded deliberately (by main); never invented here.
    indicator = session.get(Indicator, indicator_id)
    if indicator is None:
        raise PersistError(f"indicator {indicator_id!r} not registered")
    if session.get(Country, country_iso3) is None:
        raise PersistError(f"country {country_iso3!r} not registered")
    frequency = indicator.frequency

    # 4 (early). Immutable batches: one key, one run. Refuse a duplicate BEFORE
    # any fetch; a re-run uses a NEW key and skips existing identities.
    if (
        session.query(VintageImportBatch).filter_by(batch_key=batch_key).one_or_none()
        is not None
    ):
        raise PersistError(
            f"batch_key {batch_key!r} already used; batches are immutable - "
            "re-run with a NEW key (existing identities are skipped)"
        )

    # 2. Read-only metadata -> the confirmed-release map and the vintage plan.
    release_dates = fetch_with_retries(
        lambda: connector.fetch_release_dates(
            release_id, realtime_start=vintage_start, realtime_end=vintage_end
        ),
        DEFAULT_RETRY_POLICY,
        sleep,
    ).series
    vintage_dates = fetch_with_retries(
        lambda: connector.fetch_vintage_dates(
            series_id, realtime_start=vintage_start, realtime_end=vintage_end
        ),
        DEFAULT_RETRY_POLICY,
        sleep,
    ).series
    window_vintages = [v for v in vintage_dates if vintage_start <= v <= vintage_end]
    plan = plan_vintage_import(
        window_vintages, release_dates, observation_start, observation_end
    )

    # 3. Dry run: no observation fetch, no write. Return the plan + zeros.
    if dry_run:
        return ImportResult(
            batch_key=batch_key,
            dry_run=True,
            planned_vintages=len(plan),
        )

    # 4. Create the running batch row (durable before fetching: a crash leaves
    # an inspectable trail, mirroring ops.runs.start_run).
    batch = VintageImportBatch(
        batch_key=batch_key,
        indicator_id=indicator_id,
        country_iso3=country_iso3,
        source_system="fred",
        source_code=series_id,
        observation_start=observation_start,
        observation_end=observation_end,
        vintage_start=vintage_start,
        vintage_end=vintage_end,
        started_at=datetime.now(UTC),
        status="running",
        manifest=[],
    )
    session.add(batch)
    try:
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        raise PersistError(f"batch_key {batch_key!r} already used (immutable)") from exc

    # Fetch specs: each planned vintage, plus optionally ONE full-history fetch
    # at the LATEST vintage (no observation bounds). The calendar rule always
    # uses the import's declared observation window, never the fetch bounds.
    specs: list[tuple[date, date | None, date | None, date | None]] = [
        (item.vintage, item.confirmed_release, observation_start, observation_end)
        for item in plan
    ]
    if include_latest_full_history and plan:
        latest = plan[-1]
        specs.append((latest.vintage, latest.confirmed_release, None, None))

    entries: list[dict] = []
    for vintage, confirmed_release, fetch_obs_start, fetch_obs_end in specs:
        try:
            series = fetch_with_retries(
                lambda v=vintage, fs=fetch_obs_start, fe=fetch_obs_end: (
                    connector.fetch_series(
                        series_id,
                        country_iso3,
                        fs,
                        fe,
                        realtime_start=v,
                        realtime_end=v,
                    )
                ),
                DEFAULT_RETRY_POLICY,
                sleep,
            ).series

            # Raw archive FIRST (the fetch DID happen); commits with the vintage.
            raw_rows = persist_raw_series(session, series, indicator_id)
            source_id = (
                session.query(SourceCatalogEntry)
                .filter_by(system="fred", code=series_id, role="primary")
                .one()
                .id
            )

            records = normalize_series(series, indicator_id, frequency=frequency)
            # Confirmed vintage: release_time = the vintage DATE (midnight UTC
            # via replace; normalize's retrieval-proxy contract is untouched).
            if confirmed_release is not None:
                records = [replace(r, release_time=vintage) for r in records]

            # Idempotency: drop identities already stored; NEVER update/delete.
            existing_periods = {
                row.period
                for row in session.query(NormalizedObservation.period).filter_by(
                    indicator_id=indicator_id,
                    country_iso3=country_iso3,
                    source_id=source_id,
                    vintage=vintage,
                )
            }
            fresh = [r for r in records if r.period not in existing_periods]
            skipped = len(records) - len(fresh)
            inserted_rows = persist_normalized(session, fresh, source_id)

            # release_calendar insert-if-missing: confirmed periods whose FIRST
            # confirmed vintage is this one (ascending import + entry-missing
            # guard). Backfill periods outside the observation window get NO
            # entry - their true first-release date is not evidenced here.
            calendar_entries: list[ReleaseCalendarEntry] = []
            if confirmed_release is not None:
                for period in sorted({r.period for r in records}):
                    if not _in_window(period, observation_start, observation_end):
                        continue
                    already = (
                        session.query(ReleaseCalendarEntry)
                        .filter_by(
                            source_system="fred",
                            country_iso3=country_iso3,
                            indicator_id=indicator_id,
                            reference_period=period,
                        )
                        .one_or_none()
                    )
                    if already is not None:
                        continue
                    entry = ReleaseCalendarEntry(
                        source_system="fred",
                        country_iso3=country_iso3,
                        indicator_id=indicator_id,
                        reference_period=period,
                        scheduled_release=_midnight_utc(vintage),
                        actual_release=_midnight_utc(vintage),
                        notes=_calendar_notes(release_id, vintage),
                    )
                    session.add(entry)
                    calendar_entries.append(entry)

            session.flush()  # assign ids before recording the manifest
            entries.append(
                {
                    "vintage": vintage.isoformat(),
                    "confirmed_release": (
                        confirmed_release.isoformat()
                        if confirmed_release is not None
                        else None
                    ),
                    "points": len(series.points),
                    "inserted": len(inserted_rows),
                    "skipped": skipped,
                    "raw_rows": len(raw_rows),
                    "payload_sha256": hashlib.sha256(
                        series.raw_payload.encode("utf-8")
                    ).hexdigest(),
                    "inserted_rows": [_manifest_row(r) for r in inserted_rows],
                    "raw_row_ids": [r.id for r in raw_rows],
                    "calendar_entry_ids": [c.id for c in calendar_entries],
                }
            )

            # Batch progress commits WITH the vintage (one transaction).
            batch.n_vintages_fetched += 1
            batch.n_points_fetched += len(series.points)
            batch.n_rows_inserted += len(inserted_rows)
            batch.n_rows_skipped_duplicate += skipped
            batch.n_raw_archived += len(raw_rows)
            batch.n_release_calendar_entries += len(calendar_entries)
            batch.manifest = list(entries)
            session.commit()
            if progress is not None:
                progress(entries[-1])
        except Exception as exc:
            # Roll back THIS vintage only; earlier vintages stay committed.
            session.rollback()
            category = _failure_category(exc)
            if category not in FAILURE_REASONS:  # closed vocabulary guard
                category = "unknown"
            batch.status = "failed"
            batch.finished_at = datetime.now(UTC)
            batch.manifest = list(entries)
            batch.manifest.append(
                {
                    "vintage": vintage.isoformat(),
                    "status": "failed",
                    "category": category,
                    "detail": str(exc),
                }
            )
            batch.notes = f"failed at vintage {vintage.isoformat()}: {category}"
            session.commit()
            raise

    # 7. Finish: succeeded + the immutable manifest (per-vintage + calendar
    # count). Counts were committed per vintage; finalize the terminal state.
    batch.status = "succeeded"
    batch.finished_at = datetime.now(UTC)
    batch.manifest = list(entries) + [
        {"release_calendar_entries": batch.n_release_calendar_entries}
    ]
    session.commit()

    return ImportResult(
        batch_key=batch_key,
        dry_run=False,
        planned_vintages=len(plan),
        n_vintages_fetched=batch.n_vintages_fetched,
        n_points_fetched=batch.n_points_fetched,
        n_rows_inserted=batch.n_rows_inserted,
        n_rows_skipped_duplicate=batch.n_rows_skipped_duplicate,
        n_raw_archived=batch.n_raw_archived,
        n_release_calendar_entries=batch.n_release_calendar_entries,
        per_vintage=tuple(entries),
        failed_vintage=None,
    )


def rollback_import_batch(session, batch_key: str) -> dict:
    """RECOVERY REHEARSAL ONLY (main runs it on an ISOLATED copy).

    Remove EXACTLY the manifest-recorded inserted normalized rows + raw rows
    + calendar entries + the batch row, in ONE transaction. REFUSES (raises,
    deletes nothing) if the batch is missing/running, or if any recorded
    normalized row's identity/value/vintage/release_time differs from the
    manifest (altered data is never deleted). Verification happens BEFORE any
    delete, so a refusal leaves the store untouched.
    """
    batch = (
        session.query(VintageImportBatch).filter_by(batch_key=batch_key).one_or_none()
    )
    if batch is None:
        raise PersistError(f"batch {batch_key!r} not found; nothing to roll back")
    if batch.status == "running":
        raise PersistError(f"batch {batch_key!r} is still running; refusing rollback")

    source_id = (
        session.query(SourceCatalogEntry)
        .filter_by(system=batch.source_system, code=batch.source_code, role="primary")
        .one_or_none()
    )
    expected_source_id = source_id.id if source_id is not None else None

    # Verify EVERY recorded inserted row against the manifest before deleting.
    recorded: list[dict] = []
    for entry in batch.manifest:
        recorded.extend(entry.get("inserted_rows", []))
    for rec in recorded:
        row = session.get(NormalizedObservation, rec["id"])
        if row is None:
            raise PersistError(
                f"recorded observation {rec['id']} missing; manifest no longer "
                "matches the store - refusing rollback"
            )
        if (
            row.indicator_id != batch.indicator_id
            or row.country_iso3 != batch.country_iso3
            or row.source_id != expected_source_id
            or row.period.isoformat() != rec["period"]
            or row.vintage.isoformat() != rec["vintage"]
            or row.release_time.isoformat() != rec["release_time"]
            or row.missing_reason != rec["missing_reason"]
            or (None if row.value is None else float(row.value)) != rec["value"]
        ):
            raise PersistError(
                f"recorded observation {rec['id']} differs from the manifest "
                "(altered data is never deleted) - refusing rollback"
            )

    # One transaction: delete exactly the recorded rows.
    n_normalized = 0
    for rec in recorded:
        session.delete(session.get(NormalizedObservation, rec["id"]))
        n_normalized += 1
    n_raw = 0
    n_calendar = 0
    for entry in batch.manifest:
        for raw_id in entry.get("raw_row_ids", []):
            raw = session.get(RawObservation, raw_id)
            if raw is not None:
                session.delete(raw)
                n_raw += 1
        for cal_id in entry.get("calendar_entry_ids", []):
            cal = session.get(ReleaseCalendarEntry, cal_id)
            if cal is not None:
                session.delete(cal)
                n_calendar += 1
    session.delete(batch)
    session.commit()
    return {
        "batch_key": batch_key,
        "status": "rolled_back",
        "n_normalized_deleted": n_normalized,
        "n_raw_deleted": n_raw,
        "n_calendar_deleted": n_calendar,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="macropulse.ops.alfred_history",
        description=(
            "Deliberate ALFRED vintage-chain import: store every vintage "
            "snapshot in the window with confirmed-release mapping and an "
            "immutable batch manifest. Loads no env files; export the local "
            "DB URL (or pass --db-url) and FRED_API_KEY explicitly."
        ),
    )
    parser.add_argument("--series-id", required=True, metavar="CODE")
    parser.add_argument("--indicator", required=True, metavar="ID")
    parser.add_argument("--country", required=True, metavar="ISO3")
    parser.add_argument("--release-id", required=True, type=int, metavar="N")
    parser.add_argument(
        "--vintage-start", required=True, type=date.fromisoformat, metavar="DATE"
    )
    parser.add_argument(
        "--vintage-end", required=True, type=date.fromisoformat, metavar="DATE"
    )
    parser.add_argument(
        "--observation-start", default=None, type=date.fromisoformat, metavar="DATE"
    )
    parser.add_argument(
        "--observation-end", default=None, type=date.fromisoformat, metavar="DATE"
    )
    parser.add_argument("--batch-key", required=True, metavar="KEY")
    parser.add_argument(
        "--include-latest-full-history",
        action="store_true",
        help="one extra full-history fetch at the latest vintage",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="build the plan from read-only metadata; no observation fetch, no writes",
    )
    parser.add_argument(
        "--db-url",
        default=None,
        metavar="URL",
        help="database URL override (default DATABASE_URL / local docker-compose)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    connector = FredConnector()  # env-driven key; metadata is live-only
    engine = make_engine(args.db_url or database_url())
    session_factory = make_session_factory(engine)
    try:
        with closing(session_factory()) as session:
            result = import_vintage_chain(
                session,
                connector,
                indicator_id=args.indicator,
                country_iso3=args.country,
                series_id=args.series_id,
                release_id=args.release_id,
                vintage_start=args.vintage_start,
                vintage_end=args.vintage_end,
                observation_start=args.observation_start,
                observation_end=args.observation_end,
                batch_key=args.batch_key,
                include_latest_full_history=args.include_latest_full_history,
                dry_run=args.dry_run,
            )
    except Exception as exc:  # noqa: BLE001 - CLI boundary: any failure exits 2
        # Sanitized: connector/persist errors never echo the api key.
        print(f"import failed: {exc}")
        engine.dispose()
        return _EXIT_CODES["failed"]
    print(
        f"batch={result.batch_key} dry_run={result.dry_run} "
        f"planned_vintages={result.planned_vintages} "
        f"vintages_fetched={result.n_vintages_fetched} "
        f"points_fetched={result.n_points_fetched} "
        f"rows_inserted={result.n_rows_inserted} "
        f"rows_skipped_duplicate={result.n_rows_skipped_duplicate} "
        f"raw_archived={result.n_raw_archived} "
        f"release_calendar_entries={result.n_release_calendar_entries}"
    )
    engine.dispose()
    return _EXIT_CODES["succeeded"]


if __name__ == "__main__":
    raise SystemExit(main())
