"""U16 common-annual comparison basis tests (pure view-model).

All inputs are ISOLATED SYNTHETIC fixtures (evidence_label="synthetic",
never presented as observed). Expectations are independently calculated
from the fixture shapes (data skill), never read back from the code under
test: the ramp fixture serves month m the value m*step, so the annual
mean is step * (1+2+...+12) / 12 = step * 78 / 12 (step 0.5 -> 3.25;
step 0.25 -> 1.625), hand-computed before any code runs.

Layers covered (all pure, no DB/network/clock):
- ``complete_year_means``: the 12-complete-month rule (a NULL or absent
  month EXCLUDES the year - never partial-averaged, never zero-filled),
  max-vintage resolution per month (a newer NULL vintage supersedes an
  older observed value), full-precision means, served periods in calendar
  order, provenance carry/mixing rules;
- ``common_complete_years`` / ``latest_common_complete_year``: the
  every-economy intersection (an incomplete or row-less country empties
  it honestly);
- ``common_annual_bars``: the assembly bar-entry shape, selection order,
  year-label period, [] for a non-common year (no zero bar);
- ``annual_incompatible_coverage``: each incomplete year named with its
  missing months;
- ``no_common_annual_message`` / ``mixed_latest_dates_message``: the
  explicit recovery and mixed-date notices;
- module purity (no streamlit/plotly import) and input non-mutation.
"""

from __future__ import annotations

import copy
import inspect

import macropulse.views.annual_comparison as annual_comparison_mod
from macropulse.views.annual_comparison import (
    ANNUAL_MEAN_DEFINITION,
    MONTHS_PER_YEAR,
    annual_bar_text_summary,
    annual_coverage_note,
    annual_incompatible_coverage,
    common_annual_bars,
    common_complete_years,
    complete_year_means,
    latest_common_complete_year,
    mixed_latest_dates_message,
    no_common_annual_message,
)

VINTAGE = "2026-12-16"
UNIT = "percent_per_annum"
MEAN_KEYS = {
    "mean",
    "months",
    "year",
    "periods",
    "unit",
    "vintage",
    "evidence_label",
    "quality_grade",
}
BAR_KEYS = {
    "country",
    "period",
    "value",
    "unit",
    "vintage",
    "evidence_label",
    "quality_grade",
}


def obs(**overrides: object) -> dict:
    """One synthetic monthly observation shaped like ObservationOut."""
    base: dict[str, object] = {
        "indicator_id": "policy_rate_international",
        "country_iso3": "USA",
        "period": "2025-01-01",
        "value": 2.5,
        "unit": UNIT,
        "frequency": "monthly",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": {
            "system": "bis",
            "code": "SYNTHETIC",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": "2026-12-16T09:00:00Z",
        "retrieval_time": "2026-12-16T10:00:00Z",
        "vintage": VINTAGE,
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def month_rows(
    country: str, year: int, values: dict[int, float | None], **overrides: object
) -> list[dict]:
    """One served row per month in ``values`` ("YYYY-MM-01" periods).

    A None value is a served NULL row (missing_reason recorded); a month
    absent from the mapping has NO row at all - the two kinds of missing
    are both exercised.
    """
    rows = []
    for month, value in sorted(values.items()):
        rows.append(
            obs(
                country_iso3=country,
                period=f"{year}-{month:02d}-01",
                value=value,
                missing_reason=None if value is not None else "synthetic_missing_value",
                **overrides,
            )
        )
    return rows


def full_year(country: str, year: int, value: float, **overrides: object) -> list[dict]:
    """All 12 months of ``year`` observed at a constant value."""
    return month_rows(country, year, {m: value for m in range(1, 13)}, **overrides)


def ramp(country: str, year: int, step: float, **overrides: object) -> list[dict]:
    """Month m serves m*step; mean = step*78/12 (hand-computed per test)."""
    return month_rows(country, year, {m: m * step for m in range(1, 13)}, **overrides)


# --- purity + the disclosed definition -------------------------------------------


def test_module_is_pure() -> None:
    src = inspect.getsource(annual_comparison_mod)
    assert "import streamlit" not in src
    assert "import plotly" not in src


def test_months_per_year_and_definition_is_honest() -> None:
    assert MONTHS_PER_YEAR == 12
    assert (
        "arithmetic mean of the 12 observed month-end values" in ANNUAL_MEAN_DEFINITION
    )
    assert "all 12 months observed for every" in ANNUAL_MEAN_DEFINITION
    assert "never partial-averaged or zero-filled" in ANNUAL_MEAN_DEFINITION
    assert "never a single served observation" in ANNUAL_MEAN_DEFINITION


# --- complete_year_means: the 12-complete-month rule ------------------------------


def test_complete_year_hand_computed_mean_and_shape() -> None:
    # Month m serves m*0.5: sum = 0.5*(1+...+12) = 0.5*78 = 39.0;
    # mean = 39.0/12 = 3.25 (exact in binary - hand-computed).
    rows = ramp("USA", 2024, 0.5)
    means = complete_year_means(rows, ["USA"])
    assert set(means) == {"USA"}
    assert set(means["USA"]) == {2024}
    entry = means["USA"][2024]
    assert set(entry) == MEAN_KEYS
    assert entry["mean"] == 3.25
    assert entry["months"] == 12
    assert entry["year"] == 2024
    assert entry["periods"] == tuple(f"2024-{m:02d}-01" for m in range(1, 13))
    assert entry["unit"] == UNIT
    assert entry["vintage"] == VINTAGE
    assert entry["evidence_label"] == "synthetic"
    assert entry["quality_grade"] == "ungraded"


def test_complete_year_constant_real_shape_value() -> None:
    # The served 1954-07 USA shape: 0.25 every month -> mean exactly 0.25.
    entry = complete_year_means(full_year("USA", 1954, 0.25), ["USA"])["USA"][1954]
    assert entry["mean"] == 0.25
    assert entry["months"] == 12


def test_null_month_excludes_year_never_partial_mean() -> None:
    values = {m: 2.0 for m in range(1, 13)}
    values[7] = None  # July served NULL
    means = complete_year_means(month_rows("USA", 2024, values), ["USA"])
    assert means == {"USA": {}}  # excluded, NOT a mean of the other 11


def test_absent_month_excludes_year() -> None:
    rows = month_rows("USA", 2024, {m: 2.0 for m in range(1, 12)})  # no December
    assert complete_year_means(rows, ["USA"]) == {"USA": {}}


def test_all_null_year_excluded() -> None:
    rows = month_rows("USA", 2024, {m: None for m in range(1, 13)})
    assert complete_year_means(rows, ["USA"]) == {"USA": {}}


def test_max_vintage_wins_per_month() -> None:
    # 11 months at 2.0; March revised 1.0 (old) -> 4.0 (new).
    # Expected mean = (11*2.0 + 4.0)/12 = 26.0/12 (independent arithmetic).
    base = month_rows(
        "USA", 2024, {m: 2.0 for m in range(1, 13) if m != 3}, vintage="2026-01-15"
    )
    old = obs(period="2024-03-01", value=1.0, vintage="2026-01-15")
    new = obs(period="2024-03-01", value=4.0, vintage="2026-06-15")
    expected = (11 * 2.0 + 4.0) / 12
    for rows in (base + [old, new], base + [new, old]):
        entry = complete_year_means(rows, ["USA"])["USA"][2024]
        assert entry["mean"] == expected
        assert entry["vintage"] == "2026-06-15"  # max constituent vintage
        assert entry["periods"][2] == "2024-03-01"


def test_newer_null_vintage_supersedes_observed_month() -> None:
    # The current vintage reports March missing: the year is incomplete,
    # the superseded observed value is never kept.
    base = month_rows("USA", 2024, {m: 2.0 for m in range(1, 13) if m != 3})
    old = obs(period="2024-03-01", value=1.0, vintage="2026-01-15")
    new_null = obs(
        period="2024-03-01",
        value=None,
        missing_reason="synthetic_missing_value",
        vintage="2026-06-15",
    )
    rows = base + [old, new_null]
    assert complete_year_means(rows, ["USA"]) == {"USA": {}}
    assert annual_incompatible_coverage(rows, ["USA"]) == [
        {
            "country": "USA",
            "year": 2024,
            "observed_months": 11,
            "missing_months": (3,),
        }
    ]


def test_vintage_is_max_of_constituents() -> None:
    rows = []
    for m in range(1, 13):
        rows += month_rows("USA", 2024, {m: 2.0}, vintage=f"2026-{m:02d}-15")
    entry = complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["vintage"] == "2026-12-15"
    assert entry["mean"] == 2.0


def test_common_evidence_and_grade_carried() -> None:
    rows = full_year("USA", 2024, 2.0, evidence_label="real", quality_grade="revised")
    entry = complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["evidence_label"] == "real"
    assert entry["quality_grade"] == "revised"


def test_mixed_evidence_label_and_grade_disclosed() -> None:
    values = {m: 2.0 for m in range(1, 13)}
    rows = month_rows("USA", 2024, values)
    rows[2] = {**rows[2], "evidence_label": "real", "quality_grade": "revised"}
    entry = complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["evidence_label"] == "mixed"
    assert entry["quality_grade"] == "ungraded"
    # Same labels but differing grades: the label survives, the grade does not.
    rows = full_year("USA", 2024, 2.0, evidence_label="real")
    rows[2] = {**rows[2], "quality_grade": "revised"}
    entry = complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["evidence_label"] == "real"
    assert entry["quality_grade"] == "ungraded"


def test_multiple_years_only_complete_kept() -> None:
    rows = (
        full_year("USA", 2023, 2.5)
        + month_rows("USA", 2024, {m: 2.0 for m in range(1, 12)})  # incomplete
        + full_year("USA", 2025, 3.0)
    )
    means = complete_year_means(rows, ["USA"])["USA"]
    assert set(means) == {2023, 2025}
    assert means[2023]["mean"] == 2.5
    assert means[2025]["mean"] == 3.0


def test_non_monthly_rows_ignored() -> None:
    # An annual or quarterly row can never fill a missing month.
    rows = month_rows("USA", 2024, {m: 2.0 for m in range(1, 12)})
    rows.append(obs(period="2024-12-01", value=9.0, frequency="annual"))
    rows.append(obs(period="2024-10-01", value=8.0, frequency="quarterly"))
    assert complete_year_means(rows, ["USA"]) == {"USA": {}}
    # ...and never perturbs a complete monthly year.
    complete = full_year("USA", 2024, 2.5)
    extra = [obs(period="2024-01-01", value=99.0, frequency="annual")]
    assert complete_year_means(complete + extra, ["USA"]) == complete_year_means(
        complete, ["USA"]
    )


def test_countries_outside_selection_ignored() -> None:
    rows = full_year("USA", 2024, 2.5) + full_year("MEX", 2024, 9.0)
    means = complete_year_means(rows, ["USA"])
    assert set(means) == {"USA"}
    assert means["USA"][2024]["mean"] == 2.5


def test_empty_selection_and_empty_rows() -> None:
    assert complete_year_means(full_year("USA", 2024, 2.5), []) == {}
    assert complete_year_means([], ["USA"]) == {"USA": {}}
    assert complete_year_means([], []) == {}


def test_zero_is_observed_not_missing() -> None:
    # A real 0.0 is an OBSERVED month (never conflated with zero-fill).
    entry = complete_year_means(full_year("USA", 2024, 0.0), ["USA"])["USA"][2024]
    assert entry["mean"] == 0.0
    assert entry["months"] == 12


def test_input_rows_not_mutated() -> None:
    rows = ramp("USA", 2024, 0.5) + month_rows(
        "BRA", 2024, {m: 1.0 for m in range(1, 12)}
    )
    before = copy.deepcopy(rows)
    complete_year_means(rows, ["USA", "BRA"])
    common_complete_years(rows, ["USA", "BRA"])
    latest_common_complete_year(rows, ["USA", "BRA"])
    common_annual_bars(rows, ["USA", "BRA"], 2024)
    annual_incompatible_coverage(rows, ["USA", "BRA"])
    no_common_annual_message(rows, ["USA", "BRA"])
    assert rows == before


def test_periods_calendar_order_from_shuffled_rows() -> None:
    rows = list(reversed(ramp("USA", 2024, 0.5)))
    entry = complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["periods"] == tuple(f"2024-{m:02d}-01" for m in range(1, 13))
    assert entry["mean"] == 3.25


# --- common_complete_years / latest_common_complete_year --------------------------


def test_intersection_two_countries() -> None:
    rows = (
        full_year("USA", 2023, 2.5)
        + full_year("USA", 2024, 2.5)
        + full_year("BRA", 2024, 5.0)
        + full_year("BRA", 2025, 5.0)
    )
    assert common_complete_years(rows, ["USA", "BRA"]) == [2024]


def test_intersection_three_countries() -> None:
    rows = (
        full_year("USA", 2022, 2.5)
        + full_year("USA", 2023, 2.5)
        + full_year("USA", 2024, 2.5)
        + full_year("BRA", 2023, 5.0)
        + full_year("BRA", 2024, 5.0)
        + full_year("MEX", 2024, 9.0)
    )
    assert common_complete_years(rows, ["USA", "BRA", "MEX"]) == [2024]


def test_incomplete_country_empties_intersection() -> None:
    rows = full_year("USA", 2024, 2.5) + month_rows(
        "BRA",
        2024,
        {m: 5.0 for m in range(1, 12)},  # December missing
    )
    assert common_complete_years(rows, ["USA", "BRA"]) == []


def test_country_without_rows_empties_intersection() -> None:
    rows = full_year("USA", 2024, 2.5)
    assert common_complete_years(rows, ["USA", "BRA"]) == []


def test_common_years_empty_selection_and_sorted() -> None:
    assert common_complete_years(full_year("USA", 2024, 2.5), []) == []
    rows = full_year("USA", 2025, 2.5) + full_year("USA", 2023, 2.5)
    assert common_complete_years(rows, ["USA"]) == [2023, 2025]


def test_latest_common_complete_year_max() -> None:
    rows = (
        full_year("USA", 2023, 2.5)
        + full_year("USA", 2024, 2.5)
        + full_year("BRA", 2023, 5.0)
        + full_year("BRA", 2024, 5.0)
    )
    assert latest_common_complete_year(rows, ["USA", "BRA"]) == 2024


def test_latest_common_complete_year_none_cases() -> None:
    incomplete = full_year("USA", 2024, 2.5) + month_rows(
        "BRA", 2024, {m: 5.0 for m in range(1, 12)}
    )
    assert latest_common_complete_year(incomplete, ["USA", "BRA"]) is None
    assert latest_common_complete_year([], ["USA"]) is None
    assert latest_common_complete_year(full_year("USA", 2024, 2.5), []) is None


# --- common_annual_bars: the dashboard bar-entry contract -------------------------


def test_bars_order_shape_values_and_year_label() -> None:
    rows = (
        full_year("USA", 2024, 2.5)
        + full_year("BRA", 2024, 5.0)
        + full_year("MEX", 2024, 0.25)
    )
    bars = common_annual_bars(rows, ["BRA", "USA", "MEX"], 2024)
    assert [b["country"] for b in bars] == ["BRA", "USA", "MEX"]
    assert [b["value"] for b in bars] == [5.0, 2.5, 0.25]
    for bar in bars:
        assert set(bar) == BAR_KEYS
        assert bar["period"] == "2024"  # a year label, never a month-end date
        assert bar["unit"] == UNIT
        assert bar["vintage"] == VINTAGE
        assert bar["evidence_label"] == "synthetic"
        assert bar["quality_grade"] == "ungraded"


def test_bars_full_precision_means() -> None:
    # USA ramp 0.5 -> 3.25; BRA ramp 0.25 -> 0.25*78/12 = 1.625 (exact).
    rows = ramp("USA", 2024, 0.5) + ramp("BRA", 2024, 0.25)
    bars = common_annual_bars(rows, ["USA", "BRA"], 2024)
    assert [b["value"] for b in bars] == [3.25, 1.625]


def test_non_common_year_returns_empty() -> None:
    rows = full_year("USA", 2024, 2.5) + month_rows(
        "BRA", 2024, {m: 5.0 for m in range(1, 12)}
    )
    # 2024 is complete for USA only: no comparison is drawn, BRA is never
    # shown as zero and USA is never shown alone.
    assert common_annual_bars(rows, ["USA", "BRA"], 2024) == []


def test_year_complete_for_nobody_returns_empty() -> None:
    rows = full_year("USA", 2024, 2.5) + full_year("BRA", 2024, 5.0)
    assert common_annual_bars(rows, ["USA", "BRA"], 1999) == []


def test_bars_empty_selection_and_empty_rows() -> None:
    assert common_annual_bars(full_year("USA", 2024, 2.5), [], 2024) == []
    assert common_annual_bars([], ["USA"], 2024) == []


def test_bars_provenance_from_mean_entry() -> None:
    rows = []
    for m in range(1, 13):
        rows += month_rows("USA", 2024, {m: 2.0}, vintage=f"2026-{m:02d}-15")
    rows[2] = {**rows[2], "evidence_label": "real"}
    bars = common_annual_bars(rows, ["USA"], 2024)
    assert len(bars) == 1
    assert bars[0]["vintage"] == "2026-12-15"
    assert bars[0]["evidence_label"] == "mixed"
    assert bars[0]["quality_grade"] == "ungraded"


# --- annual_incompatible_coverage: the explicit notice data -----------------------


def test_names_incomplete_years_and_missing_months() -> None:
    usa_values = {m: 2.0 for m in range(1, 13)}
    usa_values[7] = None  # July served NULL
    del usa_values[12]  # December has no row at all
    rows = (
        month_rows("USA", 2024, usa_values)
        + full_year("BRA", 2024, 5.0)  # complete: never listed
        + month_rows("BRA", 2025, {m: 5.0 for m in range(1, 13) if m not in (2, 3)})
    )
    # Sorted by country then year - independent of the selection order.
    assert annual_incompatible_coverage(rows, ["USA", "BRA"]) == [
        {
            "country": "BRA",
            "year": 2025,
            "observed_months": 10,
            "missing_months": (2, 3),
        },
        {
            "country": "USA",
            "year": 2024,
            "observed_months": 10,
            "missing_months": (7, 12),
        },
    ]


def test_complete_and_zero_observed_years_not_listed() -> None:
    rows = full_year("USA", 2023, 2.5) + month_rows(
        "USA", 2024, {m: None for m in range(1, 13)}
    )
    assert annual_incompatible_coverage(rows, ["USA"]) == []


def test_coverage_multiple_years_sorted() -> None:
    rows = month_rows("USA", 2025, {1: 2.0, 2: 2.0}) + month_rows(
        "USA", 2023, {m: 2.0 for m in range(1, 12)}
    )
    coverage = annual_incompatible_coverage(rows, ["USA"])
    assert [(c["year"], c["observed_months"]) for c in coverage] == [
        (2023, 11),
        (2025, 2),
    ]
    assert coverage[0]["missing_months"] == (12,)
    assert coverage[1]["missing_months"] == tuple(range(3, 13))


def test_coverage_empty_and_outside_selection() -> None:
    assert annual_incompatible_coverage([], ["USA"]) == []
    assert annual_incompatible_coverage(full_year("USA", 2024, 2.5), []) == []
    rows = month_rows("MEX", 2024, {1: 9.0})
    assert annual_incompatible_coverage(rows, ["USA"]) == []


def test_coverage_ignores_non_monthly_rows() -> None:
    rows = [obs(period="2024-06-01", value=3.0, frequency="annual")]
    assert annual_incompatible_coverage(rows, ["USA"]) == []


# --- no_common_annual_message: the explicit recovery state ------------------------


def test_message_names_each_latest_complete_year_or_none() -> None:
    rows = (
        full_year("USA", 2023, 2.5)
        + full_year("USA", 2024, 2.5)
        + month_rows("BRA", 2024, {m: 5.0 for m in range(1, 12)})
    )
    msg = no_common_annual_message(rows, ["USA", "BRA"])
    assert "USA: 2024" in msg  # the LATEST complete year, not 2023
    assert "USA: 2023" not in msg
    assert "BRA: none" in msg
    assert "no annual-mean comparison is drawn" in msg
    assert "never zero-filled" in msg
    assert "all 12 months" in msg


def test_message_all_countries_none() -> None:
    rows = month_rows("USA", 2024, {1: 2.0}) + month_rows("BRA", 2024, {1: 5.0})
    msg = no_common_annual_message(rows, ["USA", "BRA"])
    assert "USA: none" in msg
    assert "BRA: none" in msg


def test_message_empty_selection() -> None:
    msg = no_common_annual_message([], [])
    assert "No economies selected" in msg
    assert "no annual-mean comparison is drawn" in msg


# --- mixed_latest_dates_message: the latest-available disclosure ------------------


def test_differing_dates_exact_notice() -> None:
    entries = [
        {"country": "USA", "period": "2026-11-01", "value": 3.63},
        {"country": "BRA", "period": "2026-09-01", "value": 10.5},
    ]
    assert mixed_latest_dates_message(entries) == (
        "Latest available dates differ: USA 2026-11-01, BRA 2026-09-01 "
        "— these are not a common-period comparison."
    )


def test_identical_dates_none() -> None:
    entries = [
        {"country": "USA", "period": "2026-11-01"},
        {"country": "BRA", "period": "2026-11-01"},
    ]
    assert mixed_latest_dates_message(entries) is None


def test_empty_and_single_none() -> None:
    assert mixed_latest_dates_message([]) is None
    assert (
        mixed_latest_dates_message([{"country": "USA", "period": "2026-11-01"}]) is None
    )


def test_three_entries_one_differs_names_all() -> None:
    entries = [
        {"country": "USA", "period": "2026-11-01"},
        {"country": "BRA", "period": "2026-11-01"},
        {"country": "MEX", "period": "2026-10-01"},
    ]
    msg = mixed_latest_dates_message(entries)
    assert msg is not None
    assert "USA 2026-11-01" in msg
    assert "BRA 2026-11-01" in msg
    assert "MEX 2026-10-01" in msg


def test_annual_bars_share_year_label_no_notice() -> None:
    rows = full_year("USA", 2024, 2.5) + full_year("BRA", 2024, 5.0)
    bars = common_annual_bars(rows, ["USA", "BRA"], 2024)
    assert mixed_latest_dates_message(bars) is None


# --- annual_bar_text_summary: the derived-mean native fallback --------------------


def test_annual_summary_empty_is_explicit_no_bar() -> None:
    text = annual_bar_text_summary([], "Short-term policy rate", None)
    assert "no common complete annual year" in text
    assert "never zero" in text
    assert "Short-term policy rate" in text


def test_annual_summary_discloses_derived_mean_and_full_precision() -> None:
    # USA ramp 0.5 -> 3.25; BRA ramp 0.25 -> 1.625 (hand-computed).
    rows = ramp("USA", 2024, 0.5) + ramp("BRA", 2024, 0.25)
    bars = common_annual_bars(rows, ["USA", "BRA"], 2024)
    text = annual_bar_text_summary(bars, "Short-term policy rate", 2024)
    # The header discloses a DERIVED 12-month mean, never a served observation.
    assert "common annual mean 2024" in text
    assert "derived mean of 12 observed month-end values" in text
    # One bullet per country in selection order, full-precision repr == table.
    assert text.index("**USA**") < text.index("**BRA**")
    assert repr(3.25) in text  # "3.25"
    assert repr(1.625) in text  # "1.625"
    assert "annual mean 2024" in text
    assert "vintage" in text  # provenance carried (browser /vintage/ fallback)
    assert "% per annum" in text  # unit_display(percent_per_annum)


def test_annual_summary_does_not_mutate_entries() -> None:
    rows = full_year("USA", 2024, 2.5) + full_year("BRA", 2024, 5.0)
    bars = common_annual_bars(rows, ["USA", "BRA"], 2024)
    before = copy.deepcopy(bars)
    annual_bar_text_summary(bars, "Policy rate", 2024)
    assert bars == before


# --- annual_coverage_note: explicit incompatible-coverage notice ------------------


def test_coverage_note_empty_is_blank() -> None:
    assert annual_coverage_note([]) == ""


def test_coverage_note_names_excluded_years_and_missing_months() -> None:
    # USA 2026: Jan-Aug observed (8), Sep-Dec missing; BRA 2025: 11, Dec missing.
    rows = month_rows("USA", 2026, {m: 2.0 for m in range(1, 9)}) + month_rows(
        "BRA", 2025, {m: 5.0 for m in range(1, 12)}
    )
    coverage = annual_incompatible_coverage(rows, ["USA", "BRA"])
    note = annual_coverage_note(coverage)
    assert "Excluded incomplete years" in note
    assert "never partial-averaged or zero-filled" in note
    assert "USA 2026 — 8/12 months observed, missing Sep, Oct, Nov, Dec" in note
    assert "BRA 2025 — 11/12 months observed, missing Dec" in note


def test_coverage_note_from_complete_years_is_blank() -> None:
    rows = full_year("USA", 2024, 2.5) + full_year("BRA", 2024, 5.0)
    assert (
        annual_coverage_note(annual_incompatible_coverage(rows, ["USA", "BRA"])) == ""
    )
