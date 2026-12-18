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

from importlib import import_module

# Importing a child first initializes this package. Resolve conveniences only
# after initialization, so loading one kernel never pulls in its consumers.
_EXPORTS = {
    "ALGORITHM_VERSION": "research",
    "ANNUAL_POLICY_COMPLETE": "research",
    "EXPECTED_MONTHS": "aggregation",
    "POLICY_COMPLETE_12": "aggregation",
    "POLICY_PARTIAL_OBSERVED": "aggregation",
    "AggregationFact": "research",
    "AnnualMean": "aggregation",
    "AnnualPolicyFacts": "research",
    "IncompleteYear": "research",
    "PairResearch": "research",
    "ResearchRequest": "research",
    "VintageConflictError": "vintage",
    "aggregate_annual_rows": "aggregation",
    "annual_means": "aggregation",
    "canonical_json": "research",
    "compute_pair_research": "research",
    "manifest_json": "research",
    "request_from_preset": "research",
    "research_manifest": "research",
    "resolve_latest": "vintage",
    "resolve_monthly": "aggregation",
    "sample_identity": "research",
}
__all__ = list(_EXPORTS)
_SUBMODULES = frozenset((*_EXPORTS.values(), "publication"))


def __getattr__(name: str) -> object:
    if name in _SUBMODULES:
        return import_module(f".{name}", __name__)
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = import_module(f".{_EXPORTS[name]}", __name__)
    value = getattr(module, name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | _SUBMODULES | _EXPORTS.keys())
