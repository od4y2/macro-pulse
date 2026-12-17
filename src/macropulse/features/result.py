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
"""

from __future__ import annotations

from dataclasses import dataclass, field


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


__all__ = ["FeatureResult"]
