"""U14 vintage-archive engine tests (subagent A: views/vintage_archive.py).

ISOLATED SYNTHETIC fixtures ONLY (every row evidence_label="synthetic"),
per evidence/U14/contract.md. The pilot chain is SHAPED like the real
probed 2024Q1 GDPC1 chain (public probe evidence,
evidence/U14/probe/release-evidence.json: 22768.866 @2024-04-25,
22749.846 @2024-05-30, 23082.119 @2025-12-23, 23115.975 @2026-11-25) -
the VALUES are public evidence but the ROWS are hand-built synthetic
fixtures (synthetic retrieval stamps, synthetic evidence label), NEVER
live evidence. No live API calls, no DB, no CATALOG dependency (the new
indicator gdp_real_level_usa is added by main in parallel; the raw
ObservationOut dicts are constructed directly). No numpy/scipy/pandas -
every expected value is hand-derived from the contract, never read back
from the engine under test. Assertions are EXACT (== on every pinned
string, date and value); nothing is weakened to pass.

Run:
  env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
    ~/venvs/mp-dev/bin/python -m pytest tests/test_u14_vintage_archive.py \
    -q -p no:cacheprovider
"""

from __future__ import annotations

import ast
import copy
import dataclasses
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from macropulse.views import replay
from macropulse.views import vintage_archive as va

# --- synthetic fixture helpers (every row evidence_label="synthetic") -----------

IND = "gdp_real_level_usa"
UNIT = "billions_chained_2017_usd_saar"
PILOT = "2024-01-01"  # 2024 Q1
# The synthetic import instant: all fixture vintages are "retrieved" at
# one later instant (the post-import shape: release_time = the confirmed
# publication DATE at midnight UTC, retrieval_time = the fetch instant).
IMPORT_INSTANT = "2026-12-16T12:00:00Z"


def _obs(
    value: float | None,
    vintage: str,
    *,
    period: str = PILOT,
    indicator_id: str = IND,
    country_iso3: str = "USA",
    unit: str = UNIT,
    release_time: str | None = None,
    retrieval_time: str = IMPORT_INSTANT,
    source_system: str = "fred",
    source_code: str = "GDPC1",
    evidence_label: str = "synthetic",
    quality_grade: str = "official",
    missing_reason: str | None = None,
) -> dict:
    """One raw ObservationOut-shaped dict (ISO strings, nested source).

    Default release_time = the vintage DATE at midnight UTC (the U14
    confirmed-mapping storage convention) != retrieval_time -> a
    CONFIRMED public release. Pass release_time == retrieval_time for
    the ingestion-proxy (archive-only) shape.
    """
    return {
        "indicator_id": indicator_id,
        "country_iso3": country_iso3,
        "period": period,
        "value": value,
        "unit": unit,
        "frequency": "quarterly",
        "seasonal_adjustment": "seasonally_adjusted",
        "source": {
            "system": source_system,
            "code": source_code,
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": (
            release_time if release_time is not None else f"{vintage}T00:00:00Z"
        ),
        "retrieval_time": retrieval_time,
        "vintage": vintage,
        "evidence_label": evidence_label,
        "quality_grade": quality_grade,
        "missing_reason": missing_reason,
    }


def _proxy(value: float | None, vintage: str, **kwargs: object) -> dict:
    """An ingestion-proxy row: release_time == retrieval_time (no release)."""
    stamp = f"{vintage}T00:00:00"
    return _obs(value, vintage, release_time=stamp, retrieval_time=stamp, **kwargs)


# The pilot chain, OUT OF ORDER (input order must never matter). Values
# mirror the public probe evidence; rows are synthetic fixtures.
FIRST = _obs(22768.866, "2024-04-25")  # advance estimate
SECOND = _obs(22749.846, "2024-05-30")  # second estimate, DOWNWARD -19.020
OLD = _obs(23082.119, "2025-12-23")  # the U13 old vintage
NEW = _obs(23115.975, "2026-11-25")  # the U13 new vintage (+33.856)
CHAIN = [OLD, FIRST, NEW, SECOND]

# The look-ahead trap: stored EARLY (vintage 2024-02-01) but published
# LATE (confirmed release 2024-07-01). The ARCHIVE view may show it from
# its vintage; official replay must NEVER select it before publication.
TRAP = _obs(22999.0, "2024-02-01", release_time="2024-07-01T00:00:00Z")


def _sel(obs: list[dict], cutoff: date | None) -> va.ArchiveSelection:
    result = va.archive_at_cutoff(obs, cutoff)
    assert len(result.selections) == 1
    return result.selections[0]


def _cmp(obs: list[dict], period: str = PILOT) -> va.ThreePointComparison:
    return va.three_timepoints(obs, "USA", IND, UNIT, period)


# --- constants + frozen structures (exact per the contract) ----------------------


def test_archive_statuses_exact_tuple() -> None:
    assert va.ARCHIVE_STATUSES == ("ok", "not_yet_visible", "empty")


def test_archive_states_exact_tuple() -> None:
    assert va.ARCHIVE_STATES == ("available", "incomplete", "unavailable")


def test_archive_selection_fields_exact_and_frozen() -> None:
    assert [f.name for f in dataclasses.fields(va.ArchiveSelection)] == [
        "country_iso3",
        "indicator_id",
        "unit",
        "period",
        "selected_vintage",
        "selected_value",
        "n_vintages",
        "n_visible_at_cutoff",
        "status",
        "source_system",
        "source_code",
        "evidence_label",
        "quality_grade",
        "missing_reason",
        "selected_row",
    ]
    sel = _sel(CHAIN, date(2024, 4, 25))
    with pytest.raises(dataclasses.FrozenInstanceError):
        sel.selected_value = 9.9


def test_archive_result_fields_exact_and_frozen() -> None:
    assert [f.name for f in dataclasses.fields(va.ArchiveResult)] == [
        "selections",
        "cutoff",
        "n_groups",
        "n_ok",
        "n_not_yet_visible",
        "n_empty",
        "archive_state",
        "exclusions",
    ]
    result = va.archive_at_cutoff(CHAIN, date(2024, 4, 25))
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.n_ok = 5


def test_three_point_fields_exact_and_frozen() -> None:
    assert [f.name for f in dataclasses.fields(va.ThreePointComparison)] == [
        "period",
        "before_cutoff",
        "first_release",
        "first_value",
        "first_vintage",
        "revision_cutoff",
        "revision_value",
        "revision_vintage",
        "delta",
        "verified",
        "rows",
    ]
    comparison = _cmp(CHAIN)
    with pytest.raises(dataclasses.FrozenInstanceError):
        comparison.delta = 0.0


# --- archive_at_cutoff: boundary, visibility, cutoff semantics --------------------


@pytest.mark.parametrize(
    ("cutoff", "vintage", "value"),
    [
        (date(2024, 4, 25), "2024-04-25", 22768.866),
        (date(2024, 5, 30), "2024-05-30", 22749.846),
        (date(2025, 12, 23), "2025-12-23", 23082.119),
        (date(2026, 11, 25), "2026-11-25", 23115.975),
    ],
)
def test_boundary_day_inclusive(cutoff: date, vintage: str, value: float) -> None:
    # A vintage stored ON the cutoff day IS visible (inclusive).
    sel = _sel(CHAIN, cutoff)
    assert sel.status == "ok"
    assert sel.selected_vintage == vintage
    assert sel.selected_value == value
    assert sel.selected_row is next(o for o in CHAIN if o["vintage"] == vintage)


@pytest.mark.parametrize(
    ("cutoff", "vintage", "value"),
    [
        (date(2024, 5, 29), "2024-04-25", 22768.866),
        (date(2025, 12, 22), "2024-05-30", 22749.846),
        (date(2026, 11, 24), "2025-12-23", 23082.119),
    ],
)
def test_day_before_revision_selects_prior_vintage(
    cutoff: date, vintage: str, value: float
) -> None:
    sel = _sel(CHAIN, cutoff)
    assert sel.status == "ok"
    assert sel.selected_vintage == vintage
    assert sel.selected_value == value


def test_not_yet_visible_before_first_vintage() -> None:
    result = va.archive_at_cutoff(CHAIN, date(2024, 4, 24))
    assert result.cutoff == date(2024, 4, 24)
    assert result.n_groups == 1
    assert result.n_ok == 0
    assert result.n_not_yet_visible == 1
    assert result.n_empty == 0
    assert result.archive_state == "unavailable"
    sel = result.selections[0]
    assert sel.status == "not_yet_visible"
    assert sel.selected_vintage is None
    assert sel.selected_value is None
    assert sel.selected_row is None
    assert sel.n_vintages == 4
    assert sel.n_visible_at_cutoff == 0
    # The non-ok group names the latest STORED snapshot's provenance.
    assert sel.source_system == "fred"
    assert sel.source_code == "GDPC1"
    assert sel.evidence_label == "synthetic"
    assert sel.quality_grade == "official"
    assert len(result.exclusions) == 1
    exc = result.exclusions[0]
    assert list(exc) == ["period", "reason", "detail", "n_vintages"]
    assert exc["period"] == PILOT
    assert exc["reason"] == "not_yet_visible"
    assert exc["n_vintages"] == 4
    assert "2024-04-24" in exc["detail"]


def test_cutoff_none_selects_latest_stored() -> None:
    result = va.archive_at_cutoff(CHAIN, None)
    assert result.cutoff is None
    sel = result.selections[0]
    assert sel.status == "ok"
    assert sel.selected_vintage == "2026-11-25"
    assert sel.selected_value == 23115.975
    assert sel.n_visible_at_cutoff == sel.n_vintages == 4
    assert result.archive_state == "available"
    assert result.exclusions == ()


def test_empty_input_result() -> None:
    for cutoff in (date(2024, 4, 25), None):
        result = va.archive_at_cutoff([], cutoff)
        assert result.selections == ()
        assert result.exclusions == ()
        assert result.n_groups == 0
        assert result.n_ok == 0
        assert result.n_not_yet_visible == 0
        assert result.n_empty == 0
        assert result.archive_state == "unavailable"
        assert va.archive_history_rows(result) == []


def test_mixed_groups_incomplete_every_exclusion_named() -> None:
    later = _obs(22800.0, "2024-07-25", period="2024-04-01")
    obs = [*CHAIN, later]
    result = va.archive_at_cutoff(obs, date(2024, 5, 30))
    assert result.n_groups == 2
    assert result.n_ok == 1
    assert result.n_not_yet_visible == 1
    assert result.archive_state == "incomplete"
    by_period = {s.period: s for s in result.selections}
    assert by_period[PILOT].status == "ok"
    assert by_period[PILOT].selected_value == 22749.846
    assert by_period["2024-04-01"].status == "not_yet_visible"
    assert len(result.exclusions) == 1
    assert result.exclusions[0]["period"] == "2024-04-01"
    assert result.exclusions[0]["reason"] == "not_yet_visible"
    # cutoff None admits every stored vintage -> all ok -> available.
    latest = va.archive_at_cutoff(obs, None)
    assert latest.n_ok == 2
    assert latest.archive_state == "available"
    assert latest.exclusions == ()


def test_same_vintage_reingestion_preserves_value_or_refuses_conflict() -> None:
    early = _obs(22768.866, "2024-04-25", retrieval_time="2026-12-16T12:00:00Z")
    late = _obs(22768.866, "2024-04-25", retrieval_time="2026-12-16T13:00:00Z")
    for obs in ([early, late], [late, early]):
        sel = _sel(obs, date(2024, 4, 25))
        assert sel.selected_value == 22768.866
        assert sel.selected_row is late
    # release_time breaks the tie before retrieval_time (max by the tuple).
    rel_early = _obs(1.0, "2024-04-25", release_time="2024-04-25T00:00:00Z")
    rel_late = _obs(1.0, "2024-04-25", release_time="2024-04-25T01:00:00Z")
    for obs in ([rel_early, rel_late], [rel_late, rel_early]):
        assert _sel(obs, date(2024, 4, 25)).selected_row is rel_late
    with pytest.raises(ValueError, match="Conflicting evidence"):
        _sel([early, dict(late, value=99999.0)], date(2024, 4, 25))


def test_selected_row_identity_full_dict_untouched() -> None:
    sel = _sel(CHAIN, date(2024, 4, 25))
    assert sel.selected_row is FIRST
    assert sel.selected_row == FIRST  # every field travels, nothing rewritten
    assert sel.period == PILOT
    assert sel.country_iso3 == "USA"
    assert sel.indicator_id == IND
    assert sel.unit == UNIT


def test_missing_value_selected_never_zero_filled() -> None:
    row = _obs(None, "2024-04-25", missing_reason="source_no_data")
    result = va.archive_at_cutoff([row], date(2024, 4, 25))
    sel = result.selections[0]
    assert sel.status == "ok"
    assert sel.selected_value is None
    assert sel.selected_row is row
    assert sel.missing_reason == "source_no_data"
    history = va.archive_history_rows(result)[0]
    assert history["selected_value"] == "missing (source_no_data)"


def test_grouping_different_key_separate_selections_sorted() -> None:
    obs = [
        _obs(1.0, "2024-04-25", period="2024-04-01"),
        _obs(2.0, "2024-04-25", country_iso3="DEU"),
        _obs(3.0, "2024-04-25", indicator_id="gdp_real_growth"),
        _obs(4.0, "2024-04-25", unit="percent"),
        _obs(5.0, "2024-04-25"),
    ]
    result = va.archive_at_cutoff(obs, date(2024, 4, 25))
    assert result.n_groups == 5
    assert result.n_ok == 5
    assert [
        (s.period, s.country_iso3, s.indicator_id, s.unit) for s in result.selections
    ] == [
        ("2024-01-01", "DEU", IND, UNIT),
        ("2024-01-01", "USA", "gdp_real_growth", UNIT),
        ("2024-01-01", "USA", IND, UNIT),
        ("2024-01-01", "USA", IND, "percent"),
        ("2024-04-01", "USA", IND, UNIT),
    ]


@pytest.mark.parametrize(
    "cutoff",
    [date(2024, 4, 24), date(2024, 4, 25), date(2024, 5, 30), date(2026, 11, 24), None],
)
def test_input_order_never_matters(cutoff: date | None) -> None:
    base = va.archive_at_cutoff(CHAIN, cutoff)
    assert va.archive_at_cutoff(list(reversed(CHAIN)), cutoff) == base
    rotated = [CHAIN[1], CHAIN[2], CHAIN[3], CHAIN[0]]
    assert va.archive_at_cutoff(rotated, cutoff) == base


def test_input_rows_never_mutated() -> None:
    obs = copy.deepcopy([*CHAIN, TRAP, _proxy(1.0, "2024-01-05", period="2023-10-01")])
    before = copy.deepcopy(obs)
    for cutoff in (date(2024, 4, 24), date(2024, 7, 1), None):
        result = va.archive_at_cutoff(obs, cutoff)
        va.archive_history_rows(result)
    va.vintage_marks(obs)
    va.three_timepoints(obs, "USA", IND, UNIT, PILOT)
    va.release_evidence_rows(obs)
    assert obs == before


@pytest.mark.parametrize(
    "cutoff",
    [
        date(2024, 1, 1),
        date(2024, 4, 24),
        date(2024, 4, 25),
        date(2024, 5, 29),
        date(2024, 5, 30),
        date(2025, 12, 22),
        date(2025, 12, 23),
        date(2026, 11, 24),
        date(2026, 11, 25),
        date(2026, 12, 16),
    ],
)
def test_archive_no_lookahead_vintage_never_exceeds_cutoff(cutoff: date) -> None:
    for obs in (CHAIN, [*CHAIN, TRAP]):
        result = va.archive_at_cutoff(obs, cutoff)
        for sel in result.selections:
            if sel.status == "ok":
                assert sel.selected_vintage <= cutoff.isoformat()
                assert sel.selected_row["vintage"] <= cutoff.isoformat()


# --- archive history rows (exact keys + full-precision cells + source links) -----


def test_archive_history_keys_exact() -> None:
    result = va.archive_at_cutoff([*CHAIN, TRAP], date(2024, 4, 24))
    rows = va.archive_history_rows(result)
    assert len(rows) == 1
    assert list(rows[0]) == [
        "period",
        "unit",
        "selected_vintage",
        "selected_value",
        "status",
        "n_visible_at_cutoff",
        "source",
        "source_url",
    ]


def test_archive_history_ok_row_exact() -> None:
    result = va.archive_at_cutoff(CHAIN, date(2024, 4, 25))
    assert va.archive_history_rows(result) == [
        {
            "period": PILOT,
            "unit": UNIT,
            "selected_vintage": "2024-04-25",
            "selected_value": "22768.866",
            "status": "ok",
            "n_visible_at_cutoff": 1,
            "source": "FRED GDPC1",
            "source_url": "https://fred.stlouisfed.org/series/GDPC1",
        }
    ]


def test_archive_history_not_yet_visible_row_names_absence() -> None:
    result = va.archive_at_cutoff(CHAIN, date(2024, 4, 24))
    assert va.archive_history_rows(result) == [
        {
            "period": PILOT,
            "unit": UNIT,
            "selected_vintage": "missing",
            "selected_value": "missing (no reason recorded)",
            "status": "not_yet_visible",
            "n_visible_at_cutoff": 0,
            "source": "FRED GDPC1",
            "source_url": "https://fred.stlouisfed.org/series/GDPC1",
        }
    ]


def test_archive_history_full_precision_repr() -> None:
    row = _obs(3.141592653589793, "2024-04-25")
    result = va.archive_at_cutoff([row], date(2024, 4, 25))
    assert va.archive_history_rows(result)[0]["selected_value"] == repr(
        3.141592653589793
    )


# --- archive view vs official replay: coexistence + no look-ahead -----------------


def test_trap_archive_visible_but_replay_excluded_before_publication() -> None:
    obs = [*CHAIN, TRAP]
    # The ARCHIVE view shows the early-stored vintage from its vintage
    # date (ALFRED visibility - explicitly NOT public availability).
    archive_sel = _sel(obs, date(2024, 3, 15))
    assert archive_sel.status == "ok"
    assert archive_sel.selected_vintage == "2024-02-01"
    assert archive_sel.selected_value == 22999.0
    # Official replay at the same cutoff: NOTHING is public yet.
    replay_result = replay.replay_at_cutoff(obs, date(2024, 3, 15))
    assert replay_result.selections[0].status == "after_cutoff"
    assert replay_result.selections[0].selected_row is None
    # Before its publication the trap never wins official replay.
    for cutoff in (date(2024, 4, 25), date(2024, 5, 30), date(2024, 6, 30)):
        sel = replay.replay_at_cutoff(obs, cutoff).selections[0]
        assert sel.status == "ok"
        assert sel.selected_row is not TRAP
        assert sel.selected_value != 22999.0
    assert (
        replay.replay_at_cutoff(obs, date(2024, 5, 30)).selections[0].selected_value
        == 22749.846
    )
    # Once published, the trap's EARLY vintage travels untouched.
    published = replay.replay_at_cutoff(obs, date(2024, 7, 1)).selections[0]
    assert published.status == "ok"
    assert published.selected_row is TRAP
    assert published.selected_vintage == "2024-02-01"
    assert published.confirmed_release == "2024-07-01"


@pytest.mark.parametrize(
    "cutoff",
    [
        date(2024, 4, 24),
        date(2024, 4, 25),
        date(2024, 5, 30),
        date(2026, 11, 24),
        date(2026, 11, 25),
    ],
)
def test_replay_selected_confirmed_release_never_exceeds_cutoff(cutoff: date) -> None:
    for obs in (CHAIN, [*CHAIN, TRAP]):
        result = replay.replay_at_cutoff(obs, cutoff)
        for sel in result.selections:
            if sel.status == "ok":
                assert sel.confirmed_release <= cutoff.isoformat()


# --- vintage_marks: the three marks kept DISTINCT ---------------------------------


def test_marks_keys_exact() -> None:
    rows = va.vintage_marks(CHAIN)
    assert len(rows) == 1
    assert list(rows[0]) == [
        "country_iso3",
        "indicator_id",
        "unit",
        "period",
        "first_stored",
        "earliest_archive_visible",
        "confirmed_first_release",
        "n_vintages",
        "n_value_changes",
        "n_same_value_transitions",
    ]


def test_marks_chain_pins() -> None:
    row = va.vintage_marks(CHAIN)[0]
    assert row["country_iso3"] == "USA"
    assert row["indicator_id"] == IND
    assert row["unit"] == UNIT
    assert row["period"] == PILOT
    assert row["first_stored"] == "2024-04-25"
    assert row["earliest_archive_visible"] == "2024-04-25"
    assert row["confirmed_first_release"] == "2024-04-25"
    assert row["n_vintages"] == 4
    # 22768.866 -> 22749.846 -> 23082.119 -> 23115.975: three changes.
    assert row["n_value_changes"] == 3
    assert row["n_same_value_transitions"] == 0


def test_marks_first_stored_and_archive_visible_distinct_fields_equal_values() -> None:
    # While the store holds the full chain the two values are EQUAL, but
    # the fields stay DISTINCT by contract (different questions).
    row = va.vintage_marks(CHAIN)[0]
    assert "first_stored" in row and "earliest_archive_visible" in row
    assert row["first_stored"] == row["earliest_archive_visible"]
    assert row["confirmed_first_release"] == row["first_stored"]


def test_marks_same_value_transitions_counted_separately() -> None:
    # A same-value republication (2024-05-30 repeats 22768.866) is a
    # GENUINE zero revision, annotated separately from the value change.
    obs = [
        _obs(22768.866, "2024-04-25"),
        _obs(22768.866, "2024-05-30"),
        _obs(22749.846, "2024-06-27"),
    ]
    row = va.vintage_marks(obs)[0]
    assert row["n_vintages"] == 3
    assert row["n_value_changes"] == 1
    assert row["n_same_value_transitions"] == 1


def test_marks_all_same_value_genuine_zero_revisions() -> None:
    obs = [_obs(100.0, v) for v in ("2024-04-25", "2024-05-30", "2024-06-27")]
    row = va.vintage_marks(obs)[0]
    assert row["n_value_changes"] == 0
    assert row["n_same_value_transitions"] == 2


def test_marks_missing_endpoints_count_as_neither() -> None:
    obs = [
        _obs(None, "2024-04-25", missing_reason="source_no_data"),
        _obs(22768.866, "2024-05-30"),
        _obs(None, "2024-06-27", missing_reason="source_no_data"),
        _obs(22749.846, "2024-07-25"),
    ]
    row = va.vintage_marks(obs)[0]
    assert row["n_value_changes"] == 0
    assert row["n_same_value_transitions"] == 0
    # A None between two equal values never fabricates a zero revision.
    obs2 = [
        _obs(22768.866, "2024-04-25"),
        _obs(None, "2024-05-30", missing_reason="source_no_data"),
        _obs(22768.866, "2024-06-27"),
    ]
    row2 = va.vintage_marks(obs2)[0]
    assert row2["n_value_changes"] == 0
    assert row2["n_same_value_transitions"] == 0


def test_marks_transitions_follow_vintage_order_not_input_order() -> None:
    a = _obs(22768.866, "2024-04-25")
    b = _obs(22749.846, "2024-05-30")
    c = _obs(22749.846, "2024-06-27")
    # Vintage order A, B, B -> 1 change + 1 same; the shuffled input
    # [B, A, C] would give 2 changes if order were taken from the input.
    row = va.vintage_marks([b, a, c])[0]
    assert row["n_value_changes"] == 1
    assert row["n_same_value_transitions"] == 1


def test_marks_proxy_only_confirmed_first_release_none() -> None:
    obs = [_proxy(22768.866, "2024-04-25"), _proxy(22749.846, "2024-05-30")]
    row = va.vintage_marks(obs)[0]
    assert row["confirmed_first_release"] is None  # UI displays "unavailable"
    assert row["first_stored"] == "2024-04-25"
    assert row["earliest_archive_visible"] == "2024-04-25"
    assert row["n_value_changes"] == 1


def test_marks_naive_stamps_read_as_utc() -> None:
    row = va.vintage_marks(
        [
            _obs(
                22768.866,
                "2024-04-25",
                release_time="2024-04-25T00:00:00",
                retrieval_time="2026-12-16T12:00:00",
            )
        ]
    )[0]
    assert row["confirmed_first_release"] == "2024-04-25"


def test_marks_offset_release_normalized_to_utc_date() -> None:
    # 2024-04-24T20:00-05:00 == 2024-04-25T01:00Z (hand-derived: +5h):
    # the confirmed first release is the UTC date, not the local one.
    row = va.vintage_marks(
        [_obs(22768.866, "2024-04-25", release_time="2024-04-24T20:00:00-05:00")]
    )[0]
    assert row["confirmed_first_release"] == "2024-04-25"


def test_marks_equal_instants_different_offsets_are_proxy() -> None:
    row = va.vintage_marks(
        [
            _obs(
                22768.866,
                "2024-04-25",
                release_time="2024-04-25T14:00:00+00:00",
                retrieval_time="2024-04-25T09:00:00-05:00",
            )
        ]
    )[0]
    assert row["confirmed_first_release"] is None


@pytest.mark.parametrize("bad", ["not-a-timestamp", None, 20240425])
def test_marks_non_parseable_release_absent_not_fabricated(bad: object) -> None:
    obs = _obs(22768.866, "2024-04-25")
    obs["release_time"] = bad
    assert va.vintage_marks([obs])[0]["confirmed_first_release"] is None


def test_marks_confirmed_first_release_is_min_not_latest() -> None:
    # The earliest confirmed publication wins even when a later vintage
    # was published first in input order (min over confirmed dates).
    obs = [NEW, SECOND, FIRST, OLD]
    assert va.vintage_marks(obs)[0]["confirmed_first_release"] == "2024-04-25"


def test_marks_empty_input() -> None:
    assert va.vintage_marks([]) == []


def test_marks_determinism_and_multiple_groups_sorted() -> None:
    other = _obs(22800.0, "2024-07-25", period="2024-04-01")
    deu = _obs(1.0, "2024-04-25", country_iso3="DEU")
    obs = [*CHAIN, other, deu]
    base = va.vintage_marks(obs)
    assert va.vintage_marks(list(reversed(obs))) == base
    assert [(r["period"], r["country_iso3"]) for r in base] == [
        ("2024-01-01", "DEU"),
        ("2024-01-01", "USA"),
        ("2024-04-01", "USA"),
    ]


# --- three_timepoints: the real-shaped pilot chain (hand pins) --------------------


def test_three_point_real_shaped_chain_pins() -> None:
    comparison = _cmp(CHAIN)
    assert comparison.period == PILOT
    assert comparison.before_cutoff == date(2024, 4, 24)
    assert comparison.first_release == date(2024, 4, 25)
    assert comparison.first_value == 22768.866
    assert comparison.first_vintage == "2024-04-25"
    # The FIRST later confirmed release with a DIFFERENT value is
    # 2024-05-30 (22749.846), not the latest vintage.
    assert comparison.revision_cutoff == date(2024, 5, 30)
    assert comparison.revision_value == 22749.846
    assert comparison.revision_vintage == "2024-05-30"
    # EXACT delta: Decimal("22749.846") - Decimal("22768.866") = -19.020.
    assert comparison.delta == -19.02
    assert isinstance(comparison.delta, float)
    assert Decimal(repr(comparison.delta)) == Decimal("-19.020")
    assert comparison.verified is True


def test_three_point_rows_exact() -> None:
    comparison = _cmp(CHAIN)
    assert len(comparison.rows) == 3
    for row in comparison.rows:
        assert list(row) == [
            "timepoint",
            "cutoff",
            "status",
            "vintage",
            "value",
            "confirmed_release",
        ]
    assert comparison.rows == (
        {
            "timepoint": "before_release",
            "cutoff": "2024-04-24",
            "status": "after_cutoff",
            "vintage": "missing",
            "value": "missing (no reason recorded)",
            "confirmed_release": "unavailable",
        },
        {
            "timepoint": "after_first_release",
            "cutoff": "2024-04-25",
            "status": "ok",
            "vintage": "2024-04-25",
            "value": "22768.866",
            "confirmed_release": "2024-04-25",
        },
        {
            "timepoint": "after_revision",
            "cutoff": "2024-05-30",
            "status": "ok",
            "vintage": "2024-05-30",
            "value": "22749.846",
            "confirmed_release": "2024-05-30",
        },
    )


def test_three_point_revision_picks_first_different_not_just_next() -> None:
    # The second release repeats the first value (a genuine zero
    # revision); the revision point is the THIRD release (first DIFFERENT).
    obs = [
        _obs(22768.866, "2024-04-25"),
        _obs(22768.866, "2024-05-30"),
        _obs(22749.846, "2024-06-27"),
    ]
    comparison = _cmp(obs)
    assert comparison.revision_cutoff == date(2024, 6, 27)
    assert comparison.revision_value == 22749.846
    assert comparison.revision_vintage == "2024-06-27"
    assert comparison.delta == -19.02
    assert comparison.verified is True


def test_three_point_all_same_value_zero_revision_verified() -> None:
    obs = [_obs(22768.866, "2024-04-25"), _obs(22768.866, "2024-05-30")]
    comparison = _cmp(obs)
    # No DIFFERENT value: the revision point falls back to the LATEST
    # confirmed release; the delta is a genuine 0.0 and verified True.
    assert comparison.revision_cutoff == date(2024, 5, 30)
    assert comparison.revision_value == 22768.866
    assert comparison.delta == 0.0
    assert comparison.verified is True


def test_three_point_one_confirmed_release_unverified() -> None:
    comparison = _cmp([FIRST])
    assert comparison.before_cutoff == date(2024, 4, 24)
    assert comparison.first_release == date(2024, 4, 25)
    assert comparison.first_value == 22768.866
    assert comparison.revision_cutoff is None
    assert comparison.revision_value is None
    assert comparison.revision_vintage is None
    assert comparison.delta is None
    assert comparison.verified is False
    # The after_revision row carries the honest U10 latest-mode verdict
    # (the first release itself) under cutoff "unavailable".
    assert comparison.rows[2] == {
        "timepoint": "after_revision",
        "cutoff": "unavailable",
        "status": "ok",
        "vintage": "2024-04-25",
        "value": "22768.866",
        "confirmed_release": "2024-04-25",
    }


def test_three_point_no_confirmed_verified_false_all_unavailable() -> None:
    obs = [_proxy(22768.866, "2024-04-25"), _proxy(22749.846, "2024-05-30")]
    comparison = _cmp(obs)
    assert comparison.before_cutoff is None
    assert comparison.first_release is None
    assert comparison.first_value is None
    assert comparison.first_vintage is None
    assert comparison.revision_cutoff is None
    assert comparison.revision_value is None
    assert comparison.revision_vintage is None
    assert comparison.delta is None
    assert comparison.verified is False
    for row, timepoint in zip(
        comparison.rows,
        ("before_release", "after_first_release", "after_revision"),
        strict=True,
    ):
        assert row == {
            "timepoint": timepoint,
            "cutoff": "unavailable",
            "status": "no_confirmed_release",
            "vintage": "missing",
            "value": "missing (no reason recorded)",
            "confirmed_release": "unavailable",
        }


def test_three_point_absent_group_empty_rows() -> None:
    for obs in ([], CHAIN):
        comparison = _cmp(obs, period="2030-01-01")
        assert comparison.verified is False
        assert comparison.before_cutoff is None
        assert comparison.first_release is None
        assert comparison.delta is None
        for row in comparison.rows:
            assert row["cutoff"] == "unavailable"
            assert row["status"] == "empty"
            assert row["vintage"] == "missing"
            assert row["value"] == "missing (no reason recorded)"
            assert row["confirmed_release"] == "unavailable"


def test_three_point_missing_first_value_delta_none() -> None:
    obs = [
        _obs(None, "2024-04-25", missing_reason="source_no_data"),
        _obs(22749.846, "2024-05-30"),
    ]
    comparison = _cmp(obs)
    assert comparison.first_value is None
    # A None endpoint is never a demonstrable value change: the revision
    # point falls back to the latest confirmed release.
    assert comparison.revision_cutoff == date(2024, 5, 30)
    assert comparison.revision_value == 22749.846
    assert comparison.delta is None
    assert comparison.verified is False
    assert comparison.rows[1]["value"] == "missing (source_no_data)"


def test_three_point_missing_revision_value_delta_none() -> None:
    obs = [
        _obs(22768.866, "2024-04-25"),
        _obs(None, "2024-05-30", missing_reason="source_no_data"),
    ]
    comparison = _cmp(obs)
    assert comparison.revision_cutoff == date(2024, 5, 30)
    assert comparison.revision_value is None
    assert comparison.delta is None
    assert comparison.verified is False
    assert comparison.rows[2]["value"] == "missing (source_no_data)"


def test_three_point_naive_stamps_read_as_utc() -> None:
    obs = [
        _obs(
            22768.866,
            "2024-04-25",
            release_time="2024-04-25T00:00:00",
            retrieval_time="2026-12-16T12:00:00",
        ),
        _obs(
            22749.846,
            "2024-05-30",
            release_time="2024-05-30T00:00:00",
            retrieval_time="2026-12-16T12:00:00",
        ),
    ]
    comparison = _cmp(obs)
    assert comparison.first_release == date(2024, 4, 25)
    assert comparison.revision_cutoff == date(2024, 5, 30)
    assert comparison.delta == -19.02
    assert comparison.verified is True


def test_three_point_no_lookahead_trap_revision_by_publication() -> None:
    # The trap is stored 2024-03-01 but published 2024-05-01: it becomes
    # the revision point by PUBLICATION date, never by its early vintage.
    early_trap = _obs(22999.0, "2024-03-01", release_time="2024-05-01T00:00:00Z")
    comparison = _cmp([FIRST, early_trap])
    assert comparison.first_release == date(2024, 4, 25)
    assert comparison.before_cutoff == date(2024, 4, 24)
    assert comparison.revision_cutoff == date(2024, 5, 1)
    assert comparison.revision_vintage == "2024-03-01"
    assert comparison.revision_value == 22999.0
    assert comparison.verified is True
    # Before publication the trap is never the official selection.
    before = replay.replay_at_cutoff([FIRST, early_trap], date(2024, 4, 30))
    assert before.selections[0].selected_value == 22768.866
    assert before.selections[0].selected_row is not early_trap


def test_three_point_determinism_and_group_filtering() -> None:
    base = _cmp(CHAIN)
    assert _cmp(list(reversed(CHAIN))) == base
    noise = [
        _obs(22800.0, "2024-07-25", period="2024-04-01"),
        _obs(1.0, "2024-04-25", country_iso3="DEU"),
        _proxy(9.0, "2024-04-25", indicator_id="gdp_real_growth"),
    ]
    assert _cmp([*CHAIN, *noise]) == base


def test_three_point_rows_reuse_unchanged_u10_engine() -> None:
    # Every row's verdict IS the U10 engine's verdict at that cutoff
    # (reused, never re-derived): cross-check against replay_at_cutoff.
    obs = [*CHAIN, TRAP]
    comparison = _cmp(obs)
    for row in comparison.rows:
        cutoff = (
            date.fromisoformat(row["cutoff"])
            if row["cutoff"] != "unavailable"
            else None
        )
        sel = replay.replay_at_cutoff(obs, cutoff).selections[0]
        assert row["status"] == sel.status
        assert row["vintage"] == (
            sel.selected_vintage if sel.selected_vintage is not None else "missing"
        )
        assert row["confirmed_release"] == (
            sel.confirmed_release
            if sel.confirmed_release is not None
            else "unavailable"
        )
        if sel.selected_value is not None:
            assert row["value"] == repr(sel.selected_value)


def test_three_point_latest_revision_fallback_when_no_later_different() -> None:
    # Three confirmed releases, all the same value: the revision point is
    # the LATEST confirmed release (not the second), delta 0.0, verified.
    obs = [
        _obs(22768.866, "2024-04-25"),
        _obs(22768.866, "2024-05-30"),
        _obs(22768.866, "2024-06-27"),
    ]
    comparison = _cmp(obs)
    assert comparison.revision_cutoff == date(2024, 6, 27)
    assert comparison.delta == 0.0
    assert comparison.verified is True


# --- release_evidence_rows (confirmed publications, DATE precision) ---------------


def test_release_evidence_keys_exact_and_chain_rows() -> None:
    rows = va.release_evidence_rows(CHAIN)
    assert len(rows) == 4
    for row in rows:
        assert list(row) == [
            "period",
            "vintage",
            "confirmed_release",
            "value",
            "precision",
        ]
        assert row["precision"] == "date"
    assert rows == [
        {
            "period": PILOT,
            "vintage": "2024-04-25",
            "confirmed_release": "2024-04-25",
            "value": "22768.866",
            "precision": "date",
        },
        {
            "period": PILOT,
            "vintage": "2024-05-30",
            "confirmed_release": "2024-05-30",
            "value": "22749.846",
            "precision": "date",
        },
        {
            "period": PILOT,
            "vintage": "2025-12-23",
            "confirmed_release": "2025-12-23",
            "value": "23082.119",
            "precision": "date",
        },
        {
            "period": PILOT,
            "vintage": "2026-11-25",
            "confirmed_release": "2026-11-25",
            "value": "23115.975",
            "precision": "date",
        },
    ]


def test_release_evidence_proxy_rows_excluded() -> None:
    obs = [FIRST, _proxy(1.0, "2024-01-05", period="2023-10-01"), SECOND]
    rows = va.release_evidence_rows(obs)
    assert [r["vintage"] for r in rows] == ["2024-04-25", "2024-05-30"]


def test_release_evidence_empty_input() -> None:
    assert va.release_evidence_rows([]) == []
    assert va.release_evidence_rows([_proxy(1.0, "2024-04-25")]) == []


def test_release_evidence_offset_normalized_to_utc_date() -> None:
    obs = [_obs(22768.866, "2024-04-25", release_time="2024-04-24T20:00:00-05:00")]
    assert va.release_evidence_rows(obs)[0]["confirmed_release"] == "2024-04-25"


def test_release_evidence_sorted_period_vintage_deterministic() -> None:
    obs = [
        _obs(22800.0, "2024-07-25", period="2024-04-01"),
        NEW,
        FIRST,
        _obs(22749.846, "2024-05-30"),
    ]
    base = va.release_evidence_rows(obs)
    assert [(r["period"], r["vintage"]) for r in base] == [
        (PILOT, "2024-04-25"),
        (PILOT, "2024-05-30"),
        (PILOT, "2026-11-25"),
        ("2024-04-01", "2024-07-25"),
    ]
    assert va.release_evidence_rows(list(reversed(obs))) == base


def test_release_evidence_missing_value_named_never_zero() -> None:
    obs = [_obs(None, "2024-04-25", missing_reason="source_no_data")]
    assert va.release_evidence_rows(obs)[0]["value"] == "missing (source_no_data)"


# --- engine purity + ownership boundary -------------------------------------------


def test_module_source_has_no_forbidden_imports() -> None:
    source = Path(va.__file__).read_text(encoding="utf-8")
    forbidden = {"streamlit", "plotly", "numpy", "scipy", "pandas"}
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & forbidden


def test_engine_has_no_io_and_no_clock_reads() -> None:
    source = Path(va.__file__).read_text(encoding="utf-8")
    assert "open(" not in source
    assert ".now(" not in source
    assert ".today(" not in source
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & {"os", "io", "pathlib", "httpx", "sqlalchemy"}


def test_engine_defines_no_ui_prose_notes() -> None:
    # The UI disclosures belong to the frontend labels module (U14 append).
    for name in (
        "ARCHIVE_VIEW_NOTE",
        "CONFIRMED_RELEASE_NOTE",
        "FIRST_RELEASE_MARKS_NOTE",
        "SAME_VALUE_NOTE",
        "THREE_POINT_NOTE",
    ):
        assert not hasattr(va, name)


def test_engine_reuses_the_unchanged_u10_engine() -> None:
    # Reuse, never re-derive: the imported callables ARE the U10 engine's.
    assert va.replay_at_cutoff is replay.replay_at_cutoff
    assert va.confirmed_release_index is replay.confirmed_release_index


def test_engine_never_accesses_scheduled_release() -> None:
    source = Path(va.__file__).read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(source)):
        assert not (
            isinstance(node, ast.Constant) and node.value == "scheduled_release"
        )
