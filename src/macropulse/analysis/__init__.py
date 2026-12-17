"""Shared analysis primitives (unit R04, audit E4; R05, audit A3/E2/E3).

``vintage.resolve_latest`` is THE shared latest-vintage selector: pure,
deterministic, shuffle-invariant, with the closed ``VintageConflictError``
reason vocabulary (ambiguous_source, conflicting_values, mixed_units,
malformed_row). ``views.pairing`` and ``views.indexing`` delegate their
private ``_resolve_latest`` to it; the protected revisions/replay engines
consume raw all-vintage rows and never pass through the selector.

R05 adds the unified research engine below views: ``aggregation`` is the
shared named-policy annual-mean kernel (``partial_observed`` /
``complete_12``) with rich availability facts; ``research`` holds the moved
pairing + regression cores plus the typed request/result surface, the ONE
``compute_pair_research`` entry, and the deterministic sample identity /
manifest. ``views.pairing`` / ``views.regression`` / ``views.annual_comparison``
keep compatibility re-exports (object identity preserved) and display shaping.
The names below are additive package-level conveniences; submodule imports
(``from macropulse.analysis import research``) remain the canonical path.
"""

from macropulse.analysis.aggregation import (
    EXPECTED_MONTHS,
    POLICY_COMPLETE_12,
    POLICY_PARTIAL_OBSERVED,
    AnnualMean,
    aggregate_annual_rows,
    annual_means,
    resolve_monthly,
)
from macropulse.analysis.research import (
    ALGORITHM_VERSION,
    ANNUAL_POLICY_COMPLETE,
    AggregationFact,
    AnnualPolicyFacts,
    IncompleteYear,
    PairResearch,
    ResearchRequest,
    canonical_json,
    compute_pair_research,
    manifest_json,
    request_from_preset,
    research_manifest,
    sample_identity,
)
from macropulse.analysis.vintage import VintageConflictError, resolve_latest

__all__ = [
    "ALGORITHM_VERSION",
    "ANNUAL_POLICY_COMPLETE",
    "EXPECTED_MONTHS",
    "POLICY_COMPLETE_12",
    "POLICY_PARTIAL_OBSERVED",
    "AggregationFact",
    "AnnualMean",
    "AnnualPolicyFacts",
    "IncompleteYear",
    "PairResearch",
    "ResearchRequest",
    "VintageConflictError",
    "aggregate_annual_rows",
    "annual_means",
    "canonical_json",
    "compute_pair_research",
    "manifest_json",
    "request_from_preset",
    "research_manifest",
    "resolve_latest",
    "resolve_monthly",
    "sample_identity",
]
