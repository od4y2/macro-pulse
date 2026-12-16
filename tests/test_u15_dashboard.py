"""U15 headless dashboard wiring (AppTest.from_file, mocked synthetic service).

Verifies the Comparison-view U15 presentation over an ISOLATED SYNTHETIC panel
(evidence_label="synthetic"; no live API, no DB, no credentials):

- GDP levels (gdp_real_level): the relative-growth legend renders VERBATIM, the
  frozen U06 common-base index rebases USA+China to exactly 100 at the earliest
  eligible base, a non-base year matches the independent hand computation, and
  the per-economy coverage table maps every selected economy (source-NULL vs
  no-record gaps kept distinct). The indexed toggle is cache-neutral.
- International rates (policy_rate_international): indexed mode is correctly
  EXCLUDED (a policy instrument), the month-end time-convention caption renders,
  the source-verified pilot notes + per-economy definitions render (the DEU
  euro-area jurisdiction never spliced; BIS US is the target mid-point, not
  FEDFUNDS), and the coverage table carries the convention + gap per economy.

The real-data acceptance is scripts/u15_acceptance.py (main runs it post-import);
the engine math is pinned in test_indexed_views.py and the view helpers in
test_u15_gdp_levels.py / test_u15_international_rates.py. The MockTransport
pattern (dash_env, _panel_handler) mirrors tests/test_indexed_views.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import macropulse.views.client as client_mod
import macropulse.views.fetch as fetch_mod
from macropulse.views.client import QueryServiceClient
from macropulse.views.gdp_levels import GDP_RELATIVE_GROWTH_NOTE
from macropulse.views.international_rates import PILOT_NOTES

DASHBOARD = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")

PANEL_COUNTRIES = ["USA", "CHN", "DEU", "GBR"]
COUNTRY_NAMES = {
    "USA": "United States",
    "CHN": "China",
    "DEU": "Germany",
    "GBR": "United Kingdom",
}
GDP_YEARS = [1960, 1961, 1962, 1963, 1964]
# Independent served levels (constant LCU); the index math is computed from
# THESE in the assertions, never read back from the wiring under test.
GDP_LEVELS = {
    "USA": [1000.0, 1100.0, 1210.0, 1331.0, 1464.1],
    "CHN": [2000.0, 2200.0, 2420.0, 2662.0, 2928.2],
    "DEU": [3000.0, 3150.0, 3307.5, 3472.875, 3646.51875],
    "GBR": [4000.0, 4200.0, 4410.0, 4630.5, 4862.025],
}
RATE_MONTHS = ["2026-06-01", "2026-07-01", "2026-08-01"]
RATE_LEVELS = {
    "USA": [5.25, 5.25, 5.0],
    "CHN": [3.45, 3.45, 3.35],
    "DEU": [4.0, 4.0, 3.75],
    "GBR": [5.0, 5.0, 4.75],
}

GDP_META = {
    "indicator_id": "gdp_real_level",
    "name": "GDP (constant LCU)",
    "unit": "constant_local_currency",
    "module": "growth",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-only",
}
RATE_META = {
    "indicator_id": "policy_rate_international",
    "name": "Central bank policy rates (international)",
    "unit": "percent_per_annum",
    "module": "monetary",
    "frequency": "monthly",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-only",
}
PANEL_INDICATORS = [GDP_META, RATE_META]


def _gdp_obs(country: str, year: int, value: float) -> dict:
    return {
        "indicator_id": "gdp_real_level",
        "country_iso3": country,
        "period": f"{year}-01-01",
        "value": value,
        "unit": "constant_local_currency",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": {
            "system": "world_bank",
            "code": "NY.GDP.MKTP.KN",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": "2026-12-16T10:00:00Z",
        "retrieval_time": "2026-12-16T10:00:00Z",
        "vintage": "2026-12-16",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }


def _rate_obs(country: str, period: str, value: float) -> dict:
    return {
        "indicator_id": "policy_rate_international",
        "country_iso3": country,
        "period": period,
        "value": value,
        "unit": "percent_per_annum",
        "frequency": "monthly",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": {
            "system": "bis",
            "code": "WS_CBPOL",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": "2026-12-16T10:00:00Z",
        "retrieval_time": "2026-12-16T10:00:00Z",
        "vintage": "2026-12-16",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }


def _panel_rows() -> list[dict]:
    rows: list[dict] = []
    for c in PANEL_COUNTRIES:
        for y, v in zip(GDP_YEARS, GDP_LEVELS[c], strict=True):
            rows.append(_gdp_obs(c, y, v))
        for p, v in zip(RATE_MONTHS, RATE_LEVELS[c], strict=True):
            rows.append(_rate_obs(c, p, v))
    return rows


@pytest.fixture
def dash_env(monkeypatch):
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


def _panel_handler(rows, countries, indicators, counts):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/health":
            return httpx.Response(200, json={"status": "ok", "data_mode": "database"})
        if path == "/countries":
            return _page(countries, len(countries))
        if path == "/indicators":
            return _page(indicators, len(indicators))
        if path == "/observations":
            counts["observations"] = counts.get("observations", 0) + 1
            params = request.url.params
            selected = rows
            indicator_id = params.get("indicator_id")
            iso3 = params.get("country_iso3")
            if indicator_id:
                selected = [r for r in selected if r["indicator_id"] == indicator_id]
            if iso3:
                selected = [r for r in selected if r["country_iso3"] == iso3]
            return _page(selected, len(selected))
        return httpx.Response(404, text="not found")

    return handler


def _run_panel(dash_env, counts=None):
    counts = {} if counts is None else counts
    rows = _panel_rows()
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    dash_env(_panel_handler(rows, countries, PANEL_INDICATORS, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    return at


def _indicator_box(at: AppTest):
    return next(s for s in at.selectbox if s.label == "Indicator")


def _select_indicator(at: AppTest, indicator_id: str) -> None:
    _indicator_box(at).set_value(indicator_id).run()
    assert not at.exception


def _set_countries(at: AppTest, countries: list[str]) -> None:
    at.multiselect(key="comparison-countries").set_value(countries).run()
    assert not at.exception


def _indexed_mode(at: AppTest) -> None:
    at.radio(key="comparison-value-mode").set_value("Indexed (base = 100)").run()
    assert not at.exception


def _raw_mode(at: AppTest) -> None:
    at.radio(key="comparison-value-mode").set_value("Raw values").run()
    assert not at.exception


def _fig(at: AppTest, key: str) -> dict:
    el = next(e for e in at.get("plotly_chart") if e.key == key)
    return json.loads(el.proto.spec)


def _chart_keys(at: AppTest) -> set[str]:
    return {e.key for e in at.get("plotly_chart")}


def _analytical(fig: dict) -> list[dict]:
    return [
        t
        for t in fig["data"]
        if t.get("mode") == "lines" and t.get("hoverinfo") != "skip"
    ]


def _caption_text(at: AppTest) -> str:
    return "\n".join(c.value or "" for c in at.caption)


def _info_text(at: AppTest) -> str:
    return "\n".join(i.value or "" for i in at.info)


def _markdown_text(at: AppTest) -> str:
    return "\n".join(m.value or "" for m in at.markdown)


def _coverage_df(at: AppTest, marker_col: str):
    """The U15 coverage dataframe, identified by a unique display column."""
    return next(df for df in at.dataframe if marker_col in list(df.value.columns))


# --- GDP levels --------------------------------------------------------------


def test_gdp_relative_growth_note_renders_verbatim(dash_env) -> None:
    at = _run_panel(dash_env)
    _select_indicator(at, "gdp_real_level")
    # The legend is the EXACT contract string (word-for-word), below every view.
    assert GDP_RELATIVE_GROWTH_NOTE in _caption_text(at)
    assert "MUST NOT be compared across countries as economy size" in _caption_text(at)


def test_gdp_indexed_base_both_100_and_hand_pins(dash_env) -> None:
    at = _run_panel(dash_env)
    _select_indicator(at, "gdp_real_level")
    _set_countries(at, ["USA", "CHN"])
    _indexed_mode(at)
    sb = at.selectbox(key="comparison-index-base-gdp_real_level")
    assert sb.value == "1960-01-01"  # earliest eligible common base
    assert sb.options == [f"{y}-01-01" for y in GDP_YEARS]
    fig = _fig(at, "comparison-view-chart")
    assert fig["layout"]["yaxis"]["title"]["text"] == "Index (1960-01-01 = 100)"
    analytical = _analytical(fig)
    assert sorted(t["name"] for t in analytical) == ["CHN", "USA"]
    base = {c: GDP_LEVELS[c][0] for c in ("USA", "CHN")}
    for t in analytical:
        c = t["name"]
        assert t["x"] == [f"{y}-01-01" for y in GDP_YEARS]
        assert t["y"][0] == 100.0  # base period EXACTLY 100
        # every non-base year matches the independent 100*GDP/GDPbase calc.
        for i, y in enumerate(GDP_YEARS):
            expected = 100.0 if i == 0 else 100.0 * GDP_LEVELS[c][i] / base[c]
            assert t["y"][i] == expected
        assert all(len(row) == 4 for row in t["customdata"])
    assert "Base 1960-01-01 (= 100): USA 1000.0 · CHN 2000.0" in _caption_text(at)


def test_gdp_coverage_table_maps_selected_economies(dash_env) -> None:
    at = _run_panel(dash_env)
    _select_indicator(at, "gdp_real_level")
    _set_countries(at, ["USA", "CHN"])
    df = _coverage_df(at, "Observed years").value
    assert list(df["Country"]) == ["USA", "CHN"]
    assert list(df["Source"]) == ["NY.GDP.MKTP.KN", "NY.GDP.MKTP.KN"]
    assert list(df["Unit"]) == ["constant_local_currency"] * 2
    assert list(df["Observed years"]) == [5, 5]
    assert list(df["First observed"]) == ["1960-01-01"] * 2
    assert list(df["Last observed"]) == ["1964-01-01"] * 2
    # No source-NULL or no-record gaps in this fully-observed synthetic panel.
    assert list(df["Missing (source NULL)"]) == [0, 0]
    assert list(df["No record (grid gap)"]) == [0, 0]


def test_gdp_indexed_toggle_cache_neutral(dash_env) -> None:
    counts: dict = {}
    at = _run_panel(dash_env, counts)
    _select_indicator(at, "gdp_real_level")
    _set_countries(at, ["USA", "CHN"])
    baseline = counts.get("observations", 0)
    assert baseline > 0
    _indexed_mode(at)
    assert counts.get("observations", 0) == baseline
    at.selectbox(key="comparison-index-base-gdp_real_level").set_value(
        "1962-01-01"
    ).run()
    assert not at.exception
    assert counts.get("observations", 0) == baseline
    _raw_mode(at)
    assert counts.get("observations", 0) == baseline


# --- International rates -----------------------------------------------------


def test_rate_indexed_mode_excluded_policy_instrument(dash_env) -> None:
    at = _run_panel(dash_env)
    _select_indicator(at, "policy_rate_international")
    _indexed_mode(at)
    info = _info_text(at)
    assert "Indexed mode is unavailable for policy_rate_international" in info
    assert "policy interest rate that can sit at or near zero" in info
    assert "comparison-view-chart" not in _chart_keys(at)
    # Raw mode is one click away and restores the chart.
    _raw_mode(at)
    assert "comparison-view-chart" in _chart_keys(at)


def test_rate_convention_caption_and_pilot_notes(dash_env) -> None:
    at = _run_panel(dash_env)
    _select_indicator(at, "policy_rate_international")
    _set_countries(at, ["USA", "CHN", "DEU"])
    _raw_mode(at)
    caps = _caption_text(at)
    # Every panel economy is month-end -> the homogeneous convention caption.
    assert "Month-end (end of period)" in caps
    assert "for every selected economy (BIS WS_CBPOL TITLE)" in caps
    # The verified pilot caveats render verbatim.
    for note in PILOT_NOTES:
        assert note in caps
    assert "ends 1998-12" in caps  # DEU discontinuation


def test_rate_definition_notes_never_spliced_and_bis_us_distinct(dash_env) -> None:
    at = _run_panel(dash_env)
    _select_indicator(at, "policy_rate_international")
    _set_countries(at, ["USA", "CHN", "DEU"])
    _raw_mode(at)
    md = _markdown_text(at)
    # DEU: the euro-area (ECB) jurisdiction is documented, NEVER spliced.
    assert "NEVER spliced into the DE series" in md
    assert "European Central Bank" in md
    assert "applicable jurisdiction from 1999-01" in md
    # USA: BIS is the target-range mid-point, distinct from FEDFUNDS.
    assert "target-range mid-point" in md
    assert "FEDFUNDS" in md
    assert "never interchangeable" in md


def test_rate_coverage_table_convention_and_gap(dash_env) -> None:
    at = _run_panel(dash_env)
    _select_indicator(at, "policy_rate_international")
    _set_countries(at, ["USA", "CHN", "DEU"])
    _raw_mode(at)
    df = _coverage_df(at, "Ref area").value
    assert list(df["Country"]) == ["USA", "CHN", "DEU"]
    assert list(df["Ref area"]) == ["US", "CN", "DE"]
    assert list(df["Convention"]) == ["Month-end (end of period)"] * 3
    assert list(df["Source-verified"]) == ["yes", "yes", "yes"]
    assert list(df["Observed months"]) == [3, 3, 3]
    # The DEU registry gap (discontinuation at euro adoption) is carried.
    deu_gap = df[df["Country"] == "DEU"].iloc[0]["Gap"]
    assert "1998-12" in deu_gap
    assert "never spliced" in deu_gap
