"""Presentation rules for the web lab and verified archives.

The archived OLS result is an algebraic record. Never pass this display
projection to the CSV or manifest writers, or to the verifier's calculations.
"""

import json
import math
import re
from collections.abc import Sequence
from dataclasses import replace
from statistics import fmean, median

from macropulse.analysis import research
from macropulse.analysis.research import (
    PairedPoint,
    PairSample,
    RegressionFit,
    WindowFit,
)

READING_VERSION = "pair-reading/2"


def visible_fit(fit: RegressionFit, points: Sequence[PairedPoint]) -> RegressionFit:
    """Require three actual observations and variation on both axes."""
    if fit.n != len(points):
        raise ValueError("Inconsistent number of paired observations")
    if fit.n >= 3 and fit.status == "ok":
        # A constant decimal can have a tiny, non-zero centered sum of squares
        # after rounding the mean. Check the original observations as well.
        if all(p.x_value == points[0].x_value for p in points):
            fit = replace(fit, status="constant_x")
        elif all(p.y_value == points[0].y_value for p in points):
            fit = replace(fit, status="constant_y")
        else:
            return fit
    return replace(
        fit,
        slope=None,
        intercept=None,
        pearson_r=None,
        r_squared=None,
        slope_std_err=None,
        slope_ci_low=None,
        slope_ci_high=None,
        sse=None,
        note="At least three pairs and variation in both measures are required.",
    )


def visible_window(w: WindowFit, points: Sequence[PairedPoint]) -> RegressionFit:
    members = [
        p
        for p in points
        if w.resolved_end_year is not None
        and w.nominal_start_year <= int(p.y_period[:4]) <= w.resolved_end_year
    ]
    return visible_fit(w.fit, members)


def refit(points):
    fit = research.fit_ols([p.x_value for p in points], [p.y_value for p in points])
    return visible_fit(fit, points)


def _marked(points, fit, grouped):
    """Use the full fit once, before any subsetting, as in pairReading.ts."""
    if len(points) < 5 or abs(fit.pearson_r) < 0.1:
        return []

    def contribution(p):
        return (p.x_value - fit.x_mean) * (p.y_value - fit.y_mean)

    ranked = sorted(
        (p for p in points if contribution(p) * fit.pearson_r > 0),
        key=lambda p: -abs(contribution(p)),
    )
    if grouped and len(ranked) >= 3:
        top = sorted(ranked[:3], key=lambda p: p.y_period)
        year = int(top[0].y_period[:4])
        if all(
            int(p.y_period[:4]) == year + i
            and (p.x_value > fit.x_mean) == (top[0].x_value > fit.x_mean)
            for i, p in enumerate(top)
        ):
            return top
    return ranked[:1]


def public_sources(records: Sequence[str]) -> list[str]:
    # Only show short provider and series identifiers. Never render source
    # payloads, server names, raw data locations or URLs.
    labels = set()
    for raw in records:
        try:
            item = json.loads(raw)
        except (TypeError, ValueError, RecursionError):
            continue
        if not isinstance(item, dict):
            continue
        pair = (item.get("system"), item.get("code"))
        if all(
            isinstance(s, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", s)
            for s in pair
        ):
            labels.add(" / ".join(pair))
    return sorted(labels)


def sample_views(sample: PairSample, fit: RegressionFit):
    """Reconstruct the same independent views as pairReading.ts, from immutable pairs."""
    points = list(sample.points)
    views = {"all": (points, fit)}
    if (
        fit.pearson_r is None
        or sample.mode != "time_series"
        or len(sample.countries) != 1
    ):
        return views, []
    points.sort(key=lambda p: p.y_period)
    start = points[0].y_period
    cutoff = str(int(start[:4]) + 5) + start[4:]
    later = [p for p in points if p.y_period >= cutoff]
    if len(later) >= 10:
        shifted = refit(later)
        if shifted.pearson_r is not None:
            views["later"] = (later, shifted)
    marked = _marked(
        points,
        fit,
        "later" in views and sample.frequency == "annual" and not sample.lag_steps,
    )
    if marked:
        others = [p for p in points if p not in marked]
        estimate = refit(others)
        if estimate.pearson_r is not None:
            views["marked"] = (others, estimate)
    return views, marked


def growth_pace(
    growth: dict[int, float], unemployment: dict[int, float], *, changes=False
):
    """Describe unemployment movements on consecutive calendar years only."""
    slower, steady, nonpositive, unmatched = [], [], [], []
    delta = {}
    for year in sorted(growth.keys() | unemployment.keys()):
        g, prior = growth.get(year), growth.get(year - 1)
        u, base = unemployment.get(year), unemployment.get(year - 1)
        if any(
            v is None or not math.isfinite(v)
            for v in (g, prior, u, 0 if changes else base)
        ):
            unmatched.append(year)
            continue
        delta[year] = u if changes else u - base
        if g <= 0:
            nonpositive.append(year)
        elif g < prior:
            slower.append(year)
        else:
            steady.append(year)
    if not delta:
        return None

    def summarize(years):
        mean = (
            fmean(delta[y] for y in years)
            if min(len(slower), len(steady)) >= 3
            else None
        )
        return {"years": years, "mean": mean}

    return {
        "slower": summarize(slower),
        "steady": summarize(steady),
        "nonpositive": nonpositive,
        "unmatched": unmatched,
    }


def _pace(sample, points):
    if sample.lag_steps or {sample.x_indicator, sample.y_indicator} != {
        "gdp_real_growth",
        "unemployment_rate",
    }:
        return None
    growth, jobs = ("x", "y") if sample.x_indicator == "gdp_real_growth" else ("y", "x")
    change = getattr(sample, jobs + "_transform")
    if getattr(sample, growth + "_transform") != "level" or change not in (
        "level",
        "pp_change",
    ):
        return None

    def series(axis):
        return {int(p.y_period[:4]): getattr(p, axis + "_value") for p in points}

    return growth_pace(series(growth), series(jobs), changes=change == "pp_change")


def _outliers(points):
    """Use the preceding 10 calendar years of the visible sample, per axis."""
    events = []
    for axis in ("x", "y"):
        seen = {}
        for p in points:
            year = int(getattr(p, axis + "_period")[:4])
            value = getattr(p, axis + "_value")
            ref = [seen[t] for t in range(year - 10, year) if t in seen]
            seen[year] = value
            if len(ref) < 8:
                continue
            center = median(ref)
            mad = median(abs(v - center) for v in ref)
            if mad > 0 and abs(value - center) > 3 * 1.4826 * mad:
                events.append(
                    {
                        "axis": axis,
                        "year": year,
                        "value": value,
                        "n": len(ref),
                        "median": center,
                        "mad": mad,
                    }
                )
    return sorted(events, key=lambda e: e["year"])


def _sensitivity(sample, points, fit):
    """Stop at the first change of sign, loss of variation, or >50% change in r.

    Use a shifted origin and rank-one downdates to avoid fitting thousands of
    regressions on long series. Confirm the first trigger with a fresh refit.
    """
    x0, y0 = points[0].x_value, points[0].y_value
    mx = fmean(p.x_value - x0 for p in points)
    my = fmean(p.y_value - y0 for p in points)
    xy = [(p.x_value - x0 - mx, p.y_value - y0 - my) for p in points]
    xx = math.fsum(x * x for x, y in xy)
    yy = math.fsum(y * y for x, y in xy)
    xy_total = math.fsum(x * y for x, y in xy)
    r = fit.pearson_r
    shared_base = any(
        t in ("pp_change", "yoy") for t in (sample.x_transform, sample.y_transform)
    )
    for i, p in enumerate(points):
        year = int(p.y_period[:4])
        end = i + 1
        if (
            shared_base
            and end < len(points)
            and int(points[end].y_period[:4]) == year + 1
        ):
            end += 1
        subset = xy[i:end]
        n = len(points) - len(subset)
        sx, sy = sum(x for x, y in subset), sum(y for x, y in subset)
        a = xx - sum(x * x for x, y in subset) - sx * sx / n
        b = yy - sum(y * y for x, y in subset) - sy * sy / n
        c = xy_total - sum(x * y for x, y in subset) - sx * sy / n
        if a > 1e-10 * xx and b > 1e-10 * yy:
            candidate = c / math.sqrt(a) / math.sqrt(b)
            if abs(candidate - r) < abs(r) / 2 - 1e-9:
                continue
        trial = refit(points[:i] + points[end:]).pearson_r
        if trial is None or trial * r <= 0 or abs(trial - r) > abs(r) / 2:
            return {
                "years": [int(q.y_period[:4]) for q in points[i:end]],
                "n": n,
                "r": trial,
            }
    return None


def _coverage(sample, points):
    coverage = []
    for axis in ("x", "y"):
        try:
            native = research.indicator_frequency(getattr(sample, axis + "_indicator"))
        except ValueError:
            # A verified, older archive may name a retired indicator.
            native = None
        if not sample.aggregation or native not in ("monthly", "quarterly"):
            continue
        size = 12 if native == "monthly" else 4
        members = []
        for p in points:
            count = getattr(p, axis + "_aggregation_n")
            members.append(
                {
                    "country": p.y_country_iso3
                    if axis == "y" and isinstance(p, research.CrossCountryPoint)
                    else p.country_iso3,
                    "year": getattr(p, axis + "_period")[:4],
                    "count": count
                    if type(count) is int and 0 < count <= size
                    else None,
                }
            )
        coverage.append({"axis": axis, "size": size, "members": members})
    return coverage


def view_evidence(
    sample: PairSample,
    points: Sequence[PairedPoint],
    fit: RegressionFit,
    annual_policy=None,
):
    """All denominators, outliers and sensitivity checks use the selected points."""
    r = fit.pearson_r
    series = sample.mode == "time_series" and len(sample.countries) == 1
    annual = series and sample.frequency == "annual"
    whole = set(sample.matched_y_periods)
    periods = sorted({p.y_period for p in points})
    years = {int(d[:4]) for d in whole} if annual else set()
    gaps = (
        [year for year in range(min(years), max(years) + 1) if year not in years]
        if years
        else []
    )
    opposite = None
    trial = None
    if r is not None and fit.n >= 5 and abs(r) >= 0.1:
        # Center the same way as the browser, including equal-to-mean observations.
        mx = (
            points[0].x_value
            + sum(p.x_value - points[0].x_value for p in points) / fit.n
        )
        my = (
            points[0].y_value
            + sum(p.y_value - points[0].y_value for p in points) / fit.n
        )
        contrary = [p for p in points if (p.x_value - mx) * (p.y_value - my) * r < 0]
        opposite = [
            p.country_iso3 if sample.mode == "cross_section" else p.y_period
            for p in contrary
        ]
        if annual:
            trial = _sensitivity(sample, points, fit)
    return {
        "version": READING_VERSION,
        "n": fit.n,
        "r": r,
        "full": len(sample.points),
        "countries": [sample.countries[0], sample.y_country_iso3]
        if isinstance(sample, research.CrossCountrySample)
        else sorted({p.country_iso3 for p in points}),
        "first": periods[0] if periods else None,
        "last": periods[-1] if periods else None,
        "frequency": sample.frequency,
        "gaps": gaps,
        "removed": sorted(whole.difference(periods)),
        "aggregation": _coverage(sample, points),
        "complete": annual_policy == "complete_12",
        "synthetic": any(
            "synthetic" in (p.x_evidence_label, p.y_evidence_label) for p in points
        ),
        "opposite": opposite,
        "sensitivity": trial,
        "annual": annual,
        "outliers": _outliers(points) if annual else [],
        "pace": _pace(sample, points) if annual else None,
    }
