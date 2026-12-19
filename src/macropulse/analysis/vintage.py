"""Adapt the shared observation selector to research and per-indicator views.

Legacy callers can narrow by (system, code). The common selector still
validates roles, basis, availability and conflicting evidence.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from macropulse.selection import SelectionError, select_observations, validate_series

# The closed conflict vocabulary (exact tokens, pinned by the R04 contract).
CONFLICT_REASONS = (
    "ambiguous_source",
    "conflicting_values",
    "mixed_units",
    "malformed_row",
)

_REQUIRED_ROW_KEYS = ("country_iso3", "period", "vintage")


class VintageConflictError(SelectionError):
    """A latest-vintage group cannot be resolved without a silent choice.

    The message always begins with one of the closed ``CONFLICT_REASONS``
    tokens (``ambiguous_source``, ``conflicting_values``, ``mixed_units``,
    ``malformed_row``) followed by a deterministic detail naming the
    group/rows; ``reason`` exposes the token programmatically. A
    ``ValueError`` subclass, so existing ValueError callers keep working.
    """

    def __init__(self, reason: str, detail: str) -> None:
        if reason not in CONFLICT_REASONS:
            raise ValueError(f"unknown vintage conflict reason {reason!r}")
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}", reason=reason)


def _canonical(row: Any) -> str:
    """Order-insensitive deterministic text form of a row (sorting/details).

    json.dumps with sorted keys is insertion-order independent for the
    string-keyed dicts the service serves; the repr fallback covers
    pathological non-JSON shapes deterministically enough for ordering.
    """
    try:
        return json.dumps(row, sort_keys=True, ensure_ascii=True, default=repr)
    except (TypeError, ValueError):
        return repr(row)


def _excerpt(row: Any, limit: int = 200) -> str:
    text = _canonical(row)
    return text if len(text) <= limit else text[:limit] + "..."


def _source_identity(row: dict) -> tuple[str, str] | None:
    """The (system, code) identity, or None for an unnamed row.

    A row without a source dict, or whose source lacks a string system or
    code, is unnamed: it passes only when no explicit source filter is set.
    """
    src = row.get("source")
    if not isinstance(src, dict):
        return None
    system = src.get("system")
    code = src.get("code")
    if not isinstance(system, str) or not isinstance(code, str):
        return None
    return (system, code)


def _sort_key(row: Any) -> tuple:
    """A total, input-order-independent ordering key (rule 4).

    Equal dicts compare equal under ``==`` regardless of insertion order,
    so the canonical text form (not repr) is the final tiebreaker.
    """
    if isinstance(row, dict):
        identity = _source_identity(row)
        return (
            str(row.get("country_iso3", "")),
            str(row.get("period", "")),
            str(row.get("vintage", "")),
            identity if identity is not None else ("", ""),
            _canonical(row),
        )
    return ("", "", "", ("", ""), _canonical(row))


def resolve_latest(
    observations: list[dict],
    *,
    source: tuple[str, str] | None = None,
    as_of: str | None = None,
) -> dict[tuple[str, str], dict]:
    """Resolve a single series, using a UTC public cutoff when supplied."""
    if source is not None and (
        not isinstance(source, tuple)
        or len(source) != 2
        or not all(isinstance(part, str) for part in source)
    ):
        raise ValueError(
            f"source must be a (system, code) tuple of strings, got {source!r}"
        )

    cutoff = None
    if as_of is not None:
        try:
            cutoff = date.fromisoformat(as_of)
        except (ValueError, TypeError) as exc:
            raise ValueError("as_of must be an ISO-8601 date string") from exc

    # Deterministic internal order (rule 4): never process in input order.
    rows = sorted(observations, key=_sort_key)

    # Rule 5: structural validation FIRST, unconditional - a malformed row
    # is named even when a filter would otherwise have dropped it.
    for row in rows:
        if not isinstance(row, dict):
            raise VintageConflictError(
                "malformed_row", f"row is not a dict: {_excerpt(row)}"
            )
        missing = [
            key
            for key in _REQUIRED_ROW_KEYS
            if not isinstance(row.get(key), str) or not row.get(key)
        ]
        if missing:
            raise VintageConflictError(
                "malformed_row",
                f"missing/invalid {', '.join(missing)} in row {_excerpt(row)}",
            )

    # Rule 1a: explicit source filter (unnamed rows pass only without one).
    if source is not None:
        rows = [row for row in rows if _source_identity(row) == source]

    try:
        selected = select_observations(rows, cutoff=cutoff, require_source=False)
    except SelectionError as exc:
        raise VintageConflictError(exc.reason, str(exc)) from exc
    if len({row.get("indicator_id") for row in selected}) > 1:
        raise VintageConflictError("malformed_row", "Expected one indicator per series")
    return {(r["country_iso3"], r["period"]): r for r in selected}


def latest_by_indicator(observations: list[dict]) -> list[dict]:
    """Keep all indicators in display data. Resolve only repeated cells.

    Normal API rows are already unique. Preserve their ordering and avoid
    serializing the full panel when there are no ties.
    """
    try:
        validate_series(observations)
    except SelectionError as exc:
        raise VintageConflictError(exc.reason, str(exc)) from exc
    seen = set()
    for row in observations:
        key = (row.get("indicator_id"), row.get("country_iso3"), row.get("period"))
        if key in seen:
            break
        seen.add(key)
    else:
        return observations
    groups: dict[str, list[dict]] = {}
    for row in observations:
        groups.setdefault(str(row.get("indicator_id", "")), []).append(row)
    return [
        row
        for indicator in sorted(groups)
        for row in resolve_latest(groups[indicator]).values()
    ]
