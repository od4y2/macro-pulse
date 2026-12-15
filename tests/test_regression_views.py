"""U08 Regression / Period Comparison — frontend view pins (subagent A).

Phase 1 pins ``add_fit_line`` on ISOLATED SYNTHETIC fixtures
(evidence_label="synthetic"): exactly ONE go.Scatter(mode="lines") annotation
TRACE when the fit is defined (status ok, and the constant_y / insufficient_df
cases where slope+intercept exist), NONE when slope/intercept are None or
x_values is empty; the line is a trace NOT a layout.shape; scatter_chart stays
markers-only with zero shapes and no display_mode (U07 re-pin); theme-neutral
dashed width-2 line, showlegend True, hover names slope/intercept/R²/n at FULL
precision and hoverinfo is NOT "skip".

Phase 2 pins the labels/summary appends verbatim: REGRESSION_NOTE / NO_CAUSAL_NOTE
/ WINDOW_NOTE (exact contract strings), COVARIANCE_NOTE / ASSUMPTIONS_NOTE /
SAMPLE_POLICY_NOTE rendering B's constants verbatim, regression_caption /
window_caption / fit_unavailable_message / window_unavailable_message, and
regression_text_summary / window_comparison_summary (SUMMARY_PREAMBLE first,
honest undefined/empty/sparse naming, full precision, no causal claim).

Independence: B's statistics engine (views.regression) is built concurrently and
tested in tests/test_regression.py. Here the fit objects are the REAL pinned
RegressionFit/Window/WindowFit dataclasses (constructed directly for deterministic
full-precision text, or via fit_ols for behavior), and the sample stand-ins are
``types.SimpleNamespace`` objects exposing the pinned PairedPoint/PairSample
fields. Every expectation is calculated from the fixture values and the pinned
contract strings - never read back from the view code under test.
"""

from __future__ import annotations

import inspect
from types import SimpleNamespace

import pytest

import macropulse.views.charts as charts_mod
import macropulse.views.labels as labels_mod
import macropulse.views.summary as summary_mod
from macropulse.views import regression
from macropulse.views.charts import (
    COMPARISON_VIEWS,
    DISPLAY_MODES,
    add_fit_line,
    scatter_chart,
)
from macropulse.views.labels import (
    ASSUMPTIONS_NOTE,
    COVARIANCE_NOTE,
    NO_CAUSAL_NOTE,
    REGRESSION_NOTE,
    SAMPLE_POLICY_NOTE,
    SPARSE_WINDOW_MAX_N,
    WINDOW_NOTE,
    fit_unavailable_message,
    regression_caption,
    window_caption,
    window_unavailable_message,
)
from macropulse.views.regression import (
    CI_LEVEL,
    COVARIANCE_ESTIMATOR,
    FIT_STATUSES,
    OLS_ASSUMPTIONS,
    SAMPLE_POLICY,
    RegressionFit,
    Window,
    WindowFit,
    fit_ols,
)
from macropulse.views.summary import (
    SUMMARY_PREAMBLE,
    regression_text_summary,
    window_comparison_summary,
)
from macropulse.views.theme import (
    ACCENT,
    COUNTRY_COLORS,
    INK_SECONDARY,
    SURFACE,
)

# --- synthetic sample stand-ins (EXACT pinned PairedPoint/PairSample fields) ----


def _point(**overrides: object) -> SimpleNamespace:
    base: dict[str, object] = {
        "country_iso3": "USA",
        "x_period": "2019-01-01",
        "y_period": "2020-01-01",
        "x_value": 5.25,
        "y_value": 2.125,
        "x_unit": "percent",
        "y_unit": "percent_per_year",
        "x_vintage": "2026-01-25",
        "y_vintage": "2026-01-25",
        "x_evidence_label": "synthetic",
        "y_evidence_label": "synthetic",
        "x_quality_grade": "ungraded",
        "y_quality_grade": "ungraded",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 0,
        "frequency": "annual",
        "mode": "time_series",
        "aggregation": None,
        "x_aggregation_n": None,
        "y_aggregation_n": None,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _sample(**overrides: object) -> SimpleNamespace:
    base: dict[str, object] = {
        "mode": "time_series",
        "x_indicator": "unemployment_rate",
        "y_indicator": "cpi_inflation",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 0,
        "frequency": "annual",
        "vintage_policy": "latest",
        "aggregation": None,
        "x_unit": "percent",
        "y_unit": "percent_per_year",
        "date_range": None,
        "countries": ("USA",),
        "points": (
            _point(
                x_value=1.0, y_value=2.0, x_period="2020-01-01", y_period="2020-01-01"
            ),
            _point(
                x_value=2.0, y_value=3.0, x_period="2021-01-01", y_period="2021-01-01"
            ),
            _point(
                x_value=3.0, y_value=5.0, x_period="2022-01-01", y_period="2022-01-01"
            ),
            _point(
                x_value=4.0, y_value=6.0, x_period="2023-01-01", y_period="2023-01-01"
            ),
        ),
        "exclusions": (),
        "matched_y_periods": (
            "2020-01-01",
            "2021-01-01",
            "2022-01-01",
            "2023-01-01",
        ),
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _scatter_points() -> list[SimpleNamespace]:
    return list(_sample().points)


# --- synthetic RegressionFit fixtures (real dataclass; deterministic reprs) -----


def _fit(**overrides: object) -> RegressionFit:
    """A defined 'ok' fit carrying the hand-fixture pinned doubles (exact reprs)."""
    base: dict[str, object] = {
        "n": 4,
        "status": "ok",
        "slope": 1.4,
        "intercept": 0.5,
        "pearson_r": 0.9899494936611666,
        "r_squared": 0.98,
        "slope_std_err": 0.14142135623730956,
        "slope_ci_low": 0.7915130153555666,
        "slope_ci_high": 2.008486984644433,
        "df": 2,
        "ci_level": CI_LEVEL,
        "x_mean": 2.5,
        "y_mean": 4.0,
        "sxx": 5.0,
        "syy": 10.0,
        "sse": 0.2,
        "note": "ok: every estimate defined (synthetic fixture)",
    }
    base.update(overrides)
    return RegressionFit(**base)


def _undefined_fit(status: str, n: int) -> RegressionFit:
    """A fit whose estimates are all None except n/df (constant_x / empty / etc.)."""
    return _fit(
        n=n,
        status=status,
        slope=None,
        intercept=None,
        pearson_r=None,
        r_squared=None,
        slope_std_err=None,
        slope_ci_low=None,
        slope_ci_high=None,
        df=max(n - 2, 0),
        x_mean=None if n == 0 else 2.5,
        y_mean=None if n == 0 else 4.0,
        sxx=None if n < 2 else 5.0,
        syy=None if n < 2 else 10.0,
        sse=None,
        note=f"{status} (synthetic fixture)",
    )


def _wf(
    label: str,
    start: int,
    end: int | None,
    *,
    resolved_end: int | None,
    actual_start: int | None,
    actual_end: int | None,
    fit: RegressionFit,
) -> WindowFit:
    return WindowFit(
        window=Window(label=label, start_year=start, end_year=end),
        nominal_start_year=start,
        nominal_end_year=end,
        resolved_end_year=resolved_end,
        actual_start_year=actual_start,
        actual_end_year=actual_end,
        fit=fit,
    )


# --- phase 1: add_fit_line trace pins -------------------------------------------


def test_add_fit_line_ok_adds_exactly_one_line_trace() -> None:
    fit = fit_ols([1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 5.0, 6.0])
    assert fit.status == "ok"
    fig = scatter_chart(_scatter_points(), "T", "X", "Y")
    before = len(fig.data)
    out = add_fit_line(fig, fit, [1.0, 2.0, 3.0, 4.0])
    assert out is fig  # mutates in place, returns the same figure
    assert len(fig.data) == before + 1  # exactly ONE extra trace
    line = fig.data[-1]
    assert line.type == "scatter"
    assert line.mode == "lines"
    assert line.name == "OLS fit"
    # Endpoints span min/max of x_values at the OLS prediction (hand pin 1.4/0.5).
    assert list(line.x) == [1.0, 4.0]
    assert line.y[0] == pytest.approx(0.5 + 1.4 * 1.0, abs=1e-12)
    assert line.y[1] == pytest.approx(0.5 + 1.4 * 4.0, abs=1e-12)


def test_add_fit_line_is_a_trace_not_a_shape_and_markers_unchanged() -> None:
    fit = fit_ols([1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 5.0, 6.0])
    fig = scatter_chart(_scatter_points(), "T", "X", "Y")
    markers_before = fig.to_plotly_json()["data"]
    assert len(fig.layout.shapes) == 0
    add_fit_line(fig, fit, [1.0, 2.0, 3.0, 4.0])
    # The fit line is an additive TRACE: zero shapes, zero annotations added.
    assert len(fig.layout.shapes) == 0
    assert len(fig.layout.annotations) == 0
    j = fig.to_plotly_json()["data"]
    # The original markers trace is byte-identical (U07 markers-filter safe).
    assert j[0] == markers_before[0]
    assert j[0]["mode"] == "markers"
    assert j[-1]["mode"] == "lines"


def test_add_fit_line_undefined_slope_returns_fig_unchanged() -> None:
    cases = [
        ([5.0, 5.0, 5.0, 5.0], [1.0, 2.0, 3.0, 4.0]),  # constant_x -> slope None
        ([1.0], [2.0]),  # insufficient_n -> slope None
        ([], []),  # empty -> slope None
    ]
    for xs, ys in cases:
        fit = fit_ols(xs, ys)
        assert fit.slope is None
        fig = scatter_chart(_scatter_points(), "T", "X", "Y")
        before = fig.to_plotly_json()
        out = add_fit_line(fig, fit, [1.0, 2.0, 3.0, 4.0])
        assert out is fig
        assert fig.to_plotly_json() == before  # no trace, no shape, no edit


def test_add_fit_line_empty_x_values_returns_fig_unchanged() -> None:
    fit = fit_ols([1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 5.0, 6.0])
    fig = scatter_chart(_scatter_points(), "T", "X", "Y")
    before = fig.to_plotly_json()
    out = add_fit_line(fig, fit, [])
    assert out is fig
    assert fig.to_plotly_json() == before


def test_add_fit_line_constant_y_draws_horizontal_line_r2_named() -> None:
    fit = fit_ols([1.0, 2.0, 3.0, 4.0], [7.0, 7.0, 7.0, 7.0])
    assert fit.status == "constant_y"
    assert fit.slope == 0.0 and fit.intercept == 7.0 and fit.r_squared is None
    fig = scatter_chart(_scatter_points(), "T", "X", "Y")
    add_fit_line(fig, fit, [1.0, 2.0, 3.0, 4.0])
    assert len(fig.data) == 2
    line = fig.data[-1]
    assert line.mode == "lines"
    assert list(line.y) == [7.0, 7.0]  # horizontal at the intercept
    # Undefined R² is named honestly, never fabricated.
    assert "missing (undefined: constant_y)" in line.hovertemplate


def test_add_fit_line_insufficient_df_draws_defined_line() -> None:
    fit = fit_ols([1.0, 2.0], [2.0, 4.0])
    assert fit.status == "insufficient_df"
    assert fit.slope is not None and fit.intercept is not None
    assert fit.slope_ci_low is None  # SE/CI suppressed, but the line is defined
    fig = scatter_chart(_scatter_points(), "T", "X", "Y")
    add_fit_line(fig, fit, [1.0, 2.0])
    assert len(fig.data) == 2
    assert fig.data[-1].mode == "lines"


def test_add_fit_line_style_legend_and_hover_precision() -> None:
    fit = _fit()  # deterministic reprs: slope 1.4, intercept 0.5, R² 0.98, n 4
    fig = scatter_chart(_scatter_points(), "T", "X", "Y")
    add_fit_line(fig, fit, [1.0, 2.0, 3.0, 4.0])
    line = fig.data[-1]
    assert line.showlegend is True
    assert line.line.dash == "dash"
    assert line.line.width == 2
    assert line.line.color == INK_SECONDARY
    # Theme-neutral: not an entity hue, not the brand accent.
    assert line.line.color not in COUNTRY_COLORS.values()
    assert line.line.color != ACCENT
    # hoverinfo is NOT "skip" (an analytical line, not a visual-only bridge).
    assert line.hoverinfo != "skip"
    ht = line.hovertemplate
    assert f"slope: {fit.slope!r}" in ht
    assert f"intercept: {fit.intercept!r}" in ht
    assert f"R²: {fit.r_squared!r}" in ht
    assert f"n: {fit.n}" in ht
    assert "1.4" in ht and "0.5" in ht and "0.98" in ht


def test_add_fit_line_custom_name() -> None:
    fit = _fit()
    fig = scatter_chart(_scatter_points(), "T", "X", "Y")
    add_fit_line(fig, fit, [1.0, 2.0, 3.0, 4.0], name="Custom fit")
    assert fig.data[-1].name == "Custom fit"
    assert "Custom fit" in fig.data[-1].hovertemplate


def test_add_fit_line_signature_and_all() -> None:
    assert "add_fit_line" in charts_mod.__all__
    params = inspect.signature(add_fit_line).parameters
    assert list(params) == ["fig", "fit", "x_values", "name"]
    assert params["name"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["name"].default == "OLS fit"


def test_charts_module_does_not_import_streamlit() -> None:
    src = inspect.getsource(charts_mod)
    assert "import streamlit" not in src


# --- phase 1: scatter_chart UNCHANGED re-pin (U07) ------------------------------


def test_scatter_chart_unchanged_markers_only_zero_shapes_no_display_mode() -> None:
    params = list(inspect.signature(scatter_chart).parameters)
    assert params == ["points", "title", "xaxis_title", "yaxis_title"]
    with pytest.raises(TypeError):
        scatter_chart(_scatter_points(), "T", "X", "Y", display_mode="observed_points")
    fig = scatter_chart(_scatter_points(), "T", "X", "Y")
    j = fig.to_plotly_json()
    assert all(t["mode"] == "markers" for t in j["data"])
    assert len(fig.layout.shapes) == 0
    assert len(fig.layout.annotations) == 0
    assert j["layout"]["plot_bgcolor"] == SURFACE


def test_display_modes_and_comparison_views_unchanged() -> None:
    assert DISPLAY_MODES == ("observed_points", "continuous_segments", "connect_all")
    assert COMPARISON_VIEWS == ("line", "common_period_bar", "heatmap")


# --- phase 2: labels exact-string pins ------------------------------------------


def test_regression_note_exact() -> None:
    assert REGRESSION_NOTE == (
        "Descriptive ordinary-least-squares fit of Y on X with an intercept, on the "
        "U07 paired sample. Pearson r, R², n and a 95% Student-t slope interval are "
        "reported where valid; undefined estimates are labeled, never fabricated. "
        "Association is not causation."
    )


def test_no_causal_note_exact() -> None:
    assert NO_CAUSAL_NOTE == (
        "No causal claim is made. A fitted slope or a correlation describes "
        "association in this sample only; it does not identify a causal effect. "
        "Time-series pairs are serially correlated and trending, so treat the fit and "
        "interval as descriptive, not inference."
    )


def test_window_note_exact() -> None:
    assert WINDOW_NOTE == (
        "Editable historical windows (default 1990-2007, 2008-2019, 2020-latest) for "
        "compatible annual within-country data. Membership is by the Y observation "
        "year; actual coverage is reported and may be narrower than the nominal "
        "window. Trends, autocorrelation and structural changes differ across "
        "windows. Do NOT infer statistical significance from slope differences alone "
        "- no formal test of slope equality is performed; the comparison is "
        "descriptive."
    )


def test_estimator_notes_render_b_constants_verbatim() -> None:
    # A's notes ARE B's pinned constants (single source of truth, verbatim).
    assert COVARIANCE_NOTE == COVARIANCE_ESTIMATOR
    assert ASSUMPTIONS_NOTE == OLS_ASSUMPTIONS
    assert SAMPLE_POLICY_NOTE == SAMPLE_POLICY
    # And B's constants match the contract literals exactly.
    assert COVARIANCE_ESTIMATOR == (
        "Sample covariance with the (n-1) denominator ( unbiased sample covariance ); "
        "Pearson product-moment r = cov(X,Y) / (s_X * s_Y) using the same (n-1) sample "
        "standard deviations. OLS slope = Sxy / Sxx with Sxy = sum((x-xbar)(y-ybar)), "
        "Sxx = sum((x-xbar)^2); intercept = ybar - slope*xbar."
    )
    assert OLS_ASSUMPTIONS == (
        "Classical linear model: linearity in parameters, exogeneity E[error|X]=0, "
        "homoskedastic errors, and no serial correlation for the slope standard error "
        "to be valid; the exact Student-t interval additionally assumes normally "
        "distributed errors. Time-series pairs are serially correlated and trending, "
        "so the standard error and interval are DESCRIPTIVE, not reliable inference. "
        "R² = 1 - SSE/SST (equals r² for simple OLS with intercept)."
    )
    assert SAMPLE_POLICY == (
        "The U07 paired sample: both legs observed, one max-vintage row per "
        "(country, period), transforms applied before pairing on exact calendar keys; "
        "missing legs are excluded, never zero-filled or interpolated. n is the number "
        "of pairs. Window membership is by the Y observation year (inclusive)."
    )


def test_regression_caption_exact_lines() -> None:
    text = regression_caption(_fit())
    assert text.split("  \n") == [
        "**Regression** OLS fit of Y on X with an intercept · status ok",
        "**n** 4 pairs · **df** 2",
        "**Slope** 1.4 · **Intercept** 0.5",
        "**Pearson r** 0.9899494936611666 · **R²** 0.98",
        (
            "**Slope SE** 0.14142135623730956 · "
            "**95% slope CI** [0.7915130153555666, 2.008486984644433]"
        ),
        "**Status** ok — ok: every estimate defined (synthetic fixture)",
    ]


def test_regression_caption_undefined_named_by_status() -> None:
    text = regression_caption(_undefined_fit("constant_x", 4))
    lines = text.split("  \n")
    assert "**Slope** missing (undefined: constant_x)" in lines[2]
    assert "**Intercept** missing (undefined: constant_x)" in lines[2]
    assert "**Pearson r** missing (undefined: constant_x)" in lines[3]
    assert "**R²** missing (undefined: constant_x)" in lines[3]
    assert "**Slope SE** missing (undefined: constant_x)" in lines[4]
    assert "**95% slope CI** missing (undefined: constant_x)" in lines[4]
    assert "**n** 4 pairs · **df** 2" in lines  # n/df still defined
    assert lines[-1].startswith("**Status** constant_x —")


def test_regression_caption_single_pair_word() -> None:
    text = regression_caption(_undefined_fit("insufficient_n", 1))
    assert "**n** 1 pair · **df** 0" in text.split("  \n")


def test_window_caption_exact_lines() -> None:
    wf = _wf(
        "1990-2007",
        1990,
        2007,
        resolved_end=2007,
        actual_start=1991,
        actual_end=2007,
        fit=_fit(
            n=17,
            df=15,
            slope=0.25,
            intercept=1.5,
            pearson_r=0.5,
            r_squared=0.25,
            slope_std_err=0.1,
            slope_ci_low=0.05,
            slope_ci_high=0.45,
            note="ok (synthetic)",
        ),
    )
    assert window_caption(wf).split("  \n") == [
        "**Window** 1990-2007 · nominal 1990-2007",
        "**Actual coverage** 1991-2007",
        "**n** 17 pairs · **Slope** 0.25",
        "**95% slope CI** [0.05, 0.45] · **R²** 0.25",
        "**Status** ok — ok (synthetic)",
    ]


def test_window_caption_latest_resolved_and_sparse() -> None:
    wf = _wf(
        "2020-latest",
        2020,
        None,
        resolved_end=2024,
        actual_start=2020,
        actual_end=2024,
        fit=_fit(n=5, df=3, slope=-0.9, note="ok sparse (synthetic)"),
    )
    lines = window_caption(wf).split("  \n")
    assert (
        lines[0] == "**Window** 2020-latest · nominal 2020-latest (resolved end 2024)"
    )
    assert lines[1] == "**Actual coverage** 2020-2024"
    assert "**n** 5 pairs · sparse (n=5: wide interval, descriptive only)" in lines[2]


def test_window_caption_empty_window_named() -> None:
    wf = _wf(
        "2020-latest",
        2020,
        None,
        resolved_end=None,
        actual_start=None,
        actual_end=None,
        fit=_undefined_fit("empty", 0),
    )
    lines = window_caption(wf).split("  \n")
    assert lines[0] == (
        "**Window** 2020-latest · nominal 2020-latest (latest unresolved: empty sample)"
    )
    assert lines[1] == "**Actual coverage** no pairs in this window"
    assert "empty window (no pairs; nothing fitted, no value fabricated)" in lines[2]


def test_fit_unavailable_message_names_each_status() -> None:
    for status in (
        "constant_x",
        "constant_y",
        "insufficient_df",
        "insufficient_n",
        "empty",
    ):
        n = {
            "constant_x": 4,
            "constant_y": 4,
            "insufficient_df": 2,
            "insufficient_n": 1,
            "empty": 0,
        }[status]
        msg = fit_unavailable_message(_undefined_fit(status, n))
        assert f"({status})" in msg
        assert "never fabricated" in msg
        assert "**Recover:**" in msg
    # A defined fit has no unavailable state.
    with pytest.raises(ValueError, match="defined fit"):
        fit_unavailable_message(_fit())
    # Unknown status raises (closed vocabulary).
    with pytest.raises(ValueError, match="unknown fit status"):
        fit_unavailable_message(_fit(status="bogus"))


def test_window_unavailable_message_names_frequency_and_mode() -> None:
    monthly = _sample(frequency="monthly")
    msg = window_unavailable_message(monthly)
    assert "monthly" in msg
    assert "time_series" in msg
    assert "ANNUAL" in msg
    cross = _sample(mode="cross_section")
    msg = window_unavailable_message(cross)
    assert "cross_section" in msg
    assert "annual" in msg
    # A compatible sample has windows available -> raises.
    with pytest.raises(ValueError, match="compatible sample"):
        window_unavailable_message(_sample())


def test_sparse_window_convention_pinned() -> None:
    assert SPARSE_WINDOW_MAX_N == 5


# --- phase 2: summary pins -------------------------------------------------------


def test_regression_text_summary_preamble_first_and_content() -> None:
    fit = _fit()
    text = regression_text_summary(_sample(), fit)
    lines = text.split("\n")
    assert lines[0] == SUMMARY_PREAMBLE
    assert "Unemployment rate (%)" in text
    assert "Consumer price inflation (% per year)" in text
    assert f"**n** {fit.n} pairs" in text
    assert f"**df** {fit.df}" in text
    assert f"**status** {fit.status}" in text
    # Full precision (repr) for every defined estimate.
    assert repr(fit.slope) in text
    assert repr(fit.intercept) in text
    assert repr(fit.pearson_r) in text
    assert repr(fit.r_squared) in text
    assert repr(fit.slope_std_err) in text
    assert repr(fit.slope_ci_low) in text
    assert repr(fit.slope_ci_high) in text
    # B's constants disclosed verbatim.
    assert COVARIANCE_ESTIMATOR in text
    assert OLS_ASSUMPTIONS in text
    assert SAMPLE_POLICY in text
    # No-causal caveat is the LAST line.
    assert lines[-1] == NO_CAUSAL_NOTE
    assert text == regression_text_summary(_sample(), fit)  # deterministic


def test_regression_text_summary_undefined_named() -> None:
    text = regression_text_summary(_sample(), _undefined_fit("constant_x", 4))
    assert text.split("\n")[0] == SUMMARY_PREAMBLE
    assert "missing (undefined: constant_x)" in text
    assert text.split("\n")[-1] == NO_CAUSAL_NOTE


def test_window_comparison_summary_preamble_first_and_per_window() -> None:
    sample = _sample()
    wfs = (
        _wf(
            "1990-2007",
            1990,
            2007,
            resolved_end=2007,
            actual_start=1991,
            actual_end=2007,
            fit=_fit(
                n=17,
                df=15,
                slope=0.25,
                r_squared=0.25,
                slope_ci_low=0.05,
                slope_ci_high=0.45,
                note="ok (synthetic)",
            ),
        ),
        _wf(
            "2020-latest",
            2020,
            None,
            resolved_end=2024,
            actual_start=2020,
            actual_end=2024,
            fit=_fit(
                n=5,
                df=3,
                slope=-0.9,
                r_squared=0.45,
                slope_ci_low=-2.7,
                slope_ci_high=0.9,
                note="ok sparse (synthetic)",
            ),
        ),
        _wf(
            "2030-latest",
            2030,
            None,
            resolved_end=None,
            actual_start=None,
            actual_end=None,
            fit=_undefined_fit("empty", 0),
        ),
    )
    text = window_comparison_summary(sample, wfs)
    lines = text.split("\n")
    assert lines[0] == SUMMARY_PREAMBLE
    assert "**1990-2007**" in text
    assert "actual coverage 1991-2007" in text
    assert "n 17 pairs" in text
    assert "slope 0.25" in text
    assert "95% CI [0.05, 0.45]" in text
    assert "R² 0.25" in text
    # Sparse window flagged.
    assert "sparse (n=5: wide interval, descriptive only)" in text
    # Empty window named honestly.
    assert "empty window (no pairs; nothing fitted, no value fabricated)" in text
    assert "actual coverage no pairs in this window" in text
    # WINDOW_NOTE caution is the LAST line (verbatim).
    assert lines[-1] == WINDOW_NOTE
    assert text == window_comparison_summary(sample, wfs)  # deterministic


def test_window_comparison_summary_no_windows() -> None:
    text = window_comparison_summary(_sample(), ())
    lines = text.split("\n")
    assert lines[0] == SUMMARY_PREAMBLE
    assert "- **No windows** — no window fits to compare." in lines
    assert lines[-1] == WINDOW_NOTE


def test_summary_and_labels_modules_component_free() -> None:
    for mod in (summary_mod, labels_mod):
        src = inspect.getsource(mod)
        assert "import streamlit" not in src
        assert "import plotly" not in src


def test_regression_module_is_pure() -> None:
    # B's engine carries no component imports (A depends on it being pure).
    src = inspect.getsource(regression)
    assert "import streamlit" not in src
    assert "import plotly" not in src
    assert FIT_STATUSES == (
        "ok",
        "insufficient_df",
        "constant_x",
        "constant_y",
        "insufficient_n",
        "empty",
    )
    assert CI_LEVEL == 0.95
