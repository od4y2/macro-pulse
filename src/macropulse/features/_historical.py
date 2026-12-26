"""Shared historical evidence for the research case and release timeline."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime

from macropulse.selection import (
    validate_vintages,
)
from macropulse.views import labels, replay, vintage_archive


def cutoff_day(value: date | str | None) -> date | None:
    """Only None requests latest. Convert ISO instants to UTC before taking the day."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return replay._utc(value).date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        instant = replay._parse_utc(value)
        if instant is not None:
            return instant.date()
    raise ValueError("cutoff must be an ISO date, ISO timestamp or None")


def _snapshot_rank(row: dict) -> tuple:
    """Prefer confirmed publications to proxies. Compare instants, not ISO text."""
    earliest = datetime.min.replace(tzinfo=UTC)
    release = replay.confirmed_release_index([row]).get(replay._release_key(row))
    return (
        release is not None,
        release or earliest,
        replay._parse_utc(row["retrieval_time"]) or earliest,
        repr(row["value"]),
        row["evidence_label"],
        row["retrieval_time"],
        row["release_time"],
    )


def distinct_vintages(rows: list[dict]) -> list[dict]:
    """Select one row per snapshot before counting, replaying or displaying it."""
    validate_vintages(rows)
    by_key: dict[tuple, dict] = {}
    for row in rows:
        key = replay._release_key(row)
        previous = by_key.get(key)
        if previous is None or _snapshot_rank(row) > _snapshot_rank(previous):
            by_key[key] = row
    return [by_key[k] for k in sorted(by_key)]


@dataclass(frozen=True)
class PeriodReplay:
    comparison: vintage_archive.ThreePointComparison
    history: replay.ReplayResult
    headline: dict
    finding: str
    warnings: list[str]


def replay_period(
    rows: list[dict],
    country: str,
    indicator_id: str,
    unit: str,
    period: str,
    *,
    name: str,
    cutoff: date | str | None,
    confirmed_releases: dict | None = None,
) -> PeriodReplay:
    """Use one period and one release index for the archive and selected day.

    Archive rows document their own cutoffs. Only the headline and selected
    history describe what was publicly known on the requested UTC day.
    """
    day = cutoff_day(cutoff)
    index = (
        replay.confirmed_release_index(rows)
        if confirmed_releases is None
        else confirmed_releases
    )
    tp = vintage_archive.three_timepoints(
        rows, country, indicator_id, unit, period, confirmed_releases=index
    )
    history = replay.replay_at_cutoff(rows, day, index)
    selection = history.selections[0] if history.selections else None
    warnings = []
    if history.n_rows == 1:
        warnings.append(labels.SINGLE_VINTAGE_NOTE)
    if tp.first_release is None and period:
        warnings.append(
            labels.REPLAY_NO_RELEASE_NOTE
            + " Recover: the Provenance archive view shows stored vintages "
            "(archive visibility, never a claimed public release)."
        )
    for exclusion in history.exclusions:
        if exclusion["reason"] == "after_cutoff":
            warnings.append(f"{exclusion['period']}: {exclusion['detail']}")

    first_public = tp.first_release is not None and (
        day is None or tp.first_release <= day
    )
    revision_public = tp.revision_cutoff is not None and (
        day is None or tp.revision_cutoff <= day
    )
    verified = tp.verified and first_public and revision_public
    headline = {
        "cutoff": day.isoformat() if day else None,
        "first_release_date": tp.first_release.isoformat() if first_public else None,
        "first_release_vintage": tp.first_vintage if first_public else None,
        "revision_date": tp.revision_cutoff.isoformat() if revision_public else None,
        "revision_vintage": tp.revision_vintage if revision_public else None,
        "first_release_value": tp.first_value if first_public else None,
        "revision_value": tp.revision_value if revision_public else None,
        "delta": tp.delta if verified else None,
        "verified": verified,
    }

    cutoff_text = day.isoformat() if day else "latest"
    if not rows:
        finding = (
            f"No {name} vintage rows served for {country}; no first-release/"
            "revision comparison is possible."
        )
    elif verified:
        finding = (
            f"{country} {period}: {name} first confirmed release "
            f"{tp.first_release} showed {tp.first_value!r}, revised to "
            f"{tp.revision_value!r} by {tp.revision_cutoff} "
            f"(delta {tp.delta:+}); both releases are public at the cutoff."
        )
    elif revision_public:
        finding = (
            f"{country} {period}: both releases are public at cutoff {cutoff_text}, "
            "but a comparable first-release and revision value pair is unavailable."
        )
    elif first_public:
        finding = (
            f"{country} {period}: at cutoff {cutoff_text} only the first confirmed "
            f"release ({tp.first_release}, value {tp.first_value!r}) was "
            "public; the later revision is not yet evidenced, so the revision delta "
            "is unavailable (None, never look-ahead)."
        )
    elif tp.first_release is not None:
        finding = (
            f"{country} {period}: cutoff {cutoff_text} is before the first confirmed "
            f"release ({tp.first_release}); nothing was demonstrably "
            "public yet, so no value or delta is reported (never look-ahead)."
        )
    else:
        finding = (
            f"{country} {period}: {name} has no confirmed public release "
            "evidenced; first-release vs revision cannot be verified."
        )
    if selection is not None and day is not None:
        if selection.status == "ok":
            finding += (
                f" At cutoff {cutoff_text}, the replay shows {selection.selected_value!r} "
                f"(released {selection.confirmed_release})."
            )
        else:
            finding += (
                f" At cutoff {cutoff_text}, nothing was demonstrably public yet "
                f"({selection.status})."
            )
    return PeriodReplay(tp, history, headline, finding, warnings)
