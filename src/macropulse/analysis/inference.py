"""Descriptive uncertainty for the existing single-economy OLS fit."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from statistics import StatisticsError, correlation

from .research import (
    FREQUENCY_STEP_MONTHS,
    PairSample,
    RegressionFit,
    fit_sample,
    student_t_ppf_975,
)

REL_TOL = 1e-12
Matrix = tuple[tuple[float, ...], ...]


@dataclass(frozen=True)
class Inference:
    """Covariance order is intercept, slope. Residuals follow sample order."""

    status: str
    n: int
    df: int
    bandwidth: int
    slope: float | None = None
    intercept: float | None = None
    covariance: Matrix | None = None
    slope_se: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    residuals: tuple[float, ...] = ()
    serial_correlation: float | None = None
    warnings: tuple[str, ...] = ()


def _validate_bandwidth(bandwidth: int, n: int) -> None:
    if type(bandwidth) is not int or not 0 <= bandwidth < n:
        raise ValueError("HAC bandwidth must be an integer from 0 to n-1")


def hac_covariance(
    scores: Sequence[Sequence[float]],
    bread: Sequence[Sequence[float]],
    periods: Sequence[int],
    bandwidth: int,
) -> Matrix:
    """Bartlett sandwich with n/(n-p) correction on integer calendar keys.

    Scores are residual times design row, bread is inverse X'X (optionally
    premultiplied by a coefficient transformation). Apply bread first so
    the weighted cross-products are in the reported coefficient basis.
    """
    n, p = len(scores), len(bread)
    _validate_bandwidth(bandwidth, n)
    if not 0 < p < n or any(len(row) != p for row in bread):
        raise ValueError("HAC needs square p by p bread with 0 < p < n")
    if (
        len(periods) != n
        or any(type(t) is not int for t in periods)
        or any(a >= b for a, b in pairwise(periods))
    ):
        raise ValueError("HAC needs one strictly increasing integer period per score")
    influence = {
        t: tuple(math.sumprod(row, score) for row in bread)
        for t, score in zip(periods, scores, strict=True)
    }

    def entry(i: int, j: int) -> float:
        def products():
            for t, u in influence.items():
                yield u[i] * u[j]
                for lag in range(1, bandwidth + 1):
                    v = influence.get(t - lag)
                    if v is not None:
                        weight = 1 - lag / (bandwidth + 1)
                        yield weight * (u[i] * v[j] + v[i] * u[j])

        return math.fsum(products()) * n / (n - p)

    matrix = tuple(tuple(entry(i, j) for j in range(p)) for i in range(p))
    if not all(math.isfinite(v) for row in matrix for v in row):
        raise ArithmeticError("Non-finite HAC covariance")
    return matrix


def _serial_correlation(
    periods: tuple[int, ...], residuals: tuple[float, ...]
) -> float | None:
    by_period = dict(zip(periods, residuals, strict=True))
    pairs = [(by_period[t - 1], e) for t, e in by_period.items() if t - 1 in by_period]
    if len(pairs) < 2:
        return None
    previous, current = zip(*pairs, strict=True)
    try:
        r = correlation(previous, current)
    except StatisticsError:
        return None
    return r if math.isfinite(r) else None


def infer(
    sample: PairSample,
    *,
    covariance: str = "classical",
    bandwidth: int | None = None,
    fit: RegressionFit | None = None,
) -> Inference:
    """95% slope interval on one frozen sample, using an optional trusted fit.

    Require n >= 3, centered RMS > REL_TOL times the maximum absolute
    value on each leg and residual norm > REL_TOL times centered Y norm.
    Invalid estimator settings raise. Unusable samples return a status.
    """
    n = len(sample.points)
    df = max(0, n - 2)
    if covariance not in ("classical", "hac"):
        raise ValueError("covariance must be classical or hac")
    if bandwidth is not None:
        if covariance != "hac":
            raise ValueError("bandwidth applies only to HAC")
        _validate_bandwidth(bandwidth, n)
    elif covariance == "hac":
        bandwidth = min(max(0, n - 1), math.floor(4 * (n / 100) ** (2 / 9)))
    else:
        bandwidth = 0

    def unavailable(status: str) -> Inference:
        return Inference(status, n, df, bandwidth)

    if (
        sample.mode != "time_series"
        or len(sample.countries) != 1
        or any(
            p.country_iso3 != sample.countries[0] or p.mode != sample.mode
            for p in sample.points
        )
    ):
        return unavailable("Requires a single-economy time series")
    if n < 3:
        return unavailable("Requires at least 3 pairs")
    step = FREQUENCY_STEP_MONTHS.get(sample.frequency)
    if step is None or any(p.frequency != sample.frequency for p in sample.points):
        return unavailable("Unsupported or mixed frequency")

    def period_index(value: str) -> int:
        d = date.fromisoformat(value)
        return (12 * d.year + d.month - 1) // step

    try:
        periods = tuple(period_index(p.y_period) for p in sample.points)
        if any(a >= b for a, b in pairwise(periods)) or any(
            t - period_index(p.x_period) != sample.lag_steps
            or p.lag_steps != sample.lag_steps
            for t, p in zip(periods, sample.points, strict=True)
        ):
            return unavailable("Duplicate, unordered or misaligned periods")
    except (TypeError, ValueError):
        return unavailable("Invalid calendar date")

    xs = [p.x_value for p in sample.points]
    ys = [p.y_value for p in sample.points]
    if not all(math.isfinite(v) for leg in (xs, ys) for v in leg):
        return unavailable("Non-finite data")
    if fit is not None and fit.n != n:
        raise ValueError("fit and sample sizes differ")
    try:
        if fit is None:
            fit = fit_sample(sample)
        if math.sqrt(fit.sxx / n) <= REL_TOL * max(map(abs, xs)):
            return unavailable("Constant or nearly constant X")
        if math.sqrt(fit.syy / n) <= REL_TOL * max(map(abs, ys)):
            return unavailable("Constant or nearly constant Y")
        if math.sqrt(fit.sse) <= REL_TOL * math.sqrt(fit.syy):
            return unavailable("Perfect or nearly perfect fit")
        slope, intercept = fit.slope, fit.intercept
        residuals = tuple(
            y - (intercept + slope * x) for x, y in zip(xs, ys, strict=True)
        )
        mean, sxx = fit.x_mean, fit.sxx
        if covariance == "classical":
            sigma2 = fit.sse / df
            var = sigma2 / sxx
            cross = -mean * var
            matrix = ((sigma2 / n - mean * cross, cross), (cross, var))
        else:
            # Center X for stability, then map its intercept back to X=0.
            scores = [(e, (x - mean) * e) for e, x in zip(residuals, xs, strict=True)]
            bread = ((1 / n, -mean / sxx), (0.0, 1 / sxx))
            matrix = hac_covariance(scores, bread, periods, bandwidth)
        if matrix[1][1] <= 0:
            return unavailable("Degenerate slope variance")
        se = math.sqrt(matrix[1][1])
        margin = student_t_ppf_975(df) * se
        low, high = slope - margin, slope + margin
        serial = _serial_correlation(periods, residuals)
    except (ArithmeticError, ValueError):
        return unavailable("Numerical failure")
    if not all(
        math.isfinite(v) for v in (slope, intercept, low, high, *residuals)
    ) or not all(math.isfinite(v) for row in matrix for v in row):
        return unavailable("Non-finite estimates")

    warnings = []
    if periods[-1] - periods[0] + 1 > n:
        warnings.append("Calendar gaps retained. Missing periods contribute no pairs.")
    if serial is None:
        warnings.append("Lag-one residual correlation is undefined.")
    if covariance == "hac":
        warnings.append("The HAC Student-t interval is approximate in finite samples.")
    return Inference(
        "ok",
        n,
        df,
        bandwidth,
        slope,
        intercept,
        matrix,
        se,
        low,
        high,
        residuals,
        serial,
        tuple(warnings),
    )
