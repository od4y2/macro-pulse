"""Explicit Research lab registration for the fixed US Phillips study."""

from __future__ import annotations

import json
from dataclasses import asdict

from macropulse.analysis.research import (
    CrossCountrySample,
    PairResearch,
    PairSample,
    sample_identity,
)
from macropulse.analysis.stability import BREAK_YEAR, MIN_GROUP, WINDOW_YEARS, analyze
from macropulse.features.registry import FeatureDescriptor, FeatureRegistry
from macropulse.features.result import FeatureResult

FEATURE_ID = "us-phillips-2008"


def eligible(sample: PairSample) -> bool:
    return (
        sample.mode == "time_series"
        and not isinstance(sample, CrossCountrySample)
        and sample.countries == ("USA",)
        and sample.frequency == "annual"
        and sample.lag_steps == 0
        and sample.x_transform == sample.y_transform == "level"
        and sample.x_indicator == "unemployment_rate"
        and sample.y_indicator == "cpi_inflation"
    )


def _fallback(rows: list[dict]) -> str:
    available = [r for r in rows if r.get("slope") is not None]
    if not available:
        return "No complete, estimable ten-year window in this sample. Missing years are never filled."
    last = available[-1]
    return f"{len(available)} usable ten-year windows. Latest estimate for {last['start']}–{last['end']} is {last['slope']:+.4f} (n={last['n']})."


def _load(rows: list[dict], *, run: PairResearch) -> FeatureResult:
    sample = run.sample
    if not eligible(sample) or rows != [asdict(p) for p in sample.points]:
        raise ValueError(
            "Expected the same annual US Phillips sample as the fitted model"
        )
    result = analyze(sample)
    windows = []
    for window in result.windows:
        periods = [
            p.y_period
            for p in sample.points
            if window.start <= int(p.y_period[:4]) <= window.end
        ]
        windows.append(
            {
                **asdict(window),
                "first_period": periods[0] if periods else None,
                "last_period": periods[-1] if periods else None,
            }
        )
    parameters = {
        "sample_id": sample_identity(sample),
        "split_year": BREAK_YEAR,
        "alpha": 0.05,
        "window_years": WINDOW_YEARS,
        "minimum_pairs": WINDOW_YEARS,
        "minimum_per_group": MIN_GROUP,
        "alignment": "trailing; all calendar years required",
        "joint_null": "constant intercept and slope; classical Chow F(2,n-4)",
        "interaction_null": "constant slope; [1,X,post,X*post] HAC t(n-4)",
        "covariance": "Bartlett, full calendar distances, L=floor(4(n/100)^(2/9)), n/(n-p) correction",
        "reference": "two-sided 95% Student t, df=n-p, p=2 per window or 4 for interaction",
        "split": asdict(result.split),
        "exploratory": sample.date_range is not None,
    }
    return FeatureResult(
        feature_id=FEATURE_ID,
        values=windows,
        parameters=parameters,
        provenance=[json.loads(d) for d in sorted(set(run.x_sources + run.y_sources))],
        units=[sample.x_unit, sample.y_unit],
        dates=list(sample.matched_y_periods),
        exclusions=[
            f"{w['start']}–{w['end']} · {w['status']}"
            for w in windows
            if w["status"] != "ok"
        ],
        text_summary=_fallback(windows),
        warnings=[
            "Overlapping windows share observations. Their estimates are dependent. Neither a sign change nor overlapping intervals establish a break."
        ],
        computation=run,
    )


def research_tools() -> FeatureRegistry:
    tools = FeatureRegistry()
    tools.register(
        FeatureDescriptor(
            id=FEATURE_ID,
            nav_label="Explore the 2008 split and rolling slopes",
            order=1,
            capabilities=frozenset({"text_summary", "trend_charts"}),
            loader=_load,
            fallback=_fallback,
            widget_namespace="stability",
        )
    )
    return tools
