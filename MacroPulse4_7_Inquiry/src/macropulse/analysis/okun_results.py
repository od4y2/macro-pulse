"""Pre-specified annual association and challenges on frozen Okun pairs."""

from dataclasses import replace
from math import isfinite, sqrt

from macropulse.analysis.inference import REL_TOL, infer
from macropulse.analysis.lag_comparison import compare_lags
from macropulse.analysis.okun import Window
from macropulse.analysis.pair_evidence import refit, visible_fit
from macropulse.analysis.research import compute_pair_research


def _usable(fit, points):
    """Apply the inference engine's conditioning limits to point estimates too."""
    return (
        fit.status == "ok"
        and all(
            isfinite(v) for v in (fit.slope, fit.intercept, fit.sxx, fit.syy, fit.sse)
        )
        and sqrt(fit.sxx / fit.n) > REL_TOL * max(abs(p.x_value) for p in points)
        and sqrt(fit.syy / fit.n) > REL_TOL * max(abs(p.y_value) for p in points)
    )


def _omit(points, index):
    subset = points[:index] + points[index + 1 :]
    try:
        fit = refit(subset)
    except (ArithmeticError, ValueError):
        return None
    return fit.slope if _usable(fit, subset) else None


def _leave_one_out(points, slope):
    """Drop transformed rows, including when two adjacent changes share a level."""
    estimates, slopes, flips, zeros = [], [], [], []
    for index, point in enumerate(points):
        year = int(point.y_period[:4])
        value = _omit(points, index)
        estimates.append({"year": year, "slope": value})
        if value is None:
            continue
        slopes.append(value)
        if value == 0:
            zeros.append(year)
        elif value < 0 < slope or slope < 0 < value:
            flips.append(year)
    return {
        "estimates": estimates,
        "invalid": len(points) - len(slopes),
        "min": min(slopes, default=None),
        "max": max(slopes, default=None),
        "flips": flips,
        "zeros": zeros,
    }


def _common_slope(run):
    points = run.sample.points
    fit = visible_fit(run.fit, points)
    return fit.slope if fit.n >= 10 and _usable(fit, points) else None


def _lag(window, main, rows):
    """An exploratory comparison must never reduce the primary sample."""
    try:
        alternative = compute_pair_research(
            replace(window.request, lag_steps=1), window.growth, window.unemployment
        )
        common = compare_lags(main, alternative, common=True)
    except (ArithmeticError, ValueError):
        years = [row["year"] for row in rows if row["lag"] is not None]
        return {"years": years, "n": len(years), "same": None, "slope": None}
    return {
        "n": common.primary.fit.n,
        "years": [int(t[:4]) for t in common.primary.sample.matched_y_periods],
        "same": _common_slope(common.primary),
        "slope": _common_slope(common.alternative),
    }


def _interval(main, diagnostics):
    # infer validates residuals and computes Bartlett HAC with n/(n−2).
    # Its generic Student-t interval is not the Okun normal approximation.
    estimate = infer(main.sample, fit=main.fit, covariance="hac", bandwidth=1)
    if estimate.status.startswith("Perfect"):
        return "residuals"
    if estimate.status != "ok":
        return "covariance"
    margin = 1.96 * estimate.slope_se
    lower, upper = estimate.slope - margin, estimate.slope + margin
    if not isfinite(lower) or not isfinite(upper) or lower >= upper:
        return "covariance"
    direction = "negative" if upper < 0 else "positive" if lower > 0 else "inconclusive"
    diagnostics.update(
        lower=lower, upper=upper, se=estimate.slope_se, direction=direction
    )
    return None


def analyze(window: Window):
    try:
        main = compute_pair_research(window.request, window.growth, window.unemployment)
    except (ArithmeticError, ValueError):
        return {**window.preview(), "status": "missing", "reason": "degenerate"}
    result = window.evidence(main.sample)
    if result["n"] < 10:
        return {**result, "status": "missing"}
    points = main.sample.points
    fit = visible_fit(main.fit, points)
    if not _usable(fit, points):
        reason = "constant" if fit.status.startswith("constant") else "degenerate"
        return {**result, "status": "missing", "reason": reason}

    diagnostics = {
        "intercept": fit.intercept,
        "slope": fit.slope,
        "direction": None,
        "se": None,
        "lower": None,
        "upper": None,
        "loo": _leave_one_out(points, fit.slope),
        "lag": _lag(window, main, result["rows"]),
    }
    reason = result["reason"] or _interval(main, diagnostics)
    return {
        **result,
        "diagnostics": diagnostics,
        "reason": reason,
        "status": "descriptive" if reason else "estimated",
    }
