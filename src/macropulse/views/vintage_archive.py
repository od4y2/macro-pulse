"""Pure vintage-archive engine (unit U14, Revision History and Replay).

Consumes the RAW all-vintage observation dicts (the S03 ``ObservationOut``
wire shape, NOT the formatted provenance rows) and answers three distinct
questions WITHOUT conflating them: what the ARCHIVE held at a cutoff
(``archive_at_cutoff``), when each period was first stored / first
archive-visible / first CONFIRMED public (``vintage_marks``), and the
three-point before-release / first-release / revision comparison
(``three_timepoints``). Everything here is a deterministic function of
the served records - no I/O, no clock reads, no streamlit/plotly/numpy/
scipy/pandas imports - so the engine tests as data, like the rest of the
view layer (mirrors views.revisions U09 and views.replay U10).

Governance carried into the archive view:

- THIS IS THE ARCHIVE VIEW, NOT PUBLIC AVAILABILITY: selection is by the
  latest STORED vintage <= cutoff (ALFRED archive visibility per the
  stored snapshot stamp), explicitly NOT a claim of confirmed public
  availability. The official replay is views.replay.replay_at_cutoff
  (the UNCHANGED U10 engine: confirmed-release selection, release_time
  != retrieval_time); ``three_timepoints`` REUSES that engine at every
  cutoff and never re-derives its verdicts. Both views coexist;
- FOUR DISTINCT DATES stay separate, never conflated: the observation
  period (``period``), the publication / confirmed public release
  (``release_time`` ONLY when distinct from ingestion), the ingestion /
  retrieval stamp (``retrieval_time``) and the stored snapshot stamp
  (``vintage``). first_stored, earliest_archive_visible and
  confirmed_first_release are marked SEPARATELY: first stored is the
  earliest vintage held in the database, earliest archive-visible is
  the earliest ALFRED vintage carrying the period (equal while the
  store holds the full chain - the fields stay DISTINCT by contract),
  and confirmed first release is the earliest official-calendar-mapped
  publication - NEVER inferred from ingestion. The U10
  ``confirmed_release_index`` is the single source of confirmed-release
  truth, reused here (equal stamps = ingestion proxy = no confirmed
  release; missing/non-parseable stamps stay absent);
- naive ISO stamps are read as UTC (the service serves UTC - a
  documented convention, never a manufactured date); confirmed
  releases are DATE precision (the provider calendar publishes dates,
  not timestamps; stored at midnight UTC) and cutoffs are UTC days,
  INCLUSIVE;
- same-value consecutive vintages are a GENUINE zero revision, counted
  SEPARATELY (``n_same_value_transitions``) from value changes
  (``n_value_changes``); value comparison is exact ``Decimal(repr(...))``
  arithmetic; a missing (None) endpoint counts as NEITHER - missing is
  never zero-filled or interpolated;
- no look-ahead: an archive selection's vintage never exceeds the
  cutoff; a replay selection's confirmed release never exceeds the
  cutoff (a vintage stored EARLY but published LATE is never public
  before its publication date - the U10 engine guarantees it);
- source rows are only READ - the FULL selected dict travels untouched
  (units, dates, metadata, quality flags, missingness); the UI
  disclosure prose lives in views.labels (frontend), never here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise

from macropulse.selection import validate_vintages
from macropulse.views.assembly import MISSING, _fmt_value
from macropulse.views.overview import _diff, source_label, source_url
from macropulse.views.replay import (
    _release_key,
    _utc,
    confirmed_release_index,
    replay_at_cutoff,
)

# --- closed vocabularies (exact per evidence/U14/contract.md) --------------------

ARCHIVE_STATUSES = ("ok", "not_yet_visible", "empty")
ARCHIVE_STATES = ("available", "incomplete", "unavailable")

# Closed display text for an absent date. Never a fabricated date.
_UNAVAILABLE = "unavailable"

# The three comparison timepoints, in display order (closed vocabulary).
_THREE_TIMEPOINTS = ("before_release", "after_first_release", "after_revision")

# The storage precision of a confirmed release: the provider calendar
# publishes DATES (stored at midnight UTC), never times of day.
_RELEASE_PRECISION = "date"


# --- frozen structures (exact field names/order pinned by the contract) ---------


@dataclass(frozen=True)
class ArchiveSelection:
    """One observation period's ARCHIVE verdict; provenance untouched.

    This is the archive view (latest STORED vintage visible at the
    cutoff, ALFRED visibility) - NOT confirmed public availability.
    """

    country_iso3: str
    indicator_id: str
    unit: str
    period: str  # ISO date string (the observation period)
    selected_vintage: str | None  # the selected stored snapshot; None unless ok
    selected_value: float | None  # None == missing/unselected, never imputed
    n_vintages: int  # served rows in the group (each one stored snapshot)
    n_visible_at_cutoff: int  # stored vintages <= cutoff (all in latest mode)
    status: str  # one of ARCHIVE_STATUSES
    source_system: str
    source_code: str
    evidence_label: str
    quality_grade: str
    missing_reason: str | None
    selected_row: dict | None  # the FULL selected observation dict; None unless ok


@dataclass(frozen=True)
class ArchiveResult:
    """The auditable archive view of one all-vintage selection at one cutoff."""

    selections: tuple[ArchiveSelection, ...]  # (period, country, indicator, unit) ASC
    cutoff: date | None  # the UTC day cutoff; None == latest stored mode
    n_groups: int
    n_ok: int
    n_not_yet_visible: int
    n_empty: int
    archive_state: str  # one of ARCHIVE_STATES
    exclusions: tuple[dict, ...]  # {period, reason, detail, n_vintages} per non-ok


@dataclass(frozen=True)
class ThreePointComparison:
    """One period's before-release / first-release / revision comparison.

    Every verdict is the UNCHANGED U10 replay engine's verdict at that
    cutoff (views.replay.replay_at_cutoff, reused never re-derived).
    verified is True iff BOTH confirmed releases exist and the exact
    delta is available; an unavailable point is named, never zero-filled.
    """

    period: str  # ISO date string (the observation period)
    before_cutoff: date | None  # day BEFORE the first confirmed release
    first_release: date | None  # the first confirmed public release date
    first_value: float | None  # the U10-selected value at the first release
    first_vintage: str | None  # the U10-selected vintage at the first release
    revision_cutoff: date | None  # first LATER confirmed release with a
    # DIFFERENT value; else the latest confirmed release; None when <2
    revision_value: float | None  # the U10-selected value at the revision point
    revision_vintage: str | None  # the U10-selected vintage at the revision point
    delta: float | None  # exact revision - first via overview._diff; None if missing
    verified: bool  # both confirmed releases exist AND delta is not None
    rows: tuple[dict, ...]  # THREE display rows, _THREE_TIMEPOINTS order


# --- internal machinery ----------------------------------------------------------


def _group_key(o: dict) -> tuple[str, str, str, str]:
    """An archive compares ONLY identical economy/indicator/unit/period rows."""
    return (o["country_iso3"], o["indicator_id"], o["unit"], o["period"])


def _stored_key(o: dict) -> tuple[str, str, str]:
    """The verified stored ordering: vintage primary, release/retrieval ties.

    The U09/U10 tie-break convention (raw ISO strings): the vintage is
    the VERIFIED stored snapshot date, so an unverified release_time
    never reorders the archive; ties resolve deterministically.
    """
    return (o["vintage"], o["release_time"], o["retrieval_time"])


def _values_differ(a: float | None, b: float | None) -> bool:
    """Exact Decimal(repr) inequality; a None endpoint is NEVER a change.

    Missing is never zero-filled and never compared as a value: when
    either endpoint is None the answer is False (no demonstrable value
    change), the same conservative direction as the marks counters.
    """
    if a is None or b is None:
        return False
    return Decimal(repr(a)) != Decimal(repr(b))


def _archive_selection(
    country: str,
    indicator: str,
    unit: str,
    period: str,
    members: list[dict],
    cutoff: date | None,
) -> ArchiveSelection:
    """One group's ARCHIVE verdict: the latest STORED vintage <= cutoff.

    ALFRED archive visibility, NOT public availability: among rows with
    vintage <= cutoff (ISO date compare; cutoff None -> all) the MAX
    vintage wins, tie release_time then retrieval_time ASC (max by the
    tuple - deterministic regardless of input order). Status precedence
    (closed): no stored row -> "empty"; rows exist but none <= cutoff ->
    "not_yet_visible"; else "ok". A non-ok group names the latest STORED
    snapshot's provenance (the U10 convention) - never a selection claim.
    """
    visible = [
        o for o in members if cutoff is None or o["vintage"] <= cutoff.isoformat()
    ]
    if not members:
        status = "empty"
    elif not visible:
        status = "not_yet_visible"
    else:
        status = "ok"

    selected_row: dict | None = None
    if visible:
        selected_row = max(visible, key=_stored_key)
    if selected_row is not None:
        provenance = selected_row
    elif members:
        provenance = max(members, key=_stored_key)
    else:
        provenance = None
    return ArchiveSelection(
        country_iso3=country,
        indicator_id=indicator,
        unit=unit,
        period=period,
        selected_vintage=(
            selected_row["vintage"] if selected_row is not None else None
        ),
        selected_value=selected_row["value"] if selected_row is not None else None,
        n_vintages=len(members),
        n_visible_at_cutoff=len(visible),
        status=status,
        source_system=provenance["source"]["system"] if provenance is not None else "",
        source_code=provenance["source"]["code"] if provenance is not None else "",
        evidence_label=provenance["evidence_label"] if provenance is not None else "",
        quality_grade=provenance["quality_grade"] if provenance is not None else "",
        missing_reason=provenance["missing_reason"] if provenance is not None else None,
        selected_row=selected_row,
    )


def _archive_exclusion_detail(s: ArchiveSelection, cutoff: date | None) -> str:
    """Closed, factual exclusion prose (the frontend captions decorate it)."""
    if s.status == "not_yet_visible":
        # not_yet_visible only arises under a historical cutoff (cutoff
        # None admits every stored vintage), so the cutoff is a date.
        return (
            f"all {s.n_vintages} stored vintage(s) fall after the UTC day "
            f"cutoff {cutoff.isoformat()}; not yet visible in the archive "
            "at the cutoff - excluded"
        )
    if s.status == "empty":
        return "no stored vintage for this period"
    raise ValueError(f"unknown archive status {s.status!r}")


def _verdict_at(group_rows: list[dict], cutoff: date | None, index: dict):
    """The UNCHANGED U10 replay verdict for one group at one cutoff.

    The engine is REUSED, never re-derived: replay_at_cutoff on the
    group's rows with the group's confirmed-release index. A group with
    no rows yields no selection -> None (the caller names "empty").
    """
    result = replay_at_cutoff(group_rows, cutoff, index)
    return result.selections[0] if result.selections else None


def _point_row(timepoint: str, cutoff: date | None, selection) -> dict:
    """One three-point display row; keys EXACTLY pinned by the contract.

    cutoff is the ISO date or "unavailable"; status is the U10 replay
    verdict at that cutoff (cutoff None -> U10 latest mode); vintage /
    value / confirmed_release carry that verdict's selection (absent ->
    MISSING / named missing / "unavailable" - never fabricated).
    """
    return {
        "timepoint": timepoint,
        "cutoff": cutoff.isoformat() if cutoff is not None else _UNAVAILABLE,
        "status": selection.status if selection is not None else "empty",
        "vintage": (
            selection.selected_vintage
            if selection is not None and selection.selected_vintage is not None
            else MISSING
        ),
        "value": (
            _fmt_value(selection.selected_value, selection.missing_reason)
            if selection is not None
            else _fmt_value(None, None)
        ),
        "confirmed_release": (
            selection.confirmed_release
            if selection is not None and selection.confirmed_release is not None
            else _UNAVAILABLE
        ),
    }


# --- the archive builder (closed status precedence; vintage-ordered) --------------


def archive_at_cutoff(observations: list[dict], cutoff: date | None) -> ArchiveResult:
    """The ARCHIVE VIEW of the all-vintage rows at a UTC DAY cutoff.

    THIS IS THE ARCHIVE VIEW (stored snapshot visibility per ALFRED
    vintage), NOT confirmed public availability: per (country_iso3,
    indicator_id, unit, period) group, among rows with vintage <= cutoff
    (ISO date compare, INCLUSIVE; cutoff None -> all stored vintages)
    the MAX vintage wins, tie release_time then retrieval_time ASC
    (deterministic regardless of input order). Status precedence
    (closed): no stored row -> "empty"; rows exist but none <= cutoff ->
    "not_yet_visible"; else "ok" with selected_row = that FULL
    observation dict (identity preserved). Official replay by confirmed
    public release is views.replay.replay_at_cutoff (the UNCHANGED U10
    engine) - a separate view, never conflated with this one.

    selections sort by (period, country_iso3, indicator_id, unit).
    archive_state: "unavailable" iff n_ok == 0, "available" iff every
    group is ok, else "incomplete". exclusions name EVERY non-ok group
    {period, reason, detail, n_vintages}. Source dicts are only read,
    never mutated; missing values are never zero-filled or interpolated.
    """
    validate_vintages(
        o for o in observations if cutoff is None or o["vintage"] <= cutoff.isoformat()
    )
    groups: dict[tuple[str, str, str, str], list[dict]] = {}
    for o in observations:
        groups.setdefault(_group_key(o), []).append(o)

    selections = [
        _archive_selection(country, indicator, unit, period, members, cutoff)
        for (country, indicator, unit, period), members in groups.items()
    ]
    selections.sort(key=lambda s: (s.period, s.country_iso3, s.indicator_id, s.unit))

    n_ok = sum(1 for s in selections if s.status == "ok")
    if n_ok == 0:
        archive_state = "unavailable"
    elif n_ok == len(selections):
        archive_state = "available"
    else:
        archive_state = "incomplete"
    return ArchiveResult(
        selections=tuple(selections),
        cutoff=cutoff,
        n_groups=len(groups),
        n_ok=n_ok,
        n_not_yet_visible=sum(1 for s in selections if s.status == "not_yet_visible"),
        n_empty=sum(1 for s in selections if s.status == "empty"),
        archive_state=archive_state,
        exclusions=tuple(
            {
                "period": s.period,
                "reason": s.status,
                "detail": _archive_exclusion_detail(s, cutoff),
                "n_vintages": s.n_vintages,
            }
            for s in selections
            if s.status != "ok"
        ),
    )


# --- display shaping (reuse the overview conventions; unavailable named) ---------


def archive_history_rows(result: ArchiveResult) -> list[dict]:
    """One archive-history row per selection, in selection order.

    Keys EXACTLY pinned: ["period", "unit", "selected_vintage",
    "selected_value", "status", "n_visible_at_cutoff", "source",
    "source_url"]. selected_value is full-precision via
    assembly._fmt_value (a missing value is named "missing (<reason>)",
    never blank or zero); an absent selected_vintage names MISSING (the
    U09 convention). source / source_url reuse overview.source_label /
    source_url over the selection's carried provenance (for an excluded
    group that is the latest STORED snapshot's source - named, never
    invented). This is the ARCHIVE VIEW, not confirmed public
    availability; official replay is views.replay.
    """
    rows: list[dict] = []
    for s in result.selections:
        source = {"system": s.source_system, "code": s.source_code}
        rows.append(
            {
                "period": s.period,
                "unit": s.unit,
                "selected_vintage": (
                    s.selected_vintage if s.selected_vintage is not None else MISSING
                ),
                "selected_value": _fmt_value(s.selected_value, s.missing_reason),
                "status": s.status,
                "n_visible_at_cutoff": s.n_visible_at_cutoff,
                "source": source_label(source),
                "source_url": source_url(source) or "",
            }
        )
    return rows


# --- the three first-release marks (kept DISTINCT by contract) --------------------


def vintage_marks(observations: list[dict]) -> list[dict]:
    """Per (country, indicator, unit, period) group: the three marks.

    Keys EXACTLY pinned: ["country_iso3", "indicator_id", "unit",
    "period", "first_stored", "earliest_archive_visible",
    "confirmed_first_release", "n_vintages", "n_value_changes",
    "n_same_value_transitions"].

    - first_stored = min vintage (the earliest vintage held in the
      database); earliest_archive_visible = min vintage (the earliest
      ALFRED vintage carrying the period) - EQUAL while the store holds
      the full chain; the fields stay DISTINCT by contract because they
      answer different questions (storage vs archive visibility);
    - confirmed_first_release = min release_time DATE among rows with a
      CONFIRMED public release (release_time != retrieval_time, both
      parsed as UTC - the reused U10 confirmed_release_index, never
      inferred from ingestion); None when no confirmed row exists (the
      UI displays "unavailable");
    - transitions between consecutive vintage-ordered points (the U09
      ordering: vintage, release_time, retrieval_time ASC): both values
      non-None and exact Decimal(repr) DIFFERENT -> n_value_changes;
      equal -> n_same_value_transitions (a GENUINE zero revision,
      annotated separately); a None endpoint -> NEITHER (missing is
      never zero).

    Rows sort by (period, country_iso3, indicator_id, unit) -
    deterministic regardless of input order. Empty input -> []. Source
    dicts are only read, never mutated.
    """
    validate_vintages(observations)
    index = confirmed_release_index(observations)
    groups: dict[tuple[str, str, str, str], list[dict]] = {}
    for o in observations:
        groups.setdefault(_group_key(o), []).append(o)

    rows: list[dict] = []
    for (country, indicator, unit, period), members in groups.items():
        ordered = sorted(members, key=_stored_key)
        first_stored = ordered[0]["vintage"]
        confirmed_dates = [
            index[_release_key(o)].date() for o in ordered if _release_key(o) in index
        ]
        n_value_changes = 0
        n_same_value_transitions = 0
        for a, b in pairwise(ordered):
            if a["value"] is None or b["value"] is None:
                continue
            if Decimal(repr(a["value"])) == Decimal(repr(b["value"])):
                n_same_value_transitions += 1
            else:
                n_value_changes += 1
        rows.append(
            {
                "country_iso3": country,
                "indicator_id": indicator,
                "unit": unit,
                "period": period,
                "first_stored": first_stored,
                "earliest_archive_visible": first_stored,
                "confirmed_first_release": (
                    min(confirmed_dates).isoformat() if confirmed_dates else None
                ),
                "n_vintages": len(members),
                "n_value_changes": n_value_changes,
                "n_same_value_transitions": n_same_value_transitions,
            }
        )
    rows.sort(
        key=lambda r: (r["period"], r["country_iso3"], r["indicator_id"], r["unit"])
    )
    return rows


# --- the three-point comparison (the U10 engine REUSED at every cutoff) -----------


def three_timepoints(
    observations: list[dict],
    country_iso3: str,
    indicator_id: str,
    unit: str,
    period: str,
    *,
    confirmed_releases: dict | None = None,
) -> ThreePointComparison:
    """One period's before-release / first-release / revision comparison.

    Implementation: the group's rows are replayed through the UNCHANGED
    U10 engine (views.replay.replay_at_cutoff) at each cutoff - the
    verdicts are REUSED, never re-derived. If supplied, the same confirmed
    release index drives all three cutoffs and the caller's selected day.
    Ignore entries from other groups. An explicitly empty index means
    there is no confirmation.

    - before_cutoff = the day BEFORE the first confirmed release (None
      when no confirmed release exists);
    - first_release = the earliest confirmed public release date;
      first_value / first_vintage = the U10 selection at that date;
    - revision_cutoff = the first LATER confirmed release whose
      U10-selected value DIFFERS from first_value (exact Decimal(repr)
      comparison; a None endpoint is never a change); else the latest
      confirmed release; None when fewer than 2 confirmed releases
      exist;
    - delta = float(overview._diff(revision_value, first_value)) - exact
      Decimal(repr) arithmetic; None when either endpoint is missing or
      non-finite;
    - verified = True iff BOTH confirmed releases exist AND delta is not
      None;
    - rows = THREE display rows (timepoint in _THREE_TIMEPOINTS order),
      keys EXACTLY ["timepoint", "cutoff", "status", "vintage", "value",
      "confirmed_release"]: cutoff ISO date or "unavailable"; status the
      U10 replay verdict at that cutoff ("ok" / "after_cutoff" /
      "no_confirmed_release" / "empty"); value full precision or named
      missing; confirmed_release ISO date or "unavailable". A row whose
      cutoff is unavailable (None) carries the U10 LATEST-mode verdict
      (replay at cutoff None) - so with NO confirmed release every row
      is honestly unavailable (never fabricated), and with only ONE
      confirmed release the after_revision row names the latest
      confirmed state (the first release itself) under cutoff
      "unavailable" with verified False.

    No confirmed release -> verified False and every row honestly
    unavailable. An absent group (no rows) -> every field None/False and
    every row "empty". Source dicts are only read, never mutated;
    missing values are never zero-filled.
    """
    key = (country_iso3, indicator_id, unit, period)
    group_rows = [o for o in observations if _group_key(o) == key]
    validate_vintages(group_rows)
    if confirmed_releases is None:
        index = confirmed_release_index(group_rows)
    else:
        index = {
            k: _utc(confirmed_releases[k])
            for k in map(_release_key, group_rows)
            if k in confirmed_releases
        }
    release_dates = sorted({dt.date() for dt in index.values()})

    before_cutoff: date | None = None
    first_release: date | None = None
    first_value: float | None = None
    first_vintage: str | None = None
    revision_cutoff: date | None = None
    revision_value: float | None = None
    revision_vintage: str | None = None
    delta: float | None = None
    sel_before = sel_first = sel_revision = None

    if release_dates:
        first_release = release_dates[0]
        before_cutoff = first_release - timedelta(days=1)
        sel_before = _verdict_at(group_rows, before_cutoff, index)
        sel_first = _verdict_at(group_rows, first_release, index)
        first_value = sel_first.selected_value
        first_vintage = sel_first.selected_vintage
        later = release_dates[1:]
        if later:
            # Default: the latest confirmed release; the first LATER
            # release with a DIFFERENT value wins when one exists.
            revision_cutoff = later[-1]
            for release_date in later:
                candidate = _verdict_at(group_rows, release_date, index)
                if _values_differ(candidate.selected_value, first_value):
                    revision_cutoff = release_date
                    break
            sel_revision = _verdict_at(group_rows, revision_cutoff, index)
            revision_value = sel_revision.selected_value
            revision_vintage = sel_revision.selected_vintage
            if first_value is not None and revision_value is not None:
                diff = _diff(revision_value, first_value)
                delta = float(diff) if diff is not None else None
        else:
            # Only ONE confirmed release: no distinct revision point
            # exists. The after_revision row carries the honest U10
            # latest-mode verdict (the first release itself) under cutoff
            # "unavailable"; verified stays False.
            sel_revision = _verdict_at(group_rows, None, index)
    else:
        # No confirmed release: every row carries the honest U10
        # latest-mode verdict (no_confirmed_release / empty) - never a
        # fabricated date or value.
        sel_before = sel_first = sel_revision = _verdict_at(group_rows, None, index)

    verified = (
        first_release is not None and revision_cutoff is not None and delta is not None
    )
    rows = (
        _point_row("before_release", before_cutoff, sel_before),
        _point_row("after_first_release", first_release, sel_first),
        _point_row("after_revision", revision_cutoff, sel_revision),
    )
    return ThreePointComparison(
        period=period,
        before_cutoff=before_cutoff,
        first_release=first_release,
        first_value=first_value,
        first_vintage=first_vintage,
        revision_cutoff=revision_cutoff,
        revision_value=revision_value,
        revision_vintage=revision_vintage,
        delta=delta,
        verified=verified,
        rows=rows,
    )


# --- release-evidence rows (confirmed publications, DATE precision) ---------------


def release_evidence_rows(observations: list[dict]) -> list[dict]:
    """One row per CONFIRMED input row: the publication-date evidence.

    Keys EXACTLY pinned: ["period", "vintage", "confirmed_release",
    "value", "precision"] with precision = "date" (the storage
    convention: the provider calendar publishes DATES, stored at
    midnight UTC - never a time of day). A row is confirmed iff its
    release_time != retrieval_time as parsed UTC instants (the reused
    U10 confirmed_release_index; a duplicate identity resolves to its
    LATEST confirmed release, the U10 rule). value is full-precision via
    assembly._fmt_value (a missing value is named, never zero). Rows
    sort by (period, vintage) with a deterministic (release_time,
    retrieval_time) tie order - independent of input order. Proxy-only
    rows (release == retrieval) are archive-only and never appear here.
    Empty input -> []. Source dicts are only read, never mutated.
    """
    validate_vintages(observations)
    index = confirmed_release_index(observations)
    rows: list[dict] = []
    for o in sorted(
        observations,
        key=lambda o: (
            o["period"],
            o["vintage"],
            o["release_time"],
            o["retrieval_time"],
        ),
    ):
        key = _release_key(o)
        if key not in index:
            continue
        rows.append(
            {
                "period": o["period"],
                "vintage": o["vintage"],
                "confirmed_release": index[key].date().isoformat(),
                "value": _fmt_value(o["value"], o["missing_reason"]),
                "precision": _RELEASE_PRECISION,
            }
        )
    return rows
