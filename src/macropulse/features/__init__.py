"""MacroPulse feature-registration boundary (U16.3 foundation).

Pure import: NO streamlit / plotly and no app code at import (pinned by
tests). Re-exports the shared result envelope, the explicit registry and
the Overview feature. A second feature - e.g. a future stock-market view -
registers through the SAME boundary (``FeatureRegistry.register``) with its
own stable id, capabilities, loader and fallback, WITHOUT editing the macro
calculation, the navigation core or the database schema. The dependency
direction is one-way: ``features`` -> ``views`` -> ``briefing``; nothing here
imports the dashboard or Streamlit. See docs/FeatureExtension.md.
"""

from __future__ import annotations

from macropulse.features.overview_feature import (
    OVERVIEW_DESCRIPTOR,
    OVERVIEW_FEATURE_ID,
    build_default_registry,
    load_overview,
    overview_fallback,
)
from macropulse.features.registry import (
    KNOWN_CAPABILITIES,
    FeatureDescriptor,
    FeatureRegistry,
)
from macropulse.features.result import FeatureResult

__all__ = [
    "KNOWN_CAPABILITIES",
    "OVERVIEW_DESCRIPTOR",
    "OVERVIEW_FEATURE_ID",
    "FeatureDescriptor",
    "FeatureRegistry",
    "FeatureResult",
    "build_default_registry",
    "load_overview",
    "overview_fallback",
]
