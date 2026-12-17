"""Shared analysis primitives (unit R04, audit E4).

``vintage.resolve_latest`` is THE shared latest-vintage selector: pure,
deterministic, shuffle-invariant, with the closed ``VintageConflictError``
reason vocabulary (ambiguous_source, conflicting_values, mixed_units,
malformed_row). ``views.pairing`` and ``views.indexing`` delegate their
private ``_resolve_latest`` to it; the protected revisions/replay engines
consume raw all-vintage rows and never pass through the selector.
"""

from macropulse.analysis.vintage import VintageConflictError, resolve_latest

__all__ = ["VintageConflictError", "resolve_latest"]
