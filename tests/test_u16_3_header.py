"""U16.3 Overview header status-line tests on ISOLATED SYNTHETIC fixtures.

``views.header.overview_status_line`` is a PURE view-model: one concise
line "{served} of {total} headline series · {providers} · freshness: {cue}".
Every expectation below is independently calculated from the fixture shapes
and the documented freshness convention (age in frequency steps from the
last OBSERVED period to the caller-chosen as_of; "lagging" at >= 2 steps,
FRESHNESS_LAG_STEPS = 2; FREQUENCY_STEP_MONTHS annual=12, monthly=1):

- served count: "4 of 4" when all four headline series are served, "3 of 4"
  when policy_rate is unavailable (unavailable cards are counted OUT, and a
  "single"-state card still counts as served);
- providers: human names ("World Bank", "FRED") joined " + " - NEVER raw
  field codes (world_bank / fred / indicator ids / series codes);
- freshness: "current" / "lagging" / "no data" via as_of, and "n/a" when
  as_of is None, no headline rows are served, or the frequency vocabulary
  is unknown (ValueError caught - never a fabricated state);
- purity: no streamlit / plotly at import (fresh subprocess).

Synthetic rows carry country_iso3 + retrieval_time + frequency, as the
freshness convention requires.
"""

from __future__ import annotations

import inspect
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import macropulse.views.header as header_mod
from macropulse.catalog import CATALOG
from macropulse.views.header import overview_status_line
from macropulse.views.overview import overview_cards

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


def policy_row(period: str, value: float | None, frequency: str = "monthly") -> dict:
    return obs(
        indicator_id="policy_rate",
        unit="percent_per_annum",
        frequency=frequency,
        source=dict(FRED_POLICY),
        period=period,
        value=value,
        vintage="2026-08-15",
        release_time="2026-08-15T13:30:00Z",
        retrieval_time="2026-08-15T14:00:00Z",
        missing_reason=None if value is not None else "wb_missing_value",
    )


def usa_rows() -> list[dict]:
    """All four headline series served. Latest OBSERVED periods:
    gdp 2026-01-01 (annual), cpi 2025-01-01 (annual), unemp 2026-01-01
    (annual), policy 2026-08-01 (monthly)."""
    return [
        obs(period="2025-01-01", value=3.9),
        obs(period="2026-01-01", value=2.16138195623856),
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
            value=2.0,
        ),
        obs(
            indicator_id="unemployment_rate",
            unit="percent",
            source=dict(WB_UNEMP),
            period="2025-01-01",
            value=4.5,
        ),
        obs(
            indicator_id="unemployment_rate",
            unit="percent",
            source=dict(WB_UNEMP),
            period="2026-01-01",
            value=5.01675279604836,
        ),
        policy_row("2026-07-01", 3.63),
        policy_row("2026-08-01", 3.63),
    ]


def bra_rows() -> list[dict]:
    """Three series served (latest 2025-01-01 each), NO policy_rate rows."""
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


def cards_for(rows: list[dict]) -> list[dict]:
    return overview_cards(rows, INDICATOR_BY_ID, CATALOG_BY_ID)


# --- served count + human provider names + current freshness --------------------------


def test_four_of_four_current_exact_line() -> None:
    # Independently calculated at as_of 2026-09-15 (age in frequency steps):
    # gdp 2026-01-01 annual: 8 months / 12 = 0.67 < 2 -> current
    # cpi 2025-01-01 annual: 20 / 12 = 1.67 < 2 -> current
    # unemp 2026-01-01 annual: 8 / 12 = 0.67 < 2 -> current
    # policy 2026-08-01 monthly: 1 / 1 = 1 < 2 -> current
    rows = usa_rows()
    line = overview_status_line(cards_for(rows), rows, date(2026, 9, 15))
    assert line == "4 of 4 headline series · World Bank + FRED · freshness: current"


def test_three_of_four_without_fred_when_policy_unavailable() -> None:
    # BRA: three annual series, latest 2025-01-01 -> 20/12 = 1.67 < 2 current.
    # policy_rate has NO rows -> unavailable card -> counted OUT of "3 of 4",
    # and FRED (its only provider) never appears.
    rows = bra_rows()
    line = overview_status_line(cards_for(rows), rows, date(2026, 9, 15))
    assert line == "3 of 4 headline series · World Bank · freshness: current"
    assert "FRED" not in line


def test_single_state_card_still_counts_as_served() -> None:
    rows = [obs(period="2026-01-01", value=2.16138195623856)]
    cards = cards_for(rows)
    assert cards[0]["state"] == "single"
    line = overview_status_line(cards, rows, date(2026, 9, 15))
    assert line == "1 of 4 headline series · World Bank · freshness: current"


# --- lagging / no data / n/a -------------------------------------------------------------


def test_lagging_when_policy_is_four_steps_old() -> None:
    # as_of 2026-12-16: policy 2026-08-01 monthly -> 4 months / 1 = 4 >= 2
    # -> lagging (any lagging series sets the cue). gdp/unemp 11/12 and cpi
    # 23/12 = 1.92 stay current, but the line must read "lagging".
    rows = usa_rows()
    line = overview_status_line(cards_for(rows), rows, date(2026, 12, 16))
    assert line == "4 of 4 headline series · World Bank + FRED · freshness: lagging"


def test_no_data_when_every_headline_row_is_null() -> None:
    rows = [dict(r, value=None, missing_reason="wb_missing_value") for r in usa_rows()]
    line = overview_status_line(cards_for(rows), rows, date(2026, 9, 15))
    assert line == "0 of 4 headline series · no served source · freshness: no data"


def test_na_when_as_of_is_none() -> None:
    rows = usa_rows()
    line = overview_status_line(cards_for(rows), rows, None)
    assert line == "4 of 4 headline series · World Bank + FRED · freshness: n/a"


def test_na_when_no_headline_rows_served() -> None:
    rows = [
        obs(
            indicator_id="account_ownership_pct",
            unit="percent_of_adults",
            period="2024-01-01",
            value=62.5,
        )
    ]
    line = overview_status_line(cards_for(rows), rows, date(2026, 9, 15))
    assert line == "0 of 4 headline series · no served source · freshness: n/a"
    empty = overview_status_line(cards_for([]), [], date(2026, 9, 15))
    assert empty == "0 of 4 headline series · no served source · freshness: n/a"


def test_na_when_frequency_unknown_valueerror_caught() -> None:
    # A "weekly" policy row makes freshness_summary raise ValueError; the
    # header catches it and reads "n/a" - never a fabricated state - while
    # the served count and providers stay honest (4 of 4, WB + FRED).
    rows = [
        dict(r, frequency="weekly") if r["indicator_id"] == "policy_rate" else r
        for r in usa_rows()
    ]
    line = overview_status_line(cards_for(rows), rows, date(2026, 9, 15))
    assert line == "4 of 4 headline series · World Bank + FRED · freshness: n/a"


# --- no raw field codes anywhere in the line ----------------------------------------------


def test_no_raw_field_codes_in_any_status_line() -> None:
    usa = usa_rows()
    bra = bra_rows()
    lines = [
        overview_status_line(cards_for(usa), usa, date(2026, 9, 15)),
        overview_status_line(cards_for(usa), usa, date(2026, 12, 16)),
        overview_status_line(cards_for(usa), usa, None),
        overview_status_line(cards_for(bra), bra, date(2026, 9, 15)),
        overview_status_line(cards_for([]), [], date(2026, 9, 15)),
    ]
    for line in lines:
        for raw in (
            "world_bank",
            "fred",
            "gdp_real_growth",
            "cpi_inflation",
            "unemployment_rate",
            "policy_rate",
            "NY.GDP.MKTP.KD.ZG",
            "FP.CPI.TOTL.ZG",
            "SL.UEM.TOTL.ZS",
            "FEDFUNDS",
        ):
            assert raw not in line, f"raw code {raw!r} leaked into {line!r}"
        assert " · " in line
        assert "headline series" in line
        assert "freshness: " in line


# --- purity: no streamlit / plotly at import -------------------------------------------------


_PURITY_PROBE = """
import sys
import macropulse.views.header
assert "macropulse.views.header" in sys.modules
bad = sorted(m for m in sys.modules if m.split(".")[0] in {"streamlit", "plotly"})
assert not bad, f"impure import: {bad}"
print("PURE")
"""


def test_header_module_imports_no_streamlit_or_plotly() -> None:
    src = inspect.getsource(header_mod)
    assert "import streamlit" not in src
    assert "import plotly" not in src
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
