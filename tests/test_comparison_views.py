"""U05 comparison-view tests: pure builders (phase 1) + dashboard wiring (phase 2).

All inputs are ISOLATED SYNTHETIC fixtures (``evidence_label="synthetic"``,
never presented as observed). Expectations are independently calculated
from each fixture's shape (data skill), never read back from the code under
test. The phase-1 builders take the plain entry/matrix dicts pinned by the
U05 design contract; the phase-2 wiring tests drive ``app/dashboard.py``
headlessly via ``streamlit.testing.v1.AppTest`` over a mocked synthetic
service (the ``tests/test_display_modes.py`` MockTransport pattern).

Layers covered:
- the comparison-view vocabulary (keys, exact UI labels, unknown-input
  rejection) and the UNCHANGED U04.1 display-mode vocabulary (bar/heatmap
  are excluded chart types: no display-mode parameter, no bridges);
- ``views.charts.bar_chart``: raw values (negatives below the zero
  baseline, never shifted), entry order, entity colors, provenance
  hover/customdata, ``show_periods`` disclosure, empty-input rejection,
  no episode bands, one / three / ten economies;
- ``views.charts.heatmap_chart``: None preserved as a BLANK cell vs a real
  0.0 COLORED, exact period/country axes, the sequential theme colorscale,
  colorbar unit, gaps + hoverongaps, no zmin/zmax override, per-cell hover
  from the cell records that never fabricates a value, empty-input
  rejection, one / three / ten economies;
- ``views.theme.HEATMAP_COLORSCALE``: stops are existing validated tokens,
  lightness-monotonic (the sequential-ramp check), lowest stop visibly
  tinted against the white plot surface (missing != zero);
- phase-2 dashboard wiring: the <=3-covered default + presets, custom
  selection stability across views/reruns/indicator change, common-period
  identity, latest-available date disclosure, no-common-period + missing-
  country recovery, the mixed-unit guard, empty-selection/empty-obs
  recovery, heatmap-figure-vs-table cell identity, byte-identical tables
  across views, ZERO extra API requests on a view switch (request counter),
  the Overview heatmap expander (USA 4 / BRA 3), and the line view honoring
  display modes while bar/heatmap never carry bridges or episode bands.
"""

from __future__ import annotations

import inspect
import itertools
import json
from pathlib import Path

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import macropulse.views.client as client_mod
import macropulse.views.fetch as fetch_mod
from macropulse.views.assembly import comparison_matrix
from macropulse.views.charts import (
    COMPARISON_VIEW_LABELS,
    COMPARISON_VIEWS,
    CONNECT_ALL_NOTE,
    DISPLAY_MODE_LABELS,
    DISPLAY_MODES,
    bar_chart,
    comparison_view_for_label,
    heatmap_chart,
)
from macropulse.views.client import QueryServiceClient
from macropulse.views.labels import (
    HEATMAP_ENCODING_NOTE,
    LATEST_AVAILABLE_NOTE,
    common_period_caption,
    empty_selection_message,
    mixed_units_message,
)
from macropulse.views.summary import SUMMARY_PREAMBLE
from macropulse.views.theme import (
    ACCENT,
    ACCENT_HOVER,
    BASELINE,
    BORDER,
    COUNTRY_COLORS,
    GRID,
    HEATMAP_COLORSCALE,
    INK,
    INK_SECONDARY,
    PAGE,
    SELECTED,
    SURFACE,
    series_style,
)

# The API registration order (alphabetical), pinned independently of the
# code under test; the builders must preserve the CALLER's order.
REGISTERED = ["BRA", "CHN", "DEU", "GBR", "IND", "JPN", "KOR", "MEX", "USA", "ZAF"]


def bar_entry(country: str, period: str = "2024-01-01", value: float = 1.0, **kw):
    """One synthetic bar entry in the contract shape (value never None)."""
    base = {
        "country": country,
        "period": period,
        "value": value,
        "unit": "percent_per_year",
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
    }
    base.update(kw)
    return base


def observed_cell(value: float) -> dict:
    return {
        "state": "observed",
        "value": value,
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }


def source_gap_cell(reason: str = "synthetic_missing_value") -> dict:
    return {
        "state": "source_no_data",
        "value": None,
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": reason,
    }


def no_record_cell() -> dict:
    return {
        "state": "no_record",
        "value": None,
        "vintage": None,
        "evidence_label": None,
        "quality_grade": None,
        "missing_reason": None,
    }


def matrix_of(countries, periods, z, cells, unit="percent_per_year") -> dict:
    return {
        "periods": periods,
        "countries": countries,
        "z": z,
        "cells": cells,
        "unit": unit,
    }


def survey_matrix(countries: list[str]) -> dict:
    """A sparse survey-shaped matrix: 5 periods, values only in waves 0/2/4.

    Independently calculated: each country j has 3 observed cells (indices
    0, 2, 4 with values 10+j, 30+j, 50+j) and 2 source-gap cells (indices
    1, 3). The no_record / real-zero cases live in the dedicated tests.
    """
    periods = [f"{y}-01-01" for y in (2011, 2014, 2017, 2021, 2024)]
    z, cells = [], []
    for j, _c in enumerate(countries):
        values = [10.0 + j, None, 30.0 + j, None, 50.0 + j]
        z.append(values)
        cells.append(
            [
                observed_cell(values[0]),
                source_gap_cell(),
                observed_cell(values[2]),
                source_gap_cell(),
                observed_cell(values[4]),
            ]
        )
    return matrix_of(countries, periods, z, cells)


# --- vocabulary ------------------------------------------------------------------


def test_comparison_view_vocabulary_order_and_labels() -> None:
    assert COMPARISON_VIEWS == ("line", "common_period_bar", "heatmap")
    assert list(COMPARISON_VIEW_LABELS.values()) == [
        "Line",
        "Common-period bar",
        "Country-by-time heatmap",
    ]
    assert set(COMPARISON_VIEW_LABELS) == set(COMPARISON_VIEWS)


def test_comparison_view_for_label_roundtrip() -> None:
    for key, label in COMPARISON_VIEW_LABELS.items():
        assert comparison_view_for_label(label) == key


def test_comparison_view_for_label_unknown_raises() -> None:
    with pytest.raises(ValueError, match="unknown comparison-view label"):
        comparison_view_for_label("Indexed comparison")


def test_u041_display_mode_vocabulary_unchanged() -> None:
    # The U04.1 vocabulary is the single source of truth and must not move.
    assert DISPLAY_MODES == ("observed_points", "continuous_segments", "connect_all")
    assert list(DISPLAY_MODE_LABELS.values()) == [
        "Observed Points",
        "Continuous Segments",
        "Connect All Observations",
    ]
    assert CONNECT_ALL_NOTE == (
        "Dashed lines connect available observations for visual reference only. "
        "Missing values remain unobserved and are excluded from calculations."
    )


def test_bar_and_heatmap_are_excluded_chart_types() -> None:
    # Excluded chart types never take a display mode (pinned U04.1 policy):
    # no display_mode parameter exists on either builder.
    assert "display_mode" not in inspect.signature(bar_chart).parameters
    assert "display_mode" not in inspect.signature(heatmap_chart).parameters


# --- bar_chart: raw values, order, colors ----------------------------------------


def test_bar_chart_raw_values_and_entry_order() -> None:
    # Full-precision values, caller order preserved (never re-sorted).
    entries = [
        bar_entry("DEU", value=0.239578342117881),
        bar_entry("BRA", value=2.2857464902475),
        bar_entry("CHN", value=4.95994886240992),
    ]
    fig = bar_chart(entries, "t", "% per year")
    assert len(fig.data) == 1
    trace = fig.data[0]
    assert trace.type == "bar"
    assert list(trace.x) == ["DEU", "BRA", "CHN"]
    assert list(trace.y) == [0.239578342117881, 2.2857464902475, 4.95994886240992]


def test_bar_chart_negative_values_below_zero_baseline() -> None:
    # Negatives draw below zero: values are NEVER shifted or zero-filled,
    # and the zero baseline is visible (theme mark spec).
    entries = [
        bar_entry("DEU", value=-0.5),
        bar_entry("CHN", value=2.0),
        bar_entry("BRA", value=-1.25),
    ]
    fig = bar_chart(entries, "t", "% per year")
    trace = fig.data[0]
    assert list(trace.y) == [-0.5, 2.0, -1.25]
    assert trace.base is None  # plotly default baseline 0, never shifted
    assert fig.layout.yaxis.zeroline is True
    assert fig.layout.yaxis.zerolinecolor == BASELINE


def test_bar_chart_zero_value_is_kept() -> None:
    fig = bar_chart([bar_entry("USA", value=0.0)], "t", "u")
    assert list(fig.data[0].y) == [0.0]
    assert fig.data[0].y[0] is not None


def test_bar_chart_entity_colors_fixed_across_selections() -> None:
    three = bar_chart([bar_entry(c) for c in ("BRA", "CHN", "DEU")], "t", "u")
    ten = bar_chart([bar_entry(c) for c in REGISTERED], "t", "u")
    assert list(three.data[0].marker.color) == [
        COUNTRY_COLORS["BRA"],
        COUNTRY_COLORS["CHN"],
        COUNTRY_COLORS["DEU"],
    ]
    assert list(ten.data[0].marker.color) == [COUNTRY_COLORS[c] for c in REGISTERED]
    # Color follows the entity, never its rank: survivors keep their hue.
    assert list(ten.data[0].marker.color[:3]) == list(three.data[0].marker.color)
    assert len(set(ten.data[0].marker.color)) == 10
    # The contract pins series_style(country, False) - the context weight.
    for c in REGISTERED:
        assert series_style(c, False)["color"] == COUNTRY_COLORS[c]


def test_bar_chart_single_country_keeps_entity_color() -> None:
    # The single-series accent swap is a LINE-view rule; bars always wear
    # the entity palette (the x tick names the country).
    fig = bar_chart([bar_entry("USA", value=3.63)], "t", "u")
    assert list(fig.data[0].x) == ["USA"]
    assert list(fig.data[0].marker.color) == [COUNTRY_COLORS["USA"]]
    assert fig.data[0].marker.color[0] != ACCENT


def test_bar_chart_provenance_customdata_and_hover() -> None:
    entries = [
        bar_entry("BRA", period="2024-01-01", value=86.5, vintage="2026-09-10"),
        bar_entry("CHN", period="2024-01-01", value=89.5, vintage="2026-09-10"),
    ]
    fig = bar_chart(entries, "t", "u")
    trace = fig.data[0]
    assert [list(row) for row in trace.customdata] == [
        ["2024-01-01", "2026-09-10", "synthetic", "ungraded"],
        ["2024-01-01", "2026-09-10", "synthetic", "ungraded"],
    ]
    hover = trace.hovertemplate
    assert "%{x}" in hover  # country
    assert "period: %{customdata[0]}" in hover
    assert "value: %{y}" in hover
    assert "vintage: %{customdata[1]}" in hover
    assert "evidence: %{customdata[2]}" in hover
    assert "quality: %{customdata[3]}" in hover


def test_bar_chart_show_periods_disclosure() -> None:
    entries = [
        bar_entry("USA", period="2024-01-01"),
        bar_entry("BRA", period="2025-01-01"),
    ]
    default = bar_chart(entries, "t", "u")
    assert default.data[0].text is None  # common period: no per-bar text
    assert default.data[0].textposition is None
    disclosed = bar_chart(entries, "t", "u", show_periods=True)
    assert list(disclosed.data[0].text) == ["2024-01-01", "2025-01-01"]
    assert disclosed.data[0].textposition == "outside"


def test_bar_chart_empty_raises() -> None:
    with pytest.raises(ValueError, match="at least one entry"):
        bar_chart([], "t", "u")


def test_bar_chart_unknown_country_raises() -> None:
    # The panel palette is closed: a non-panel country is a token-level
    # decision, never a silent default hue.
    with pytest.raises(ValueError, match="no color token"):
        bar_chart([bar_entry("XYZ")], "t", "u")


def test_bar_chart_no_episode_bands_or_bridges() -> None:
    fig = bar_chart([bar_entry(c) for c in REGISTERED], "t", "u")
    assert len(fig.data) == 1  # one bar trace; no bridge traces possible
    assert fig.layout.shapes == ()
    assert fig.layout.annotations == ()


def test_bar_chart_layout_title_and_unit() -> None:
    fig = bar_chart([bar_entry("USA")], "Common period 2024-01-01", "% of adults")
    assert fig.layout.title.text == "Common period 2024-01-01"
    assert fig.layout.yaxis.title.text == "% of adults"
    assert fig.layout.plot_bgcolor == SURFACE


def test_bar_chart_ten_countries_order_and_count() -> None:
    entries = [bar_entry(c, value=float(i)) for i, c in enumerate(REGISTERED)]
    fig = bar_chart(entries, "t", "u")
    assert list(fig.data[0].x) == REGISTERED
    assert list(fig.data[0].y) == [float(i) for i in range(10)]
    assert len(fig.data[0].customdata) == 10


# --- heatmap_chart: missing != zero, axes, scale, hover --------------------------


def test_heatmap_none_preserved_and_real_zero_colored() -> None:
    # A missing cell stays None (blank); a real 0.0 is a COLORED cell.
    periods = ["2020-01-01", "2021-01-01", "2022-01-01"]
    z = [[None, 0.0, 2.5]]
    cells = [[no_record_cell(), observed_cell(0.0), observed_cell(2.5)]]
    fig = heatmap_chart(matrix_of(["USA"], periods, z, cells), "t", "% per year")
    trace = fig.data[0]
    assert trace.type == "heatmap"
    assert list(trace.z[0]) == [None, 0.0, 2.5]
    assert trace.z[0][0] is None
    assert trace.z[0][1] == 0.0
    assert trace.z[0][1] is not None  # zero is a value, not missingness
    assert "value: 0.0" in trace.hovertext[0][1]
    assert "value:" not in trace.hovertext[0][0]  # missing never fabricates


def test_heatmap_axes_exact_served_strings_and_iso3_ticks() -> None:
    matrix = survey_matrix(["BRA", "CHN", "DEU"])
    fig = heatmap_chart(matrix, "t", "% of adults")
    trace = fig.data[0]
    assert list(trace.x) == matrix["periods"]
    assert list(trace.y) == ["BRA", "CHN", "DEU"]
    assert list(fig.layout.yaxis.ticktext) == ["BRA", "CHN", "DEU"]
    assert list(fig.layout.yaxis.tickvals) == ["BRA", "CHN", "DEU"]
    assert fig.layout.xaxis.type == "category"


def test_heatmap_z_identity_with_matrix() -> None:
    matrix = survey_matrix(REGISTERED)
    fig = heatmap_chart(matrix, "t", "u")
    got = [list(row) for row in fig.data[0].z]
    assert got == matrix["z"]
    # Independently calculated: 3 observed + 2 source gaps per country.
    for j in range(10):
        assert got[j] == [10.0 + j, None, 30.0 + j, None, 50.0 + j]


def test_heatmap_colorscale_and_colorbar_unit() -> None:
    fig = heatmap_chart(survey_matrix(["USA"]), "t", "% of adults")
    trace = fig.data[0]
    assert [list(s) for s in trace.colorscale] == [list(s) for s in HEATMAP_COLORSCALE]
    assert trace.colorbar.title.text == "% of adults"
    # No zmin/zmax override: auto range over the observed values only.
    assert trace.zmin is None
    assert trace.zmax is None


def test_heatmap_gaps_and_hoverongaps() -> None:
    fig = heatmap_chart(survey_matrix(["USA"]), "t", "u")
    trace = fig.data[0]
    assert trace.xgap == 1
    assert trace.ygap == 1
    assert trace.hoverongaps is True


def test_heatmap_hover_observed_provenance() -> None:
    periods = ["2024-01-01"]
    z = [[86.3811782311541]]
    cells = [[observed_cell(86.3811782311541)]]
    fig = heatmap_chart(matrix_of(["BRA"], periods, z, cells), "t", "u")
    hover = fig.data[0].hovertext[0][0]
    assert "BRA · 2024-01-01" in hover
    assert "value: 86.3811782311541" in hover  # repr, full precision
    assert "vintage: 2026-01-25" in hover
    assert "evidence: synthetic" in hover
    assert "quality: ungraded" in hover


def test_heatmap_hover_source_no_data_names_reason() -> None:
    periods = ["2024-01-01"]
    z = [[None]]
    cells = [[source_gap_cell("wb_missing_value")]]
    fig = heatmap_chart(matrix_of(["BRA"], periods, z, cells), "t", "u")
    hover = fig.data[0].hovertext[0][0]
    assert "missing (wb_missing_value)" in hover
    assert "value:" not in hover  # a missing cell never fabricates a value


def test_heatmap_hover_no_record() -> None:
    periods = ["2024-01-01"]
    z = [[None]]
    cells = [[no_record_cell()]]
    fig = heatmap_chart(matrix_of(["BRA"], periods, z, cells), "t", "u")
    hover = fig.data[0].hovertext[0][0]
    assert "missing (no record)" in hover
    assert "value:" not in hover


def test_heatmap_hover_shape_and_missing_never_fabricates() -> None:
    matrix = survey_matrix(REGISTERED)
    fig = heatmap_chart(matrix, "t", "u")
    hover = fig.data[0].hovertext
    assert len(hover) == 10
    for j, country in enumerate(REGISTERED):
        assert len(hover[j]) == 5
        for i, cell in enumerate(matrix["cells"][j]):
            text = hover[j][i]
            assert text.startswith(f"{country} · {matrix['periods'][i]}")
            if cell["state"] == "observed":
                assert f"value: {cell['value']!r}" in text
            else:
                assert "value:" not in text
                assert "missing (" in text


def test_heatmap_all_missing_builds_with_blank_cells() -> None:
    periods = ["2020-01-01", "2021-01-01"]
    z = [[None, None], [None, None]]
    cells = [
        [source_gap_cell(), no_record_cell()],
        [no_record_cell(), source_gap_cell()],
    ]
    fig = heatmap_chart(matrix_of(["BRA", "CHN"], periods, z, cells), "t", "u")
    assert [list(row) for row in fig.data[0].z] == z
    for row in fig.data[0].hovertext:
        for text in row:
            assert "value:" not in text


def test_heatmap_empty_periods_raises() -> None:
    with pytest.raises(ValueError, match="at least one period and one country"):
        heatmap_chart(matrix_of(["USA"], [], [[]], [[]]), "t", "u")


def test_heatmap_empty_countries_raises() -> None:
    with pytest.raises(ValueError, match="at least one period and one country"):
        heatmap_chart(matrix_of([], ["2024-01-01"], [], []), "t", "u")


def test_heatmap_both_empty_raises() -> None:
    with pytest.raises(ValueError, match="at least one period and one country"):
        heatmap_chart(matrix_of([], [], [], []), "t", "u")


def test_heatmap_unknown_cell_state_raises() -> None:
    bad = {
        "state": "imputed",
        "value": None,
        "vintage": None,
        "evidence_label": None,
        "quality_grade": None,
        "missing_reason": None,
    }
    with pytest.raises(ValueError, match="unknown heatmap cell state"):
        heatmap_chart(matrix_of(["USA"], ["2024-01-01"], [[None]], [[bad]]), "t", "u")


def test_heatmap_single_country() -> None:
    fig = heatmap_chart(survey_matrix(["USA"]), "t", "u")
    assert list(fig.data[0].y) == ["USA"]
    assert len(fig.data[0].z) == 1
    assert len(fig.data[0].hovertext) == 1


def test_heatmap_three_countries() -> None:
    fig = heatmap_chart(survey_matrix(["BRA", "CHN", "DEU"]), "t", "u")
    assert list(fig.data[0].y) == ["BRA", "CHN", "DEU"]
    assert len(fig.data[0].z) == 3
    assert fig.data[0].hovertext[2][0].startswith("DEU ·")


def test_heatmap_ten_countries() -> None:
    fig = heatmap_chart(survey_matrix(REGISTERED), "t", "u")
    assert list(fig.data[0].y) == REGISTERED
    assert len(fig.data[0].z) == 10
    assert len(fig.data[0].hovertext) == 10
    assert fig.data[0].hovertext[9][4].startswith("ZAF · 2024-01-01")


def test_heatmap_no_episode_bands_or_bridges() -> None:
    fig = heatmap_chart(survey_matrix(REGISTERED), "t", "u")
    assert len(fig.data) == 1  # one heatmap trace; no bridges possible
    assert fig.layout.shapes == ()
    assert fig.layout.annotations == ()


def test_heatmap_layout_title_and_unit_on_colorbar() -> None:
    fig = heatmap_chart(survey_matrix(["USA"]), "Account ownership", "% of adults")
    assert fig.layout.title.text == "Account ownership"
    # The unit lives on the colorbar, not a second y axis title.
    assert fig.layout.yaxis.title.text == ""
    assert fig.data[0].colorbar.title.text == "% of adults"
    assert fig.layout.plot_bgcolor == SURFACE


# --- HEATMAP_COLORSCALE: sequential, muted, existing tokens ----------------------

# The validated chrome tokens the ramp may draw from (no new hue families).
_EXISTING_TOKENS = {
    SURFACE,
    PAGE,
    SELECTED,
    BORDER,
    GRID,
    BASELINE,
    INK,
    INK_SECONDARY,
    ACCENT,
    ACCENT_HOVER,
}


def _oklab_lightness(hex_color: str) -> float:
    """Independent sRGB -> OKLab L (the sequential-ramp monotonicity check)."""
    h = hex_color.lstrip("#")
    srgb = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    r, g, b = lin
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = l ** (1 / 3), m ** (1 / 3), s ** (1 / 3)
    return 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_


def test_heatmap_colorscale_stops_are_existing_validated_tokens() -> None:
    assert len(HEATMAP_COLORSCALE) >= 3
    positions = [s[0] for s in HEATMAP_COLORSCALE]
    assert positions[0] == 0.0
    assert positions[-1] == 1.0
    assert positions == sorted(set(positions))  # strictly increasing
    for _pos, color in HEATMAP_COLORSCALE:
        assert color in _EXISTING_TOKENS  # no new hexes / hue families


def test_heatmap_colorscale_lightness_monotonic_light_to_dark() -> None:
    lightness = [_oklab_lightness(c) for _p, c in HEATMAP_COLORSCALE]
    assert all(a > b for a, b in itertools.pairwise(lightness))


def test_heatmap_colorscale_lowest_stop_visible_on_white_surface() -> None:
    # missing != zero: the lowest OBSERVED cell must be visibly tinted
    # against the white plot area, so it never reads as a blank cell.
    lowest = HEATMAP_COLORSCALE[0][1]
    assert lowest != SURFACE
    assert _oklab_lightness(lowest) < _oklab_lightness(SURFACE)


# --- phase 2: headless dashboard wiring (AppTest over a mocked synthetic panel) ---
#
# The panel is an ISOLATED SYNTHETIC fixture (evidence_label="synthetic").
# Registration order is BRA, CHN, DEU, GBR, USA; every expectation below is
# calculated independently from that order and the served rows, never read
# back from the wiring under test. The MockTransport pattern (dash_env,
# _page, _panel_handler, _fig) mirrors tests/test_display_modes.py.

DASHBOARD = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")

PANEL_COUNTRIES = ["BRA", "CHN", "DEU", "GBR", "USA"]
COUNTRY_INDEX = {c: i for i, c in enumerate(PANEL_COUNTRIES)}
COUNTRY_NAMES = {
    "BRA": "Brazil",
    "CHN": "China",
    "DEU": "Germany",
    "GBR": "United Kingdom",
    "USA": "United States",
}
ACCOUNT_WAVES = (2011, 2014, 2017, 2021, 2024)
# The account grid is the five survey waves PLUS a source-confirmed NULL in
# 2012 - independently calculated: 6 served periods, 5 observed per country.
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
GDP_META = {
    "indicator_id": "gdp_real_growth",
    "name": "Real GDP growth",
    "unit": "percent_per_year",
    "module": "growth",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}
CPI_META = {
    "indicator_id": "cpi_inflation",
    "name": "Consumer price inflation",
    "unit": "percent_per_year",
    "module": "prices",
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
MIXED_META = {
    "indicator_id": "mixed_units_synthetic",
    "name": "Mixed units synthetic",
    "unit": "percent_per_year",
    "module": "synthetic",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "fallback_status": "primary-and-fallback",
}
# Served order == selector order; the comparison default is the FIRST one.
PANEL_INDICATORS = [
    ACCOUNT_META,
    GDP_META,
    CPI_META,
    UNEMP_META,
    POLICY_META,
    MIXED_META,
]


def _obs(**overrides: object) -> dict:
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


def _panel_rows() -> list[dict]:
    """The full synthetic panel (all indicators, all countries)."""
    rows: list[dict] = []
    # account: 5 observed survey waves per country + a NULL 2012 source gap.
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
    # gdp: all five observed 2021-2025; USA carries an extra NULL 2020 tail.
    for c in PANEL_COUNTRIES:
        for y in range(2021, 2026):
            rows.append(
                _obs(
                    indicator_id="gdp_real_growth",
                    country_iso3=c,
                    period=f"{y}-01-01",
                    value=2.0 + COUNTRY_INDEX[c],
                    unit="percent_per_year",
                )
            )
    rows.append(
        _obs(
            indicator_id="gdp_real_growth",
            country_iso3="USA",
            period="2020-01-01",
            value=None,
            unit="percent_per_year",
            missing_reason="synthetic_missing_value",
        )
    )
    # cpi: USA observed 2021-2024 + NULL 2025; others observed 2021-2025.
    for c in PANEL_COUNTRIES:
        years = range(2021, 2025) if c == "USA" else range(2021, 2026)
        for i, y in enumerate(years):
            rows.append(
                _obs(
                    indicator_id="cpi_inflation",
                    country_iso3=c,
                    period=f"{y}-01-01",
                    value=2.0 + i,
                    unit="percent_per_year",
                )
            )
        if c == "USA":
            rows.append(
                _obs(
                    indicator_id="cpi_inflation",
                    country_iso3=c,
                    period="2025-01-01",
                    value=None,
                    unit="percent_per_year",
                    missing_reason="synthetic_missing_value",
                )
            )
    # unemployment: all five observed 2021-2025.
    for c in PANEL_COUNTRIES:
        for y in range(2021, 2026):
            rows.append(
                _obs(
                    indicator_id="unemployment_rate",
                    country_iso3=c,
                    period=f"{y}-01-01",
                    value=5.0 + COUNTRY_INDEX[c],
                    unit="percent",
                )
            )
    # policy: USA-only monthly, three observed periods in 2026.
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
    # mixed: two countries, two DIFFERENT units (the shared-scale guard).
    rows.append(
        _obs(
            indicator_id="mixed_units_synthetic",
            country_iso3="USA",
            period="2024-01-01",
            value=2.0,
            unit="percent_per_year",
        )
    )
    rows.append(
        _obs(
            indicator_id="mixed_units_synthetic",
            country_iso3="BRA",
            period="2024-01-01",
            value=3.0,
            unit="percent_per_annum",
        )
    )
    return rows


def _panel_fixture():
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    return _panel_rows(), countries, PANEL_INDICATORS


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


def _panel_handler(rows, countries, indicators, counts):
    """Serve the synthetic panel; count /observations requests so a view
    switch can be proven to cost no API call (view + latest-available are
    NOT fetch cache-key dimensions)."""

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


def _caption_text(at: AppTest) -> str:
    return "\n".join(c.value or "" for c in at.caption)


def _info_text(at: AppTest) -> str:
    return "\n".join(i.value or "" for i in at.info)


def _warning_text(at: AppTest) -> str:
    return "\n".join(w.value or "" for w in at.warning)


def _indicator_box(at: AppTest):
    return next(s for s in at.selectbox if s.label == "Indicator")


def _matrix_df(at: AppTest, countries: list[str]):
    cols = ["period", *countries]
    return next(df for df in at.dataframe if list(df.value.columns) == cols)


def _comparison_charts_absent(at: AppTest) -> bool:
    keys = _chart_keys(at)
    return not keys & {
        "comparison-view-chart",
        "comparison-bar-chart",
        "comparison-heatmap-chart",
    }


def test_dashboard_default_selection_three_covered_and_rule_caption(dash_env) -> None:
    at = _run_panel(dash_env)
    # covered[:3] in registration order (all five are covered for account).
    assert at.multiselect(key="comparison-countries").value == ["BRA", "CHN", "DEU"]
    fig = _fig(at, "comparison-view-chart")
    assert len(_json_analytical(fig)) == 3
    assert [t["name"] for t in _json_analytical(fig)] == ["BRA", "CHN", "DEU"]
    # The default rule is documented in ONE caption.
    assert any(
        "first three covered" in (c.value or "")
        and "at most three" in (c.value or "")
        and "registration order" in (c.value or "")
        for c in at.caption
    )
    # The view radio defaults to Line (index 0), horizontal, stable key.
    radio = at.radio(key="comparison-view")
    assert radio.value == "Line"
    assert radio.options == list(COMPARISON_VIEW_LABELS.values())


def test_dashboard_presets_labels_keys_and_selection(dash_env) -> None:
    at = _run_panel(dash_env)
    expected = {
        "comparison-preset-default": "Default (3 covered)",
        "comparison-preset-us-chn": "US–China",
        "comparison-preset-all-covered": "All covered",
    }
    for key, label in expected.items():
        assert at.button(key=key).label == label
    # All covered -> every covered economy in registration order.
    at.button(key="comparison-preset-all-covered").click().run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == PANEL_COUNTRIES
    # US-China -> the registered pair (order pinned by the preset).
    at.button(key="comparison-preset-us-chn").click().run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == ["USA", "CHN"]
    # Default -> back to the first three covered.
    at.button(key="comparison-preset-default").click().run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == ["BRA", "CHN", "DEU"]


def test_dashboard_custom_selection_stable_across_views_and_reruns(dash_env) -> None:
    at = _run_panel(dash_env)
    at.multiselect(key="comparison-countries").set_value(["USA", "GBR"]).run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == ["USA", "GBR"]
    fig = _fig(at, "comparison-view-chart")
    assert [t["name"] for t in _json_analytical(fig)] == ["USA", "GBR"]
    for label in ("Common-period bar", "Country-by-time heatmap", "Line"):
        at.radio(key="comparison-view").set_value(label).run()
        assert not at.exception
        assert at.multiselect(key="comparison-countries").value == ["USA", "GBR"]
    # A bare rerun (no widget change) keeps the custom selection.
    at.run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == ["USA", "GBR"]


def test_dashboard_selection_stable_across_indicator_change(dash_env) -> None:
    at = _run_panel(dash_env)
    at.multiselect(key="comparison-countries").set_value(["USA", "CHN"]).run()
    assert not at.exception
    _indicator_box(at).set_value("cpi_inflation").run()
    assert not at.exception
    # The stable key is never re-initialized: the selection survives.
    assert at.multiselect(key="comparison-countries").value == ["USA", "CHN"]
    fig = _fig(at, "comparison-view-chart")
    assert [t["name"] for t in _json_analytical(fig)] == ["USA", "CHN"]
    # The full-history checkbox is keyed to the NEW indicator and renders.
    assert at.checkbox(key="comparison-full-history-cpi_inflation") is not None


def test_dashboard_common_period_bar_identity(dash_env) -> None:
    at = _run_panel(dash_env)
    at.button(key="comparison-preset-all-covered").click().run()
    assert not at.exception
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    assert not at.exception
    fig = _fig(at, "comparison-bar-chart")
    trace = fig["data"][0]
    assert trace["type"] == "bar"
    # Independently calculated: the latest common period is 2024 (every
    # country observed), values 64/74/84/94/104 in registration order.
    assert trace["x"] == PANEL_COUNTRIES
    assert trace["y"] == [64.0, 74.0, 84.0, 94.0, 104.0]
    assert trace["marker"]["color"] == [COUNTRY_COLORS[c] for c in PANEL_COUNTRIES]
    assert [row[0] for row in trace["customdata"]] == ["2024-01-01"] * 5
    assert trace.get("text") is None  # common period: no per-bar date text
    assert "common period 2024-01-01" in fig["layout"]["title"]["text"]
    assert fig["layout"]["yaxis"]["title"]["text"] == "% of adults"
    # The exact common-period caption is a standalone caption.
    assert common_period_caption("2024-01-01") in [c.value for c in at.caption]
    # No episode bands / bridges on a bar (excluded chart type).
    assert _json_bridges(fig) == []
    assert not fig["layout"].get("shapes")


def test_dashboard_latest_available_disclosure_and_recovery(dash_env) -> None:
    at = _run_panel(dash_env)
    _indicator_box(at).set_value("cpi_inflation").run()
    assert not at.exception
    at.button(key="comparison-preset-all-covered").click().run()
    assert not at.exception
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    assert not at.exception
    key = "comparison-latest-available-cpi_inflation"
    cb = at.checkbox(key=key)
    assert cb.value is False  # safe common-period default
    # OFF: common period 2024 (USA's NULL 2025 excludes it from the common set).
    fig = _fig(at, "comparison-bar-chart")
    assert "common period 2024-01-01" in fig["layout"]["title"]["text"]
    assert fig["data"][0].get("text") is None
    # ON: each country's OWN latest observed period, disclosed on every bar.
    cb.check().run()
    assert not at.exception
    fig = _fig(at, "comparison-bar-chart")
    trace = fig["data"][0]
    assert trace["x"] == PANEL_COUNTRIES
    # USA latest observed 2024 (5.0); the others 2025 (6.0) - dates differ.
    assert trace["y"] == [6.0, 6.0, 6.0, 6.0, 5.0]
    assert trace["text"] == [
        "2025-01-01",
        "2025-01-01",
        "2025-01-01",
        "2025-01-01",
        "2024-01-01",
    ]
    assert trace["textposition"] == "outside"
    assert "latest available per country" in fig["layout"]["title"]["text"]
    assert LATEST_AVAILABLE_NOTE in [c.value for c in at.caption]
    # OFF again restores the common-period comparison (no stale latest state).
    at.checkbox(key=key).uncheck().run()
    assert not at.exception
    fig = _fig(at, "comparison-bar-chart")
    assert "common period 2024-01-01" in fig["layout"]["title"]["text"]
    assert fig["data"][0].get("text") is None


def test_dashboard_no_common_period_and_missing_country_recovery(dash_env) -> None:
    at = _run_panel(dash_env)
    _indicator_box(at).set_value("policy_rate").run()
    assert not at.exception
    # policy is USA-only: covered == [USA], so the Default preset selects USA.
    at.button(key="comparison-preset-default").click().run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == ["USA"]
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    assert not at.exception
    fig = _fig(at, "comparison-bar-chart")
    assert fig["data"][0]["x"] == ["USA"]
    assert fig["data"][0]["y"] == [3.63]
    assert "common period 2026-08-01" in fig["layout"]["title"]["text"]
    # Add BRA (no policy rows): NO common period -> explicit recovery, no bar.
    at.multiselect(key="comparison-countries").set_value(["USA", "BRA"]).run()
    assert not at.exception
    assert "comparison-bar-chart" not in _chart_keys(at)
    info = _info_text(at)
    assert "No common period" in info
    assert "2026-08-01" in info  # USA's last observed period is named
    assert "no observed value" in info  # BRA has none
    assert "USA" in info and "BRA" in info
    # The heatmap keeps BRA as an all-blank row (missing != zero, never dropped).
    at.radio(key="comparison-view").set_value("Country-by-time heatmap").run()
    assert not at.exception
    fig = _fig(at, "comparison-heatmap-chart")
    assert fig["data"][0]["y"] == ["USA", "BRA"]
    assert fig["data"][0]["z"][0] == [3.5, 3.6, 3.63]
    assert fig["data"][0]["z"][1] == [None, None, None]


def test_dashboard_mixed_units_guard_no_chart_tables_render(dash_env) -> None:
    at = _run_panel(dash_env)
    _indicator_box(at).set_value("mixed_units_synthetic").run()
    assert not at.exception
    # Default preset selects the two covered countries (BRA, USA) whose units
    # differ - the shared-scale guard must fire.
    at.button(key="comparison-preset-default").click().run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == ["BRA", "USA"]
    units = {"percent_per_year", "percent_per_annum"}
    assert mixed_units_message(units) in [w.value for w in at.warning]
    # NO chart in ANY view, but the tables still render.
    for label in ("Line", "Common-period bar", "Country-by-time heatmap"):
        at.radio(key="comparison-view").set_value(label).run()
        assert not at.exception
        assert _comparison_charts_absent(at)
        assert _matrix_df(at, ["BRA", "USA"]) is not None
    # The latest-available control is suppressed under the guard (no bar mode).
    assert not any(
        c.key == "comparison-latest-available-mixed_units_synthetic"
        for c in at.checkbox
    )


def test_dashboard_empty_selection_recovery(dash_env) -> None:
    at = _run_panel(dash_env)
    at.multiselect(key="comparison-countries").set_value([]).run()
    assert not at.exception
    assert empty_selection_message() in [i.value for i in at.info]
    info = _info_text(at)
    assert "Select at least one country" in info
    assert "Default" in info and "All covered" in info
    assert _comparison_charts_absent(at)
    # A preset recovers the selection (and the chart returns).
    at.button(key="comparison-preset-default").click().run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == ["BRA", "CHN", "DEU"]
    assert "comparison-view-chart" in _chart_keys(at)


def test_dashboard_empty_obs_recovery(dash_env) -> None:
    at = _run_panel(dash_env)
    _indicator_box(at).set_value("policy_rate").run()
    assert not at.exception
    # BRA has no policy rows: the filtered selection is empty -> recovery.
    at.multiselect(key="comparison-countries").set_value(["BRA"]).run()
    assert not at.exception
    info = _info_text(at)
    assert "policy_rate" in info
    assert "BRA" in info
    assert "USA" in info  # covered elsewhere is named
    assert "Recover" in info
    assert _comparison_charts_absent(at)
    # Pressing Default selects the covered country (USA) and recovers.
    at.button(key="comparison-preset-default").click().run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == ["USA"]
    assert "comparison-view-chart" in _chart_keys(at)


def test_dashboard_heatmap_figure_vs_table_identity(dash_env) -> None:
    at = _run_panel(dash_env)
    at.button(key="comparison-preset-all-covered").click().run()
    assert not at.exception
    at.radio(key="comparison-view").set_value("Country-by-time heatmap").run()
    assert not at.exception
    fig = _fig(at, "comparison-heatmap-chart")
    trace = fig["data"][0]
    assert trace["x"] == ACCOUNT_GRID
    assert trace["y"] == PANEL_COUNTRIES
    # Independently calculated z: 60+10j at 2011, None at the 2012 source gap,
    # then 61/62/63/64 (+10j) at the later waves. Missing is None, never 0.
    expected_z = [
        [
            60.0 + 10 * j,
            None,
            61.0 + 10 * j,
            62.0 + 10 * j,
            63.0 + 10 * j,
            64.0 + 10 * j,
        ]
        for j in range(5)
    ]
    assert [list(row) for row in trace["z"]] == expected_z
    for j in range(5):
        assert trace["z"][j][1] is None  # the 2012 gap is blank, not zero
    # The matrix table is the text equivalent: cell-by-cell identity with z.
    obs = [
        r
        for r in _panel_rows()
        if r["indicator_id"] == "account_ownership_pct"
        and r["country_iso3"] in PANEL_COUNTRIES
    ]
    expected_table = comparison_matrix(obs, PANEL_COUNTRIES)
    df = _matrix_df(at, PANEL_COUNTRIES)
    assert df.value.to_dict("records") == expected_table
    for i, period in enumerate(ACCOUNT_GRID):
        row = df.value.iloc[i]
        assert row["period"] == period
        for j, c in enumerate(PANEL_COUNTRIES):
            zval = expected_z[j][i]
            if zval is None:
                assert str(row[c]).startswith("missing")
            else:
                assert row[c] == repr(zval)
    assert HEATMAP_ENCODING_NOTE in [c.value for c in at.caption]
    assert "The matrix table below is the text equivalent of the heatmap." in [
        c.value for c in at.caption
    ]


def test_dashboard_tables_byte_identical_across_views(dash_env) -> None:
    at = _run_panel(dash_env)
    at.button(key="comparison-preset-all-covered").click().run()
    assert not at.exception

    def tables() -> list[str]:
        return [df.value.to_csv(index=False) for df in at.dataframe]

    baseline = tables()
    assert baseline
    for label in ("Common-period bar", "Country-by-time heatmap", "Line"):
        at.radio(key="comparison-view").set_value(label).run()
        assert not at.exception
        assert tables() == baseline
    # The latest-available flag changes the BAR figure, never the tables.
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    assert not at.exception
    at.checkbox(key="comparison-latest-available-account_ownership_pct").check().run()
    assert not at.exception
    assert tables() == baseline


def test_dashboard_view_switch_costs_no_api_request(dash_env) -> None:
    counts: dict[str, int] = {}
    at = _run_panel(dash_env, counts)
    before = counts.get("observations", 0)
    assert before > 0
    # View switches, the latest-available toggle and preset presses are all
    # session-state changes: the fetch args never change, so every rerun hits
    # the cache (view + latest-available are NOT cache-key dimensions).
    for label in ("Common-period bar", "Country-by-time heatmap", "Line"):
        at.radio(key="comparison-view").set_value(label).run()
        assert not at.exception
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    assert not at.exception
    at.checkbox(key="comparison-latest-available-account_ownership_pct").check().run()
    assert not at.exception
    for key in (
        "comparison-preset-all-covered",
        "comparison-preset-us-chn",
        "comparison-preset-default",
    ):
        at.button(key=key).click().run()
        assert not at.exception
    assert counts["observations"] == before


def test_dashboard_overview_heatmap_expander_usa_four_bra_three(dash_env) -> None:
    at = _run_panel(dash_env)
    # USA is covered by all four headline series -> four keyed heatmaps.
    keys = _chart_keys(at)
    for ind in ("gdp_real_growth", "cpi_inflation", "unemployment_rate", "policy_rate"):
        assert f"overview-heatmap-{ind}" in keys
    # account is NOT a headline card: no heatmap for it.
    assert "overview-heatmap-account_ownership_pct" not in keys
    # The USA gdp heatmap keeps its NULL 2020 leading cell blank (z[0][0]).
    gdp = _fig(at, "overview-heatmap-gdp_real_growth")
    assert gdp["data"][0]["z"][0][0] is None
    assert gdp["data"][0]["x"][0] == "2020-01-01"
    # The unit lives on the colorbar (policy is % per annum).
    policy = _fig(at, "overview-heatmap-policy_rate")
    assert policy["data"][0]["colorbar"]["title"]["text"] == "% per annum"
    assert HEATMAP_ENCODING_NOTE in [c.value for c in at.caption]
    # NO SUMMARY_PREAMBLE inside the expander: the count-of-4 invariant holds
    # (Overview, Country, Comparison, Provenance - one each).
    assert _caption_text(at).count(SUMMARY_PREAMBLE) == 4
    # BRA: policy_rate is USA-only -> unavailable -> three heatmaps, not four.
    at.selectbox(key="overview-economy").set_value("BRA").run()
    assert not at.exception
    keys = _chart_keys(at)
    assert "overview-heatmap-policy_rate" not in keys
    for ind in ("gdp_real_growth", "cpi_inflation", "unemployment_rate"):
        assert f"overview-heatmap-{ind}" in keys
    assert _caption_text(at).count(SUMMARY_PREAMBLE) == 4


def test_dashboard_line_honors_display_modes_bar_heatmap_no_bridges(dash_env) -> None:
    at = _run_panel(dash_env)
    at.selectbox(key="chart-display-mode").set_value("Connect All Observations").run()
    assert not at.exception
    # Line view: the account survey waves leave a 2012 gap -> one bridge per
    # country (3 selected), independently calculated.
    fig = _fig(at, "comparison-view-chart")
    assert len(_json_bridges(fig)) == 3
    assert all(t["connectgaps"] is False for t in _json_analytical(fig))
    assert CONNECT_ALL_NOTE in _caption_text(at)
    # Bar view: a single bar trace, NO bridges, NO episode bands.
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    assert not at.exception
    bar = _fig(at, "comparison-bar-chart")
    assert len(bar["data"]) == 1
    assert _json_bridges(bar) == []
    assert not bar["layout"].get("shapes")
    assert not bar["layout"].get("annotations")
    # Heatmap view: a single heatmap trace, NO bridges, NO episode bands.
    at.radio(key="comparison-view").set_value("Country-by-time heatmap").run()
    assert not at.exception
    heat = _fig(at, "comparison-heatmap-chart")
    assert len(heat["data"]) == 1
    assert _json_bridges(heat) == []
    assert not heat["layout"].get("shapes")
    assert not heat["layout"].get("annotations")
    # The global display mode survives the view switches (it is view-only).
    assert at.selectbox(key="chart-display-mode").value == "Connect All Observations"
