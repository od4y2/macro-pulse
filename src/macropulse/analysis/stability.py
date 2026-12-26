"""Trailing annual fits and the prespecified pre-2008 vs 2008-onward tests."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date
from itertools import pairwise

from .inference import REL_TOL, hac_covariance, infer
from .research import PairSample, RegressionFit, _betai, fit_sample, student_t_ppf_975

BREAK_YEAR = 2008
WINDOW_YEARS = 10
MIN_GROUP = 5


@dataclass(frozen=True)
class Rolling:
    start: int
    end: int
    n: int
    status: str
    slope: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    bandwidth: int | None = None


@dataclass(frozen=True)
class Split:
    status: str
    n_before: int
    n_after: int
    before_slope: float | None = None
    after_slope: float | None = None
    rss_restricted: float | None = None
    rss_unrestricted: float | None = None
    chow_f: float | None = None
    chow_p: float | None = None
    df_den: int | None = None
    interaction: float | None = None
    interaction_se: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    interaction_p: float | None = None
    bandwidth: int | None = None


@dataclass(frozen=True)
class Stability:
    windows: tuple[Rolling, ...]
    split: Split


def _interaction_variance(
    sample: PairSample,
    years: tuple[int, ...],
    before: RegressionFit,
    after: RegressionFit,
    bandwidth: int,
) -> float:
    """Reparameterize [1, X, post, X*post] in two centered group blocks.

    The first two bread rows recover the pre intercept and slope. The last
    two take post minus pre. One sandwich retains all cross-boundary lags.
    """
    a, b = before, after
    bread = (
        (1 / a.n, -a.x_mean / a.sxx, 0, 0),
        (0, 1 / a.sxx, 0, 0),
        (-1 / a.n, a.x_mean / a.sxx, 1 / b.n, -b.x_mean / b.sxx),
        (0, -1 / a.sxx, 0, 1 / b.sxx),
    )
    scores = []
    for year, p in zip(years, sample.points, strict=True):
        pre = year < BREAK_YEAR
        fit = before if pre else after
        error = p.y_value - (fit.intercept + fit.slope * p.x_value)
        score = (error, error * (p.x_value - fit.x_mean))
        scores.append((*score, 0, 0) if pre else (0, 0, *score))
    return hac_covariance(scores, bread, years, bandwidth)[3][3]


def _split(sample: PairSample, years: tuple[int, ...]) -> Split:
    points = sample.points
    n = len(points)
    k = sum(y < BREAK_YEAR for y in years)

    def unavailable(status: str) -> Split:
        return Split(status, k, n - k)

    if min(k, n - k) < MIN_GROUP:
        return unavailable("Requires at least 5 pairs on each side of 2008")
    if not all(math.isfinite(p.x_value) and math.isfinite(p.y_value) for p in points):
        return unavailable("Non-finite data")
    try:
        before = fit_sample(replace(sample, points=points[:k]))
        after = fit_sample(replace(sample, points=points[k:]))
        for fit, group in ((before, points[:k]), (after, points[k:])):
            if math.sqrt(fit.sxx / fit.n) <= REL_TOL * max(
                abs(p.x_value) for p in group
            ):
                return unavailable("Constant or nearly constant X in a split group")
        pooled = fit_sample(sample)
        if math.sqrt(pooled.syy / n) <= REL_TOL * max(abs(p.y_value) for p in points):
            return unavailable("Constant or nearly constant Y")
        restricted = pooled.sse
        unrestricted = before.sse + after.sse
        if math.sqrt(unrestricted) <= REL_TOL * math.sqrt(pooled.syy):
            return unavailable("Perfect or nearly perfect unrestricted fit")
        gain = restricted - unrestricted
        if gain < -REL_TOL * unrestricted:
            return unavailable("Numerically inconsistent residual sums of squares")
        df = n - 4
        chow = max(0.0, gain) / 2 / (unrestricted / df)
        # Exact F(2, df) upper tail. log1p avoids cancellation near zero.
        chow_p = math.exp(-df / 2 * math.log1p(2 * chow / df))

        bandwidth = math.floor(4 * (n / 100) ** (2 / 9))
        variance = _interaction_variance(sample, years, before, after, bandwidth)
        if variance <= 0:
            return unavailable("Degenerate interaction variance")
        se = math.sqrt(variance)
        delta = after.slope - before.slope
        margin = student_t_ppf_975(df) * se
        low, high = delta - margin, delta + margin
        t = delta / se
        p = _betai(df / 2, 0.5, df / (df + t * t))
    except (ArithmeticError, RuntimeError, ValueError):
        return unavailable("Numerical failure")
    if not all(
        math.isfinite(v)
        for v in (
            before.slope,
            after.slope,
            restricted,
            unrestricted,
            chow,
            chow_p,
            delta,
            se,
            low,
            high,
            p,
        )
    ):
        return unavailable("Non-finite estimates")
    return Split(
        "ok",
        k,
        n - k,
        before.slope,
        after.slope,
        restricted,
        unrestricted,
        chow,
        chow_p,
        df,
        delta,
        se,
        low,
        high,
        p,
        bandwidth,
    )


def analyze(sample: PairSample) -> Stability:
    """Use inclusive selected years, defaulting to the observed pair span.

    Windows start at end minus nine even during warm-up. Only the split
    permits incomplete calendar coverage, retaining actual HAC distances.
    """

    def invalid(reason: str) -> Stability:
        return Stability((), Split(reason, 0, 0))

    if (
        sample.mode != "time_series"
        or len(sample.countries) != 1
        or sample.frequency != "annual"
        or sample.lag_steps != 0
        or any(
            p.mode != sample.mode
            or p.country_iso3 != sample.countries[0]
            or p.frequency != sample.frequency
            or p.lag_steps != 0
            for p in sample.points
        )
    ):
        return invalid("Requires an annual single-economy time series at lag zero")
    try:
        years = tuple(date.fromisoformat(p.y_period).year for p in sample.points)
        if any(a >= b for a, b in pairwise(years)) or any(
            date.fromisoformat(p.x_period).year != y
            for y, p in zip(years, sample.points, strict=True)
        ):
            return invalid("Duplicate, unordered or misaligned years")
        if sample.date_range is not None:
            first, last = (date.fromisoformat(d).year for d in sample.date_range)
            if first > last or any(y < first or y > last for y in years):
                return invalid("Inconsistent annual date range")
        elif years:
            first, last = years[0], years[-1]
        else:
            return invalid("No annual pairs")
    except (ValueError, TypeError):
        return invalid("Invalid calendar date")

    by_year = dict(zip(years, sample.points, strict=True))
    windows = []
    for end in range(first, last + 1):
        start = end - WINDOW_YEARS + 1
        points = tuple(by_year[y] for y in range(start, end + 1) if y in by_year)
        if len(points) < WINDOW_YEARS:
            reason = (
                "Incomplete initial window" if start < first else "Missing annual pairs"
            )
            windows.append(Rolling(start, end, len(points), reason))
            continue
        result = infer(replace(sample, points=points), covariance="hac")
        windows.append(
            Rolling(
                start,
                end,
                result.n,
                result.status,
                result.slope,
                result.ci_low,
                result.ci_high,
                result.bandwidth if result.status == "ok" else None,
            )
        )
    return Stability(tuple(windows), _split(sample, years))
