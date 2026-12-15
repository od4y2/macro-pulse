"""U06 Indexed Comparison — figure pins and headless dashboard wiring.

Phase 1 pins ``line_chart``'s ``indexed_base`` extension: the default
(``indexed_base=None``) figure stays byte-identical to the verified
U04.1/U05 raw pin, and indexed mode adds the RAW value as a fourth
customdata column with an "index:"/"raw:" hovertemplate. The builder never
transforms values — indexed ys are computed upstream (views.indexing) and
pass through untouched; gaps/bridges/isolated markers/display modes operate
on indexed ys exactly as on raw ones.

Phase 2 runs the dashboard headlessly via ``streamlit.testing.v1.AppTest``
over an ISOLATED SYNTHETIC panel (evidence_label="synthetic"). Every
expectation is calculated independently from the served rows and the
pinned contract strings — never read back from the wiring under test. The
MockTransport pattern (dash_env, _page, _panel_handler, _fig) mirrors
tests/test_comparison_views.py and tests/test_display_modes.py.

The panel deliberately includes the three indexed guard cases on REAL
catalog indicator ids: a zero base (internet_users_pct 2011 BRA/CHN = 0),
a no-common-base selection (mobile_subscriptions_per100 BRA all-NULL), and
ineligible indicators (gdp_real_growth growth, unemployment_rate rate,
policy_rate USA-only).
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
from macropulse.views.charts import (
    CONNECT_ALL_NOTE,
    DISPLAY_MODE_LABELS,
    line_chart,
)
from macropulse.views.client import QueryServiceClient

# --- phase 1: line_chart indexed_base figure pins -----------------------------


def _raw_trace(country: str, xs: list, ys: list, unit: str = "percent_of_adults"):
    """A raw trace shaped like assembly.chart_traces (no raw_value key)."""
    return {
        "country": country,
        "xs": xs,
        "ys": ys,
        "unit": unit,
        "hover": [
            {
                "vintage": "2026-01-25",
                "evidence_label": "synthetic",
                "quality_grade": "ungraded",
                "missing_reason": None if y is not None else "synthetic_missing_value",
            }
            for y in ys
        ],
    }


def _indexed_trace(country: str, xs: list, raw: list, indexed: list):
    """An indexed trace shaped like indexing.indexed_chart_traces: ys are the
    INDEXED values, hover carries raw_value alongside provenance."""
    return {
        "country": country,
        "xs": xs,
        "ys": indexed,
        "unit": "percent_of_adults",
        "hover": [
            {
                "vintage": "2026-01-25",
                "evidence_label": "synthetic",
                "quality_grade": "ungraded",
                "missing_reason": None if r is not None else "synthetic_missing_value",
                "raw_value": r,
            }
            for r in raw
        ],
    }


def test_line_chart_default_figure_identity_with_indexed_base_none() -> None:
    """indexed_base=None (explicit) == the default call: byte-identical JSON.
    This is the raw-mode pin — the U04.1/U05 default figure is unchanged."""
    xs = ["2011-01-01", "2012-01-01", "2014-01-01"]
    ys = [60.0, None, 64.0]
    traces = [_raw_trace("BRA", xs, ys), _raw_trace("CHN", xs, [70.0, None, 74.0])]
    default = line_chart(traces, "T", "U")
    explicit_none = line_chart(traces, "T", "U", indexed_base=None)
    assert default.to_plotly_json() == explicit_none.to_plotly_json()
    # The default hovertemplate/customdata are the exact U05 three-column form.
    t0 = default.to_plotly_json()["data"][0]
    assert t0["hovertemplate"] == (
        "%{x}<br>value: %{y}<br>"
        "vintage: %{customdata[0]}<br>"
        "evidence: %{customdata[1]}<br>"
        "quality: %{customdata[2]}"
        "<extra>%{fullData.name}</extra>"
    )
    assert all(len(row) == 3 for row in t0["customdata"])


def test_line_chart_raw_trace_ignores_raw_value_when_indexed_base_none() -> None:
    """A trace that happens to carry raw_value still draws the raw three-column
    figure when indexed_base is None (the key is only read in indexed mode)."""
    xs = ["2011-01-01", "2014-01-01"]
    tr = _indexed_trace("BRA", xs, [80.0, 100.0], [100.0, 125.0])
    fig = line_chart([tr], "T", "U", indexed_base=None)
    t0 = fig.to_plotly_json()["data"][0]
    assert all(len(row) == 3 for row in t0["customdata"])
    assert "value: %{y}" in t0["hovertemplate"]
    assert "raw:" not in t0["hovertemplate"]


def test_line_chart_indexed_hover_adds_raw_fourth_column() -> None:
    xs = ["2011-01-01", "2012-01-01", "2014-01-01"]
    raw = [80.0, None, 100.0]
    indexed = [100.0, None, 125.0]
    tr = _indexed_trace("BRA", xs, raw, indexed)
    fig = line_chart([tr], "T", "Index (2011-01-01 = 100)", indexed_base="2011-01-01")
    j = fig.to_plotly_json()
    t0 = j["data"][0]
    assert t0["hovertemplate"] == (
        "%{x}<br>index: %{y}<br>"
        "raw: %{customdata[3]}<br>"
        "vintage: %{customdata[0]}<br>"
        "evidence: %{customdata[1]}<br>"
        "quality: %{customdata[2]}"
        "<extra>%{fullData.name}</extra>"
    )
    # ys pass through untouched (the builder never transforms).
    assert t0["y"] == [100.0, None, 125.0]
    # customdata: 4 columns; the fourth is the RAW value repr (missing named).
    assert t0["customdata"][0] == ["2026-01-25", "synthetic", "ungraded", "80.0"]
    assert t0["customdata"][1] == [
        "2026-01-25",
        "synthetic",
        "ungraded",
        "missing (synthetic_missing_value)",
    ]
    assert t0["customdata"][2] == ["2026-01-25", "synthetic", "ungraded", "100.0"]


def test_line_chart_indexed_missing_raw_without_reason_named() -> None:
    tr = _indexed_trace(
        "BRA", ["2011-01-01", "2012-01-01"], [80.0, None], [100.0, None]
    )
    tr["hover"][1]["missing_reason"] = None
    fig = line_chart([tr], "T", "U", indexed_base="2011-01-01")
    t0 = fig.to_plotly_json()["data"][0]
    assert t0["customdata"][1][3] == "missing (no reason recorded)"


def test_line_chart_indexed_gaps_and_isolated_markers_invariant() -> None:
    """The observed structure is invariant under indexing: an isolated point
    (both grid neighbours missing) still gets its marker; gaps stay None."""
    xs = ["2011-01-01", "2012-01-01", "2013-01-01", "2014-01-01", "2015-01-01"]
    raw = [None, None, 80.0, None, None]
    indexed = [None, None, 100.0, None, None]
    tr = _indexed_trace("BRA", xs, raw, indexed)
    fig = line_chart([tr], "T", "U", indexed_base="2011-01-01")
    j = fig.to_plotly_json()
    # analytical line keeps every served period with None gaps.
    analytical = [
        t
        for t in j["data"]
        if t.get("mode") == "lines" and t.get("hoverinfo") != "skip"
    ]
    assert analytical[0]["y"] == [None, None, 100.0, None, None]
    # the isolated observed point (index 2) gets an explicit marker trace.
    markers = [t for t in j["data"] if t.get("mode") == "markers"]
    assert any(t["x"] == ["2013-01-01"] and t["y"] == [100.0] for t in markers)
    # its customdata carries the raw value too.
    iso = next(t for t in markers if t["x"] == ["2013-01-01"])
    assert iso["customdata"][0][3] == "80.0"


def test_line_chart_indexed_connect_all_bridges_on_indexed_ys() -> None:
    xs = ["2011-01-01", "2012-01-01", "2014-01-01"]
    raw = [80.0, None, 100.0]
    indexed = [100.0, None, 125.0]
    tr = _indexed_trace("BRA", xs, raw, indexed)
    fig = line_chart(
        [tr], "T", "U", display_mode="connect_all", indexed_base="2011-01-01"
    )
    j = fig.to_plotly_json()
    bridges = [
        t
        for t in j["data"]
        if t.get("mode") == "lines"
        and t.get("hoverinfo") == "skip"
        and len(t.get("x", [])) == 2
    ]
    assert len(bridges) == 1
    assert bridges[0]["y"] == [100.0, 125.0]  # bridge joins indexed endpoints


def test_line_chart_indexed_all_display_modes_build() -> None:
    xs = ["2011-01-01", "2012-01-01", "2014-01-01"]
    tr = _indexed_trace("BRA", xs, [80.0, None, 100.0], [100.0, None, 125.0])
    for label in DISPLAY_MODE_LABELS.values():
        from macropulse.views.charts import display_mode_for_label

        mode = display_mode_for_label(label)
        fig = line_chart([tr], "T", "U", display_mode=mode, indexed_base="2011-01-01")
        assert fig.to_plotly_json()["data"]


def test_line_chart_indexed_multi_country_focus_and_bands() -> None:
    xs = ["2011-01-01", "2014-01-01", "2020-01-01", "2024-01-01"]
    bra = _indexed_trace(
        "BRA", xs, [80.0, 84.0, 90.0, 96.0], [100.0, 105.0, 112.5, 120.0]
    )
    chn = _indexed_trace(
        "CHN",
        xs,
        [70.0, 74.0, 80.0, 88.0],
        [100.0, 105.71428571428571, 114.28571428571429, 125.71428571428571],
    )
    fig = line_chart(
        [bra, chn],
        "T · indexed (base 2011-01-01 = 100)",
        "Index (2011-01-01 = 100)",
        focus="BRA",
        x_range=("2011-01-01", "2024-01-01"),
        indexed_base="2011-01-01",
    )
    j = fig.to_plotly_json()
    assert j["layout"]["yaxis"]["title"]["text"] == "Index (2011-01-01 = 100)"
    assert j["layout"]["xaxis"]["range"] == ["2011-01-01", "2024-01-01"]
    # focus direct label present.
    assert any(a.get("text") == "BRA" for a in j["layout"].get("annotations", []))
    # every analytical trace carries 4-column customdata.
    for t in j["data"]:
        if t.get("mode") == "lines" and t.get("hoverinfo") != "skip":
            assert all(len(row) == 4 for row in t["customdata"])


# --- phase 2: headless dashboard wiring (AppTest over a mocked synthetic panel) ---

DASHBOARD = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")

PANEL_COUNTRIES = ["BRA", "CHN", "DEU", "USA"]
COUNTRY_INDEX = {c: i for i, c in enumerate(PANEL_COUNTRIES)}
COUNTRY_NAMES = {
    "BRA": "Brazil",
    "CHN": "China",
    "DEU": "Germany",
    "USA": "United States",
}
ACCOUNT_WAVES = (2011, 2014, 2017, 2021, 2024)
ACCOUNT_GRID = [
    "2011-01-01",
    "2012-01-01",
    "2014-01-01",
    "2017-01-01",
    "2021-01-01",
    "2024-01-01",
]

ACCOUNT_META = {
    "indicator_id": "account_ownership_pct",
    "name": "Account ownership (% of adults)",
    "unit": "percent_of_adults",
    "module": "digital-inclusion",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}
INTERNET_META = {
    "indicator_id": "internet_users_pct",
    "name": "Internet users (% of population)",
    "unit": "percent",
    "module": "digital-inclusion",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}
MOBILE_META = {
    "indicator_id": "mobile_subscriptions_per100",
    "name": "Mobile subscriptions (per 100 people)",
    "unit": "per_100_people",
    "module": "digital-inclusion",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}
GDP_META = {
    "indicator_id": "gdp_real_growth",
    "name": "Real GDP growth",
    "unit": "percent_per_year",
    "module": "growth",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}
UNEMP_META = {
    "indicator_id": "unemployment_rate",
    "name": "Unemployment rate",
    "unit": "percent",
    "module": "labor",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}
POLICY_META = {
    "indicator_id": "policy_rate",
    "name": "Short-term policy rate",
    "unit": "percent_per_annum",
    "module": "monetary",
    "frequency": "monthly",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}
PANEL_INDICATORS = [
    ACCOUNT_META,
    INTERNET_META,
    MOBILE_META,
    GDP_META,
    UNEMP_META,
    POLICY_META,
]


def _obs(**overrides: object) -> dict:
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


def _panel_rows() -> list[dict]:
    rows: list[dict] = []
    # account: 5 observed waves per country + a NULL 2012 source gap.
    # values 60 + idx*10 + wave_i (U05 shape): BRA 60..64, CHN 70..74,
    # DEU 80..84, USA 90..94. Base 2011: BRA 60, CHN 70, DEU 80.
    for c in PANEL_COUNTRIES:
        for i, y in enumerate(ACCOUNT_WAVES):
            rows.append(
                _obs(
                    country_iso3=c,
                    period=f"{y}-01-01",
                    value=60.0 + COUNTRY_INDEX[c] * 10 + i,
                )
            )
        rows.append(
            _obs(
                country_iso3=c,
                period="2012-01-01",
                value=None,
                missing_reason="synthetic_missing_value",
            )
        )
    # internet: 2011 BRA/CHN are ZERO (ineligible base), DEU/USA positive;
    # 2014/2017 all positive. Eligible common bases start at 2014.
    internet_vals = {
        "2011-01-01": {"BRA": 0.0, "CHN": 0.0, "DEU": 5.0, "USA": 8.0},
        "2014-01-01": {"BRA": 10.0, "CHN": 60.0, "DEU": 20.0, "USA": 30.0},
        "2017-01-01": {"BRA": 20.0, "CHN": 70.0, "DEU": 30.0, "USA": 40.0},
    }
    for p, vals in internet_vals.items():
        for c in PANEL_COUNTRIES:
            rows.append(
                _obs(
                    indicator_id="internet_users_pct",
                    country_iso3=c,
                    period=p,
                    value=vals[c],
                    unit="percent",
                )
            )
    # mobile: BRA has ONLY NULL rows (no observed value) -> a BRA+CHN
    # selection has no common observed period -> no eligible base.
    for c in PANEL_COUNTRIES:
        for y in (2014, 2017, 2021):
            if c == "BRA":
                rows.append(
                    _obs(
                        indicator_id="mobile_subscriptions_per100",
                        country_iso3=c,
                        period=f"{y}-01-01",
                        value=None,
                        unit="per_100_people",
                        missing_reason="synthetic_missing_value",
                    )
                )
            else:
                rows.append(
                    _obs(
                        indicator_id="mobile_subscriptions_per100",
                        country_iso3=c,
                        period=f"{y}-01-01",
                        value=50.0 + COUNTRY_INDEX[c],
                        unit="per_100_people",
                    )
                )
    # gdp: ineligible growth series, all observed 2021-2024.
    for c in PANEL_COUNTRIES:
        for y in range(2021, 2025):
            rows.append(
                _obs(
                    indicator_id="gdp_real_growth",
                    country_iso3=c,
                    period=f"{y}-01-01",
                    value=2.0 + COUNTRY_INDEX[c],
                    unit="percent_per_year",
                )
            )
    # unemployment: ineligible rate, all observed 2021-2024.
    for c in PANEL_COUNTRIES:
        for y in range(2021, 2025):
            rows.append(
                _obs(
                    indicator_id="unemployment_rate",
                    country_iso3=c,
                    period=f"{y}-01-01",
                    value=5.0 + COUNTRY_INDEX[c],
                    unit="percent",
                )
            )
    # policy: USA-only monthly (ineligible rate + no common base).
    for m, val in ((6, 3.5), (7, 3.6), (8, 3.63)):
        rows.append(
            _obs(
                indicator_id="policy_rate",
                country_iso3="USA",
                period=f"2026-{m:02d}-01",
                value=val,
                unit="percent_per_annum",
                frequency="monthly",
            )
        )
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


def _json_analytical(fig: dict) -> list[dict]:
    return [
        t
        for t in fig["data"]
        if t.get("mode") == "lines" and t.get("hoverinfo") != "skip"
    ]


def _caption_text(at: AppTest) -> str:
    return "\n".join(c.value or "" for c in at.caption)


def _info_text(at: AppTest) -> str:
    return "\n".join(i.value or "" for i in at.info)


def _indicator_box(at: AppTest):
    return next(s for s in at.selectbox if s.label == "Indicator")


def _matrix_dfs(at: AppTest, countries: list[str]) -> list:
    """Every dataframe shaped period+countries (the comparison matrices).

    AppTest dataframes expose NO ``key`` in this Streamlit version (every
    ``df.key`` is None), so the indexed vs raw matrix is identified by render
    POSITION, not key: the dashboard draws the indexed matrix FIRST (above the
    raw comparison matrix), the raw matrix LAST. In Raw mode there is exactly
    one such matrix; in Indexed mode exactly two. The VALUES are then asserted
    independently - position only selects which table is which.
    """
    cols = ["period", *countries]
    return [df for df in at.dataframe if list(df.value.columns) == cols]


def _raw_matrix_df(at: AppTest, countries: list[str]):
    """The RAW comparison matrix renders LAST (below the indexed matrix)."""
    return _matrix_dfs(at, countries)[-1]


def _indexed_matrix_df(at: AppTest, countries: list[str]):
    """The INDEXED matrix renders FIRST (above the raw comparison matrix)."""
    return _matrix_dfs(at, countries)[0]


@contextmanager
def _download_spy(captured: list):
    """Capture exactly what the dashboard passes to ``st.download_button``.

    AppTest tears down its mock Runtime after each run (``Runtime._instance``
    is reset to None), and this Streamlit version's download_button proto
    carries a media ``url`` rather than the payload bytes. So spy on
    ``MediaFileManager.add`` DURING the run: a static download
    (``is_for_static_download=True``) records the data/mimetype/file_name the
    wiring actually handed to the button - a faithful payload assertion, not
    a read-back of the function under test.
    """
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


def _indexed_mode(at: AppTest) -> None:
    at.radio(key="comparison-value-mode").set_value("Indexed (base = 100)").run()
    assert not at.exception


def test_dashboard_value_mode_radio_default_raw_and_identity(dash_env) -> None:
    at = _run_panel(dash_env)
    radio = at.radio(key="comparison-value-mode")
    assert radio.value == "Raw values"
    assert radio.options == ["Raw values", "Indexed (base = 100)"]
    # default line figure is the raw U05 figure (3 analytical traces, raw ys).
    fig = _fig(at, "comparison-view-chart")
    assert [t["name"] for t in _json_analytical(fig)] == ["BRA", "CHN", "DEU"]
    bra = next(t for t in _json_analytical(fig) if t["name"] == "BRA")
    assert bra["y"] == [60.0, None, 61.0, 62.0, 63.0, 64.0]
    assert all(len(row) == 3 for row in bra["customdata"])
    # no indexed matrix / export in raw mode (exactly one comparison matrix).
    assert len(_matrix_dfs(at, ["BRA", "CHN", "DEU"])) == 1
    # Scope to the INDEXED export: raw comparison mode renders none. (U07's
    # Research lab pairs export is a separate feature with its own stable key.)
    assert not [
        b for b in at.get("download_button") if b.key == "comparison-indexed-export"
    ]


def test_dashboard_indexed_base_default_and_hand_pins(dash_env) -> None:
    at = _run_panel(dash_env)
    _indexed_mode(at)
    # base selectbox: every eligible common base, earliest default.
    sb = at.selectbox(key="comparison-index-base-account_ownership_pct")
    assert sb.options == [
        "2011-01-01",
        "2014-01-01",
        "2017-01-01",
        "2021-01-01",
        "2024-01-01",
    ]
    assert sb.value == "2011-01-01"
    # base-value caption (independently calculated: BRA 60, CHN 70, DEU 80).
    assert "Base 2011-01-01 (= 100): BRA 60.0 · CHN 70.0 · DEU 80.0" in _caption_text(
        at
    )
    assert "I(t) = 100 × X(t) / X(base)" in _caption_text(at)
    fig = _fig(at, "comparison-view-chart")
    assert fig["layout"]["yaxis"]["title"]["text"] == "Index (2011-01-01 = 100)"
    assert "indexed (base 2011-01-01 = 100)" in fig["layout"]["title"]["text"]
    analytical = _json_analytical(fig)
    assert [t["name"] for t in analytical] == ["BRA", "CHN", "DEU"]
    xs = ACCOUNT_GRID
    for t in analytical:
        assert t["x"] == xs
        # base period (index 0) is EXACTLY 100.0 for every country.
        assert t["y"][0] == 100.0
        # 2012 NULL stays None (gap preserved under indexing).
        assert t["y"][1] is None
        assert all(len(row) == 4 for row in t["customdata"])
    # hand pins: 2024 (index 5) = 100 * raw2024 / base2011.
    bra = next(t for t in analytical if t["name"] == "BRA")
    chn = next(t for t in analytical if t["name"] == "CHN")
    deu = next(t for t in analytical if t["name"] == "DEU")
    assert bra["y"][5] == 100.0 * 64.0 / 60.0  # 106.66666666666667
    assert chn["y"][5] == 100.0 * 74.0 / 70.0  # 105.71428571428571
    assert deu["y"][5] == 100.0 * 84.0 / 80.0  # 105.0
    # raw value travels in customdata fourth column (BRA 2024 raw 64.0).
    assert bra["customdata"][5][3] == "64.0"
    assert bra["customdata"][1][3] == "missing (synthetic_missing_value)"


def test_dashboard_indexed_alternative_base_recomputes(dash_env) -> None:
    at = _run_panel(dash_env)
    _indexed_mode(at)
    at.selectbox(key="comparison-index-base-account_ownership_pct").set_value(
        "2014-01-01"
    ).run()
    assert not at.exception
    assert "Base 2014-01-01 (= 100): BRA 61.0 · CHN 71.0 · DEU 81.0" in _caption_text(
        at
    )
    fig = _fig(at, "comparison-view-chart")
    analytical = _json_analytical(fig)
    bra = next(t for t in analytical if t["name"] == "BRA")
    # 2014 is index 2 in ACCOUNT_GRID -> base period now exactly 100.0.
    assert bra["y"][2] == 100.0
    # 2024 recomputed from the NEW base: 100 * 64 / 61.
    assert bra["y"][5] == 100.0 * 64.0 / 61.0
    assert fig["layout"]["yaxis"]["title"]["text"] == "Index (2014-01-01 = 100)"


def test_dashboard_indexed_zero_base_moves_default_to_alternative(dash_env) -> None:
    """internet_users_pct: 2011 BRA/CHN are zero -> ineligible; the default
    base moves to the first strictly-positive common base (2014)."""
    at = _run_panel(dash_env)
    _indicator_box(at).set_value("internet_users_pct").run()
    assert not at.exception
    at.multiselect(key="comparison-countries").set_value(["BRA", "CHN"]).run()
    assert not at.exception
    _indexed_mode(at)
    sb = at.selectbox(key="comparison-index-base-internet_users_pct")
    assert sb.options == ["2014-01-01", "2017-01-01"]  # 2011 excluded (zero base)
    assert sb.value == "2014-01-01"
    assert "Base 2014-01-01 (= 100): BRA 10.0 · CHN 60.0" in _caption_text(at)
    fig = _fig(at, "comparison-view-chart")
    bra = next(t for t in _json_analytical(fig) if t["name"] == "BRA")
    # The served grid starts at the 2011 ZERO observation (indexed 0), not at
    # the base; the common base 2014 is index 1.
    assert bra["x"] == ["2011-01-01", "2014-01-01", "2017-01-01"]
    assert bra["y"][0] == 0.0  # 2011 observed zero -> indexed 0 (not the base)
    assert bra["y"][1] == 100.0  # 2014 is the common base
    assert bra["y"][2] == 100.0 * 20.0 / 10.0  # 2017 -> 200.0


def test_dashboard_indexed_ineligible_growth_series_guard(dash_env) -> None:
    at = _run_panel(dash_env)
    _indicator_box(at).set_value("gdp_real_growth").run()
    assert not at.exception
    _indexed_mode(at)
    assert "Indexed mode is unavailable for gdp_real_growth" in _info_text(at)
    assert "already a transformed growth series" in _info_text(at)
    assert "comparison-view-chart" not in _chart_keys(at)
    # raw tables still render; switching back to Raw restores the chart.
    assert _raw_matrix_df(at, ["BRA", "CHN", "DEU"]) is not None
    at.radio(key="comparison-value-mode").set_value("Raw values").run()
    assert not at.exception
    assert "comparison-view-chart" in _chart_keys(at)


def test_dashboard_indexed_ineligible_rate_guard(dash_env) -> None:
    at = _run_panel(dash_env)
    _indicator_box(at).set_value("unemployment_rate").run()
    assert not at.exception
    _indexed_mode(at)
    assert "Indexed mode is unavailable for unemployment_rate" in _info_text(at)
    assert "labor-market rate" in _info_text(at)
    assert "comparison-view-chart" not in _chart_keys(at)


def test_dashboard_indexed_no_common_base_guard(dash_env) -> None:
    """mobile_subscriptions_per100: BRA has only NULL rows -> a BRA+CHN
    selection shares no observed period -> no eligible base, explicit state."""
    at = _run_panel(dash_env)
    _indicator_box(at).set_value("mobile_subscriptions_per100").run()
    assert not at.exception
    at.multiselect(key="comparison-countries").set_value(["BRA", "CHN"]).run()
    assert not at.exception
    _indexed_mode(at)
    assert "No common base period" in _info_text(at)
    assert "BRA, CHN" in _info_text(at)
    assert "comparison-view-chart" not in _chart_keys(at)
    assert "comparison-index-base-mobile_subscriptions_per100" not in {
        s.key for s in at.selectbox
    }


def test_dashboard_indexed_switch_back_to_raw_figure_identity(dash_env) -> None:
    at = _run_panel(dash_env)
    raw_fig = _fig(at, "comparison-view-chart")
    _indexed_mode(at)
    assert _fig(at, "comparison-view-chart") != raw_fig  # indexed differs
    at.radio(key="comparison-value-mode").set_value("Raw values").run()
    assert not at.exception
    # Switching back to Raw reproduces the EXACT original raw figure.
    assert _fig(at, "comparison-view-chart") == raw_fig
    assert len(_matrix_dfs(at, ["BRA", "CHN", "DEU"])) == 1


def test_dashboard_indexed_raw_tables_byte_identical(dash_env) -> None:
    at = _run_panel(dash_env)
    countries = ["BRA", "CHN", "DEU"]
    raw_matrix = _raw_matrix_df(at, countries).value
    raw_freshness = at.dataframe[-1].value
    _indexed_mode(at)
    # The RAW matrix + freshness tables are unchanged under indexed mode.
    assert _raw_matrix_df(at, countries).value.equals(raw_matrix)
    assert at.dataframe[-1].value.equals(raw_freshness)
    # The indexed matrix is a SEPARATE table (renders above the raw matrix);
    # in Indexed mode there are exactly two period+countries matrices.
    assert len(_matrix_dfs(at, countries)) == 2
    idx = _indexed_matrix_df(at, countries).value
    assert list(idx.columns) == ["period", *countries]
    # base period row: every country exactly "100.0".
    base_row = idx[idx["period"] == "2011-01-01"].iloc[0]
    for c in countries:
        assert base_row[c] == "100.0"
    # 2012 NULL named missing, never zero/blank.
    null_row = idx[idx["period"] == "2012-01-01"].iloc[0]
    for c in countries:
        assert null_row[c] == "missing (synthetic_missing_value)"
    # BRA 2024 indexed repr.
    r2024 = idx[idx["period"] == "2024-01-01"].iloc[0]
    assert r2024["BRA"] == repr(100.0 * 64.0 / 60.0)


def test_dashboard_indexed_export_button_labeled(dash_env) -> None:
    at = _run_panel(dash_env)
    captured: list = []
    with _download_spy(captured):
        _indexed_mode(at)
    # Scope to the INDEXED export button and payload: U07's Research lab pairs
    # export is a separate feature (own key + filename), not the indexed export.
    buttons = [
        b for b in at.get("download_button") if b.key == "comparison-indexed-export"
    ]
    assert len(buttons) == 1
    b = buttons[0]
    assert b.key == "comparison-indexed-export"
    assert b.label == "Download indexed CSV (base 2011-01-01)"
    # The payload the wiring handed to st.download_button (captured during the
    # run) carries raw + indexed + base disclosure columns, the right filename
    # and mime type.
    indexed_caps = [
        c for c in captured if (c["file_name"] or "").startswith("macropulse-indexed-")
    ]
    assert len(indexed_caps) == 1
    assert indexed_caps[0]["mimetype"] == "text/csv"
    assert indexed_caps[0]["file_name"] == (
        "macropulse-indexed-account_ownership_pct-base-2011-01-01.csv"
    )
    data = indexed_caps[0]["data"]
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    header = data.splitlines()[0]
    assert header == (
        "indicator_id,country_iso3,period,raw_value,indexed_value,"
        "base_period,base_value,unit,missing_reason,vintage,evidence_label,quality_grade"
    )
    assert "2011-01-01" in data
    assert "account_ownership_pct" in data
    # base row indexed exactly 100.0; the 2012 source gap named missing.
    assert ",2011-01-01,60.0,100.0,2011-01-01,60.0," in data
    assert "missing (synthetic_missing_value)" in data


def test_dashboard_indexed_cache_neutrality_zero_extra_requests(dash_env) -> None:
    counts: dict = {}
    at = _run_panel(dash_env, counts)
    baseline = counts.get("observations", 0)
    assert baseline > 0
    _indexed_mode(at)
    assert counts.get("observations", 0) == baseline  # toggle costs no fetch
    at.selectbox(key="comparison-index-base-account_ownership_pct").set_value(
        "2017-01-01"
    ).run()
    assert not at.exception
    assert counts.get("observations", 0) == baseline  # base change costs no fetch
    at.radio(key="comparison-value-mode").set_value("Raw values").run()
    assert not at.exception
    assert counts.get("observations", 0) == baseline  # switch back costs no fetch


def test_dashboard_indexed_value_mode_stable_across_views(dash_env) -> None:
    at = _run_panel(dash_env)
    _indexed_mode(at)
    # bar/heatmap stay raw; the value-mode selection survives the switch.
    for label in ("Common-period bar", "Country-by-time heatmap", "Line"):
        at.radio(key="comparison-view").set_value(label).run()
        assert not at.exception
        assert at.radio(key="comparison-value-mode").value == "Indexed (base = 100)"
    # back on Line, indexed is active again with the same base.
    assert (
        at.selectbox(key="comparison-index-base-account_ownership_pct").value
        == "2011-01-01"
    )
    fig = _fig(at, "comparison-view-chart")
    assert fig["layout"]["yaxis"]["title"]["text"] == "Index (2011-01-01 = 100)"


def test_dashboard_indexed_display_modes_apply(dash_env) -> None:
    at = _run_panel(dash_env)
    _indexed_mode(at)
    at.selectbox(key="chart-display-mode").set_value("Connect All Observations").run()
    assert not at.exception
    fig = _fig(at, "comparison-view-chart")
    bridges = [
        t
        for t in fig["data"]
        if t.get("mode") == "lines"
        and t.get("hoverinfo") == "skip"
        and len(t.get("x", [])) == 2
    ]
    assert bridges  # bridges drawn on indexed ys
    assert CONNECT_ALL_NOTE in _caption_text(at)
    at.selectbox(key="chart-display-mode").set_value("Observed Points").run()
    assert not at.exception
    fig = _fig(at, "comparison-view-chart")
    assert all(
        t.get("mode") == "markers" for t in fig["data"] if t.get("hoverinfo") != "skip"
    )
