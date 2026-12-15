"""U07 Research Lab — headless dashboard wiring (AppTest).

Runs ``app/dashboard.py`` headlessly via ``streamlit.testing.v1.AppTest`` over
an ISOLATED SYNTHETIC panel (every served row ``evidence_label="synthetic"``).
Every expectation is a HAND-DERIVED constant computed independently from the
served rows and the pinned contract strings — never read back from the wiring
or the pairing engine under test (this module does NOT import
``views.pairing.build_pair_sample``). The MockTransport / dash_env / _page /
_panel_handler / _fig / _download_spy pattern mirrors tests/test_indexed_views.py
and tests/test_comparison_views.py.

The acceptance pin (``test_research_lab_visible_count_equals_exported_rows``):
every scatter point maps to one auditable pair, and the visible scatter count
== the matched-pairs table row count == the exported CSV data-row count.

Panel shape (real catalog indicator ids; the pairing frequency comes from the
CATALOG, not the served ``frequency`` field):
  * unemployment_rate / cpi_inflation / gdp_real_growth — annual, all 5 economies.
    USA unemployment 2018 is a NULL row (x_missing); 2019-2024 observed.
  * policy_rate — monthly, USA only (the incompatible-frequency bridge case).
  * internet_users_pct / account_ownership_pct — annual waves 2021/2024, all 5
    economies covered (the cross-sectional financial-inclusion preset).
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import httpx
import pytest
import streamlit as st
import streamlit.runtime.media_file_manager as mfm
from streamlit.testing.v1 import AppTest

import macropulse.views.client as client_mod
import macropulse.views.fetch as fetch_mod
from macropulse.views.client import QueryServiceClient
from macropulse.views.labels import (
    CROSS_SECTION_NOTE,
    LAG_NOTE,
    PAIRING_NOTE,
)
from macropulse.views.naming import unit_display
from macropulse.views.summary import SUMMARY_PREAMBLE

DASHBOARD = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")

# --- the isolated synthetic panel -------------------------------------------

PANEL_COUNTRIES = ["BRA", "CHN", "DEU", "USA", "ZAF"]
COUNTRY_NAMES = {
    "BRA": "Brazil",
    "CHN": "China",
    "DEU": "Germany",
    "USA": "United States",
    "ZAF": "South Africa",
}

UNEMP = {
    "USA": {
        2018: None,
        2019: 4.0,
        2020: 8.0,
        2021: 5.0,
        2022: 3.5,
        2023: 3.6,
        2024: 4.0,
    },
    "BRA": {2019: 12.0, 2020: 14.0, 2021: 13.0, 2022: 9.0, 2023: 8.0, 2024: 7.5},
    "CHN": {2019: 5.0, 2020: 5.5, 2021: 5.1, 2022: 5.5, 2023: 5.2, 2024: 5.1},
    "DEU": {2019: 3.0, 2020: 3.8, 2021: 3.6, 2022: 3.0, 2023: 3.0, 2024: 3.2},
    "ZAF": {2019: 28.0, 2020: 29.0, 2021: 34.0, 2022: 33.0, 2023: 32.0, 2024: 33.0},
}
CPI = {
    "USA": {
        2018: 2.4,
        2019: 1.8,
        2020: 1.2,
        2021: 4.7,
        2022: 8.0,
        2023: 4.1,
        2024: 2.9,
    },
    "BRA": {2019: 3.7, 2020: 3.2, 2021: 8.3, 2022: 9.3, 2023: 4.6, 2024: 4.8},
    "CHN": {2019: 2.9, 2020: 2.5, 2021: 0.9, 2022: 2.0, 2023: 0.2, 2024: 0.5},
    "DEU": {2019: 1.4, 2020: 0.5, 2021: 3.1, 2022: 6.9, 2023: 5.9, 2024: 2.2},
    "ZAF": {2019: 4.1, 2020: 3.3, 2021: 4.6, 2022: 6.9, 2023: 5.4, 2024: 4.4},
}
GDP = {
    "USA": {2019: 2.3, 2020: -3.4, 2021: 5.9, 2022: 2.1, 2023: 2.5, 2024: 2.8},
    "BRA": {2019: 1.2, 2020: -3.9, 2021: 5.0, 2022: 2.9, 2023: 2.9, 2024: 3.0},
    "CHN": {2019: 6.0, 2020: 2.2, 2021: 8.4, 2022: 3.0, 2023: 5.2, 2024: 5.0},
    "DEU": {2019: 1.1, 2020: -3.7, 2021: 3.2, 2022: 1.8, 2023: -0.3, 2024: 0.2},
    "ZAF": {2019: 0.2, 2020: -6.4, 2021: 4.9, 2022: 2.0, 2023: 0.7, 2024: 1.0},
}
INTERNET = {
    "USA": {2021: 90.0, 2024: 93.0},
    "BRA": {2021: 80.0, 2024: 85.0},
    "CHN": {2021: 70.0, 2024: 76.0},
    "DEU": {2021: 88.0, 2024: 92.0},
    "ZAF": {2021: 60.0, 2024: 65.0},
}
ACCOUNT = {
    "USA": {2021: 95.0, 2024: 97.0},
    "BRA": {2021: 84.0, 2024: 88.0},
    "CHN": {2021: 80.0, 2024: 85.0},
    "DEU": {2021: 90.0, 2024: 93.0},
    "ZAF": {2021: 70.0, 2024: 75.0},
}

_META = {
    "unemployment_rate": ("Unemployment rate", "percent", "annual"),
    "cpi_inflation": ("Consumer price inflation", "percent_per_year", "annual"),
    "gdp_real_growth": ("Real GDP growth", "percent_per_year", "annual"),
    "policy_rate": ("Short-term policy rate", "percent_per_annum", "monthly"),
    "internet_users_pct": ("Internet users (% of population)", "percent", "annual"),
    "account_ownership_pct": (
        "Account ownership (% of adults)",
        "percent_of_adults",
        "annual",
    ),
}
PANEL_INDICATORS = [
    {
        "indicator_id": ind,
        "name": name,
        "unit": unit,
        "module": "synthetic",
        "frequency": freq,
        "seasonal_adjustment": "not_seasonally_adjusted",
        "fallback_status": "primary-and-fallback",
    }
    for ind, (name, unit, freq) in _META.items()
]


def _obs(ind, c, period, value, missing=None) -> dict:
    _name, unit, freq = _META[ind]
    return {
        "indicator_id": ind,
        "country_iso3": c,
        "period": period,
        "value": value,
        "unit": unit,
        "frequency": freq,
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": {
            "system": "synthetic",
            "code": "SYN",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": "2026-01-25T13:30:00Z",
        "retrieval_time": "2026-01-25T14:00:00Z",
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": missing,
    }


def _panel_rows() -> list[dict]:
    rows: list[dict] = []
    for c in PANEL_COUNTRIES:
        for y, v in UNEMP[c].items():
            rows.append(
                _obs(
                    "unemployment_rate",
                    c,
                    f"{y}-01-01",
                    v,
                    missing=None if v is not None else "synthetic_missing_value",
                )
            )
        for y, v in CPI[c].items():
            rows.append(_obs("cpi_inflation", c, f"{y}-01-01", v))
        for y, v in GDP[c].items():
            rows.append(_obs("gdp_real_growth", c, f"{y}-01-01", v))
        for y, v in INTERNET[c].items():
            rows.append(_obs("internet_users_pct", c, f"{y}-01-01", v))
        for y, v in ACCOUNT[c].items():
            rows.append(_obs("account_ownership_pct", c, f"{y}-01-01", v))
    # policy_rate: USA-only monthly, 2023 (4.01..4.12) and 2024 (5.01..5.12).
    for y, base in ((2023, 4.0), (2024, 5.0)):
        for m in range(1, 13):
            rows.append(_obs("policy_rate", "USA", f"{y}-{m:02d}-01", base + m * 0.01))
    return rows


def _panel_fixture():
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    return _panel_rows(), countries, PANEL_INDICATORS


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
    rows, countries, indicators = _panel_fixture()
    dash_env(_panel_handler(rows, countries, indicators, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    return at


def _fig(at: AppTest, key: str) -> dict:
    el = next(e for e in at.get("plotly_chart") if e.key == key)
    return json.loads(el.proto.spec)


def _chart_keys(at: AppTest) -> set[str]:
    return {e.key for e in at.get("plotly_chart")}


def _scatter_markers(fig: dict) -> list[dict]:
    return [t for t in fig["data"] if t.get("mode") == "markers"]


def _scatter_count(fig: dict) -> int:
    return sum(len(t["x"]) for t in _scatter_markers(fig))


def _caption_text(at: AppTest) -> str:
    return "\n".join(c.value or "" for c in at.caption)


def _info_text(at: AppTest) -> str:
    return "\n".join(i.value or "" for i in at.info)


def _markdown_text(at: AppTest) -> str:
    return "\n".join(m.value or "" for m in at.markdown)


_PAIRS_COLS = [
    "country_iso3",
    "x_period",
    "y_period",
    "x_value",
    "y_value",
    "x_unit",
    "y_unit",
    "x_vintage",
    "y_vintage",
    "x_evidence_label",
    "y_evidence_label",
    "x_quality_grade",
    "y_quality_grade",
]
_EXCL_COLS = ["country_iso3", "y_period", "x_period", "leg", "reason", "detail"]


def _pairs_df(at: AppTest):
    """The matched-pairs table (one row per scatter point). AppTest dataframes
    expose NO key in this Streamlit version, so it is identified by its exact
    13-column signature (unique across every tab)."""
    return next(df for df in at.dataframe if list(df.value.columns) == _PAIRS_COLS)


def _excl_df(at: AppTest):
    return next(df for df in at.dataframe if list(df.value.columns) == _EXCL_COLS)


_CSV_HEADER = (
    "country_iso3,x_period,y_period,x_value,y_value,x_unit,y_unit,x_vintage,"
    "y_vintage,x_evidence_label,y_evidence_label,x_quality_grade,y_quality_grade,"
    "x_transform,y_transform,lag_steps,frequency,mode,aggregation,"
    "x_aggregation_n,y_aggregation_n"
)


@contextmanager
def _download_spy(captured: list):
    """Spy on MediaFileManager.add DURING the run to capture the exact payload
    the wiring hands to st.download_button (the proto carries a media url, not
    bytes). Mirrors tests/test_indexed_views.py."""
    orig_add = mfm.MediaFileManager.add

    def spy_add(
        self,
        path_or_data,
        mimetype,
        coordinates,
        file_name=None,
        is_for_static_download=False,
    ):
        if is_for_static_download:
            captured.append(
                {"data": path_or_data, "mimetype": mimetype, "file_name": file_name}
            )
        return orig_add(
            self,
            path_or_data,
            mimetype,
            coordinates,
            file_name=file_name,
            is_for_static_download=is_for_static_download,
        )

    with mock.patch.object(mfm.MediaFileManager, "add", spy_add):
        yield


def _export_payload(at: AppTest):
    """Re-run with the spy active; return (csv_text, capture) for the pairs CSV."""
    captured: list = []
    with _download_spy(captured):
        at.run()
    assert not at.exception
    caps = [
        c for c in captured if (c["file_name"] or "").startswith("macropulse-pairs-")
    ]
    assert len(caps) == 1
    data = caps[0]["data"]
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    return data, caps[0]


def _pair_summary_markdown(at: AppTest) -> str:
    return next(m.value for m in at.markdown if "**Paired sample**" in (m.value or ""))


# --- wiring tests ------------------------------------------------------------


def test_research_lab_default_phillips_six_pairs(dash_env) -> None:
    """The default Research lab state is the Phillips preset (USA, time series,
    lag 0, level/level): 6 auditable pairs (2019-2024), the 2018 NULL X leg
    excluded. Summary-first, notes and caption render; the export button exists."""
    at = _run_panel(dash_env)
    assert at.radio(key="research-lab-mode").value == "Within-country time series"
    assert at.radio(key="research-lab-mode").options == [
        "Within-country time series",
        "Cross-sectional (one period)",
    ]
    assert at.selectbox(key="research-lab-x").value == "unemployment_rate"
    assert at.selectbox(key="research-lab-y").value == "cpi_inflation"
    assert at.selectbox(key="research-lab-economy").value == "USA"
    assert at.number_input(key="research-lab-lag").value == 0
    assert at.selectbox(key="research-lab-x-transform").value == "Level (raw)"
    assert at.selectbox(key="research-lab-y-transform").value == "Level (raw)"
    fig = _fig(at, "research-lab-chart")
    markers = _scatter_markers(fig)
    assert len(markers) == 1  # single economy -> one trace, no legend
    assert markers[0]["name"] == "USA"
    assert markers[0]["showlegend"] is False
    # hand-derived: X = unemployment 2019-2024, Y = cpi 2019-2024 (lag 0).
    assert markers[0]["x"] == [4.0, 8.0, 5.0, 3.5, 3.6, 4.0]
    assert markers[0]["y"] == [1.8, 1.2, 4.7, 8.0, 4.1, 2.9]
    assert _scatter_count(fig) == 6
    # lag 0 -> x_period == y_period on every point; 9-column audit customdata.
    for row in markers[0]["customdata"]:
        assert len(row) == 9
        assert row[0] == "USA"
        assert row[1] == row[2]
    assert markers[0]["customdata"][0][1] == "2019-01-01"
    assert markers[0]["customdata"][-1][2] == "2024-01-01"
    # matched-pairs table: one row per point.
    assert len(_pairs_df(at).value) == 6
    # summary FIRST, component-free, embeds the preamble + names the sample.
    summary = _pair_summary_markdown(at)
    assert summary.startswith(SUMMARY_PREAMBLE)
    assert "6 pairs" in summary
    assert PAIRING_NOTE in _caption_text(at)
    assert LAG_NOTE in _caption_text(at)
    assert "**Pairs** 6 pairs" in _caption_text(at)
    # axis titles carry the display units (independent naming function).
    assert unit_display("percent") in fig["layout"]["xaxis"]["title"]["text"]
    assert unit_display("percent_per_year") in fig["layout"]["yaxis"]["title"]["text"]
    assert "vs" in fig["layout"]["title"]["text"]
    assert at.get("download_button")


def test_research_lab_visible_count_equals_exported_rows(dash_env) -> None:
    """ACCEPTANCE: every scatter point maps to a unique auditable pair; the
    visible scatter count == the matched-pairs table rows == the exported CSV
    data rows. The CSV header is the exact pinned 21 columns; values full repr."""
    at = _run_panel(dash_env)
    fig = _fig(at, "research-lab-chart")
    visible = _scatter_count(fig)
    table_rows = len(_pairs_df(at).value)
    data, cap = _export_payload(at)
    lines = data.splitlines()
    assert lines[0] == _CSV_HEADER
    csv_rows = len(lines) - 1  # one data row per point, no exclusion rows
    assert visible == table_rows == csv_rows == 6
    assert cap["mimetype"] == "text/csv"
    assert cap["file_name"] == "macropulse-pairs-unemployment_rate-cpi_inflation.csv"
    # full-precision repr values travel; the 2019 pair is the first data row.
    assert lines[1].startswith("USA,2019-01-01,2019-01-01,4.0,1.8,")
    # every data row is a USA annual level/level lag-0 pair, synthetic evidence.
    for line in lines[1:]:
        fields = line.split(",")
        assert fields[0] == "USA"
        assert fields[13] == "level" and fields[14] == "level"
        assert fields[15] == "0" and fields[16] == "annual"
        assert fields[17] == "time_series"
        assert fields[9] == "synthetic" and fields[10] == "synthetic"


def test_research_lab_lag_one_exact_calendar_five_pairs(dash_env) -> None:
    """Positive lag k=1 pairs X at t-1 with Y at t on EXACT calendar keys: the
    2018 NULL X leg and the absent 2017 X row drop two Y periods -> 5 pairs
    (2020-2024). x_period is exactly one year before y_period (never row-index)."""
    at = _run_panel(dash_env)
    at.number_input(key="research-lab-lag").set_value(1).run()
    assert not at.exception
    fig = _fig(at, "research-lab-chart")
    assert _scatter_count(fig) == 5
    markers = _scatter_markers(fig)
    # Y = cpi 2020-2024, X = unemployment 2019-2023 (one year earlier).
    assert markers[0]["y"] == [1.2, 4.7, 8.0, 4.1, 2.9]
    assert markers[0]["x"] == [4.0, 8.0, 5.0, 3.5, 3.6]
    for row in markers[0]["customdata"]:
        x_year = int(row[1][:4])
        y_year = int(row[2][:4])
        assert y_year - x_year == 1
    assert markers[0]["customdata"][0][1] == "2019-01-01"
    assert markers[0]["customdata"][0][2] == "2020-01-01"
    assert len(_pairs_df(at).value) == 5
    assert "**Lag** k=1" in _caption_text(at)


def test_research_lab_cache_neutrality_zero_extra_requests(dash_env) -> None:
    """Mode, lag, transform, economy and Y window are pure client-side dimensions
    (NOT fetch cache keys) -> ZERO extra /observations requests. Only an X/Y
    indicator change fetches."""
    counts: dict = {}
    at = _run_panel(dash_env, counts)
    baseline = counts.get("observations", 0)
    assert baseline > 0
    at.number_input(key="research-lab-lag").set_value(1).run()
    assert not at.exception
    assert counts["observations"] == baseline
    at.selectbox(key="research-lab-x-transform").set_value(
        "Year-over-year % change"
    ).run()
    assert not at.exception
    assert counts["observations"] == baseline
    at.selectbox(key="research-lab-economy").set_value("BRA").run()
    assert not at.exception
    assert counts["observations"] == baseline
    at.selectbox(key="research-lab-start").set_value("2020-01-01").run()
    assert not at.exception
    assert counts["observations"] == baseline
    at.radio(key="research-lab-mode").set_value("Cross-sectional (one period)").run()
    assert not at.exception
    assert counts["observations"] == baseline  # mode switch costs no fetch
    # An X indicator change DOES fetch (a real cache-key dimension).
    at.selectbox(key="research-lab-x").set_value("gdp_real_growth").run()
    assert not at.exception
    assert counts["observations"] > baseline


def test_research_lab_incompatible_frequency_guard_no_chart(dash_env) -> None:
    """policy_rate (monthly) vs cpi_inflation (annual): without the documented
    aggregation the guard names BOTH indicators + frequencies, draws NO chart
    and offers NO export; the aggregation checkbox is present (annual side)."""
    at = _run_panel(dash_env)
    at.selectbox(key="research-lab-x").set_value("policy_rate").run()
    assert not at.exception
    assert at.selectbox(key="research-lab-y").value == "cpi_inflation"
    info = _info_text(at)
    assert "Incompatible frequencies" in info
    assert "policy_rate" in info and "monthly" in info
    assert "cpi_inflation" in info and "annual" in info
    assert "research-lab-chart" not in _chart_keys(at)
    # The guard offers NO research-lab export. Scoped to research-lab keys: U09
    # adds a legitimate Provenance-tab revision CSV export (rendered app-wide by
    # AppTest), so the invariant is "no RESEARCH-LAB download button", not "no
    # download button anywhere". The research-lab guard itself is unchanged.
    assert not [
        b for b in at.get("download_button") if (b.key or "").startswith("research-lab")
    ]
    assert at.checkbox(key="research-lab-aggregate") is not None
    assert at.checkbox(key="research-lab-aggregate").value is False


def test_research_lab_annual_mean_aggregation_two_pairs(dash_env) -> None:
    """Enabling the documented annual-mean aggregation bridges monthly policy
    rate to annual inflation: 2 pairs (2023/2024), each X the mean of 12 OBSERVED
    months (hand-derived 4.065 / 5.065), count disclosed; aggregation_note shown."""
    at = _run_panel(dash_env)
    at.selectbox(key="research-lab-x").set_value("policy_rate").run()
    assert not at.exception
    at.checkbox(key="research-lab-aggregate").check().run()
    assert not at.exception
    fig = _fig(at, "research-lab-chart")
    assert _scatter_count(fig) == 2
    markers = _scatter_markers(fig)
    assert markers[0]["x"] == [4.065, 5.065]  # mean of 4.01..4.12 / 5.01..5.12
    assert markers[0]["y"] == [4.1, 2.9]
    assert len(_pairs_df(at).value) == 2
    assert "Documented aggregation (annual_mean)" in _caption_text(at)
    assert "OBSERVED members" in _caption_text(at)
    assert "**Aggregation** annual_mean" in _caption_text(at)
    # the contributing member count travels on every pair + export row.
    data, _ = _export_payload(at)
    lines = data.splitlines()
    assert lines[0] == _CSV_HEADER
    assert len(lines) - 1 == 2
    for line in lines[1:]:
        fields = line.split(",")
        assert fields[18] == "annual_mean"
        assert fields[19] == "12"  # x_aggregation_n
    assert "4.065" in data and "5.065" in data


def test_research_lab_cross_section_preset_five_pairs(dash_env) -> None:
    """The financial-inclusion preset switches to cross-section: one pair per
    economy at the latest COMMON observed Y period (2024), lag forced to 0,
    multi-country legend, CROSS_SECTION_NOTE. Hand pins for all five economies."""
    at = _run_panel(dash_env)
    at.button(key="research-lab-preset-financial_inclusion").click().run()
    assert not at.exception
    assert at.radio(key="research-lab-mode").value == "Cross-sectional (one period)"
    assert at.selectbox(key="research-lab-x").value == "internet_users_pct"
    assert at.selectbox(key="research-lab-y").value == "account_ownership_pct"
    fig = _fig(at, "research-lab-chart")
    markers = _scatter_markers(fig)
    assert len(markers) == 5  # one trace per economy
    assert all(t["showlegend"] is True for t in markers)
    assert _scatter_count(fig) == 5
    by_country = {t["name"]: t for t in markers}
    hand = {
        "BRA": (85.0, 88.0),
        "CHN": (76.0, 85.0),
        "DEU": (92.0, 93.0),
        "USA": (93.0, 97.0),
        "ZAF": (65.0, 75.0),
    }
    for c, (xv, yv) in hand.items():
        assert by_country[c]["x"] == [xv]
        assert by_country[c]["y"] == [yv]
        assert by_country[c]["customdata"][0][2] == "2024-01-01"
        assert by_country[c]["customdata"][0][1] == "2024-01-01"  # lag forced 0
    assert CROSS_SECTION_NOTE in _caption_text(at)
    assert "cross-section 2024-01-01" in fig["layout"]["title"]["text"]
    assert len(_pairs_df(at).value) == 5
    assert len(_excl_df(at).value) == 0


def test_research_lab_zero_pair_window_honest_state(dash_env) -> None:
    """A Y window that admits only the 2018 NULL X leg yields ZERO pairs: an
    honest empty_pair_message (no chart), a header-only CSV (0 data rows), an
    empty pairs table and the exclusions named (x_missing + out_of_range)."""
    at = _run_panel(dash_env)
    at.selectbox(key="research-lab-start").set_value("2018-01-01").run()
    assert not at.exception
    at.selectbox(key="research-lab-end").set_value("2018-01-01").run()
    assert not at.exception
    assert "research-lab-chart" not in _chart_keys(at)
    info = _info_text(at)
    assert "No pairs" in info
    assert "0 auditable pairs" in info
    assert len(_pairs_df(at).value) == 0
    excl = _excl_df(at).value
    assert len(excl) == 7  # 1 x_missing @2018 + 6 out_of_range
    assert set(excl["reason"]) == {"x_missing", "out_of_range"}
    data, _ = _export_payload(at)
    lines = data.splitlines()
    assert lines[0] == _CSV_HEADER
    assert len(lines) - 1 == 0  # header-only, never a fabricated row
    # visible (0) == exported (0).
    assert len(_pairs_df(at).value) == len(lines) - 1


def test_research_lab_okun_preset_pp_change_hand_pin(dash_env) -> None:
    """The Okun preset: X real GDP growth (level), Y unemployment pp_change.
    5 pairs (2020-2024); hand pin 2021 X=5.9, Y=5.0-8.0=-3.0. The pp_change
    transform runs BEFORE pairing (2019 lacks a prior observed year -> excluded)."""
    at = _run_panel(dash_env)
    at.button(key="research-lab-preset-okun").click().run()
    assert not at.exception
    assert at.selectbox(key="research-lab-x").value == "gdp_real_growth"
    assert at.selectbox(key="research-lab-y").value == "unemployment_rate"
    assert at.selectbox(key="research-lab-y-transform").value == (
        "Percentage-point change (1 step)"
    )
    fig = _fig(at, "research-lab-chart")
    assert _scatter_count(fig) == 5
    markers = _scatter_markers(fig)
    assert markers[0]["x"] == [-3.4, 5.9, 2.1, 2.5, 2.8]
    assert markers[0]["y"] == [4.0, -3.0, -1.5, 0.10000000000000009, 0.3999999999999999]
    # 2021 hand pair: x_period == y_period (lag 0), X 5.9, Y -3.0.
    row2021 = next(r for r in markers[0]["customdata"] if r[2] == "2021-01-01")
    assert row2021[1] == "2021-01-01"
    assert len(_pairs_df(at).value) == 5


def test_research_lab_policy_preset_auto_aggregation(dash_env) -> None:
    """The policy-rate preset pre-checks the documented aggregation (monthly
    USA policy vs annual inflation), so it lands directly on the 2-pair annual
    sample rather than the incompatible guard."""
    at = _run_panel(dash_env)
    at.button(key="research-lab-preset-policy_rate").click().run()
    assert not at.exception
    assert at.selectbox(key="research-lab-x").value == "policy_rate"
    assert at.checkbox(key="research-lab-aggregate").value is True
    assert "research-lab-chart" in _chart_keys(at)
    assert _scatter_count(_fig(at, "research-lab-chart")) == 2
    assert "**Aggregation** annual_mean" in _caption_text(at)


def test_research_lab_phillips_preset_restores_default(dash_env) -> None:
    """After wandering, the Phillips preset restores the default 6-pair USA
    time-series sample (mode, indicators, transforms, lag, window all reset)."""
    at = _run_panel(dash_env)
    at.button(key="research-lab-preset-financial_inclusion").click().run()
    assert not at.exception
    at.button(key="research-lab-preset-phillips").click().run()
    assert not at.exception
    assert at.radio(key="research-lab-mode").value == "Within-country time series"
    assert at.selectbox(key="research-lab-x").value == "unemployment_rate"
    assert at.selectbox(key="research-lab-y").value == "cpi_inflation"
    assert at.selectbox(key="research-lab-economy").value == "USA"
    assert at.number_input(key="research-lab-lag").value == 0
    assert at.selectbox(key="research-lab-start").value == "(full range)"
    assert _scatter_count(_fig(at, "research-lab-chart")) == 6


def test_research_lab_synthetic_evidence_travels_never_laundered(dash_env) -> None:
    """Isolation directive: every served row is synthetic; the scatter audit
    customdata, the pairs table and the CSV all carry evidence_label='synthetic'
    on BOTH legs — never laundered into 'real'."""
    at = _run_panel(dash_env)
    fig = _fig(at, "research-lab-chart")
    for t in _scatter_markers(fig):
        for row in t["customdata"]:
            assert row[5] == "synthetic"  # x_evidence_label
            assert row[6] == "synthetic"  # y_evidence_label
    pairs = _pairs_df(at).value
    assert set(pairs["x_evidence_label"]) == {"synthetic"}
    assert set(pairs["y_evidence_label"]) == {"synthetic"}
    data, _ = _export_payload(at)
    for line in data.splitlines()[1:]:
        fields = line.split(",")
        assert fields[9] == "synthetic" and fields[10] == "synthetic"
    # the evidence vocabulary never carries a laundered 'real' label.
    assert ",real," not in data


def test_research_lab_transform_switch_cache_neutral(dash_env) -> None:
    """Switching the X transform to year-over-year recomputes client-side (no
    fetch) and the caption names the transform; the scatter still renders."""
    counts: dict = {}
    at = _run_panel(dash_env, counts)
    baseline = counts["observations"]
    at.selectbox(key="research-lab-x-transform").set_value(
        "Year-over-year % change"
    ).run()
    assert not at.exception
    assert counts["observations"] == baseline
    assert "Year-over-year % change" in _caption_text(at)
    assert "research-lab-chart" in _chart_keys(at)


def test_research_lab_mode_switch_notes_and_lag_semantics(dash_env) -> None:
    """Time-series shows the lag note and an effective lag control; cross-section
    forces lag 0 and shows the cross-section note. The mode radio keeps its
    identity across the switch (stable key)."""
    at = _run_panel(dash_env)
    assert LAG_NOTE in _caption_text(at)
    assert CROSS_SECTION_NOTE not in _caption_text(at)
    at.radio(key="research-lab-mode").set_value("Cross-sectional (one period)").run()
    assert not at.exception
    assert CROSS_SECTION_NOTE in _caption_text(at)
    # cross-section of unemployment vs cpi: latest common observed Y period 2024,
    # one pair per covered economy (all 5), lag forced 0.
    fig = _fig(at, "research-lab-chart")
    assert _scatter_count(fig) == 5
    for t in _scatter_markers(fig):
        assert t["customdata"][0][1] == t["customdata"][0][2] == "2024-01-01"
