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

from macropulse.features.country_profile import (
    COUNTRY_PROFILE_FEATURE_ID,
    COUNTRY_PROFILE_KIND,
    KNOWN_PROFILE_CAPABILITIES,
    PEER_BLOC_KIND,
    PEER_COMPARISON_FEATURE_ID,
    RECENT_VALUES_WINDOW,
    CountryProfileAdapter,
    ProfileEntityKind,
    ProfileEntityKindRegistry,
    ProfileSection,
    build_country_profile,
    build_default_profile_registry,
    build_peer_comparison,
    build_profile_coverage,
    build_profile_snapshot,
    country_profile_fallback,
    resolve_peer_bloc,
)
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
from macropulse.features.research_cases import (
    GDP_DESCRIPTOR,
    KNOWN_CASE_CAPABILITIES,
    PHILLIPS_DESCRIPTOR,
    RATES_DESCRIPTOR,
    VINTAGE_DESCRIPTOR,
    ResearchCaseDescriptor,
    ResearchCaseRegistry,
    build_default_case_registry,
    build_gdp_result,
    build_phillips_result,
    build_rates_result,
    build_vintage_result,
    gdp_fallback,
    phillips_fallback,
    rates_fallback,
    vintage_fallback,
)
from macropulse.features.result import FeatureResult

__all__ = [
    "COUNTRY_PROFILE_FEATURE_ID",
    "COUNTRY_PROFILE_KIND",
    "GDP_DESCRIPTOR",
    "KNOWN_CAPABILITIES",
    "KNOWN_CASE_CAPABILITIES",
    "KNOWN_PROFILE_CAPABILITIES",
    "OVERVIEW_DESCRIPTOR",
    "OVERVIEW_FEATURE_ID",
    "PEER_BLOC_KIND",
    "PEER_COMPARISON_FEATURE_ID",
    "PHILLIPS_DESCRIPTOR",
    "RATES_DESCRIPTOR",
    "RECENT_VALUES_WINDOW",
    "VINTAGE_DESCRIPTOR",
    "CountryProfileAdapter",
    "FeatureDescriptor",
    "FeatureRegistry",
    "FeatureResult",
    "ProfileEntityKind",
    "ProfileEntityKindRegistry",
    "ProfileSection",
    "ResearchCaseDescriptor",
    "ResearchCaseRegistry",
    "build_country_profile",
    "build_default_case_registry",
    "build_default_profile_registry",
    "build_default_registry",
    "build_gdp_result",
    "build_peer_comparison",
    "build_phillips_result",
    "build_profile_coverage",
    "build_profile_snapshot",
    "build_rates_result",
    "build_vintage_result",
    "country_profile_fallback",
    "gdp_fallback",
    "load_overview",
    "overview_fallback",
    "phillips_fallback",
    "rates_fallback",
    "resolve_peer_bloc",
    "vintage_fallback",
]
