"""THE shared latest-vintage selector (unit R04, audit E4).

One deterministic, pure function resolves the LATEST served record per
(country, period) group. ``views.pairing._resolve_latest`` and
``views.indexing._resolve_latest`` are thin delegations to it. No I/O, no
clock reads, no streamlit imports - the selector tests as data, like the
rest of the view layer.

Rules (evidence/R04/contract.md section 2, applied IN ORDER):

1. Eligibility BEFORE max vintage, in order source -> availability ->
   units (availability precedes revision selection - R04 review C#5):
   a. an explicit ``source=(system, code)`` filter keeps only rows whose
      source identity matches; rows without source info are unnamed
      (identity None) and pass only when no explicit filter is set;
   b. when ``as_of`` (an ISO date) is given, a row is available only when
      its ``release_time`` parses as ISO-8601 and is <= as_of end-of-day
      UTC; a MISSING/unparseable release_time EXCLUDES the row - an
      unknown release is NEVER substituted by ``retrieval_time``. A naive
      (offset-less) ISO release is read as UTC;
   c. mixed ``unit`` strings within one indicator's (country, period)
      members raise ``mixed_units`` - checked on the SURVIVING available
      members when as_of is given (an unreleased future vintage carrying a
      different unit cannot poison a valid historical read), on the
      source-filtered members when as_of is None.
2. Max vintage per (country, period): strict > on the ISO vintage string
   (the existing daily semantics preserved; no clock reads, no parsing).
3. Equal-max-vintage ties: FULL dict equality collapses exact duplicates
   to one (equality check FIRST); then >1 distinct source identity at max
   vintage without an explicit filter raises ``ambiguous_source`` (the
   source choice is the prior question - never a silent source choice);
   otherwise differing value/provenance raises ``conflicting_values``.
   NEVER first-wins. With an explicit filter every surviving row shares
   one identity, so a tie conflict is always ``conflicting_values``.

Conflict detection (rules 1c-3) is SAME-SERIES only: within each (country,
period) the rows are partitioned by ``indicator_id`` and each indicator
resolves independently - different indicators are different measurements,
never conflicts. The per-indicator results project back to the (country,
period) key deterministically (greatest under ``_sort_key``), so
multi-indicator input is order-independent and single-indicator input is
unchanged.
4. Shuffle-invariant: rows and groups are processed in a deterministic
   internal order, so any input permutation yields the identical result
   or the identical error.
5. Rows missing country_iso3/period/vintage (absent, non-string or empty)
   raise ``malformed_row`` - structural validation is unconditional and
   precedes the filters (a malformed row is named, never silently dropped).

The served record travels UNTOUCHED: the resolved value is the original
served dict object (every field preserved), never a copy or a rewrite.
The selector resolves LATEST only - "all"-vintage rows never pass through
it (the protected revisions/replay engines consume raw all-vintage rows;
``views.assembly`` keeps its own legacy resolution, a documented residual
outside the E4 crosswalk).
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, time
from typing import Any

# The closed conflict vocabulary (exact tokens, pinned by the R04 contract).
CONFLICT_REASONS = (
    "ambiguous_source",
    "conflicting_values",
    "mixed_units",
    "malformed_row",
)

_REQUIRED_ROW_KEYS = ("country_iso3", "period", "vintage")


class VintageConflictError(ValueError):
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
        super().__init__(f"{reason}: {detail}")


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


def _release_time(row: dict) -> datetime | None:
    """The row's release_time as an aware UTC datetime, or None.

    None means UNKNOWN availability (missing/unparseable release): the row
    is excluded when as_of is given - retrieval_time is NEVER substituted.
    A naive ISO datetime is read as UTC (documented).
    """
    raw = row.get("release_time")
    if not isinstance(raw, str) or not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def _resolve_partition(
    members: list[dict],
    country: str,
    period: str,
    cutoff: datetime | None,
    source: tuple[str, str] | None,
) -> dict | None:
    """Resolve ONE indicator's rows at a (country, period) to the latest row.

    Eligibility (availability -> mixed_units) then max vintage then tie
    conflict detection, all WITHIN this single indicator partition. Returns
    None when no member is available under ``as_of``. Different indicators
    are different series and never conflict with each other - the caller
    partitions by indicator_id before calling this (E4 conflicts are
    same-series only).
    """
    # Availability FIRST (C#5): unknown release is NEVER replaced by
    # retrieval_time; an unavailable row is excluded, not guessed.
    if cutoff is not None:
        available = []
        for row in members:
            release = _release_time(row)
            if release is not None and release <= cutoff:
                available.append(row)
        members = available
        if not members:
            return None

    # Mixed unit strings among the SURVIVING members of THIS indicator raise.
    units: list[Any] = []
    for row in members:
        unit = row.get("unit")
        if not any(unit == seen for seen in units):
            units.append(unit)
    if len(units) > 1:
        raise VintageConflictError(
            "mixed_units",
            f"{country} {period}: mixed unit strings "
            f"{sorted(repr(unit) for unit in units)}",
        )

    # Max vintage, strict > on the ISO string (daily semantics).
    max_vintage = max(row["vintage"] for row in members)
    tied = [row for row in members if row["vintage"] == max_vintage]

    # FULL dict equality FIRST - exact duplicates collapse.
    first = tied[0]
    if all(row == first for row in tied[1:]):
        return first

    identities = {_source_identity(row) for row in tied}
    if source is None and len(identities) > 1:
        raise VintageConflictError(
            "ambiguous_source",
            f"{country} {period} vintage {max_vintage}: "
            f"{len(identities)} distinct source identities "
            f"{sorted(repr(identity) for identity in identities)}",
        )
    raise VintageConflictError(
        "conflicting_values",
        f"{country} {period} vintage {max_vintage}: "
        f"{len(tied)} differing records at the max vintage",
    )


def resolve_latest(
    observations: list[dict],
    *,
    source: tuple[str, str] | None = None,
    as_of: str | None = None,
) -> dict[tuple[str, str], dict]:
    """(country, period) -> the served row at MAX vintage (the E4 selector).

    Eligibility BEFORE max vintage, in order source -> availability ->
    units: explicit source filter on source.system/code; with ``as_of``,
    release_time must parse ISO-8601 and be <= as_of end-of-day UTC -
    missing/unparseable release EXCLUDES the row, never retrieval-
    substituted; mixed unit strings among the SURVIVING members raise
    ``mixed_units`` (on the source-filtered group when as_of is None).
    Max vintage per (country, period) by strict > on the ISO string;
    equal-max ties collapse exact duplicates (FULL dict equality first),
    raise ``ambiguous_source`` for >1 distinct source identity without an
    explicit filter, else raise ``conflicting_values`` - never first-wins.
    Rows missing country_iso3/period/vintage raise ``malformed_row``.

    Conflict detection is SAME-SERIES only: within each (country, period)
    the rows are partitioned by ``indicator_id`` and each indicator resolves
    independently (different indicators are different measurements, never
    conflicts). The per-indicator results project back to the (country,
    period) key deterministically (greatest under ``_sort_key``: max vintage,
    then source identity, then canonical text), so multi-indicator input is
    order-independent and single-indicator input is unchanged. Shuffle-
    invariant: any permutation yields the identical result or the identical
    error. The served record travels untouched (the original dict returned).
    """
    if source is not None and (
        not isinstance(source, tuple)
        or len(source) != 2
        or not all(isinstance(part, str) for part in source)
    ):
        raise ValueError(
            f"source must be a (system, code) tuple of strings, got {source!r}"
        )

    cutoff: datetime | None = None
    if as_of is not None:
        try:
            as_of_date = date.fromisoformat(as_of)
        except (ValueError, TypeError) as exc:
            raise ValueError(
                f"as_of must be an ISO-8601 date string, got {as_of!r}"
            ) from exc
        # End-of-day UTC: the whole as_of date is available (inclusive).
        cutoff = datetime.combine(as_of_date, time.max, tzinfo=UTC)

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

    groups: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        groups.setdefault((row["country_iso3"], row["period"]), []).append(row)

    latest: dict[tuple[str, str], dict] = {}
    # Sorted group order: with several conflicting groups the SAME error
    # raises under any input permutation (rule 4).
    for key in sorted(groups):
        country, period = key
        # Partition by indicator: different indicators are different series,
        # never conflicts with each other (E4 conflicts are same-series only).
        partitions: dict[str, list[dict]] = {}
        for row in groups[key]:
            partitions.setdefault(str(row.get("indicator_id", "")), []).append(row)
        resolved: list[dict] = []
        # Sorted indicator order: a conflicting partition raises the SAME
        # error under any input permutation (rule 4).
        for indicator in sorted(partitions):
            row = _resolve_partition(
                partitions[indicator], country, period, cutoff, source
            )
            if row is not None:
                resolved.append(row)
        if resolved:
            # Deterministic projection to the (country, period) key: greatest
            # under _sort_key (max vintage, then identity, then canonical) -
            # order-independent for multi-indicator input, unchanged for
            # single-indicator input.
            latest[key] = max(resolved, key=_sort_key)
    return latest
