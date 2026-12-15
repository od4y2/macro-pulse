"""U05 comparison-controls tests: pure helpers + text (Contract 6, B).

All inputs are ISOLATED SYNTHETIC fixtures (evidence_label="synthetic",
never presented as observed). Every expectation is independently
calculated from the fixture's shape (data skill), never read back from
the code under test. Shapes mirror the pinned real-data facts
(evidence/U05/design-notes.md): the Findex survey grid (66 annual periods
1960-2025, five survey waves, MEX 2022 instead of 2021) and a USA-only
monthly policy-rate series with a zero-row country.

Layers covered:
- covered_countries / comparison_presets (ordering, availability, the
  US–China en-dash label, at-most-three default);
- common_observed_periods / latest_common_period (one / three / ten
  economies, missing country, unequal final dates, no shared period,
  empty input, empty country_order);
- latest_observed_by_country (max period, max-vintage tie-break, None for
  no observed row);
- common_period_bars / latest_available_bars (entry shape, exclusion of
  not-observed countries, raw values, date disclosure);
- heatmap_matrix vs comparison_matrix: cell-by-cell identity for
  observed / source_no_data / no_record, None never 0, a real 0.0 observed;
- text helpers: exact pinned constants, recovery content, full precision,
  date disclosure, counts-only heatmap summary;
- purity: no input mutation, no streamlit/plotly import.
"""

from __future__ import annotations

import copy
import inspect

import pytest

import macropulse.views.assembly as assembly_mod
import macropulse.views.labels as labels_mod
import macropulse.views.summary as summary_mod
from macropulse.views.assembly import (
    _fmt_value,
    common_observed_periods,
    common_period_bars,
    comparison_matrix,
    comparison_presets,
    covered_countries,
    heatmap_matrix,
    latest_available_bars,
    latest_common_period,
    latest_observed_by_country,
)
from macropulse.views.labels import (
    HEATMAP_ENCODING_NOTE,
    LATEST_AVAILABLE_NOTE,
    common_period_caption,
    empty_selection_message,
    mixed_units_message,
)
from macropulse.views.summary import (
    bar_text_summary,
    empty_comparison_message,
    heatmap_text_summary,
    no_common_period_message,
)

# Registration order (alphabetical), mirroring the served /countries panel.
PANEL = ["BRA", "CHN", "DEU", "GBR", "IND", "JPN", "KOR", "MEX", "USA", "ZAF"]
SURVEY_YEARS = (2011, 2014, 2017, 2021, 2024)
MEX_YEARS = (2011, 2014, 2017, 2022, 2024)  # MEX wave: 2022 instead of 2021
GRID_START, GRID_END = 1960, 2025
N_PERIODS = GRID_END - GRID_START + 1  # 66, independently calculated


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


def survey_rows(country: str, years: tuple[int, ...] = SURVEY_YEARS) -> list[dict]:
    """66 annual rows 1960-2025; values only in the survey years.

    Value per observed year: 60.0 + (year - 2011) + panel index - distinct
    per country so a swapped cell cannot pass unnoticed. Every other year
    is a source-confirmed NULL gap (61 gaps per country).
    """
    rows = []
    for year in range(GRID_START, GRID_END + 1):
        if year in years:
            rows.append(
                obs(
                    country_iso3=country,
                    period=f"{year}-01-01",
                    value=60.0 + (year - 2011) + PANEL.index(country),
                )
            )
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


def dense_rows(country: str, start: int = 2015, end: int = 2024) -> list[dict]:
    """Dense observed annual rows; value = (year-2000) + (index+1)/7.

    The /7 term is a repeating decimal - full precision must survive
    every builder and text helper (no rounding anywhere).
    """
    return [
        obs(
            indicator_id="gdp_real_growth",
            country_iso3=country,
            period=f"{y}-01-01",
            value=(y - 2000) + (PANEL.index(country) + 1) / 7,
            unit="percent_per_year",
        )
        for y in range(start, end + 1)
    ]


def dense_value(country: str, year: int) -> float:
    """Independently calculated dense fixture value."""
    return (year - 2000) + (PANEL.index(country) + 1) / 7


def unequal_final_rows() -> list[dict]:
    """USA ends 2024, BRA ends 2023, CHN ends 2022 (unequal final dates)."""
    return (
        dense_rows("USA", 2015, 2024)
        + dense_rows("BRA", 2015, 2023)
        + dense_rows("CHN", 2015, 2022)
    )


def mixed_state_rows() -> list[dict]:
    """All three cell states + a real 0.0 + a negative value + an
    out-of-order country (ZAF) that extends the served grid to 2014."""
    return [
        obs(country_iso3="USA", period="2011-01-01", value=60.0),
        obs(
            country_iso3="USA",
            period="2012-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
        obs(country_iso3="BRA", period="2013-01-01", value=55.5),
        obs(country_iso3="ZAF", period="2014-01-01", value=0.0),
        obs(country_iso3="USA", period="2014-01-01", value=-1.25),
    ]


def policy_rows() -> list[dict]:
    """USA-only monthly policy-rate rows (synthetic mirror of real shape)."""
    return [
        obs(
            indicator_id="policy_rate",
            country_iso3="USA",
            period=f"2026-{m:02d}-01",
            value=v,
            unit="percent_per_annum",
            frequency="monthly",
        )
        for m, v in ((6, 4.25), (7, 4.0), (8, 3.75))
    ]


# --- covered_countries -----------------------------------------------------------


def test_covered_one_economy() -> None:
    assert covered_countries(survey_rows("USA"), ["USA"]) == ["USA"]
    assert covered_countries(survey_rows("USA"), PANEL) == ["USA"]


def test_covered_three_economies_order_from_country_order() -> None:
    rows = survey_rows("DEU") + survey_rows("BRA") + survey_rows("CHN")
    assert covered_countries(rows, ["BRA", "CHN", "DEU"]) == ["BRA", "CHN", "DEU"]
    # Order comes from country_order - not data order, not alphabetical.
    assert covered_countries(rows, ["DEU", "BRA", "CHN"]) == ["DEU", "BRA", "CHN"]


def test_covered_ten_economies_registration_order() -> None:
    rows = [r for c in reversed(PANEL) for r in dense_rows(c)]
    assert covered_countries(rows, PANEL) == PANEL


def test_covered_excludes_null_only_and_rowless_countries() -> None:
    rows = survey_rows("USA") + [
        obs(
            country_iso3="BRA",
            period=f"{y}-01-01",
            value=None,
            missing_reason="wb_missing_value",
        )
        for y in range(2011, 2025)
    ]
    # CHN has zero rows; BRA has only NULL rows; neither is covered.
    assert covered_countries(rows, ["BRA", "CHN", "USA"]) == ["USA"]


def test_covered_ignores_countries_outside_order() -> None:
    rows = survey_rows("USA") + survey_rows("BRA")
    assert covered_countries(rows, ["USA"]) == ["USA"]


def test_covered_evidence_label_not_filtered() -> None:
    # Coverage is about values, not provenance: a non-"real" evidence
    # label with a value still counts (fixtures are synthetic throughout).
    rows = [obs(country_iso3="USA", evidence_label="cached", value=1.0)]
    assert covered_countries(rows, ["USA"]) == ["USA"]


def test_covered_empty_input_and_empty_order() -> None:
    assert covered_countries([], PANEL) == []
    assert covered_countries(survey_rows("USA"), []) == []


# --- comparison_presets ----------------------------------------------------------


def test_presets_full_availability_order_labels_and_membership() -> None:
    covered = PANEL[:]
    presets = comparison_presets(covered, PANEL)
    assert [p["key"] for p in presets] == ["default", "us-chn", "all-covered"]
    assert [p["label"] for p in presets] == [
        "Default (3 covered)",
        "US–China",  # EN DASH U+2013, pinned by the contract
        "All covered",
    ]
    assert presets[0]["countries"] == ["BRA", "CHN", "DEU"]  # first 3 covered
    # USA first even though CHN registers before USA in the panel.
    assert presets[1]["countries"] == ["USA", "CHN"]
    assert presets[2]["countries"] == PANEL
    assert all(set(p) == {"key", "label", "countries", "help"} for p in presets)


def test_presets_us_chn_absent_when_chn_or_usa_unregistered() -> None:
    covered = ["BRA", "DEU", "USA"]
    no_chn = [c for c in PANEL if c != "CHN"]
    no_usa = [c for c in PANEL if c != "USA"]
    assert [p["key"] for p in comparison_presets(covered, no_chn)] == [
        "default",
        "all-covered",
    ]
    assert [p["key"] for p in comparison_presets(covered, no_usa)] == [
        "default",
        "all-covered",
    ]


def test_presets_us_chn_available_without_coverage() -> None:
    # "Where available" = registered; USA/CHN need not be covered.
    presets = comparison_presets(["BRA"], PANEL)
    us_chn = next(p for p in presets if p["key"] == "us-chn")
    assert us_chn["countries"] == ["USA", "CHN"]


def test_presets_empty_covered() -> None:
    assert [p["key"] for p in comparison_presets([], PANEL)] == ["us-chn"]
    assert comparison_presets([], ["BRA", "DEU"]) == []
    assert comparison_presets([], []) == []


def test_presets_default_at_most_three() -> None:
    for covered in (["USA"], ["USA", "BRA"], PANEL):
        presets = comparison_presets(covered, PANEL)
        default = next(p for p in presets if p["key"] == "default")
        assert default["countries"] == covered[:3]
        assert len(default["countries"]) <= 3
        assert default["label"] == "Default (3 covered)"


def test_presets_help_documents_membership_one_sentence() -> None:
    presets = comparison_presets(PANEL, PANEL)
    for p in presets:
        assert p["help"].endswith(".")
        assert "\n" not in p["help"]
        for country in p["countries"]:
            assert country in p["help"]


def test_presets_countries_are_fresh_lists_and_inputs_unchanged() -> None:
    covered = PANEL[:]
    registered = PANEL[:]
    presets = comparison_presets(covered, registered)
    for p in presets:
        assert p["countries"] is not covered
    presets[2]["countries"].append("XXX")
    presets[0]["countries"].clear()
    assert covered == PANEL  # no aliasing into the caller's list
    assert registered == PANEL


# --- common_observed_periods / latest_common_period -------------------------------


def test_common_periods_one_economy_survey_waves() -> None:
    rows = survey_rows("USA")
    expected = [f"{y}-01-01" for y in SURVEY_YEARS]
    assert common_observed_periods(rows, ["USA"]) == expected
    assert latest_common_period(rows, ["USA"]) == "2024-01-01"


def test_common_periods_three_economies_survey() -> None:
    rows = survey_rows("BRA") + survey_rows("CHN") + survey_rows("DEU")
    order = ["BRA", "CHN", "DEU"]
    assert common_observed_periods(rows, order) == [
        "2011-01-01",
        "2014-01-01",
        "2017-01-01",
        "2021-01-01",
        "2024-01-01",
    ]
    assert latest_common_period(rows, order) == "2024-01-01"


def test_common_periods_ten_economies_mex_wave_drops_2021_and_2022() -> None:
    # 9 standard panels + MEX (2022 instead of 2021): 2021 is not observed
    # for MEX, 2022 is not observed for the other nine -> neither is common.
    rows = [r for c in PANEL if c != "MEX" for r in survey_rows(c)]
    rows += survey_rows("MEX", MEX_YEARS)
    assert common_observed_periods(rows, PANEL) == [
        "2011-01-01",
        "2014-01-01",
        "2017-01-01",
        "2024-01-01",
    ]
    assert latest_common_period(rows, PANEL) == "2024-01-01"


def test_common_periods_ten_economies_dense() -> None:
    rows = [r for c in PANEL for r in dense_rows(c)]
    expected = [f"{y}-01-01" for y in range(2015, 2025)]
    assert common_observed_periods(rows, PANEL) == expected
    assert latest_common_period(rows, PANEL) == "2024-01-01"


def test_common_periods_unequal_final_dates() -> None:
    # USA ends 2024, BRA 2023, CHN 2022 -> common window ends 2022.
    rows = unequal_final_rows()
    order = ["USA", "BRA", "CHN"]
    assert common_observed_periods(rows, order) == [
        f"{y}-01-01" for y in range(2015, 2023)
    ]
    assert latest_common_period(rows, order) == "2022-01-01"


def test_common_periods_missing_country_zero_rows_is_empty() -> None:
    # A selected country with zero rows makes the result empty - honest,
    # never silently dropped (the real policy_rate + BRA case).
    rows = policy_rows()
    assert common_observed_periods(rows, ["USA", "BRA"]) == []
    assert latest_common_period(rows, ["USA", "BRA"]) is None


def test_common_periods_null_only_country_is_empty() -> None:
    rows = survey_rows("USA") + [
        obs(
            country_iso3="BRA",
            period="2024-01-01",
            value=None,
            missing_reason="wb_missing_value",
        )
    ]
    assert common_observed_periods(rows, ["USA", "BRA"]) == []
    assert latest_common_period(rows, ["USA", "BRA"]) is None


def test_common_periods_no_shared_period() -> None:
    rows = [
        obs(country_iso3="USA", period="2020-01-01", value=1.0),
        obs(country_iso3="BRA", period="2021-01-01", value=2.0),
    ]
    assert common_observed_periods(rows, ["USA", "BRA"]) == []
    assert latest_common_period(rows, ["USA", "BRA"]) is None


def test_common_periods_empty_input_and_empty_order() -> None:
    assert common_observed_periods([], ["USA"]) == []
    assert latest_common_period([], ["USA"]) is None
    assert common_observed_periods(survey_rows("USA"), []) == []
    assert latest_common_period(survey_rows("USA"), []) is None


def test_common_periods_sorted_and_input_order_independent() -> None:
    rows = survey_rows("BRA") + survey_rows("CHN") + survey_rows("DEU")
    expected = common_observed_periods(rows, ["BRA", "CHN", "DEU"])
    assert expected == sorted(expected)
    scrambled = list(reversed(rows))
    assert common_observed_periods(scrambled, ["BRA", "CHN", "DEU"]) == expected
    assert latest_common_period(scrambled, ["BRA", "CHN", "DEU"]) == "2024-01-01"


def test_common_periods_ignores_countries_outside_order() -> None:
    rows = survey_rows("USA") + survey_rows("BRA", MEX_YEARS)
    # BRA (outside the order) must not constrain USA's own observed periods.
    assert common_observed_periods(rows, ["USA"]) == [
        f"{y}-01-01" for y in SURVEY_YEARS
    ]


# --- latest_observed_by_country ---------------------------------------------------


def test_latest_by_country_unequal_final_dates_returns_served_rows() -> None:
    rows = unequal_final_rows()
    latest = latest_observed_by_country(rows, ["USA", "BRA", "CHN"])
    assert set(latest) == {"USA", "BRA", "CHN"}
    for country, year in (("USA", 2024), ("BRA", 2023), ("CHN", 2022)):
        row = latest[country]
        assert row is not None
        assert row["period"] == f"{year}-01-01"
        assert row["value"] == dense_value(country, year)
        # The served record itself travels untouched (full provenance).
        assert row == next(
            o
            for o in rows
            if o["country_iso3"] == country and o["period"] == f"{year}-01-01"
        )


def test_latest_by_country_missing_and_null_only_countries_are_none() -> None:
    rows = policy_rows() + [
        obs(
            country_iso3="CHN",
            period="2026-08-01",
            value=None,
            missing_reason="wb_missing_value",
        )
    ]
    latest = latest_observed_by_country(rows, ["USA", "BRA", "CHN"])
    assert latest["USA"]["period"] == "2026-08-01"
    assert latest["BRA"] is None  # zero rows
    assert latest["CHN"] is None  # rows exist but none observed


def test_latest_tie_break_max_vintage() -> None:
    older = obs(period="2024-01-01", value=1.0, vintage="2026-01-25")
    newer = obs(period="2024-01-01", value=2.0, vintage="2026-02-25")
    for rows in ([older, newer], [newer, older]):
        latest = latest_observed_by_country(rows, ["USA"])
        assert latest["USA"] == newer
        assert latest["USA"]["value"] == 2.0


def test_latest_max_period_beats_newer_vintage_on_older_period() -> None:
    older_period_new_vintage = obs(period="2023-01-01", value=9.0, vintage="2026-03-01")
    latest_period = obs(period="2024-01-01", value=1.0, vintage="2026-01-25")
    rows = [older_period_new_vintage, latest_period]
    assert latest_observed_by_country(rows, ["USA"])["USA"] == latest_period


def test_latest_by_country_empty_input_and_empty_order() -> None:
    assert latest_observed_by_country([], ["USA"]) == {"USA": None}
    assert latest_observed_by_country(survey_rows("USA"), []) == {}


def test_latest_by_country_ignores_countries_outside_order() -> None:
    rows = survey_rows("USA") + survey_rows("BRA")
    assert set(latest_observed_by_country(rows, ["USA"])) == {"USA"}


# --- common_period_bars / latest_available_bars ------------------------------------

BAR_KEYS = {
    "country",
    "period",
    "value",
    "unit",
    "vintage",
    "evidence_label",
    "quality_grade",
}


def test_common_bars_one_three_ten_economies() -> None:
    for order in (["USA"], ["BRA", "CHN", "DEU"], PANEL):
        rows = [r for c in order for r in dense_rows(c)]
        entries = common_period_bars(rows, order, "2024-01-01")
        assert [e["country"] for e in entries] == order
        assert all(set(e) == BAR_KEYS for e in entries)
        assert all(e["period"] == "2024-01-01" for e in entries)
        for e in entries:
            assert e["value"] == dense_value(e["country"], 2024)
            assert e["value"] is not None


def test_common_bars_exclude_countries_not_observed_at_period() -> None:
    # At 2021: MEX has a NULL row (its wave is 2022), ZAF has no row at all.
    rows = (
        survey_rows("BRA")
        + survey_rows("CHN")
        + survey_rows("DEU")
        + survey_rows("MEX", MEX_YEARS)
    )
    order = ["BRA", "CHN", "DEU", "MEX", "ZAF"]
    entries = common_period_bars(rows, order, "2021-01-01")
    assert [e["country"] for e in entries] == ["BRA", "CHN", "DEU"]
    assert all(e["value"] is not None for e in entries)  # never zero-filled


def test_common_bars_period_with_no_observed_anywhere() -> None:
    rows = survey_rows("USA") + survey_rows("BRA")
    assert common_period_bars(rows, ["USA", "BRA"], "1960-01-01") == []


def test_common_bars_empty_order_and_empty_input() -> None:
    assert common_period_bars(survey_rows("USA"), [], "2024-01-01") == []
    assert common_period_bars([], ["USA"], "2024-01-01") == []


def test_common_bars_entry_shape_and_provenance_exact() -> None:
    row = dense_rows("BRA", 2024, 2024)[0]
    entries = common_period_bars([row], ["BRA"], "2024-01-01")
    assert entries == [
        {
            "country": "BRA",
            "period": "2024-01-01",
            "value": dense_value("BRA", 2024),
            "unit": "percent_per_year",
            "vintage": "2026-01-25",
            "evidence_label": "synthetic",
            "quality_grade": "ungraded",
        }
    ]


def test_common_bars_duplicate_rows_max_vintage_wins() -> None:
    older = obs(period="2024-01-01", value=1.0, vintage="2026-01-25")
    newer = obs(period="2024-01-01", value=2.0, vintage="2026-02-25")
    for rows in ([older, newer], [newer, older]):
        entries = common_period_bars(rows, ["USA"], "2024-01-01")
        assert len(entries) == 1
        assert entries[0]["value"] == 2.0
        assert entries[0]["vintage"] == "2026-02-25"


def test_common_bars_order_independent_of_input_order() -> None:
    rows = dense_rows("DEU") + dense_rows("BRA") + dense_rows("CHN")
    order = ["BRA", "CHN", "DEU"]
    entries = common_period_bars(list(reversed(rows)), order, "2024-01-01")
    assert [e["country"] for e in entries] == order


def test_latest_bars_unequal_dates_disclosed_per_country() -> None:
    entries = latest_available_bars(unequal_final_rows(), ["USA", "BRA", "CHN"])
    assert [e["country"] for e in entries] == ["USA", "BRA", "CHN"]
    assert [e["period"] for e in entries] == [
        "2024-01-01",
        "2023-01-01",
        "2022-01-01",
    ]
    for e in entries:
        year = int(e["period"][:4])
        assert e["value"] == dense_value(e["country"], year)


def test_latest_bars_skip_countries_without_observed_value() -> None:
    rows = policy_rows() + [
        obs(
            country_iso3="CHN",
            period="2026-08-01",
            value=None,
            missing_reason="wb_missing_value",
        )
    ]
    entries = latest_available_bars(rows, ["BRA", "USA", "CHN"])
    assert [e["country"] for e in entries] == ["USA"]  # order kept, None skipped
    assert entries[0]["period"] == "2026-08-01"
    assert entries[0]["value"] == 3.75


def test_latest_bars_empty_input_and_empty_order() -> None:
    assert latest_available_bars([], ["USA"]) == []
    assert latest_available_bars(policy_rows(), []) == []


def test_bars_never_round_values() -> None:
    value = dense_value("USA", 2024)  # 24 + 9/7, a repeating decimal
    entries = latest_available_bars(dense_rows("USA"), ["USA"])
    assert entries[0]["value"] == value
    assert repr(value) in repr(entries[0]["value"])
    assert entries[0]["value"] != round(value, 2)


# --- heatmap_matrix ----------------------------------------------------------------


def test_heatmap_survey_three_countries_shape_and_states() -> None:
    rows = survey_rows("BRA") + survey_rows("CHN") + survey_rows("DEU")
    order = ["BRA", "CHN", "DEU"]
    m = heatmap_matrix(rows, order)
    assert m["periods"] == [f"{y}-01-01" for y in range(GRID_START, GRID_END + 1)]
    assert m["countries"] == order
    assert len(m["z"]) == 3 and all(len(row) == N_PERIODS for row in m["z"])
    observed = sum(1 for row in m["z"] for v in row if v is not None)
    assert observed == 3 * len(SURVEY_YEARS) == 15
    states = [c["state"] for row in m["cells"] for c in row]
    assert states.count("observed") == 15
    assert states.count("source_no_data") == 3 * 61 == 183
    assert states.count("no_record") == 0  # every grid cell has a row
    assert m["unit"] == "percent_of_adults"
    # Raw values at the survey positions, None elsewhere (never 0).
    for j, country in enumerate(order):
        for i, period in enumerate(m["periods"]):
            year = int(period[:4])
            if year in SURVEY_YEARS:
                assert m["z"][j][i] == 60.0 + (year - 2011) + PANEL.index(country)
            else:
                assert m["z"][j][i] is None


def test_heatmap_states_observed_source_no_data_no_record_exact() -> None:
    m = heatmap_matrix(mixed_state_rows(), ["USA", "BRA", "CHN"])
    assert m["periods"] == ["2011-01-01", "2012-01-01", "2013-01-01", "2014-01-01"]
    assert m["z"] == [
        [60.0, None, None, -1.25],  # USA
        [None, None, 55.5, None],  # BRA
        [None, None, None, None],  # CHN: zero rows, row kept
    ]
    usa_2012 = m["cells"][0][1]
    assert usa_2012 == {
        "state": "source_no_data",
        "value": None,
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": "wb_missing_value",
    }
    no_record = {
        "state": "no_record",
        "value": None,
        "vintage": None,
        "evidence_label": None,
        "quality_grade": None,
        "missing_reason": None,
    }
    assert m["cells"][0][2] == no_record  # USA 2013: no row
    assert m["cells"][2] == [no_record] * 4  # CHN: no rows at all
    assert m["cells"][1][2]["state"] == "observed"
    assert m["cells"][1][2]["value"] == 55.5
    # A real 0.0 (ZAF, out of order) extends the grid; USA 2014 is observed.
    assert m["cells"][0][3]["state"] == "observed"
    assert m["cells"][0][3]["value"] == -1.25


def test_heatmap_zero_is_observed_not_missing() -> None:
    rows = [
        obs(country_iso3="USA", period="2020-01-01", value=0.0),
        obs(
            country_iso3="BRA",
            period="2020-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
    ]
    m = heatmap_matrix(rows, ["USA", "BRA"])
    assert m["z"][0][0] == 0.0
    assert m["z"][0][0] is not None
    assert m["cells"][0][0]["state"] == "observed"
    assert m["z"][1][0] is None
    assert m["cells"][1][0]["state"] == "source_no_data"


def test_heatmap_rowless_country_keeps_blank_row() -> None:
    m = heatmap_matrix(policy_rows(), ["USA", "BRA"])
    assert m["countries"] == ["USA", "BRA"]
    assert len(m["z"][1]) == 3
    assert all(v is None for v in m["z"][1])
    assert all(c["state"] == "no_record" for c in m["cells"][1])


def test_heatmap_empty_input() -> None:
    m = heatmap_matrix([], ["USA", "BRA"])
    assert m == {
        "periods": [],
        "countries": ["USA", "BRA"],
        "z": [[], []],
        "cells": [[], []],
        "unit": None,
    }
    assert heatmap_matrix([], [])["countries"] == []
    assert heatmap_matrix([], [])["z"] == []


def test_heatmap_empty_country_order_with_rows() -> None:
    m = heatmap_matrix(mixed_state_rows(), [])
    assert m["countries"] == []
    assert m["z"] == [] and m["cells"] == []
    # The served grid and unit still describe the data passed in.
    assert m["periods"] == ["2011-01-01", "2012-01-01", "2013-01-01", "2014-01-01"]
    assert m["unit"] == "percent_of_adults"


def test_heatmap_unit_single_mixed_empty() -> None:
    assert heatmap_matrix(policy_rows(), ["USA"])["unit"] == "percent_per_annum"
    mixed = policy_rows() + [obs(country_iso3="BRA", period="2026-08-01")]
    assert heatmap_matrix(mixed, ["USA", "BRA"])["unit"] is None
    assert heatmap_matrix([], ["USA"])["unit"] is None


def test_heatmap_periods_include_null_only_rows() -> None:
    rows = [
        obs(period=f"{y}-01-01", value=None, missing_reason="wb_missing_value")
        for y in range(GRID_START, GRID_END + 1)
    ]
    m = heatmap_matrix(rows, ["USA"])
    assert len(m["periods"]) == N_PERIODS  # NULL rows still define the grid
    assert all(v is None for v in m["z"][0])
    assert all(c["state"] == "source_no_data" for c in m["cells"][0])


# --- REQUIRED: heatmap vs comparison_matrix cell-by-cell identity ------------------


@pytest.mark.parametrize(
    ("rows", "order"),
    [
        pytest.param(
            survey_rows("BRA") + survey_rows("CHN") + survey_rows("DEU"),
            ["BRA", "CHN", "DEU"],
            id="survey-three",
        ),
        pytest.param(mixed_state_rows(), ["USA", "BRA", "CHN"], id="mixed-states"),
        pytest.param([r for c in PANEL for r in dense_rows(c)], PANEL, id="dense-ten"),
        pytest.param(
            [
                obs(period=f"{y}-01-01", value=None, missing_reason="wb_missing_value")
                for y in range(GRID_START, GRID_END + 1)
            ],
            ["USA"],
            id="all-missing",
        ),
        pytest.param(
            [
                obs(country_iso3="USA", period="2020-01-01", value=0.0),
                obs(
                    country_iso3="BRA",
                    period="2020-01-01",
                    value=None,
                    missing_reason="wb_missing_value",
                ),
            ],
            ["USA", "BRA"],
            id="zero-vs-missing",
        ),
        pytest.param(
            [
                obs(period="2020-01-01", value=1.0, vintage="2026-01-25"),
                obs(period="2020-01-01", value=2.0, vintage="2026-02-25"),
            ],
            ["USA"],
            id="duplicate-last-wins",
        ),
        pytest.param([], ["USA", "BRA"], id="empty"),
        pytest.param(mixed_state_rows(), [], id="empty-order"),
    ],
)
def test_heatmap_cell_identity_with_comparison_matrix(rows, order) -> None:
    matrix = heatmap_matrix(rows, order)
    table = comparison_matrix(rows, order)
    assert matrix["periods"] == [r["period"] for r in table]
    assert matrix["countries"] == list(order)
    for j, country in enumerate(order):
        assert len(matrix["z"][j]) == len(table)
        assert len(matrix["cells"][j]) == len(table)
        for i, row in enumerate(table):
            cell = row[country]
            z = matrix["z"][j][i]
            state_cell = matrix["cells"][j][i]
            # Independently derive the served record (last wins on duplicates,
            # the same rule comparison_matrix uses).
            matches = [
                o
                for o in rows
                if o["period"] == row["period"] and o["country_iso3"] == country
            ]
            served = matches[-1] if matches else None
            assert state_cell["value"] == z
            if z is None:
                assert cell == "missing" or cell.startswith("missing (")
                if served is None:
                    assert cell == "missing"
                    assert state_cell["state"] == "no_record"
                    assert state_cell["vintage"] is None
                    assert state_cell["evidence_label"] is None
                    assert state_cell["quality_grade"] is None
                    assert state_cell["missing_reason"] is None
                else:
                    assert served["value"] is None
                    assert state_cell["state"] == "source_no_data"
                    reason = served["missing_reason"] or "no reason recorded"
                    assert cell == f"missing ({reason})"
                    assert state_cell["missing_reason"] == served["missing_reason"]
                    assert state_cell["vintage"] == served["vintage"]
                    assert state_cell["evidence_label"] == served["evidence_label"]
                    assert state_cell["quality_grade"] == served["quality_grade"]
            else:
                assert served is not None and served["value"] is not None
                assert state_cell["state"] == "observed"
                assert z == served["value"]  # raw, never rounded
                assert cell == _fmt_value(z, served["missing_reason"])
                assert cell == repr(z)


# --- text: exact pinned constants ---------------------------------------------------


def test_latest_available_note_exact() -> None:
    assert LATEST_AVAILABLE_NOTE == (
        "Latest-available mode: each bar is that country's own latest observed "
        "period - the dates differ across countries and are shown on every bar. "
        "This is not a common-period comparison."
    )


def test_heatmap_encoding_note_exact() -> None:
    assert HEATMAP_ENCODING_NOTE == (
        "Rows are countries, columns are every served period. Colored cells are "
        "observed values (hover for value and provenance); blank cells are "
        "missing - never zero."
    )


def test_common_period_caption_exact() -> None:
    assert common_period_caption("2024-01-01") == (
        "Common period: 2024-01-01 - the latest period observed for every "
        "selected country. No dates are mixed."
    )


def test_empty_selection_message_recovery() -> None:
    msg = empty_selection_message()
    assert "Select at least one country" in msg
    assert "Default (3 covered)" in msg
    assert "US–China" in msg  # en dash, the exact preset label
    assert "All covered" in msg
    assert "manually" in msg


def test_mixed_units_message_names_units_and_refuses_shared_scale() -> None:
    msg = mixed_units_message({"percent_of_adults", "percent_per_year"})
    assert "% of adults" in msg
    assert "% per year" in msg
    assert "mislead" in msg
    assert "only the tables are shown" in msg
    # Deterministic regardless of input order.
    assert msg == mixed_units_message(["percent_per_year", "percent_of_adults"])


# --- text: bar summaries -------------------------------------------------------------


def test_bar_text_summary_common_full_precision_and_provenance() -> None:
    order = ["BRA", "CHN", "DEU"]
    rows = [r for c in order for r in dense_rows(c)]
    entries = common_period_bars(rows, order, "2024-01-01")
    meta = {"name": "Real GDP growth", "period": "2024-01-01"}
    text = bar_text_summary(entries, "common", meta)
    lines = text.split("\n")
    assert len(lines) == 1 + 3  # header + one line per country
    assert "Real GDP growth" in lines[0]
    assert "common period 2024-01-01" in lines[0]
    for line, country in zip(lines[1:], order, strict=True):
        value = dense_value(country, 2024)
        assert line == (
            f"- **{country}** (% per year): {value!r} — period 2024-01-01, "
            f"vintage 2026-01-25, evidence synthetic, quality ◌ ungraded"
        )
    assert repr(dense_value("BRA", 2024)) in text  # full precision, no rounding


def test_bar_text_summary_latest_discloses_each_countrys_date() -> None:
    order = ["USA", "BRA", "CHN"]
    entries = latest_available_bars(unequal_final_rows(), order)
    text = bar_text_summary(entries, "latest", {"name": "Real GDP growth"})
    assert "latest available" in text
    assert "dates differ" in text
    for country, period in zip(
        order, ["2024-01-01", "2023-01-01", "2022-01-01"], strict=True
    ):
        line = next(ln for ln in text.split("\n") if f"**{country}**" in ln)
        assert period in line  # each bar's OWN date is disclosed
        assert repr(dense_value(country, int(period[:4]))) in line


def test_bar_text_summary_common_period_falls_back_to_entries() -> None:
    entries = common_period_bars(dense_rows("USA"), ["USA"], "2024-01-01")
    text = bar_text_summary(entries, "common", {})
    assert "common period 2024-01-01" in text
    assert "Comparison" in text  # honest fallback name, never a guess


def test_bar_text_summary_empty_entries_is_explicit() -> None:
    text = bar_text_summary([], "common", {"name": "Real GDP growth"})
    assert text
    assert "no observed value" in text
    assert "never zero" in text


def test_bar_text_summary_invalid_mode_raises() -> None:
    entries = common_period_bars(dense_rows("USA"), ["USA"], "2024-01-01")
    with pytest.raises(ValueError, match="unknown bar mode"):
        bar_text_summary(entries, "indexed", {})


# --- text: heatmap summary (counts only) ----------------------------------------------


def test_heatmap_text_summary_counts_independently_calculated() -> None:
    m = heatmap_matrix(mixed_state_rows(), ["USA", "BRA", "CHN"])
    # 3 countries x 4 periods = 12 cells; observed: USA 2011, USA 2014,
    # BRA 2013 = 3; missing = 9.
    text = heatmap_text_summary(m)
    assert "3 countries" in text
    assert "4 periods" in text
    assert "3 observed cells" in text
    assert "9 missing cells" in text
    assert "never zero" in text
    assert "table" not in text.lower()  # Overview reuses it: no table reference


def test_heatmap_text_summary_survey_three_counts() -> None:
    rows = survey_rows("BRA") + survey_rows("CHN") + survey_rows("DEU")
    m = heatmap_matrix(rows, ["BRA", "CHN", "DEU"])
    text = heatmap_text_summary(m)
    assert "3 countries" in text
    assert "66 periods" in text
    assert "15 observed cells" in text
    assert "183 missing cells" in text  # 3*66 - 15


def test_heatmap_text_summary_singular_zero_observed_and_empty() -> None:
    single = heatmap_matrix([obs(period="2020-01-01", value=0.0)], ["USA"])
    text = heatmap_text_summary(single)
    assert "1 country" in text and "1 period" in text
    assert "1 observed cell" in text  # a real 0.0 is observed
    assert "0 missing cells" in text
    empty = heatmap_text_summary(heatmap_matrix([], ["USA", "BRA", "CHN"]))
    assert "3 countries" in empty
    assert "0 periods" in empty
    assert "0 observed cells" in empty
    assert "0 missing cells" in empty


# --- text: empty-comparison recovery ---------------------------------------------------


def test_empty_comparison_message_names_countries_coverage_and_recovery() -> None:
    msg = empty_comparison_message(policy_rows(), ["BRA", "CHN"], "policy_rate")
    assert "BRA, CHN" in msg  # the selected countries without rows
    assert "policy_rate" in msg
    assert "USA" in msg  # coverage exists elsewhere, named honestly
    assert '"All covered"' in msg
    assert '"Default (3 covered)"' in msg
    assert "another indicator" in msg
    # Never infers a value: no served number leaks into the message.
    assert "3.75" not in msg and "4.25" not in msg


def test_empty_comparison_message_no_coverage_at_all() -> None:
    msg = empty_comparison_message([], ["BRA", "CHN"], "policy_rate")
    assert "No rows are served" in msg
    assert "another indicator" in msg
    assert "All covered" not in msg  # no preset can help: none is covered


def test_empty_comparison_message_rows_but_none_observed() -> None:
    rows = [
        obs(indicator_id="policy_rate", value=None, missing_reason="wb_missing_value")
    ]
    msg = empty_comparison_message(rows, ["BRA"], "policy_rate")
    assert "NONE has an observed value" in msg
    assert "another indicator" in msg


# --- text: no-common-period recovery -----------------------------------------------------


def test_no_common_period_message_names_last_observed_and_recovery() -> None:
    msg = no_common_period_message(policy_rows(), ["USA", "BRA"])
    assert "No common period" in msg
    assert "ALL selected" in msg
    assert "**USA**: last observed period 2026-08-01" in msg
    assert "**BRA**: no observed value" in msg
    assert "Line" in msg
    assert "Country-by-time heatmap" in msg
    assert "deselect" in msg
    assert "another indicator" in msg
    assert "latest-available" in msg
    assert "disclosed" in msg


def test_no_common_period_message_disjoint_periods_names_both() -> None:
    rows = [
        obs(country_iso3="USA", period="2020-01-01", value=1.0),
        obs(country_iso3="BRA", period="2021-01-01", value=2.0),
    ]
    msg = no_common_period_message(rows, ["USA", "BRA"])
    assert "2020-01-01" in msg
    assert "2021-01-01" in msg
    assert "no period is observed for ALL" in msg


def test_no_common_period_message_empty_order_and_all_missing() -> None:
    msg = no_common_period_message(policy_rows(), [])
    assert "No common period" in msg
    assert "- **" not in msg  # no countries to name
    all_null = [obs(period="2024-01-01", value=None, missing_reason="wb_missing_value")]
    msg2 = no_common_period_message(all_null, ["USA"])
    assert "**USA**: no observed value" in msg2


# --- purity: no mutation, no rich-component imports --------------------------------------


def test_new_helpers_do_not_mutate_inputs() -> None:
    rows = mixed_state_rows() + survey_rows("MEX", MEX_YEARS)
    order = ["USA", "BRA", "CHN", "MEX"]
    rows_before = copy.deepcopy(rows)
    order_before = order[:]
    covered_countries(rows, order)
    comparison_presets(order, PANEL)
    common_observed_periods(rows, order)
    latest_common_period(rows, order)
    latest_observed_by_country(rows, order)
    common_period_bars(rows, order, "2014-01-01")
    latest_available_bars(rows, order)
    heatmap_matrix(rows, order)
    assert rows == rows_before
    assert order == order_before


def test_view_modules_do_not_import_streamlit_or_plotly() -> None:
    # Source-level (robust to other tests having imported them): the pure
    # helpers and text fallbacks must render without the JS bundles.
    for module in (assembly_mod, labels_mod, summary_mod):
        src = inspect.getsource(module)
        assert "import streamlit" not in src
        assert "import plotly" not in src
