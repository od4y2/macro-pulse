"""Pure historical-replay engine (unit U10, Historical Replay and Releases).

Consumes the RAW all-vintage observation dicts (the S03 ``ObservationOut``
wire shape, NOT the formatted provenance rows) and answers "which
observations were demonstrably available at a chosen cutoff" WITHOUT
implying unavailable history. Everything here is a deterministic function
of the served records - no I/O, no clock reads, no streamlit/plotly/numpy/
scipy/pandas imports - so the engine tests as data, like the rest of the
view layer (mirrors views.revisions, U09).

Governance carried into the replay:

- FOUR DISTINCT DATES stay separate, never conflated: the observation
  period (``period``), the publication / confirmed public release
  (``release_time`` ONLY when distinct from ingestion), the ingestion /
  retrieval stamp (``retrieval_time``) and the stored snapshot stamp
  (``vintage``). Selection is by CONFIRMED PUBLIC RELEASE, never by
  vintage or retrieval alone: a vintage stored EARLY but published LATE
  is never available before its publication date (look-ahead prevention);
- a stored row's release_time is a CONFIRMED PUBLIC RELEASE date ONLY
  when it is a genuine publication timestamp DISTINCT from ingestion
  (release_time != retrieval_time, both parsed ISO-8601 and compared as
  UTC instants). Equal -> an INGESTION PROXY (the verified real-data
  condition: all 8126 live rows) -> NO confirmed release -> the row is
  UNVERIFIABLE and EXCLUDED + REPORTED. This implements the data skill
  verbatim: never imply a historical release from ingestion alone. The
  conservative direction (equal -> excluded) can never create look-ahead.
  ``scheduled_release`` (a calendar expectation) is NEVER used; the
  authoritative release_calendar.actual_release is unpopulated and the
  query service exposes no release-calendar endpoint (pinned S03 api/
  0-diff). No date is manufactured: missing/non-parseable timestamps ->
  excluded;
- confirmed release datetimes are normalized to UTC; the historical
  cutoff is a UTC DATE (DAY precision, INCLUSIVE), SEPARATE from the
  freshness as-of date: a release is available at cutoff iff
  release.astimezone(UTC).date() <= cutoff. cutoff=None -> "latest" mode
  (no historical restriction). Naive ISO stamps are read as UTC (the
  service serves UTC - a documented convention, never a manufactured
  date);
- per period, among vintages with a confirmed release <= cutoff, the
  LATEST by confirmed release datetime wins, tie-break vintage ASC then
  retrieval_time ASC (max by the tuple - deterministic). The FULL
  selected observation dict travels untouched (units, dates, metadata,
  quality flags, missingness); source rows are only READ, never
  overwritten;
- without ANY confirmed release the honest state is UNAVAILABLE history
  (archive_state "unavailable") - the U06 no-eligible-base / U09
  no-multivintage pattern; a partially verified archive is "incomplete"
  with EVERY excluded period named in the exclusions report. Missing
  values are never zero-filled or interpolated; the UI disclosure prose
  lives in views.labels (frontend), never here.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import UTC, date, datetime

from macropulse.selection import (
    SelectionError,
    source_of,
    validate_series,
    validate_vintages,
)
from macropulse.views.assembly import MISSING, _fmt_value
from macropulse.views.naming import display_name
from macropulse.views.overview import HEADLINE_INDICATORS, source_label, source_url

# --- closed vocabularies (exact per evidence/U10/contract.md) --------------------

REPLAY_STATUSES = ("ok", "no_confirmed_release", "after_cutoff", "empty")
REPLAY_MODES = ("latest", "historical")
ARCHIVE_STATES = ("available", "incomplete", "unavailable")

REPLAY_CSV_HEADER = (
    "country_iso3",
    "indicator_id",
    "unit",
    "period",
    "replay_mode",
    "replay_cutoff",
    "selected_vintage",
    "selected_value",
    "confirmed_release",
    "retrieval_time",
    "status",
    "n_vintages",
    "n_confirmed",
    "n_available_at_cutoff",
    "source_system",
    "source_code",
    "evidence_label",
    "quality_grade",
    "missing_reason",
)

# Closed display text for an absent confirmed release. Never a date.
_UNAVAILABLE_RELEASE = "unavailable"
_NO_CONFIRMED_RELEASE_DISPLAY = "unavailable (no confirmed release date)"


# --- frozen structures (exact field names/order pinned by the contract) ---------


@dataclass(frozen=True)
class ReplaySelection:
    """One observation period's replay verdict; provenance untouched."""

    country_iso3: str
    indicator_id: str
    unit: str
    period: str  # ISO date string (the observation period)
    selected_vintage: str | None  # the selected stored snapshot; None unless ok
    selected_value: float | None  # None == missing/unselected, never imputed
    confirmed_release: str | None  # UTC ISO DATE of the selected publication
    retrieval_time: str  # the selected row's ingestion stamp; "" when unselected
    status: str  # one of REPLAY_STATUSES
    n_vintages: int  # served rows in the group (each one stored snapshot)
    n_confirmed: int  # vintages with a confirmed public release
    n_available_at_cutoff: int  # confirmed releases <= cutoff (all in latest)
    source_system: str
    source_code: str
    evidence_label: str
    quality_grade: str
    missing_reason: str | None
    selected_row: dict | None  # the FULL selected observation dict; None unless ok


@dataclass(frozen=True)
class ReplayResult:
    """The auditable replay of one all-vintage selection at one cutoff."""

    selections: tuple[ReplaySelection, ...]  # (period, country, indicator, unit) ASC
    selected_rows: tuple[dict, ...]  # ok selections' FULL rows, period ASC
    cutoff: date | None  # the UTC day cutoff; None == latest mode
    mode: str  # one of REPLAY_MODES
    n_rows: int
    n_groups: int
    n_ok: int
    n_excluded_no_release: int
    n_excluded_after_cutoff: int
    archive_state: str  # one of ARCHIVE_STATES
    confirmed_release_count: int
    exclusions: tuple[dict, ...]  # {period, reason, detail, n_vintages} per non-ok


# --- internal machinery ----------------------------------------------------------


def _group_key(o: dict) -> tuple[str, str, str, str]:
    """A replay compares ONLY identical economy/indicator/unit/period rows."""
    return (o["country_iso3"], o["indicator_id"], o["unit"], o["period"])


def _release_key(o: dict) -> tuple[str, str, str, str, str]:
    """One stored snapshot's identity: the group key plus its vintage."""
    return (
        o["country_iso3"],
        o["indicator_id"],
        o["unit"],
        o["period"],
        o["vintage"],
    )


def _utc(dt: datetime) -> datetime:
    """Aware UTC normalization (a naive stamp is read as UTC - documented)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _parse_utc(stamp: str) -> datetime | None:
    """ISO-8601 -> aware UTC datetime; None when missing/non-parseable.

    Nothing is guessed beyond the documented naive-as-UTC convention: a
    bad stamp stays absent so its row is excluded downstream, never
    dated by fabrication.
    """
    try:
        parsed = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None
    return _utc(parsed)


# --- the confirmed-public-release index (never implied from ingestion) -----------


def confirmed_release_index(
    observations: list[dict],
) -> dict[tuple[str, str, str, str, str], datetime]:
    """Per stored snapshot: its CONFIRMED public release, or absent.

    Key = (country_iso3, indicator_id, unit, period, vintage); value =
    the aware UTC datetime of release_time ONLY when BOTH timestamps
    parse and release_time != retrieval_time as UTC instants. Equal
    instants (even written with different offsets) are an INGESTION
    PROXY - the verified real-data condition - never a publication date
    ("never imply a historical release from ingestion alone"). Missing
    or non-parseable stamps -> absent (excluded downstream, never
    fabricated). scheduled_release is never consulted. On a duplicate
    identity key the LATEST confirmed release wins: deterministic
    regardless of input order, and the conservative direction for
    availability (a later publication never becomes available early).
    """
    index: dict[tuple[str, str, str, str, str], datetime] = {}
    origins = {}
    for o in observations:
        release = _parse_utc(o["release_time"])
        retrieval = _parse_utc(o["retrieval_time"])
        if release is None or retrieval is None or release == retrieval:
            continue
        key = _release_key(o)
        if origins.setdefault(key, source_of(o)) != source_of(o):
            raise SelectionError(
                "Multiple sources for one snapshot. Select a source before replay."
            )
        if key not in index or release > index[key]:
            index[key] = release
    return index


# --- the replay builder (closed status precedence; publication-ordered) ----------


def _selection(
    country: str,
    indicator: str,
    unit: str,
    period: str,
    members: list[dict],
    cutoff: date | None,
    confirmed_releases: dict,
) -> ReplaySelection:
    """One group's verdict: the latest confirmed public release <= cutoff."""
    confirmed: list[tuple[dict, datetime]] = []
    for o in members:
        dt = confirmed_releases.get((source_of(o), _release_key(o)))
        if dt is not None:
            confirmed.append((o, dt))
    available = [
        (o, dt) for o, dt in confirmed if cutoff is None or _utc(dt).date() <= cutoff
    ]
    n_confirmed = len(confirmed)
    n_available = len(available)

    selected_row: dict | None = None
    release_dt: datetime | None = None
    if not members:
        status = "empty"
    elif n_confirmed == 0:
        status = "no_confirmed_release"
    elif n_available == 0:
        status = "after_cutoff"
    else:
        status = "ok"
        # LATEST by (confirmed release, vintage, retrieval_time): publication
        # first - an early vintage published late never wins before its date.
        selected_row, release_dt = max(
            available,
            key=lambda pair: (
                _utc(pair[1]),
                pair[0]["vintage"],
                pair[0]["retrieval_time"],
            ),
        )

    if selected_row is not None:
        provenance = selected_row
    elif members:
        # No selected release: name the latest STORED snapshot's provenance
        # (the stored-but-unverifiable rows) - never a selected-release claim.
        provenance = max(
            members,
            key=lambda o: (o["vintage"], o["release_time"], o["retrieval_time"]),
        )
    else:
        provenance = None
    return ReplaySelection(
        country_iso3=country,
        indicator_id=indicator,
        unit=unit,
        period=period,
        selected_vintage=(
            selected_row["vintage"] if selected_row is not None else None
        ),
        selected_value=selected_row["value"] if selected_row is not None else None,
        confirmed_release=(
            _utc(release_dt).date().isoformat() if release_dt is not None else None
        ),
        retrieval_time=(
            selected_row["retrieval_time"] if selected_row is not None else ""
        ),
        status=status,
        n_vintages=len(members),
        n_confirmed=n_confirmed,
        n_available_at_cutoff=n_available,
        source_system=provenance["source"]["system"] if provenance is not None else "",
        source_code=provenance["source"]["code"] if provenance is not None else "",
        evidence_label=provenance["evidence_label"] if provenance is not None else "",
        quality_grade=provenance["quality_grade"] if provenance is not None else "",
        missing_reason=provenance["missing_reason"] if provenance is not None else None,
        selected_row=selected_row,
    )


def _exclusion_detail(s: ReplaySelection, cutoff: date | None) -> str:
    """Closed, factual exclusion prose (the frontend captions decorate it)."""
    if s.status == "no_confirmed_release":
        return (
            f"{s.n_vintages} stored vintage(s), none with a confirmed public "
            "release date (release_time must be a publication timestamp "
            "distinct from retrieval_time); unverifiable - excluded"
        )
    if s.status == "after_cutoff":
        # after_cutoff only arises under a historical cutoff (latest mode
        # admits every confirmed release), so the cutoff is always a date.
        return (
            f"all {s.n_confirmed} confirmed public release(s) fall after the "
            f"UTC day cutoff {cutoff.isoformat()}; not yet public at the "
            "cutoff - excluded"
        )
    if s.status == "empty":
        return "no stored vintage for this period"
    raise ValueError(f"unknown replay status {s.status!r}")


def replay_at_cutoff(
    observations: list[dict],
    cutoff: date | None,
    confirmed_releases: dict | None = None,
) -> ReplayResult:
    """Replay the all-vintage rows at a UTC DAY cutoff (inclusive).

    Group by (country_iso3, indicator_id, unit, period); per group
    n_confirmed counts the vintages with a confirmed public release
    (``confirmed_releases`` None -> confirmed_release_index(observations),
    built client-side from the rows in hand - zero extra API requests).
    Available = confirmed releases whose UTC DATE <= cutoff (day-precision
    INCLUSIVE; cutoff None -> "latest" mode, every confirmed release
    available). Status precedence (closed): no stored row -> "empty";
    no confirmed release -> "no_confirmed_release" (excluded); confirmed
    but none <= cutoff -> "after_cutoff" (excluded); else "ok" with the
    LATEST by (confirmed_release, vintage, retrieval_time) and
    selected_row = that FULL observation dict (identity preserved).

    selections sort by (period, country_iso3, indicator_id, unit);
    selected_rows are the ok selections' rows, period ASC. archive_state:
    "unavailable" when confirmed_release_count == 0 (the honest real-data
    state), "available" when every group is ok, else "incomplete".
    exclusions name EVERY non-ok group {period, reason, detail,
    n_vintages}. Source dicts are only read, never mutated; missing
    values are never zero-filled or interpolated.
    """
    # The external five-field index predates source roles. For native
    # records, retain source through eligibility and validate only public rows.
    by_source = {}
    for row in observations:
        by_source.setdefault(source_of(row), []).append(row)
    if confirmed_releases is not None and len(by_source) > 1:
        validate_series(observations)
    index = {}
    for source, rows in by_source.items():
        times = (
            confirmed_release_index(rows)
            if confirmed_releases is None
            else confirmed_releases
        )
        index.update({(source, k): v for k, v in times.items()})
    validate_vintages(
        row
        for row in observations
        if (stamp := index.get((source_of(row), _release_key(row)))) is not None
        and (cutoff is None or _utc(stamp).date() <= cutoff)
    )
    groups: dict[tuple[str, str, str, str], list[dict]] = {}
    for o in observations:
        groups.setdefault(_group_key(o), []).append(o)

    selections = [
        _selection(country, indicator, unit, period, members, cutoff, index)
        for (country, indicator, unit, period), members in groups.items()
    ]
    selections.sort(key=lambda s: (s.period, s.country_iso3, s.indicator_id, s.unit))

    n_ok = sum(1 for s in selections if s.status == "ok")
    confirmed_count = sum(s.n_confirmed for s in selections)
    if confirmed_count == 0:
        archive_state = "unavailable"
    elif n_ok == len(selections):
        archive_state = "available"
    else:
        archive_state = "incomplete"
    return ReplayResult(
        selections=tuple(selections),
        selected_rows=tuple(s.selected_row for s in selections if s.status == "ok"),
        cutoff=cutoff,
        mode="historical" if cutoff is not None else "latest",
        n_rows=len(observations),
        n_groups=len(groups),
        n_ok=n_ok,
        n_excluded_no_release=sum(
            1 for s in selections if s.status == "no_confirmed_release"
        ),
        n_excluded_after_cutoff=sum(
            1 for s in selections if s.status == "after_cutoff"
        ),
        archive_state=archive_state,
        confirmed_release_count=confirmed_count,
        exclusions=tuple(
            {
                "period": s.period,
                "reason": s.status,
                "detail": _exclusion_detail(s, cutoff),
                "n_vintages": s.n_vintages,
            }
            for s in selections
            if s.status != "ok"
        ),
    )


# --- display shaping (reuse the overview conventions; unavailable named) ---------


def replay_history_rows(result: ReplayResult) -> list[dict]:
    """One history row per selection, in selection order; keys EXACTLY pinned.

    selected_value is full-precision via assembly._fmt_value (a missing
    value is named "missing (<reason>)", never blank or zero); an absent
    selected_vintage names MISSING (the U09 convention); confirmed_release
    is the selected publication's UTC ISO DATE or "unavailable" - never a
    fabricated date. source / source_url reuse overview.source_label /
    source_url over the selection's carried provenance (for an excluded
    group that is the latest STORED snapshot's source - named, never
    invented; an empty selection names source_label's own unknown text).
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
                "confirmed_release": (
                    s.confirmed_release
                    if s.confirmed_release is not None
                    else _UNAVAILABLE_RELEASE
                ),
                "status": s.status,
                "n_confirmed": s.n_confirmed,
                "n_available_at_cutoff": s.n_available_at_cutoff,
                "source": source_label(source),
                "source_url": source_url(source) or "",
            }
        )
    return rows


def replay_exclusions_rows(result: ReplayResult) -> list[dict]:
    """The exclusions report: one row per non-ok group, keys EXACTLY pinned.

    Every excluded period is NAMED with its reason, the factual detail
    and its stored-vintage count - an incomplete archive is never
    silently truncated.
    """
    return [
        {
            "period": e["period"],
            "reason": e["reason"],
            "detail": e["detail"],
            "n_vintages": e["n_vintages"],
        }
        for e in result.exclusions
    ]


# --- auditable export (one row PER GROUP; replay context travels) ----------------


def replay_export_csv(result: ReplayResult) -> str:
    """Full replay audit CSV: ONE data row PER GROUP, in selection order.

    Exact pinned REPLAY_CSV_HEADER (19 cols); csv writer defaults
    (\\r\\n terminator, QUOTE_MINIMAL). replay_mode / replay_cutoff carry
    the export context (cutoff None -> "latest"); selected_value is
    full-precision repr (None -> "", never zero-filled); confirmed_release
    is the UTC ISO date or ""; an unselected vintage / retrieval exports
    ""; missing_reason None -> ""; evidence_label travels VERBATIM (a
    synthetic row is never laundered to "real").
    """
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(REPLAY_CSV_HEADER)
    cutoff_cell = result.cutoff.isoformat() if result.cutoff is not None else "latest"
    for s in result.selections:
        writer.writerow(
            [
                s.country_iso3,
                s.indicator_id,
                s.unit,
                s.period,
                result.mode,
                cutoff_cell,
                s.selected_vintage if s.selected_vintage is not None else "",
                repr(s.selected_value) if s.selected_value is not None else "",
                s.confirmed_release if s.confirmed_release is not None else "",
                s.retrieval_time,
                s.status,
                s.n_vintages,
                s.n_confirmed,
                s.n_available_at_cutoff,
                s.source_system,
                s.source_code,
                s.evidence_label,
                s.quality_grade,
                s.missing_reason or "",
            ]
        )
    return buf.getvalue()


# --- Overview latest-releases panel (stored snapshot != public availability) -----


def latest_releases_rows(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    confirmed_releases: dict | None = None,
) -> list[dict]:
    """Overview "Latest releases" panel data, per headline indicator PRESENT.

    Keys EXACTLY pinned: ["indicator_id", "title", "latest_stored_vintage",
    "latest_stored_period", "latest_confirmed_release", "public_availability",
    "source", "source_url"]. HEADLINE_INDICATORS order (reused, never
    re-derived); title via naming.display_name. The latest STORED snapshot
    (max vintage, then max period within it - a served NULL row is stored
    coverage too) is DISTINCT from public availability:
    latest_confirmed_release is the max CONFIRMED public release ISO date
    for the indicator, or "unavailable (no confirmed release date)";
    public_availability is "confirmed" only when a confirmed release
    exists, else "unavailable" (the verified real-data state - never a
    fabricated date). source / source_url name the latest stored
    snapshot's served source (overview conventions; an unknown system
    gets no URL). Non-headline rows are ignored; an absent headline
    indicator gets no row (never a fabricated series). Empty input -> [].
    """
    if confirmed_releases is None:
        confirmed_releases = confirmed_release_index(observations)
    by_indicator: dict[str, list[dict]] = {}
    for o in observations:
        by_indicator.setdefault(o["indicator_id"], []).append(o)

    rows: list[dict] = []
    for indicator_id in HEADLINE_INDICATORS:
        members = by_indicator.get(indicator_id)
        if not members:
            continue
        meta = indicator_by_id.get(indicator_id)
        latest_stored = max(members, key=lambda o: (o["vintage"], o["period"]))
        releases = [
            _utc(confirmed_releases[_release_key(o)])
            for o in members
            if _release_key(o) in confirmed_releases
        ]
        source = latest_stored["source"]
        rows.append(
            {
                "indicator_id": indicator_id,
                "title": display_name(
                    indicator_id, meta["name"] if meta else indicator_id
                ),
                "latest_stored_vintage": latest_stored["vintage"],
                "latest_stored_period": latest_stored["period"],
                "latest_confirmed_release": (
                    max(releases).date().isoformat()
                    if releases
                    else _NO_CONFIRMED_RELEASE_DISPLAY
                ),
                "public_availability": "confirmed" if releases else "unavailable",
                "source": source_label(source),
                "source_url": source_url(source) or "",
            }
        )
    return rows
