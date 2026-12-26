"""U16.4 worker B — comparison-view BEHAVIOR (AppTest, requirement 3 + layout).

Mirrors ``tests/test_u16_dashboard.py`` AppTest setup EXACTLY: the U07 synthetic
panel machinery + ``dash_env`` reused verbatim from ``test_research_lab`` (the
same read-only local MockTransport API, no DB writes, no new env, the same
``AppTest.from_file(DASHBOARD, default_timeout=60)``). Expectations are
hand-derived from the served rows and the contract's pinned keys/labels.

Pins the U16.4 comparison surface: 1/3/10-country renders; the 10-country line's
10 legend entries + focus identity (2.5 vs 1.75 + direct label); the NEW
horizontal-legend / height / bottom-margin layout (Worker A, additive); the
zero-coverage recovery button (key ``comparison-recover-covered``, count+names,
click sets the selection AND refreshes the chart); the partial-support caption;
common-period bar default vs latest opt-in per-bar dates; the annual 12/12-only
basis; bar/heatmap observed-cell parity; hover full precision == table values;
identical-rerun figure-JSON determinism; display-mode toggle costing ZERO API;
and focus/country change updating the annotation.

Existing pins are REFERENCED, not duplicated: the bar default/opt-in semantics
live in ``test_comparison_views::test_dashboard_latest_available_disclosure_and_recovery``
and ``test_u16_dashboard::test_latest_available_mixed_dates_notice``; the
country-view mode-switch zero-API pin in
``test_display_modes::test_dashboard_mode_switch_costs_no_api_request``; the
Brazil three-mode 0/0/4 builder pin in ``test_display_modes::test_bra_*``. This
file adds only the U16.4 comparison-context surface.

Worker A's layout tokens (horizontal legend, height, b=76) and main's dashboard
wiring land concurrently; the layout test fails pending-A until A lands. The
recovery button / caption pins target main's wiring.
"""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest
from test_comparison_views import _indicator_box
from test_research_lab import (
    COUNTRY_NAMES,
    DASHBOARD,
    PANEL_INDICATORS,
    _caption_text,
    _fig,
    _info_text,
    _obs,
    _panel_fixture,
    _panel_handler,
    _panel_rows,
)
from test_research_lab import dash_env as _u07_dash_env  # noqa: F401  (pytest fixture)

from macropulse.views.annual_comparison import ANNUAL_MEAN_DEFINITION
from macropulse.views.charts import DISPLAY_MODE_LABELS
from macropulse.views.theme import (
    ACCENT,
    COUNTRY_COLORS,
    LINE_WIDTH_CONTEXT,
    LINE_WIDTH_FOCUS,
)


@pytest.fixture
def dash_env(request):
    """Reuse the U07 synthetic-panel environment verbatim (no drift)."""
    return request.getfixturevalue("_u07_dash_env")


# The closed S01 ten-hue panel: the U07 five plus the five extra economies.
_TEN = ["BRA", "CHN", "DEU", "USA", "ZAF", "GBR", "IND", "JPN", "KOR", "MEX"]
_EXTRA_NAMES = {
    "GBR": "United Kingdom",
    "IND": "India",
    "JPN": "Japan",
    "KOR": "South Korea",
    "MEX": "Mexico",
}
_FIVE = ["BRA", "CHN", "DEU", "USA", "ZAF"]
_FOCUS_LABEL = "Focus country (heavier line + direct label)"


def _run(dash_env, rows=None, countries=None, indicators=None, counts=None):
    """Boot the dashboard on the U07 panel (optionally extended), mirroring
    test_u16_dashboard._run with the same fixtures/env/timeout."""
    counts = {} if counts is None else counts
    base_rows, base_countries, base_indicators = _panel_fixture()
    rows = base_rows if rows is None else rows
    countries = base_countries if countries is None else countries
    indicators = base_indicators if indicators is None else indicators
    dash_env(_panel_handler(rows, countries, indicators, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    return at, counts


def _ten_panel():
    """The U07 panel extended to all ten S01 economies (unemployment covered)."""
    names = {**COUNTRY_NAMES, **_EXTRA_NAMES}
    rows = _panel_rows()
    for i, c in enumerate(["GBR", "IND", "JPN", "KOR", "MEX"]):
        for y in range(2019, 2025):
            rows.append(_obs("unemployment_rate", c, f"{y}-01-01", 5.0 + i))
    countries = [{"iso3": c, "name": names[c]} for c in _TEN]
    return rows, countries, PANEL_INDICATORS


def _focus_box(at: AppTest):
    return next(s for s in at.selectbox if s.label == _FOCUS_LABEL)


def _matrix_df(at: AppTest, countries: list[str]):
    cols = ["period", *countries]
    return next(df for df in at.dataframe if list(df.value.columns) == cols)


def _analytical(fig: dict) -> list[dict]:
    return [
        t
        for t in fig["data"]
        if t.get("mode") == "lines" and t.get("hoverinfo") != "skip"
    ]


def _bridges(fig: dict) -> list[dict]:
    return [t for t in fig["data"] if t.get("hoverinfo") == "skip"]


def _chart_keys(at: AppTest) -> set[str]:
    return {e.key for e in at.get("plotly_chart")}


def _annotations(fig: dict) -> list[dict]:
    return fig["layout"].get("annotations", [])


# --- 1 / 3 / 10-country renders ------------------------------------------------


def test_single_country_comparison_line_renders(dash_env) -> None:
    at, _ = _run(dash_env)
    at.multiselect(key="comparison-countries").set_value(["USA"]).run()
    assert not at.exception
    fig = _fig(at, "comparison-view-chart")
    analytical = _analytical(fig)
    assert len(analytical) == 1
    assert analytical[0]["name"] == "USA"
    # Single series: brand accent, no legend entry, no focus direct label.
    assert analytical[0]["showlegend"] is False
    assert analytical[0]["line"]["color"] == ACCENT
    assert analytical[0]["line"]["width"] == LINE_WIDTH_FOCUS == 2.5
    assert not any(a.get("text") == "USA" for a in _annotations(fig))


def test_three_country_default_comparison_line_renders(dash_env) -> None:
    at, _ = _run(dash_env)
    # Default indicator is unemployment_rate; covered[:3] in registration order.
    assert at.multiselect(key="comparison-countries").value == ["BRA", "CHN", "DEU"]
    fig = _fig(at, "comparison-view-chart")
    analytical = _analytical(fig)
    assert [t["name"] for t in analytical] == ["BRA", "CHN", "DEU"]
    assert all(t["showlegend"] is True for t in analytical)


def test_ten_country_line_ten_legend_entries_and_focus_identity(dash_env) -> None:
    rows, countries, indicators = _ten_panel()
    at, _ = _run(dash_env, rows=rows, countries=countries, indicators=indicators)
    at.multiselect(key="comparison-countries").set_value(_TEN).run()
    assert not at.exception
    fig = _fig(at, "comparison-view-chart")
    analytical = _analytical(fig)
    assert len(analytical) == 10
    assert [t["name"] for t in analytical] == _TEN
    # Ten legend entries (every series named), entity-fixed closed-panel colors.
    assert sum(1 for t in analytical if t["showlegend"] is True) == 10
    by = {t["name"]: t for t in analytical}
    for t in analytical:
        assert t["line"]["color"] == COUNTRY_COLORS[t["name"]]
    # Focus (first selected = BRA) is emphasis: 2.5 vs the 1.75 context lines.
    assert by["BRA"]["line"]["width"] == LINE_WIDTH_FOCUS == 2.5
    for c in _TEN[1:]:
        assert by[c]["line"]["width"] == LINE_WIDTH_CONTEXT == 1.75
    # Direct label on the focus line's last observed point (BRA 2024 = 7.5).
    assert any(
        a.get("text") == "BRA" and a.get("x") == "2024-01-01" and a.get("y") == 7.5
        for a in _annotations(fig)
    )


def test_u164_horizontal_legend_height_and_margin_layout(dash_env) -> None:
    """Worker A's additive uniform layout (pending-A until charts/theme land)."""
    at, _ = _run(dash_env)
    line = _fig(at, "comparison-view-chart")
    legend = line["layout"]["legend"]
    assert legend["orientation"] == "h"
    assert legend["yanchor"] == "top"
    assert legend["y"] == -0.18
    assert legend["x"] == 0.0
    assert legend["xanchor"] == "left"
    assert legend["font"]["size"] == 11
    assert line["layout"]["autosize"] is True
    assert line["layout"]["height"] == 420
    m = line["layout"]["margin"]
    assert (m["l"], m["r"], m["t"], m["b"]) == (56, 24, 88, 76)

    at.radio(key="comparison-view").set_value("Common-period bar").run()
    bar = _fig(at, "comparison-bar-chart")
    assert bar["layout"]["legend"]["orientation"] == "h"
    assert bar["layout"]["height"] == 420
    assert bar["layout"]["margin"]["b"] == 76
    assert bar["data"][0]["showlegend"] is False  # bar semantics unchanged

    at.radio(key="comparison-view").set_value("Country-by-time heatmap").run()
    heat = _fig(at, "comparison-heatmap-chart")
    n_rows = len(heat["data"][0]["y"])
    assert heat["layout"]["height"] == max(300, 28 * n_rows + 140)
    assert heat["layout"]["margin"]["b"] == 76
    assert heat["layout"]["legend"]["orientation"] == "h"

    # Single-series line keeps showlegend=False under the new horizontal legend.
    at.radio(key="comparison-view").set_value("Line").run()
    at.multiselect(key="comparison-countries").set_value(["USA"]).run()
    single = _fig(at, "comparison-view-chart")
    assert single["data"][0]["showlegend"] is False


# --- zero-coverage recovery button (main wiring) -------------------------------


def test_empty_intersection_recovery_button_count_names_and_click(dash_env) -> None:
    at, _ = _run(dash_env)
    _indicator_box(at).set_value("policy_rate").run()
    # policy_rate is USA-only: BRA + CHN have no rows -> empty intersection.
    at.multiselect(key="comparison-countries").set_value(["BRA", "CHN"]).run()
    assert not at.exception
    assert "comparison-view-chart" not in _chart_keys(at)
    btn = at.button(key="comparison-recover-covered")
    assert btn.label == "Select 1 covered: USA"
    assert btn.proto.type == "primary"
    # No silent replacement: the selection changes ONLY on the click.
    assert at.multiselect(key="comparison-countries").value == ["BRA", "CHN"]
    btn.click().run()
    assert not at.exception
    assert at.multiselect(key="comparison-countries").value == ["USA"]
    # Stale-chart guard: the recovery rerun refreshes the chart to the covered set.
    fig = _fig(at, "comparison-view-chart")
    assert [t["name"] for t in _analytical(fig)] == ["USA"]


def test_zero_coverage_has_no_recovery_button(dash_env) -> None:
    # Remove every policy_rate row -> covered is empty -> NO button (the message
    # already directs to another indicator).
    rows = [r for r in _panel_rows() if r["indicator_id"] != "policy_rate"]
    at, _ = _run(dash_env, rows=rows)
    _indicator_box(at).set_value("policy_rate").run()
    assert not at.exception
    assert not any(b.key == "comparison-recover-covered" for b in at.button)
    assert "policy_rate" in _info_text(at)
    assert "comparison-view-chart" not in _chart_keys(at)


def test_partial_support_caption_keeps_selection(dash_env) -> None:
    at, _ = _run(dash_env)
    _indicator_box(at).set_value("policy_rate").run()
    at.multiselect(key="comparison-countries").set_value(["USA", "BRA"]).run()
    assert not at.exception
    expected = (
        "Not covered for this indicator: BRA (kept in selection; no values inferred)."
    )
    assert expected in [c.value for c in at.caption]
    assert at.multiselect(key="comparison-countries").value == ["USA", "BRA"]
    # The caption renders below EVERY view; the selection is never dropped.
    for label in ("Common-period bar", "Country-by-time heatmap", "Line"):
        at.radio(key="comparison-view").set_value(label).run()
        assert not at.exception
        assert expected in [c.value for c in at.caption]
        assert at.multiselect(key="comparison-countries").value == ["USA", "BRA"]


# --- common-period bar default vs latest opt-in --------------------------------


def test_common_period_bar_default_and_latest_opt_in_per_bar_dates(dash_env) -> None:
    """U07-panel re-pin of the bar default/opt-in (primary semantics pinned in
    test_comparison_views / test_u16_dashboard); adds the mixed-latest per-bar
    dates on this panel."""
    rows = _panel_rows() + [_obs("cpi_inflation", "BRA", "2025-01-01", 5.0)]
    at, _ = _run(dash_env, rows=rows)
    _indicator_box(at).set_value("cpi_inflation").run()
    at.multiselect(key="comparison-countries").set_value(["USA", "BRA"]).run()
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    cb = at.checkbox(key="comparison-latest-available-cpi_inflation")
    assert cb.value is False  # safe common-period default (mixed-latest unchecked)
    fig = _fig(at, "comparison-bar-chart")
    assert "common period 2024-01-01" in fig["layout"]["title"]["text"]
    assert fig["data"][0].get("text") is None  # one shared period, no per-bar text
    # Opt-in: each country's OWN latest observed period, disclosed on every bar.
    cb.check().run()
    assert not at.exception
    trace = _fig(at, "comparison-bar-chart")["data"][0]
    assert trace["x"] == ["USA", "BRA"]
    assert trace["y"] == [2.9, 5.0]  # USA 2024 = 2.9; BRA 2025 = 5.0
    assert trace["text"] == ["2024-01-01", "2025-01-01"]
    assert trace["textposition"] == "outside"
    assert "Latest available dates differ:" in _caption_text(at)


def test_annual_basis_excludes_partial_year_twelve_of_twelve_only(dash_env) -> None:
    """Cross-country 12/12 intersection: CHN 2024 is 11/12 -> the common complete
    year falls back to 2023 (never partial-averaged). Adds the multi-economy
    intersection to test_u16_dashboard's single-economy partial-year pin."""
    rows = _panel_rows()
    for m in range(1, 13):
        rows.append(_obs("policy_rate", "CHN", f"2023-{m:02d}-01", 3.0 + m * 0.01))
    for m in range(1, 12):  # 2024: Jan..Nov only -> 11/12, December missing
        rows.append(_obs("policy_rate", "CHN", f"2024-{m:02d}-01", 3.5 + m * 0.01))
    at, _ = _run(dash_env, rows=rows)
    _indicator_box(at).set_value("policy_rate").run()
    at.multiselect(key="comparison-countries").set_value(["USA", "CHN"]).run()
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    at.checkbox(key="comparison-annual-basis-policy_rate").check().run()
    assert not at.exception
    fig = _fig(at, "comparison-bar-chart")
    assert "common annual mean 2023 (12-month mean)" in fig["layout"]["title"]["text"]
    trace = fig["data"][0]
    assert trace["x"] == ["USA", "CHN"]
    # Hand-derived: mean(4.01..4.12) = 4.065; mean(3.01..3.12) = 3.065.
    assert trace["y"][0] == pytest.approx(4.065)
    assert trace["y"][1] == pytest.approx(3.065)
    assert ANNUAL_MEAN_DEFINITION in _caption_text(at)
    assert "CHN 2024 — 11/12 months observed, missing Dec" in _caption_text(at)


# --- bar / heatmap observed-cell parity + hover full precision -----------------


def test_bar_and_heatmap_observed_cell_parity_common_period(dash_env) -> None:
    at, _ = _run(dash_env)
    at.button(key="comparison-preset-all-covered").click().run()
    assert not at.exception
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    bar_fig = _fig(at, "comparison-bar-chart")
    assert "common period 2024-01-01" in bar_fig["layout"]["title"]["text"]
    bar = bar_fig["data"][0]
    assert bar["x"] == _FIVE
    bar_vals = dict(zip(bar["x"], bar["y"], strict=True))
    # Heatmap observed cell at the common period == the bar value, per country.
    at.radio(key="comparison-view").set_value("Country-by-time heatmap").run()
    heat = _fig(at, "comparison-heatmap-chart")["data"][0]
    idx = heat["x"].index("2024-01-01")
    for j, c in enumerate(_FIVE):
        assert heat["z"][j][idx] == bar_vals[c]
    # The matrix table is the text equivalent: cell == repr(value).
    row = _matrix_df(at, _FIVE).value
    row = row[row["period"] == "2024-01-01"].iloc[0]
    for c in _FIVE:
        assert row[c] == repr(bar_vals[c])


def test_chart_hover_full_precision_matches_table_values(dash_env) -> None:
    at, _ = _run(dash_env)
    at.button(key="comparison-preset-all-covered").click().run()
    assert not at.exception
    table = {r["period"]: r for r in _matrix_df(at, _FIVE).value.to_dict("records")}
    # Line: the raw value rides on y at full precision beside the provenance
    # customdata; a missing cell is named in the table, never zero.
    line = _fig(at, "comparison-view-chart")
    for t in _analytical(line):
        c = t["name"]
        for x, y in zip(t["x"], t["y"], strict=True):
            if y is None:
                assert str(table[x][c]).startswith("missing")
            else:
                assert table[x][c] == repr(y)
    # Heatmap: per-cell hovertext carries repr(value) == the table cell.
    at.radio(key="comparison-view").set_value("Country-by-time heatmap").run()
    heat = _fig(at, "comparison-heatmap-chart")["data"][0]
    for j, c in enumerate(_FIVE):
        for i, p in enumerate(heat["x"]):
            cell = heat["hovertext"][j][i]
            z = heat["z"][j][i]
            if z is None:
                assert "missing" in cell
            else:
                assert f"value: {z!r}" in cell
                assert table[p][c] == repr(z)


# --- determinism + cache neutrality + focus change -----------------------------


def test_identical_selection_rerun_identical_figure_json(dash_env) -> None:
    at, _ = _run(dash_env)
    at.button(key="comparison-preset-all-covered").click().run()
    assert not at.exception

    def spec(key: str) -> str:
        return next(e for e in at.get("plotly_chart") if e.key == key).proto.spec

    line = spec("comparison-view-chart")
    at.run()
    assert not at.exception
    assert spec("comparison-view-chart") == line
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    bar = spec("comparison-bar-chart")
    at.run()
    assert spec("comparison-bar-chart") == bar
    at.radio(key="comparison-view").set_value("Country-by-time heatmap").run()
    heat = spec("comparison-heatmap-chart")
    at.run()
    assert spec("comparison-heatmap-chart") == heat


def test_display_mode_toggle_no_extra_api_request_comparison(dash_env) -> None:
    """Comparison-context mode toggle costs ZERO /observations requests (the
    country-view pin lives in test_display_modes; mode is not a cache key)."""
    at, counts = _run(dash_env, counts={})
    before = counts.get("observations", 0)
    assert before > 0
    for label in DISPLAY_MODE_LABELS.values():
        at.selectbox(key="chart-display-mode").set_value(label).run()
        assert not at.exception
        assert counts["observations"] == before
    # The comparison figure genuinely responds to the mode (view-only change).
    at.selectbox(key="chart-display-mode").set_value("Observed Points").run()
    fig = _fig(at, "comparison-view-chart")
    assert all(t.get("mode") == "markers" for t in fig["data"])
    at.selectbox(key="chart-display-mode").set_value("Continuous Segments").run()
    fig = _fig(at, "comparison-view-chart")
    assert any(t.get("mode") == "lines" for t in fig["data"])
    assert counts["observations"] == before


def test_focus_and_country_change_update_annotation(dash_env) -> None:
    at, _ = _run(dash_env)  # default BRA CHN DEU, focus BRA
    assert _focus_box(at).value == "BRA"
    fig = _fig(at, "comparison-view-chart")
    assert any(
        a.get("text") == "BRA" and a.get("x") == "2024-01-01" and a.get("y") == 7.5
        for a in _annotations(fig)
    )
    # Focus change -> the direct label + heavier line move to the new focus.
    _focus_box(at).set_value("DEU").run()
    assert not at.exception
    fig = _fig(at, "comparison-view-chart")
    by = {t["name"]: t for t in _analytical(fig)}
    assert by["DEU"]["line"]["width"] == LINE_WIDTH_FOCUS == 2.5
    assert by["BRA"]["line"]["width"] == LINE_WIDTH_CONTEXT == 1.75
    assert any(
        a.get("text") == "DEU" and a.get("x") == "2024-01-01" and a.get("y") == 3.2
        for a in _annotations(fig)
    )
    assert not any(a.get("text") == "BRA" for a in _annotations(fig))
    # Country change -> the annotation follows the new focus (CHN 2024 = 5.1).
    at.multiselect(key="comparison-countries").set_value(["CHN", "DEU"]).run()
    _focus_box(at).set_value("CHN").run()
    assert not at.exception
    fig = _fig(at, "comparison-view-chart")
    assert any(
        a.get("text") == "CHN" and a.get("x") == "2024-01-01" and a.get("y") == 5.1
        for a in _annotations(fig)
    )
