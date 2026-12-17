"""Canonical dashboard navigation (R06): the six tab labels in pinned order.

The entry creates the tabs from this tuple; the order and names are an invariant
contract (Overview, Country view, Comparison view, Research lab, Provenance view,
AI briefing). No app/pages auto-discovery and no plugin framework.
"""

from __future__ import annotations

TAB_LABELS: tuple[str, ...] = (
    "Overview",
    "Country view",
    "Comparison view",
    "Research lab",
    "Provenance view",
    "AI briefing",
)
