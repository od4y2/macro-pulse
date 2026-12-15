"""U04 Overview and navigation tests: the entry-point headline cards.

All inputs are ISOLATED SYNTHETIC fixtures (evidence_label="synthetic",
never presented as observed). Expectations are independently calculated
from the fixture shapes, not read back from the code under test (data
skill: compare a fixture to an independently calculated expectation).

The acceptance fixture for the change arithmetic: 4.1 minus 3.9 must
display "+0.2 pp" (exact Decimal subtraction - the binary-float artifact
0.20000000000000018 never reaches the display).

Layers covered:
- pure view-model (views.overview) tested as data: latest-observed
  selection (a NULL tail never wins), the consecutive-prior rule (no
  comparison across gaps), percentage-point change display, provider
  source links (never invented), the ten-year trend window (a VIEW
  default, clamped to the observed span), card states and the
  component-free text summary;
- headless dashboard wiring (AppTest.from_file) over a mocked service:
  Overview is the FIRST tab and defaults to USA; the acceptance change
  renders; the text summary precedes the metrics; an economy switch
  names the USA-only policy rate as unavailable (real catalog metadata);
  the original four tabs keep their labels, widget keys and state;
  developer diagnostics moved out of the public sidebar; an overview
  fetch failure shows the bounded recovery path WITHOUT st.stop; no
  paid generation is ever requested (every mocked request is a GET).

Narrow-layout rendering and return-from-each-tab navigation are exercised
against the running app by scripts/smoke_browser.js (u04-overview session).
"""

from __future__ import annotations

import inspect
from pathlib import Path

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import macropulse.views.client as client_mod
import macropulse.views.fetch as fetch_mod
import macropulse.views.overview as overview_mod
from macropulse.catalog import CATALOG
from macropulse.views.client import QueryServiceClient
from macropulse.views.overview import (
    HEADLINE_INDICATORS,
    PERCENT_UNITS,
    change_display,
    consecutive_prior,
    latest_observed,
    overview_cards,
    overview_text_summary,
    source_label,
    source_url,
    ten_year_range,
)
from macropulse.views.summary import SUMMARY_PREAMBLE

DASHBOARD = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")

WB_GDP = {
    "system": "world_bank",
    "code": "NY.GDP.MKTP.KD.ZG",
    "role": "primary",
    "verified": "confirmed",
    "coverage": "synthetic fixture",
}
WB_CPI = {**WB_GDP, "code": "FP.CPI.TOTL.ZG"}
WB_UNEMP = {**WB_GDP, "code": "SL.UEM.TOTL.ZS"}
FRED_POLICY = {**WB_GDP, "system": "fred", "code": "FEDFUNDS"}


def obs(**overrides: object) -> dict:
    """One synthetic observation shaped like the service's ObservationOut."""
    base: dict[str, object] = {
        "indicator_id": "gdp_real_growth",
        "country_iso3": "USA",
        "period": "2025-01-01",
        "value": 4.1,
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": dict(WB_GDP),
        "release_time": "2026-01-25T13:30:00Z",
        "retrieval_time": "2026-01-25T14:00:00Z",
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def rows_for(
    indicator_id: str,
    unit: str,
    source: dict,
    values: list[tuple[str, float | None]],
    frequency: str = "annual",
    country_iso3: str = "USA",
) -> list[dict]:
    rows = []
    for period, value in values:
        rows.append(
            obs(
                indicator_id=indicator_id,
                country_iso3=country_iso3,
                period=period,
                value=value,
                unit=unit,
                frequency=frequency,
                source=dict(source),
                missing_reason=None if value is not None else "wb_missing_value",
            )
        )
    return rows


# Independently calculated fixture expectations (annual latest vintage):
#   gdp  2025 = 4.1, prior 2024 = 3.9  -> +0.2 pp (THE acceptance fixture)
#   cpi  2024 = 2.5, prior 2023 = 2.0  -> +0.5 pp; 2025 is a served NULL row,
#        so the latest OBSERVED period is 2024 (a NULL tail never wins)
#   unemployment 2025 = 5.0, prior 2024 = 4.5 -> +0.5 pp ("5 %" display)
#   policy (monthly) 2026-08 = 3.63, prior 2026-07 = 3.63 -> 0 pp
# The four latest periods DIFFER - the required different-periods case.
GDP_VALUES = {
    2015: 2.5,
    2016: None,
    2017: 2.3,
    2018: 2.9,
    2019: 2.3,
    2020: -2.8,
    2021: 5.8,
    2022: 1.9,
    2023: 2.5,
    2024: 3.9,
    2025: 4.1,
}
CPI_VALUES = {
    2015: 0.1,
    2016: 1.3,
    2017: 2.1,
    2018: 2.4,
    2019: 1.8,
    2020: 1.2,
    2021: 4.7,
    2022: 8.0,
    2023: 2.0,
    2024: 2.5,
    2025: None,
}
UNEMP_VALUES = {
    2015: 5.3,
    2016: 4.9,
    2017: 4.4,
    2018: 3.9,
    2019: 3.7,
    2020: 8.1,
    2021: 5.4,
    2022: 3.6,
    2023: 3.6,
    2024: 4.5,
    2025: 5.0,
}


def usa_fixture() -> list[dict]:
    rows: list[dict] = []
    rows += rows_for(
        "gdp_real_growth",
        "percent_per_year",
        WB_GDP,
        [(f"{y}-01-01", v) for y, v in GDP_VALUES.items()],
    )
    rows += rows_for(
        "cpi_inflation",
        "percent_per_year",
        WB_CPI,
        [(f"{y}-01-01", v) for y, v in CPI_VALUES.items()],
    )
    rows += rows_for(
        "unemployment_rate",
        "percent",
        WB_UNEMP,
        [(f"{y}-01-01", v) for y, v in UNEMP_VALUES.items()],
    )
    rows += rows_for(
        "policy_rate",
        "percent_per_annum",
        FRED_POLICY,
        [(f"2026-{m:02d}-01", 3.63) for m in range(1, 9)],
        frequency="monthly",
    )
    return rows


def bra_fixture() -> list[dict]:
    """BRA: growth/inflation/unemployment observed; NO policy-rate rows
    (the catalog covers USA only) - the unavailable-card case."""
    rows: list[dict] = []
    rows += rows_for(
        "gdp_real_growth",
        "percent_per_year",
        WB_GDP,
        [("2024-01-01", 3.0), ("2025-01-01", 2.0)],
        country_iso3="BRA",
    )
    rows += rows_for(
        "cpi_inflation",
        "percent_per_year",
        WB_CPI,
        [("2024-01-01", 4.0), ("2025-01-01", 5.0)],
        country_iso3="BRA",
    )
    rows += rows_for(
        "unemployment_rate",
        "percent",
        WB_UNEMP,
        [("2024-01-01", 6.0), ("2025-01-01", 5.5)],
        country_iso3="BRA",
    )
    return rows


WIRE_INDICATORS = [
    {
        "indicator_id": "gdp_real_growth",
        "name": "GDP growth (annual %)",
        "unit": "percent_per_year",
        "module": "growth",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "fallback_status": "primary-only",
    },
    {
        "indicator_id": "cpi_inflation",
        "name": "Inflation, consumer prices (annual %)",
        "unit": "percent_per_year",
        "module": "prices",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "fallback_status": "primary-only",
    },
    {
        "indicator_id": "unemployment_rate",
        "name": "Unemployment, total (% of total labor force)",
        "unit": "percent",
        "module": "labor",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "fallback_status": "primary-only",
    },
    {
        "indicator_id": "policy_rate",
        "name": "Short-term policy rate",
        "unit": "percent_per_annum",
        "module": "money",
        "frequency": "monthly",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "fallback_status": "primary-only",
    },
]
INDICATOR_BY_ID = {i["indicator_id"]: i for i in WIRE_INDICATORS}


# --- purity ---------------------------------------------------------------------


def test_overview_module_is_pure() -> None:
    src = inspect.getsource(overview_mod)
    assert "import streamlit" not in src
    assert "import plotly" not in src


# --- change_display: the acceptance arithmetic ----------------------------------


def test_change_display_acceptance_4_1_minus_3_9_is_plus_0_2_pp() -> None:
    for unit in sorted(PERCENT_UNITS):
        assert change_display(4.1, 3.9, unit) == "+0.2 pp"


def test_change_display_negative_and_zero() -> None:
    assert change_display(3.9, 4.1, "percent") == "-0.2 pp"
    assert change_display(3.63, 3.63, "percent_per_annum") == "0 pp"


def test_change_display_real_shape_rounding() -> None:
    # Real USA/BRA shapes (queried from the running service this unit);
    # differences independently calculated, then display-rounded.
    assert (
        change_display(2.16138195623856, 2.79318715363841, "percent_per_year")
        == "-0.63 pp"
    )
    assert change_display(4.198, 4.022, "percent") == "+0.18 pp"
    assert (
        change_display(5.01675279604836, 4.36746407652337, "percent_per_year")
        == "+0.65 pp"
    )
    assert change_display(5.97, 6.801, "percent") == "-0.83 pp"


def test_change_display_tiny_nonzero_keeps_honesty() -> None:
    # A nonzero difference that rounds to zero is named, never flattened:
    # the sign carries direction, display_value's "<0.01" carries the
    # honest magnitude (abs is taken before rounding).
    assert change_display(0.004, 0.0, "percent") == "+<0.01 pp"
    assert change_display(0.0, 0.004, "percent") == "-<0.01 pp"


def test_change_display_non_percent_unit_shows_own_unit() -> None:
    assert change_display(25.0, 20.0, "per_100_people") == "+5 per 100 people"


def test_change_display_non_finite_named() -> None:
    assert (
        change_display(float("nan"), 1.0, "percent")
        == "not comparable (non-finite value)"
    )
    assert (
        change_display(1.0, float("inf"), "percent")
        == "not comparable (non-finite value)"
    )


# --- latest_observed -------------------------------------------------------------


def test_latest_observed_null_tail_never_wins() -> None:
    rows = [
        obs(period="2023-01-01", value=2.5),
        obs(period="2024-01-01", value=3.9),
        obs(period="2025-01-01", value=None, missing_reason="wb_missing_value"),
    ]
    assert latest_observed(rows)["period"] == "2024-01-01"
    assert latest_observed(list(reversed(rows)))["period"] == "2024-01-01"


def test_latest_observed_empty_and_all_missing() -> None:
    assert latest_observed([]) is None
    assert latest_observed([obs(value=None, missing_reason="wb_missing_value")]) is None


def test_latest_observed_vintage_tiebreak() -> None:
    rows = [
        obs(period="2025-01-01", value=4.0, vintage="2026-01-25"),
        obs(period="2025-01-01", value=4.1, vintage="2026-02-25"),
    ]
    assert latest_observed(rows)["vintage"] == "2026-02-25"


# --- consecutive_prior: the no-comparison-across-gaps rule -----------------------


def test_consecutive_prior_annual_and_monthly() -> None:
    annual = [
        obs(period="2023-01-01", value=2.5),
        obs(period="2024-01-01", value=3.9),
        obs(period="2025-01-01", value=4.1),
    ]
    assert consecutive_prior(annual[-1], annual)["period"] == "2024-01-01"
    monthly = [
        obs(
            period="2026-07-01",
            value=3.63,
            frequency="monthly",
            unit="percent_per_annum",
        ),
        obs(
            period="2026-08-01",
            value=3.63,
            frequency="monthly",
            unit="percent_per_annum",
        ),
    ]
    assert consecutive_prior(monthly[-1], monthly)["period"] == "2026-07-01"


def test_consecutive_prior_gap_missing_or_day_mismatch_is_none() -> None:
    latest = obs(period="2025-01-01", value=4.1)
    two_steps = [obs(period="2023-01-01", value=2.5), latest]
    assert consecutive_prior(latest, two_steps) is None
    missing_prior = [
        obs(period="2024-01-01", value=None, missing_reason="wb_missing_value"),
        latest,
    ]
    assert consecutive_prior(latest, missing_prior) is None
    day_mismatch = [obs(period="2024-02-01", value=3.9), latest]
    assert consecutive_prior(latest, day_mismatch) is None


def test_consecutive_prior_single_observation_is_none() -> None:
    latest = obs()
    assert consecutive_prior(latest, [latest]) is None


def test_consecutive_prior_unknown_frequency_raises() -> None:
    latest = obs(frequency="weekly")
    prior = obs(period="2024-01-01", value=3.9, frequency="weekly")
    with pytest.raises(ValueError, match="unknown frequency"):
        consecutive_prior(latest, [prior, latest])


# --- overview_cards ---------------------------------------------------------------


def _cards(rows: list[dict], catalog: dict | None = None) -> list[dict]:
    return overview_cards(rows, INDICATOR_BY_ID, catalog)


def test_overview_cards_normal_order_values_and_sources() -> None:
    cards = _cards(usa_fixture())
    assert [c["indicator_id"] for c in cards] == list(HEADLINE_INDICATORS)
    assert [c["title"] for c in cards] == [
        "Real GDP growth",
        "Consumer price inflation",
        "Unemployment rate",
        "Short-term policy rate",
    ]
    assert all(c["state"] == "ok" for c in cards)
    gdp, cpi, unemp, policy = cards
    assert gdp["latest"]["period"] == "2025-01-01"
    assert gdp["latest"]["value"] == 4.1  # raw, unrounded
    assert gdp["latest"]["value_display"] == "4.1"
    assert gdp["latest"]["unit_display"] == "% per year"
    assert gdp["change"]["change_display"] == "+0.2 pp"
    assert gdp["change"]["prior_period"] == "2024-01-01"
    assert gdp["change"]["prior_value"] == 3.9
    assert gdp["change"]["direction"] == "up"
    # The served-but-missing 2025 CPI row never becomes the latest.
    assert cpi["latest"]["period"] == "2024-01-01"
    assert cpi["change"]["change_display"] == "+0.5 pp"
    assert unemp["latest"]["value_display"] == "5"
    assert unemp["change"]["change_display"] == "+0.5 pp"
    assert policy["latest"]["period"] == "2026-08-01"
    assert policy["latest"]["unit_display"] == "% per annum"
    assert policy["change"]["change_display"] == "0 pp"
    assert policy["change"]["direction"] == "unchanged"
    assert (
        gdp["latest"]["source_url"]
        == "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG"
    )
    assert (
        policy["latest"]["source_url"] == "https://fred.stlouisfed.org/series/FEDFUNDS"
    )
    assert gdp["latest"]["source_label"] == "World Bank NY.GDP.MKTP.KD.ZG"
    assert policy["latest"]["source_label"] == "FRED FEDFUNDS"


def test_overview_cards_metadata_travels() -> None:
    latest = _cards(usa_fixture())[0]["latest"]
    assert latest["vintage"] == "2026-01-25"
    assert latest["evidence_label"] == "synthetic"
    assert latest["quality_grade"] == "ungraded"
    assert latest["frequency"] == "annual"
    assert latest["unit"] == "percent_per_year"
    assert latest["source"]["system"] == "world_bank"
    assert latest["source"]["code"] == "NY.GDP.MKTP.KD.ZG"


def test_overview_cards_different_latest_periods() -> None:
    cards = _cards(usa_fixture())
    assert [c["latest"]["period"] for c in cards] == [
        "2025-01-01",
        "2024-01-01",
        "2025-01-01",
        "2026-08-01",
    ]


def test_overview_cards_missing_rate_named_with_catalog_note() -> None:
    catalog_by_id = {i.indicator_id: i for i in CATALOG}
    cards = _cards(bra_fixture(), catalog_by_id)
    policy = cards[3]
    assert policy["state"] == "unavailable"
    assert policy["latest"] is None
    assert policy["change"] is None
    assert policy["unavailable_reason"] == (
        "No observations served for this economy. The catalog covers USA only."
    )
    # BRA's observed series still render with their own changes.
    assert cards[0]["latest"]["value_display"] == "2"
    assert cards[0]["change"]["change_display"] == "-1 pp"
    assert cards[0]["change"]["direction"] == "down"
    assert cards[1]["change"]["change_display"] == "+1 pp"
    assert cards[2]["change"]["change_display"] == "-0.5 pp"


def test_overview_cards_missing_rate_without_catalog() -> None:
    cards = _cards(bra_fixture())
    assert cards[3]["unavailable_reason"] == (
        "No observations served for this economy."
    )


def test_overview_cards_unregistered_indicator() -> None:
    meta = {k: v for k, v in INDICATOR_BY_ID.items() if k != "policy_rate"}
    cards = overview_cards(usa_fixture(), meta)
    assert cards[3]["state"] == "unavailable"
    assert cards[3]["unavailable_reason"] == ("Not registered in the query service.")


def test_overview_cards_all_missing_names_count_period_reason() -> None:
    rows = rows_for(
        "policy_rate",
        "percent_per_annum",
        FRED_POLICY,
        [(f"2026-{m:02d}-01", None) for m in range(1, 9)],
        frequency="monthly",
    )
    cards = _cards(rows)
    assert cards[3]["state"] == "unavailable"
    assert cards[3]["unavailable_reason"] == (
        "No observed value in the latest vintage: 8 served periods, all "
        "missing (newest 2026-08-01: wb_missing_value)."
    )
    # The other three have no rows at all - a different, named reason.
    assert cards[0]["unavailable_reason"] == (
        "No observations served for this economy."
    )


def test_overview_cards_single_observation() -> None:
    cards = _cards([obs(period="2025-01-01", value=4.1)])
    gdp = cards[0]
    assert gdp["state"] == "single"
    assert gdp["latest"]["value_display"] == "4.1"
    assert gdp["change"] is None
    assert gdp["change_reason"] == (
        "No observed period exactly one frequency step before the latest "
        "- no comparison across gaps."
    )


def test_overview_cards_gap_prior_no_comparison() -> None:
    rows = [
        obs(period="2023-01-01", value=2.5),
        obs(period="2025-01-01", value=4.1),
    ]
    cards = _cards(rows)
    assert cards[0]["state"] == "ok"
    assert cards[0]["change"] is None
    assert "no comparison across gaps" in cards[0]["change_reason"]


def test_overview_cards_unknown_frequency_named_not_crash() -> None:
    rows = [
        obs(period="2024-01-01", value=3.9, frequency="weekly"),
        obs(period="2025-01-01", value=4.1, frequency="weekly"),
    ]
    cards = _cards(rows)
    assert cards[0]["state"] == "ok"
    assert cards[0]["change"] is None
    assert cards[0]["change_reason"].startswith("No comparison made: unknown frequency")


def test_overview_cards_non_headline_rows_ignored() -> None:
    rows = usa_fixture() + [
        obs(
            indicator_id="account_ownership_pct",
            unit="percent_of_adults",
            period="2024-01-01",
            value=60.0,
        )
    ]
    cards = _cards(rows)
    assert [c["indicator_id"] for c in cards] == list(HEADLINE_INDICATORS)


def test_overview_cards_unknown_source_system_no_url() -> None:
    other = {**WB_GDP, "system": "other_system", "code": "X1"}
    rows = [
        obs(period="2024-01-01", value=3.9, source=other),
        obs(period="2025-01-01", value=4.1, source=other),
    ]
    cards = _cards(rows)
    assert cards[0]["latest"]["source_url"] is None
    assert cards[0]["latest"]["source_label"] == "other_system X1"


# --- ten_year_range: a VIEW default, clamped, never inventing periods ------------


def _annual_rows(start: int, end: int) -> list[dict]:
    return [obs(period=f"{y}-01-01", value=2.0) for y in range(start, end + 1)]


def test_ten_year_range_annual() -> None:
    assert ten_year_range(_annual_rows(2000, 2025)) == (
        "2015-01-01",
        "2025-01-01",
    )


def test_ten_year_range_monthly() -> None:
    rows = _annual_rows(2010, 2025)
    rows = [{**r, "frequency": "monthly", "unit": "percent_per_annum"} for r in rows]
    rows += rows_for(
        "gdp_real_growth",
        "percent_per_annum",
        WB_GDP,
        [(f"2026-{m:02d}-01", 3.63) for m in range(1, 9)],
        frequency="monthly",
    )
    assert ten_year_range(rows) == ("2016-08-01", "2026-08-01")


def test_ten_year_range_clamped_to_short_history() -> None:
    assert ten_year_range(_annual_rows(2020, 2025)) == (
        "2020-01-01",
        "2025-01-01",
    )


def test_ten_year_range_single_observation() -> None:
    assert ten_year_range([obs(period="2025-01-01", value=4.1)]) == (
        "2025-01-01",
        "2025-01-01",
    )


def test_ten_year_range_null_tail_all_missing_and_empty() -> None:
    rows = _annual_rows(2014, 2025) + [
        obs(period="2026-01-01", value=None, missing_reason="wb_missing_value")
    ]
    assert ten_year_range(rows) == ("2015-01-01", "2025-01-01")
    assert ten_year_range([obs(value=None, missing_reason="wb_missing_value")]) is None
    assert ten_year_range([]) is None


def test_ten_year_range_feb29_clamps_to_day28() -> None:
    rows = [
        obs(period="2010-01-01", value=2.0, frequency="monthly"),
        obs(period="2024-02-29", value=2.0, frequency="monthly"),
    ]
    assert ten_year_range(rows) == ("2014-02-28", "2024-02-29")


def test_ten_year_range_invalid_years() -> None:
    with pytest.raises(ValueError, match="years must be >= 1"):
        ten_year_range(_annual_rows(2000, 2025), years=0)


def test_ten_year_range_custom_years() -> None:
    assert ten_year_range(_annual_rows(2000, 2025), years=5) == (
        "2020-01-01",
        "2025-01-01",
    )


# --- source links: built only from known templates, never invented ---------------


def test_source_url_templates() -> None:
    assert source_url(WB_GDP) == (
        "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG"
    )
    assert source_url(FRED_POLICY) == ("https://fred.stlouisfed.org/series/FEDFUNDS")


def test_source_url_never_invented() -> None:
    assert source_url({"system": "ilostat", "code": "XYZ"}) is None
    assert source_url({"system": "world_bank"}) is None
    assert source_url({"system": "world_bank", "code": ""}) is None
    assert source_url({}) is None


def test_source_label_always_available() -> None:
    assert source_label(WB_CPI) == "World Bank FP.CPI.TOTL.ZG"
    assert source_label(FRED_POLICY) == "FRED FEDFUNDS"
    assert source_label({"system": "ilostat", "code": "ABC"}) == "ILOSTAT ABC"
    assert source_label({"system": "other", "code": "X1"}) == "other X1"
    assert source_label({}) == "unknown no code"


# --- overview_text_summary: component-free, matches the cards --------------------


def test_overview_text_summary_matches_cards() -> None:
    text = overview_text_summary(_cards(usa_fixture()))
    assert "**Real GDP growth**: 4.1 % per year (2025-01-01)" in text
    assert "+0.2 pp vs 2024-01-01" in text
    assert "**Consumer price inflation**: 2.5 % per year (2024-01-01)" in text
    assert "**Short-term policy rate**: 3.63 % per annum (2026-08-01)" in text
    assert "0 pp vs 2026-07-01" in text
    assert (
        "vintage 2026-01-25, evidence synthetic, "
        "source World Bank NY.GDP.MKTP.KD.ZG" in text
    )
    assert "Nothing is imputed or zero-filled." in text


def test_overview_text_summary_names_unavailable() -> None:
    catalog_by_id = {i.indicator_id: i for i in CATALOG}
    text = overview_text_summary(_cards(bra_fixture(), catalog_by_id))
    assert (
        "**Short-term policy rate** — unavailable: No observations served "
        "for this economy. The catalog covers USA only." in text
    )


# --- headless dashboard wiring (AppTest.from_file, mocked synthetic service) ----


@pytest.fixture
def dash_env(monkeypatch):
    """No-op the cloud bootstrap and install a mocked service (U02/U03 pattern)."""
    import macropulse.cloud_runtime as cr

    monkeypatch.setenv("MACROPULSE_API_URL", "http://test")
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    monkeypatch.setattr(cr, "boot", lambda: True)
    st.cache_data.clear()

    def install(handler) -> None:
        class MockClient(QueryServiceClient):
            def __init__(self, base_url: str = "http://test", **kw: object) -> None:
                super().__init__(base_url, transport=httpx.MockTransport(handler), **kw)

            @classmethod
            def from_env(cls, **kw: object) -> MockClient:
                return cls("http://test", **kw)

        monkeypatch.setattr(client_mod, "QueryServiceClient", MockClient)
        monkeypatch.setattr(fetch_mod, "QueryServiceClient", MockClient)

    yield install
    st.cache_data.clear()


def _page(rows: list[dict], total: int) -> httpx.Response:
    response = httpx.Response(200, json=rows)
    response.headers["X-Total-Count"] = str(total)
    return response


def _overview_handler(state: dict):
    """Serve BRA + USA (BRA first, so the USA default is a real choice) and
    the four headline indicators from the isolated synthetic fixtures.
    ``state['requests']`` records every request (the no-paid-generation
    assertion); ``state['fail_usa_overview']`` simulates an outage scoped
    to the overview's own fetch (USA, all indicators)."""

    def handler(request: httpx.Request) -> httpx.Response:
        state.setdefault("requests", []).append(
            (request.method, request.url.path, dict(request.url.params))
        )
        if request.method != "GET":
            return httpx.Response(404, text="not found")
        path = request.url.path
        if path == "/health":
            return httpx.Response(200, json={"status": "ok", "data_mode": "database"})
        if path == "/countries":
            return _page(
                [
                    {"iso3": "BRA", "name": "Brazil"},
                    {"iso3": "USA", "name": "United States"},
                ],
                2,
            )
        if path == "/indicators":
            return _page(WIRE_INDICATORS, len(WIRE_INDICATORS))
        if path == "/observations":
            params = request.url.params
            country = params.get("country_iso3")
            indicator = params.get("indicator_id")
            if (
                state.get("fail_usa_overview")
                and country == "USA"
                and indicator is None
            ):
                return httpx.Response(500, text="synthetic outage")
            rows: list[dict] = []
            if country in (None, "USA"):
                rows += usa_fixture()
            if country in (None, "BRA"):
                rows += bra_fixture()
            if indicator is not None:
                rows = [r for r in rows if r["indicator_id"] == indicator]
            return _page(rows, len(rows))
        return httpx.Response(404, text="not found")

    return handler


def _flat(block):
    """Depth-first element sequence of a block in page order.

    ``Block.children`` is a dict keyed by delta index (insertion order can
    differ from page order); sorted keys give the rendered order, exactly
    as ``Block.__iter__`` documents.
    """
    for idx in sorted(block.children):
        child = block.children[idx]
        if hasattr(child, "children"):
            yield from _flat(child)
        else:
            yield child


def _overview_elements(at: AppTest, kind: str) -> list:
    return [e for e in _flat(at.tabs[0]) if getattr(e, "type", None) == kind]


def _overview_metrics(at: AppTest) -> dict[str, str]:
    return {e.label: e.value for e in _overview_elements(at, "metric")}


def _overview_text(at: AppTest, kind: str) -> str:
    return "\n".join(e.value or "" for e in _overview_elements(at, kind))


def test_dashboard_overview_is_entry_point_with_acceptance_change(dash_env) -> None:
    state: dict = {}
    dash_env(_overview_handler(state))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    # U07 inserted the "Research lab" tab after Comparison view; the original
    # five tabs keep their exact labels and relative order.
    assert [t.label for t in at.tabs] == [
        "Overview",
        "Country view",
        "Comparison view",
        "Research lab",
        "Provenance view",
        "AI briefing",
    ]
    # USA is registered SECOND, yet is the default (all four series cover it).
    assert at.selectbox(key="overview-economy").value == "USA"
    metrics = _overview_metrics(at)
    assert metrics["Real GDP growth"] == "4.1 % per year"
    assert metrics["Consumer price inflation"] == "2.5 % per year"
    assert metrics["Unemployment rate"] == "5 %"
    assert metrics["Short-term policy rate"] == "3.63 % per annum"
    captions = _overview_text(at, "caption")
    # THE acceptance check on the fixture: 4.1 - 3.9 displays "+0.2 pp".
    assert "2025-01-01 · +0.2 pp vs 2024-01-01 (up)" in captions
    assert "2024-01-01 · +0.5 pp vs 2023-01-01 (up)" in captions
    assert "2026-08-01 · 0 pp vs 2026-07-01 (unchanged)" in captions
    md = _overview_text(at, "markdown")
    assert "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG" in md
    assert "https://fred.stlouisfed.org/series/FEDFUNDS" in md
    # First view needs no key and makes no AI request: every request a GET.
    assert state["requests"]
    assert all(m == "GET" for m, _, _ in state["requests"])


def test_dashboard_overview_summary_precedes_metrics(dash_env) -> None:
    dash_env(_overview_handler({}))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    seq = list(_flat(at.tabs[0]))
    summary_idx = next(
        i
        for i, e in enumerate(seq)
        if getattr(e, "type", None) == "markdown"
        and "Real GDP growth**: 4.1" in (e.value or "")
    )
    metric_idx = next(
        i for i, e in enumerate(seq) if getattr(e, "type", None) == "metric"
    )
    assert summary_idx < metric_idx  # U02 component-free fallback FIRST
    assert seq[summary_idx - 1].value == SUMMARY_PREAMBLE
    # Overview adds a fourth summary; the original three are untouched.
    assert len([c for c in at.caption if c.value == SUMMARY_PREAMBLE]) == 4


def test_dashboard_overview_country_switch(dash_env) -> None:
    state: dict = {}
    dash_env(_overview_handler(state))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    at.selectbox(key="overview-economy").select("BRA").run()
    assert not at.exception
    metrics = _overview_metrics(at)
    assert metrics["Real GDP growth"] == "2 % per year"
    assert metrics["Short-term policy rate"] == "Unavailable"
    captions = _overview_text(at, "caption")
    assert (
        "No observations served for this economy. The catalog covers USA only."
        in captions
    )
    md = _overview_text(at, "markdown")
    assert "2 % per year (2025-01-01)" in md
    assert "-1 pp vs 2024-01-01" in md
    assert "4.1 % per year" not in md  # no stale USA headline
    # Switch back: the USA cards return; still no paid request.
    at.selectbox(key="overview-economy").select("USA").run()
    assert not at.exception
    assert _overview_metrics(at)["Real GDP growth"] == "4.1 % per year"
    assert all(m == "GET" for m, _, _ in state["requests"])


def test_dashboard_original_tabs_keep_keys_and_state(dash_env) -> None:
    dash_env(_overview_handler({}))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    # Country view defaults to the first registered economy (BRA) and the
    # first indicator; its U03 full-history toggle keeps its exact key.
    cb = at.checkbox(key="country-full-history-BRA-gdp_real_growth")
    assert cb is not None
    assert cb.value is False
    assert at.checkbox(key="comparison-full-history-gdp_real_growth") is not None
    assert any(b.label == "Generate briefing" for b in at.button)
    # Overview interaction, then a Country-view toggle: both states survive.
    at.selectbox(key="overview-economy").select("BRA").run()
    assert not at.exception
    cb.check().run()
    assert not at.exception
    assert cb.value is True
    at.selectbox(key="overview-economy").select("USA").run()
    assert not at.exception
    assert at.checkbox(key="country-full-history-BRA-gdp_real_growth").value is True
    assert _overview_metrics(at)["Real GDP growth"] == "4.1 % per year"


def test_dashboard_diagnostics_out_of_sidebar(dash_env) -> None:
    dash_env(_overview_handler({}))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    # The localhost URL code block is no longer in the public sidebar.
    assert len(at.sidebar.code) == 0
    sidebar_captions = "\n".join(c.value or "" for c in at.sidebar.caption)
    assert "Service: ok · data: database" in sidebar_captions
    assert "http://test" not in sidebar_captions
    # It lives in the collapsed Developer diagnostics expander instead.
    assert any(e.label == "Developer diagnostics" for e in at.expander)
    assert len(at.code) == 1
    assert at.code[0].value == "http://test"


def test_dashboard_overview_fetch_failure_recovers_without_stop(dash_env) -> None:
    state: dict = {"fail_usa_overview": True}
    dash_env(_overview_handler(state))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    # No st.stop: the other tabs still render (their three summaries). U07 adds
    # the Research lab tab (six total); its preamble lives in the markdown
    # summary, not a separate caption, so the caption count below stays three.
    assert len(at.tabs) == 6
    assert len([c for c in at.caption if c.value == SUMMARY_PREAMBLE]) == 3
    errors = "\n".join(e.value or "" for e in at.error)
    assert "no overview is shown rather than inferred" in errors
    retry = at.button(key="retry-overview")
    assert retry is not None
    # Bounded, user-initiated recovery: one press re-fetches and renders.
    state["fail_usa_overview"] = False
    retry.click().run()
    assert not at.exception
    assert _overview_metrics(at)["Real GDP growth"] == "4.1 % per year"


def test_dashboard_overview_single_observation_and_unavailable(dash_env) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/health":
            return httpx.Response(200, json={"status": "ok", "data_mode": "database"})
        if path == "/countries":
            return _page([{"iso3": "USA", "name": "United States"}], 1)
        if path == "/indicators":
            return _page(WIRE_INDICATORS, len(WIRE_INDICATORS))
        if path == "/observations":
            return _page([obs(period="2025-01-01", value=4.1)], 1)
        return httpx.Response(404, text="not found")

    dash_env(handler)
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    metrics = _overview_metrics(at)
    assert metrics["Real GDP growth"] == "4.1 % per year"
    for title in (
        "Consumer price inflation",
        "Unemployment rate",
        "Short-term policy rate",
    ):
        assert metrics[title] == "Unavailable"
    captions = _overview_text(at, "caption")
    assert "No observed period exactly one frequency step" in captions
    assert "Single observation" in captions  # U03 single-observation note
    assert "2025-01-01" in captions
