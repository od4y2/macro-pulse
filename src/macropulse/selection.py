"""Pure logical identities shared by storage adapters, analytics and evidence."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import NamedTuple


class Source(NamedTuple):
    system: str
    code: str
    role: str


class SelectionError(ValueError):
    """A single analytical series cannot be constructed without losing evidence."""

    def __init__(self, message: str, *, reason: str = "conflicting_values"):
        self.reason = reason
        super().__init__(message)


def source_of(row: dict) -> Source:
    src = row.get("source") or {}
    return Source(*(str(src.get(k) or "") for k in Source._fields))


def validate_series(rows: Iterable[dict], *, require_source: bool = False) -> None:
    """Validate per indicator/economy, including disjoint periods across sources."""
    sources = defaultdict(set)
    units = defaultdict(set)
    for row in rows:
        key = (row.get("indicator_id", ""), row["country_iso3"])
        sources[key].add(source_of(row))
        units[key].add(
            tuple(row.get(k) for k in ("unit", "frequency", "seasonal_adjustment"))
        )
    for key in sorted(sources):
        candidates = sources[key]
        if len(candidates) > 1:
            names = ", ".join("/".join(s) for s in sorted(candidates))
            raise SelectionError(
                f"{key}: ambiguous source ({names}). Select one source.",
                reason="ambiguous_source",
            )
        if require_source and not all(next(iter(candidates))):
            raise SelectionError(f"{key}: incomplete source identity")
        if len(units[key]) > 1:
            raise SelectionError(
                f"{key}: inconsistent unit, frequency or seasonal adjustment",
                reason="mixed_units",
            )


def validate_vintages(rows: Iterable[dict]) -> None:
    """History may have re-ingestions. They cannot change the original value."""
    records = list(rows)
    # History returns separate entries per unit. Analysis validates the
    # complete series, so unlike units can never feed one calculation.
    by_unit = defaultdict(list)
    for row in records:
        by_unit[row.get("unit")].append(row)
    for group in by_unit.values():
        validate_series(group)
    seen = {}
    for row in records:
        key = (
            row["country_iso3"],
            row["indicator_id"],
            row.get("unit"),
            row["period"],
            row["vintage"],
            source_of(row),
        )
        value = (row["value"], row.get("missing_reason"), row.get("evidence_label"))
        if seen.setdefault(key, value) != value:
            raise SelectionError("Conflicting evidence for the same stored vintage")


def _instant(raw: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).astimezone(UTC)


def _known(row: dict, cutoff: date | datetime) -> datetime | None:
    released = _instant(row.get("release_time"))
    retrieved = _instant(row.get("retrieval_time"))
    if released is None or retrieved is None or released == retrieved:
        return None
    if isinstance(cutoff, datetime):
        end = cutoff if cutoff.tzinfo else cutoff.replace(tzinfo=UTC)
        return released if released <= end else None
    return released if released.date() <= cutoff else None


def select_observations(
    rows: Iterable[dict],
    *,
    source: Source | None = None,
    cutoff: date | datetime | None = None,
    archive_day: date | None = None,
    require_source: bool = True,
) -> list[dict]:
    """Choose stored vintages, archive visibility, or confirmed releases, never mix them.

    Return the original records, including explicit missing values and provenance.
    Narrow adapters for old in-memory fixtures can permit unnamed sources.
    """
    if archive_day is not None and cutoff is not None:
        raise ValueError("Choose archive visibility or confirmed publication")
    if cutoff is not None and not isinstance(cutoff, date):
        raise ValueError("A confirmed cutoff must be a date or datetime")
    eligible = {}
    ranks = {}
    for row in rows:
        if source is not None and source_of(row) != source:
            continue
        vintage = row["vintage"]
        if archive_day is not None and date.fromisoformat(vintage) > archive_day:
            continue
        release = _known(row, cutoff) if cutoff is not None else None
        if cutoff is not None and release is None:
            continue
        identity = (
            row.get("indicator_id", ""),
            row["country_iso3"],
            row["period"],
            vintage,
            source_of(row),
        )
        if identity in eligible and eligible[identity] != row:
            validate_series((eligible[identity], row), require_source=require_source)
            raise SelectionError(
                f"{identity}: conflicting observations for one vintage"
            )
        eligible[identity] = row
        ranks[identity] = (release, vintage)
    validate_series(eligible.values(), require_source=require_source)
    best = {}
    for key in eligible:
        group = key[:3]
        if group not in best or ranks[key] > ranks[best[group]]:
            best[group] = key
    return [eligible[best[key]] for key in sorted(best)]


def single_indicator(rows: list[dict]) -> dict[tuple[str, str], dict]:
    selected = select_observations(rows, require_source=False)
    if len({r.get("indicator_id") for r in selected}) > 1:
        raise SelectionError("Expected one indicator per series")
    return {(r["country_iso3"], r["period"]): r for r in selected}
