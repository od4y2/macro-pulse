"""U08 Regression and Period Comparison — headless dashboard wiring (AppTest).

Runs ``app/dashboard.py`` headlessly over the SAME isolated synthetic panel as
tests/test_research_lab.py (every served row ``evidence_label="synthetic"``), so
the U07 pairing wiring and the U08 regression panel are exercised together. The
panel machinery (dash_env / _run_panel / _fig / _scatter_markers / _download_spy)
is IMPORTED from test_research_lab to avoid drift; every regression expectation
is a HAND-DERIVED constant computed independently with numpy.polyfit(cov=True) +
a numerically-integrated Student-t quantile (evidence/U08/synthetic-app-test-pins.txt),
never read back from the wiring or the regression engine under test.

Synthetic USA Phillips k=0 pairs 2019-2024 (2018 unemployment NULL excluded):
  X=[4.0,8.0,5.0,3.5,3.6,4.0], Y=[1.8,1.2,4.7,8.0,4.1,2.9].
"""

from __future__ import annotations

import math

import pytest
from test_research_lab import (
    _caption_text,
    _download_spy,
    _fig,
    _info_text,
    _markdown_text,
    _run_panel,
    _scatter_count,
    _scatter_markers,
)
from test_research_lab import dash_env as _u07_dash_env  # noqa: F401  (pytest fixture)

from macropulse.views.labels import NO_CAUSAL_NOTE, REGRESSION_NOTE, WINDOW_NOTE
from macropulse.views.summary import SUMMARY_PREAMBLE


@pytest.fixture
def dash_env(request):
    """Reuse the U07 synthetic-panel environment verbatim (no drift).

    The U07 ``dash_env`` fixture is imported under a private alias so pytest
    registers it; this local fixture delegates via ``getfixturevalue``. Keeping
    ``dash_env`` a locally-decorated fixture means the test parameters reference
    a recognized fixture (not an imported-name shadow), so ruff F811 is satisfied
    without suppressing any check or altering the U07 environment.
    """
    return request.getfixturevalue("_u07_dash_env")


# Independent synthetic pins (numpy.polyfit cov + numeric Student-t).
FULL = {
    "n": 6,
    "slope": -0.7976041072447234,
    "intercept": 7.518779235596122,
    "pearson_r": -0.555577128721943,
    "r_squared": 0.3086659459589183,
    "slope_std_err": 0.5968387362387553,
    "df": 4,
    "ci_low": -2.4546940965330437,
    "ci_high": 0.8594858820435968,
    "status": "ok",
}
WIN_2020 = {
    "n": 5,
    "slope": -0.9451879271070616,
    "intercept": 8.735805808656036,
    "r_squared": 0.4943361153351017,
    "df": 3,
    "ci_low": -2.701648564921777,
    "ci_high": 0.8112727107076538,
    "status": "ok",
}
TOL = 1e-9  # slope/intercept/r/R²/SE vs numpy (contract tolerance)
# CI tolerance is the contract's documented 1e-6: the implementation's
# incomplete-beta Student-t and the reference's grid-integrated t agree to ~1e-9
# in t, which propagates to ~1e-9*SE in the interval bounds (still << 1e-6).
TOL_CI = 1e-6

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
_WIN_COLS = [
    "window",
    "nominal",
    "actual coverage",
    "n",
    "slope",
    "95% CI low",
    "95% CI high",
    "R²",
    "status",
]
_REG_CSV_HEADER = (
    "scope,label,n,status,slope,intercept,pearson_r,r_squared,slope_std_err,"
    "slope_ci_low,slope_ci_high,df,ci_level,actual_start_year,actual_end_year"
)


def _fit_df(at):
    return next(df for df in at.dataframe if list(df.value.columns) == _FIT_COLS)


def _win_df(at):
    return next(df for df in at.dataframe if list(df.value.columns) == _WIN_COLS)


def _num(cell) -> float:
    return float(cell)


def _fit_line_traces(fig: dict) -> list[dict]:
    return [t for t in fig["data"] if t.get("mode") == "lines"]


# --- wiring tests ------------------------------------------------------------


def test_regression_panel_default_phillips_fit(dash_env) -> None:
    """The default Phillips USA sample renders a descriptive OLS fit whose stats
    match the independent numpy reference within tolerance; summary-first embeds
    the preamble; the no-causal-claim note is present."""
    at = _run_panel(dash_env)
    assert not at.exception
    row = _fit_df(at).value.iloc[0]
    assert int(row["n"]) == FULL["n"]
    assert int(row["df"]) == FULL["df"]
    assert row["status"] == FULL["status"]
    for col, key in (
        ("slope", "slope"),
        ("intercept", "intercept"),
        ("Pearson r", "pearson_r"),
        ("R²", "r_squared"),
        ("slope SE", "slope_std_err"),
        ("95% CI low", "ci_low"),
        ("95% CI high", "ci_high"),
    ):
        tol = TOL_CI if "CI" in col else TOL
        assert math.isclose(_num(row[col]), FULL[key], abs_tol=tol), (col, row[col])
    # summary FIRST, component-free, embeds the preamble.
    summaries = [
        m.value for m in at.markdown if (m.value or "").startswith(SUMMARY_PREAMBLE)
    ]
    assert any("Regression" in s or "slope" in s for s in summaries)
    caps = _caption_text(at)
    assert REGRESSION_NOTE in caps
    assert NO_CAUSAL_NOTE in caps


def test_regression_fit_line_trace_markers_unchanged(dash_env) -> None:
    """The fitted line is ONE extra line trace; the U07 markers traces (count 6)
    and zero shapes are UNCHANGED. The line spans the X range at yhat=a+b*x."""
    at = _run_panel(dash_env)
    fig = _fig(at, "research-lab-chart")
    assert _scatter_count(fig) == 6  # U07 markers count preserved
    assert len(_scatter_markers(fig)) == 1
    assert fig["layout"].get("shapes", []) == []  # fit line is a trace, not a shape
    lines = _fit_line_traces(fig)
    assert len(lines) == 1
    ln = lines[0]
    assert ln["name"] == "OLS fit"
    xs = [4.0, 8.0, 5.0, 3.5, 3.6, 4.0]
    xmin, xmax = min(xs), max(xs)
    assert list(ln["x"]) == [xmin, xmax]
    b, a = FULL["slope"], FULL["intercept"]
    assert math.isclose(ln["y"][0], a + b * xmin, abs_tol=TOL)
    assert math.isclose(ln["y"][1], a + b * xmax, abs_tol=TOL)


def test_regression_window_table_annual(dash_env) -> None:
    """Annual within-country data offers three editable windows; actual coverage
    is reported (1990-2007 empty, 2008-2019 one row, 2020-latest five rows)."""
    at = _run_panel(dash_env)
    wdf = _win_df(at).value
    assert len(wdf) == 3
    by_label = {r["window"]: r for _, r in wdf.iterrows()}
    # default windows resolve latest -> 2024 (max paired Y year).
    assert "1990-2007" in by_label
    assert "2008-2019" in by_label
    assert "2020-2024" in by_label
    assert int(by_label["1990-2007"]["n"]) == 0
    assert by_label["1990-2007"]["status"] == "empty"
    assert by_label["1990-2007"]["actual coverage"] == "none"
    assert int(by_label["2008-2019"]["n"]) == 1
    assert by_label["2008-2019"]["status"] == "insufficient_n"
    w20 = by_label["2020-2024"]
    assert int(w20["n"]) == WIN_2020["n"]
    assert w20["status"] == WIN_2020["status"]
    assert w20["actual coverage"] == "2020-2024"
    assert math.isclose(_num(w20["slope"]), WIN_2020["slope"], abs_tol=TOL)
    assert math.isclose(_num(w20["95% CI low"]), WIN_2020["ci_low"], abs_tol=TOL_CI)
    assert math.isclose(_num(w20["95% CI high"]), WIN_2020["ci_high"], abs_tol=TOL_CI)
    assert WINDOW_NOTE in _caption_text(at)
    # window comparison summary is component-free + preamble first.
    assert any(
        (m.value or "").startswith(SUMMARY_PREAMBLE)
        and "window" in (m.value or "").lower()
        for m in at.markdown
    )


def test_regression_window_edit_recomputes_no_fetch(dash_env) -> None:
    """Editing a window year recomputes the fit PURE client-side: zero extra
    /observations requests (cache neutrality, the U06/U07 pattern)."""
    counts: dict = {}
    at = _run_panel(dash_env, counts)
    baseline = counts["observations"]
    # Narrow window 3 to 2021-2024 -> n=4, still ok; no fetch.
    at.number_input(key="research-lab-window-2-start").set_value(2021).run()
    assert not at.exception
    assert counts["observations"] == baseline
    wdf = _win_df(at).value
    row = next(r for _, r in wdf.iterrows() if r["window"] == "2021-2024")
    assert int(row["n"]) == 4
    assert row["actual coverage"] == "2021-2024"


def test_regression_cross_section_window_unavailable(dash_env) -> None:
    """A cross-sectional sample still gets a descriptive fit, but the annual
    window comparison is an honest unavailable state (no window table)."""
    at = _run_panel(dash_env)
    at.radio(key="research-lab-mode").set_value("Cross-sectional (one period)").run()
    assert not at.exception
    # financial-inclusion cross-section: internet vs account at the common period.
    at.selectbox(key="research-lab-x").set_value("internet_users_pct").run()
    at.selectbox(key="research-lab-y").set_value("account_ownership_pct").run()
    assert not at.exception
    assert not any(list(df.value.columns) == _WIN_COLS for df in at.dataframe)
    assert "annual" in _info_text(at).lower() or "window" in _info_text(at).lower()
    # the fit table still renders for the cross-section.
    assert any(list(df.value.columns) == _FIT_COLS for df in at.dataframe)


def test_regression_csv_export(dash_env) -> None:
    """The regression CSV carries the exact pinned header and one full row plus
    one row per window (4 data rows for the annual default), full precision."""
    at = _run_panel(dash_env)
    captured: list = []
    with _download_spy(captured):
        at.run()
    assert not at.exception
    caps = [
        c
        for c in captured
        if (c["file_name"] or "").startswith("macropulse-regression-")
    ]
    assert len(caps) == 1
    data = caps[0]["data"]
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    lines = data.splitlines()
    assert lines[0] == _REG_CSV_HEADER
    assert len(lines) - 1 == 4  # full + 3 windows
    assert lines[1].startswith("full,")
    assert caps[0]["mimetype"] == "text/csv"
    assert caps[0]["file_name"] == (
        "macropulse-regression-unemployment_rate-cpi_inflation.csv"
    )


def test_regression_no_causal_claim(dash_env) -> None:
    """No causal claim is rendered: the no-causal note is present and the
    regression text never asserts causation."""
    at = _run_panel(dash_env)
    text = (_markdown_text(at) + "\n" + _caption_text(at)).lower()
    assert NO_CAUSAL_NOTE.lower() in text
    assert "causal" in text  # the disclaimer names causation to deny it
    for bad in ("causes", "causal effect identified", "proves that", "drives"):
        assert bad not in text


def test_regression_reversed_window_year_honest_state(dash_env) -> None:
    """A user-edited window whose start year is AFTER its end year is an honest
    recovery warning (no crash, no fabricated fit): compare_windows' ValueError
    guard is never reached because the caller renders the reversed-window state
    first. The full-sample fit table still renders; no window table is drawn."""
    at = _run_panel(dash_env)
    assert not at.exception
    # Window 3 defaults to 2020-2024; force its start past the end -> reversed.
    at.number_input(key="research-lab-window-2-start").set_value(2025).run()
    assert not at.exception
    warns = [w.value for w in at.warning]
    assert any("reversed" in (w or "").lower() for w in warns), warns
    assert any("2025-2024" in (w or "") for w in warns), warns
    assert not any(list(df.value.columns) == _WIN_COLS for df in at.dataframe)
    assert any(list(df.value.columns) == _FIT_COLS for df in at.dataframe)


def test_regression_reversed_y_window_then_reset_no_crash(dash_env) -> None:
    """Regression for the browser-smoke failure: reversing the Y window skips the
    regression panel, so Streamlit cleans up the window number-input state; the
    intermediate reset run re-defaults the 'latest' end year to a smaller year
    that then sticks. Resetting the Y window to full range must NOT crash with
    'window ... is reversed' - the caller guards reversed windows honestly. The
    scatter markers are restored (6 synthetic pairs)."""
    at = _run_panel(dash_env)
    assert not at.exception
    at.selectbox(key="research-lab-start").set_value("2024-01-01").run()
    at.selectbox(key="research-lab-end").set_value("2019-01-01").run()
    assert not at.exception  # reversed Y window -> honest warning, panel skipped
    at.selectbox(key="research-lab-start").set_value("(full range)").run()
    at.selectbox(key="research-lab-end").set_value("(full range)").run()
    assert not at.exception  # must not raise 'window ... is reversed'
    fig = _fig(at, "research-lab-chart")
    assert _scatter_count(fig) == 6  # sample restored
