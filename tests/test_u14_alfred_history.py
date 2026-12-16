"""U14 ALFRED vintage-chain import tests (subagent B).

Disposable macropulse_test DB via the shared ``session`` fixture (auto-skips
when PostgreSQL is unreachable) + mocked httpx transports only - NO live API
calls, NO dev/Neon writes. Reference Indicator/Country rows are seeded
EXPLICITLY from the contract's field values; an idempotent fixture ensures the
catalog definition is present without depending on main's catalog timing.

Covers: plan purity/confirmed mapping; three timepoints over an imported
fixture chain via the UNCHANGED U10 replay engine; same-value vintage stored +
genuine zero revision via U09; duplicate import (new batch_key) zero inserts;
a failing vintage rolls back only itself; release_calendar insert-if-missing
idempotency; confirmed release_time == vintage midnight UTC != retrieval_time;
unconfirmed vintage keeps the proxy; no look-ahead; dry-run zero writes;
rollback removes exactly the batch rows and refuses altered data; batch_key
uniqueness; CLI exit codes.

All values below are clearly SYNTHETIC fixtures (round numbers), never live
evidence.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime

import httpx
import pytest

from macropulse.connectors.base import ConnectorError
from macropulse.connectors.fred import FredConnector
from macropulse.connectors.persist import PersistError
from macropulse.db.models import (
    Country,
    Indicator,
    NormalizedObservation,
    RawObservation,
    ReleaseCalendarEntry,
    VintageImportBatch,
)
from macropulse.ops import alfred_history as ah
from macropulse.views.replay import replay_at_cutoff
from macropulse.views.revisions import build_revision_chains

INDICATOR_ID = "gdp_real_level_usa"
COUNTRY = "USA"
SERIES = "GDPC1"
RELEASE_ID = 53
UNIT = "billions_chained_2017_usd_saar"
KEY = "synthetic-u14-test-key"  # never a real credential

VINTAGE_START = date(2024, 1, 1)
VINTAGE_END = date(2024, 12, 31)
OBS_START = date(2024, 1, 1)
OBS_END = date(2024, 7, 1)


@pytest.fixture(autouse=True)
def _ensure_catalog_indicator(monkeypatch):
    """Idempotent: ensure the contract indicator is normalizable.

    main adds gdp_real_level_usa to catalog.py in parallel; this fixture is a
    no-op once present, and otherwise appends the contract definition to the
    normalize module's bound CATALOG so the tests never depend on that timing.
    The appended entry is clearly a test fixture (never live evidence).
    """
    import macropulse.pipeline.normalize as norm
    from macropulse.catalog import Indicator as CatalogIndicator
    from macropulse.catalog import SourceRef

    if any(i.indicator_id == INDICATOR_ID for i in norm.CATALOG):
        return
    fixture_def = CatalogIndicator(
        indicator_id=INDICATOR_ID,
        name="Real GDP level (quarterly, chained 2017 dollars)",
        module="traditional-indicators",
        unit=UNIT,
        frequency="quarterly",
        seasonal_adjustment="seasonally_adjusted",
        primary_source=SourceRef(
            system="fred",
            code=SERIES,
            verified="confirmed",
            coverage="United States only; quarterly SAAR (U14 test fixture)",
            countries=(COUNTRY,),
        ),
        fallback_source=None,
        fallback_status="primary-only",
        comparability_notes="U14 test fixture (contract values)",
        limitations="U14 test fixture (contract values)",
        direction="higher_is_better",
    )
    monkeypatch.setattr(norm, "CATALOG", norm.CATALOG + (fixture_def,))


def _seed_reference(session) -> None:
    """Seed the FK parents EXPLICITLY from the contract's field values."""
    session.add(
        Country(iso3=COUNTRY, name="United States", rationale="U14 test fixture")
    )
    session.add(
        Indicator(
            indicator_id=INDICATOR_ID,
            name="Real GDP level (quarterly, chained 2017 dollars)",
            module="traditional-indicators",
            unit=UNIT,
            frequency="quarterly",
            seasonal_adjustment="seasonally_adjusted",
            fallback_status="primary-only",
            comparability_notes="U14 test fixture (contract values)",
            limitations="U14 test fixture (contract values)",
        )
    )
    session.commit()


@pytest.fixture()
def u14_session(session):
    _seed_reference(session)
    return session


class _FredBackend:
    """A mocked FRED provider routed by URL path (synthetic snapshots)."""

    def __init__(self, release_dates, vintage_dates, snapshots):
        self.release_dates = release_dates
        self.vintage_dates = vintage_dates
        self.snapshots = snapshots  # {vintage_iso: {period_iso: value}}
        self.calls: list[tuple[str, dict]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        params = dict(request.url.params)
        self.calls.append((path, params))
        if path.endswith("/series/vintagedates"):
            return httpx.Response(
                200,
                text=json.dumps(
                    {"vintage_dates": [d.isoformat() for d in self.vintage_dates]}
                ),
            )
        if path.endswith("/release/dates"):
            return httpx.Response(
                200,
                text=json.dumps(
                    {
                        "release_dates": [
                            {"release_id": RELEASE_ID, "date": d.isoformat()}
                            for d in self.release_dates
                        ]
                    }
                ),
            )
        if path.endswith("/series/observations"):
            rt = params.get("realtime_start")
            snap = self.snapshots.get(rt, {})
            obs_start = params.get("observation_start")
            obs_end = params.get("observation_end")
            observations = []
            for period_iso, value in snap.items():
                if obs_start is not None and period_iso < obs_start:
                    continue
                if obs_end is not None and period_iso > obs_end:
                    continue
                observations.append(
                    {
                        "date": period_iso,
                        "realtime_start": rt,
                        "realtime_end": rt,
                        "value": str(value),
                    }
                )
            return httpx.Response(
                200,
                text=json.dumps(
                    {
                        "realtime_start": rt,
                        "realtime_end": rt,
                        "observations": observations,
                    }
                ),
            )
        return httpx.Response(404, text="unexpected path")

    def connector(self) -> FredConnector:
        return FredConnector(api_key=KEY, transport=httpx.MockTransport(self.handler))


def _main_backend() -> _FredBackend:
    """Synthetic confirmed chain: 2024Q1 advance/revision/same-value/revision,
    2024Q2 two same-value vintages (a genuine zero revision)."""
    dates = [
        date(2024, 4, 25),
        date(2024, 5, 30),
        date(2024, 6, 27),
        date(2024, 7, 25),
        date(2024, 8, 29),
    ]
    snapshots = {
        "2024-04-25": {"2024-01-01": 100.0},
        "2024-05-30": {"2024-01-01": 90.0},
        "2024-06-27": {"2024-01-01": 90.0},  # same-value vintage (kept)
        "2024-07-25": {"2024-01-01": 95.0, "2024-04-01": 200.0},
        "2024-08-29": {"2024-04-01": 200.0},  # same-value -> zero revision
    }
    return _FredBackend(dates, dates, snapshots)


def _import(session, backend, **overrides):
    kwargs = {
        "indicator_id": INDICATOR_ID,
        "country_iso3": COUNTRY,
        "series_id": SERIES,
        "release_id": RELEASE_ID,
        "vintage_start": VINTAGE_START,
        "vintage_end": VINTAGE_END,
        "observation_start": OBS_START,
        "observation_end": OBS_END,
        "batch_key": "u14-test-batch",
        "sleep": lambda _d: None,
    }
    kwargs.update(overrides)
    return ah.import_vintage_chain(session, backend.connector(), **kwargs)


def _wire_rows(session) -> list[dict]:
    """Stored normalized rows -> the S03 ObservationOut wire shape the U09/U10
    engines consume (dates as ISO strings, full provenance untouched)."""
    from macropulse.db.models import SourceCatalogEntry

    rows = (
        session.query(NormalizedObservation)
        .filter_by(indicator_id=INDICATOR_ID, country_iso3=COUNTRY)
        .all()
    )
    out = []
    for r in rows:
        src = session.get(SourceCatalogEntry, r.source_id)
        out.append(
            {
                "country_iso3": r.country_iso3,
                "indicator_id": r.indicator_id,
                "unit": r.unit,
                "period": r.period.isoformat(),
                "vintage": r.vintage.isoformat(),
                "value": None if r.value is None else float(r.value),
                "release_time": r.release_time.isoformat(),
                "retrieval_time": r.retrieval_time.isoformat(),
                "source": {
                    "system": src.system,
                    "code": src.code,
                    "role": src.role,
                    "verified": src.verified,
                    "coverage": src.coverage,
                },
                "evidence_label": r.evidence_label,
                "quality_grade": r.quality_grade,
                "missing_reason": r.missing_reason,
            }
        )
    return out


# --- plan purity / confirmed mapping (no DB) --------------------------------


def test_plan_pure_confirmed_mapping() -> None:
    vintages = [date(2024, 5, 30), date(2024, 4, 25), date(2024, 4, 25)]
    releases = [date(2024, 4, 25), date(2024, 6, 27)]
    plan = ah.plan_vintage_import(vintages, releases, None, None)
    assert [p.vintage for p in plan] == [date(2024, 4, 25), date(2024, 5, 30)]
    assert plan[0].confirmed_release == date(2024, 4, 25)  # on a release date
    assert plan[1].confirmed_release is None  # archive-only
    assert all(isinstance(p, ah.VintageFetchPlan) for p in plan)


def test_plan_does_not_mutate_inputs() -> None:
    vintages = [date(2024, 5, 30), date(2024, 4, 25)]
    releases = [date(2024, 4, 25)]
    v_copy, r_copy = list(vintages), list(releases)
    ah.plan_vintage_import(vintages, releases, OBS_START, OBS_END)
    assert vintages == v_copy
    assert releases == r_copy


def test_plan_empty() -> None:
    assert ah.plan_vintage_import([], [], None, None) == []


def test_plan_all_unconfirmed() -> None:
    plan = ah.plan_vintage_import([date(2024, 3, 28)], [date(2024, 4, 25)], None, None)
    assert plan[0].confirmed_release is None


# --- import: counts, confirmed release_time, calendar ----------------------


def test_import_counts_and_manifest(u14_session) -> None:
    backend = _main_backend()
    result = _import(u14_session, backend)
    assert isinstance(result, ah.ImportResult)
    assert result.dry_run is False
    assert result.planned_vintages == 5
    assert result.n_vintages_fetched == 5
    assert result.n_points_fetched == 6
    assert result.n_rows_inserted == 6
    assert result.n_rows_skipped_duplicate == 0
    assert result.n_raw_archived == 6
    assert result.n_release_calendar_entries == 2
    assert result.failed_vintage is None
    assert len(result.per_vintage) == 5

    batch = u14_session.query(VintageImportBatch).one()
    assert batch.status == "succeeded"
    assert batch.finished_at is not None
    assert batch.n_rows_inserted == 6
    # manifest = per-vintage records + a release_calendar count tail
    assert batch.manifest[-1] == {"release_calendar_entries": 2}
    first = batch.manifest[0]
    assert set(first) >= {
        "vintage",
        "confirmed_release",
        "points",
        "inserted",
        "skipped",
        "raw_rows",
        "payload_sha256",
    }
    assert first["vintage"] == "2024-04-25"
    assert first["confirmed_release"] == "2024-04-25"
    assert len(first["payload_sha256"]) == 64


def test_confirmed_release_time_is_vintage_midnight_utc(u14_session) -> None:
    _import(u14_session, _main_backend())
    row = (
        u14_session.query(NormalizedObservation)
        .filter_by(period=date(2024, 1, 1), vintage=date(2024, 4, 25))
        .one()
    )
    assert row.release_time == datetime(2024, 4, 25, tzinfo=UTC)
    assert row.release_time != row.retrieval_time  # confirmed, not a proxy
    assert row.release_time.hour == 0 and row.release_time.minute == 0
    assert row.evidence_label == "real"


def test_release_calendar_insert_if_missing(u14_session) -> None:
    _import(u14_session, _main_backend())
    entries = u14_session.query(ReleaseCalendarEntry).all()
    assert len(entries) == 2
    by_period = {e.reference_period: e for e in entries}
    q1 = by_period[date(2024, 1, 1)]
    assert q1.scheduled_release == datetime(2024, 4, 25, tzinfo=UTC)
    assert q1.actual_release == q1.scheduled_release  # single official date
    assert "53" in q1.notes and "midnight UTC" in q1.notes
    assert by_period[date(2024, 4, 1)].scheduled_release == datetime(
        2024, 7, 25, tzinfo=UTC
    )


def test_calendar_first_release_is_earliest_containing_vintage(u14_session) -> None:
    # main's clarification: the calendar first-release keys on the earliest
    # confirmed vintage whose snapshot CONTAINS the period (ascending order +
    # insert-if-missing), NOT merely the first plan vintage. Here the first
    # plan vintage (2024-04-25) contains only 2024Q1; 2024Q2 first appears in
    # the LATER 2024-05-30 snapshot, so its first-release is 2024-05-30.
    backend = _FredBackend(
        release_dates=[date(2024, 4, 25), date(2024, 5, 30)],
        vintage_dates=[date(2024, 4, 25), date(2024, 5, 30)],
        snapshots={
            "2024-04-25": {"2024-01-01": 100.0},
            "2024-05-30": {"2024-01-01": 90.0, "2024-04-01": 200.0},
        },
    )
    _import(u14_session, backend, batch_key="u14-earliest")
    by_period = {
        e.reference_period: e for e in u14_session.query(ReleaseCalendarEntry).all()
    }
    assert by_period[date(2024, 1, 1)].scheduled_release == datetime(
        2024, 4, 25, tzinfo=UTC
    )
    assert by_period[date(2024, 4, 1)].scheduled_release == datetime(
        2024, 5, 30, tzinfo=UTC
    )


def test_same_value_vintage_stored_and_zero_revision(u14_session) -> None:
    _import(u14_session, _main_backend())
    # The same-value 2024-06-27 snapshot is STORED (not diffed away).
    same = (
        u14_session.query(NormalizedObservation)
        .filter_by(period=date(2024, 1, 1), vintage=date(2024, 6, 27))
        .one()
    )
    assert float(same.value) == 90.0
    chains = {c.period: c for c in build_revision_chains(_wire_rows(u14_session))}
    # 2024Q2: two same-value vintages -> a GENUINE zero revision via U09.
    q2 = chains["2024-04-01"]
    assert q2.status == "ok"
    assert q2.delta == 0.0
    assert q2.n_vintages == 2
    # 2024Q1 keeps all four vintages (incl. the same-value one).
    assert chains["2024-01-01"].n_vintages == 4


# --- three timepoints via the UNCHANGED U10 replay engine ------------------


def test_three_timepoints_replay(u14_session) -> None:
    _import(u14_session, _main_backend())
    rows = _wire_rows(u14_session)

    def verdict(cutoff):
        result = replay_at_cutoff(rows, cutoff)
        return next(s for s in result.selections if s.period == "2024-01-01")

    before = verdict(date(2024, 4, 24))
    assert before.status == "after_cutoff"  # nothing public yet
    assert before.selected_value is None

    first = verdict(date(2024, 4, 25))
    assert first.status == "ok"
    assert first.selected_value == 100.0
    assert first.selected_vintage == "2024-04-25"
    assert first.confirmed_release == "2024-04-25"

    revised = verdict(date(2024, 5, 30))
    assert revised.status == "ok"
    assert revised.selected_value == 90.0  # the first downward revision
    assert revised.selected_vintage == "2024-05-30"

    latest = verdict(date(2024, 8, 29))
    assert latest.status == "ok"
    assert latest.selected_value == 95.0


def test_no_lookahead_vintage_earlier_than_release() -> None:
    # A snapshot STORED early (vintage 2024-03-28) but PUBLISHED late
    # (confirmed release 2024-05-30) is never selected before its release.
    row = {
        "country_iso3": COUNTRY,
        "indicator_id": INDICATOR_ID,
        "unit": UNIT,
        "period": "2024-01-01",
        "vintage": "2024-03-28",
        "value": 100.0,
        "release_time": "2024-05-30T00:00:00+00:00",
        "retrieval_time": "2026-12-16T00:00:00+00:00",
        "source": {"system": "fred", "code": SERIES},
        "evidence_label": "real",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    early = replay_at_cutoff([row], date(2024, 5, 29))
    assert early.selections[0].status == "after_cutoff"
    assert early.selections[0].selected_value is None
    at_release = replay_at_cutoff([row], date(2024, 5, 30))
    assert at_release.selections[0].status == "ok"
    assert at_release.selections[0].selected_value == 100.0


# --- unconfirmed vintage keeps the retrieval proxy -------------------------


def test_unconfirmed_vintage_keeps_proxy(u14_session) -> None:
    backend = _FredBackend(
        release_dates=[date(2024, 5, 30)],
        vintage_dates=[date(2024, 3, 28), date(2024, 5, 30)],
        snapshots={
            "2024-03-28": {"2024-01-01": 100.0},  # archive-only
            "2024-05-30": {"2024-01-01": 90.0},  # confirmed
        },
    )
    _import(u14_session, backend, batch_key="u14-unconfirmed")
    archive = (
        u14_session.query(NormalizedObservation)
        .filter_by(vintage=date(2024, 3, 28))
        .one()
    )
    assert archive.release_time == archive.retrieval_time  # proxy, unconfirmed
    confirmed = (
        u14_session.query(NormalizedObservation)
        .filter_by(vintage=date(2024, 5, 30))
        .one()
    )
    assert confirmed.release_time == datetime(2024, 5, 30, tzinfo=UTC)
    assert confirmed.release_time != confirmed.retrieval_time
    # Official replay ignores the archive-only row entirely.
    rows = _wire_rows(u14_session)
    result = replay_at_cutoff(rows, date(2024, 5, 30))
    sel = next(s for s in result.selections if s.period == "2024-01-01")
    assert sel.status == "ok"
    assert sel.selected_vintage == "2024-05-30"
    assert sel.n_confirmed == 1


# --- duplicate import / batch_key uniqueness -------------------------------


def test_duplicate_import_new_key_skips(u14_session) -> None:
    backend = _main_backend()
    first = _import(u14_session, backend, batch_key="u14-k1")
    assert first.n_rows_inserted == 6
    second = _import(u14_session, backend, batch_key="u14-k2")
    assert second.n_rows_inserted == 0
    assert second.n_rows_skipped_duplicate == 6
    assert second.n_release_calendar_entries == 0  # insert-if-missing
    assert u14_session.query(NormalizedObservation).count() == 6
    assert u14_session.query(ReleaseCalendarEntry).count() == 2
    assert u14_session.query(VintageImportBatch).count() == 2
    # Raw archive is append-only: the re-fetch is archived again.
    assert second.n_raw_archived == 6


def test_duplicate_batch_key_refused_before_fetch(u14_session) -> None:
    backend = _main_backend()
    _import(u14_session, backend, batch_key="u14-same")
    calls_before = len(backend.calls)
    with pytest.raises(PersistError, match="already used"):
        _import(u14_session, backend, batch_key="u14-same")
    assert len(backend.calls) == calls_before  # refused BEFORE any fetch


# --- dry run: zero writes ---------------------------------------------------


def test_dry_run_zero_writes(u14_session) -> None:
    backend = _main_backend()
    result = _import(u14_session, backend, batch_key="u14-dry", dry_run=True)
    assert result.dry_run is True
    assert result.planned_vintages == 5
    assert result.n_vintages_fetched == 0
    assert result.n_rows_inserted == 0
    assert result.per_vintage == ()
    # No writes of any kind.
    assert u14_session.query(VintageImportBatch).count() == 0
    assert u14_session.query(NormalizedObservation).count() == 0
    assert u14_session.query(RawObservation).count() == 0
    assert u14_session.query(ReleaseCalendarEntry).count() == 0
    # Metadata read-only GETs happened; NO observation fetch.
    paths = [p for p, _ in backend.calls]
    assert any(p.endswith("/series/vintagedates") for p in paths)
    assert any(p.endswith("/release/dates") for p in paths)
    assert not any(p.endswith("/series/observations") for p in paths)


# --- failing vintage rolls back only itself --------------------------------


def test_failed_vintage_rolls_back_only_itself(u14_session) -> None:
    backend = _FredBackend(
        release_dates=[date(2024, 4, 25), date(2024, 5, 30), date(2024, 6, 27)],
        vintage_dates=[date(2024, 4, 25), date(2024, 5, 30), date(2024, 6, 27)],
        snapshots={
            "2024-04-25": {"2024-01-01": 100.0},
            "2024-05-30": {"2024-01-01": 90.0},
            "2024-06-27": {"2024-01-01": "abc"},  # non-numeric -> fetch_failed
        },
    )
    with pytest.raises(ConnectorError, match="non-numeric"):
        _import(u14_session, backend, batch_key="u14-fail")
    # Earlier vintages stay committed; the failing one left nothing.
    rows = u14_session.query(NormalizedObservation).all()
    assert {r.vintage for r in rows} == {date(2024, 4, 25), date(2024, 5, 30)}
    assert u14_session.query(RawObservation).count() == 2
    batch = u14_session.query(VintageImportBatch).one()
    assert batch.status == "failed"
    assert batch.finished_at is not None
    assert batch.n_vintages_fetched == 2
    failure = batch.manifest[-1]
    assert failure["vintage"] == "2024-06-27"
    assert failure["status"] == "failed"
    assert failure["category"] == "fetch_failed"
    assert "2024-06-27" in batch.notes


# --- include_latest_full_history -------------------------------------------


def test_include_latest_full_history_backfill(u14_session) -> None:
    backend = _main_backend()
    # Add pre-window history at the latest vintage (2024-08-29).
    backend.snapshots["2024-08-29"]["2023-10-01"] = 50.0
    result = _import(
        u14_session, backend, batch_key="u14-full", include_latest_full_history=True
    )
    # 5 window vintages + 1 full-history fetch; the extra fetch re-archives the
    # latest vintage's window identities (skipped) and adds the backfill period.
    assert result.n_vintages_fetched == 6
    assert result.n_rows_inserted == 7  # 6 window + 1 backfill (2023-10-01)
    # The full-history fetch re-sees 2024-08-29's one window identity (skip);
    # the pre-window backfill period is new.
    assert result.n_rows_skipped_duplicate == 1
    # Backfill period is OUTSIDE the observation window -> NO fabricated
    # first-release calendar entry.
    assert result.n_release_calendar_entries == 2
    backfill = (
        u14_session.query(NormalizedObservation)
        .filter_by(period=date(2023, 10, 1))
        .one()
    )
    assert float(backfill.value) == 50.0
    assert (
        u14_session.query(ReleaseCalendarEntry)
        .filter_by(reference_period=date(2023, 10, 1))
        .count()
        == 0
    )


# --- rollback (recovery rehearsal) -----------------------------------------


def test_rollback_removes_exactly_batch_rows(u14_session) -> None:
    _import(u14_session, _main_backend(), batch_key="u14-roll")
    assert u14_session.query(NormalizedObservation).count() == 6
    assert u14_session.query(RawObservation).count() == 6
    assert u14_session.query(ReleaseCalendarEntry).count() == 2
    report = ah.rollback_import_batch(u14_session, "u14-roll")
    assert report["n_normalized_deleted"] == 6
    assert report["n_raw_deleted"] == 6
    assert report["n_calendar_deleted"] == 2
    assert u14_session.query(NormalizedObservation).count() == 0
    assert u14_session.query(RawObservation).count() == 0
    assert u14_session.query(ReleaseCalendarEntry).count() == 0
    assert u14_session.query(VintageImportBatch).count() == 0


def test_rollback_refuses_altered_value(u14_session) -> None:
    _import(u14_session, _main_backend(), batch_key="u14-alter")
    row = (
        u14_session.query(NormalizedObservation)
        .filter_by(period=date(2024, 1, 1), vintage=date(2024, 4, 25))
        .one()
    )
    row.value = 999.0  # alter stored data
    u14_session.commit()
    with pytest.raises(PersistError, match="differs from the manifest"):
        ah.rollback_import_batch(u14_session, "u14-alter")
    # Nothing deleted.
    assert u14_session.query(NormalizedObservation).count() == 6
    assert u14_session.query(VintageImportBatch).count() == 1


def test_rollback_refuses_altered_release_time(u14_session) -> None:
    _import(u14_session, _main_backend(), batch_key="u14-alter-rt")
    row = (
        u14_session.query(NormalizedObservation)
        .filter_by(period=date(2024, 1, 1), vintage=date(2024, 4, 25))
        .one()
    )
    row.release_time = datetime(2024, 4, 26, tzinfo=UTC)
    u14_session.commit()
    with pytest.raises(PersistError, match="differs from the manifest"):
        ah.rollback_import_batch(u14_session, "u14-alter-rt")
    assert u14_session.query(NormalizedObservation).count() == 6


def test_rollback_refuses_missing_batch(u14_session) -> None:
    with pytest.raises(PersistError, match="not found"):
        ah.rollback_import_batch(u14_session, "u14-nope")


def test_rollback_refuses_running_batch(u14_session) -> None:
    u14_session.add(
        VintageImportBatch(
            batch_key="u14-running",
            indicator_id=INDICATOR_ID,
            country_iso3=COUNTRY,
            source_system="fred",
            source_code=SERIES,
            vintage_start=VINTAGE_START,
            vintage_end=VINTAGE_END,
            started_at=datetime.now(UTC),
            status="running",
            manifest=[],
        )
    )
    u14_session.commit()
    with pytest.raises(PersistError, match="still running"):
        ah.rollback_import_batch(u14_session, "u14-running")
    assert u14_session.query(VintageImportBatch).count() == 1


def test_rollback_refuses_missing_recorded_row(u14_session) -> None:
    _import(u14_session, _main_backend(), batch_key="u14-missing")
    row = (
        u14_session.query(NormalizedObservation)
        .filter_by(period=date(2024, 1, 1), vintage=date(2024, 4, 25))
        .one()
    )
    u14_session.delete(row)
    u14_session.commit()
    with pytest.raises(PersistError, match="missing"):
        ah.rollback_import_batch(u14_session, "u14-missing")
    assert u14_session.query(NormalizedObservation).count() == 5


# --- reference-data guard ---------------------------------------------------


def test_import_requires_reference_data(session) -> None:
    # No Indicator/Country seeded -> clear PersistError before any fetch.
    backend = _main_backend()
    with pytest.raises(PersistError, match="not registered"):
        _import(session, backend, batch_key="u14-noref")
    assert len(backend.calls) == 0


# --- CLI --------------------------------------------------------------------


def test_cli_parser_parses_usage_line() -> None:
    args = ah.build_parser().parse_args(
        [
            "--series-id",
            "GDPC1",
            "--indicator",
            INDICATOR_ID,
            "--country",
            "USA",
            "--release-id",
            "53",
            "--vintage-start",
            "2023-01-01",
            "--vintage-end",
            "2026-12-16",
            "--observation-start",
            "2023-01-01",
            "--batch-key",
            "KEY",
            "--include-latest-full-history",
            "--dry-run",
        ]
    )
    assert args.series_id == "GDPC1"
    assert args.release_id == 53
    assert args.vintage_start == date(2023, 1, 1)
    assert args.vintage_end == date(2026, 12, 16)
    assert args.observation_start == date(2023, 1, 1)
    assert args.observation_end is None
    assert args.include_latest_full_history is True
    assert args.dry_run is True


_CLI_ARGS = [
    "--series-id",
    "GDPC1",
    "--indicator",
    INDICATOR_ID,
    "--country",
    "USA",
    "--release-id",
    "53",
    "--vintage-start",
    "2024-01-01",
    "--vintage-end",
    "2024-12-31",
    "--batch-key",
    "u14-cli",
    "--db-url",
    "postgresql+psycopg://macropulse:macropulse@localhost:5432/macropulse_test",
]


def test_cli_dry_run_exit_zero(monkeypatch, capsys) -> None:
    captured = {}

    def fake_import(session, connector, **kwargs):
        captured.update(kwargs)
        return ah.ImportResult(
            batch_key=kwargs["batch_key"], dry_run=True, planned_vintages=5
        )

    monkeypatch.setattr(ah, "import_vintage_chain", fake_import)
    code = ah.main([*_CLI_ARGS, "--dry-run"])
    assert code == 0
    assert captured["dry_run"] is True
    out = capsys.readouterr().out
    assert "planned_vintages=5" in out
    assert KEY not in out  # sanitized counts only


def test_cli_failure_exit_two(monkeypatch, capsys) -> None:
    def fake_import(session, connector, **kwargs):
        raise ConnectorError("GDPC1: HTTP 503 from FRED")

    monkeypatch.setattr(ah, "import_vintage_chain", fake_import)
    code = ah.main(_CLI_ARGS)
    assert code == 2
    out = capsys.readouterr().out
    assert "import failed" in out
    assert KEY not in out
