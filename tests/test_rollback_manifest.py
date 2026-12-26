"""Only complete row manifests can authorize an import rehearsal rollback."""

from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest

from macropulse.connectors.base import FetchedPoint, FetchedSeries
from macropulse.connectors.persist import PersistError
from macropulse.db.models import (
    NormalizedObservation,
    RawObservation,
    VintageImportBatch,
)
from macropulse.ops import alfred_history, import_batches
from macropulse.ops.import_batches import _rollback_entries, rollback_import_batch
from macropulse.ops.refresh import SeriesTarget
from macropulse.ops.snapshot_import import import_snapshot


def test_historical_imports_resolve_to_the_shared_batch_implementation():
    assert alfred_history.ImportResult is import_batches.ImportResult
    assert alfred_history.rollback_import_batch is rollback_import_batch
    assert alfred_history._failure_category is import_batches.failure_category
    assert alfred_history._manifest_row is import_batches.manifest_row


@pytest.fixture()
def rerun():
    """A legitimate no-op snapshot still owns its raw archive."""
    return VintageImportBatch(
        status="succeeded",
        n_vintages_fetched=1,
        n_points_fetched=1,
        n_rows_inserted=0,
        n_rows_skipped_duplicate=1,
        n_raw_archived=1,
        n_release_calendar_entries=0,
        manifest=[
            {
                "vintage": "2025-03-01",
                "confirmed_release": None,
                "points": 1,
                "inserted": 0,
                "skipped": 1,
                "raw_rows": 1,
                "payload_sha256": "0" * 64,
                "inserted_rows": [],
                "raw_row_ids": [23],
                "calendar_entry_ids": [],
            }
        ],
    )


@pytest.mark.parametrize("manifest", [None, [], [{}], [{"inserted_keys": []}]])
def test_reject_incomplete_or_union_even_when_nothing_was_inserted(rerun, manifest):
    rerun.manifest = manifest
    with pytest.raises(PersistError, match="manifest"):
        _rollback_entries(rerun)


@pytest.mark.parametrize(
    "field",
    [
        "n_vintages_fetched",
        "n_points_fetched",
        "n_rows_inserted",
        "n_rows_skipped_duplicate",
        "n_raw_archived",
        "n_release_calendar_entries",
    ],
)
def test_reject_batch_count_drift(rerun, field):
    setattr(rerun, field, getattr(rerun, field) + 1)
    with pytest.raises(PersistError, match="manifest"):
        _rollback_entries(rerun)


def test_accept_snapshot_chain_and_partial_failure(rerun):
    assert _rollback_entries(rerun)[0].raw_row_ids == [23]
    rerun.manifest.append({"release_calendar_entries": 0})
    assert len(_rollback_entries(rerun)) == 1
    rerun.status = "failed"
    rerun.manifest[-1] = {
        "status": "failed",
        "vintage": "2025-03-02",
        "category": "fetch_failed",
        "detail": "synthetic failure",
    }
    assert _rollback_entries(rerun)[0].raw_row_ids == [23]


@pytest.mark.parametrize(
    "damage",
    ["union", "truncated", "duplicate", "missing_raw", "altered_raw", "wrong_response"],
)
def test_postgres_refuses_damage_before_deleting_any_row(session, seeded, damage):
    """Exercise the real writer, then simulate damage on the disposable store."""
    day = date(2025, 3, 1)
    target = SeriesTarget(seeded.indicator_id, "USA", seeded.system, seeded.code)
    series = FetchedSeries(
        seeded.system,
        seeded.code,
        "USA",
        "mocked",
        datetime(2025, 3, 1, tzinfo=UTC),
        tuple(FetchedPoint(date(y, 1, 1), 1.0, None, day) for y in (2023, 2024)),
        "synthetic",
    )
    connector = SimpleNamespace(fetch_indicator=lambda *_: series)
    import_snapshot(session, target, lambda _: connector, batch_key="fixture")
    batch = session.query(VintageImportBatch).one()
    entry = batch.manifest[0]
    first = entry["raw_row_ids"][0]
    if damage == "union":
        batch.manifest = [{"inserted_keys": [{"source_id": seeded.id}]}]
    elif damage == "truncated":
        batch.manifest = [{**entry, "inserted_rows": []}]
    elif damage == "duplicate":
        batch.manifest = [{**entry, "raw_row_ids": [first, first]}]
    elif damage == "wrong_response":
        batch.manifest = [{**entry, "response_id": entry["response_id"] + 1}]
    elif damage == "missing_raw":
        session.delete(session.get(RawObservation, first))
    else:
        raw = session.get(RawObservation, first)
        raw.payload = {**raw.payload, "raw_payload": "altered"}
    session.commit()

    with pytest.raises(PersistError):
        rollback_import_batch(session, "fixture")
    assert not session.deleted
    assert session.query(VintageImportBatch).count() == 1
    assert session.query(NormalizedObservation).count() == 2
    assert session.query(RawObservation).count() == (
        1 if damage == "missing_raw" else 2
    )
