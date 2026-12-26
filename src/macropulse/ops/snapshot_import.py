"""U15 snapshot-import orchestrator (MAIN agent only).

Seeds the CURRENT published series for one (indicator, country) into the
governed store as ONE snapshot vintage = the retrieval date. Unlike the U14
ALFRED vintage chain (many historical vintages mapped to official release
dates), a snapshot has a single vintage and NO confirmed official release:
``release_time`` stays the S06 retrieval-day proxy from ``normalize_series``
(never a claimed official release timestamp) and no ``release_calendar``
entry is fabricated.

Reuses the frozen pipeline end-to-end:
  fetch (``ops.providers.fetch_target`` + bounded retry) -> ``persist_raw_series``
  (raw archive persisted first) -> ``normalize_series`` (EXPLICIT catalog
  frequency, never inferred) -> revision-diff (``ops.refresh.latest_by_period``:
  a row is born only when a period is first observed or its value/missing_reason
  changed) -> ``persist_normalized`` -> immutable ``VintageImportBatch`` manifest.
  The generic ``import_batches.rollback_import_batch`` removes exactly the
  manifest-recorded rows on an ISOLATED copy (recovery rehearsal).

Idempotency: a same-day re-run finds every period unchanged, inserts ZERO
normalized rows and records a NEW immutable batch (0 inserted). Existing
observations and historical vintages are never updated or deleted.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.exc import SQLAlchemyError

from macropulse.connectors.persist import PersistError, persist_raw_series
from macropulse.db.models import (
    Country,
    Indicator,
    SourceCatalogEntry,
    VintageImportBatch,
)
from macropulse.ops.import_batches import (
    ImportResult,
    failure_category,
    manifest_row,
)
from macropulse.ops.providers import ConnectorFactory, SeriesTarget, fetch_target
from macropulse.ops.refresh import latest_by_period
from macropulse.ops.retry import DEFAULT_RETRY_POLICY, RetryPolicy, fetch_with_retries
from macropulse.pipeline.normalize import (
    normalize_series,
    persist_normalized,
)

__all__ = ["import_snapshot"]


def import_snapshot(
    session,
    target: SeriesTarget,
    connector_factory: ConnectorFactory,
    *,
    batch_key: str,
    policy: RetryPolicy = DEFAULT_RETRY_POLICY,
    sleep: Callable[[float], None] = time.sleep,
    dry_run: bool = False,
) -> ImportResult:
    """Import one current-vintage snapshot for ``target`` into the local store.

    Pinned behavior: reference data must already exist (seeded by main, never
    invented here); a duplicate ``batch_key`` is refused BEFORE any fetch
    (immutable batches); ``dry_run`` fetches NO observations and writes NOTHING;
    the raw archive + normalized rows + batch manifest commit in ONE transaction;
    a failure rolls back only this snapshot and marks the batch failed; existing
    identities are skipped, never updated; no release_calendar entry is written
    (a snapshot has no confirmed official release date).
    """
    if not batch_key or not batch_key.strip():
        raise ValueError("batch_key must be non-empty")

    # 1. Reference data is seeded deliberately (by main); never invented here.
    indicator = session.get(Indicator, target.indicator_id)
    if indicator is None:
        raise PersistError(f"indicator {target.indicator_id!r} not registered")
    if session.get(Country, target.country_iso3) is None:
        raise PersistError(f"country {target.country_iso3!r} not registered")
    frequency = indicator.frequency  # EXPLICIT catalog frequency, never inferred

    # 2. Immutable batches: one key, one run. Refuse a duplicate BEFORE any fetch.
    if (
        session.query(VintageImportBatch).filter_by(batch_key=batch_key).one_or_none()
        is not None
    ):
        raise PersistError(
            f"batch_key {batch_key!r} already used; batches are immutable - "
            "re-run with a NEW key (existing identities are skipped)"
        )

    # 3. Dry run: no observation fetch, no write. Return the plan + zeros.
    if dry_run:
        return ImportResult(batch_key=batch_key, dry_run=True, planned_vintages=1)

    # 4. Durable running batch BEFORE the fetch (a crash leaves an inspectable
    #    trail). The snapshot vintage is the retrieval day; refined to the fetched
    #    series' actual vintage below so the batch always matches the stored rows.
    snapshot_day = datetime.now(UTC).date()
    batch = VintageImportBatch(
        batch_key=batch_key,
        indicator_id=target.indicator_id,
        country_iso3=target.country_iso3,
        source_system=target.system,
        source_code=target.code,
        observation_start=None,
        observation_end=None,
        vintage_start=snapshot_day,
        vintage_end=snapshot_day,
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

    try:
        connector = connector_factory(target.system)
        series = fetch_with_retries(
            lambda: fetch_target(connector, target), policy, sleep
        ).series

        # The snapshot vintage is the series' retrieval date (connector-set).
        vintage = series.retrieval_time.date()
        batch.vintage_start = vintage
        batch.vintage_end = vintage

        # 5. Raw archive FIRST (the fetch DID happen); commits with the snapshot.
        raw_rows = persist_raw_series(session, series, target.indicator_id)
        source_id = (
            session.query(SourceCatalogEntry)
            .filter_by(system=target.system, code=series.series_id, role="primary")
            .one()
            .id
        )

        # 6. Normalize under the locked S06 rules with the EXPLICIT catalog frequency.
        records = normalize_series(series, target.indicator_id, frequency=frequency)

        # 7. Revision-diff: only new or changed periods become rows (idempotency).
        latest = latest_by_period(
            session, target.indicator_id, target.country_iso3, source_id
        )
        fresh = []
        for record in records:
            previous = latest.get(record.period)
            if previous is None or previous != (record.value, record.missing_reason):
                fresh.append(record)
        skipped = len(records) - len(fresh)
        inserted_rows = persist_normalized(session, fresh, source_id)

        # No release_calendar entry: a snapshot has no confirmed official release
        # date; release_time stays normalize's retrieval-day proxy (never claimed
        # as an official release timestamp).
        session.flush()  # assign ids before recording the manifest
        entry = {
            "vintage": vintage.isoformat(),
            "confirmed_release": None,
            "points": len(series.points),
            "inserted": len(inserted_rows),
            "skipped": skipped,
            "raw_rows": len(raw_rows),
            "payload_sha256": hashlib.sha256(
                series.raw_payload.encode("utf-8")
            ).hexdigest(),
            "inserted_rows": [manifest_row(r) for r in inserted_rows],
            "raw_row_ids": [r.id for r in raw_rows],
            **(
                {"format_version": 2, "response_id": raw_rows[0].response_id}
                if raw_rows
                else {}
            ),
            "calendar_entry_ids": [],
        }

        # 8. Finish: succeeded + the immutable manifest, in ONE transaction.
        batch.n_vintages_fetched = 1
        batch.n_points_fetched = len(series.points)
        batch.n_rows_inserted = len(inserted_rows)
        batch.n_rows_skipped_duplicate = skipped
        batch.n_raw_archived = len(raw_rows)
        batch.n_release_calendar_entries = 0
        batch.manifest = [entry]
        batch.status = "succeeded"
        batch.finished_at = datetime.now(UTC)
        session.commit()
    except Exception as exc:
        # Roll back THIS snapshot only; the durable running batch survives the
        # earlier commit, so it can be marked failed in place (mirrors U14).
        session.rollback()
        category = failure_category(exc)
        batch.status = "failed"
        batch.finished_at = datetime.now(UTC)
        batch.manifest = [
            {
                "vintage": batch.vintage_start.isoformat(),
                "status": "failed",
                "category": category,
                "detail": str(exc),
            }
        ]
        batch.notes = f"snapshot import failed: {category}"
        session.commit()
        raise

    return ImportResult(
        batch_key=batch_key,
        dry_run=False,
        planned_vintages=1,
        n_vintages_fetched=batch.n_vintages_fetched,
        n_points_fetched=batch.n_points_fetched,
        n_rows_inserted=batch.n_rows_inserted,
        n_rows_skipped_duplicate=batch.n_rows_skipped_duplicate,
        n_raw_archived=batch.n_raw_archived,
        n_release_calendar_entries=0,
        per_vintage=(entry,),
        failed_vintage=None,
    )
