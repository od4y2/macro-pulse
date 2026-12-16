"""U15 snapshot-import orchestrator tests (MAIN-owned).

Provider calls are NEVER made here: connectors are fakes returning synthetic
fixtures. Live-DB tests use the shared ``session`` fixture (skipped without
PostgreSQL). These pin the import contract: dry-run writes nothing, immutable
batch keys, explicit catalog frequency, revision-diff idempotency, no fabricated
release-calendar entry, and a generic rollback that removes EXACTLY the imported
rows while leaving every other observation untouched.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime

import pytest

from macropulse.connectors.base import ConnectorError, FetchedPoint, FetchedSeries
from macropulse.connectors.persist import PersistError
from macropulse.db.models import (
    NormalizedObservation,
    RawObservation,
    ReleaseCalendarEntry,
    VintageImportBatch,
)
from macropulse.ops.alfred_history import rollback_import_batch
from macropulse.ops.refresh import SeriesTarget, ensure_reference_data
from macropulse.ops.snapshot_import import import_snapshot

RETRIEVAL = date(2026, 12, 16)

GDP_USA = SeriesTarget(
    indicator_id="gdp_real_level",
    country_iso3="USA",
    system="world_bank",
    code="NY.GDP.MKTP.KN",
)
RATE_USA = SeriesTarget(
    indicator_id="policy_rate_international",
    country_iso3="USA",
    system="bis",
    code="WS_CBPOL",
)


def _retrieval_dt(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 12, 0, tzinfo=UTC)


def make_annual(
    values: dict[int, float | None],
    *,
    country: str = "USA",
    series_id: str = "NY.GDP.MKTP.KN",
    retrieval: date = RETRIEVAL,
) -> FetchedSeries:
    points = tuple(
        FetchedPoint(
            period=date(year, 1, 1),
            value=value,
            missing_reason=None if value is not None else "wb_missing_value",
            vintage=retrieval,
        )
        for year, value in sorted(values.items())
    )
    return FetchedSeries(
        system="world_bank",
        series_id=series_id,
        country_iso3=country,
        evidence_label="real",
        retrieval_time=_retrieval_dt(retrieval),
        points=points,
        raw_payload=json.dumps({"fixture": series_id}),
    )


def make_monthly(
    values: dict[tuple[int, int], float | None],
    *,
    country: str = "USA",
    retrieval: date = RETRIEVAL,
) -> FetchedSeries:
    points = tuple(
        FetchedPoint(
            period=date(year, month, 1),
            value=value,
            missing_reason=None if value is not None else "bis_missing_value",
            vintage=retrieval,
        )
        for (year, month), value in sorted(values.items())
    )
    return FetchedSeries(
        system="bis",
        series_id="WS_CBPOL",
        country_iso3=country,
        evidence_label="real",
        retrieval_time=_retrieval_dt(retrieval),
        points=points,
        raw_payload=json.dumps({"fixture": "WS_CBPOL", "country": country}),
    )


class FakeWB:
    live = True

    def __init__(self, series: FetchedSeries) -> None:
        self._series = series
        self.calls = 0

    def fetch_indicator(self, code, country_iso3, start_year=None, end_year=None):
        self.calls += 1
        return self._series


class FakeBIS:
    live = True

    def __init__(self, series: FetchedSeries) -> None:
        self._series = series
        self.calls = 0

    def fetch_policy_rate(
        self, country_iso3, frequency="M", start_period=None, end_period=None
    ):
        self.calls += 1
        return self._series


class FailingConnector:
    live = True

    def __init__(self, error: Exception) -> None:
        self._error = error

    def fetch_indicator(self, code, country_iso3, start_year=None, end_year=None):
        raise self._error

    def fetch_policy_rate(self, country_iso3, **kwargs):
        raise self._error


def factory_returning(connector):
    return lambda system: connector


@pytest.fixture()
def ready(session):
    """Seed the full panel + catalog reference metadata (insert-if-missing)."""
    ensure_reference_data(session)
    return session


# --- guard rails ---------------------------------------------------------------


def test_empty_batch_key_refused(ready) -> None:
    with pytest.raises(ValueError, match="batch_key must be non-empty"):
        import_snapshot(
            ready,
            GDP_USA,
            factory_returning(FakeWB(make_annual({2020: 1.0}))),
            batch_key="  ",
        )


def test_unregistered_indicator_refused(session) -> None:
    # No reference data seeded: the indicator must already exist (main seeds it).
    with pytest.raises(PersistError, match="not registered"):
        import_snapshot(
            session,
            GDP_USA,
            factory_returning(FakeWB(make_annual({2020: 1.0}))),
            batch_key="u15-x",
        )


def test_dry_run_writes_nothing(ready) -> None:
    spy = FakeWB(make_annual({2020: 1.0, 2021: 2.0}))
    result = import_snapshot(
        ready, GDP_USA, factory_returning(spy), batch_key="u15-dry", dry_run=True
    )
    assert result.dry_run is True
    assert result.planned_vintages == 1
    assert result.n_rows_inserted == 0
    assert spy.calls == 0  # no fetch on a dry run
    assert ready.query(VintageImportBatch).count() == 0
    assert ready.query(NormalizedObservation).count() == 0
    assert ready.query(RawObservation).count() == 0


def test_duplicate_batch_key_refused_before_fetch(ready) -> None:
    series = make_annual({2020: 1.0, 2021: 2.0})
    import_snapshot(
        ready, GDP_USA, factory_returning(FakeWB(series)), batch_key="u15-dup"
    )
    spy = FakeWB(series)
    with pytest.raises(PersistError, match="already used"):
        import_snapshot(ready, GDP_USA, factory_returning(spy), batch_key="u15-dup")
    assert spy.calls == 0  # refused BEFORE any fetch
    assert ready.query(VintageImportBatch).filter_by(batch_key="u15-dup").count() == 1


# --- successful snapshot -------------------------------------------------------


def test_snapshot_inserts_rows_manifest_and_no_calendar(ready) -> None:
    series = make_annual({2019: 19.0, 2020: 18.5, 2021: 19.6})
    result = import_snapshot(
        ready, GDP_USA, factory_returning(FakeWB(series)), batch_key="u15-gdp-usa"
    )
    assert result.n_rows_inserted == 3
    assert result.n_points_fetched == 3
    assert result.n_raw_archived == 3
    assert result.n_release_calendar_entries == 0
    assert result.n_rows_skipped_duplicate == 0

    rows = (
        ready.query(NormalizedObservation)
        .filter_by(indicator_id="gdp_real_level")
        .all()
    )
    assert len(rows) == 3
    assert all(r.frequency == "annual" for r in rows)  # EXPLICIT catalog frequency
    assert all(r.unit == "constant_local_currency" for r in rows)
    assert all(r.vintage == RETRIEVAL for r in rows)
    # release_time is the S06 retrieval-day proxy, never a claimed official release
    assert all(r.release_time.date() == RETRIEVAL for r in rows)

    batch = ready.query(VintageImportBatch).filter_by(batch_key="u15-gdp-usa").one()
    assert batch.status == "succeeded"
    assert batch.source_system == "world_bank"
    assert batch.source_code == "NY.GDP.MKTP.KN"
    assert batch.vintage_start == RETRIEVAL and batch.vintage_end == RETRIEVAL
    entry = batch.manifest[0]
    assert entry["confirmed_release"] is None
    assert entry["calendar_entry_ids"] == []
    assert len(entry["inserted_rows"]) == 3
    assert len(entry["raw_row_ids"]) == 3
    assert (
        entry["payload_sha256"]
        == hashlib.sha256(series.raw_payload.encode()).hexdigest()
    )
    # NO release_calendar entry is fabricated for a snapshot
    assert ready.query(ReleaseCalendarEntry).count() == 0


def test_bis_monthly_snapshot_uses_explicit_frequency(ready) -> None:
    series = make_monthly({(2024, 1): 5.25, (2024, 2): 5.25, (2024, 3): 5.0})
    result = import_snapshot(
        ready, RATE_USA, factory_returning(FakeBIS(series)), batch_key="u15-rate-usa"
    )
    assert result.n_rows_inserted == 3
    rows = (
        ready.query(NormalizedObservation)
        .filter_by(indicator_id="policy_rate_international")
        .all()
    )
    assert all(r.frequency == "monthly" for r in rows)
    assert all(r.unit == "percent_per_annum" for r in rows)
    batch = ready.query(VintageImportBatch).filter_by(batch_key="u15-rate-usa").one()
    assert batch.source_system == "bis"
    assert batch.source_code == "WS_CBPOL"


# --- idempotency + revision-diff ----------------------------------------------


def test_same_day_rerun_new_key_is_idempotent(ready) -> None:
    series = make_annual({2019: 19.0, 2020: 18.5, 2021: 19.6})
    import_snapshot(
        ready, GDP_USA, factory_returning(FakeWB(series)), batch_key="u15-idem-1"
    )
    before = {
        (r.period, r.vintage, r.value)
        for r in ready.query(NormalizedObservation).filter_by(
            indicator_id="gdp_real_level"
        )
    }
    result = import_snapshot(
        ready, GDP_USA, factory_returning(FakeWB(series)), batch_key="u15-idem-2"
    )
    assert result.n_rows_inserted == 0
    assert result.n_rows_skipped_duplicate == 3
    after = {
        (r.period, r.vintage, r.value)
        for r in ready.query(NormalizedObservation).filter_by(
            indicator_id="gdp_real_level"
        )
    }
    assert before == after  # existing observations byte-identical
    assert (
        ready.query(NormalizedObservation)
        .filter_by(indicator_id="gdp_real_level")
        .count()
        == 3
    )
    # both immutable batches survive; the second records 0 inserted
    b2 = ready.query(VintageImportBatch).filter_by(batch_key="u15-idem-2").one()
    assert b2.n_rows_inserted == 0
    assert b2.status == "succeeded"


def test_changed_value_creates_a_revision_row(ready) -> None:
    import_snapshot(
        ready,
        GDP_USA,
        factory_returning(FakeWB(make_annual({2020: 18.5, 2021: 19.6}))),
        batch_key="u15-rev-1",
    )
    # A later retrieval day (new vintage): 2021 revised upward; 2020 unchanged.
    later = date(2026, 12, 17)
    result = import_snapshot(
        ready,
        GDP_USA,
        factory_returning(
            FakeWB(make_annual({2020: 18.5, 2021: 19.7}, retrieval=later))
        ),
        batch_key="u15-rev-2",
    )
    assert result.n_rows_inserted == 1
    assert result.n_rows_skipped_duplicate == 1
    rows = (
        ready.query(NormalizedObservation)
        .filter_by(indicator_id="gdp_real_level")
        .all()
    )
    assert len(rows) == 3  # 2 original + 1 revision; the prior 2021 row is preserved
    rev_2021 = [r for r in rows if r.period == date(2021, 1, 1)]
    assert sorted(float(r.value) for r in rev_2021) == [19.6, 19.7]
    assert sorted(r.vintage for r in rev_2021) == [RETRIEVAL, later]


def test_missing_value_stays_missing(ready) -> None:
    series = make_annual({2020: 18.5, 2021: None})
    import_snapshot(
        ready, GDP_USA, factory_returning(FakeWB(series)), batch_key="u15-missing"
    )
    rows = {
        r.period: r
        for r in ready.query(NormalizedObservation).filter_by(
            indicator_id="gdp_real_level"
        )
    }
    assert rows[date(2021, 1, 1)].value is None
    assert (
        rows[date(2021, 1, 1)].missing_reason == "wb_missing_value"
    )  # never zero-filled


# --- failure isolation ---------------------------------------------------------


def test_fetch_failure_marks_batch_failed_and_writes_no_rows(ready) -> None:
    failing = FailingConnector(ConnectorError("bis network unreachable"))
    with pytest.raises(ConnectorError):
        import_snapshot(
            ready, RATE_USA, factory_returning(failing), batch_key="u15-fail"
        )
    batch = ready.query(VintageImportBatch).filter_by(batch_key="u15-fail").one()
    assert batch.status == "failed"
    assert batch.manifest[0]["category"] == "fetch_failed"
    assert ready.query(NormalizedObservation).count() == 0


# --- generic rollback (recovery rehearsal on the isolated test DB) -------------


def test_rollback_removes_exactly_imported_rows(ready) -> None:
    # Two independent snapshots: rolling back ONE must leave the OTHER intact.
    import_snapshot(
        ready,
        GDP_USA,
        factory_returning(FakeWB(make_annual({2020: 18.5, 2021: 19.6}))),
        batch_key="u15-roll-gdp",
    )
    import_snapshot(
        ready,
        RATE_USA,
        factory_returning(FakeBIS(make_monthly({(2024, 1): 5.25, (2024, 2): 5.25}))),
        batch_key="u15-roll-rate",
    )
    assert ready.query(NormalizedObservation).count() == 4
    assert ready.query(RawObservation).count() == 4

    outcome = rollback_import_batch(ready, "u15-roll-gdp")
    assert outcome["status"] == "rolled_back"
    assert outcome["n_normalized_deleted"] == 2
    assert outcome["n_raw_deleted"] == 2
    assert outcome["n_calendar_deleted"] == 0

    # the GDP snapshot is gone; the rate snapshot is untouched
    assert (
        ready.query(NormalizedObservation)
        .filter_by(indicator_id="gdp_real_level")
        .count()
        == 0
    )
    assert (
        ready.query(NormalizedObservation)
        .filter_by(indicator_id="policy_rate_international")
        .count()
        == 2
    )
    assert (
        ready.query(VintageImportBatch).filter_by(batch_key="u15-roll-gdp").count() == 0
    )
    assert (
        ready.query(VintageImportBatch).filter_by(batch_key="u15-roll-rate").count()
        == 1
    )


def test_rollback_refuses_altered_data(ready) -> None:
    import_snapshot(
        ready,
        GDP_USA,
        factory_returning(FakeWB(make_annual({2020: 18.5, 2021: 19.6}))),
        batch_key="u15-alter",
    )
    # Tamper with a recorded row: rollback must REFUSE and delete nothing.
    row = (
        ready.query(NormalizedObservation)
        .filter_by(indicator_id="gdp_real_level", period=date(2021, 1, 1))
        .one()
    )
    row.value = 99.9
    ready.commit()
    with pytest.raises(PersistError, match="differs from the manifest"):
        rollback_import_batch(ready, "u15-alter")
    assert (
        ready.query(NormalizedObservation)
        .filter_by(indicator_id="gdp_real_level")
        .count()
        == 2
    )
    assert ready.query(VintageImportBatch).filter_by(batch_key="u15-alter").count() == 1
