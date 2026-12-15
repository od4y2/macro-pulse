"""U04.1 chart display-mode tests: a view-only visualization preference.

All inputs are ISOLATED SYNTHETIC fixtures (evidence_label="synthetic",
never presented as observed). Expectations are independently calculated
from each fixture's shape (data skill), never read back from the code
under test. The acceptance shape is the Findex survey grid: 66 annual
periods 1960-2025 with values ONLY in 2011/2014/2017/2021/2024.

Layers covered:
- pure ``assembly.bridge_pairs`` (the connect_all endpoint set) tested as
  data, including its partition with ``connected_observed_pairs``;
- the mode vocabulary (keys, exact UI labels, unknown-input rejection);
- ``views.charts.line_chart`` in all three modes: Observed Points (markers
  only, full grid kept), Continuous Segments (default; identical to the
  verified pre-U04.1 figure), Connect All Observations (analytical traces
  unchanged PLUS separate dashed visual-only bridges between genuine
  observed endpoints - never interpolation, never NULL replacement, never
  extension beyond the first/last observation, no hover, no legend);
- the BRA survey acceptance (5 markers / 0 bridges / 4 dashed bridges);
- monthly, quarterly, dense, single, all-missing and empty shapes;
- headless dashboard wiring (AppTest.from_file) over a mocked synthetic
  service: selector identity + default, mode switches, persistence across
  reruns / country / indicator / cross-tab interaction, tables unchanged,
  and ZERO extra API requests on a mode switch.
"""

from __future__ import annotations

import json
from itertools import pairwise
from pathlib import Path

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import macropulse.views.client as client_mod
import macropulse.views.fetch as fetch_mod
from macropulse.views.assembly import (
    bridge_pairs,
    chart_traces,
    connected_observed_pairs,
    default_chart_range,
    grid_span,
)
from macropulse.views.charts import (
    CONNECT_ALL_NOTE,
    DISPLAY_MODE_LABELS,
    DISPLAY_MODES,
    display_mode_for_label,
    line_chart,
)
from macropulse.views.client import QueryServiceClient
from macropulse.views.theme import (
    ACCENT,
    BRIDGE_DASH,
    BRIDGE_WIDTH,
    COUNTRY_COLORS,
)

DASHBOARD = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")

SURVEY_YEARS = (2011, 2014, 2017, 2021, 2024)
GRID_START, GRID_END = 1960, 2025
N_PERIODS = GRID_END - GRID_START + 1  # 66
N_OBSERVED = len(SURVEY_YEARS)  # 5
N_GAPS = N_PERIODS - N_OBSERVED  # 61
# Independently calculated survey indices on the 1960-2025 grid.
SURVEY_INDICES = tuple(y - GRID_START for y in SURVEY_YEARS)  # (51,54,57,61,64)
SURVEY_BRIDGE_PAIRS = [(51, 54), (54, 57), (57, 61), (61, 64)]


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


def survey_fixture(country: str = "USA") -> list[dict]:
    """66 annual rows 1960-2025; values only in the five survey years."""
    rows = []
    for year in range(GRID_START, GRID_END + 1):
        if year in SURVEY_YEARS:
            rows.append(
                obs(
                    country_iso3=country,
                    period=f"{year}-01-01",
                    value=60.0 + (year - 2011),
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


def dense_fixture(country: str = "USA") -> list[dict]:
    """Ten consecutive observed annual periods 2015-2024 (no gaps)."""
    return [
        obs(country_iso3=country, period=f"{y}-01-01", value=float(y - 2000))
        for y in range(2015, 2025)
    ]


def monthly_fixture() -> list[dict]:
    """12 monthly periods of 2024; observed Jan/Apr/May/Dec only.

    Independently calculated: observed indices (0, 3, 4, 11); the
    consecutive-observed pair is (3, 4); bridge pairs are (0, 3) and
    (4, 11) - endpoints 2024-01-01->2024-04-01 and 2024-05-01->2024-12-01.
    """
    observed = {1: 1.0, 4: 4.0, 5: 5.0, 12: 12.0}
    return [
        obs(
            period=f"2024-{m:02d}-01",
            frequency="monthly",
            value=observed.get(m),
            missing_reason=None if m in observed else "wb_missing_value",
        )
        for m in range(1, 13)
    ]


def quarterly_fixture() -> list[dict]:
    """8 quarterly periods 2023Q1-2024Q4; observed 2023Q1/2023Q4/2024Q3.

    Independently calculated: observed indices (0, 3, 6); bridge pairs
    (0, 3) and (3, 6); no consecutive observed pair.
    """
    periods = [
        "2023-01-01",
        "2023-04-01",
        "2023-07-01",
        "2023-10-01",
        "2024-01-01",
        "2024-04-01",
        "2024-07-01",
        "2024-10-01",
    ]
    observed = {"2023-01-01": 1.0, "2023-10-01": 2.0, "2024-07-01": 3.0}
    return [
        obs(
            period=p,
            frequency="quarterly",
            value=observed.get(p),
            missing_reason=None if p in observed else "wb_missing_value",
        )
        for p in periods
    ]


def leading_trailing_fixture() -> list[dict]:
    """Annual 2000-2004: NULL, 2.0, NULL, 4.0, NULL.

    The only bridge is (1, 3); nothing may extend to index 0 or 4.
    """
    values = [None, 2.0, None, 4.0, None]
    return [
        obs(
            period=f"{2000 + i}-01-01",
            value=v,
            missing_reason=None if v is not None else "wb_missing_value",
        )
        for i, v in enumerate(values)
    ]


def all_missing_fixture() -> list[dict]:
    return [
        obs(period=f"{y}-01-01", value=None, missing_reason="wb_missing_value")
        for y in range(GRID_START, GRID_END + 1)
    ]


def _analytical(fig):
    """Full-grid line traces (the analytical series, never a bridge)."""
    return [t for t in fig.data if t.mode == "lines" and t.hoverinfo != "skip"]


def _bridges(fig):
    """Visual-only bridge traces: 2-point lines with hover skipped."""
    return [
        t
        for t in fig.data
        if t.mode == "lines" and t.hoverinfo == "skip" and len(t.x) == 2
    ]


def _markers(fig):
    return [t for t in fig.data if t.mode == "markers"]


# --- pure bridge_pairs (tested as data) -----------------------------------------


def test_bridge_pairs_dense_annual_empty() -> None:
    ys = chart_traces(dense_fixture(), ["USA"])[0]["ys"]
    assert bridge_pairs(ys) == []


def test_bridge_pairs_survey_waves_exact_indices() -> None:
    ys = chart_traces(survey_fixture(), ["USA"])[0]["ys"]
    assert bridge_pairs(ys) == SURVEY_BRIDGE_PAIRS


def test_bridge_pairs_single_gap() -> None:
    assert bridge_pairs([1.0, None, 3.0]) == [(0, 2)]


def test_bridge_pairs_multiple_consecutive_missing_one_pair() -> None:
    # A run of three missing periods yields ONE bridge between the two
    # genuine endpoints - never one bridge per missing period.
    assert bridge_pairs([1.0, None, None, None, 5.0]) == [(0, 4)]


def test_bridge_pairs_leading_trailing_nulls_no_extension() -> None:
    ys = chart_traces(leading_trailing_fixture(), ["USA"])[0]["ys"]
    assert bridge_pairs(ys) == [(1, 3)]


def test_bridge_pairs_single_observation_empty() -> None:
    assert bridge_pairs([None, 7.0, None]) == []


def test_bridge_pairs_all_missing_empty() -> None:
    assert bridge_pairs([None] * 66) == []


def test_bridge_pairs_empty_input() -> None:
    assert bridge_pairs([]) == []


def test_bridge_pairs_mixed_dense_and_gaps() -> None:
    # Dense runs produce no bridges; only the missing intervals do.
    assert bridge_pairs([1.0, 2.0, None, 4.0, 5.0, None, None, 8.0]) == [
        (1, 3),
        (4, 7),
    ]


def test_bridge_pairs_partition_consecutive_observed_pairs() -> None:
    # Invariant: analytical pairs + bridge pairs partition ALL consecutive
    # observed pairs, and never overlap. The analytical rule is unchanged.
    for fixture in (survey_fixture(), monthly_fixture(), quarterly_fixture()):
        ys = chart_traces(fixture, ["USA"])[0]["ys"]
        observed = [i for i, y in enumerate(ys) if y is not None]
        every_pair = list(pairwise(observed))
        analytical = connected_observed_pairs(ys)
        bridges = bridge_pairs(ys)
        assert sorted(analytical + bridges) == every_pair
        assert not set(analytical) & set(bridges)


# --- mode vocabulary -------------------------------------------------------------


def test_display_mode_vocabulary_order_and_labels() -> None:
    assert DISPLAY_MODES == ("observed_points", "continuous_segments", "connect_all")
    assert list(DISPLAY_MODE_LABELS.values()) == [
        "Observed Points",
        "Continuous Segments",
        "Connect All Observations",
    ]
    assert set(DISPLAY_MODE_LABELS) == set(DISPLAY_MODES)


def test_display_mode_for_label_roundtrip() -> None:
    for key, label in DISPLAY_MODE_LABELS.items():
        assert display_mode_for_label(label) == key


def test_display_mode_for_label_unknown_raises() -> None:
    with pytest.raises(ValueError, match="unknown display-mode label"):
        display_mode_for_label("Connect Everything")


def test_line_chart_unknown_mode_raises() -> None:
    traces = chart_traces(survey_fixture(), ["USA"])
    with pytest.raises(ValueError, match="unknown display mode"):
        line_chart(traces, "t", "u", display_mode="interpolate")


# --- Continuous Segments (default): identical to the verified behavior -----------


def test_default_mode_is_continuous_segments_identical_figure() -> None:
    traces = chart_traces(survey_fixture(), ["USA"])
    default = line_chart(traces, "t", "u")
    explicit = line_chart(traces, "t", "u", display_mode="continuous_segments")
    assert default.to_plotly_json() == explicit.to_plotly_json()


def test_continuous_segments_survey_matches_pinned_rule() -> None:
    traces = chart_traces(survey_fixture(), ["USA"])
    assert connected_observed_pairs(traces[0]["ys"]) == []
    fig = line_chart(traces, "t", "u", display_mode="continuous_segments")
    assert len(_analytical(fig)) == 1
    assert _analytical(fig)[0].connectgaps is False
    assert len(_analytical(fig)[0].x) == N_PERIODS
    assert len(_bridges(fig)) == 0
    assert len(_markers(fig)) == 1
    assert len(_markers(fig)[0].x) == N_OBSERVED
    assert len(fig.data) == 2  # analytical line + isolated markers, nothing else


def test_continuous_segments_dense_single_line_no_markers() -> None:
    fig = line_chart(
        chart_traces(dense_fixture(), ["USA"]),
        "t",
        "u",
        display_mode="continuous_segments",
    )
    assert len(fig.data) == 1
    assert fig.data[0].mode == "lines"
    assert fig.data[0].connectgaps is False
    assert _bridges(fig) == []
    assert _markers(fig) == []


# --- Observed Points: markers only, full grid preserved --------------------------


def test_observed_points_markers_only_no_lines() -> None:
    fig = line_chart(
        chart_traces(survey_fixture(), ["USA"]),
        "t",
        "u",
        display_mode="observed_points",
    )
    assert len(fig.data) == 1
    assert all(t.mode == "markers" for t in fig.data)
    assert _analytical(fig) == []
    assert _bridges(fig) == []


def test_observed_points_full_grid_none_preserved() -> None:
    fig = line_chart(
        chart_traces(survey_fixture(), ["USA"]),
        "t",
        "u",
        display_mode="observed_points",
    )
    t = fig.data[0]
    assert len(t.x) == N_PERIODS
    assert sum(1 for y in t.y if y is None) == N_GAPS
    assert sum(1 for y in t.y if y is not None) == N_OBSERVED
    assert 0.0 not in t.y  # gaps stay None, never zero-filled
    # Values are raw, exactly as served (no rounding).
    observed = {x: y for x, y in zip(t.x, t.y, strict=True) if y is not None}
    assert observed == {f"{y}-01-01": 60.0 + (y - 2011) for y in SURVEY_YEARS}


def test_observed_points_hover_provenance_preserved() -> None:
    fixture = survey_fixture()
    fig = line_chart(
        chart_traces(fixture, ["USA"]), "t", "u", display_mode="observed_points"
    )
    t = fig.data[0]
    assert len(t.customdata) == N_PERIODS
    for row, o in zip(t.customdata, fixture, strict=True):
        assert list(row) == [o["vintage"], o["evidence_label"], o["quality_grade"]]
    assert "vintage" in t.hovertemplate
    assert "evidence" in t.hovertemplate
    assert "quality" in t.hovertemplate


def test_observed_points_no_duplicate_isolated_traces() -> None:
    # Every observed point is already marked on the single per-country
    # trace; no separate isolated-marker duplicate may appear.
    rows = survey_fixture("USA") + survey_fixture("BRA") + survey_fixture("MEX")
    traces = chart_traces(rows, ["USA", "BRA", "MEX"])
    fig = line_chart(traces, "t", "u", display_mode="observed_points")
    assert len(fig.data) == len(traces) == 3


def test_observed_points_marker_count_equals_observed() -> None:
    fig = line_chart(
        chart_traces(survey_fixture(), ["USA"]),
        "t",
        "u",
        display_mode="observed_points",
    )
    marked = sum(1 for y in fig.data[0].y if y is not None)
    assert marked == N_OBSERVED == 5


def test_observed_points_colors_and_legend() -> None:
    rows = survey_fixture("USA") + survey_fixture("BRA")
    fig = line_chart(
        chart_traces(rows, ["USA", "BRA"]), "t", "u", display_mode="observed_points"
    )
    for t in fig.data:
        assert t.marker.color == COUNTRY_COLORS[t.name]
        assert t.showlegend is True
    # Single-series chart: brand accent, no legend entry (nothing compared).
    single = line_chart(
        chart_traces(survey_fixture(), ["USA"]),
        "t",
        "u",
        display_mode="observed_points",
    )
    assert single.data[0].marker.color == ACCENT
    assert single.data[0].showlegend is False


def test_observed_points_dense_and_all_missing() -> None:
    dense = line_chart(
        chart_traces(dense_fixture(), ["USA"]), "t", "u", display_mode="observed_points"
    )
    assert len(dense.data) == 1
    assert sum(1 for y in dense.data[0].y if y is not None) == 10
    missing = line_chart(
        chart_traces(all_missing_fixture(), ["USA"]),
        "t",
        "u",
        display_mode="observed_points",
    )
    assert len(missing.data) == 1
    assert all(y is None for y in missing.data[0].y)


# --- Connect All Observations: analytical unchanged + visual-only bridges --------


def test_connect_all_analytical_line_identical_to_default() -> None:
    traces = chart_traces(survey_fixture(), ["USA"])
    default = line_chart(traces, "t", "u")
    connected = line_chart(traces, "t", "u", display_mode="connect_all")
    assert (
        _analytical(connected)[0].to_plotly_json()
        == _analytical(default)[0].to_plotly_json()
    )


def test_connect_all_isolated_markers_identical_to_default() -> None:
    traces = chart_traces(survey_fixture(), ["USA"])
    default = line_chart(traces, "t", "u")
    connected = line_chart(traces, "t", "u", display_mode="connect_all")
    assert (
        _markers(connected)[0].to_plotly_json() == _markers(default)[0].to_plotly_json()
    )


def test_connect_all_bridge_count_matches_bridge_pairs() -> None:
    traces = chart_traces(survey_fixture(), ["USA"])
    fig = line_chart(traces, "t", "u", display_mode="connect_all")
    assert len(_bridges(fig)) == len(bridge_pairs(traces[0]["ys"])) == 4


def test_connect_all_bridges_two_genuine_endpoints() -> None:
    traces = chart_traces(survey_fixture(), ["USA"])
    t = traces[0]
    fig = line_chart(traces, "t", "u", display_mode="connect_all")
    bridges = _bridges(fig)
    assert len(bridges) == len(SURVEY_BRIDGE_PAIRS)
    for bridge, (i, j) in zip(bridges, SURVEY_BRIDGE_PAIRS, strict=True):
        assert list(bridge.x) == [t["xs"][i], t["xs"][j]]
        assert list(bridge.y) == [t["ys"][i], t["ys"][j]]
        assert all(y is not None for y in bridge.y)  # genuine endpoints only
        assert len(bridge.x) == 2  # no fabricated intermediate point


def test_connect_all_bridge_style() -> None:
    traces = chart_traces(survey_fixture(), ["USA"])
    fig = line_chart(traces, "t", "u", display_mode="connect_all")
    analytical_color = _analytical(fig)[0].line.color
    for bridge in _bridges(fig):
        assert bridge.line.dash == BRIDGE_DASH == "dash"
        assert bridge.line.width == BRIDGE_WIDTH
        assert bridge.line.color == analytical_color  # series color preserved
        assert bridge.connectgaps is False


def test_connect_all_bridges_no_hover_no_legend() -> None:
    traces = chart_traces(survey_fixture(), ["USA"])
    fig = line_chart(traces, "t", "u", display_mode="connect_all")
    for bridge in _bridges(fig):
        assert bridge.hoverinfo == "skip"
        assert bridge.showlegend is False
        assert bridge.customdata is None  # no fabricated hover provenance


def test_connect_all_no_extension_beyond_observations() -> None:
    traces = chart_traces(leading_trailing_fixture(), ["USA"])
    fig = line_chart(traces, "t", "u", display_mode="connect_all")
    bridges = _bridges(fig)
    assert len(bridges) == 1
    assert list(bridges[0].x) == ["2001-01-01", "2003-01-01"]
    # Leading/trailing NULL periods never become bridge endpoints.
    for bridge in bridges:
        assert "2000-01-01" not in bridge.x
        assert "2004-01-01" not in bridge.x


def test_connect_all_dense_zero_bridges_identical_traces() -> None:
    traces = chart_traces(dense_fixture(), ["USA"])
    default = line_chart(traces, "t", "u")
    connected = line_chart(traces, "t", "u", display_mode="connect_all")
    assert _bridges(connected) == []
    assert connected.to_plotly_json()["data"] == default.to_plotly_json()["data"]


def test_connect_all_multi_country_per_country_bridges() -> None:
    rows = survey_fixture("USA") + survey_fixture("BRA") + survey_fixture("MEX")
    traces = chart_traces(rows, ["USA", "BRA", "MEX"])
    fig = line_chart(traces, "t", "u", focus="USA", display_mode="connect_all")
    bridges = _bridges(fig)
    assert len(bridges) == 12  # 4 per country, independently calculated
    for country in ("USA", "BRA", "MEX"):
        own = [b for b in bridges if b.name == country]
        assert len(own) == 4
        assert all(b.line.color == COUNTRY_COLORS[country] for b in own)
    # Legend: exactly one entry per country, no bridge duplicates.
    legend = [t.name for t in fig.data if t.showlegend]
    assert legend == ["USA", "BRA", "MEX"]
    assert len(legend) == len(set(legend))


def test_connect_all_monthly_gaps() -> None:
    traces = chart_traces(monthly_fixture(), ["USA"])
    fig = line_chart(traces, "t", "u", display_mode="connect_all")
    bridges = _bridges(fig)
    assert [list(b.x) for b in bridges] == [
        ["2024-01-01", "2024-04-01"],
        ["2024-05-01", "2024-12-01"],
    ]
    assert [list(b.y) for b in bridges] == [[1.0, 4.0], [5.0, 12.0]]
    # The consecutive Apr-May pair stays on the analytical line only.
    assert connected_observed_pairs(traces[0]["ys"]) == [(3, 4)]


def test_connect_all_quarterly_gaps() -> None:
    traces = chart_traces(quarterly_fixture(), ["USA"])
    fig = line_chart(traces, "t", "u", display_mode="connect_all")
    bridges = _bridges(fig)
    assert [list(b.x) for b in bridges] == [
        ["2023-01-01", "2023-10-01"],
        ["2023-10-01", "2024-07-01"],
    ]
    assert [list(b.y) for b in bridges] == [[1.0, 2.0], [2.0, 3.0]]


# --- BRA survey acceptance (the directive's worked example) ----------------------


def test_bra_observed_points_five_markers_no_segments() -> None:
    fig = line_chart(
        chart_traces(survey_fixture("BRA"), ["BRA"]),
        "t",
        "u",
        display_mode="observed_points",
    )
    assert len(fig.data) == 1
    assert fig.data[0].mode == "markers"
    assert sum(1 for y in fig.data[0].y if y is not None) == 5
    assert _analytical(fig) == []
    assert _bridges(fig) == []


def test_bra_continuous_segments_five_markers_no_bridges() -> None:
    fig = line_chart(
        chart_traces(survey_fixture("BRA"), ["BRA"]),
        "t",
        "u",
        display_mode="continuous_segments",
    )
    assert len(_markers(fig)) == 1
    assert len(_markers(fig)[0].x) == 5
    assert list(_markers(fig)[0].x) == [f"{y}-01-01" for y in SURVEY_YEARS]
    assert _bridges(fig) == []
    assert _analytical(fig)[0].connectgaps is False


def test_bra_connect_all_five_markers_four_dashed_bridges() -> None:
    fig = line_chart(
        chart_traces(survey_fixture("BRA"), ["BRA"]),
        "t",
        "u",
        display_mode="connect_all",
    )
    markers = _markers(fig)
    assert len(markers) == 1
    assert len(markers[0].x) == 5
    bridges = _bridges(fig)
    assert len(bridges) == 4
    assert [list(b.x) for b in bridges] == [
        ["2011-01-01", "2014-01-01"],
        ["2014-01-01", "2017-01-01"],
        ["2017-01-01", "2021-01-01"],
        ["2021-01-01", "2024-01-01"],
    ]
    assert all(b.line.dash == "dash" for b in bridges)
    # No fabricated intermediate period on any bridge.
    assert all(len(b.x) == 2 for b in bridges)


# --- edge shapes and view-range invariance ---------------------------------------


def test_single_observation_all_modes() -> None:
    traces = chart_traces([obs(period="2017-01-01", value=70.0)], ["USA"])
    points = line_chart(traces, "t", "u", display_mode="observed_points")
    assert len(points.data) == 1
    assert points.data[0].mode == "markers"
    segments = line_chart(traces, "t", "u", display_mode="continuous_segments")
    assert len(_markers(segments)) == 1  # isolated point stays visible
    connected = line_chart(traces, "t", "u", display_mode="connect_all")
    assert _bridges(connected) == []  # nothing to bridge to


def test_all_missing_all_modes_no_bridges_no_markers() -> None:
    traces = chart_traces(all_missing_fixture(), ["USA"])
    for mode in DISPLAY_MODES:
        fig = line_chart(traces, "t", "u", display_mode=mode)
        assert _bridges(fig) == []
        assert all(y is None for y in fig.data[0].y)
        if mode == "observed_points":
            # The full-grid marker trace still exists (data identity with the
            # API) but marks NOTHING: every value is None.
            assert len(fig.data) == 1
            assert fig.data[0].mode == "markers"
        else:
            assert _markers(fig) == []  # no isolated point to rescue


def test_empty_traces_all_modes() -> None:
    for mode in DISPLAY_MODES:
        fig = line_chart([], "t", "u", display_mode=mode)
        assert len(fig.data) == 0


def test_x_range_respected_in_every_mode() -> None:
    fixture = survey_fixture()
    traces = chart_traces(fixture, ["USA"])
    for mode in DISPLAY_MODES:
        observed_window = line_chart(
            traces, "t", "u", x_range=default_chart_range(fixture), display_mode=mode
        )
        assert list(observed_window.layout.xaxis.range) == ["2011-01-01", "2024-01-01"]
        full = line_chart(
            traces, "t", "u", x_range=grid_span(fixture), display_mode=mode
        )
        assert list(full.layout.xaxis.range) == ["1960-01-01", "2025-01-01"]
        # The window never drops data: every served period stays on trace 0.
        assert len(full.data[0].x) == N_PERIODS


def test_episode_overlays_and_layout_identical_across_modes() -> None:
    fixture = survey_fixture()
    traces = chart_traces(fixture, ["USA"])
    x_range = default_chart_range(fixture)
    layouts = [
        line_chart(
            traces, "t", "u", x_range=x_range, display_mode=mode
        ).to_plotly_json()["layout"]
        for mode in DISPLAY_MODES
    ]
    assert layouts[0] == layouts[1] == layouts[2]


# --- headless dashboard wiring (AppTest over a mocked synthetic service) ---------


@pytest.fixture
def dash_env(monkeypatch):
    """No-op the cloud bootstrap and install a mocked service (U02 pattern)."""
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


ACCOUNT_META = {
    "indicator_id": "account_ownership_pct",
    "name": "Account ownership (% of adults)",
    "unit": "percent_of_adults",
    "module": "digital-inclusion",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}
DENSE_META = {
    "indicator_id": "dense_synthetic_pct",
    "name": "Dense synthetic series",
    "unit": "percent_per_year",
    "module": "synthetic",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}


def _panel_handler(rows, countries, indicators, counts):
    """Serve a small synthetic panel; count /observations requests so a mode
    switch can be proven to cost no API call (the mode is not a cache key)."""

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


def _panel_fixture():
    rows = (
        survey_fixture("USA")
        + survey_fixture("BRA")
        + [
            obs(
                indicator_id="dense_synthetic_pct",
                country_iso3=c,
                period=f"{y}-01-01",
                value=float(y - 2000),
                unit="percent_per_year",
            )
            for c in ("USA", "BRA")
            for y in range(2015, 2025)
        ]
    )
    countries = [
        {"iso3": "USA", "name": "United States"},
        {"iso3": "BRA", "name": "Brazil"},
    ]
    return rows, countries, [ACCOUNT_META, DENSE_META]


def _caption_text(at: AppTest) -> str:
    return "\n".join(c.value or "" for c in at.caption)


def _fig(at: AppTest, key: str) -> dict:
    el = next(e for e in at.get("plotly_chart") if e.key == key)
    return json.loads(el.proto.spec)


def _json_bridges(fig: dict) -> list[dict]:
    return [
        t
        for t in fig["data"]
        if t.get("mode") == "lines"
        and t.get("hoverinfo") == "skip"
        and len(t.get("x", [])) == 2
    ]


def _json_analytical(fig: dict) -> list[dict]:
    return [
        t
        for t in fig["data"]
        if t.get("mode") == "lines" and t.get("hoverinfo") != "skip"
    ]


def _selectbox(at: AppTest, label: str):
    return next(s for s in at.selectbox if s.label == label)


def _run_panel(dash_env, counts):
    rows, countries, indicators = _panel_fixture()
    dash_env(_panel_handler(rows, countries, indicators, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    return at


def test_dashboard_display_mode_selector_default(dash_env) -> None:
    at = _run_panel(dash_env, {})
    sb = at.selectbox(key="chart-display-mode")
    assert sb is not None
    assert sb.label == "Chart Display Mode"
    assert sb.options == list(DISPLAY_MODE_LABELS.values())
    assert sb.value == "Continuous Segments"
    # Default figure: analytical line with gaps left unconnected, no bridges.
    fig = _fig(at, "country-view-chart")
    assert _json_bridges(fig) == []
    assert _json_analytical(fig)[0]["connectgaps"] is False
    assert CONNECT_ALL_NOTE not in _caption_text(at)


def test_dashboard_observed_points_switch(dash_env) -> None:
    at = _run_panel(dash_env, {})
    at.selectbox(key="chart-display-mode").set_value("Observed Points").run()
    assert not at.exception
    fig = _fig(at, "country-view-chart")
    assert all(t.get("mode") == "markers" for t in fig["data"])
    assert len(fig["data"]) == 1
    # Full grid preserved on the marker trace (None kept, nothing dropped).
    assert len(fig["data"][0]["x"]) == N_PERIODS
    assert sum(1 for y in fig["data"][0]["y"] if y is None) == N_GAPS
    assert CONNECT_ALL_NOTE not in _caption_text(at)


def test_dashboard_connect_all_switch_bridges_and_note(dash_env) -> None:
    at = _run_panel(dash_env, {})
    at.selectbox(key="chart-display-mode").set_value("Connect All Observations").run()
    assert not at.exception
    fig = _fig(at, "country-view-chart")
    bridges = _json_bridges(fig)
    assert len(bridges) == 4
    assert [b["x"] for b in bridges] == [
        ["2011-01-01", "2014-01-01"],
        ["2014-01-01", "2017-01-01"],
        ["2017-01-01", "2021-01-01"],
        ["2021-01-01", "2024-01-01"],
    ]
    assert all(b["showlegend"] is False for b in bridges)
    assert all(b["line"]["dash"] == "dash" for b in bridges)
    # Analytical line unchanged; the exact note is visible (sidebar + chart).
    assert _json_analytical(fig)[0]["connectgaps"] is False
    text = _caption_text(at)
    assert text.count(CONNECT_ALL_NOTE) >= 2


def test_dashboard_mode_persists_across_rerun_and_full_history(dash_env) -> None:
    at = _run_panel(dash_env, {})
    at.selectbox(key="chart-display-mode").set_value("Connect All Observations").run()
    assert not at.exception
    cb = at.checkbox(key="country-full-history-USA-account_ownership_pct")
    cb.check().run()
    assert not at.exception
    assert at.selectbox(key="chart-display-mode").value == "Connect All Observations"
    fig = _fig(at, "country-view-chart")
    assert len(_json_bridges(fig)) == 4
    assert fig["layout"]["xaxis"]["range"] == ["1960-01-01", "2025-01-01"]
    assert CONNECT_ALL_NOTE in _caption_text(at)


def test_dashboard_mode_persists_across_country_change(dash_env) -> None:
    at = _run_panel(dash_env, {})
    at.selectbox(key="chart-display-mode").set_value("Connect All Observations").run()
    assert not at.exception
    _selectbox(at, "Country").set_value("BRA").run()
    assert not at.exception
    assert at.selectbox(key="chart-display-mode").value == "Connect All Observations"
    fig = _fig(at, "country-view-chart")
    assert len(_json_bridges(fig)) == 4  # BRA survey waves, same shape
    assert CONNECT_ALL_NOTE in _caption_text(at)


def test_dashboard_mode_persists_across_indicator_change(dash_env) -> None:
    at = _run_panel(dash_env, {})
    at.selectbox(key="chart-display-mode").set_value("Connect All Observations").run()
    assert not at.exception
    _selectbox(at, "Indicator").set_value("dense_synthetic_pct").run()
    assert not at.exception
    assert at.selectbox(key="chart-display-mode").value == "Connect All Observations"
    fig = _fig(at, "comparison-view-chart")
    assert _json_bridges(fig) == []  # dense series: nothing to bridge
    assert len(_json_analytical(fig)) == 2  # USA + BRA, both served


def test_dashboard_mode_persists_across_tab_interaction(dash_env) -> None:
    at = _run_panel(dash_env, {})
    at.selectbox(key="chart-display-mode").set_value("Observed Points").run()
    assert not at.exception
    # Interact with another tab's widget (Provenance country) and rerun: the
    # global mode survives, and every time-series chart wears it.
    _selectbox(at, "Country (provenance)").set_value("BRA").run()
    assert not at.exception
    assert at.selectbox(key="chart-display-mode").value == "Observed Points"
    for key in ("country-view-chart", "comparison-view-chart"):
        fig = _fig(at, key)
        assert all(t.get("mode") == "markers" for t in fig["data"])


def test_dashboard_tables_unchanged_across_modes(dash_env) -> None:
    at = _run_panel(dash_env, {})

    def tables() -> list[str]:
        return [df.value.to_csv(index=False) for df in at.dataframe]

    baseline = tables()
    assert baseline  # country rows + freshness + comparison matrix + coverage
    for label in ("Observed Points", "Connect All Observations", "Continuous Segments"):
        at.selectbox(key="chart-display-mode").set_value(label).run()
        assert not at.exception
        assert tables() == baseline  # every table/export byte-identical


def test_dashboard_mode_switch_costs_no_api_request(dash_env) -> None:
    counts: dict[str, int] = {}
    at = _run_panel(dash_env, counts)
    before = counts.get("observations", 0)
    assert before > 0
    for label in ("Observed Points", "Connect All Observations", "Continuous Segments"):
        at.selectbox(key="chart-display-mode").set_value(label).run()
        assert not at.exception
    # The mode is not part of any fetch cache key: every rerun hit the cache.
    assert counts["observations"] == before
