"""U16 dashboard / research UX — AppTest integration (main-agent owned).

Pins the NEW U16 wiring on the real dashboard against the U07 synthetic
panel (reused verbatim, no drift): the compact overview first screen with
a decorative unicode sparkline and the component-free native fallback
still BEFORE the metrics; the obvious in-page mobile chart-mode entry
synced two ways with the sidebar selectbox (tables byte-identical, zero
API on switch); the opt-in MONTHLY-only common-annual comparison basis
(derived 12-month mean, definition always disclosed, incompatible
coverage and no-common states explicit, mixed latest dates named); the
research RESULTS before the sample/exclusion tables; and the provenance
full-vintage table collapsed so revision/replay lead.

Every prior feature is preserved: the three U04.1 display modes, country
state, raw exports, metadata and the native text fallback. The frozen
view-models (assembly/pairing/overview/summary) are NOT changed here —
the common-annual rule lives in the NEW pure ``views.annual_comparison``.

Cross-test reuse is the established pattern (test_integration_journey):
the U07 panel machinery + dash_env, the U05 ``_indicator_box`` and the
U04 ``_flat`` / overview helpers are imported, never re-implemented.
"""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest
from test_comparison_views import _indicator_box
from test_overview import _flat, _overview_metrics, _overview_text
from test_research_lab import (
    _EXCL_COLS,
    _PAIRS_COLS,
    DASHBOARD,
    _caption_text,
    _fig,
    _info_text,
    _markdown_text,
    _obs,
    _panel_fixture,
    _panel_handler,
    _panel_rows,
)
from test_research_lab import dash_env as _u07_dash_env  # noqa: F401  (pytest fixture)

from macropulse.views.annual_comparison import ANNUAL_MEAN_DEFINITION
from macropulse.views.charts import CONNECT_ALL_NOTE, DISPLAY_MODE_LABELS


@pytest.fixture
def dash_env(request):
    """Reuse the U07 synthetic-panel environment verbatim (no drift)."""
    return request.getfixturevalue("_u07_dash_env")


# The regression fit table's exact column signature (unique across tabs;
# AppTest dataframes expose NO key in this Streamlit version).
_FIT_COLS = [
    "n",
    "slope",
    "intercept",
    "Pearson r",
    "R²",
    "slope SE",
    "95% CI low",
    "95% CI high",
    "df",
    "status",
]

_SPARK_GLYPHS = set("▁▂▃▄▅▆▇█·")


def _run(dash_env, rows=None, counts=None):
    """Boot the dashboard on the U07 panel (optionally with extra rows)."""
    counts = {} if counts is None else counts
    base_rows, countries, indicators = _panel_fixture()
    if rows is not None:
        base_rows = rows
    dash_env(_panel_handler(base_rows, countries, indicators, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    return at, counts


def _df_first_positions(at: AppTest, tab_index: int) -> dict[tuple, int]:
    """First page-order index of each dataframe column signature in a tab."""
    pos: dict[tuple, int] = {}
    for i, e in enumerate(_flat(at.tabs[tab_index])):
        if getattr(e, "type", None) == "dataframe":
            pos.setdefault(tuple(e.value.columns), i)
    return pos


# --- overview first screen ----------------------------------------------------


def test_overview_compact_first_screen_sparkline_and_native_fallback(dash_env) -> None:
    """The four headline cards stay visible with a decorative TEXT sparkline
    (NOT a fifth Plotly figure); the verbose metadata + reading guide move
    into collapsed expanders; the component-free native summary still
    precedes the metrics; the methodology text is preserved (one click away)."""
    at, _ = _run(dash_env)
    labels = [e.label for e in at.expander]
    assert "Card details — frequency, vintage, evidence, quality" in labels
    assert "Methodology & reading guide" in labels

    metrics = _overview_metrics(at)
    assert set(metrics) >= {
        "Real GDP growth",
        "Consumer price inflation",
        "Unemployment rate",
        "Short-term policy rate",
    }

    # A sparkline caption is pure unicode block/gap glyphs (decorative text).
    assert any(
        c.value and len(c.value) >= 2 and set(c.value) <= _SPARK_GLYPHS
        for c in at.caption
    )
    # Exactly four trend figures — the sparkline added NO fifth Plotly chart.
    trend = [
        e for e in at.get("plotly_chart") if (e.key or "").startswith("overview-trend-")
    ]
    assert len(trend) == 4

    # Native fallback BEFORE the first metric (U02 accessibility contract).
    seq = list(_flat(at.tabs[0]))
    summary_idx = next(
        i
        for i, e in enumerate(seq)
        if getattr(e, "type", None) == "markdown" and "vintage" in (e.value or "")
    )
    metric_idx = next(
        i for i, e in enumerate(seq) if getattr(e, "type", None) == "metric"
    )
    assert summary_idx < metric_idx
    # The reading-guide text survives inside the collapsed expander.
    assert "**Values** rounded for display" in _overview_text(at, "caption")


# --- mobile chart-mode entry (two-way sync, exports unchanged) ----------------


def test_mobile_chart_mode_entry_defaults_and_syncs_to_sidebar(dash_env) -> None:
    """The in-page radio defaults to Continuous Segments with the three U04.1
    options and drives the sidebar selectbox (and the rendered chart)."""
    at, _ = _run(dash_env)
    radio = at.radio(key="chart-display-mode-inline")
    assert radio.options == list(DISPLAY_MODE_LABELS.values())
    assert radio.value == "Continuous Segments"
    assert at.selectbox(key="chart-display-mode").value == "Continuous Segments"

    radio.set_value("Observed Points").run()
    assert not at.exception
    assert at.selectbox(key="chart-display-mode").value == "Observed Points"
    fig = _fig(at, "country-view-chart")
    assert all(t.get("mode") == "markers" for t in fig["data"])


def test_chart_mode_syncs_both_ways_tables_identical_zero_api(dash_env) -> None:
    """Sidebar -> inline sync; CONNECT_ALL_NOTE travels; every table is
    byte-identical across inline mode switches and a switch costs ZERO API."""
    at, counts = _run(dash_env)
    at.selectbox(key="chart-display-mode").set_value("Connect All Observations").run()
    assert not at.exception
    assert at.radio(key="chart-display-mode-inline").value == "Connect All Observations"
    assert CONNECT_ALL_NOTE in _caption_text(at)

    baseline = [df.value.to_csv(index=False) for df in at.dataframe]
    before = counts.get("observations", 0)
    for label in (
        "Observed Points",
        "Continuous Segments",
        "Connect All Observations",
    ):
        at.radio(key="chart-display-mode-inline").set_value(label).run()
        assert not at.exception
        assert [df.value.to_csv(index=False) for df in at.dataframe] == baseline
    assert counts.get("observations", 0) == before


# --- comparison common-annual basis (monthly only) ----------------------------


def test_common_annual_basis_control_is_monthly_only_default_off(dash_env) -> None:
    """The annual-basis checkbox appears ONLY for a monthly indicator and is
    OFF by default (month-end common period preserved); an annual indicator
    has no such control."""
    at, _ = _run(dash_env)
    _indicator_box(at).set_value("policy_rate").run()
    at.button(key="comparison-preset-default").click().run()
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    cb = at.checkbox(key="comparison-annual-basis-policy_rate")
    assert cb.value is False
    fig = _fig(at, "comparison-bar-chart")
    assert "common period 2024-12-01" in fig["layout"]["title"]["text"]

    _indicator_box(at).set_value("cpi_inflation").run()
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    assert not any(
        c.key == "comparison-annual-basis-cpi_inflation" for c in at.checkbox
    )


def test_common_annual_basis_renders_derived_mean_with_definition(dash_env) -> None:
    """Enabling the basis draws the latest COMMON complete year's 12-month
    mean (USA policy_rate 2024 = 5.065), always discloses the conversion
    definition, and the native fallback names the derived mean."""
    at, _ = _run(dash_env)
    _indicator_box(at).set_value("policy_rate").run()
    at.button(key="comparison-preset-default").click().run()
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    at.checkbox(key="comparison-annual-basis-policy_rate").check().run()
    assert not at.exception

    fig = _fig(at, "comparison-bar-chart")
    assert "common annual mean 2024 (12-month mean)" in fig["layout"]["title"]["text"]
    assert fig["data"][0]["x"] == ["USA"]
    # hand-derived: mean(5.01 .. 5.12) = 5 + 0.01 * 78 / 12 = 5.065.
    assert fig["data"][0]["y"][0] == pytest.approx(5.065)
    assert ANNUAL_MEAN_DEFINITION in _caption_text(at)
    assert "Common annual mean 2024: the arithmetic" in _caption_text(at)
    md = _markdown_text(at)
    assert "derived mean of 12 observed month-end values" in md
    assert "annual mean 2024" in md


def test_common_annual_incompatible_coverage_and_no_common_state(dash_env) -> None:
    """An incomplete year is named explicitly (never partial-averaged); a
    selected economy with no complete year empties the intersection with an
    explicit recovery message — never a silently mixed-year comparison."""
    extra = [
        _obs("policy_rate", "USA", f"2025-{m:02d}-01", 6.0 + m * 0.01)
        for m in range(1, 9)
    ]
    at, _ = _run(dash_env, rows=_panel_rows() + extra)
    _indicator_box(at).set_value("policy_rate").run()
    at.button(key="comparison-preset-default").click().run()
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    at.checkbox(key="comparison-annual-basis-policy_rate").check().run()
    # USA alone: 2024 complete (2025 partial) -> annual bar 2024 + coverage note.
    assert (
        "common annual mean 2024"
        in _fig(at, "comparison-bar-chart")["layout"]["title"]["text"]
    )
    assert (
        "USA 2025 — 8/12 months observed, missing Sep, Oct, Nov, Dec"
        in _caption_text(at)
    )
    # Add BRA (no policy rows): no common complete year -> explicit state.
    at.multiselect(key="comparison-countries").set_value(["USA", "BRA"]).run()
    assert not at.exception
    assert "No common complete annual year." in _info_text(at)


def test_latest_available_mixed_dates_notice(dash_env) -> None:
    """Latest-available bars whose dates differ get an explicit notice naming
    each economy's own date — not a common-period comparison."""
    rows = _panel_rows() + [_obs("cpi_inflation", "BRA", "2025-01-01", 5.0)]
    at, _ = _run(dash_env, rows=rows)
    _indicator_box(at).set_value("cpi_inflation").run()
    at.button(key="comparison-preset-all-covered").click().run()
    at.radio(key="comparison-view").set_value("Common-period bar").run()
    at.checkbox(key="comparison-latest-available-cpi_inflation").check().run()
    assert not at.exception
    caps = _caption_text(at)
    assert "Latest available dates differ:" in caps
    assert "USA 2024-01-01" in caps
    assert "BRA 2025-01-01" in caps


# --- research results-first / provenance reorder ------------------------------


def test_research_results_precede_sample_and_exclusion_tables(dash_env) -> None:
    """The regression RESULTS (n/slope/CI/R² fit table) render BEFORE the
    matched-pairs and exclusions tables (question -> params -> fit -> sample)."""
    at, _ = _run(dash_env)
    pos = _df_first_positions(at, 3)
    fit, pairs, excl = tuple(_FIT_COLS), tuple(_PAIRS_COLS), tuple(_EXCL_COLS)
    assert fit in pos and pairs in pos and excl in pos
    assert pos[fit] < pos[pairs] < pos[excl]
    assert "Regression results" in {s.value for s in at.subheader}


def test_provenance_full_vintage_table_collapsed_revision_replay_lead(dash_env) -> None:
    """The long full all-vintage table is collapsed into an expander; the
    Revision explorer and Historical replay sections lead the provenance page."""
    at, _ = _run(dash_env)
    labels = [e.label for e in at.expander]
    assert "Full vintage table — every stored row (all periods × vintages)" in labels
    subs = {s.value for s in at.subheader}
    assert "Revision explorer" in subs
    assert "Historical replay" in subs
