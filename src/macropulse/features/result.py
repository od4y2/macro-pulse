"""Shared feature result envelope (U16.3 foundation boundary).

A pure data contract shared by every registered feature: NO streamlit /
plotly import and no app code at import (pinned by tests, like
``views.overview``). A feature loader returns a ``FeatureResult``; the
dashboard renders it thin. The envelope carries the foundation-mandated
fields - values, units, provenance, dates, warnings, exclusions and
parameters - so a second feature (e.g. a future market view) speaks the
same result language without touching the macro calculation, the
navigation core or the schema.

Governance carried from the earlier units:

- ``values`` are the shaped value rows (for Overview, the headline cards
  from ``views.overview.overview_cards``); every row keeps its own unit,
  period, vintage, evidence label, quality grade and served source. The
  envelope never recomputes or imputes a value - it only collects what the
  pinned assembler already decided.
- ``warnings`` name unavailable series with their reason (never a
  placeholder figure); ``exclusions`` list the indicator ids not served
  for the selection. Missing is named, never hidden.
- ``parameters`` record the canonical request (economy, vintage mode,
  data version) so a result is reproducible and cacheable by its full
  query - a failed or paid request is never cached here.

R05 (A3 companion) hardened the envelope without changing its public
shape:

- ``computation`` optionally carries the ONE shared research computation
  (``analysis.research.PairResearch``) behind a result, so charts and
  summaries consume the same sample/fit instead of refitting. It is
  excluded from equality/repr (``compare=False``): two envelopes with the
  same projections stay equal, and every pre-R05 equality pin holds.
- The mutable envelope containers are defensively copied at construction
  (``__post_init__``), so the envelope never aliases caller-owned lists /
  dicts. The public container TYPES stay list/dict for caller
  compatibility; the fully frozen/tuple-typed shared research I/O lives in
  ``analysis.research`` (the remaining container-type debt is recorded in
  the R05 handoff, not hidden here).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - typing only; keeps the module light
    from macropulse.analysis.research import PairResearch


@dataclass(frozen=True)
class FeatureResult:
    """The shared, component-free result of one feature load.

    ``values`` is the list of shaped value rows (Overview: headline cards).
    The remaining fields are the foundation envelope derived from those
    rows; they are convenience projections, never a second source of truth.
    """

    feature_id: str
    values: list[dict]
    text_summary: str
    units: list[str] = field(default_factory=list)
    provenance: list[dict] = field(default_factory=list)
    dates: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    exclusions: list[str] = field(default_factory=list)
    parameters: dict = field(default_factory=dict)
    computation: PairResearch | None = field(default=None, compare=False, repr=False)

    def __post_init__(self) -> None:
        # Defensive copies: the frozen envelope must not alias caller-owned
        # containers (a later caller mutation can never rewrite a result).
        for name in (
            "values",
            "units",
            "provenance",
            "dates",
            "warnings",
            "exclusions",
            "parameters",
        ):
            object.__setattr__(self, name, copy.deepcopy(getattr(self, name)))


__all__ = ["FeatureResult"]
