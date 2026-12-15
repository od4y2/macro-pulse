"""Pure regression / period-comparison statistics engine (unit U08).

Consumes the FROZEN U07 paired sample (``views.pairing``) and adds Pearson
r, OLS-with-intercept, the fitted line, R², n and a labeled 95% Student-t
slope interval where valid, plus editable historical-window comparison.
Everything here is a deterministic function of the paired values - no I/O,
no clock reads, no streamlit/plotly/numpy imports - so the engine tests as
data, like the rest of the view layer.

Governance carried into the estimates:

- the covariance/assumption/sample-policy wording is PINNED verbatim in
  ``COVARIANCE_ESTIMATOR`` / ``OLS_ASSUMPTIONS`` / ``SAMPLE_POLICY`` (the
  frontend embeds them unchanged);
- undefined estimates are labeled through the closed ``FIT_STATUSES``
  vocabulary and suppressed (None), NEVER fabricated: no interval when
  df < 1, no correlation when a leg has zero variance;
- sums are compensated (``math.fsum``); the Student-t 97.5th percentile is
  computed from the regularized incomplete beta function (Lentz continued
  fraction + ``math.lgamma``) with bisection - no scipy;
- association is DESCRIPTIVE, never causation: time-series pairs are
  serially correlated and trending, and slope differences across windows
  are not a significance test (U08 makes no causal claim anywhere).
"""

from __future__ import annotations

import csv
import io
import math
from collections.abc import Sequence
from dataclasses import dataclass

from macropulse.views import pairing
from macropulse.views.assembly import MISSING, _fmt_value

# --- closed vocabularies + pinned methodology text (exact per the contract) -----

FIT_STATUSES = (
    "ok",  # n>=3, Sxx>0, Syy>0, df>=1: every estimate defined
    "insufficient_df",  # n==2, Sxx>0, Syy>0: slope/intercept/r/R² defined (R²=1),
    #   df==0 -> SE/CI suppressed (None), labeled
    "constant_x",  # n>=2, Sxx==0: slope/intercept/r/R²/SE/CI all None
    "constant_y",  # n>=2, Sxx>0, Syy==0: slope=0.0, intercept=mean(Y),
    #   r/R²/SE/CI None (zero Y variance -> correlation undefined)
    "insufficient_n",  # n==1: only n defined; everything else None
    "empty",  # n==0: only n defined; everything else None
)
CI_LEVEL = 0.95
COVARIANCE_ESTIMATOR = (
    "Sample covariance with the (n-1) denominator ( unbiased sample covariance ); "
    "Pearson product-moment r = cov(X,Y) / (s_X * s_Y) using the same (n-1) sample "
    "standard deviations. OLS slope = Sxy / Sxx with Sxy = sum((x-xbar)(y-ybar)), "
    "Sxx = sum((x-xbar)^2); intercept = ybar - slope*xbar."
)
OLS_ASSUMPTIONS = (
    "Classical linear model: linearity in parameters, exogeneity E[error|X]=0, "
    "homoskedastic errors, and no serial correlation for the slope standard error "
    "to be valid; the exact Student-t interval additionally assumes normally "
    "distributed errors. Time-series pairs are serially correlated and trending, "
    "so the standard error and interval are DESCRIPTIVE, not reliable inference. "
    "R² = 1 - SSE/SST (equals r² for simple OLS with intercept)."
)
SAMPLE_POLICY = (
    "The U07 paired sample: both legs observed, one max-vintage row per "
    "(country, period), transforms applied before pairing on exact calendar keys; "
    "missing legs are excluded, never zero-filled or interpolated. n is the number "
    "of pairs. Window membership is by the Y observation year (inclusive)."
)

# Human-readable status explanations: closed per status (deterministic text).
_STATUS_NOTES = {
    "ok": (
        "ok: n>=3 with both X and Y varying; slope, intercept, Pearson r, R², "
        "SE and the 95% Student-t slope interval are defined. The interval is "
        "descriptive (time-series pairs are serially correlated and trending); "
        "association is not causation."
    ),
    "insufficient_df": (
        "insufficient_df: n=2 gives df=0; slope, intercept, r and R² are "
        f"defined (R²=1) but SE and the 95% slope interval are {MISSING} "
        "(suppressed, never fabricated)."
    ),
    "constant_x": (
        "constant_x: X has zero variance (Sxx=0); slope, intercept, r, R², "
        f"SE and the 95% slope interval are all {MISSING}."
    ),
    "constant_y": (
        "constant_y: Y has zero variance (Syy=0); slope=0.0 and "
        f"intercept=mean(Y), but r, R², SE and the 95% slope interval are {MISSING} "
        "(zero Y variance makes correlation undefined)."
    ),
    "insufficient_n": (
        f"insufficient_n: n=1; only n is defined, every estimate is {MISSING}."
    ),
    "empty": (
        f"empty: n=0; the paired sample has no points, every estimate is {MISSING}."
    ),
}
_PERFECT_FIT_NOTE = (
    "ok: perfect fit (SSE=0); SE=0 and the 95% slope interval is degenerate "
    "at the slope. The line passes through every pair exactly."
)


# --- frozen structures (exact field names/order pinned by the contract) ---------


@dataclass(frozen=True)
class RegressionFit:
    """One auditable OLS fit; undefined estimates are None, never invented."""

    n: int
    status: str  # one of FIT_STATUSES
    slope: float | None
    intercept: float | None
    pearson_r: float | None
    r_squared: float | None
    slope_std_err: float | None
    slope_ci_low: float | None
    slope_ci_high: float | None
    df: int  # max(n-2, 0)
    ci_level: float  # CI_LEVEL (0.95)
    x_mean: float | None  # None when n==0
    y_mean: float | None
    sxx: float | None  # None when n<2
    syy: float | None
    sse: float | None  # residual SS; None when slope undefined
    note: str  # human-readable status explanation (closed per status)


@dataclass(frozen=True)
class Window:
    """One historical window; end_year None == "latest" (max Y year)."""

    label: str  # e.g. "1990-2007" (ASCII hyphen; display may en-dash)
    start_year: int
    end_year: int | None  # None == "latest" (resolve to max Y year in sample)


@dataclass(frozen=True)
class WindowFit:
    """A window's fit plus its nominal vs ACTUAL coverage (never assumed)."""

    window: Window
    nominal_start_year: int
    nominal_end_year: int | None  # the requested end (None == latest)
    resolved_end_year: int | None  # latest -> max Y year; None when sample empty
    actual_start_year: int | None  # min Y year with a pair inside the window
    actual_end_year: int | None  # max Y year with a pair inside the window
    fit: RegressionFit


# --- Student-t 97.5th percentile via the regularized incomplete beta ------------

_BETA_EPS = 1e-14
_BETA_FPMIN = 1e-300
_BETA_MAXIT = 500


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta (modified Lentz method)."""
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < _BETA_FPMIN:
        d = _BETA_FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, _BETA_MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < _BETA_FPMIN:
            d = _BETA_FPMIN
        c = 1.0 + aa / c
        if abs(c) < _BETA_FPMIN:
            c = _BETA_FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < _BETA_FPMIN:
            d = _BETA_FPMIN
        c = 1.0 + aa / c
        if abs(c) < _BETA_FPMIN:
            c = _BETA_FPMIN
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < _BETA_EPS:
            return h
    raise RuntimeError("incomplete-beta continued fraction did not converge")


def _betai(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b) (lgamma prefactor + Lentz CF)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_bt = (
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log1p(-x)
    )
    bt = math.exp(log_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def student_t_ppf_975(df: int) -> float:
    """Two-sided 95% Student-t critical value = the 97.5th percentile of t_df.

    df must be an integer >= 1 (df<=0 or non-int raises ValueError). Inverts
    CDF(t) = 1 - 0.5*I_{df/(df+t^2)}(df/2, 1/2) = 0.975 by bisection, with the
    regularized incomplete beta computed from a Lentz continued fraction and
    math.lgamma (NO scipy). Deterministic; agrees with the published
    constants within 1e-6 (pinned in tests/test_regression.py).
    """
    if isinstance(df, bool) or not isinstance(df, int) or df < 1:
        raise ValueError(f"df must be an integer >= 1; got {df!r}")
    a = df / 2.0
    b = 0.5

    def cdf(t: float) -> float:
        return 1.0 - 0.5 * _betai(a, b, df / (df + t * t))

    lo = 0.0
    hi = 1.0
    while cdf(hi) < 0.975:
        hi *= 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid == lo or mid == hi:
            break
        if cdf(mid) < 0.975:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# --- the OLS engine (compensated sums; closed status precedence) ----------------


def fit_ols(xs: Sequence[float], ys: Sequence[float]) -> RegressionFit:
    """OLS of Y on X WITH an intercept; Pearson r, R², SE and the 95% CI.

    len(xs)!=len(ys) raises ValueError. Status precedence (closed):
    n==0 -> empty; n==1 -> insufficient_n; n>=2 with Sxx==0 -> constant_x;
    else Syy==0 -> constant_y (slope 0.0, intercept mean(Y)); else df==0
    (n==2) -> insufficient_df (r=sign(slope)*1.0, R²=1.0, SE/CI None);
    else ok. A perfect fit (SSE==0, n>=3) keeps status ok with SE=0 and the
    degenerate interval [slope, slope]; an interval is NEVER produced when
    df < 1. All sums use math.fsum (compensated).
    """
    if len(xs) != len(ys):
        raise ValueError(
            f"xs and ys must have equal lengths; got {len(xs)} and {len(ys)}"
        )
    n = len(xs)
    df = max(n - 2, 0)
    x_mean = math.fsum(xs) / n if n else None
    y_mean = math.fsum(ys) / n if n else None
    sxx: float | None = None
    syy: float | None = None
    sse: float | None = None
    slope: float | None = None
    intercept: float | None = None
    pearson_r: float | None = None
    r_squared: float | None = None
    slope_std_err: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None

    if n == 0:
        status = "empty"
    elif n == 1:
        status = "insufficient_n"
    else:
        dx = [x - x_mean for x in xs]
        dy = [y - y_mean for y in ys]
        sxx = math.fsum(d * d for d in dx)
        syy = math.fsum(d * d for d in dy)
        sxy = math.fsum(u * v for u, v in zip(dx, dy, strict=True))
        if sxx == 0.0:
            status = "constant_x"
        elif syy == 0.0:
            status = "constant_y"
            slope = 0.0
            intercept = y_mean
            # Residuals are identically zero: every y equals mean(Y).
            sse = math.fsum((y - y_mean) ** 2 for y in ys)
        else:
            slope = sxy / sxx
            intercept = y_mean - slope * x_mean
            sse = math.fsum(
                (y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys, strict=True)
            )
            if df == 0:
                status = "insufficient_df"
                pearson_r = math.copysign(1.0, slope)
                r_squared = 1.0
            else:
                status = "ok"
                pearson_r = sxy / math.sqrt(sxx * syy)
                r_squared = 1.0 - sse / syy
                slope_std_err = math.sqrt(sse / df) / math.sqrt(sxx)
                t_crit = student_t_ppf_975(df)
                ci_low = slope - t_crit * slope_std_err
                ci_high = slope + t_crit * slope_std_err

    note = _PERFECT_FIT_NOTE if status == "ok" and sse == 0.0 else _STATUS_NOTES[status]
    return RegressionFit(
        n=n,
        status=status,
        slope=slope,
        intercept=intercept,
        pearson_r=pearson_r,
        r_squared=r_squared,
        slope_std_err=slope_std_err,
        slope_ci_low=ci_low,
        slope_ci_high=ci_high,
        df=df,
        ci_level=CI_LEVEL,
        x_mean=x_mean,
        y_mean=y_mean,
        sxx=sxx,
        syy=syy,
        sse=sse,
        note=note,
    )


def fit_sample(sample: pairing.PairSample) -> RegressionFit:
    """Fit the U07 paired values in sample order; metadata stays untouched."""
    xs = [p.x_value for p in sample.points]
    ys = [p.y_value for p in sample.points]
    return fit_ols(xs, ys)


def fitted_line(
    fit: RegressionFit, x_values: Sequence[float]
) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """Overlay endpoints ((xmin, yhat(xmin)), (xmax, yhat(xmax))), or None.

    Defined only when slope AND intercept are not None and x_values is
    non-empty; yhat(x) = intercept + slope*x. The frontend draws this as an
    annotation trace over the unchanged U07 markers.
    """
    if fit.slope is None or fit.intercept is None or len(x_values) == 0:
        return None
    x_min = min(x_values)
    x_max = max(x_values)
    return (
        (x_min, fit.intercept + fit.slope * x_min),
        (x_max, fit.intercept + fit.slope * x_max),
    )


# --- editable historical-window comparison (annual within-country only) ---------


def default_windows() -> tuple[Window, ...]:
    """The pinned default windows (the third runs to the latest Y year)."""
    return (
        Window("1990-2007", 1990, 2007),
        Window("2008-2019", 2008, 2019),
        Window("2020-latest", 2020, None),
    )


def compare_windows(
    sample: pairing.PairSample, windows: Sequence[Window]
) -> tuple[WindowFit, ...]:
    """Fit each window's Y-year subset; report nominal AND actual coverage.

    GUARD: window comparison requires compatible ANNUAL within-country data
    (frequency=="annual" AND mode=="time_series"); anything else raises
    ValueError naming frequency+mode (the caller renders the unavailable
    state BEFORE calling, mirroring U07's incompatible-frequency guard).
    Each window is validated (int years; start<=end when end is not None).
    Membership is by int(p.y_period[:4]) in [start, resolved_end] inclusive;
    end_year None resolves to the max Y year across the sample (None when
    empty). One WindowFit per window, in order; an empty subset is the empty
    fit with coverage None - never a fabricated estimate.
    """
    if sample.frequency != "annual" or sample.mode != "time_series":
        raise ValueError(
            "window comparison requires frequency 'annual' and mode "
            f"'time_series'; got frequency={sample.frequency!r}, "
            f"mode={sample.mode!r}"
        )
    years = [int(p.y_period[:4]) for p in sample.points]
    latest_year = max(years) if years else None
    out: list[WindowFit] = []
    for window in windows:
        if isinstance(window.start_year, bool) or not isinstance(
            window.start_year, int
        ):
            raise ValueError(  # noqa: TRY004 - contract pins ValueError here
                f"window {window.label!r} start_year must be an int; "
                f"got {window.start_year!r}"
            )
        if window.end_year is not None and (
            isinstance(window.end_year, bool) or not isinstance(window.end_year, int)
        ):
            raise ValueError(
                f"window {window.label!r} end_year must be an int or None; "
                f"got {window.end_year!r}"
            )
        if window.end_year is not None and window.start_year > window.end_year:
            raise ValueError(
                f"window {window.label!r} is reversed: start_year "
                f"{window.start_year} > end_year {window.end_year}"
            )
        resolved_end = window.end_year if window.end_year is not None else latest_year
        if resolved_end is None:
            subset: list[pairing.PairedPoint] = []
            subset_years: list[int] = []
        else:
            members = [
                (p, year)
                for p, year in zip(sample.points, years, strict=True)
                if window.start_year <= year <= resolved_end
            ]
            subset = [p for p, _year in members]
            subset_years = [year for _p, year in members]
        fit = fit_ols([p.x_value for p in subset], [p.y_value for p in subset])
        out.append(
            WindowFit(
                window=window,
                nominal_start_year=window.start_year,
                nominal_end_year=window.end_year,
                resolved_end_year=resolved_end,
                actual_start_year=min(subset_years) if subset_years else None,
                actual_end_year=max(subset_years) if subset_years else None,
                fit=fit,
            )
        )
    return tuple(out)


# --- auditable export (visible == exported; full precision; None -> empty) ------

_REGRESSION_CSV_HEADER = (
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
)


def _csv_cell(value: float | None) -> str:
    """Full-precision cell text via assembly._fmt_value; None -> empty."""
    return "" if value is None else _fmt_value(value, None)


def _fit_csv_cells(fit: RegressionFit) -> list[str]:
    return [
        str(fit.n),
        fit.status,
        _csv_cell(fit.slope),
        _csv_cell(fit.intercept),
        _csv_cell(fit.pearson_r),
        _csv_cell(fit.r_squared),
        _csv_cell(fit.slope_std_err),
        _csv_cell(fit.slope_ci_low),
        _csv_cell(fit.slope_ci_high),
        str(fit.df),
        _csv_cell(fit.ci_level),
    ]


def regression_export_csv(
    sample: pairing.PairSample,
    fit: RegressionFit,
    window_fits: Sequence[WindowFit],
) -> str:
    """Regression CSV: one "full" row + one row per window (order kept).

    Exact pinned header; csv writer defaults (\\r\\n terminator,
    QUOTE_MINIMAL); values full-precision repr; None -> the empty string.
    The full row's actual years are the sample's matched Y span (empty when
    no pairs). NO causal field - the export is descriptive.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_REGRESSION_CSV_HEADER)
    matched = sample.matched_y_periods
    full_start = int(matched[0][:4]) if matched else None
    full_end = int(matched[-1][:4]) if matched else None
    writer.writerow(
        ["full", f"{sample.x_indicator}~{sample.y_indicator}"]
        + _fit_csv_cells(fit)
        + [_csv_cell(full_start), _csv_cell(full_end)]
    )
    for window_fit in window_fits:
        writer.writerow(
            ["window", window_fit.window.label]
            + _fit_csv_cells(window_fit.fit)
            + [
                _csv_cell(window_fit.actual_start_year),
                _csv_cell(window_fit.actual_end_year),
            ]
        )
    return buf.getvalue()
