"""Explicit feature registration boundary (U16.3 foundation).

Pure module: NO streamlit / plotly import, no app code at import (pinned by
tests). A ``FeatureDescriptor`` declares a stable id, a navigation label,
an order, a closed set of capabilities, a loader and a component-free
fallback. Features are registered EXPLICITLY and looked up by id - there is
no global if-chain keyed on a feature name, so adding a second feature
never edits the navigation core or the macro calculation.

The registry rejects:

- a duplicate id (two features cannot claim one stable identity);
- an empty / non-string id (identity must be stable and nameable);
- any capability outside ``KNOWN_CAPABILITIES`` (an unsupported transform
  such as forecasting or interpolation is refused at registration, not
  silently rendered).

``KNOWN_CAPABILITIES`` is the closed vocabulary of view capabilities the
shell knows how to render. A future market feature declares only the
capabilities it actually uses; requesting an unknown one is a registration
error, which keeps the boundary honest about what the shell can do.

R05 (A3 companion): the descriptor's ``loader`` / ``fallback`` are typed
with the ``FeatureLoader`` / ``FeatureFallback`` protocols, so the declared
contract finally matches the documented promise (a loader returns a
``FeatureResult``, not ``object``). The protocols stay caller-compatible:
``(rows, *args, **kwargs)`` accepts both the overview loader (rows +
indicator/catalog maps) and the market test loader (sessions only) without
forcing either into a new signature. No runtime registration behavior
changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:  # pragma: no cover - typing only; keeps the module light
    from macropulse.features.result import FeatureResult


@runtime_checkable
class FeatureLoader(Protocol):
    """Shapes served rows into the shared envelope (any caller extras)."""

    def __call__(
        self, rows: list[dict], *args: Any, **kwargs: Any
    ) -> FeatureResult: ...


@runtime_checkable
class FeatureFallback(Protocol):
    """Component-free text summary surviving a rich-component failure."""

    def __call__(self, rows: list[dict], *args: Any, **kwargs: Any) -> str: ...


# Closed capability vocabulary. These are VIEW capabilities (what the shell
# renders), not data transforms - a feature may not request an unsupported
# transform (e.g. "forecast", "interpolate") through this boundary.
KNOWN_CAPABILITIES = frozenset(
    {
        "headline_cards",
        "text_summary",
        "trend_charts",
        "heatmap",
        "economy_picker",
        "latest_releases",
        "briefing_preview",
    }
)


@dataclass(frozen=True)
class FeatureDescriptor:
    """One registered feature: stable identity + how the shell renders it.

    ``loader`` shapes real served data into a ``FeatureResult``;
    ``fallback`` returns the component-free text summary that survives a
    rich-component bundle failure. ``widget_namespace`` prefixes the
    feature's Streamlit widget keys so two features never collide.
    """

    id: str
    nav_label: str
    order: int
    capabilities: frozenset[str]
    loader: FeatureLoader
    fallback: FeatureFallback
    default: bool = False
    widget_namespace: str = ""


class FeatureRegistry:
    """An explicit, ordered collection of feature descriptors."""

    def __init__(self) -> None:
        self._features: dict[str, FeatureDescriptor] = {}

    def register(self, descriptor: FeatureDescriptor) -> FeatureDescriptor:
        """Register one feature; refuse duplicates and unsupported capabilities."""
        if not isinstance(descriptor.id, str) or not descriptor.id:
            raise ValueError("feature id must be a non-empty string")
        if descriptor.id in self._features:
            raise ValueError(f"duplicate feature id {descriptor.id!r}")
        unsupported = descriptor.capabilities - KNOWN_CAPABILITIES
        if unsupported:
            raise ValueError(
                "unsupported capabilities/transforms for feature "
                f"{descriptor.id!r}: {sorted(unsupported)}"
            )
        self._features[descriptor.id] = descriptor
        return descriptor

    def get(self, feature_id: str) -> FeatureDescriptor:
        """Look up a registered feature by its stable id (KeyError if absent)."""
        return self._features[feature_id]

    def has(self, feature_id: str) -> bool:
        return feature_id in self._features

    def ids(self) -> tuple[str, ...]:
        """Registered ids in registration order."""
        return tuple(self._features)

    def ordered(self) -> tuple[FeatureDescriptor, ...]:
        """Descriptors sorted by their declared navigation order."""
        return tuple(sorted(self._features.values(), key=lambda d: d.order))

    def __len__(self) -> int:
        return len(self._features)


__all__ = [
    "KNOWN_CAPABILITIES",
    "FeatureDescriptor",
    "FeatureFallback",
    "FeatureLoader",
    "FeatureRegistry",
]
