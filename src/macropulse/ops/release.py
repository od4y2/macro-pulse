"""Release sweep (unit S20): gate the whole catalog, derive what passes.

One release pass over the governed store answers the release question the
S09 gates were built for: which catalog series may be published, and what
does the derived layer hold for them?

- The PLAN is the scheduled-refresh plan (``plan_series``): every catalog
  indicator crossed with the countries its primary source covers.
- The GATE is the S09 publication gate, evaluated on the latest-vintage
  view with the closed reason vocabulary - a held series is reported with
  its named reasons, never silently dropped.
- The DERIVE step materializes the S09 robust standardization for every
  published series through the S08 engine (``persist_derived``), so every
  derived row carries the same lineage and version rows as the S18 demo
  path. Window is in frequency steps; the metric key names it
  (``{indicator_id}.robust_z{window}``), matching the S18 convention.

A committed evaluation updates current visibility and appends the
logical input versions to history. Unassessed legacy records keep their
prior visibility until the first sweep of their exact series and window.
"""

from __future__ import annotations

from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass, replace
from typing import Any

from sqlalchemy import text

from macropulse.catalog import CATALOG
from macropulse.metrics.engine import (
    selected_inputs,
    series_points,
)
from macropulse.metrics.gates import (
    DEFAULT_GATE_THRESHOLDS,
    GateThresholds,
    evaluate_gate,
)
from macropulse.metrics.publication import publish_series
from macropulse.metrics.standardize import standardize_series
from macropulse.ops.refresh import SeriesTarget, plan_series
from macropulse.quality.missingness import missingness_report
from macropulse.selection import SelectionError

DEFAULT_RELEASE_WINDOW = 5  # frequency steps; matches the S18 demo convention


@dataclass(frozen=True)
class SeriesRelease:
    """Release outcome for one planned (indicator, country) series."""

    indicator_id: str
    country_iso3: str
    metric_key: str
    published: bool
    reasons: tuple[str, ...]
    coverage: float
    n_observed: int
    n_expected: int
    derived_new: int = 0
    derived_unchanged: int = 0
    derived_replaced: int = 0

    def line(self) -> str:
        """One report line for this series."""
        if self.published:
            derived = (
                f" derived new={self.derived_new} unchanged={self.derived_unchanged}"
                f" replaced={self.derived_replaced}"
            )
            return (
                f"PUBLISH {self.indicator_id}/{self.country_iso3}"
                f" coverage={self.coverage:.3f} observed={self.n_observed}"
                f"/{self.n_expected}{derived}"
            )
        return (
            f"HOLD    {self.indicator_id}/{self.country_iso3}"
            f" coverage={self.coverage:.3f} observed={self.n_observed}"
            f"/{self.n_expected} reasons={','.join(self.reasons)}"
        )


@dataclass(frozen=True)
class ReleaseReport:
    """The full sweep result, summarizable and renderable as text."""

    window: int
    derive: bool
    series: tuple[SeriesRelease, ...]

    def summary(self) -> dict[str, Any]:
        published = sum(1 for s in self.series if s.published)
        held_reasons = Counter(
            reason for s in self.series if not s.published for reason in s.reasons
        )
        return {
            "window": self.window,
            "derive": self.derive,
            "series_total": len(self.series),
            "published": published,
            "held": len(self.series) - published,
            "held_by_reason": dict(sorted(held_reasons.items())),
            "derived_new": sum(s.derived_new for s in self.series),
            "derived_unchanged": sum(s.derived_unchanged for s in self.series),
            "derived_replaced": sum(s.derived_replaced for s in self.series),
        }

    def to_text(self) -> str:
        """Deterministic full report (header, one line per series, summary)."""
        lines = [
            (
                f"release sweep: window={self.window} derive={self.derive}"
                f" series={len(self.series)}"
            ),
        ]
        lines.extend(s.line() for s in self.series)
        summary = self.summary()
        lines.append(
            f"summary: {summary['published']}/{summary['series_total']} published,"
            f" {summary['held']} held"
        )
        for reason, count in summary["held_by_reason"].items():
            lines.append(f"  held {reason}: {count}")
        if self.derive:
            lines.append(
                "derived: new={derived_new} unchanged={derived_unchanged}"
                " replaced={derived_replaced}".format(**summary)
            )
        return "\n".join(lines)


def release_sweep(
    session,
    window: int = DEFAULT_RELEASE_WINDOW,
    derive: bool = True,
    indicator_ids=None,
    country_iso3s=None,
    thresholds: GateThresholds = DEFAULT_GATE_THRESHOLDS,
) -> ReleaseReport:
    """Gate every planned series; materialize robust_z for published ones.

    ``indicator_ids``/``country_iso3s`` restrict the plan (same semantics
    as ``plan_series``). Held series are outcomes, not errors: the report
    carries their named gate reasons.
    """
    targets: list[SeriesTarget] = plan_series(indicator_ids, country_iso3s)
    catalog_by_id = {i.indicator_id: i for i in CATALOG}
    outcomes: list[SeriesRelease] = []
    for target in targets:
        # A failed evaluation must not leave partial updates for a caller
        # that catches the error and commits work on a different series.
        with session.begin_nested() if derive else nullcontext():
            outcome = _evaluate(
                session,
                target,
                catalog_by_id[target.indicator_id],
                window,
                derive,
                thresholds,
            )
        if derive:
            session.commit()
        outcomes.append(outcome)
    return ReleaseReport(window=window, derive=derive, series=tuple(outcomes))


def _evaluate(session, target, entry, window, derive, thresholds) -> SeriesRelease:
    metric_key = f"{target.indicator_id}.robust_z{window}"
    if derive:
        # Serialize competing publishers before reading inputs, per series/window.
        session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:series, 0))"),
            {"series": f"metric:{metric_key}:{target.country_iso3}"},
        )
    try:
        selected = selected_inputs(session, target.indicator_id, target.country_iso3)
    except SelectionError:
        selected = []
        ambiguous = True
    else:
        ambiguous = False
    records = [r["record"] for r in selected]
    points = series_points(records)
    report = missingness_report(points, entry.frequency)
    gate = evaluate_gate(
        f"{target.indicator_id}/{target.country_iso3}", report, records, thresholds
    )
    outcome = SeriesRelease(
        indicator_id=target.indicator_id,
        country_iso3=target.country_iso3,
        metric_key=metric_key,
        published=gate.published and not ambiguous,
        reasons=("ambiguous_inputs",) if ambiguous else gate.reasons,
        coverage=report.coverage,
        n_observed=report.n_observed,
        n_expected=report.n_expected,
    )
    if derive:
        standardized = (
            standardize_series(points, window, entry.direction, entry.frequency)
            if outcome.published
            else []
        )
        new, unchanged, replaced = publish_series(
            session,
            metric_key,
            target.country_iso3,
            standardized,
            selected,
            outcome.reasons,
        )
        outcome = replace(
            outcome,
            derived_new=new,
            derived_unchanged=unchanged,
            derived_replaced=replaced,
        )
    return outcome


__all__ = [
    "DEFAULT_RELEASE_WINDOW",
    "ReleaseReport",
    "SeriesRelease",
    "release_sweep",
]
