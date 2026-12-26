"""Same-outcome-date sensitivity checks and versioned inference downloads."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, replace

from macropulse.analysis.inference import Inference
from macropulse.analysis.research import (
    PairExclusion,
    PairResearch,
    canonical_json,
    fit_sample,
    research_manifest,
)


@dataclass(frozen=True)
class LagComparison:
    primary: PairResearch
    alternative: PairResearch
    common: bool


def _restrict(run: PairResearch, allowed: set[str]) -> PairResearch:
    sample = run.sample
    dropped = tuple(
        PairExclusion(
            p.country_iso3,
            p.y_period,
            p.x_period,
            "x",
            "outside_common_dates",
            "The other lag has no valid pair at this outcome date.",
        )
        for p in sample.points
        if p.y_period not in allowed
    )
    if not dropped:
        return run
    matched = replace(
        sample,
        points=tuple(p for p in sample.points if p.y_period in allowed),
        matched_y_periods=tuple(sorted(allowed)),
        exclusions=sample.exclusions + dropped,
    )
    return replace(run, sample=matched, fit=fit_sample(matched))


def compare_lags(a: PairResearch, b: PairResearch, *, common: bool) -> LagComparison:
    if (
        a.request.mode != "time_series"
        or len(a.request.country_order) != 1
        or replace(a.request, lag_steps=b.request.lag_steps) != b.request
        or a.request.lag_steps == b.request.lag_steps
    ):
        raise ValueError(
            "Two distinct lags of the same economy and specification are required"
        )
    if common:
        allowed = set(a.sample.matched_y_periods).intersection(
            b.sample.matched_y_periods
        )
        a, b = _restrict(a, allowed), _restrict(b, allowed)
    return LagComparison(a, b, common)


def _id(data) -> str:
    return hashlib.sha256(canonical_json(data).encode()).hexdigest()


def inference_record(
    run: PairResearch, estimate: Inference, revision: str | None, code_sha: str | None
) -> dict:
    """Extend a fresh research manifest, leaving the legacy ZIP schema untouched."""
    doc = research_manifest(
        run.sample,
        run.fit,
        aggregation_facts=run.aggregation_facts,
        annual_policy_facts=run.annual_policy_facts,
        x_sources=run.x_sources,
        y_sources=run.y_sources,
        snapshot=_id(revision) if revision else None,
        code_sha=code_sha,
    )
    doc["observation_pair_ids"] = [
        _id([run.sample.x_indicator, run.sample.y_indicator, row])
        for row in doc["rows"]
    ]
    doc["inference"] = asdict(estimate)
    return doc


def export_inference(
    records: list[dict], *, mode: str, common: bool, automatic: bool
) -> str:
    data = {
        "version": "inference-v1",
        "covariance": mode,
        "common_dates": common,
        "lag_rule": "X(t-k), Y(t); transform before calendar matching",
        "design": ["intercept", "X"],
        "minimum_n": 3,
        "relative_tolerance": 1e-12,
        "reference": "two-sided Student t (n-2 df)",
        "confidence": 0.95,
        "kernel": "Bartlett" if mode == "hac" else None,
        "bandwidth_rule": (
            "min(n-1, floor(4*(n/100)^(2/9)))" if automatic else "manual"
        )
        if mode == "hac"
        else None,
        "gap_rule": "Actual calendar distance; no imputation",
        "correction": "n/(n-2)" if mode == "hac" else "SSE/(n-2)",
        "diagnostic": "Pearson correlation of adjacent calendar residuals",
        "samples": records,
    }
    return canonical_json({**data, "analysis_id": _id(data)})
