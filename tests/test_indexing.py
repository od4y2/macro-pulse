"""U06 indexed-comparison tests: pure math/registry/shaping/export + text.

All inputs are ISOLATED SYNTHETIC fixtures (evidence_label="synthetic",
never presented as observed). Every expectation is independently
calculated from the fixture's shape (statistics skill), never read back
from the code under test. Shapes mirror the pinned real-data facts
(evidence/U06/design-notes.md): the Findex survey grid (66 annual periods
1960-2025, five survey waves, MEX 2022 instead of 2021), the internet
1990 zero-base / 1993 tiny-positive-base case, and the account base-2011
hand pins (BRA 154.63763556988297, CHN 140.0607891101009,
DEU 100.16783875353197 at 2024).

Layers covered:
- the closed eligibility registry: exact exclusion reasons, the exact
  eligible tuple, the partition over CATALOG in BOTH directions (S19
  anchoring), unknown-id exclusion;
- eligible_common_bases / base_values: strictly-positive rule (zero,
  negative, missing excluded), intersection semantics, max-vintage
  duplicate resolution, ValueError guards;
- indexed_series / indexed_chart_traces: I(base) == 100.0 EXACTLY (incl.
  float-hostile bases), the 80 -> 100 == 125.0 hand fixture, full
  precision, None preserved exactly where raw is None (observed structure
  invariant: isolated points / segments / bridges unchanged), raw values
  and provenance untouched, one common base for ALL countries;
- indexed_matrix_rows: union grid, repr cells, missing named, no-record
  MISSING;
- indexed_export_csv: exact header, row order, missing naming, base
  columns, quoting, determinism;
- labels/summary appends: exact pinned strings, value_mode_for_label
  (unknown raises), indexed_text_summary content (latest OBSERVED value,
  explicit none for unobserved countries);
- purity: no input mutation, no streamlit/plotly import, reproducibility.
"""

from __future__ import annotations

import copy
import csv
import inspect
import io

import pytest

import macropulse.views.indexing as indexing_mod
from macropulse.analysis.vintage import VintageConflictError
from macropulse.catalog import CATALOG
from macropulse.views.assembly import (
    MISSING,
    bridge_pairs,
    chart_traces,
    comparison_matrix,
    connected_observed_pairs,
    isolated_point_indices,
)
from macropulse.views.indexing import (
    INDEX_ELIGIBLE,
    INDEX_EXCLUSIONS,
    base_values,
    eligible_common_bases,
    index_eligibility,
    indexed_chart_traces,
    indexed_export_csv,
    indexed_matrix_rows,
    indexed_series,
)
from macropulse.views.labels import (
    INDEX_FORMULA_NOTE,
    VALUE_MODE_LABELS,
    VALUE_MODES,
    index_exclusion_message,
    indexed_base_caption,
    no_eligible_base_message,
    value_mode_for_label,
)
from macropulse.views.summary import indexed_text_summary

# Registration order (alphabetical), mirroring the served /countries panel.
PANEL = ["BRA", "CHN", "DEU", "GBR", "IND", "JPN", "KOR", "MEX", "USA", "ZAF"]
SURVEY_YEARS = (2011, 2014, 2017, 2021, 2024)
MEX_YEARS = (2011, 2014, 2017, 2022, 2024)  # MEX wave: 2022 instead of 2021
GRID_START, GRID_END = 1960, 2025
N_PERIODS = GRID_END - GRID_START + 1  # 66, independently calculated
BASE = "2011-01-01"
WAVE_INDICES = [y - GRID_START for y in SURVEY_YEARS]  # [51, 54, 57, 61, 64]

# Real-data pins (evidence/U06/design-notes.md): account base 2011 values
# and the hand-computed indexed 2024 values (100.0 * raw / base).
REAL_BASE = {
    "BRA": 55.860384771673,
    "CHN": 63.8173128563221,
    "DEU": 98.1336173269525,
}
REAL_2024 = {
    "BRA": 86.3811782311541,
    "CHN": 89.3830319754266,
    "DEU": 98.2983235670699,
}
REAL_INDEXED_2024 = {
    "BRA": 154.63763556988297,
    "CHN": 140.0607891101009,
    "DEU": 100.16783875353197,
}
# Intermediate waves of the real-shaped pin: plausible synthetic fillers
# (only 2011 and 2024 carry the pinned real values).
REAL_MID = {
    "BRA": {2014: 65.0, 2017: 72.0, 2021: 80.0},
    "CHN": {2014: 70.0, 2017: 78.0, 2021: 85.0},
    "DEU": {2014: 98.5, 2017: 99.0, 2021: 98.7},
}

CSV_HEADER = (
    "indicator_id,country_iso3,period,raw_value,indexed_value,base_period,"
    "base_value,unit,missing_reason,vintage,evidence_label,quality_grade"
)


def obs(**overrides: object) -> dict:
    """One synthetic observation shaped like the service's ObservationOut."""
    base: dict[str, object] = {
        "indicator_id": "account_ownership_pct",
        "country_iso3": "USA",
        "period": "2011-01-01",
        "value": 60.0,
        "unit": "percent_of_adults",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": {
            "system": "world_bank",
            "code": "FX.OWN.TOTL.ZS",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": "2026-01-25T13:30:00Z",
        "retrieval_time": "2026-01-25T14:00:00Z",
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def survey_value(country: str, year: int) -> float:
    """Independently calculated default survey fixture value."""
    return 60.0 + (year - 2011) + PANEL.index(country)


def survey_rows(
    country: str,
    years: tuple[int, ...] = SURVEY_YEARS,
    values: dict[int, float] | None = None,
) -> list[dict]:
    """66 annual rows 1960-2025; values only in the survey years.

    Every other year is a source-confirmed NULL gap (61 gaps per country)
    - the Findex wave shape. ``values`` overrides the default per-year
    value (used for the real-data-shaped pin).
    """
    rows = []
    for year in range(GRID_START, GRID_END + 1):
        if year in years:
            value = values[year] if values is not None else survey_value(country, year)
            rows.append(obs(country_iso3=country, period=f"{year}-01-01", value=value))
        else:
            rows.append(
                obs(
                    country_iso3=country,
                    period=f"{year}-01-01",
                    value=None,
                    missing_reason="wb_missing_value",
                )
            )
    return rows


def real_pin_rows() -> list[dict]:
    """BRA/CHN/DEU Findex grid with the pinned real 2011/2024 values.

    Intermediate waves are plausible synthetic fillers (only 2011 and
    2024 are pinned); every row stays evidence_label="synthetic".
    """
    rows = []
    for c in ("BRA", "CHN", "DEU"):
        values = {2011: REAL_BASE[c], 2024: REAL_2024[c], **REAL_MID[c]}
        rows += survey_rows(c, values=values)
    return rows


def hand_rows() -> list[dict]:
    """The hand fixture: raw 80 at base, raw 100 later -> indexed 125.0."""
    return [
        obs(country_iso3="USA", period="2011-01-01", value=80.0),
        obs(country_iso3="USA", period="2024-01-01", value=100.0),
    ]


def internet_rows() -> list[dict]:
    """The real internet shape: 1990 zeros (ineligible base), 1993 tiny
    positives (eligible). DEU 0.464 is float-hostile: 100.0*x/x != 100.0."""
    rows = []
    for c, v1990, v1993 in (
        ("BRA", 0.0, 0.0255),
        ("CHN", 0.0, 0.000169),
        ("DEU", 0.464, 0.464),
    ):
        rows.append(
            obs(
                indicator_id="internet_users_pct",
                country_iso3=c,
                period="1990-01-01",
                value=v1990,
                unit="percent",
            )
        )
        rows.append(
            obs(
                indicator_id="internet_users_pct",
                country_iso3=c,
                period="1993-01-01",
                value=v1993,
                unit="percent",
            )
        )
    return rows


def gap_rows() -> list[dict]:
    """Dense-with-a-gap: observed 2015/2016, NULL 2017/2018, observed
    2019/2020 - one bridge pair, two analytical segments, no isolated."""
    return [
        obs(country_iso3="USA", period="2015-01-01", value=10.0),
        obs(country_iso3="USA", period="2016-01-01", value=20.0),
        obs(
            country_iso3="USA",
            period="2017-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
        obs(
            country_iso3="USA",
            period="2018-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
        obs(country_iso3="USA", period="2019-01-01", value=40.0),
        obs(country_iso3="USA", period="2020-01-01", value=50.0),
    ]


# --- eligibility registry ---------------------------------------------------------


def test_index_exclusions_exact_ids_and_verbatim_reasons() -> None:
    assert set(INDEX_EXCLUSIONS) == {
        "gdp_real_growth",
        "cpi_inflation",
        "unemployment_rate",
        "youth_unemployment_rate",
        "neet_rate",
        "policy_rate",
        # U14 extension: the USA-only quarterly SAAR level is excluded from
        # CROSS-COUNTRY indexing (U15's constant-LCU family owns that).
        "gdp_real_level_usa",
        # U15 extension: the international BIS policy-rate pilot is a policy
        # instrument too - excluded for the same pinned reason as policy_rate.
        "policy_rate_international",
    }
    growth_reason = (
        "already a transformed growth series (annual % change); indexing a "
        "growth rate would compound percentages into a misleading curve"
    )
    rate_reason = (
        "a labor-market rate (% of a population); relative change of a rate "
        "misleads - percentage-point change is the honest measure"
    )
    policy_reason = (
        "a policy interest rate that can sit at or near zero; indexing it "
        "implies relative growth of a policy instrument, which is not meaningful"
    )
    assert INDEX_EXCLUSIONS["gdp_real_growth"] == growth_reason
    assert INDEX_EXCLUSIONS["cpi_inflation"] == growth_reason
    assert INDEX_EXCLUSIONS["unemployment_rate"] == rate_reason
    assert INDEX_EXCLUSIONS["youth_unemployment_rate"] == rate_reason
    assert INDEX_EXCLUSIONS["neet_rate"] == rate_reason
    assert INDEX_EXCLUSIONS["policy_rate"] == policy_reason
    # U15: the international pilot shares the pinned policy reason verbatim.
    assert INDEX_EXCLUSIONS["policy_rate_international"] == policy_reason
    # The six U06-pinned reasons above stay verbatim; U14 adds its own.
    assert INDEX_EXCLUSIONS["gdp_real_level_usa"] == (
        "a USA-only quarterly SAAR level - cross-country fixed-base indexing "
        "belongs to the U15 constant-LCU GDP family, not this single-country series"
    )


def test_index_eligible_exact_tuple_contract_order() -> None:
    # The exact order pinned by the contract's enumeration (verbatim).
    assert INDEX_ELIGIBLE == (
        "internet_users_pct",
        "mobile_subscriptions_per100",
        "account_ownership_pct",
        "digital_payments_made_pct",
        "tertiary_enrollment",
        "health_expenditure_pct_gdp",
        # U15 appends the constant-LCU GDP level (the six U06 entries keep order).
        "gdp_real_level",
    )
    assert isinstance(INDEX_ELIGIBLE, tuple)
    assert isinstance(INDEX_EXCLUSIONS, dict)


def test_eligibility_partition_covers_catalog_both_directions() -> None:
    # S19 anchoring: a NEW catalog indicator fails this test until it is
    # classified in INDEX_EXCLUSIONS or INDEX_ELIGIBLE.
    catalog_ids = {ind.indicator_id for ind in CATALOG}
    excluded = set(INDEX_EXCLUSIONS)
    eligible = set(INDEX_ELIGIBLE)
    assert excluded | eligible == catalog_ids  # no unclassified indicator
    assert excluded & eligible == set()  # disjoint
    assert excluded <= catalog_ids  # no phantom exclusion
    assert eligible <= catalog_ids  # no phantom eligible id
    # U15: catalog 13 -> 15 (gdp_real_level eligible, policy_rate_international
    # excluded); exclusions 7 -> 8, eligible 6 -> 7.
    assert len(INDEX_EXCLUSIONS) == 8
    assert len(INDEX_ELIGIBLE) == 7
    assert len(catalog_ids) == 15


def test_index_eligibility_eligible_reason_exact() -> None:
    for indicator_id in INDEX_ELIGIBLE:
        verdict = index_eligibility(indicator_id)
        assert verdict == {
            "eligible": True,
            "reason": (
                "a positive level series - relative change from a common "
                "base is meaningful"
            ),
        }


def test_index_eligibility_excluded_reasons_match_registry() -> None:
    for indicator_id, reason in INDEX_EXCLUSIONS.items():
        assert index_eligibility(indicator_id) == {
            "eligible": False,
            "reason": reason,
        }


def test_index_eligibility_unknown_id_excluded_exact_reason() -> None:
    for unknown in ("mystery_code", "", "gdp_real_growth_extra"):
        assert index_eligibility(unknown) == {
            "eligible": False,
            "reason": (
                "no catalog entry for this indicator - indexing eligibility "
                "cannot be established"
            ),
        }


def test_index_eligibility_agrees_with_registry_for_every_catalog_id() -> None:
    for ind in CATALOG:
        verdict = index_eligibility(ind.indicator_id)
        assert set(verdict) == {"eligible", "reason"}
        assert isinstance(verdict["eligible"], bool)
        assert verdict["eligible"] == (ind.indicator_id in INDEX_ELIGIBLE)


# --- eligible_common_bases ----------------------------------------------------------


def test_bases_hand_fixture_both_observed_periods() -> None:
    assert eligible_common_bases(hand_rows(), ["USA"]) == [
        "2011-01-01",
        "2024-01-01",
    ]


def test_bases_survey_three_countries_are_the_five_waves() -> None:
    rows = survey_rows("BRA") + survey_rows("CHN") + survey_rows("DEU")
    assert eligible_common_bases(rows, ["BRA", "CHN", "DEU"]) == [
        f"{y}-01-01" for y in SURVEY_YEARS
    ]


def test_bases_mex_wave_drops_2021_and_2022() -> None:
    rows = (
        survey_rows("BRA")
        + survey_rows("CHN")
        + survey_rows("DEU")
        + survey_rows("MEX", MEX_YEARS)
    )
    assert eligible_common_bases(rows, ["BRA", "CHN", "DEU", "MEX"]) == [
        "2011-01-01",
        "2014-01-01",
        "2017-01-01",
        "2024-01-01",
    ]


def test_bases_zero_excluded_internet_1990_default_moves_to_1993() -> None:
    # The pinned real case: BRA/CHN are 0.0 at 1990 -> ineligible; the
    # first strictly-positive common base is 1993 (tiny positives count).
    rows = internet_rows()
    order = ["BRA", "CHN", "DEU"]
    assert eligible_common_bases(rows, order) == ["1993-01-01"]
    assert base_values(rows, order, "1993-01-01") == {
        "BRA": 0.0255,
        "CHN": 0.000169,
        "DEU": 0.464,
    }


def test_bases_negative_excluded() -> None:
    rows = [
        obs(period="2011-01-01", value=-2.0),
        obs(period="2024-01-01", value=5.0),
    ]
    assert eligible_common_bases(rows, ["USA"]) == ["2024-01-01"]


def test_bases_missing_for_one_country_excluded() -> None:
    rows = [
        obs(
            country_iso3="BRA",
            period="2011-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
        obs(country_iso3="CHN", period="2011-01-01", value=50.0),
        obs(country_iso3="BRA", period="2024-01-01", value=60.0),
        obs(country_iso3="CHN", period="2024-01-01", value=70.0),
    ]
    assert eligible_common_bases(rows, ["BRA", "CHN"]) == ["2024-01-01"]


def test_bases_zero_for_one_country_excluded() -> None:
    rows = [
        obs(country_iso3="BRA", period="2011-01-01", value=0.0),
        obs(country_iso3="CHN", period="2011-01-01", value=50.0),
        obs(country_iso3="BRA", period="2024-01-01", value=60.0),
        obs(country_iso3="CHN", period="2024-01-01", value=70.0),
    ]
    assert eligible_common_bases(rows, ["BRA", "CHN"]) == ["2024-01-01"]


def test_bases_rowless_selected_country_is_empty_never_dropped() -> None:
    assert eligible_common_bases(hand_rows(), ["USA", "BRA"]) == []


def test_bases_null_only_selected_country_is_empty() -> None:
    rows = hand_rows() + [
        obs(
            country_iso3="BRA",
            period="2011-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
        obs(
            country_iso3="BRA",
            period="2024-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
    ]
    assert eligible_common_bases(rows, ["USA", "BRA"]) == []


def test_bases_empty_order_and_empty_input() -> None:
    assert eligible_common_bases(hand_rows(), []) == []
    assert eligible_common_bases([], ["USA"]) == []
    assert eligible_common_bases([], []) == []


def test_bases_all_zero_or_negative_is_empty() -> None:
    rows = [
        obs(period="2011-01-01", value=0.0),
        obs(period="2024-01-01", value=-1.0),
    ]
    assert eligible_common_bases(rows, ["USA"]) == []


def test_bases_ignores_countries_outside_order() -> None:
    rows = survey_rows("USA") + survey_rows("BRA", MEX_YEARS)
    assert eligible_common_bases(rows, ["USA"]) == [f"{y}-01-01" for y in SURVEY_YEARS]


def test_bases_sorted_and_input_order_independent() -> None:
    rows = survey_rows("BRA") + survey_rows("CHN") + survey_rows("DEU")
    expected = eligible_common_bases(rows, ["BRA", "CHN", "DEU"])
    assert expected == sorted(expected)
    assert eligible_common_bases(list(reversed(rows)), ["BRA", "CHN", "DEU"]) == (
        expected
    )


def test_bases_duplicate_rows_max_vintage_wins() -> None:
    older = obs(period="2011-01-01", value=0.0, vintage="2026-01-25")
    newer = obs(period="2011-01-01", value=5.0, vintage="2026-02-25")
    later = obs(period="2024-01-01", value=10.0)
    for rows in ([older, newer, later], [newer, older, later]):
        assert eligible_common_bases(rows, ["USA"]) == [
            "2011-01-01",
            "2024-01-01",
        ]
        assert base_values(rows, ["USA"], "2011-01-01") == {"USA": 5.0}


def test_bases_duplicate_newer_null_or_negative_excludes_period() -> None:
    for bad in (None, -1.0):
        older = obs(period="2011-01-01", value=5.0, vintage="2026-01-25")
        newer = obs(
            period="2011-01-01",
            value=bad,
            vintage="2026-02-25",
            missing_reason="wb_missing_value" if bad is None else None,
        )
        later = obs(period="2024-01-01", value=10.0)
        for rows in ([older, newer, later], [newer, older, later]):
            assert eligible_common_bases(rows, ["USA"]) == ["2024-01-01"]


def test_bases_duplicate_equal_vintage_conflict_rejected() -> None:
    # R04/E4 amendment (declared integration duty): strict > on vintage still
    # selects the newest, but conflicting same-source equal-vintage ties are no
    # longer order-dependent first-wins - the shared selector rejects them with
    # a named conflict under BOTH input orders (shuffle-invariant: same error).
    first = obs(period="2011-01-01", value=5.0, vintage="2026-01-25")
    second = obs(period="2011-01-01", value=9.0, vintage="2026-01-25")
    for rows in ([first, second], [second, first]):
        with pytest.raises(VintageConflictError) as excinfo:
            base_values(rows, ["USA"], "2011-01-01")
        assert excinfo.value.reason == "conflicting_values"


# --- base_values -------------------------------------------------------------------


def test_base_values_real_pin_keys_in_country_order() -> None:
    rows = real_pin_rows()
    order = ["DEU", "BRA", "CHN"]  # non-alphabetical: order must come from here
    values = base_values(rows, order, BASE)
    assert list(values) == order
    assert values == {c: REAL_BASE[c] for c in order}
    # Untouched full precision (repr survives).
    for c in order:
        assert repr(values[c]) == repr(REAL_BASE[c])


def test_base_values_one_common_base_for_all_countries() -> None:
    rows = real_pin_rows()
    order = ["BRA", "CHN", "DEU"]
    values = base_values(rows, order, BASE)
    series = indexed_series(rows, order, BASE)
    # Every country's base-period index is EXACTLY 100.0 from the SAME
    # base_period; each country divides by its OWN base raw value.
    for c in order:
        base_row = next(r for r in series[c] if r["period"] == BASE)
        assert base_row["raw"] == values[c] == REAL_BASE[c]
        assert base_row["indexed"] == 100.0
        later = next(r for r in series[c] if r["period"] == "2024-01-01")
        assert later["indexed"] == 100.0 * REAL_2024[c] / values[c]


def test_base_values_alternative_base_recomputes_for_every_country() -> None:
    rows = real_pin_rows()
    order = ["BRA", "CHN", "DEU"]
    alt = "2014-01-01"
    values = base_values(rows, order, alt)
    series = indexed_series(rows, order, alt)
    for c in order:
        assert values[c] == REAL_MID[c][2014]
        alt_row = next(r for r in series[c] if r["period"] == alt)
        assert alt_row["indexed"] == 100.0
        base_row = next(r for r in series[c] if r["period"] == BASE)
        assert base_row["indexed"] == 100.0 * REAL_BASE[c] / values[c]


# --- ValueError guards (all five base-taking builders) ------------------------------

BUILDERS = [
    pytest.param(lambda r, o, b: base_values(r, o, b), id="base_values"),
    pytest.param(lambda r, o, b: indexed_series(r, o, b), id="series"),
    pytest.param(lambda r, o, b: indexed_chart_traces(r, o, b), id="traces"),
    pytest.param(lambda r, o, b: indexed_matrix_rows(r, o, b), id="matrix"),
    pytest.param(
        lambda r, o, b: indexed_export_csv(r, o, b, "account_ownership_pct"),
        id="csv",
    ),
]

INELIGIBLE_CASES = [
    pytest.param(
        [obs(period="2011-01-01", value=0.0), obs(period="2024-01-01", value=5.0)],
        ["USA"],
        "2011-01-01",
        id="zero-base",
    ),
    pytest.param(
        [obs(period="2011-01-01", value=-2.0), obs(period="2024-01-01", value=5.0)],
        ["USA"],
        "2011-01-01",
        id="negative-base",
    ),
    pytest.param(
        [
            obs(
                country_iso3="BRA",
                period="2011-01-01",
                value=None,
                missing_reason="wb_missing_value",
            ),
            obs(country_iso3="CHN", period="2011-01-01", value=50.0),
            obs(country_iso3="BRA", period="2024-01-01", value=60.0),
            obs(country_iso3="CHN", period="2024-01-01", value=70.0),
        ],
        ["BRA", "CHN"],
        "2011-01-01",
        id="missing-base",
    ),
    pytest.param(hand_rows(), ["USA"], "1999-01-01", id="period-not-served"),
    pytest.param(hand_rows(), ["USA", "BRA"], "2011-01-01", id="rowless-country"),
    pytest.param(hand_rows(), [], "2011-01-01", id="empty-country-order"),
    pytest.param([], ["USA"], "2011-01-01", id="empty-observations"),
]


@pytest.mark.parametrize("builder", BUILDERS)
@pytest.mark.parametrize(("rows", "order", "base"), INELIGIBLE_CASES)
def test_ineligible_base_raises_value_error(builder, rows, order, base) -> None:
    with pytest.raises(ValueError, match="not an eligible common base"):
        builder(rows, order, base)


def test_single_common_base_parameter_by_construction() -> None:
    # Per-country different bases are impossible: every builder takes ONE
    # base_period string (exact public signatures pinned).
    for fn in (base_values, indexed_series, indexed_chart_traces, indexed_matrix_rows):
        assert list(inspect.signature(fn).parameters) == [
            "observations",
            "country_order",
            "base_period",
        ]
    assert list(inspect.signature(indexed_export_csv).parameters) == [
        "observations",
        "country_order",
        "base_period",
        "indicator_id",
    ]
    assert list(inspect.signature(eligible_common_bases).parameters) == [
        "observations",
        "country_order",
    ]
    assert list(inspect.signature(index_eligibility).parameters) == ["indicator_id"]


# --- indexed_series: the math --------------------------------------------------------


def test_series_hand_fixture_80_to_100_is_exactly_125() -> None:
    series = indexed_series(hand_rows(), ["USA"], BASE)
    assert list(series) == ["USA"]
    assert series["USA"] == [
        {
            "period": "2011-01-01",
            "raw": 80.0,
            "indexed": 100.0,
            "vintage": "2026-01-25",
            "evidence_label": "synthetic",
            "quality_grade": "ungraded",
            "missing_reason": None,
        },
        {
            "period": "2024-01-01",
            "raw": 100.0,
            "indexed": 125.0,
            "vintage": "2026-01-25",
            "evidence_label": "synthetic",
            "quality_grade": "ungraded",
            "missing_reason": None,
        },
    ]
    assert series["USA"][1]["indexed"] == 125.0  # EXACT, not approx
    assert repr(series["USA"][1]["indexed"]) == "125.0"


@pytest.mark.parametrize("base_value", [0.1, 0.000169, 55.860384771673, 0.464])
def test_series_base_period_is_exactly_100_for_float_hostile_bases(
    base_value,
) -> None:
    rows = [
        obs(period="2011-01-01", value=base_value),
        obs(period="2024-01-01", value=base_value * 3.0),
    ]
    series = indexed_series(rows, ["USA"], BASE)
    assert series["USA"][0]["indexed"] == 100.0
    assert repr(series["USA"][0]["indexed"]) == "100.0"
    assert series["USA"][1]["indexed"] == 100.0 * (base_value * 3.0) / base_value


def test_naive_base_division_is_not_always_exact() -> None:
    # Why the base period is special-cased: IEEE754 makes 100.0*x/x drift
    # for some x (0.464 is the pinned real DEU internet 1993 base value).
    assert 100.0 * 0.464 / 0.464 != 100.0
    rows = [obs(period="2011-01-01", value=0.464)]
    assert indexed_series(rows, ["USA"], BASE)["USA"][0]["indexed"] == 100.0


def test_series_real_data_pin_exact_indexed_2024() -> None:
    rows = real_pin_rows()
    order = ["BRA", "CHN", "DEU"]
    series = indexed_series(rows, order, BASE)
    for c in order:
        row = next(r for r in series[c] if r["period"] == "2024-01-01")
        # Expected computed with 100.0 * raw / base - exact equality.
        assert row["indexed"] == 100.0 * REAL_2024[c] / REAL_BASE[c]
        assert row["indexed"] == REAL_INDEXED_2024[c]
        base_row = next(r for r in series[c] if r["period"] == BASE)
        assert base_row["indexed"] == 100.0


def test_series_full_precision_no_rounding() -> None:
    base_raw = 60.0 + 1.0 / 7.0  # repeating decimal
    later_raw = 70.0 + 2.0 / 7.0
    rows = [
        obs(period="2011-01-01", value=base_raw),
        obs(period="2024-01-01", value=later_raw),
    ]
    indexed = indexed_series(rows, ["USA"], BASE)["USA"][1]["indexed"]
    assert indexed == 100.0 * later_raw / base_raw
    assert indexed != round(indexed, 2)
    assert repr(indexed) == repr(100.0 * later_raw / base_raw)


def test_series_missing_raw_stays_none_never_zero_filled() -> None:
    rows = survey_rows("USA")
    series = indexed_series(rows, ["USA"], BASE)
    assert len(series["USA"]) == N_PERIODS
    none_indices = [i for i, r in enumerate(series["USA"]) if r["indexed"] is None]
    raw_none_indices = [i for i, r in enumerate(series["USA"]) if r["raw"] is None]
    assert none_indices == raw_none_indices
    assert len(none_indices) == 61  # 66 grid - 5 waves
    observed_indices = [i for i in range(N_PERIODS) if i not in none_indices]
    assert observed_indices == WAVE_INDICES
    for i in observed_indices:
        year = GRID_START + i
        assert series["USA"][i]["indexed"] == (
            100.0 * survey_value("USA", year) / survey_value("USA", 2011)
        )
    # No invented value: every None row keeps its reason, never 0.0.
    for i in none_indices:
        assert series["USA"][i]["indexed"] is None
        assert series["USA"][i]["missing_reason"] == "wb_missing_value"


def test_series_provenance_and_raw_copied_untouched() -> None:
    rows = [
        obs(
            period="2011-01-01",
            value=80.0,
            vintage="2026-01-25",
            quality_grade="revised",
        ),
        obs(
            period="2012-01-01",
            value=None,
            missing_reason="wb_missing_value",
            vintage="2026-02-25",
            quality_grade="flagged",
        ),
        obs(
            period="2024-01-01",
            value=100.0,
            vintage="2026-03-25",
            quality_grade="ungraded",
        ),
    ]
    series = indexed_series(rows, ["USA"], BASE)["USA"]
    for row, served in zip(series, rows, strict=True):
        assert row["period"] == served["period"]
        assert row["raw"] == served["value"]
        assert row["vintage"] == served["vintage"]
        assert row["evidence_label"] == served["evidence_label"]
        assert row["quality_grade"] == served["quality_grade"]
        assert row["missing_reason"] == served["missing_reason"]
        assert set(row) == {
            "period",
            "raw",
            "indexed",
            "vintage",
            "evidence_label",
            "quality_grade",
            "missing_reason",
        }


def test_series_keys_follow_country_order_and_ignore_outside() -> None:
    # A rowless SELECTED country can never reach the series (the base
    # guard fires first - pinned in the ValueError suite); countries
    # OUTSIDE the order are ignored, and key order is country_order.
    rows = survey_rows("BRA") + survey_rows("DEU") + survey_rows("ZAF")
    series = indexed_series(rows, ["DEU", "BRA"], BASE)
    assert list(series) == ["DEU", "BRA"]
    assert "ZAF" not in series


def test_series_sorted_by_period_regardless_of_input_order() -> None:
    rows = list(reversed(survey_rows("USA")))
    series = indexed_series(rows, ["USA"], BASE)
    periods = [r["period"] for r in series["USA"]]
    assert periods == sorted(periods)
    assert periods == [f"{y}-01-01" for y in range(GRID_START, GRID_END + 1)]


def test_series_duplicate_rows_one_entry_max_vintage() -> None:
    older = obs(period="2011-01-01", value=0.0, vintage="2026-01-25")
    newer = obs(period="2011-01-01", value=5.0, vintage="2026-02-25")
    later = obs(period="2024-01-01", value=10.0)
    for rows in ([older, newer, later], [newer, older, later]):
        series = indexed_series(rows, ["USA"], BASE)
        assert len(series["USA"]) == 2  # one row per served (country, period)
        assert series["USA"][0]["raw"] == 5.0
        assert series["USA"][0]["vintage"] == "2026-02-25"
        assert series["USA"][0]["indexed"] == 100.0
        assert series["USA"][1]["indexed"] == 200.0


def test_series_observed_zero_value_at_non_base_period_is_kept() -> None:
    # A zero VALUE is honest data (only a zero BASE is ineligible).
    rows = internet_rows()
    order = ["BRA", "CHN", "DEU"]
    series = indexed_series(rows, order, "1993-01-01")
    bra_1990 = next(r for r in series["BRA"] if r["period"] == "1990-01-01")
    assert bra_1990["raw"] == 0.0
    assert bra_1990["indexed"] == 0.0  # 100.0 * 0.0 / 0.0255
    # The special case applies ONLY at the base period: DEU 1990 has
    # raw == base value but is NOT the base -> plain full-precision math.
    deu_1990 = next(r for r in series["DEU"] if r["period"] == "1990-01-01")
    assert deu_1990["indexed"] == 100.0 * 0.464 / 0.464
    assert deu_1990["indexed"] != 100.0
    deu_1993 = next(r for r in series["DEU"] if r["period"] == "1993-01-01")
    assert deu_1993["indexed"] == 100.0


# --- indexed_chart_traces --------------------------------------------------------------


def test_traces_hand_fixture_exact_shape() -> None:
    traces = indexed_chart_traces(hand_rows(), ["USA"], BASE)
    assert traces == [
        {
            "country": "USA",
            "xs": ["2011-01-01", "2024-01-01"],
            "ys": [100.0, 125.0],
            "unit": "percent_of_adults",
            "hover": [
                {
                    "vintage": "2026-01-25",
                    "evidence_label": "synthetic",
                    "quality_grade": "ungraded",
                    "missing_reason": None,
                    "raw_value": 80.0,
                },
                {
                    "vintage": "2026-01-25",
                    "evidence_label": "synthetic",
                    "quality_grade": "ungraded",
                    "missing_reason": None,
                    "raw_value": 100.0,
                },
            ],
        }
    ]


def test_traces_none_structure_matches_raw_traces_exactly() -> None:
    rows = survey_rows("BRA") + survey_rows("CHN") + survey_rows("DEU")
    order = ["BRA", "CHN", "DEU"]
    raw = chart_traces(rows, order)
    indexed = indexed_chart_traces(rows, order, BASE)
    assert len(indexed) == len(raw) == 3
    for rt, it in zip(raw, indexed, strict=True):
        assert it["country"] == rt["country"]
        assert it["xs"] == rt["xs"]
        assert it["unit"] == rt["unit"]
        raw_nones = [i for i, y in enumerate(rt["ys"]) if y is None]
        idx_nones = [i for i, y in enumerate(it["ys"]) if y is None]
        assert idx_nones == raw_nones  # observed structure invariant
        assert len(it["hover"]) == len(it["ys"])
        for h, raw_y in zip(it["hover"], rt["ys"], strict=True):
            assert h["raw_value"] == raw_y  # raw travels untouched on hover


def test_traces_sparse_wave_structure_invariant_under_indexing() -> None:
    rows = survey_rows("USA")
    raw = chart_traces(rows, ["USA"])[0]
    indexed = indexed_chart_traces(rows, ["USA"], BASE)[0]
    # Independently calculated wave positions on the 66-period grid.
    assert isolated_point_indices(indexed["xs"], indexed["ys"]) == WAVE_INDICES
    assert connected_observed_pairs(indexed["ys"]) == []
    assert bridge_pairs(indexed["ys"]) == [(51, 54), (54, 57), (57, 61), (61, 64)]
    # Identical structure on the raw ys (indexing invents/removes nothing).
    assert isolated_point_indices(raw["xs"], raw["ys"]) == WAVE_INDICES
    assert connected_observed_pairs(raw["ys"]) == []
    assert bridge_pairs(raw["ys"]) == bridge_pairs(indexed["ys"])


def test_traces_dense_with_gap_structure_invariant() -> None:
    rows = gap_rows()
    raw = chart_traces(rows, ["USA"])[0]
    indexed = indexed_chart_traces(rows, ["USA"], "2015-01-01")[0]
    assert indexed["ys"] == [100.0, 200.0, None, None, 400.0, 500.0]
    assert connected_observed_pairs(indexed["ys"]) == [(0, 1), (4, 5)]
    assert bridge_pairs(indexed["ys"]) == [(1, 4)]
    assert isolated_point_indices(indexed["xs"], indexed["ys"]) == []
    assert bridge_pairs(indexed["ys"]) == bridge_pairs(raw["ys"])
    assert connected_observed_pairs(indexed["ys"]) == connected_observed_pairs(
        raw["ys"]
    )


def test_traces_unit_is_first_served_rows_unit() -> None:
    rows = [
        obs(period="2024-01-01", value=100.0, unit="u_late"),
        obs(period="2011-01-01", value=80.0, unit="u_early"),
    ]
    traces = indexed_chart_traces(rows, ["USA"], BASE)
    assert traces[0]["unit"] == "u_early"  # earliest served row, mirrors chart_traces


def test_traces_follow_country_order_and_ignore_outside() -> None:
    rows = survey_rows("BRA") + survey_rows("DEU") + survey_rows("ZAF")
    traces = indexed_chart_traces(rows, ["DEU", "BRA"], BASE)
    assert [t["country"] for t in traces] == ["DEU", "BRA"]


def test_traces_base_ys_exactly_100_for_every_country() -> None:
    rows = real_pin_rows()
    order = ["BRA", "CHN", "DEU"]
    traces = indexed_chart_traces(rows, order, BASE)
    for t in traces:
        i = t["xs"].index(BASE)
        assert t["ys"][i] == 100.0
        assert repr(t["ys"][i]) == "100.0"


def test_traces_duplicate_max_vintage_in_hover() -> None:
    older = obs(period="2011-01-01", value=0.0, vintage="2026-01-25")
    newer = obs(period="2011-01-01", value=5.0, vintage="2026-02-25")
    later = obs(period="2024-01-01", value=10.0)
    traces = indexed_chart_traces([older, newer, later], ["USA"], BASE)
    assert traces[0]["xs"] == ["2011-01-01", "2024-01-01"]
    assert traces[0]["hover"][0]["vintage"] == "2026-02-25"
    assert traces[0]["hover"][0]["raw_value"] == 5.0
    assert traces[0]["ys"] == [100.0, 200.0]


def test_traces_ignores_countries_outside_order() -> None:
    rows = hand_rows() + survey_rows("ZAF")
    traces = indexed_chart_traces(rows, ["USA"], BASE)
    assert [t["country"] for t in traces] == ["USA"]
    assert traces[0]["xs"] == ["2011-01-01", "2024-01-01"]


# --- indexed_matrix_rows ---------------------------------------------------------------


def test_matrix_grid_mirrors_comparison_matrix_union() -> None:
    rows = survey_rows("BRA") + survey_rows("CHN") + survey_rows("DEU")
    order = ["BRA", "CHN", "DEU"]
    matrix = indexed_matrix_rows(rows, order, BASE)
    assert [r["period"] for r in matrix] == [
        f"{y}-01-01" for y in range(GRID_START, GRID_END + 1)
    ]
    # The grid is exactly the comparison_matrix union grid (mirror rule).
    assert [r["period"] for r in matrix] == [
        r["period"] for r in comparison_matrix(rows, order)
    ]
    assert len(matrix) == N_PERIODS
    for row in matrix:
        assert set(row) == {"period", *order}


def test_matrix_cells_repr_indexed_missing_named_no_record_missing() -> None:
    rows = [
        obs(country_iso3="USA", period="2011-01-01", value=80.0),
        obs(country_iso3="BRA", period="2011-01-01", value=50.0),
        obs(country_iso3="BRA", period="2013-01-01", value=55.5),
        obs(country_iso3="USA", period="2014-01-01", value=100.0),
        # ZAF is OUTSIDE the order: its period must not extend the grid.
        obs(country_iso3="ZAF", period="2015-01-01", value=70.0),
    ]
    order = ["USA", "BRA"]
    matrix = indexed_matrix_rows(rows, order, BASE)
    assert [r["period"] for r in matrix] == ["2011-01-01", "2013-01-01", "2014-01-01"]
    assert matrix[0] == {"period": "2011-01-01", "USA": "100.0", "BRA": "100.0"}
    assert matrix[1] == {
        "period": "2013-01-01",
        "USA": MISSING,  # no row at all
        "BRA": repr(100.0 * 55.5 / 50.0),  # 111.0, full precision
    }
    assert matrix[2] == {
        "period": "2014-01-01",
        "USA": "125.0",
        "BRA": MISSING,
    }


def test_matrix_served_missing_row_named_with_reason() -> None:
    rows = survey_rows("USA")
    matrix = indexed_matrix_rows(rows, ["USA"], BASE)
    by_period = {r["period"]: r["USA"] for r in matrix}
    assert by_period["2012-01-01"] == "missing (wb_missing_value)"
    assert by_period[BASE] == "100.0"
    assert by_period["2024-01-01"] == repr(
        100.0 * survey_value("USA", 2024) / survey_value("USA", 2011)
    )


def test_matrix_missing_without_reason_named_not_blank() -> None:
    rows = [
        obs(period="2011-01-01", value=80.0),
        obs(period="2012-01-01", value=None, missing_reason=None),
    ]
    matrix = indexed_matrix_rows(rows, ["USA"], BASE)
    assert matrix[1]["USA"] == "missing (no reason recorded)"


def test_matrix_rowless_country_raises_via_base_guard() -> None:
    rows = survey_rows("USA")
    with pytest.raises(ValueError, match="not an eligible common base"):
        indexed_matrix_rows(rows, ["USA", "BRA"], BASE)


def test_matrix_full_precision_repr_cell() -> None:
    base_raw = 60.0 + 1.0 / 7.0
    later_raw = 70.0 + 2.0 / 7.0
    rows = [
        obs(period="2011-01-01", value=base_raw),
        obs(period="2024-01-01", value=later_raw),
    ]
    matrix = indexed_matrix_rows(rows, ["USA"], BASE)
    expected = 100.0 * later_raw / base_raw
    assert matrix[1]["USA"] == repr(expected)
    assert matrix[1]["USA"] != repr(round(expected, 2))


def test_matrix_duplicate_max_vintage_cell() -> None:
    older = obs(period="2011-01-01", value=0.0, vintage="2026-01-25")
    newer = obs(period="2011-01-01", value=5.0, vintage="2026-02-25")
    later = obs(period="2024-01-01", value=10.0)
    matrix = indexed_matrix_rows([older, newer, later], ["USA"], BASE)
    assert len(matrix) == 2
    assert matrix[0]["USA"] == "100.0"
    assert matrix[1]["USA"] == "200.0"


def test_matrix_real_pin_base_row_all_100() -> None:
    rows = real_pin_rows()
    order = ["BRA", "CHN", "DEU"]
    matrix = indexed_matrix_rows(rows, order, BASE)
    base_row = next(r for r in matrix if r["period"] == BASE)
    assert base_row == {"period": BASE, "BRA": "100.0", "CHN": "100.0", "DEU": "100.0"}
    row_2024 = next(r for r in matrix if r["period"] == "2024-01-01")
    for c in order:
        assert row_2024[c] == repr(REAL_INDEXED_2024[c])


# --- indexed_export_csv ----------------------------------------------------------------


def export_fixture() -> list[dict]:
    return [
        obs(country_iso3="BRA", period="2011-01-01", value=80.0),
        obs(
            country_iso3="BRA",
            period="2012-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
        obs(country_iso3="BRA", period="2024-01-01", value=100.0),
        obs(country_iso3="CHN", period="2011-01-01", value=50.0),
        obs(country_iso3="CHN", period="2024-01-01", value=60.0),
    ]


def parse_csv(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def test_export_header_exact() -> None:
    text = indexed_export_csv(
        export_fixture(), ["BRA", "CHN"], BASE, "account_ownership_pct"
    )
    assert text.splitlines()[0] == CSV_HEADER
    assert parse_csv(text)[0] == [
        "indicator_id",
        "country_iso3",
        "period",
        "raw_value",
        "indexed_value",
        "base_period",
        "base_value",
        "unit",
        "missing_reason",
        "vintage",
        "evidence_label",
        "quality_grade",
    ]


def test_export_rows_exact_order_values_and_provenance() -> None:
    text = indexed_export_csv(
        export_fixture(), ["BRA", "CHN"], BASE, "account_ownership_pct"
    )
    rows = parse_csv(text)
    assert len(rows) == 1 + 5  # header + one row per served (country, period)
    assert rows[1:] == [
        [
            "account_ownership_pct",
            "BRA",
            "2011-01-01",
            "80.0",
            "100.0",
            "2011-01-01",
            "80.0",
            "percent_of_adults",
            "",
            "2026-01-25",
            "synthetic",
            "ungraded",
        ],
        [
            "account_ownership_pct",
            "BRA",
            "2012-01-01",
            "missing (wb_missing_value)",
            "missing (wb_missing_value)",
            "2011-01-01",
            "80.0",
            "percent_of_adults",
            "wb_missing_value",
            "2026-01-25",
            "synthetic",
            "ungraded",
        ],
        [
            "account_ownership_pct",
            "BRA",
            "2024-01-01",
            "100.0",
            "125.0",
            "2011-01-01",
            "80.0",
            "percent_of_adults",
            "",
            "2026-01-25",
            "synthetic",
            "ungraded",
        ],
        [
            "account_ownership_pct",
            "CHN",
            "2011-01-01",
            "50.0",
            "100.0",
            "2011-01-01",
            "50.0",
            "percent_of_adults",
            "",
            "2026-01-25",
            "synthetic",
            "ungraded",
        ],
        [
            "account_ownership_pct",
            "CHN",
            "2024-01-01",
            "60.0",
            "120.0",
            "2011-01-01",
            "50.0",
            "percent_of_adults",
            "",
            "2026-01-25",
            "synthetic",
            "ungraded",
        ],
    ]


def test_export_country_order_then_period() -> None:
    text = indexed_export_csv(
        export_fixture(), ["CHN", "BRA"], BASE, "account_ownership_pct"
    )
    rows = parse_csv(text)[1:]
    assert [(r[1], r[2]) for r in rows] == [
        ("CHN", "2011-01-01"),
        ("CHN", "2024-01-01"),
        ("BRA", "2011-01-01"),
        ("BRA", "2012-01-01"),
        ("BRA", "2024-01-01"),
    ]


def test_export_base_columns_on_every_row() -> None:
    text = indexed_export_csv(
        export_fixture(), ["BRA", "CHN"], BASE, "account_ownership_pct"
    )
    for row in parse_csv(text)[1:]:
        assert row[5] == BASE
        assert row[6] == repr({"BRA": 80.0, "CHN": 50.0}[row[1]])


def test_export_missing_named_never_blank_or_zero() -> None:
    rows = [
        obs(period="2011-01-01", value=80.0),
        obs(period="2012-01-01", value=None, missing_reason=None),
    ]
    text = indexed_export_csv(rows, ["USA"], BASE, "account_ownership_pct")
    missing_row = parse_csv(text)[2]
    assert missing_row[3] == "missing (no reason recorded)"
    assert missing_row[4] == "missing (no reason recorded)"
    assert missing_row[8] == ""  # reason column: row's reason or ''
    assert all("0.0" not in cell for cell in missing_row[3:5])


def test_export_ignores_countries_outside_order() -> None:
    # ZAF rows are served but ZAF is not selected: no ZAF export rows.
    # (A rowless SELECTED country can never reach the export - the base
    # guard fires first, pinned in the ValueError suite.)
    rows = export_fixture() + survey_rows("ZAF")
    text = indexed_export_csv(rows, ["BRA", "CHN"], BASE, "account_ownership_pct")
    parsed = parse_csv(text)
    assert len(parsed) == 1 + 5
    assert {r[1] for r in parsed[1:]} == {"BRA", "CHN"}
    assert "ZAF" not in text


def test_export_quotes_fields_with_commas() -> None:
    rows = [
        obs(period="2011-01-01", value=80.0),
        obs(period="2012-01-01", value=None, missing_reason="gap, confirmed by source"),
    ]
    text = indexed_export_csv(rows, ["USA"], BASE, "account_ownership_pct")
    assert '"gap, confirmed by source"' in text
    parsed = parse_csv(text)
    assert parsed[2][8] == "gap, confirmed by source"
    assert parsed[2][3] == "missing (gap, confirmed by source)"
    assert parsed[2][4] == "missing (gap, confirmed by source)"


def test_export_full_precision_real_pin() -> None:
    rows = real_pin_rows()
    order = ["BRA", "CHN", "DEU"]
    text = indexed_export_csv(rows, order, BASE, "account_ownership_pct")
    parsed = parse_csv(text)
    assert len(parsed) == 1 + 3 * N_PERIODS
    for c in order:
        row = next(r for r in parsed[1:] if r[1] == c and r[2] == "2024-01-01")
        assert row[3] == repr(REAL_2024[c])
        assert row[4] == repr(100.0 * REAL_2024[c] / REAL_BASE[c])
        assert row[4] == repr(REAL_INDEXED_2024[c])
        assert row[6] == repr(REAL_BASE[c])
        base_row = next(r for r in parsed[1:] if r[1] == c and r[2] == BASE)
        assert base_row[4] == "100.0"


def test_export_duplicate_max_vintage_row() -> None:
    older = obs(period="2011-01-01", value=0.0, vintage="2026-01-25")
    newer = obs(period="2011-01-01", value=5.0, vintage="2026-02-25")
    later = obs(period="2024-01-01", value=10.0)
    text = indexed_export_csv(
        [older, newer, later], ["USA"], BASE, "account_ownership_pct"
    )
    parsed = parse_csv(text)
    assert len(parsed) == 3  # header + 2 distinct periods
    assert parsed[1][3] == "5.0"
    assert parsed[1][6] == "5.0"
    assert parsed[1][9] == "2026-02-25"
    assert parsed[2][4] == "200.0"


def test_export_indicator_id_column_uses_parameter() -> None:
    text = indexed_export_csv(hand_rows(), ["USA"], BASE, "internet_users_pct")
    for row in parse_csv(text)[1:]:
        assert row[0] == "internet_users_pct"


# --- labels appends: exact pinned strings ----------------------------------------------


def test_value_modes_and_labels_exact() -> None:
    assert VALUE_MODES == ("raw", "indexed")
    assert VALUE_MODE_LABELS == {
        "raw": "Raw values",
        "indexed": "Indexed (base = 100)",
    }
    assert list(VALUE_MODE_LABELS) == ["raw", "indexed"]  # UI order, raw first
    assert set(VALUE_MODE_LABELS) == set(VALUE_MODES)


def test_value_mode_for_label_roundtrip() -> None:
    for key, label in VALUE_MODE_LABELS.items():
        assert value_mode_for_label(label) == key


def test_value_mode_for_label_unknown_raises() -> None:
    for bad in ("Indexed", "raw values", "Raw Values", "", "indexed"):
        with pytest.raises(ValueError, match="unknown value-mode label"):
            value_mode_for_label(bad)


def test_index_formula_note_exact() -> None:
    assert INDEX_FORMULA_NOTE == (
        "Indexed mode: I(t) = 100 × X(t) / X(base). One common base period for "
        "every selected country; the base is 100 by definition. Values are full "
        "precision (rounding only at display time); raw observations are "
        "unchanged - the tables below stay raw."
    )


def test_indexed_base_caption_exact_full_precision() -> None:
    values = {c: REAL_BASE[c] for c in ("BRA", "CHN", "DEU")}
    assert indexed_base_caption(BASE, values) == (
        "Base 2011-01-01 (= 100): BRA 55.860384771673 · CHN 63.8173128563221 "
        "· DEU 98.1336173269525"
    )


def test_indexed_base_caption_follows_dict_insertion_order() -> None:
    values = {"DEU": 98.1336173269525, "BRA": 55.860384771673}
    assert indexed_base_caption(BASE, values) == (
        "Base 2011-01-01 (= 100): DEU 98.1336173269525 · BRA 55.860384771673"
    )
    assert indexed_base_caption(BASE, {}) == "Base 2011-01-01 (= 100): "


def test_indexed_base_caption_discloses_tiny_base() -> None:
    caption = indexed_base_caption("1993-01-01", {"CHN": 0.000169})
    assert caption == "Base 1993-01-01 (= 100): CHN 0.000169"


def test_index_exclusion_message_exact() -> None:
    reason = INDEX_EXCLUSIONS["gdp_real_growth"]
    assert index_exclusion_message("gdp_real_growth", reason) == (
        "Indexed mode is unavailable for gdp_real_growth: already a "
        "transformed growth series (annual % change); indexing a growth "
        "rate would compound percentages into a misleading curve. Switch "
        "to Raw values, or choose an eligible indicator."
    )


def test_no_eligible_base_message_exact() -> None:
    assert no_eligible_base_message(["BRA", "CHN"]) == (
        "No common base period: the selected countries (BRA, CHN) never "
        "share an observed, strictly positive value in the same period. "
        "Indexed mode needs one common base for every country. Change the "
        "country selection, choose another indicator, or switch to Raw values."
    )
    assert "the selected countries (USA)" in no_eligible_base_message(["USA"])


# --- summary append: indexed_text_summary -----------------------------------------------


def test_indexed_text_summary_real_pin_exact_lines() -> None:
    rows = real_pin_rows()
    order = ["BRA", "CHN", "DEU"]
    bv = base_values(rows, order, BASE)
    series = indexed_series(rows, order, BASE)
    text = indexed_text_summary("Account ownership", order, BASE, bv, series)
    lines = text.split("\n")
    assert len(lines) == 2 + 3  # header + base values + one line per country
    assert lines[0] == (
        "**Account ownership** — indexed to the common base 2011-01-01 "
        "(= 100 for every selected country); I(t) = 100 × X(t) / X(base)."
    )
    assert lines[1] == (
        "Base values: BRA 55.860384771673 · CHN 63.8173128563221 · DEU 98.1336173269525"
    )
    for line, c in zip(lines[2:], order, strict=True):
        assert line == (
            f"- **{c}**: indexed {REAL_INDEXED_2024[c]!r} — period "
            f"2024-01-01, vintage 2026-01-25, evidence synthetic, "
            f"quality ◌ ungraded"
        )


def test_indexed_text_summary_latest_observed_not_latest_served() -> None:
    rows = hand_rows() + [
        obs(period="2025-01-01", value=None, missing_reason="wb_missing_value")
    ]
    order = ["USA"]
    text = indexed_text_summary(
        "Account ownership",
        order,
        BASE,
        base_values(rows, order, BASE),
        indexed_series(rows, order, BASE),
    )
    line = next(ln for ln in text.split("\n") if ln.startswith("- **USA**"))
    assert "indexed 125.0" in line
    assert "period 2024-01-01" in line
    assert "2025-01-01" not in line  # the trailing NULL is not the headline


def test_indexed_text_summary_names_unobserved_country_explicitly() -> None:
    # Defensive branch: a country whose served rows are ALL missing is
    # named as having no observed value - never a fabricated index.
    none_row = {
        "period": "2024-01-01",
        "raw": None,
        "indexed": None,
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": "wb_missing_value",
    }
    series = {"BRA": [dict(none_row, period="2011-01-01"), none_row]}
    text = indexed_text_summary(
        "Account ownership", ["BRA", "ZAF"], BASE, {"BRA": 80.0}, series
    )
    lines = text.split("\n")
    bra = next(ln for ln in lines if ln.startswith("- **BRA**"))
    assert bra == (
        "- **BRA**: no observed value — latest period 2024-01-01 is missing "
        "(wb_missing_value); vintage 2026-01-25, evidence synthetic, "
        "quality ◌ ungraded"
    )
    assert "indexed" not in bra  # no fabricated number
    assert "- **ZAF**: no record for this indicator" in lines


def test_indexed_text_summary_missing_without_reason_named() -> None:
    none_row = {
        "period": "2011-01-01",
        "raw": None,
        "indexed": None,
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    text = indexed_text_summary(
        "Account ownership", ["BRA"], BASE, {"BRA": 80.0}, {"BRA": [none_row]}
    )
    assert "missing (no reason recorded)" in text


def test_indexed_text_summary_full_precision_and_deterministic() -> None:
    base_raw = 60.0 + 1.0 / 7.0
    later_raw = 70.0 + 2.0 / 7.0
    rows = [
        obs(period="2011-01-01", value=base_raw),
        obs(period="2024-01-01", value=later_raw),
    ]
    order = ["USA"]
    bv = base_values(rows, order, BASE)
    series = indexed_series(rows, order, BASE)
    text = indexed_text_summary("Account ownership", order, BASE, bv, series)
    expected = 100.0 * later_raw / base_raw
    assert repr(expected) in text
    assert repr(base_raw) in text
    assert text == indexed_text_summary("Account ownership", order, BASE, bv, series)


# --- purity: no mutation, no rich-component imports, reproducibility ---------------------


def test_indexing_module_does_not_import_streamlit_or_plotly() -> None:
    src = inspect.getsource(indexing_mod)
    assert "import streamlit" not in src
    assert "import plotly" not in src


def test_indexing_builders_do_not_mutate_inputs() -> None:
    # R04/E4 integration duty: real_pin_rows and export_fixture overlap on
    # account_ownership_pct BRA/CHN 2011 at the same default vintage with
    # different values - a same-identity conflict the shared selector now
    # rejects (impossible in the governed store, uq_observation_identity).
    # A newer export vintage resolves the overlap by max vintage; the
    # non-mutation assertions are unchanged.
    rows = (
        real_pin_rows()
        + internet_rows()
        + [r | {"vintage": "2026-01-26"} for r in export_fixture()]
    )
    order = ["BRA", "CHN", "DEU"]
    rows_before = copy.deepcopy(rows)
    order_before = order[:]
    eligible_common_bases(rows, order)
    base_values(rows, order, BASE)
    indexed_series(rows, order, BASE)
    indexed_chart_traces(rows, order, BASE)
    indexed_matrix_rows(rows, order, BASE)
    indexed_export_csv(rows, order, BASE, "account_ownership_pct")
    assert rows == rows_before
    assert order == order_before


def test_indexing_outputs_reproducible() -> None:
    rows = real_pin_rows()
    order = ["BRA", "CHN", "DEU"]
    assert eligible_common_bases(rows, order) == eligible_common_bases(rows, order)
    assert base_values(rows, order, BASE) == base_values(rows, order, BASE)
    assert indexed_series(rows, order, BASE) == indexed_series(rows, order, BASE)
    assert indexed_chart_traces(rows, order, BASE) == indexed_chart_traces(
        rows, order, BASE
    )
    assert indexed_matrix_rows(rows, order, BASE) == indexed_matrix_rows(
        rows, order, BASE
    )
    assert indexed_export_csv(rows, order, BASE, "account_ownership_pct") == (
        indexed_export_csv(rows, order, BASE, "account_ownership_pct")
    )


def test_indexing_outputs_input_order_independent() -> None:
    rows = real_pin_rows()
    order = ["BRA", "CHN", "DEU"]
    scrambled = list(reversed(rows))
    assert indexed_series(scrambled, order, BASE) == indexed_series(rows, order, BASE)
    assert indexed_chart_traces(scrambled, order, BASE) == indexed_chart_traces(
        rows, order, BASE
    )
    assert indexed_matrix_rows(scrambled, order, BASE) == indexed_matrix_rows(
        rows, order, BASE
    )
    assert indexed_export_csv(scrambled, order, BASE, "account_ownership_pct") == (
        indexed_export_csv(rows, order, BASE, "account_ownership_pct")
    )
