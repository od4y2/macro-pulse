"""U16.3 Overview layout legibility tests on ISOLATED SYNTHETIC fixtures.

Every row is synthetic (evidence_label="synthetic"); expectations are
independently calculated from the fixture shapes. The pinned pure assembler
(views.overview) is exercised through overview_cards / overview_text_summary
/ ten_year_range / change_display for the layout-critical cases:

- tiny values: a small nonzero change must NOT render as an exact zero
  (display_value's "<0.01" honesty);
- long units: unit_display is preserved in full, no data truncation;
- absent previous period: change_reason is set, no comparison across a gap;
- mixed dates: annual GDP 2025-01-01 vs monthly policy 2026-08-01, both
  labeled with their OWN period;
- unsupported geography: no policy_rate -> an explicit Unavailable card;
  len(cards) == 4 in HEADLINE_INDICATORS order (a missing indicator NEVER
  displaces the others);
- rounded display vs full precision: value_display has 2 decimals while
  latest["value"] keeps the raw served figure;
- negative-zero suppression ("0 pp", never "-0") and float-tail suppression
  (4.1 - 3.9 -> "+0.2 pp", never 0.20000000000000018);
- component-free fallback: the text summary carries the headline values +
  vintage and the module imports no streamlit / plotly (fresh subprocess).
"""

from __future__ import annotations

import inspect
import os
import subprocess
import sys
from pathlib import Path

import macropulse.views.overview as overview_mod
from macropulse.catalog import CATALOG
from macropulse.views.overview import (
    HEADLINE_INDICATORS,
    change_display,
    overview_cards,
    overview_text_summary,
    ten_year_range,
)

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


INDICATOR_BY_ID = {
    "gdp_real_growth": {"name": "GDP growth (annual %)"},
    "cpi_inflation": {"name": "Inflation, consumer prices (annual %)"},
    "unemployment_rate": {"name": "Unemployment, total (% of total labor force)"},
    "policy_rate": {"name": "Short-term policy rate"},
}
CATALOG_BY_ID = {i.indicator_id: i for i in CATALOG}


def policy_row(period: str, value: float | None) -> dict:
    return obs(
        indicator_id="policy_rate",
        unit="percent_per_annum",
        frequency="monthly",
        source=dict(FRED_POLICY),
        period=period,
        value=value,
        missing_reason=None if value is not None else "wb_missing_value",
    )


def mixed_usa_rows() -> list[dict]:
    """Annual GDP 2025-01-01 + monthly policy 2026-08-01 (different periods),
    full-precision GDP, a NULL cpi tail, unemployment with a consecutive prior."""
    return [
        obs(period="2024-01-01", value=2.79318715363841),
        obs(period="2025-01-01", value=2.16138195623856),
        obs(
            indicator_id="cpi_inflation",
            source=dict(WB_CPI),
            period="2024-01-01",
            value=2.5,
        ),
        obs(
            indicator_id="cpi_inflation",
            source=dict(WB_CPI),
            period="2025-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
        obs(
            indicator_id="unemployment_rate",
            unit="percent",
            source=dict(WB_UNEMP),
            period="2024-01-01",
            value=4.5,
        ),
        obs(
            indicator_id="unemployment_rate",
            unit="percent",
            source=dict(WB_UNEMP),
            period="2025-01-01",
            value=5.0,
        ),
        policy_row("2026-07-01", 3.63),
        policy_row("2026-08-01", 3.63),
    ]


def bra_rows() -> list[dict]:
    """BRA-like: three series observed, NO policy_rate rows (USA-only catalog)."""
    rows: list[dict] = []
    for indicator_id, unit, source, values in [
        ("gdp_real_growth", "percent_per_year", WB_GDP, [(2024, 3.0), (2025, 2.0)]),
        ("cpi_inflation", "percent_per_year", WB_CPI, [(2024, 4.0), (2025, 5.0)]),
        ("unemployment_rate", "percent", WB_UNEMP, [(2024, 6.0), (2025, 5.5)]),
    ]:
        for year, value in values:
            rows.append(
                obs(
                    indicator_id=indicator_id,
                    country_iso3="BRA",
                    unit=unit,
                    source=dict(source),
                    period=f"{year}-01-01",
                    value=value,
                )
            )
    return rows


# --- tiny values: a small nonzero change is never an exact zero -----------------------


def test_tiny_nonzero_change_keeps_display_honesty() -> None:
    assert change_display(0.004, 0.0, "percent") == "+<0.01 pp"
    assert change_display(0.0, 0.004, "percent") == "-<0.01 pp"
    assert change_display(3.004, 3.0, "percent_per_year") == "+<0.01 pp"
    for unit in ("percent", "percent_per_year", "percent_per_annum"):
        assert change_display(0.004, 0.0, unit) != "0 pp"


def test_tiny_change_through_cards_not_flattened_to_zero() -> None:
    rows = [obs(period="2024-01-01", value=3.0), obs(period="2025-01-01", value=3.004)]
    card = overview_cards(rows, INDICATOR_BY_ID)[0]
    assert card["change"]["change_display"] == "+<0.01 pp"
    assert card["change"]["direction"] == "up"
    assert card["change"]["prior_value"] == 3.0
    assert card["latest"]["value"] == 3.004


# --- long units: preserved in full, no data truncation --------------------------------


def test_long_unit_display_preserved_and_value_untruncated() -> None:
    rows = [
        obs(
            period="2024-01-01",
            value=22749.846,
            unit="billions_chained_2017_usd_saar",
            frequency="quarterly",
        ),
        obs(
            period="2024-04-01",
            value=22768.866123456789,
            unit="billions_chained_2017_usd_saar",
            frequency="quarterly",
        ),
    ]
    card = overview_cards(rows, INDICATOR_BY_ID)[0]
    latest = card["latest"]
    assert latest["unit_display"] == "bn chained 2017 USD, SAAR"
    assert latest["value"] == 22768.866123456789  # full precision, untruncated
    assert latest["value_display"] == "22768.87"  # display rounding only
    text = overview_text_summary([card])
    assert "bn chained 2017 USD, SAAR" in text
    assert "22768.87" in text


def test_unmapped_long_unit_keeps_its_own_words() -> None:
    long_unit = "percent_of_total_population_in_labor_force"
    rows = [obs(period="2025-01-01", value=62.5, unit=long_unit)]
    card = overview_cards(rows, INDICATOR_BY_ID)[0]
    assert (
        card["latest"]["unit_display"] == "percent of total population in labor force"
    )
    assert card["latest"]["unit"] == long_unit


# --- absent previous period: named reason, no comparison across a gap -----------------


def test_single_observation_sets_change_reason() -> None:
    card = overview_cards([obs()], INDICATOR_BY_ID)[0]
    assert card["state"] == "single"
    assert card["change"] is None
    assert card["change_reason"] == (
        "No observed period exactly one frequency step before the latest "
        "- no comparison across gaps."
    )


def test_gap_and_missing_prior_never_compared() -> None:
    gap = overview_cards(
        [obs(period="2023-01-01", value=2.5), obs(period="2025-01-01", value=4.1)],
        INDICATOR_BY_ID,
    )[0]
    assert gap["change"] is None
    assert "no comparison across gaps" in gap["change_reason"]
    missing_prior = overview_cards(
        [
            obs(period="2024-01-01", value=None, missing_reason="wb_missing_value"),
            obs(period="2025-01-01", value=4.1),
        ],
        INDICATOR_BY_ID,
    )[0]
    assert missing_prior["change"] is None
    assert missing_prior["change_reason"] is not None


# --- mixed dates: each card keeps its OWN period label --------------------------------


def test_mixed_annual_and_monthly_dates_both_labeled() -> None:
    cards = overview_cards(mixed_usa_rows(), INDICATOR_BY_ID)
    gdp, cpi, unemp, policy = cards
    assert gdp["latest"]["period"] == "2025-01-01"
    assert gdp["latest"]["frequency"] == "annual"
    assert policy["latest"]["period"] == "2026-08-01"
    assert policy["latest"]["frequency"] == "monthly"
    assert cpi["latest"]["period"] == "2024-01-01"  # the NULL 2025 tail never wins
    assert unemp["latest"]["period"] == "2025-01-01"
    text = overview_text_summary(cards)
    assert "(2025-01-01)" in text
    assert "(2026-08-01)" in text
    assert "(2024-01-01)" in text


# --- unsupported geography: explicit Unavailable, never displacing --------------------


def test_missing_policy_rate_is_explicit_unavailable_card_in_order() -> None:
    cards = overview_cards(bra_rows(), INDICATOR_BY_ID, CATALOG_BY_ID)
    assert len(cards) == 4
    assert [c["indicator_id"] for c in cards] == list(HEADLINE_INDICATORS)
    policy = cards[3]
    assert policy["state"] == "unavailable"
    assert policy["latest"] is None
    assert policy["change"] is None
    assert policy["unavailable_reason"] == (
        "No observations served for this economy. The catalog covers USA only."
    )
    # The three served series are NOT displaced by the missing one.
    assert [c["latest"]["value"] for c in cards[:3]] == [2.0, 5.0, 5.5]
    assert all(c["state"] == "ok" for c in cards[:3])


def test_missing_policy_rate_without_catalog_still_names_reason() -> None:
    cards = overview_cards(bra_rows(), INDICATOR_BY_ID)
    assert len(cards) == 4
    assert cards[3]["unavailable_reason"] == "No observations served for this economy."


# --- rounded display vs full precision ------------------------------------------------


def test_value_display_rounds_but_latest_value_keeps_full_precision() -> None:
    cards = overview_cards(mixed_usa_rows(), INDICATOR_BY_ID)
    gdp = cards[0]
    assert gdp["latest"]["value_display"] == "2.16"
    assert gdp["latest"]["value"] == 2.16138195623856
    assert gdp["change"]["prior_value"] == 2.79318715363841
    assert gdp["change"]["prior_value_display"] == "2.79"
    # Independently calculated: 2.16138195623856 - 2.79318715363841 =
    # -0.63180519740 (approx) -> display-rounded "-0.63 pp".
    assert gdp["change"]["change_display"] == "-0.63 pp"
    assert gdp["change"]["direction"] == "down"


# --- negative-zero and float-tail suppression ------------------------------------------


def test_zero_change_is_0_pp_never_negative_zero() -> None:
    assert change_display(3.63, 3.63, "percent_per_annum") == "0 pp"
    assert change_display(0.0, 0.0, "percent") == "0 pp"
    for text in (
        change_display(3.63, 3.63, "percent_per_annum"),
        change_display(-0.0, 0.0, "percent"),
    ):
        assert not text.startswith("-0")
    cards = overview_cards(mixed_usa_rows(), INDICATOR_BY_ID)
    assert cards[3]["change"]["change_display"] == "0 pp"
    assert cards[3]["change"]["direction"] == "unchanged"


def test_float_tail_suppressed_4_1_minus_3_9() -> None:
    assert change_display(4.1, 3.9, "percent") == "+0.2 pp"
    assert change_display(3.9, 4.1, "percent") == "-0.2 pp"
    assert "0.20000000000000018" not in change_display(4.1, 3.9, "percent")


def test_tiny_negative_change_is_not_negative_zero() -> None:
    text = change_display(0.0, 0.004, "percent")
    assert text == "-<0.01 pp"
    assert text not in ("-0", "-0 pp", "0 pp")


# --- ten_year_range: the VIEW default window on the mixed fixture ----------------------


def test_ten_year_range_mixed_dates_clamped_to_observed_span() -> None:
    # Latest OBSERVED period is the monthly policy 2026-08-01; ten years back
    # targets 2016-08-01, but the observed span starts 2024-01-01, so the
    # VIEW DEFAULT window clamps to ("2024-01-01", "2026-08-01").
    assert ten_year_range(mixed_usa_rows()) == ("2024-01-01", "2026-08-01")


def test_ten_year_range_full_window_when_history_long_enough() -> None:
    rows = [obs(period=f"{y}-01-01", value=2.0) for y in range(2010, 2027)]
    assert ten_year_range(rows) == ("2016-01-01", "2026-01-01")


def test_ten_year_range_feb29_target_clamps_to_day_28() -> None:
    rows = [obs(period="2010-01-01", value=1.0), obs(period="2024-02-29", value=2.0)]
    # 2024-02-29 minus ten years -> 2014-02-29 does not exist -> day 28.
    assert ten_year_range(rows) == ("2014-02-28", "2024-02-29")


def test_ten_year_range_clamped_and_null_tail_never_extends() -> None:
    short = [obs(period=f"{y}-01-01", value=2.0) for y in range(2020, 2026)]
    assert ten_year_range(short) == ("2020-01-01", "2025-01-01")
    with_null_tail = short + [
        obs(period="2026-01-01", value=None, missing_reason="wb_missing_value")
    ]
    assert ten_year_range(with_null_tail) == ("2020-01-01", "2025-01-01")
    assert ten_year_range([]) is None
    assert ten_year_range([obs(value=None, missing_reason="wb_missing_value")]) is None


# --- component-free fallback + purity ---------------------------------------------------


def test_text_summary_carries_headline_values_and_vintage() -> None:
    text = overview_text_summary(overview_cards(mixed_usa_rows(), INDICATOR_BY_ID))
    assert "**Real GDP growth**: 2.16 % per year (2025-01-01)" in text
    assert "**Consumer price inflation**: 2.5 % per year (2024-01-01)" in text
    assert "**Unemployment rate**: 5 % (2025-01-01)" in text
    assert "**Short-term policy rate**: 3.63 % per annum (2026-08-01)" in text
    assert "vintage 2026-01-25" in text
    assert "Nothing is imputed or zero-filled." in text


_PURITY_PROBE = """
import sys
import macropulse.views.overview
assert "macropulse.views.overview" in sys.modules
bad = sorted(m for m in sys.modules if m.split(".")[0] in {"streamlit", "plotly"})
assert not bad, f"impure import: {bad}"
print("PURE")
"""


def test_overview_module_imports_no_streamlit_or_plotly() -> None:
    # Source-level pin (the existing views.overview purity pattern) ...
    src = inspect.getsource(overview_mod)
    assert "import streamlit" not in src
    assert "import plotly" not in src
    # ... and a FRESH subprocess: the whole import chain stays component-free.
    repo_src = str(Path(__file__).resolve().parents[1] / "src")
    proc = subprocess.run(
        [sys.executable, "-c", _PURITY_PROBE],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "PYTHONPATH": repo_src},
    )
    assert proc.returncode == 0, proc.stderr
    assert "PURE" in proc.stdout
