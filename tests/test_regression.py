"""U08 regression-engine tests (subagent B: views/regression.py).

Three layers of verification, per evidence/U08/contract.md:

1. HAND PIN - an isolated synthetic fixture (evidence_label="synthetic")
   with hand-computed OLS values at abs 1e-12;
2. INDEPENDENT REFERENCE - numpy.polyfit(x, y, 1, cov=True) for slope /
   intercept / SE (sqrt(cov[0,0])) and numpy.corrcoef for r, plus PUBLISHED
   Student-t 97.5th-percentile constants for the interval. The engine uses
   a different code path (manual Sxy/Sxx + incomplete-beta inverse t), so
   the cross-check is genuinely independent. Tolerances: slope/intercept/
   r/R²/SE abs 1e-9 vs numpy (r 1e-12), t abs 1e-6 vs published, CI 1e-6;
3. REAL-DATA ACCEPTANCE PINS - the Phillips USA sample built via the FROZEN
   U07 pairing engine on live latest-vintage observations from the local
   query service (evidence/U08/real-data-pins.txt), full sample + the three
   default windows. Boundary/invalid inputs are isolated synthetic fixtures.

No secrets; the only network reads are the local query service. Run:
  env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
    ~/venvs/mp-dev/bin/python -m pytest tests/test_regression.py -q
"""

from __future__ import annotations

import ast
import csv
import dataclasses
import io
import itertools
import math
import random
from pathlib import Path

import numpy as np
import pytest

from macropulse.views import pairing, regression
from macropulse.views.client import QueryServiceError
from macropulse.views.fetch import fetch_observations

API = "http://127.0.0.1:8000"

# Published two-sided 95% Student-t critical values (independent of the
# engine's incomplete-beta inverse; pinned in evidence/U08/real-data-pins.txt).
T_PUBLISHED = {
    1: 12.706204736432095,
    2: 4.302652729911275,
    3: 3.182446305284263,
    4: 2.7764451051977987,
    5: 2.5705818366147395,
    10: 2.2281388519649385,
    15: 2.131449545559323,
    16: 2.119905299221011,
    17: 2.1098155778331806,
    30: 2.0422724563012373,
    32: 2.036933343460101,
    60: 2.0002978220142578,
    120: 1.9799304050997283,
}

# Hand fixture (ISOLATED SYNTHETIC): X=[1,2,3,4], Y=[2,3,5,6].
HAND_XS = [1.0, 2.0, 3.0, 4.0]
HAND_YS = [2.0, 3.0, 5.0, 6.0]

# Real Phillips USA pins (evidence/U08/real-data-pins.txt, numpy reference).
REAL_FULL_PIN = {
    "n": 34,
    "slope": -0.3103672548567011,
    "intercept": 4.39468610116999,
    "pearson_r": -0.35923892743972885,
    "r_squared": 0.1290526069880472,
    "slope_std_err": 0.14253236013932521,
    "df": 32,
    "ci_low": -0.6006961722619517,
    "ci_high": -0.020038337451450505,
}
REAL_WINDOW_PINS = (
    {
        "label": "1990-2007",
        "nominal_start": 1990,
        "nominal_end": 2007,
        "resolved_end": 2007,
        "actual_start": 1991,
        "actual_end": 2007,
        "n": 17,
        "slope": 0.15556213555913678,
        "intercept": 1.9091348945947195,
        "pearson_r": 0.23449580060800096,
        "r_squared": 0.05498828050278726,
        "slope_std_err": 0.16651056501735778,
        "df": 15,
        "ci_low": -0.199346733183336,
        "ci_high": 0.5104710043016096,
    },
    {
        "label": "2008-2019",
        "nominal_start": 2008,
        "nominal_end": 2019,
        "resolved_end": 2019,
        "actual_start": 2008,
        "actual_end": 2019,
        "n": 12,
        "slope": -0.07676421705812175,
        "intercept": 2.2613246999645695,
        "pearson_r": -0.14355096283644492,
        "r_squared": 0.020606878931270334,
        "slope_std_err": 0.16735212822615653,
        "df": 10,
        "ci_low": -0.44964799647540143,
        "ci_high": 0.29611956235915793,
    },
    {
        "label": "2020-latest",
        "nominal_start": 2020,
        "nominal_end": None,
        "resolved_end": 2024,
        "actual_start": 2020,
        "actual_end": 2024,
        "n": 5,
        "slope": -0.9014399572642919,
        "intercept": 8.655658754578313,
        "pearson_r": -0.675247959398433,
        "r_squared": 0.45595980667174774,
        "slope_std_err": 0.5684972786156429,
        "df": 3,
        "ci_low": -2.710652022303133,
        "ci_high": 0.9077721077745493,
    },
)

CSV_HEADER = [
    "scope",
    "label",
    "n",
    "status",
    "slope",
    "intercept",
    "pearson_r",
    "r_squared",
    "slope_std_err",
    "slope_ci_low",
    "slope_ci_high",
    "df",
    "ci_level",
    "actual_start_year",
    "actual_end_year",
]


# --- synthetic fixture helpers (every row evidence_label="synthetic") -----------


def _point(
    year: int,
    x: float,
    y: float,
    *,
    frequency: str = "annual",
    mode: str = "time_series",
    country: str = "USA",
) -> pairing.PairedPoint:
    period = f"{year}-01-01"
    return pairing.PairedPoint(
        country_iso3=country,
        x_period=period,
        y_period=period,
        x_value=float(x),
        y_value=float(y),
        x_unit="percent",
        y_unit="percent_per_year",
        x_vintage="2026-09-10",
        y_vintage="2026-09-10",
        x_evidence_label="synthetic",
        y_evidence_label="synthetic",
        x_quality_grade="ungraded",
        y_quality_grade="ungraded",
        x_transform="level",
        y_transform="level",
        lag_steps=0,
        frequency=frequency,
        mode=mode,
        aggregation=None,
        x_aggregation_n=None,
        y_aggregation_n=None,
    )


def _sample(
    points: list[pairing.PairedPoint],
    *,
    frequency: str = "annual",
    mode: str = "time_series",
) -> pairing.PairSample:
    pts = tuple(points)
    return pairing.PairSample(
        mode=mode,
        x_indicator="unemployment_rate",
        y_indicator="cpi_inflation",
        x_transform="level",
        y_transform="level",
        lag_steps=0,
        frequency=frequency,
        vintage_policy="latest",
        aggregation=None,
        x_unit="percent",
        y_unit="percent_per_year",
        date_range=None,
        countries=tuple(dict.fromkeys(p.country_iso3 for p in pts)),
        points=pts,
        exclusions=(),
        matched_y_periods=tuple(sorted({p.y_period for p in pts})),
    )


def _hand_sample() -> pairing.PairSample:
    return _sample(
        [_point(2001 + i, x, y) for i, (x, y) in enumerate(zip(HAND_XS, HAND_YS))]
    )


def _noisy_xs_ys() -> tuple[list[float], list[float]]:
    """Deterministic noisy synthetic sample: n=19 -> df=17 (a pinned t df)."""
    rng = random.Random(20261216)
    xs = [float(i) for i in range(1, 20)]
    ys = [0.8 * x + 1.5 + rng.gauss(0.0, 1.0) for x in xs]
    return xs, ys


@pytest.fixture(scope="module")
def phillips_sample() -> pairing.PairSample:
    """REAL Phillips USA annual k=0 via the frozen U07 engine (live API)."""
    try:
        x_obs = fetch_observations(
            API, "unemployment_rate", "USA", vintage_mode="latest"
        )
        y_obs = fetch_observations(API, "cpi_inflation", "USA", vintage_mode="latest")
    except QueryServiceError as exc:
        pytest.skip(f"local query service unreachable at {API}: {exc}")
    return pairing.build_pair_sample(
        x_obs,
        y_obs,
        x_indicator="unemployment_rate",
        y_indicator="cpi_inflation",
        mode="time_series",
        lag_steps=0,
        x_transform="level",
        y_transform="level",
        country_order=["USA"],
    )


def _numpy_reference(xs: list[float], ys: list[float]) -> dict[str, float]:
    """Independent OLS reference: numpy linalg (NOT the engine's Sxy/Sxx)."""
    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    coef, cov = np.polyfit(x, y, 1, cov=True)
    slope, intercept = float(coef[0]), float(coef[1])
    se = math.sqrt(float(cov[0, 0]))
    r = float(np.corrcoef(x, y)[0, 1])
    sse = float(np.sum((y - (intercept + slope * x)) ** 2))
    sst = float(np.sum((y - y.mean()) ** 2))
    return {
        "slope": slope,
        "intercept": intercept,
        "se": se,
        "r": r,
        "r_squared": 1.0 - sse / sst,
    }


def _assert_matches_numpy(
    fit: regression.RegressionFit, xs: list[float], ys: list[float]
) -> None:
    """Engine vs numpy + published t: the contract's tolerance table."""
    assert fit.status == "ok"
    ref = _numpy_reference(xs, ys)
    assert fit.slope == pytest.approx(ref["slope"], abs=1e-9)
    assert fit.intercept == pytest.approx(ref["intercept"], abs=1e-9)
    assert fit.slope_std_err == pytest.approx(ref["se"], abs=1e-9)
    assert fit.r_squared == pytest.approx(ref["r_squared"], abs=1e-9)
    assert fit.pearson_r == pytest.approx(ref["r"], abs=1e-12)
    t_pub = T_PUBLISHED[fit.df]
    assert fit.slope_ci_low == pytest.approx(ref["slope"] - t_pub * ref["se"], abs=1e-6)
    assert fit.slope_ci_high == pytest.approx(
        ref["slope"] + t_pub * ref["se"], abs=1e-6
    )


# --- pinned constants + frozen structures ----------------------------------------


def test_fit_statuses_vocabulary_exact() -> None:
    assert regression.FIT_STATUSES == (
        "ok",
        "insufficient_df",
        "constant_x",
        "constant_y",
        "insufficient_n",
        "empty",
    )


def test_methodology_constants_verbatim() -> None:
    assert regression.CI_LEVEL == 0.95
    assert regression.COVARIANCE_ESTIMATOR == (
        "Sample covariance with the (n-1) denominator ( unbiased sample covariance ); "
        "Pearson product-moment r = cov(X,Y) / (s_X * s_Y) using the same (n-1) sample "
        "standard deviations. OLS slope = Sxy / Sxx with Sxy = sum((x-xbar)(y-ybar)), "
        "Sxx = sum((x-xbar)^2); intercept = ybar - slope*xbar."
    )
    assert regression.OLS_ASSUMPTIONS == (
        "Classical linear model: linearity in parameters, exogeneity E[error|X]=0, "
        "homoskedastic errors, and no serial correlation for the slope standard error "
        "to be valid; the exact Student-t interval additionally assumes normally "
        "distributed errors. Time-series pairs are serially correlated and trending, "
        "so the standard error and interval are DESCRIPTIVE, not reliable inference. "
        "R² = 1 - SSE/SST (equals r² for simple OLS with intercept)."
    )
    assert regression.SAMPLE_POLICY == (
        "The U07 paired sample: both legs observed, one max-vintage row per "
        "(country, period), transforms applied before pairing on exact calendar keys; "
        "missing legs are excluded, never zero-filled or interpolated. n is the number "
        "of pairs. Window membership is by the Y observation year (inclusive)."
    )


def test_dataclass_field_order_and_frozen() -> None:
    assert [f.name for f in dataclasses.fields(regression.RegressionFit)] == [
        "n",
        "status",
        "slope",
        "intercept",
        "pearson_r",
        "r_squared",
        "slope_std_err",
        "slope_ci_low",
        "slope_ci_high",
        "df",
        "ci_level",
        "x_mean",
        "y_mean",
        "sxx",
        "syy",
        "sse",
        "note",
    ]
    assert [f.name for f in dataclasses.fields(regression.Window)] == [
        "label",
        "start_year",
        "end_year",
    ]
    assert [f.name for f in dataclasses.fields(regression.WindowFit)] == [
        "window",
        "nominal_start_year",
        "nominal_end_year",
        "resolved_end_year",
        "actual_start_year",
        "actual_end_year",
        "fit",
    ]
    fit = regression.fit_ols(HAND_XS, HAND_YS)
    window = regression.Window("1990-2007", 1990, 2007)
    window_fit = regression.WindowFit(window, 1990, 2007, 2007, 1991, 2007, fit)
    with pytest.raises(dataclasses.FrozenInstanceError):
        fit.slope = 0.0  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        window.start_year = 1991  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        window_fit.actual_start_year = 1992  # type: ignore[misc]


# --- hand fixture pin (isolated synthetic) ----------------------------------------


def test_hand_fixture_pin() -> None:
    fit = regression.fit_ols(HAND_XS, HAND_YS)
    assert fit.n == 4
    assert fit.df == 2
    assert fit.status == "ok"
    assert fit.ci_level == 0.95
    assert fit.slope == pytest.approx(1.4, abs=1e-12)
    assert fit.intercept == pytest.approx(0.5, abs=1e-12)
    assert fit.r_squared == pytest.approx(0.98, abs=1e-12)
    assert fit.pearson_r == pytest.approx(0.9899494936611666, abs=1e-12)
    assert fit.slope_std_err == pytest.approx(0.14142135623730956, abs=1e-12)
    assert fit.slope_ci_low == pytest.approx(0.7915130153555666, abs=1e-6)
    assert fit.slope_ci_high == pytest.approx(2.008486984644433, abs=1e-6)
    assert fit.x_mean == pytest.approx(2.5, abs=1e-12)
    assert fit.y_mean == pytest.approx(4.0, abs=1e-12)
    assert fit.sxx == pytest.approx(5.0, abs=1e-12)
    assert fit.syy == pytest.approx(10.0, abs=1e-12)
    assert fit.sse == pytest.approx(0.2, abs=1e-12)
    assert isinstance(fit.note, str) and fit.note


def test_hand_fixture_via_fit_sample_synthetic() -> None:
    sample = _hand_sample()
    assert all(p.x_evidence_label == "synthetic" for p in sample.points)
    assert all(p.y_evidence_label == "synthetic" for p in sample.points)
    assert regression.fit_sample(sample) == regression.fit_ols(HAND_XS, HAND_YS)


# --- Student-t critical values: published pins + independent closed forms ---------


@pytest.mark.parametrize("df", sorted(T_PUBLISHED))
def test_student_t_ppf_975_published(df: int) -> None:
    assert regression.student_t_ppf_975(df) == pytest.approx(T_PUBLISHED[df], abs=1e-6)


def test_student_t_df1_cauchy_closed_form() -> None:
    # t_1 is Cauchy: the 97.5th percentile is exactly tan(0.475*pi).
    assert regression.student_t_ppf_975(1) == pytest.approx(
        math.tan(0.475 * math.pi), abs=1e-9
    )


def test_student_t_monotone_and_normal_limit() -> None:
    dfs = sorted(T_PUBLISHED)
    values = [regression.student_t_ppf_975(df) for df in dfs]
    assert all(a > b for a, b in itertools.pairwise(values))
    # df -> infinity approaches the normal 97.5th percentile.
    assert regression.student_t_ppf_975(10000) == pytest.approx(
        1.959963984540054, abs=1e-3
    )


@pytest.mark.parametrize("df", [0, -1, -5, 1.5, 2.0, "2", True, None])
def test_student_t_invalid_df_raises(df: object) -> None:
    with pytest.raises(ValueError):
        regression.student_t_ppf_975(df)  # type: ignore[arg-type]


# --- independent numpy reference (hand / noisy synthetic / REAL) ------------------


def test_hand_matches_numpy_reference() -> None:
    _assert_matches_numpy(regression.fit_ols(HAND_XS, HAND_YS), HAND_XS, HAND_YS)


def test_noisy_synthetic_matches_numpy_reference() -> None:
    xs, ys = _noisy_xs_ys()
    fit = regression.fit_ols(xs, ys)
    assert fit.n == 19
    assert fit.df == 17
    _assert_matches_numpy(fit, xs, ys)


def test_real_phillips_matches_numpy_reference(
    phillips_sample: pairing.PairSample,
) -> None:
    xs = [p.x_value for p in phillips_sample.points]
    ys = [p.y_value for p in phillips_sample.points]
    _assert_matches_numpy(regression.fit_sample(phillips_sample), xs, ys)


# --- real-data acceptance pins -----------------------------------------------------


def test_real_phillips_full_pin(phillips_sample: pairing.PairSample) -> None:
    assert phillips_sample.frequency == "annual"
    assert phillips_sample.mode == "time_series"
    assert len(phillips_sample.points) == 34
    assert phillips_sample.matched_y_periods[0] == "1991-01-01"
    assert phillips_sample.matched_y_periods[-1] == "2024-01-01"
    fit = regression.fit_sample(phillips_sample)
    assert fit.n == REAL_FULL_PIN["n"]
    assert fit.df == REAL_FULL_PIN["df"]
    assert fit.status == "ok"
    assert fit.slope == pytest.approx(REAL_FULL_PIN["slope"], abs=1e-9)
    assert fit.intercept == pytest.approx(REAL_FULL_PIN["intercept"], abs=1e-9)
    assert fit.pearson_r == pytest.approx(REAL_FULL_PIN["pearson_r"], abs=1e-9)
    assert fit.r_squared == pytest.approx(REAL_FULL_PIN["r_squared"], abs=1e-9)
    assert fit.slope_std_err == pytest.approx(REAL_FULL_PIN["slope_std_err"], abs=1e-9)
    assert fit.slope_ci_low == pytest.approx(REAL_FULL_PIN["ci_low"], abs=1e-6)
    assert fit.slope_ci_high == pytest.approx(REAL_FULL_PIN["ci_high"], abs=1e-6)
    # fit_sample delegates to fit_ols on the paired values in sample order.
    xs = [p.x_value for p in phillips_sample.points]
    ys = [p.y_value for p in phillips_sample.points]
    assert fit == regression.fit_ols(xs, ys)


def test_real_phillips_window_pins(phillips_sample: pairing.PairSample) -> None:
    window_fits = regression.compare_windows(
        phillips_sample, regression.default_windows()
    )
    assert len(window_fits) == 3
    for wf, pin in zip(window_fits, REAL_WINDOW_PINS, strict=True):
        assert wf.window.label == pin["label"]
        assert wf.nominal_start_year == pin["nominal_start"]
        assert wf.nominal_end_year == pin["nominal_end"]
        assert wf.resolved_end_year == pin["resolved_end"]
        assert wf.actual_start_year == pin["actual_start"]
        assert wf.actual_end_year == pin["actual_end"]
        fit = wf.fit
        assert fit.n == pin["n"]
        assert fit.df == pin["df"]
        assert fit.status == "ok"
        assert fit.slope == pytest.approx(pin["slope"], abs=1e-9)
        assert fit.intercept == pytest.approx(pin["intercept"], abs=1e-9)
        assert fit.pearson_r == pytest.approx(pin["pearson_r"], abs=1e-9)
        assert fit.r_squared == pytest.approx(pin["r_squared"], abs=1e-9)
        assert fit.slope_std_err == pytest.approx(pin["slope_std_err"], abs=1e-9)
        assert fit.slope_ci_low == pytest.approx(pin["ci_low"], abs=1e-6)
        assert fit.slope_ci_high == pytest.approx(pin["ci_high"], abs=1e-6)
        # Each window fit equals fit_ols on the independently filtered subset.
        subset = [
            p
            for p in phillips_sample.points
            if pin["actual_start"] <= int(p.y_period[:4]) <= pin["actual_end"]
        ]
        assert fit == regression.fit_ols(
            [p.x_value for p in subset], [p.y_value for p in subset]
        )
    # The slope SIGN FLIPS across windows (+, ~0, -): structural change is
    # descriptive; no significance is inferred from slope differences.
    assert window_fits[0].fit.slope > 0.0
    assert window_fits[2].fit.slope < 0.0
    assert window_fits[0].fit.slope > 0.0 > window_fits[2].fit.slope


# --- boundary / invalid inputs (isolated synthetic) --------------------------------


def test_constant_x_all_estimates_none() -> None:
    fit = regression.fit_ols([5.0, 5.0, 5.0, 5.0], [1.0, 2.0, 3.0, 4.0])
    assert fit.status == "constant_x"
    assert fit.n == 4
    assert fit.df == 2
    assert fit.slope is None
    assert fit.intercept is None
    assert fit.pearson_r is None
    assert fit.r_squared is None
    assert fit.slope_std_err is None
    assert fit.slope_ci_low is None
    assert fit.slope_ci_high is None
    assert fit.sse is None
    assert fit.x_mean == 5.0
    assert fit.y_mean == 2.5
    assert fit.sxx == 0.0
    assert fit.syy == pytest.approx(5.0, abs=1e-12)
    assert "constant_x" in fit.note
    assert (
        regression.fit_sample(
            _sample([_point(2001 + i, 5.0, float(i + 1)) for i in range(4)])
        )
        == fit
    )


def test_constant_y_slope_zero_correlation_none() -> None:
    fit = regression.fit_ols([1.0, 2.0, 3.0, 4.0], [7.0, 7.0, 7.0, 7.0])
    assert fit.status == "constant_y"
    assert fit.slope == 0.0
    assert fit.intercept == 7.0
    assert fit.pearson_r is None
    assert fit.r_squared is None
    assert fit.slope_std_err is None
    assert fit.slope_ci_low is None
    assert fit.slope_ci_high is None
    assert fit.sse == 0.0
    assert fit.syy == 0.0
    assert "constant_y" in fit.note


def test_two_rows_insufficient_df_no_interval() -> None:
    fit = regression.fit_ols([1.0, 2.0], [2.0, 4.0])
    assert fit.status == "insufficient_df"
    assert fit.n == 2
    assert fit.df == 0
    assert fit.slope == pytest.approx(2.0, abs=1e-12)
    assert fit.intercept == pytest.approx(0.0, abs=1e-12)
    assert fit.pearson_r == 1.0
    assert fit.r_squared == 1.0
    assert fit.slope_std_err is None
    assert fit.slope_ci_low is None
    assert fit.slope_ci_high is None
    assert fit.sse == pytest.approx(0.0, abs=1e-12)
    negative = regression.fit_ols([1.0, 2.0], [4.0, 2.0])
    assert negative.status == "insufficient_df"
    assert negative.pearson_r == -1.0
    assert negative.slope == pytest.approx(-2.0, abs=1e-12)


def test_one_row_insufficient_n() -> None:
    fit = regression.fit_ols([1.0], [2.0])
    assert fit.status == "insufficient_n"
    assert fit.n == 1
    assert fit.df == 0
    assert fit.x_mean == 1.0
    assert fit.y_mean == 2.0
    for value in (
        fit.slope,
        fit.intercept,
        fit.pearson_r,
        fit.r_squared,
        fit.slope_std_err,
        fit.slope_ci_low,
        fit.slope_ci_high,
        fit.sxx,
        fit.syy,
        fit.sse,
    ):
        assert value is None


def test_empty_sample_status_empty() -> None:
    fit = regression.fit_ols([], [])
    assert fit.status == "empty"
    assert fit.n == 0
    assert fit.df == 0
    for value in (
        fit.slope,
        fit.intercept,
        fit.pearson_r,
        fit.r_squared,
        fit.slope_std_err,
        fit.slope_ci_low,
        fit.slope_ci_high,
        fit.x_mean,
        fit.y_mean,
        fit.sxx,
        fit.syy,
        fit.sse,
    ):
        assert value is None


@pytest.mark.parametrize(("xs", "ys"), [([1.0, 2.0], [1.0]), ([], [1.0]), ([1.0], [])])
def test_mismatched_lengths_raise(xs: list[float], ys: list[float]) -> None:
    with pytest.raises(ValueError):
        regression.fit_ols(xs, ys)


def test_perfect_fit_se_zero_degenerate_ci() -> None:
    fit = regression.fit_ols([1.0, 2.0, 3.0], [2.0, 4.0, 6.0])
    assert fit.status == "ok"
    assert fit.n == 3
    assert fit.df == 1
    assert fit.slope == pytest.approx(2.0, abs=1e-12)
    assert fit.intercept == pytest.approx(0.0, abs=1e-12)
    assert fit.pearson_r == pytest.approx(1.0, abs=1e-12)
    assert fit.r_squared == pytest.approx(1.0, abs=1e-12)
    assert fit.sse == 0.0
    assert fit.slope_std_err == 0.0
    assert fit.slope_ci_low == fit.slope
    assert fit.slope_ci_high == fit.slope
    assert "perfect fit" in fit.note.lower()


def test_notes_closed_per_status() -> None:
    # Same status -> identical note text (closed, deterministic per status).
    assert (
        regression.fit_ols([5.0, 5.0], [1.0, 2.0]).note
        == regression.fit_ols([9.0, 9.0, 9.0], [1.0, 2.0, 3.0]).note
    )
    assert (
        regression.fit_ols(HAND_XS, HAND_YS).note
        == regression.fit_ols(*_noisy_xs_ys()).note
    )
    for fit in (
        regression.fit_ols([], []),
        regression.fit_ols([1.0], [2.0]),
        regression.fit_ols([1.0, 2.0], [2.0, 4.0]),
        regression.fit_ols([5.0, 5.0], [1.0, 2.0]),
        regression.fit_ols([1.0, 2.0], [7.0, 7.0]),
        regression.fit_ols(HAND_XS, HAND_YS),
    ):
        assert fit.status in regression.FIT_STATUSES
        assert fit.note.startswith(fit.status)


# --- fitted line --------------------------------------------------------------------


def test_fitted_line_endpoints_span_min_max() -> None:
    fit = regression.fit_ols(HAND_XS, HAND_YS)
    line = regression.fitted_line(fit, [4.0, 1.0, 3.0, 2.0])
    assert line is not None
    (x0, y0), (x1, y1) = line
    assert x0 == 1.0
    assert x1 == 4.0
    assert y0 == pytest.approx(1.9, abs=1e-12)
    assert y1 == pytest.approx(6.1, abs=1e-12)
    single = regression.fitted_line(fit, [2.5])
    assert single is not None
    assert single[0][0] == 2.5
    assert single[1][0] == 2.5
    assert single[0][1] == pytest.approx(4.0, abs=1e-12)
    assert single[1][1] == pytest.approx(4.0, abs=1e-12)


def test_fitted_line_none_when_undefined() -> None:
    assert regression.fitted_line(regression.fit_ols(HAND_XS, HAND_YS), []) is None
    constant_x = regression.fit_ols([5.0, 5.0], [1.0, 2.0])
    assert regression.fitted_line(constant_x, [1.0, 2.0]) is None
    empty = regression.fit_ols([], [])
    assert regression.fitted_line(empty, [1.0]) is None
    one = regression.fit_ols([1.0], [2.0])
    assert regression.fitted_line(one, [1.0]) is None


def test_fitted_line_constant_y_is_flat() -> None:
    fit = regression.fit_ols([1.0, 2.0, 3.0, 4.0], [7.0, 7.0, 7.0, 7.0])
    assert regression.fitted_line(fit, [4.0, 1.0]) == ((1.0, 7.0), (4.0, 7.0))


# --- windows: defaults, guards, validation, coverage ---------------------------------


def test_default_windows_exact() -> None:
    assert regression.default_windows() == (
        regression.Window("1990-2007", 1990, 2007),
        regression.Window("2008-2019", 2008, 2019),
        regression.Window("2020-latest", 2020, None),
    )


def test_compare_windows_guard_non_annual() -> None:
    monthly = _sample(
        [_point(2020, 1.0, 2.0), _point(2021, 2.0, 3.0)], frequency="monthly"
    )
    with pytest.raises(ValueError, match="monthly"):
        regression.compare_windows(monthly, regression.default_windows())


def test_compare_windows_guard_cross_section() -> None:
    cross = _sample(
        [_point(2020, 1.0, 2.0), _point(2020, 2.0, 3.0, country="CAN")],
        mode="cross_section",
    )
    with pytest.raises(ValueError, match="cross_section"):
        regression.compare_windows(cross, regression.default_windows())


def test_compare_windows_reversed_raises(
    phillips_sample: pairing.PairSample,
) -> None:
    with pytest.raises(ValueError, match="reversed"):
        regression.compare_windows(
            phillips_sample, (regression.Window("bad", 2007, 1990),)
        )


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (1990.0, 2007),
        ("1990", 2007),
        (True, 2007),
        (1990, 2007.5),
        (1990, "2007"),
        (1990, False),
    ],
)
def test_compare_windows_invalid_year_types_raise(start: object, end: object) -> None:
    sample = _hand_sample()
    with pytest.raises(ValueError):
        regression.compare_windows(
            sample,
            (regression.Window("bad", start, end),),  # type: ignore[arg-type]
        )


def test_compare_windows_empty_sample_coverage_none() -> None:
    empty = _sample([])
    window_fits = regression.compare_windows(empty, regression.default_windows())
    assert len(window_fits) == 3
    for wf in window_fits:
        assert wf.fit.status == "empty"
        assert wf.fit.n == 0
        assert wf.actual_start_year is None
        assert wf.actual_end_year is None
        assert wf.nominal_start_year == wf.window.start_year
        assert wf.nominal_end_year == wf.window.end_year
    assert window_fits[0].resolved_end_year == 2007
    assert window_fits[2].resolved_end_year is None  # latest of an empty sample


def test_compare_windows_empty_window_coverage_none(
    phillips_sample: pairing.PairSample,
) -> None:
    (wf,) = regression.compare_windows(
        phillips_sample, (regression.Window("1800-1850", 1800, 1850),)
    )
    assert wf.fit.status == "empty"
    assert wf.fit.n == 0
    assert wf.actual_start_year is None
    assert wf.actual_end_year is None
    assert wf.resolved_end_year == 1850


def test_compare_windows_sparse_n3_ok_wide_ci(
    phillips_sample: pairing.PairSample,
) -> None:
    (wf,) = regression.compare_windows(
        phillips_sample, (regression.Window("2020-2022", 2020, 2022),)
    )
    fit = wf.fit
    assert fit.n == 3
    assert fit.status == "ok"
    assert fit.df == 1
    assert wf.actual_start_year == 2020
    assert wf.actual_end_year == 2022
    # df=1 -> t=12.706...: the interval is wide, and labeled ok (not hidden).
    width = fit.slope_ci_high - fit.slope_ci_low
    assert width == pytest.approx(2.0 * T_PUBLISHED[1] * fit.slope_std_err, abs=1e-6)
    assert width > 12.0 * fit.slope_std_err
    subset = [p for p in phillips_sample.points if 2020 <= int(p.y_period[:4]) <= 2022]
    _assert_matches_numpy(fit, [p.x_value for p in subset], [p.y_value for p in subset])


def test_compare_windows_custom_editable(phillips_sample: pairing.PairSample) -> None:
    windows = (
        regression.Window("1995-2005", 1995, 2005),
        regression.Window("2010-latest", 2010, None),
        regression.Window("1991-1991", 1991, 1991),
    )
    window_fits = regression.compare_windows(phillips_sample, windows)
    assert tuple(wf.window for wf in window_fits) == windows
    years = [int(p.y_period[:4]) for p in phillips_sample.points]
    for wf, (start, end) in zip(
        window_fits, [(1995, 2005), (2010, 2024), (1991, 1991)], strict=True
    ):
        expected_n = sum(1 for yr in years if start <= yr <= end)
        assert wf.fit.n == expected_n
        assert wf.resolved_end_year == end
        subset = [
            p for p in phillips_sample.points if start <= int(p.y_period[:4]) <= end
        ]
        assert wf.fit == regression.fit_ols(
            [p.x_value for p in subset], [p.y_value for p in subset]
        )
    assert window_fits[2].fit.n == 1
    assert window_fits[2].fit.status == "insufficient_n"
    assert window_fits[1].nominal_end_year is None
    assert window_fits[1].resolved_end_year == 2024


# --- auditable CSV export -----------------------------------------------------------


def test_export_csv_real_header_rows_full_precision(
    phillips_sample: pairing.PairSample,
) -> None:
    fit = regression.fit_sample(phillips_sample)
    window_fits = regression.compare_windows(
        phillips_sample, regression.default_windows()
    )
    text = regression.regression_export_csv(phillips_sample, fit, window_fits)
    assert "\r\n" in text  # csv writer default terminator
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == CSV_HEADER
    assert not any("causal" in column for column in rows[0])
    assert len(rows) == 1 + 1 + 3  # header + full row + one row per window
    full = rows[1]
    assert full[0] == "full"
    assert full[1] == "unemployment_rate~cpi_inflation"
    assert full[2] == "34"
    assert full[3] == "ok"
    assert full[4] == repr(fit.slope)  # full-precision repr, not rounded
    assert full[5] == repr(fit.intercept)
    assert full[6] == repr(fit.pearson_r)
    assert full[7] == repr(fit.r_squared)
    assert full[8] == repr(fit.slope_std_err)
    assert full[9] == repr(fit.slope_ci_low)
    assert full[10] == repr(fit.slope_ci_high)
    assert full[11] == "32"
    assert full[12] == "0.95"
    assert full[13] == "1991"
    assert full[14] == "2024"
    for row, wf, pin in zip(rows[2:], window_fits, REAL_WINDOW_PINS, strict=True):
        assert row[0] == "window"
        assert row[1] == pin["label"]
        assert row[2] == str(pin["n"])
        assert row[3] == "ok"
        assert row[4] == repr(wf.fit.slope)
        assert row[11] == str(pin["df"])
        assert row[12] == "0.95"
        assert row[13] == str(pin["actual_start"])
        assert row[14] == str(pin["actual_end"])


def test_export_csv_none_cells_empty_and_empty_sample() -> None:
    constant_x = _sample([_point(2001 + i, 5.0, float(i + 1)) for i in range(4)])
    fit = regression.fit_sample(constant_x)
    text = regression.regression_export_csv(constant_x, fit, ())
    rows = list(csv.reader(io.StringIO(text)))
    assert len(rows) == 2
    full = rows[1]
    assert full[0] == "full"
    assert full[2] == "4"
    assert full[3] == "constant_x"
    assert full[4:11] == [""] * 7  # undefined estimates export as empty
    assert full[11] == "2"
    assert full[12] == "0.95"
    assert full[13] == "2001"
    assert full[14] == "2004"
    empty = _sample([])
    empty_fit = regression.fit_sample(empty)
    empty_wf = regression.compare_windows(empty, regression.default_windows())
    rows = list(
        csv.reader(
            io.StringIO(regression.regression_export_csv(empty, empty_fit, empty_wf))
        )
    )
    assert len(rows) == 1 + 1 + 3
    assert rows[1][2] == "0"
    assert rows[1][3] == "empty"
    assert rows[1][4:11] == [""] * 7
    assert rows[1][13] == ""
    assert rows[1][14] == ""
    for row in rows[2:]:
        assert row[3] == "empty"
        assert row[13] == ""
        assert row[14] == ""


def test_export_csv_quote_minimal() -> None:
    sample = _hand_sample()
    fit = regression.fit_sample(sample)
    windows = (regression.Window("a,b", 2001, 2002),)
    window_fits = regression.compare_windows(sample, windows)
    text = regression.regression_export_csv(sample, fit, window_fits)
    assert '"a,b"' in text  # QUOTE_MINIMAL quotes only the field that needs it
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[2][1] == "a,b"
    assert rows[1][1] == "unemployment_rate~cpi_inflation"


# --- engine purity -------------------------------------------------------------------


def test_module_has_no_forbidden_imports() -> None:
    source = Path(regression.__file__).read_text(encoding="utf-8")
    forbidden = {"streamlit", "plotly", "numpy", "scipy"}
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & forbidden
