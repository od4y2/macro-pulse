"""U10 replay-engine tests (subagent B: views/replay.py).

ISOLATED SYNTHETIC fixtures ONLY (every row evidence_label="synthetic"),
per evidence/U10/contract.md: the live DB has ZERO confirmed public
release dates (release_time == retrieval_time for all 8126 rows - an
ingestion proxy), so the replay LOGIC is pinned on hand-derived synthetic
vintages (the January initial/revision/look-ahead-trap acceptance pins)
and the real-data SHAPE is pinned as the honest UNAVAILABLE history. No
live API calls, no DB, no numpy/scipy/pandas - every expected value below
is hand-derived from the contract, never read back from the engine under
test. Assertions are EXACT (== on every pinned string, date and value);
nothing is weakened to pass.

Run:
  env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
    ~/venvs/mp-dev/bin/python -m pytest tests/test_replay.py -q -p no:cacheprovider
"""

from __future__ import annotations

import ast
import copy
import csv
import dataclasses
import io
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from macropulse.views import replay

# --- synthetic fixture helpers (every row evidence_label="synthetic") -----------

JAN_PERIOD = "2026-01-01"
WB_CPI_CODE = "FP.CPI.TOTL.ZG"


def _obs(
    value: float | None,
    vintage: str,
    *,
    period: str = JAN_PERIOD,
    indicator_id: str = "cpi_inflation",
    country_iso3: str = "USA",
    unit: str = "percent",
    release_time: str | None = None,
    retrieval_time: str | None = None,
    source_system: str = "world_bank",
    source_code: str = WB_CPI_CODE,
    evidence_label: str = "synthetic",
    quality_grade: str = "official",
    missing_reason: str | None = None,
) -> dict:
    """One raw ObservationOut-shaped dict (ISO strings, nested source).

    The default stamps are EQUAL (release_time == retrieval_time) - the
    verified real-data ingestion-proxy shape - so a fixture row carries a
    confirmed public release ONLY when both stamps are given explicitly
    and distinct.
    """
    stamp = f"{vintage}T00:00:00"
    return {
        "indicator_id": indicator_id,
        "country_iso3": country_iso3,
        "period": period,
        "value": value,
        "unit": unit,
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjustment",
        "source": {
            "system": source_system,
            "code": source_code,
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": release_time if release_time is not None else stamp,
        "retrieval_time": retrieval_time if retrieval_time is not None else stamp,
        "vintage": vintage,
        "evidence_label": evidence_label,
        "quality_grade": quality_grade,
        "missing_reason": missing_reason,
    }


# Hand pins (contract ACCEPTANCE PINS): USA cpi_inflation period
# 2026-01-01, three vintages, OUT-OF-ORDER input. The trap is stored
# EARLY (vintage 2026-02-01) but published LATE (2026-04-01): selection
# by publication must never pick it before April 1.
INITIAL = _obs(
    2.1,
    "2026-02-10",
    release_time="2026-02-10T13:30:00Z",
    retrieval_time="2026-02-10T14:00:00Z",
)
REVISION = _obs(
    2.4,
    "2026-03-15",
    release_time="2026-03-15T13:30:00Z",
    retrieval_time="2026-03-15T14:00:00Z",
)
TRAP = _obs(
    2.9,
    "2026-02-01",
    release_time="2026-04-01T13:30:00Z",
    retrieval_time="2026-02-01T14:00:00Z",
)
ACCEPTANCE = [REVISION, TRAP, INITIAL]  # out-of-order input

# A February period with ONLY ingestion-proxy stamps (release == retrieval):
# no confirmed public release -> unverifiable, excluded + reported.
FEB_PROXY = _obs(3.0, "2026-03-01", period="2026-02-01")
# A February period WITH a confirmed public release (2026-03-01).
FEB_CONFIRMED = _obs(
    3.0,
    "2026-03-01",
    period="2026-02-01",
    release_time="2026-03-01T13:30:00Z",
    retrieval_time="2026-03-01T14:00:00Z",
)
SINGLE_CONFIRMED = [
    _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-10T13:30:00Z",
        retrieval_time="2026-02-10T14:00:00Z",
    )
]


def _real_shape_obs() -> list[dict]:
    """The verified real-data SHAPE, synthetic: every row release_time ==
    retrieval_time (ingestion proxy), two vintages, no multi-vintage
    group - ZERO confirmed public release dates."""
    return [
        _obs(
            2.5,
            "2026-09-01",
            indicator_id="gdp_real_growth",
            period="2023-01-01",
            source_code="NY.GDP.MKTP.KD.ZG",
        ),
        _obs(
            2.8,
            "2026-09-01",
            indicator_id="gdp_real_growth",
            period="2024-01-01",
            source_code="NY.GDP.MKTP.KD.ZG",
        ),
        _obs(3.1, "2026-09-10", period="2024-01-01"),
        _obs(2.9, "2026-09-10", period="2025-01-01"),
        _obs(
            4.0,
            "2026-09-10",
            indicator_id="policy_rate",
            period="2025-01-01",
            source_system="fred",
            source_code="FEDFUNDS",
        ),
    ]


def _sel(obs: list[dict], cutoff: date | None) -> replay.ReplaySelection:
    result = replay.replay_at_cutoff(obs, cutoff)
    assert len(result.selections) == 1
    return result.selections[0]


# --- constants + frozen structures (exact per the contract) ----------------------


def test_replay_statuses_exact_tuple() -> None:
    assert replay.REPLAY_STATUSES == (
        "ok",
        "no_confirmed_release",
        "after_cutoff",
        "empty",
    )


def test_replay_modes_exact_tuple() -> None:
    assert replay.REPLAY_MODES == ("latest", "historical")


def test_archive_states_exact_tuple() -> None:
    assert replay.ARCHIVE_STATES == ("available", "incomplete", "unavailable")


def test_replay_csv_header_exact_19_cols() -> None:
    assert replay.REPLAY_CSV_HEADER == (
        "country_iso3",
        "indicator_id",
        "unit",
        "period",
        "replay_mode",
        "replay_cutoff",
        "selected_vintage",
        "selected_value",
        "confirmed_release",
        "retrieval_time",
        "status",
        "n_vintages",
        "n_confirmed",
        "n_available_at_cutoff",
        "source_system",
        "source_code",
        "evidence_label",
        "quality_grade",
        "missing_reason",
    )
    assert len(replay.REPLAY_CSV_HEADER) == 19


def test_replay_selection_fields_exact_and_frozen() -> None:
    assert [f.name for f in dataclasses.fields(replay.ReplaySelection)] == [
        "country_iso3",
        "indicator_id",
        "unit",
        "period",
        "selected_vintage",
        "selected_value",
        "confirmed_release",
        "retrieval_time",
        "status",
        "n_vintages",
        "n_confirmed",
        "n_available_at_cutoff",
        "source_system",
        "source_code",
        "evidence_label",
        "quality_grade",
        "missing_reason",
        "selected_row",
    ]
    sel = _sel(SINGLE_CONFIRMED, date(2026, 2, 10))
    with pytest.raises(dataclasses.FrozenInstanceError):
        sel.selected_value = 9.9


def test_replay_result_fields_exact_and_frozen() -> None:
    assert [f.name for f in dataclasses.fields(replay.ReplayResult)] == [
        "selections",
        "selected_rows",
        "cutoff",
        "mode",
        "n_rows",
        "n_groups",
        "n_ok",
        "n_excluded_no_release",
        "n_excluded_after_cutoff",
        "archive_state",
        "confirmed_release_count",
        "exclusions",
    ]
    result = replay.replay_at_cutoff(SINGLE_CONFIRMED, date(2026, 2, 10))
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.n_ok = 5


# --- confirmed_release_index (never implied from ingestion alone) -----------------


def test_index_acceptance_keys_and_utc_values_exact() -> None:
    index = replay.confirmed_release_index(ACCEPTANCE)
    assert index == {
        ("USA", "cpi_inflation", "percent", JAN_PERIOD, "2026-02-10"): datetime(
            2026, 2, 10, 13, 30, tzinfo=UTC
        ),
        ("USA", "cpi_inflation", "percent", JAN_PERIOD, "2026-03-15"): datetime(
            2026, 3, 15, 13, 30, tzinfo=UTC
        ),
        # The trap's confirmed publication is APRIL 1 - not its early vintage.
        ("USA", "cpi_inflation", "percent", JAN_PERIOD, "2026-02-01"): datetime(
            2026, 4, 1, 13, 30, tzinfo=UTC
        ),
    }
    for dt in index.values():
        assert dt.tzinfo is not None
        assert dt.utcoffset() == UTC.utcoffset(None)


def test_index_equal_stamps_absent() -> None:
    # The default fixture stamps are equal: an ingestion proxy, NEVER a
    # confirmed public release (the verified real-data condition).
    assert replay.confirmed_release_index([_obs(2.1, "2026-02-10")]) == {}
    assert replay.confirmed_release_index(_real_shape_obs()) == {}


def test_index_equal_instants_different_offsets_absent() -> None:
    # 09:00-05:00 == 14:00Z: the SAME instant written differently is still
    # ingestion, not a distinct publication.
    row = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-10T14:00:00+00:00",
        retrieval_time="2026-02-10T09:00:00-05:00",
    )
    assert replay.confirmed_release_index([row]) == {}


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("release_time", "not-a-timestamp"),
        ("retrieval_time", "yesterday"),
        ("release_time", None),
        ("release_time", 20260210),
    ],
)
def test_index_non_parseable_absent_excluded_not_fabricated(
    field: str, bad: object
) -> None:
    row = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-10T13:30:00Z",
        retrieval_time="2026-02-10T14:00:00Z",
    )
    row[field] = bad
    assert replay.confirmed_release_index([row]) == {}
    result = replay.replay_at_cutoff([row], date(2026, 12, 16))
    sel = result.selections[0]
    assert sel.status == "no_confirmed_release"
    assert sel.selected_row is None
    assert sel.confirmed_release is None
    assert result.confirmed_release_count == 0
    assert result.archive_state == "unavailable"
    assert result.exclusions[0]["reason"] == "no_confirmed_release"


def test_index_naive_stamps_read_as_utc() -> None:
    # Documented convention: the service serves UTC; a naive ISO stamp is
    # read as UTC (never a manufactured date).
    row = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-10T13:30:00",
        retrieval_time="2026-02-10T14:00:00",
    )
    assert replay.confirmed_release_index([row]) == {
        ("USA", "cpi_inflation", "percent", JAN_PERIOD, "2026-02-10"): datetime(
            2026, 2, 10, 13, 30, tzinfo=UTC
        )
    }


def test_index_offset_normalized_to_utc() -> None:
    # 08:30-05:00 == 13:30Z (hand-derived: +5h).
    row = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-10T08:30:00-05:00",
        retrieval_time="2026-02-10T14:00:00Z",
    )
    assert replay.confirmed_release_index([row]) == {
        ("USA", "cpi_inflation", "percent", JAN_PERIOD, "2026-02-10"): datetime(
            2026, 2, 10, 13, 30, tzinfo=UTC
        )
    }
    sel = _sel([row], date(2026, 2, 10))
    assert sel.status == "ok"
    assert sel.confirmed_release == "2026-02-10"


def test_index_duplicate_key_latest_wins_order_independent() -> None:
    early = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-10T13:30:00Z",
        retrieval_time="2026-02-10T14:00:00Z",
    )
    late = _obs(
        2.9,
        "2026-02-10",
        release_time="2026-02-11T13:30:00Z",
        retrieval_time="2026-02-11T14:00:00Z",
    )
    expected = {
        ("USA", "cpi_inflation", "percent", JAN_PERIOD, "2026-02-10"): datetime(
            2026, 2, 11, 13, 30, tzinfo=UTC
        )
    }
    assert replay.confirmed_release_index([early, late]) == expected
    assert replay.confirmed_release_index([late, early]) == expected


# --- HAND PIN: the contract acceptance cutoffs (look-ahead prevention) -------------


def test_feb9_cutoff_january_nothing() -> None:
    result = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 2, 9))
    assert result.mode == "historical"
    assert result.cutoff == date(2026, 2, 9)
    assert result.n_rows == 3
    assert result.n_groups == 1
    assert result.n_ok == 0
    assert result.n_excluded_after_cutoff == 1
    assert result.n_excluded_no_release == 0
    assert result.confirmed_release_count == 3
    # Confirmed releases exist but NONE is public at Feb 9 -> incomplete.
    assert result.archive_state == "incomplete"
    assert result.selected_rows == ()
    sel = result.selections[0]
    assert sel.period == JAN_PERIOD
    assert sel.status == "after_cutoff"
    assert sel.selected_row is None
    assert sel.selected_value is None
    assert sel.selected_vintage is None
    assert sel.confirmed_release is None
    assert sel.retrieval_time == ""
    assert sel.n_vintages == 3
    assert sel.n_confirmed == 3
    assert sel.n_available_at_cutoff == 0
    assert len(result.exclusions) == 1
    exc = result.exclusions[0]
    assert exc["period"] == JAN_PERIOD
    assert exc["reason"] == "after_cutoff"
    assert exc["n_vintages"] == 3
    assert "2026-02-09" in exc["detail"]


def test_feb10_cutoff_initial_release() -> None:
    result = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 2, 10))
    sel = result.selections[0]
    assert sel.status == "ok"
    assert sel.selected_value == 2.1
    assert sel.selected_vintage == "2026-02-10"
    assert sel.confirmed_release == "2026-02-10"
    assert sel.retrieval_time == "2026-02-10T14:00:00Z"
    assert sel.selected_row is INITIAL  # the FULL served dict, identity kept
    assert sel.n_vintages == 3
    assert sel.n_confirmed == 3
    assert sel.n_available_at_cutoff == 1
    # The revision (Mar 15) and the trap (Apr 1) are NOT selected.
    assert sel.selected_row is not REVISION
    assert sel.selected_row is not TRAP
    assert result.selected_rows == (INITIAL,)
    assert result.selected_rows[0] is INITIAL
    assert result.n_ok == 1
    assert result.archive_state == "available"
    assert result.exclusions == ()
    assert result.confirmed_release_count == 3


def test_mar15_cutoff_revision_trap_still_excluded() -> None:
    result = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 3, 15))
    sel = result.selections[0]
    assert sel.status == "ok"
    assert sel.selected_value == 2.4
    assert sel.selected_vintage == "2026-03-15"
    assert sel.confirmed_release == "2026-03-15"
    assert sel.selected_row is REVISION
    assert sel.n_available_at_cutoff == 2  # initial + revision; NOT the trap
    assert sel.selected_row is not TRAP
    assert result.selected_rows == (REVISION,)
    assert result.archive_state == "available"
    assert result.exclusions == ()


def test_apr1_cutoff_trap_selected() -> None:
    result = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 4, 1))
    sel = result.selections[0]
    assert sel.status == "ok"
    assert sel.selected_value == 2.9
    # The trap's EARLY vintage travels untouched once its publication arrives.
    assert sel.selected_vintage == "2026-02-01"
    assert sel.confirmed_release == "2026-04-01"
    assert sel.retrieval_time == "2026-02-01T14:00:00Z"
    assert sel.selected_row is TRAP
    assert sel.n_available_at_cutoff == 3
    assert result.selected_rows == (TRAP,)
    assert result.archive_state == "available"


def test_latest_mode_january_trap() -> None:
    result = replay.replay_at_cutoff(ACCEPTANCE, None)
    assert result.mode == "latest"
    assert result.cutoff is None
    sel = result.selections[0]
    assert sel.status == "ok"
    assert sel.selected_value == 2.9
    assert sel.confirmed_release == "2026-04-01"
    assert sel.selected_row is TRAP
    # Latest mode: every confirmed release is available.
    assert sel.n_available_at_cutoff == sel.n_confirmed == 3
    assert result.archive_state == "available"
    assert result.exclusions == ()


@pytest.mark.parametrize(
    ("cutoff", "expected_value"),
    [
        (date(2026, 2, 10), 2.1),
        (date(2026, 3, 15), 2.4),
        (date(2026, 3, 31), 2.4),
    ],
)
def test_trap_never_selected_before_publication(
    cutoff: date, expected_value: float
) -> None:
    # The trap's vintage 2026-02-01 is the EARLIEST stored - selection by
    # publication must never pick it before 2026-04-01 (look-ahead).
    sel = _sel(ACCEPTANCE, cutoff)
    assert sel.selected_value == expected_value
    assert sel.selected_value != 2.9
    assert sel.selected_row is not TRAP
    assert sel.selected_vintage != "2026-02-01"


def test_input_order_never_matters() -> None:
    for cutoff in (date(2026, 2, 9), date(2026, 2, 10), date(2026, 3, 15), None):
        base = replay.replay_at_cutoff(ACCEPTANCE, cutoff)
        assert replay.replay_at_cutoff(list(reversed(ACCEPTANCE)), cutoff) == base
        rotated = [ACCEPTANCE[1], ACCEPTANCE[2], ACCEPTANCE[0]]
        assert replay.replay_at_cutoff(rotated, cutoff) == base


def test_input_rows_never_mutated() -> None:
    obs = copy.deepcopy([*ACCEPTANCE, FEB_PROXY, FEB_CONFIRMED])
    before = copy.deepcopy(obs)
    meta = {"cpi_inflation": {"name": "Consumer price inflation (annual %)"}}
    replay.confirmed_release_index(obs)
    for cutoff in (date(2026, 2, 10), None):
        result = replay.replay_at_cutoff(obs, cutoff)
        replay.replay_history_rows(result)
        replay.replay_exclusions_rows(result)
        replay.replay_export_csv(result)
    replay.latest_releases_rows(obs, meta)
    assert obs == before


# --- no-release periods + the REAL-data shape (honest UNAVAILABLE) -----------------


def test_no_release_period_excluded_and_reported() -> None:
    obs = [*ACCEPTANCE, FEB_PROXY]
    for cutoff in (date(2026, 4, 1), None):
        result = replay.replay_at_cutoff(obs, cutoff)
        assert result.n_groups == 2
        assert result.n_ok == 1
        assert result.n_excluded_no_release == 1
        assert result.confirmed_release_count == 3
        assert result.archive_state == "incomplete"
        by_period = {s.period: s for s in result.selections}
        assert by_period[JAN_PERIOD].status == "ok"
        feb = by_period["2026-02-01"]
        assert feb.status == "no_confirmed_release"
        assert feb.n_vintages == 1
        assert feb.n_confirmed == 0
        assert feb.n_available_at_cutoff == 0
        assert feb.selected_row is None
        assert feb.selected_value is None
        assert result.selected_rows == (TRAP,)
        assert len(result.exclusions) == 1
        exc = result.exclusions[0]
        assert exc["period"] == "2026-02-01"
        assert exc["reason"] == "no_confirmed_release"
        assert exc["n_vintages"] == 1
        assert "confirmed public release" in exc["detail"]


@pytest.mark.parametrize("cutoff", [None, date(2026, 12, 16)])
def test_real_shape_unavailable_history(cutoff: date | None) -> None:
    obs = _real_shape_obs()
    assert replay.confirmed_release_index(obs) == {}
    result = replay.replay_at_cutoff(obs, cutoff)
    assert result.n_rows == 5
    assert result.n_groups == 5
    assert result.confirmed_release_count == 0
    assert result.archive_state == "unavailable"
    assert result.n_ok == 0
    assert result.n_excluded_no_release == 5
    assert result.n_excluded_after_cutoff == 0
    assert result.selected_rows == ()
    assert all(s.status == "no_confirmed_release" for s in result.selections)
    assert all(s.selected_row is None for s in result.selections)
    # EVERY excluded period is named in the exclusions report.
    assert len(result.exclusions) == 5
    assert all(e["reason"] == "no_confirmed_release" for e in result.exclusions)
    assert sorted(e["period"] for e in result.exclusions) == [
        "2023-01-01",
        "2024-01-01",
        "2024-01-01",
        "2025-01-01",
        "2025-01-01",
    ]
    for row in replay.replay_history_rows(result):
        assert row["status"] == "no_confirmed_release"
        assert row["confirmed_release"] == "unavailable"
        assert row["selected_vintage"] == "missing"
        assert row["selected_value"] == "missing (no reason recorded)"
    csv_rows = list(csv.reader(io.StringIO(replay.replay_export_csv(result))))
    assert len(csv_rows) == 1 + 5
    for row in csv_rows[1:]:
        assert row[10] == "no_confirmed_release"
        assert row[7] == ""  # no value fabricated
        assert row[16] == "synthetic"  # fixture evidence preserved verbatim


def test_real_shape_latest_releases_unavailable() -> None:
    meta = {
        "gdp_real_growth": {"name": "Real GDP growth (annual %)"},
        "cpi_inflation": {"name": "Consumer price inflation (annual %)"},
        "policy_rate": {"name": "Short-term policy rate (monthly %)"},
    }
    rows = replay.latest_releases_rows(_real_shape_obs(), meta)
    assert [r["indicator_id"] for r in rows] == [
        "gdp_real_growth",
        "cpi_inflation",
        "policy_rate",
    ]
    for row in rows:
        assert row["public_availability"] == "unavailable"
        assert (
            row["latest_confirmed_release"] == "unavailable (no confirmed release date)"
        )
    # Stored snapshots are STILL named - distinct from public availability.
    assert [r["latest_stored_vintage"] for r in rows] == [
        "2026-09-01",
        "2026-09-10",
        "2026-09-10",
    ]
    assert [r["latest_stored_period"] for r in rows] == [
        "2024-01-01",
        "2025-01-01",
        "2025-01-01",
    ]


# --- selection mechanics ------------------------------------------------------------


def test_single_vintage_confirmed_ok() -> None:
    sel = _sel(SINGLE_CONFIRMED, date(2026, 2, 10))
    assert sel.status == "ok"
    assert sel.n_vintages == 1
    assert sel.n_confirmed == 1
    assert sel.n_available_at_cutoff == 1
    assert sel.selected_value == 2.1
    assert sel.selected_row is SINGLE_CONFIRMED[0]
    result = replay.replay_at_cutoff(SINGLE_CONFIRMED, date(2026, 2, 10))
    assert result.archive_state == "available"
    # Before its confirmed release the same single vintage is after_cutoff.
    assert _sel(SINGLE_CONFIRMED, date(2026, 2, 9)).status == "after_cutoff"


def test_empty_input_result() -> None:
    for cutoff, mode in ((date(2026, 2, 10), "historical"), (None, "latest")):
        result = replay.replay_at_cutoff([], cutoff)
        assert result.selections == ()
        assert result.selected_rows == ()
        assert result.exclusions == ()
        assert result.n_rows == 0
        assert result.n_groups == 0
        assert result.n_ok == 0
        assert result.confirmed_release_count == 0
        assert result.archive_state == "unavailable"
        assert result.mode == mode
        assert replay.replay_history_rows(result) == []
        assert replay.replay_exclusions_rows(result) == []
        assert replay.replay_export_csv(result) == (
            ",".join(replay.REPLAY_CSV_HEADER) + "\r\n"
        )
    assert replay.latest_releases_rows([], {}) == []


def test_empty_selection_shapers_name_absence() -> None:
    # "empty" names a selection with NO stored row (constructible for the
    # display path, mirroring the U09 empty chain); the shapers must name
    # the absence, never fabricate a value or date.
    empty_sel = replay.ReplaySelection(
        country_iso3="USA",
        indicator_id="cpi_inflation",
        unit="percent",
        period=JAN_PERIOD,
        selected_vintage=None,
        selected_value=None,
        confirmed_release=None,
        retrieval_time="",
        status="empty",
        n_vintages=0,
        n_confirmed=0,
        n_available_at_cutoff=0,
        source_system="",
        source_code="",
        evidence_label="",
        quality_grade="",
        missing_reason=None,
        selected_row=None,
    )
    empty_result = replay.ReplayResult(
        selections=(empty_sel,),
        selected_rows=(),
        cutoff=date(2026, 2, 10),
        mode="historical",
        n_rows=0,
        n_groups=1,
        n_ok=0,
        n_excluded_no_release=0,
        n_excluded_after_cutoff=0,
        archive_state="unavailable",
        confirmed_release_count=0,
        exclusions=(
            {
                "period": JAN_PERIOD,
                "reason": "empty",
                "detail": "no stored vintage for this period",
                "n_vintages": 0,
            },
        ),
    )
    assert replay.replay_history_rows(empty_result) == [
        {
            "period": JAN_PERIOD,
            "unit": "percent",
            "selected_vintage": "missing",
            "selected_value": "missing (no reason recorded)",
            "confirmed_release": "unavailable",
            "status": "empty",
            "n_confirmed": 0,
            "n_available_at_cutoff": 0,
            "source": "unknown no code",
            "source_url": "",
        }
    ]
    assert replay.replay_exclusions_rows(empty_result) == [
        {
            "period": JAN_PERIOD,
            "reason": "empty",
            "detail": "no stored vintage for this period",
            "n_vintages": 0,
        }
    ]
    csv_rows = list(csv.reader(io.StringIO(replay.replay_export_csv(empty_result))))
    assert csv_rows[1] == [
        "USA",
        "cpi_inflation",
        "percent",
        JAN_PERIOD,
        "historical",
        "2026-02-10",
        "",
        "",
        "",
        "",
        "empty",
        "0",
        "0",
        "0",
        "",
        "",
        "",
        "",
        "",
    ]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("unit", "percent_per_year"),
        ("period", "2026-02-01"),
        ("country_iso3", "DEU"),
        ("indicator_id", "unemployment_rate"),
    ],
)
def test_grouping_different_key_separate_selections(field: str, value: str) -> None:
    base = SINGLE_CONFIRMED[0]
    other = _obs(
        3.0,
        "2026-02-10",
        release_time="2026-02-10T13:30:00Z",
        retrieval_time="2026-02-10T14:00:00Z",
        **{field: value},
    )
    result = replay.replay_at_cutoff([base, other], date(2026, 12, 16))
    assert result.n_groups == 2
    assert result.n_ok == 2
    assert result.archive_state == "available"
    assert all(s.n_vintages == 1 for s in result.selections)
    changed = next(s for s in result.selections if getattr(s, field) == value)
    assert changed.selected_value == 3.0
    kept = next(s for s in result.selections if s is not changed)
    assert kept.selected_value == 2.1
    assert kept.selected_row is base


def test_selections_sorted_by_period_country_indicator_unit() -> None:
    def _confirmed(period: str, country: str, indicator: str) -> dict:
        return _obs(
            2.1,
            "2026-02-10",
            period=period,
            country_iso3=country,
            indicator_id=indicator,
            release_time="2026-02-10T13:30:00Z",
            retrieval_time="2026-02-10T14:00:00Z",
        )

    obs = [
        _confirmed("2026-02-01", "USA", "cpi_inflation"),
        _confirmed("2026-01-01", "USA", "unemployment_rate"),
        _confirmed("2026-01-01", "DEU", "cpi_inflation"),
        _confirmed("2026-01-01", "USA", "cpi_inflation"),
    ]
    result = replay.replay_at_cutoff(obs, date(2026, 12, 16))
    assert [(s.period, s.country_iso3, s.indicator_id) for s in result.selections] == [
        ("2026-01-01", "DEU", "cpi_inflation"),
        ("2026-01-01", "USA", "cpi_inflation"),
        ("2026-01-01", "USA", "unemployment_rate"),
        ("2026-02-01", "USA", "cpi_inflation"),
    ]
    assert [r["period"] for r in result.selected_rows] == [
        "2026-01-01",
        "2026-01-01",
        "2026-01-01",
        "2026-02-01",
    ]


def test_tiebreak_same_release_latest_vintage_wins() -> None:
    early = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-12T13:30:00Z",
        retrieval_time="2026-02-12T14:00:00Z",
    )
    late = _obs(
        2.4,
        "2026-02-11",
        release_time="2026-02-12T13:30:00Z",
        retrieval_time="2026-02-12T14:00:00Z",
    )
    for obs in ([early, late], [late, early]):
        sel = _sel(obs, date(2026, 2, 12))
        assert sel.status == "ok"
        assert sel.selected_vintage == "2026-02-11"
        assert sel.selected_value == 2.4
        assert sel.selected_row is late


def test_same_vintage_reingestion_preserves_value_or_refuses_conflict() -> None:
    first = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-12T13:30:00Z",
        retrieval_time="2026-02-12T14:00:00Z",
    )
    second = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-12T13:30:00Z",
        retrieval_time="2026-02-12T15:00:00Z",
    )
    for obs in ([first, second], [second, first]):
        sel = _sel(obs, date(2026, 2, 12))
        assert sel.status == "ok"
        assert sel.selected_value == 2.1
        assert sel.retrieval_time == "2026-02-12T15:00:00Z"
        assert sel.selected_row is second
    with pytest.raises(ValueError, match="Conflicting evidence"):
        _sel([first, dict(second, value=2.4)], date(2026, 2, 12))


def test_explicit_confirmed_releases_parameter_honored() -> None:
    index = replay.confirmed_release_index(ACCEPTANCE)
    initial_key = ("USA", "cpi_inflation", "percent", JAN_PERIOD, "2026-02-10")
    restricted = {initial_key: index[initial_key]}
    result = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 3, 15), restricted)
    sel = result.selections[0]
    # Only the initial release is confirmed in the supplied index: the
    # revision/trap rows are unverifiable under it, never fabricated.
    assert sel.status == "ok"
    assert sel.selected_value == 2.1
    assert sel.n_confirmed == 1
    assert sel.n_available_at_cutoff == 1
    assert result.confirmed_release_count == 1
    assert result.archive_state == "available"
    empty = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 3, 15), {})
    assert empty.selections[0].status == "no_confirmed_release"
    assert empty.confirmed_release_count == 0
    assert empty.archive_state == "unavailable"


def test_explicit_full_index_equals_built_index() -> None:
    for cutoff in (date(2026, 2, 10), date(2026, 3, 15), None):
        assert replay.replay_at_cutoff(
            ACCEPTANCE, cutoff, replay.confirmed_release_index(ACCEPTANCE)
        ) == replay.replay_at_cutoff(ACCEPTANCE, cutoff)


# --- boundary: day precision, timezone normalization, missingness -------------------


@pytest.mark.parametrize("release", ["2026-02-10T23:59:00Z", "2026-02-10T23:59:59Z"])
def test_day_precision_inclusive_release_on_cutoff_day(release: str) -> None:
    # A release timestamped ANY time on the cutoff UTC day IS available.
    row = _obs(
        2.1,
        "2026-02-10",
        release_time=release,
        retrieval_time="2026-02-11T00:00:00Z",
    )
    sel = _sel([row], date(2026, 2, 10))
    assert sel.status == "ok"
    assert sel.confirmed_release == "2026-02-10"
    assert sel.selected_value == 2.1


def test_next_day_midnight_not_available() -> None:
    row = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-11T00:00:00Z",
        retrieval_time="2026-02-11T00:00:30Z",
    )
    before = _sel([row], date(2026, 2, 10))
    assert before.status == "after_cutoff"
    assert before.n_available_at_cutoff == 0
    assert before.selected_row is None
    on_day = _sel([row], date(2026, 2, 11))
    assert on_day.status == "ok"
    assert on_day.confirmed_release == "2026-02-11"


@pytest.mark.parametrize(
    ("release", "cutoff_ok", "cutoff_excluded", "release_date"),
    [
        # 2026-02-11T01:00+02:00 == 2026-02-10T23:00Z (hand-derived: -2h).
        (
            "2026-02-11T01:00:00+02:00",
            date(2026, 2, 10),
            date(2026, 2, 9),
            "2026-02-10",
        ),
        # 2026-02-10T23:00-05:00 == 2026-02-11T04:00Z (hand-derived: +5h).
        (
            "2026-02-10T23:00:00-05:00",
            date(2026, 2, 11),
            date(2026, 2, 10),
            "2026-02-11",
        ),
    ],
)
def test_offset_release_normalizes_across_day_boundary(
    release: str, cutoff_ok: date, cutoff_excluded: date, release_date: str
) -> None:
    row = _obs(
        2.1,
        "2026-02-10",
        release_time=release,
        retrieval_time="2026-02-12T00:00:00Z",
    )
    ok = _sel([row], cutoff_ok)
    assert ok.status == "ok"
    assert ok.confirmed_release == release_date  # the UTC date, not the local one
    excluded = _sel([row], cutoff_excluded)
    assert excluded.status == "after_cutoff"
    assert excluded.selected_row is None


def test_missing_value_selected_never_zero_filled() -> None:
    row = _obs(
        None,
        "2026-02-10",
        release_time="2026-02-10T13:30:00Z",
        retrieval_time="2026-02-10T14:00:00Z",
        missing_reason="source_no_data",
    )
    result = replay.replay_at_cutoff([row], date(2026, 2, 10))
    sel = result.selections[0]
    # A confirmed release of a NULL row is still the selected snapshot;
    # its missingness travels untouched - never zero, never interpolated.
    assert sel.status == "ok"
    assert sel.selected_value is None
    assert sel.selected_row is row
    assert sel.missing_reason == "source_no_data"
    assert result.selected_rows == (row,)
    history = replay.replay_history_rows(result)[0]
    assert history["selected_value"] == "missing (source_no_data)"
    csv_rows = list(csv.reader(io.StringIO(replay.replay_export_csv(result))))
    assert csv_rows[1][7] == ""
    assert csv_rows[1][18] == "source_no_data"


# --- history rows (exact keys + full-precision cells + source links) ----------------


def test_history_keys_exact() -> None:
    result = replay.replay_at_cutoff([*ACCEPTANCE, FEB_PROXY], date(2026, 4, 1))
    rows = replay.replay_history_rows(result)
    assert len(rows) == 2
    for row in rows:
        assert list(row) == [
            "period",
            "unit",
            "selected_vintage",
            "selected_value",
            "confirmed_release",
            "status",
            "n_confirmed",
            "n_available_at_cutoff",
            "source",
            "source_url",
        ]


def test_history_ok_row_exact() -> None:
    result = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 2, 10))
    assert replay.replay_history_rows(result) == [
        {
            "period": JAN_PERIOD,
            "unit": "percent",
            "selected_vintage": "2026-02-10",
            "selected_value": "2.1",
            "confirmed_release": "2026-02-10",
            "status": "ok",
            "n_confirmed": 3,
            "n_available_at_cutoff": 1,
            "source": "World Bank FP.CPI.TOTL.ZG",
            "source_url": "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG",
        }
    ]


def test_history_after_cutoff_row_names_absence() -> None:
    result = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 2, 9))
    assert replay.replay_history_rows(result) == [
        {
            "period": JAN_PERIOD,
            "unit": "percent",
            "selected_vintage": "missing",
            "selected_value": "missing (no reason recorded)",
            "confirmed_release": "unavailable",
            "status": "after_cutoff",
            "n_confirmed": 3,
            "n_available_at_cutoff": 0,
            # Provenance of the latest STORED snapshot (the revision) -
            # named, never a selected-release claim.
            "source": "World Bank FP.CPI.TOTL.ZG",
            "source_url": "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG",
        }
    ]


def test_history_values_full_precision_repr() -> None:
    row = _obs(
        3.141592653589793,
        "2026-02-10",
        release_time="2026-02-10T13:30:00Z",
        retrieval_time="2026-02-10T14:00:00Z",
    )
    result = replay.replay_at_cutoff([row], date(2026, 2, 10))
    assert replay.replay_history_rows(result)[0]["selected_value"] == repr(
        3.141592653589793
    )


@pytest.mark.parametrize(
    ("system", "code", "label", "url"),
    [
        (
            "fred",
            "FEDFUNDS",
            "FRED FEDFUNDS",
            "https://fred.stlouisfed.org/series/FEDFUNDS",
        ),
        ("ilostat", "UNE_TUNE_A", "ILOSTAT UNE_TUNE_A", ""),
        ("unknown_system", "X1", "unknown_system X1", ""),
    ],
)
def test_history_source_label_and_url(
    system: str, code: str, label: str, url: str
) -> None:
    row = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-10T13:30:00Z",
        retrieval_time="2026-02-10T14:00:00Z",
        source_system=system,
        source_code=code,
    )
    result = replay.replay_at_cutoff([row], date(2026, 2, 10))
    history = replay.replay_history_rows(result)[0]
    assert history["source"] == label
    assert history["source_url"] == url


def test_exclusions_rows_keys_and_content() -> None:
    result = replay.replay_at_cutoff([*ACCEPTANCE, FEB_PROXY], date(2026, 2, 9))
    rows = replay.replay_exclusions_rows(result)
    assert len(rows) == 2
    for row in rows:
        assert list(row) == ["period", "reason", "detail", "n_vintages"]
    assert [r["period"] for r in rows] == [JAN_PERIOD, "2026-02-01"]
    assert [r["reason"] for r in rows] == ["after_cutoff", "no_confirmed_release"]
    assert [r["n_vintages"] for r in rows] == [3, 1]
    assert "2026-02-09" in rows[0]["detail"]
    assert "confirmed public release" in rows[1]["detail"]


def test_selected_rows_identity_and_period_asc() -> None:
    obs = [*ACCEPTANCE, FEB_CONFIRMED]
    result = replay.replay_at_cutoff(obs, date(2026, 4, 1))
    # January selects the trap (latest confirmed Apr 1); February its own
    # confirmed release. Period ASC; the FULL served dicts, identity kept.
    assert len(result.selected_rows) == 2
    assert result.selected_rows[0] is TRAP
    assert result.selected_rows[1] is FEB_CONFIRMED
    assert [r["period"] for r in result.selected_rows] == [JAN_PERIOD, "2026-02-01"]
    ok = [s for s in result.selections if s.status == "ok"]
    assert ok[0].selected_row is TRAP
    assert ok[1].selected_row is FEB_CONFIRMED


def test_history_csv_selected_rows_identity() -> None:
    obs = [*ACCEPTANCE, FEB_CONFIRMED]
    result = replay.replay_at_cutoff(obs, date(2026, 4, 1))
    history_ok = [r for r in replay.replay_history_rows(result) if r["status"] == "ok"]
    csv_rows = list(csv.reader(io.StringIO(replay.replay_export_csv(result))))
    csv_ok = [r for r in csv_rows[1:] if r[10] == "ok"]
    assert len(history_ok) == len(csv_ok) == len(result.selected_rows) == 2
    for row, csv_row, served in zip(
        history_ok, csv_ok, result.selected_rows, strict=True
    ):
        assert row["period"] == csv_row[3] == served["period"]
        assert row["selected_vintage"] == csv_row[6] == served["vintage"]
        assert row["selected_value"] == csv_row[7] == repr(served["value"])
        assert row["confirmed_release"] == csv_row[8]
        assert csv_row[9] == served["retrieval_time"]
        assert csv_row[16] == served["evidence_label"] == "synthetic"
    # Hand pins: January trap 2.9 (Apr 1), February 3.0 (Mar 1).
    assert [r["selected_value"] for r in history_ok] == ["2.9", "3.0"]
    assert [r["confirmed_release"] for r in history_ok] == ["2026-04-01", "2026-03-01"]


# --- export CSV (one row PER GROUP; exact header; replay context; repr) -------------


def test_export_full_row_exact_historical_context() -> None:
    result = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 2, 10))
    text = replay.replay_export_csv(result)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == list(replay.REPLAY_CSV_HEADER)
    assert len(rows) == 2  # header + ONE row per group
    assert rows[1] == [
        "USA",
        "cpi_inflation",
        "percent",
        JAN_PERIOD,
        "historical",
        "2026-02-10",
        "2026-02-10",
        "2.1",
        "2026-02-10",
        "2026-02-10T14:00:00Z",
        "ok",
        "3",
        "3",
        "1",
        "world_bank",
        WB_CPI_CODE,
        "synthetic",
        "official",
        "",
    ]


def test_export_latest_context() -> None:
    result = replay.replay_at_cutoff(ACCEPTANCE, None)
    rows = list(csv.reader(io.StringIO(replay.replay_export_csv(result))))
    assert rows[1][4] == "latest"
    assert rows[1][5] == "latest"
    assert rows[1][6] == "2026-02-01"
    assert rows[1][7] == "2.9"
    assert rows[1][8] == "2026-04-01"
    assert rows[1][10] == "ok"


def test_export_excluded_row_keeps_synthetic_evidence() -> None:
    # Feb 9: the January group is after_cutoff - its CSV row still names
    # the stored provenance and NEVER launders evidence_label to "real".
    result = replay.replay_at_cutoff(ACCEPTANCE, date(2026, 2, 9))
    rows = list(csv.reader(io.StringIO(replay.replay_export_csv(result))))
    assert rows[1] == [
        "USA",
        "cpi_inflation",
        "percent",
        JAN_PERIOD,
        "historical",
        "2026-02-09",
        "",
        "",
        "",
        "",
        "after_cutoff",
        "3",
        "3",
        "0",
        "world_bank",
        WB_CPI_CODE,
        "synthetic",
        "official",
        "",
    ]
    for row in rows[1:]:
        assert row[16] == "synthetic"
        assert row[16] != "real"


def test_export_missing_value_empty_reason_named() -> None:
    row = _obs(
        None,
        "2026-02-10",
        release_time="2026-02-10T13:30:00Z",
        retrieval_time="2026-02-10T14:00:00Z",
        missing_reason="source_no_data",
    )
    result = replay.replay_at_cutoff([row], date(2026, 2, 10))
    rows = list(csv.reader(io.StringIO(replay.replay_export_csv(result))))
    assert rows[1][7] == ""  # missing never zero-filled, never "None"
    assert rows[1][18] == "source_no_data"
    assert rows[1][10] == "ok"


def test_export_full_precision_repr() -> None:
    for value in (3.141592653589793, 2.718281828459045):
        row = _obs(
            value,
            "2026-02-10",
            release_time="2026-02-10T13:30:00Z",
            retrieval_time="2026-02-10T14:00:00Z",
        )
        result = replay.replay_at_cutoff([row], date(2026, 2, 10))
        rows = list(csv.reader(io.StringIO(replay.replay_export_csv(result))))
        assert rows[1][7] == repr(value)


def test_export_quote_minimal() -> None:
    row = _obs(
        2.1,
        "2026-02-10",
        release_time="2026-02-10T13:30:00Z",
        retrieval_time="2026-02-10T14:00:00Z",
        missing_reason="source, no data",
    )
    result = replay.replay_at_cutoff([row], date(2026, 2, 10))
    text = replay.replay_export_csv(result)
    assert '"source, no data"' in text  # only the field that needs quoting
    assert '"2.1"' not in text
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[1][18] == "source, no data"


def test_export_one_row_per_group_period_order() -> None:
    march_proxy = _obs(3.3, "2026-04-01", period="2026-03-01")
    obs = [*ACCEPTANCE, FEB_CONFIRMED, march_proxy]
    result = replay.replay_at_cutoff(obs, date(2026, 4, 1))
    rows = list(csv.reader(io.StringIO(replay.replay_export_csv(result))))
    assert len(rows) == 1 + 3  # header + one row PER GROUP (not per vintage)
    assert [r[3] for r in rows[1:]] == [JAN_PERIOD, "2026-02-01", "2026-03-01"]
    assert [r[10] for r in rows[1:]] == ["ok", "ok", "no_confirmed_release"]
    assert [r[11] for r in rows[1:]] == ["3", "1", "1"]


def test_export_crlf_defaults() -> None:
    result = replay.replay_at_cutoff([*ACCEPTANCE, FEB_CONFIRMED], date(2026, 4, 1))
    text = replay.replay_export_csv(result)
    assert text.split("\r\n")[0] == ",".join(replay.REPLAY_CSV_HEADER)
    assert text.count("\r\n") == 3  # header + 2 groups
    assert "\n" not in text.replace("\r\n", "")
    assert text.endswith("\r\n")


# --- latest_releases_rows (Overview panel: stored != public availability) -----------

PANEL_META = {
    "cpi_inflation": {"name": "Consumer price inflation (annual %)"},
    "gdp_real_growth": {"name": "Real GDP growth (annual %)"},
}


def test_latest_releases_keys_exact() -> None:
    rows = replay.latest_releases_rows(ACCEPTANCE, PANEL_META)
    assert len(rows) == 1
    assert list(rows[0]) == [
        "indicator_id",
        "title",
        "latest_stored_vintage",
        "latest_stored_period",
        "latest_confirmed_release",
        "public_availability",
        "source",
        "source_url",
    ]


def test_latest_releases_synthetic_confirmed_exact() -> None:
    gdp = _obs(
        2.5,
        "2026-09-01",
        indicator_id="gdp_real_growth",
        period="2024-01-01",
        source_code="NY.GDP.MKTP.KD.ZG",
        release_time="2026-09-05T13:30:00Z",
        retrieval_time="2026-09-01T14:00:00Z",
    )
    rows = replay.latest_releases_rows([*ACCEPTANCE, gdp], PANEL_META)
    assert rows == [
        {
            "indicator_id": "gdp_real_growth",
            "title": "Real GDP growth",
            "latest_stored_vintage": "2026-09-01",
            "latest_stored_period": "2024-01-01",
            "latest_confirmed_release": "2026-09-05",
            "public_availability": "confirmed",
            "source": "World Bank NY.GDP.MKTP.KD.ZG",
            "source_url": "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG",
        },
        {
            "indicator_id": "cpi_inflation",
            "title": "Consumer price inflation",
            # Latest STORED snapshot: the revision vintage 2026-03-15...
            "latest_stored_vintage": "2026-03-15",
            "latest_stored_period": JAN_PERIOD,
            # ...but the latest CONFIRMED publication is the trap's Apr 1.
            "latest_confirmed_release": "2026-04-01",
            "public_availability": "confirmed",
            "source": "World Bank FP.CPI.TOTL.ZG",
            "source_url": "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG",
        },
    ]


def test_latest_releases_stored_vs_public_distinct() -> None:
    # The newest stored vintage is an ingestion proxy; an OLDER vintage
    # carries the only confirmed release. Stored snapshot and public
    # availability must not be conflated.
    obs = [
        _obs(
            2.5,
            "2026-09-10",
            indicator_id="gdp_real_growth",
            period="2024-01-01",
            source_code="NY.GDP.MKTP.KD.ZG",
        ),
        _obs(
            2.4,
            "2026-09-01",
            indicator_id="gdp_real_growth",
            period="2023-01-01",
            source_code="NY.GDP.MKTP.KD.ZG",
            release_time="2026-09-05T13:30:00Z",
            retrieval_time="2026-09-01T14:00:00Z",
        ),
    ]
    row = replay.latest_releases_rows(obs, PANEL_META)[0]
    assert row["latest_stored_vintage"] == "2026-09-10"
    assert row["latest_stored_period"] == "2024-01-01"
    assert row["latest_confirmed_release"] == "2026-09-05"
    assert row["public_availability"] == "confirmed"


def test_latest_releases_unavailable_series_named() -> None:
    proxy = _obs(2.9, "2026-09-10", period="2025-01-01")
    row = replay.latest_releases_rows([proxy], PANEL_META)[0]
    assert row["public_availability"] == "unavailable"
    assert row["latest_confirmed_release"] == "unavailable (no confirmed release date)"
    # The stored snapshot is still named - never a fabricated release.
    assert row["latest_stored_vintage"] == "2026-09-10"
    assert row["latest_stored_period"] == "2025-01-01"


def test_latest_releases_headline_order_absent_skipped_non_headline_ignored() -> None:
    policy = _obs(
        4.0,
        "2026-09-01",
        indicator_id="policy_rate",
        period="2025-01-01",
        source_system="fred",
        source_code="FEDFUNDS",
        release_time="2026-09-05T13:30:00Z",
        retrieval_time="2026-09-01T14:00:00Z",
    )
    cpi_proxy = _obs(2.9, "2026-09-10", period="2025-01-01")
    non_headline = _obs(
        50.0, "2026-09-10", indicator_id="internet_users_pct", period="2024-01-01"
    )
    rows = replay.latest_releases_rows([policy, cpi_proxy, non_headline], {})
    # HEADLINE_INDICATORS order: gdp/unemployment absent -> no row;
    # internet_users_pct is not a headline series -> ignored.
    assert [r["indicator_id"] for r in rows] == ["cpi_inflation", "policy_rate"]
    assert rows[0]["public_availability"] == "unavailable"
    assert rows[1]["public_availability"] == "confirmed"
    assert rows[1]["latest_confirmed_release"] == "2026-09-05"
    assert rows[1]["source"] == "FRED FEDFUNDS"
    assert rows[1]["source_url"] == "https://fred.stlouisfed.org/series/FEDFUNDS"


def test_latest_releases_title_via_naming() -> None:
    # Curated short name wins over the long served name (naming tier 1);
    # without metadata the display name is still the curated short name.
    with_meta = replay.latest_releases_rows(ACCEPTANCE, PANEL_META)[0]
    assert with_meta["title"] == "Consumer price inflation"
    without_meta = replay.latest_releases_rows(ACCEPTANCE, {})[0]
    assert without_meta["title"] == "Consumer price inflation"


def test_latest_releases_empty_input() -> None:
    assert replay.latest_releases_rows([], PANEL_META) == []


def test_latest_releases_explicit_index_parameter() -> None:
    full = replay.confirmed_release_index(ACCEPTANCE)
    assert replay.latest_releases_rows(ACCEPTANCE, PANEL_META, full) == (
        replay.latest_releases_rows(ACCEPTANCE, PANEL_META)
    )
    row = replay.latest_releases_rows(ACCEPTANCE, PANEL_META, {})[0]
    assert row["public_availability"] == "unavailable"
    assert row["latest_confirmed_release"] == "unavailable (no confirmed release date)"
    assert row["latest_stored_vintage"] == "2026-03-15"


# --- engine purity + ownership boundary ------------------------------------------------


def test_module_source_has_no_forbidden_imports() -> None:
    source = Path(replay.__file__).read_text(encoding="utf-8")
    assert "import streamlit" not in source
    assert "import plotly" not in source
    assert "import numpy" not in source
    assert "import pandas" not in source
    forbidden = {"streamlit", "plotly", "numpy", "scipy", "pandas"}
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & forbidden


def test_engine_defines_no_ui_prose_notes() -> None:
    # The UI disclosures belong to the frontend labels module (subagent A).
    for name in (
        "REPLAY_NOTE",
        "REPLAY_TIMEZONE_NOTE",
        "REPLAY_UNAVAILABLE_NOTE",
        "REPLAY_INCOMPLETE_NOTE",
        "REPLAY_NO_RELEASE_NOTE",
        "REPLAY_LATEST_NOTE",
    ):
        assert not hasattr(replay, name)


def test_engine_never_accesses_scheduled_release() -> None:
    # scheduled_release is a calendar expectation, NEVER a confirmed
    # release: the engine must not read it as a data key at all.
    source = Path(replay.__file__).read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(source)):
        assert not (
            isinstance(node, ast.Constant) and node.value == "scheduled_release"
        )
