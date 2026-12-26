"""The Overview feature, registered through the shared boundary (U16.3).

Driven by REAL data: the dashboard fetches served rows through the existing
real adapter (``views.fetch.fetch_observations`` -> ``QueryServiceClient``)
and passes them to this loader, which shapes them through the PINNED pure
assembler (``views.overview``). The boundary adds no new data logic - it
only envelopes the assembler's decision in the shared ``FeatureResult`` so
the Overview is demonstrably driven by real data through the registration
boundary, and a second feature can reuse the same envelope.

Pure module: NO streamlit / plotly import (pinned by tests). The loader and
fallback are plain callables over served rows + wire metadata.
"""

from __future__ import annotations

from macropulse.features.registry import (
    FeatureDescriptor,
    FeatureRegistry,
)
from macropulse.features.result import FeatureResult
from macropulse.views.overview import overview_cards, overview_text_summary

OVERVIEW_FEATURE_ID = "overview"


def load_overview(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict | None = None,
    *,
    economy: str | None = None,
    vintage_mode: str = "latest",
    data_version: str | None = None,
) -> FeatureResult:
    """Shape real served rows into the shared Overview result envelope.

    ``values`` are exactly the pinned headline cards; units / provenance /
    dates / warnings / exclusions are projections of those cards, never a
    recomputation. Unavailable series become warnings + exclusions (named,
    never imputed).
    """
    cards = overview_cards(observations, indicator_by_id, catalog_by_id)
    text = overview_text_summary(cards)
    units: list[str] = []
    provenance: list[dict] = []
    dates: list[str] = []
    warnings: list[str] = []
    exclusions: list[str] = []
    for card in cards:
        if card["state"] == "unavailable":
            warnings.append(f"{card['title']}: {card['unavailable_reason']}")
            exclusions.append(card["indicator_id"])
            continue
        latest = card["latest"]
        units.append(latest["unit_display"])
        dates.append(latest["period"])
        provenance.append(
            {
                "indicator_id": card["indicator_id"],
                "source": latest["source_label"],
                "vintage": latest["vintage"],
                "evidence_label": latest["evidence_label"],
                "quality_grade": latest["quality_grade"],
            }
        )
    return FeatureResult(
        feature_id=OVERVIEW_FEATURE_ID,
        values=cards,
        text_summary=text,
        units=sorted(set(units)),
        provenance=provenance,
        dates=dates,
        warnings=warnings,
        exclusions=exclusions,
        parameters={
            "economy": economy,
            "vintage_mode": vintage_mode,
            "data_version": data_version,
        },
    )


def overview_fallback(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict | None = None,
    **_: object,
) -> str:
    """Component-free text summary that survives a rich-component failure."""
    return overview_text_summary(
        overview_cards(observations, indicator_by_id, catalog_by_id)
    )


OVERVIEW_DESCRIPTOR = FeatureDescriptor(
    id=OVERVIEW_FEATURE_ID,
    nav_label="Overview",
    order=0,
    capabilities=frozenset(
        {
            "headline_cards",
            "text_summary",
            "trend_charts",
            "heatmap",
            "economy_picker",
            "latest_releases",
            "briefing_preview",
        }
    ),
    loader=load_overview,
    fallback=overview_fallback,
    default=True,
    widget_namespace="overview",
)


def build_default_registry() -> FeatureRegistry:
    """The shell's explicit feature registry: Overview registered first.

    A second feature registers through ``registry.register(...)`` with its
    own stable id and capabilities - no edit to this function, the macro
    calculation, the navigation core or the schema is required (proven by
    the test-only market feature in tests/test_u16_3_market_adapter.py).
    """
    registry = FeatureRegistry()
    registry.register(OVERVIEW_DESCRIPTOR)
    return registry


__all__ = [
    "OVERVIEW_DESCRIPTOR",
    "OVERVIEW_FEATURE_ID",
    "build_default_registry",
    "load_overview",
    "overview_fallback",
]
