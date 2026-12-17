"""Releases and Economic Timeline, registered through the shared boundary (U16.7).

Pure module: NO streamlit / plotly / DB / session import at import (pinned by a
fresh-subprocess test), mirroring ``features.research_cases`` and
``features.country_profile``. This boundary adds NO new data logic and never
reimplements a statistic: every value, revision delta, confirmed-release index
and three-cutoff comparison is shaped by REUSING the pinned pure engines
UNCHANGED (``views.replay`` / ``views.revisions`` / ``views.vintage_archive`` /
``views.overview`` / ``views.naming`` / ``views.annotations`` and the sourced
``case_study.macro_episodes`` registry) and enveloped in the shared
``FeatureResult``.

The dashboard fetches the ALL-vintage served rows ONCE (the Provenance shared
fetch, ``vintage_mode="all"``) and passes the flat list to the builders, which
filter internally - ZERO extra provider requests.

Governance carried into every timeline:

- FOUR DISTINCT DATES stay separate, never conflated: the observation period
  (``period``), the confirmed public release (``release_time`` ONLY when
  distinct from ingestion), the stored snapshot stamp (``vintage``) and the
  ingestion / retrieval stamp (``retrieval_time``). Ordering uses the confirmed
  publication when present, else the stored vintage; retrieval NEVER promotes
  an event to a publication. A stored update is labeled "stored update", never
  a publication.
- a confirmed publication exists ONLY when ``release_time != retrieval_time``
  as parsed UTC instants (the reused U10 ``confirmed_release_index``); equal
  stamps are an INGESTION PROXY -> ``missing_confirmation`` and a stored update,
  never a publication. Confirmed releases are DATE precision (midnight UTC);
  cutoffs are UTC days, INCLUSIVE.
- display-level dedup of repeated ingestion reuses ``replay._release_key``
  identity with latest-wins; the engines then see clean snapshots. Missing
  values are named, never zero-filled or interpolated; nothing is forward-filled
  or backfilled. ``evidence_label`` travels VERBATIM (a synthetic row is never
  laundered to "real").
- NO look-ahead: the three-cutoff replay gates the headline at the selected
  inclusive UTC day exactly like ``research_cases.build_vintage_result`` (the
  cutoff gate); a revision delta requires BOTH releases public. Retrieval-proxy
  series are archive-only (``archive_state`` unavailable) and never enter replay.
- contextual events come from the sourced ``MACRO_EPISODES`` registry only, are
  non-causal (``assert_no_causal_wording``) and mark a documented calendar
  window - never an observation, publication, vintage or retrieval date.
- ``text_summary`` embeds NO standalone ``SUMMARY_PREAMBLE`` (the Provenance /
  Overview tabs keep their ONE caption each - the count-of-4 invariant).

The PURE as-of alignment policy (``align_publication_to_session``) is
market-specific and ISOLATED from the annual macro date logic above: separate
functions, never mixed into ``build_timeline``. It models the session timezone
(UTC), the exchange calendar (a date with no served session is non-trading,
named never imputed) and publication availability (an after-close publication
cannot join an earlier close; it joins the NEXT session). Unknown cutoff
precision is rejected. It is tested with the EXISTING fictional TSTX
two-session fixture - no network, no real symbol.

The real ``macro_release`` event kind is registered by
``build_default_timeline_registry``; a test-only SECOND kind (``market_session``,
the fictional TSTX instrument) registers through ``register()`` alone and reuses
the same envelope - no edit to the catalog, the scope, the navigation core or
the schema. The real macro kind stays byte-unchanged.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time

from macropulse.case_study.macro_episodes import MACRO_EPISODES, MacroEpisode
from macropulse.catalog import CATALOG
from macropulse.features.result import FeatureResult
from macropulse.scope import COUNTRIES
from macropulse.views import labels, replay, revisions, vintage_archive
from macropulse.views.annotations import assert_no_causal_wording, episodes_in_range
from macropulse.views.naming import display_name
from macropulse.views.overview import source_label, source_url
from macropulse.views.replay import _release_key

# --- closed vocabularies (exact per evidence/U16.7/contract.md) ------------------

KNOWN_TIMELINE_CAPABILITIES = frozenset(
    {
        "chronological_list",
        "latest_updates",
        "three_cutoff_replay",
        "evidence_link",
        "as_of_alignment",
        "filter_reset",
    }
)

# The four event types a timeline entry may carry (closed vocabulary).
TIMELINE_EVENT_TYPES = (
    "confirmed_release",
    "revision",
    "stored_update",
    "contextual_event",
)

TIMELINE_FEATURE_ID = "releases_timeline"
LATEST_UPDATES_FEATURE_ID = "latest_updates"
REPLAY_TIMELINE_FEATURE_ID = "replay_timeline"

# The as-of alignment policy accepts only these cutoff precisions; anything
# else is REJECTED (status "unknown_precision"), never guessed.
KNOWN_CUTOFF_PRECISIONS = frozenset({"date", "instant"})

AS_OF_STATUSES = (
    "ok",
    "after_close",
    "unknown_precision",
    "non_trading",
    "unavailable",
)

# The fictional TSTX exchange closes at 16:00 UTC (the pinned fixture convention
# CLOSE_HOUR_UTC in tests/test_u16_3_market_adapter.py). A session's release_time
# is the close-RELEASE stamp, published AFTER that exchange close - it is never
# the close itself. A future real-market kind supplies its own exchange close
# (an explicit per-session "close_time" instant overrides the convention).
MARKET_SESSION_CLOSE_HOUR_UTC = 16

# Human labels distinguishing the four date kinds (never conflated). Each names
# the event's anchor date kind and keeps the other three explicitly separate.
_MEANING_PUBLICATION = (
    "confirmed publication (UTC ISO date): the public release date; observation "
    "period, stored vintage and retrieval time are distinct, never conflated"
)
_MEANING_REVISION = (
    "revision at the latest stored vintage: ordered by confirmed publication "
    "when present, else stored vintage; delta is the exact latest-minus-first "
    "stored difference"
)
_MEANING_STORED = (
    "stored update (stored vintage date, UTC): ingestion only, NEVER a confirmed "
    "publication; retrieval time is a separate stamp"
)
_MEANING_CONTEXTUAL = (
    "documented event window (contextual band): a cited calendar window, not an "
    "observation period, publication, stored vintage or retrieval date"
)

# Closed display text for an absent confirmed release (never a fabricated date).
_NO_CONFIRMED_RELEASE_DISPLAY = "unavailable (no confirmed release date)"


# --- frozen structures (exact field names/order pinned by the contract) ---------


@dataclass(frozen=True)
class TimelineEvent:
    """One chronological timeline entry; provenance and the four dates untouched.

    ``confirmed_publication`` is the UTC ISO DATE of the confirmed public
    release (None for an ingestion proxy / missing confirmation). ``value`` is
    the RAW exact served value (None kept, never zero-filled); ``delta`` is the
    pinned revision engine's exact difference (None when unavailable, never
    zero). ``evidence_label`` travels VERBATIM. ``date_meaning`` names which of
    the four date kinds anchors the entry; the other three stay distinct fields.
    """

    event_id: str
    event_type: str  # one of TIMELINE_EVENT_TYPES
    economy: str
    indicator_id: str
    indicator_title: str
    observation_period: str
    confirmed_publication: str | None  # UTC ISO DATE; None when proxy/missing
    stored_vintage: str  # ISO date (the stored snapshot stamp)
    retrieval_time: str | None  # ISO ingestion stamp; never a publication
    source_system: str
    source_code: str
    source_url: str | None
    evidence_path: str  # link to a SPECIFIC evidence view
    value: float | None  # RAW exact
    delta: float | None  # exact, consistent unit/precision; None when unavailable
    unit: str
    precision: str = "date"
    timezone: str = "UTC"
    date_meaning: str = ""
    uncertain_order: bool = False  # from revisions.timestamp_conflict
    missing_confirmation: bool = False  # proxy / None confirmed
    evidence_label: str = ""  # verbatim, never laundered


@dataclass(frozen=True)
class AsOfAlignment:
    """One market-specific as-of alignment verdict (ISOLATED from macro logic).

    ``session_close`` / ``publication`` are UTC ISO instants ("" / None when
    absent). ``available`` is True only when the publication is known at or
    before the session close (status "ok"); an after-close publication joins the
    NEXT session, a non-trading date is named (never imputed) and an unknown
    cutoff precision is rejected.
    """

    cutoff: str
    cutoff_precision: str
    session_id: str
    session_close: str  # UTC ISO instant; "" when no session
    publication: str | None  # UTC ISO instant; None when absent
    available: bool
    status: str  # one of AS_OF_STATUSES
    reason: str


# --- catalog / scope anchors (single source of truth, never re-typed) -----------

_CATALOG_BY_ID = {ind.indicator_id: ind for ind in CATALOG}
_COUNTRY_BY_ISO3 = {c.iso3: c for c in COUNTRIES}


def _catalog_source(indicator_id: str) -> dict:
    entry = _CATALOG_BY_ID.get(indicator_id)
    if entry is None:
        return {"system": "", "code": ""}
    return {"system": entry.primary_source.system, "code": entry.primary_source.code}


def _indicator_title(
    indicator_id: str, indicator_by_id: dict[str, dict], catalog: dict | None = None
) -> str:
    meta = indicator_by_id.get(indicator_id) or {}
    entry = (catalog if catalog is not None else _CATALOG_BY_ID).get(indicator_id)
    full = meta.get("name") or (entry.name if entry is not None else indicator_id)
    return display_name(indicator_id, full)


def _group_key(o: dict) -> tuple[str, str, str, str]:
    """A timeline groups ONLY identical economy/indicator/unit/period rows."""
    return (o["country_iso3"], o["indicator_id"], o["unit"], o["period"])


def _parse_date(value: date | str | None) -> date | None:
    """Normalize a date / ISO date (or instant) to a ``date``; None if absent/bad."""
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value)
    try:
        return date.fromisoformat(text)
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


def _dedup_rows(rows: list[dict]) -> list[dict]:
    """Display-level dedup of repeated ingestion: ``_release_key`` identity,
    latest-wins by (release_time, retrieval_time) with deterministic tie-breaks.

    The engines are then fed clean snapshots so a repeated ingestion never
    inflates a vintage count or fabricates a revision. Order-independent.
    """
    by_key: dict[tuple, dict] = {}
    for o in rows:
        key = _release_key(o)
        cur = by_key.get(key)
        rank = (
            o["release_time"],
            o["retrieval_time"],
            repr(o["value"]),
            o["evidence_label"],
        )
        if cur is None or rank > (
            cur["release_time"],
            cur["retrieval_time"],
            repr(cur["value"]),
            cur["evidence_label"],
        ):
            by_key[key] = o
    return [by_key[k] for k in sorted(by_key)]


def _provenance(rows_by_indicator: dict[str, list[dict]]) -> list[dict]:
    """Per-indicator source projection (mirrors research_cases._provenance)."""
    out: list[dict] = []
    for indicator_id, rows in rows_by_indicator.items():
        src = rows[0]["source"] if rows else _catalog_source(indicator_id)
        out.append(
            {
                "indicator_id": indicator_id,
                "source": source_label(src),
                "source_url": source_url(src) or "",
                "n_rows": len(rows),
                "max_vintage": max((o["vintage"] for o in rows), default=None),
            }
        )
    return out


def _sort_date(event: TimelineEvent) -> str:
    """The ordering date: confirmed publication when present, else stored vintage.

    Retrieval NEVER promotes an event to a publication; the observation period
    is carried separately and never used to order a publication.
    """
    return event.confirmed_publication or event.stored_vintage


# --- event shaping (projections of the pinned engines, never a second truth) ----


def _confirmed_event(
    o: dict, release_dt: datetime, title: str, uncertain: bool
) -> TimelineEvent:
    return TimelineEvent(
        event_id=(
            f"confirmed_release:{o['country_iso3']}:{o['indicator_id']}:"
            f"{o['unit']}:{o['period']}:{o['vintage']}"
        ),
        event_type="confirmed_release",
        economy=o["country_iso3"],
        indicator_id=o["indicator_id"],
        indicator_title=title,
        observation_period=o["period"],
        confirmed_publication=release_dt.date().isoformat(),
        stored_vintage=o["vintage"],
        retrieval_time=o.get("retrieval_time") or None,
        source_system=o["source"]["system"],
        source_code=o["source"]["code"],
        source_url=source_url(o["source"]),
        evidence_path=f"Provenance → Release evidence ({o['period']}, {o['vintage']})",
        value=o["value"],
        delta=None,
        unit=o["unit"],
        precision="date",
        timezone="UTC",
        date_meaning=_MEANING_PUBLICATION,
        uncertain_order=uncertain,
        missing_confirmation=False,
        evidence_label=o["evidence_label"],
    )


def _stored_event(o: dict, title: str, uncertain: bool) -> TimelineEvent:
    return TimelineEvent(
        event_id=(
            f"stored_update:{o['country_iso3']}:{o['indicator_id']}:"
            f"{o['unit']}:{o['period']}:{o['vintage']}"
        ),
        event_type="stored_update",
        economy=o["country_iso3"],
        indicator_id=o["indicator_id"],
        indicator_title=title,
        observation_period=o["period"],
        confirmed_publication=None,
        stored_vintage=o["vintage"],
        retrieval_time=o.get("retrieval_time") or None,
        source_system=o["source"]["system"],
        source_code=o["source"]["code"],
        source_url=source_url(o["source"]),
        evidence_path=f"Provenance → Vintage archive ({o['period']}, {o['vintage']})",
        value=o["value"],
        delta=None,
        unit=o["unit"],
        precision="date",
        timezone="UTC",
        date_meaning=_MEANING_STORED,
        uncertain_order=uncertain,
        missing_confirmation=True,
        evidence_label=o["evidence_label"],
    )


def _revision_event(
    chain: revisions.RevisionChain, index: dict, title: str
) -> TimelineEvent:
    latest = chain.latest_stored
    key = (
        chain.country_iso3,
        chain.indicator_id,
        chain.unit,
        chain.period,
        latest.vintage,
    )
    release_dt = index.get(key)
    confirmed = release_dt.date().isoformat() if release_dt is not None else None
    src = {"system": latest.source_system, "code": latest.source_code}
    return TimelineEvent(
        event_id=(
            f"revision:{chain.country_iso3}:{chain.indicator_id}:"
            f"{chain.unit}:{chain.period}"
        ),
        event_type="revision",
        economy=chain.country_iso3,
        indicator_id=chain.indicator_id,
        indicator_title=title,
        observation_period=chain.period,
        confirmed_publication=confirmed,
        stored_vintage=latest.vintage,
        retrieval_time=latest.retrieval_time or None,
        source_system=latest.source_system,
        source_code=latest.source_code,
        source_url=source_url(src),
        evidence_path=(
            f"Provenance → Revision explorer ({chain.country_iso3}/"
            f"{chain.indicator_id}, {chain.period})"
        ),
        value=latest.value,
        delta=chain.delta,
        unit=chain.unit,
        precision="date",
        timezone="UTC",
        date_meaning=_MEANING_REVISION,
        uncertain_order=chain.timestamp_conflict,
        missing_confirmation=confirmed is None,
        evidence_label=latest.evidence_label,
    )


def _contextual_event(episode: MacroEpisode) -> TimelineEvent:
    display = (
        f"{episode.title}, {episode.start.isoformat()} to {episode.end.isoformat()}. "
        f"Source: {episode.source_name} — {episode.source_title} "
        f"({episode.source_url}), published {episode.published.isoformat()}. "
        "The band marks the documented calendar window; values are drawn as observed."
    )
    assert_no_causal_wording(display)
    return TimelineEvent(
        event_id=f"contextual:{episode.episode_id}",
        event_type="contextual_event",
        economy="",
        indicator_id="",
        indicator_title=episode.title,
        observation_period="",
        confirmed_publication=None,
        stored_vintage=episode.start.isoformat(),
        retrieval_time=None,
        source_system=episode.source_name,
        source_code="",
        source_url=episode.source_url,
        evidence_path=(
            f"Contextual band → {episode.source_name}: {episode.source_title} "
            f"({episode.source_url})"
        ),
        value=None,
        delta=None,
        unit="",
        precision="date",
        timezone="UTC",
        date_meaning=_MEANING_CONTEXTUAL,
        uncertain_order=False,
        missing_confirmation=False,
        evidence_label=episode.evidence_label,
    )


# --- public builders -------------------------------------------------------------


def build_timeline(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict | None = None,
    *,
    economy: str | None = None,
    indicator_id: str | None = None,
    date_from: date | str | None = None,
    date_to: date | str | None = None,
    event_types: Iterable[str] | None = None,
    confirmed_releases: dict | None = None,
) -> FeatureResult:
    """The chronological, filterable economic timeline (Provenance drill-down).

    Merges confirmed releases + revisions + stored updates over the ALL-vintage
    rows, reusing the pinned engines UNCHANGED: ``confirmed_release_index``
    (confirmed ONLY when release_time != retrieval_time), ``build_revision_chains``
    (the exact latest-minus-first delta) and ``_release_key`` display dedup.
    Filterable by economy / indicator / date window / event_type; contextual
    bands come from the sourced ``MACRO_EPISODES`` only (non-causal). Ordering
    uses confirmed publication when present, else stored vintage; retrieval
    never promotes an event to a publication. ``values`` are the event rows
    (every contract field); ``warnings`` name proxy / unavailable / conflict /
    missing; ``exclusions`` name filtered-out / unsupported; ``parameters``
    carry the canonical filter request. No look-ahead; missing never zero-filled.
    """
    catalog = catalog_by_id if catalog_by_id is not None else _CATALOG_BY_ID
    warnings: list[str] = []
    exclusions: list[str] = []

    date_from_d = _parse_date(date_from)
    date_to_d = _parse_date(date_to)
    if date_from is not None and date_from_d is None:
        warnings.append(
            f"date_from {date_from!r} is not an ISO date; the lower bound is ignored."
        )
    if date_to is not None and date_to_d is None:
        warnings.append(
            f"date_to {date_to!r} is not an ISO date; the upper bound is ignored."
        )
    if date_from_d is not None and date_to_d is not None and date_from_d > date_to_d:
        warnings.append(
            f"date_from {date_from_d.isoformat()} is after date_to "
            f"{date_to_d.isoformat()}; the window is empty, no events are shown."
        )

    requested_types = tuple(event_types) if event_types is not None else None
    type_set = frozenset(requested_types) if requested_types is not None else None
    if requested_types is not None:
        for t in requested_types:
            if t not in TIMELINE_EVENT_TYPES:
                exclusions.append(
                    f"event_type {t!r}: unsupported (closed vocabulary "
                    f"{list(TIMELINE_EVENT_TYPES)})."
                )

    # --- economy / indicator filter (filtered-out groups are named) -----------
    kept_rows = [
        o
        for o in observations
        if (economy is None or o["country_iso3"] == economy)
        and (indicator_id is None or o["indicator_id"] == indicator_id)
    ]
    kept_pairs = {(o["country_iso3"], o["indicator_id"]) for o in kept_rows}
    all_pairs = {(o["country_iso3"], o["indicator_id"]) for o in observations}
    for pair in sorted(all_pairs - kept_pairs):
        exclusions.append(
            f"{pair[0]}/{pair[1]}: filtered out by the economy/indicator filter request."
        )

    deduped = _dedup_rows(kept_rows)
    index = (
        confirmed_releases
        if confirmed_releases is not None
        else replay.confirmed_release_index(deduped)
    )
    chains = revisions.build_revision_chains(deduped)
    chain_by_group = {
        (c.country_iso3, c.indicator_id, c.unit, c.period): c for c in chains
    }

    # --- merge confirmed releases + stored updates (one per clean snapshot) ---
    data_events: list[TimelineEvent] = []
    for o in deduped:
        title = _indicator_title(o["indicator_id"], indicator_by_id, catalog)
        chain = chain_by_group.get(_group_key(o))
        uncertain = chain.timestamp_conflict if chain is not None else False
        release_dt = index.get(_release_key(o))
        if release_dt is not None:
            data_events.append(_confirmed_event(o, release_dt, title, uncertain))
        else:
            data_events.append(_stored_event(o, title, uncertain))

    # --- revisions (one per multi-vintage chain; the engine's exact delta) ----
    for chain in chains:
        if chain.n_vintages >= 2 and chain.latest_stored is not None:
            title = _indicator_title(chain.indicator_id, indicator_by_id, catalog)
            data_events.append(_revision_event(chain, index, title))

    # --- UTC-day INCLUSIVE date window on the ordering date -------------------
    from_iso = date_from_d.isoformat() if date_from_d is not None else None
    to_iso = date_to_d.isoformat() if date_to_d is not None else None
    dated_events: list[TimelineEvent] = []
    n_date_removed = 0
    for e in data_events:
        sd = _sort_date(e)
        if (from_iso is not None and sd < from_iso) or (
            to_iso is not None and sd > to_iso
        ):
            n_date_removed += 1
            continue
        dated_events.append(e)
    if n_date_removed:
        exclusions.append(
            f"date window [{from_iso or 'open'}, {to_iso or 'open'}]: "
            f"{n_date_removed} event(s) outside the window are not shown."
        )

    # --- contextual bands (sourced MACRO_EPISODES only, non-causal) -----------
    contextual: list[TimelineEvent] = []
    sort_dates = [_sort_date(e) for e in dated_events]
    span_first = date_from_d or (
        date.fromisoformat(min(sort_dates)) if sort_dates else None
    )
    span_last = date_to_d or (
        date.fromisoformat(max(sort_dates)) if sort_dates else None
    )
    types_allow_context = type_set is None or "contextual_event" in type_set
    if (
        indicator_id is None
        and types_allow_context
        and span_first is not None
        and span_last is not None
        and span_first <= span_last
    ):
        for ep in episodes_in_range(MACRO_EPISODES, span_first, span_last):
            if (
                economy is not None
                and ep.applies_to is not None
                and economy not in ep.applies_to
            ):
                continue
            contextual.append(_contextual_event(ep))

    events = dated_events + contextual
    if type_set is not None:
        events = [e for e in events if e.event_type in type_set]
    events.sort(
        key=lambda e: (
            _sort_date(e),
            e.economy,
            e.indicator_id,
            e.observation_period,
            e.stored_vintage,
            e.event_type,
            e.event_id,
        )
    )

    # --- warnings name proxy / unavailable / conflict / missing ---------------
    groups: dict[tuple, list[dict]] = {}
    for o in deduped:
        groups.setdefault(_group_key(o), []).append(o)
    for gkey, members in groups.items():
        if not any(_release_key(o) in index for o in members):
            country, ind, _unit, period = gkey
            warnings.append(
                f"{country}/{ind} {period}: no confirmed public release "
                "(release_time equals retrieval_time - ingestion proxy); stored "
                "update only, never a publication."
            )
        latest = max(
            members,
            key=lambda o: (o["vintage"], o["release_time"], o["retrieval_time"]),
        )
        if latest["value"] is None:
            warnings.append(
                f"{latest['country_iso3']}/{latest['indicator_id']} {latest['period']}: "
                f"latest stored value is missing ({latest.get('missing_reason') or 'no reason recorded'}); "
                "named, never zero-filled."
            )
    if any(c.timestamp_conflict for c in chains):
        warnings.append(labels.CONFLICTING_TIMESTAMP_NOTE)
    if any(c.status == "single_vintage" for c in chains):
        warnings.append(labels.SINGLE_VINTAGE_NOTE)
    for c in chains:
        if c.status == "no_comparable":
            warnings.append(
                f"{c.country_iso3}/{c.indicator_id} {c.period}: revision not "
                "comparable (missing endpoint); delta unavailable, never zero."
            )
    warnings = list(dict.fromkeys(warnings))

    counts = {
        t: sum(1 for e in events if e.event_type == t) for t in TIMELINE_EVENT_TYPES
    }
    rows_by_indicator: dict[str, list[dict]] = {}
    for o in kept_rows:
        rows_by_indicator.setdefault(o["indicator_id"], []).append(o)

    selection_text = (
        f"{economy or 'all economies'} / {indicator_id or 'all indicators'}"
    )
    finding = (
        f"{len(events)} timeline event(s) for {selection_text}: "
        f"{counts['confirmed_release']} confirmed publication(s), "
        f"{counts['revision']} revision(s), {counts['stored_update']} stored "
        f"update(s) (ingestion, never publication), {counts['contextual_event']} "
        "contextual band(s)."
    )
    limitation = (
        "Four date kinds stay distinct (observation period, confirmed publication, "
        "stored vintage, retrieval time); ordering uses confirmed publication when "
        "present, else stored vintage, and retrieval never promotes an event to a "
        "publication. A confirmed release requires release_time distinct from "
        "retrieval_time; proxy rows are stored updates only. Missing values are "
        "named, never zero-filled; repeated ingestion is deduplicated latest-wins; "
        "no look-ahead."
    )
    return FeatureResult(
        feature_id=TIMELINE_FEATURE_ID,
        values=[asdict(e) for e in events],
        text_summary=f"{finding} {limitation}",
        units=sorted({e.unit for e in events if e.unit}),
        provenance=_provenance(rows_by_indicator),
        dates=sorted({_sort_date(e) for e in events}),
        warnings=warnings,
        exclusions=list(dict.fromkeys(exclusions)),
        parameters={
            "economy": economy,
            "indicator_id": indicator_id,
            "date_from": from_iso,
            "date_to": to_iso,
            "event_types": sorted(type_set) if type_set is not None else None,
            "n_events": len(events),
            "n_confirmed_release": counts["confirmed_release"],
            "n_revision": counts["revision"],
            "n_stored_update": counts["stored_update"],
            "n_contextual_event": counts["contextual_event"],
        },
    )


def build_latest_updates(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict | None = None,
    *,
    limit: int = 8,
) -> FeatureResult:
    """The compact Overview latest-updates feed (ZERO extra requests).

    Projects ``vintage_archive.vintage_marks`` + ``replay.latest_releases_rows``
    (the headline panel, carried VERBATIM per indicator) + the stored updates,
    reusing ``build_revision_chains`` for the exact delta. One row per group's
    LATEST update, sorted by recency (confirmed publication when present, else
    stored vintage) DESC, capped at ``limit``. Never ingestion-as-publication:
    confirmed vs stored are distinguished (``update_type`` / ``public_availability``
    / ``missing_confirmation``). Missing is named, never zero-filled.
    """
    catalog = catalog_by_id if catalog_by_id is not None else _CATALOG_BY_ID
    deduped = _dedup_rows(observations)
    index = replay.confirmed_release_index(deduped)
    marks = vintage_archive.vintage_marks(deduped)
    marks_by_group = {
        (m["country_iso3"], m["indicator_id"], m["unit"], m["period"]): m for m in marks
    }
    chains = revisions.build_revision_chains(deduped)
    chain_by_group = {
        (c.country_iso3, c.indicator_id, c.unit, c.period): c for c in chains
    }
    # The pinned headline panel, carried verbatim (never re-derived).
    headline_by_id = {
        r["indicator_id"]: r
        for r in replay.latest_releases_rows(deduped, indicator_by_id, index)
    }

    groups: dict[tuple, list[dict]] = {}
    for o in deduped:
        groups.setdefault(_group_key(o), []).append(o)

    feed: list[dict] = []
    warnings: list[str] = []
    for gkey, members in groups.items():
        country, ind, unit, period = gkey
        latest = max(
            members,
            key=lambda o: (o["vintage"], o["release_time"], o["retrieval_time"]),
        )
        release_dt = index.get(_release_key(latest))
        confirmed = release_dt.date().isoformat() if release_dt is not None else None
        mark = marks_by_group.get(gkey, {})
        chain = chain_by_group.get(gkey)
        title = _indicator_title(ind, indicator_by_id, catalog)
        src = latest["source"]
        update_type = "confirmed_release" if confirmed is not None else "stored_update"
        feed.append(
            {
                "economy": country,
                "indicator_id": ind,
                "title": title,
                "period": period,
                "unit": unit,
                "update_type": update_type,
                "stored_vintage": latest["vintage"],
                "confirmed_publication": confirmed,
                "first_stored": mark.get("first_stored"),
                "confirmed_first_release": mark.get("confirmed_first_release"),
                "n_vintages": mark.get("n_vintages", len(members)),
                "n_value_changes": mark.get("n_value_changes", 0),
                "value": latest["value"],
                "delta": chain.delta if chain is not None else None,
                "revision_display": (
                    revisions.revision_delta_display(chain)
                    if chain is not None
                    else None
                ),
                "public_availability": "confirmed"
                if confirmed is not None
                else "unavailable",
                "missing_confirmation": confirmed is None,
                "source": source_label(src),
                "source_url": source_url(src) or "",
                "evidence_label": latest["evidence_label"],
                "date_meaning": _MEANING_PUBLICATION if confirmed else _MEANING_STORED,
                "evidence_path": (
                    f"Provenance → Release evidence ({period}, {latest['vintage']})"
                    if confirmed is not None
                    else f"Provenance → Vintage archive ({period}, {latest['vintage']})"
                ),
                # The pinned headline panel row, verbatim (None for non-headline).
                "latest_release_panel": headline_by_id.get(ind),
            }
        )
        if confirmed is None:
            warnings.append(
                f"{country}/{ind} {period}: latest update is a stored update "
                "(ingestion proxy), never a confirmed publication."
            )
        if latest["value"] is None:
            warnings.append(
                f"{country}/{ind} {period}: latest stored value is missing "
                f"({latest.get('missing_reason') or 'no reason recorded'}); named, never zero-filled."
            )

    # Recency DESC (confirmed publication when present, else stored vintage);
    # the full tuple keeps ties deterministic regardless of input order.
    feed.sort(
        key=lambda r: (
            r["confirmed_publication"] or r["stored_vintage"],
            r["economy"],
            r["indicator_id"],
            r["period"],
        ),
        reverse=True,
    )
    feed = feed[: max(limit, 0)]

    rows_by_indicator: dict[str, list[dict]] = {}
    for o in deduped:
        rows_by_indicator.setdefault(o["indicator_id"], []).append(o)
    n_confirmed = sum(1 for r in feed if r["update_type"] == "confirmed_release")
    n_stored = sum(1 for r in feed if r["update_type"] == "stored_update")
    finding = (
        f"{len(feed)} latest update(s) (limit {limit}): {n_confirmed} confirmed "
        f"publication(s), {n_stored} stored-only update(s)."
    )
    limitation = (
        "A stored update is ingestion, never a publication; confirmed vs stored "
        "are distinguished. Missing is named, never zero-filled; no look-ahead."
    )
    return FeatureResult(
        feature_id=LATEST_UPDATES_FEATURE_ID,
        values=feed,
        text_summary=f"{finding} {limitation}",
        units=sorted({r["unit"] for r in feed if r["unit"]}),
        provenance=_provenance(rows_by_indicator),
        dates=sorted({r["confirmed_publication"] or r["stored_vintage"] for r in feed}),
        warnings=list(dict.fromkeys(warnings)),
        exclusions=[],
        parameters={
            "limit": limit,
            "n_updates": len(feed),
            "n_confirmed": n_confirmed,
            "n_stored": n_stored,
        },
    )


def build_replay_timeline(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    country_iso3: str,
    indicator_id: str,
    unit: str,
    period: str,
    cutoff: date | str | None = None,
    confirmed_releases: dict | None = None,
) -> FeatureResult:
    """The three-cutoff replay timeline (Provenance drill-down), NO look-ahead.

    Reuses ``vintage_archive.three_timepoints`` (which derives the before /
    first / revision cutoffs and replays through the UNCHANGED U10 engine at
    each) + ``replay.replay_at_cutoff`` at the SELECTED cutoff. ``values`` are
    the three timepoint rows (the fixed archive comparison, each replayed at its
    own cutoff) + the selected-cutoff selection (``replay_history_rows``).
    Excluded entries travel with reasons (``replay_exclusions_rows`` shape, in
    ``parameters['exclusions_report']``). The headline is gated at the selected
    inclusive UTC day exactly like ``build_vintage_result`` (793-807): a value is
    known only if its confirmed release is at/before the cutoff; the revision
    delta requires BOTH releases public. Retrieval-proxy series -> archive_state
    unavailable, never entering replay. The dashboard re-derives timeline + chart
    + export from the SAME obs + cutoff so history == chart == CSV.
    """
    warnings: list[str] = []
    exclusions: list[str] = []
    rows = [
        o
        for o in observations
        if _group_key(o) == (country_iso3, indicator_id, unit, period)
    ]
    if not rows:
        warnings.append(
            f"{indicator_id}: no served vintage for {country_iso3} {period}; nothing "
            "is fabricated. Recover: choose a served period (Provenance archive)."
        )
        exclusions.append(period)

    cutoff_date = _parse_date(cutoff)
    if cutoff is not None and cutoff_date is None:
        warnings.append(
            f"cutoff {cutoff!r} is not an ISO date; replay falls back to latest "
            "mode (no historical restriction)."
        )

    index = (
        confirmed_releases
        if confirmed_releases is not None
        else replay.confirmed_release_index(rows)
    )
    tp = vintage_archive.three_timepoints(
        observations, country_iso3, indicator_id, unit, period
    )
    chains = revisions.build_revision_chains(rows)
    chain = chains[0] if chains else None
    n_vintages = chain.n_vintages if chain is not None else 0
    if chain is not None and chain.status == "single_vintage":
        warnings.append(labels.SINGLE_VINTAGE_NOTE)
    if tp.first_release is None:
        warnings.append(
            labels.REPLAY_NO_RELEASE_NOTE
            + " Recover: the Provenance archive view shows stored vintages "
            "(archive visibility, never a claimed public release)."
        )

    result = replay.replay_at_cutoff(rows, cutoff_date, index)
    selection = result.selections[0] if result.selections else None
    for e in result.exclusions:
        if e["reason"] == "after_cutoff":
            warnings.append(f"{e['period']}: {e['detail']}")
    if result.archive_state == "unavailable":
        warnings.append(
            f"{country_iso3}/{indicator_id} {period}: archive unavailable - no "
            "confirmed public release; retrieval-proxy rows never enter replay."
        )

    # --- cutoff gate (never look ahead), mirroring build_vintage_result -------
    first_public = tp.first_release is not None and (
        cutoff_date is None or cutoff_date >= tp.first_release
    )
    revision_public = tp.revision_cutoff is not None and (
        cutoff_date is None or cutoff_date >= tp.revision_cutoff
    )
    g_first_value = tp.first_value if first_public else None
    g_revision_value = tp.revision_value if revision_public else None
    g_verified = bool(tp.verified and first_public and revision_public)
    g_delta = tp.delta if g_verified else None

    history_rows = replay.replay_history_rows(result)
    exclusion_rows = replay.replay_exclusions_rows(result)
    values = [*tp.rows, *history_rows]
    for e in exclusion_rows:
        exclusions.append(f"{e['period']}: {e['reason']} - {e['detail']}")

    v_name = _indicator_title(indicator_id, indicator_by_id)
    cutoff_text = cutoff_date.isoformat() if cutoff_date is not None else "latest"
    if not rows:
        finding = (
            f"No {v_name} vintage rows served for {country_iso3} {period}; no "
            "first-release/revision comparison is possible."
        )
    elif g_verified:
        finding = (
            f"{country_iso3} {period}: {v_name} first confirmed release "
            f"{tp.first_release.isoformat()} showed {g_first_value!r}, revised to "
            f"{g_revision_value!r} by {tp.revision_cutoff.isoformat()} "
            f"(delta {g_delta:+}); both releases are public at the cutoff."
        )
    elif first_public:
        finding = (
            f"{country_iso3} {period}: at cutoff {cutoff_text} only the first "
            f"confirmed release ({tp.first_release.isoformat()}, value "
            f"{g_first_value!r}) was public; the later revision is not yet "
            "evidenced, so the revision delta is unavailable (None, never look-ahead)."
        )
    elif tp.first_release is not None:
        finding = (
            f"{country_iso3} {period}: cutoff {cutoff_text} is before the first "
            f"confirmed release ({tp.first_release.isoformat()}); nothing was "
            "demonstrably public yet, so no value or delta is reported (never look-ahead)."
        )
    else:
        finding = (
            f"{country_iso3} {period}: {v_name} has no confirmed public release "
            "evidenced; first-release vs revision cannot be verified (archive-only)."
        )
    if selection is not None and cutoff_date is not None:
        if selection.status == "ok":
            finding += (
                f" At cutoff {cutoff_text}, the replay shows "
                f"{selection.selected_value!r} (released {selection.confirmed_release})."
            )
        else:
            finding += (
                f" At cutoff {cutoff_text}, nothing was demonstrably public yet "
                f"({selection.status})."
            )
    limitation = (
        "The three timepoint rows are the fixed archive comparison (each replayed "
        "at its own cutoff); the headline is gated at the selected inclusive UTC "
        "day. A stored vintage is not proof of public availability: a confirmed "
        "release requires release_time distinct from retrieval_time; unknown dates "
        "stay excluded (never look-ahead) and a single vintage has no delta (None, "
        "never zero)."
    )
    cutoffs = [
        d.isoformat()
        for d in (tp.before_cutoff, tp.first_release, tp.revision_cutoff, cutoff_date)
        if d is not None
    ]
    return FeatureResult(
        feature_id=REPLAY_TIMELINE_FEATURE_ID,
        values=values,
        text_summary=f"{finding} {limitation}",
        units=sorted({o["unit"] for o in rows}),
        provenance=_provenance({indicator_id: rows}),
        dates=sorted({period, *cutoffs}),
        warnings=list(dict.fromkeys(warnings)),
        exclusions=list(dict.fromkeys(exclusions)),
        parameters={
            "country_iso3": country_iso3,
            "indicator_id": indicator_id,
            "unit": unit,
            "period": period,
            "cutoff": cutoff_date.isoformat() if cutoff_date is not None else None,
            "before_cutoff": tp.before_cutoff.isoformat() if tp.before_cutoff else None,
            "first_release": tp.first_release.isoformat() if tp.first_release else None,
            "revision_cutoff": tp.revision_cutoff.isoformat()
            if tp.revision_cutoff
            else None,
            "selected_cutoff": cutoff_date.isoformat()
            if cutoff_date is not None
            else None,
            "archive_state": result.archive_state,
            "mode": result.mode,
            "n_vintages": n_vintages,
            "n_ok": result.n_ok,
            "confirmed_release_count": result.confirmed_release_count,
            "first_release_value": g_first_value,
            "revision_value": g_revision_value,
            "delta": g_delta,
            "verified": g_verified,
            "exclusions_report": exclusion_rows,
        },
    )


# --- PURE AS-OF ALIGNMENT POLICY (market-specific, ISOLATED from macro logic) ----
#
# These functions never touch build_timeline's annual macro date logic. They
# model the session timezone (UTC), the exchange calendar (served session dates)
# and publication availability for the fictional TSTX instrument. No network, no
# real symbol, no forward-fill of unobserved prices, no backfill of revisions.


def _parse_utc_instant(stamp: str | None) -> datetime | None:
    """ISO-8601 -> aware UTC datetime; None when missing/non-parseable (naive=UTC)."""
    if stamp is None:
        return None
    try:
        parsed = datetime.fromisoformat(str(stamp))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _instant_iso(dt: datetime) -> str:
    """Aware UTC datetime -> ISO instant with a Z suffix (never a naive stamp)."""
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def align_publication_to_session(
    sessions: list[dict],
    publication: str | None,
    *,
    cutoff: date | str,
    cutoff_precision: str,
) -> AsOfAlignment:
    """Align a publication instant to the trading session it can join (market-only).

    ``sessions`` are the fictional TSTX rows (``date`` / ``release_time`` /
    ``vintage`` / ``symbol``). The session close instant is the EXCHANGE close:
    the session date at ``MARKET_SESSION_CLOSE_HOUR_UTC`` (16:00 UTC, the pinned
    fictional convention), or the session's explicit ``close_time`` instant when
    a future real-market adapter supplies one. ``release_time`` is the
    close-RELEASE stamp, published AFTER that close - never the close itself.
    The exchange calendar is the set of served session dates (a cutoff date with
    no session is NON-TRADING, named never imputed). An UNKNOWN cutoff precision is REJECTED
    (status "unknown_precision"). A publication strictly AFTER the session close
    cannot join that close (status "after_close") and joins the NEXT session; a
    publication at or before the close joins this session (status "ok"). A
    missing/unparseable publication or cutoff is "unavailable". Nothing is
    forward-filled or backfilled; no close is fabricated for a non-trading day.
    """
    cutoff_text = cutoff.isoformat() if isinstance(cutoff, date) else str(cutoff)
    if cutoff_precision not in KNOWN_CUTOFF_PRECISIONS:
        return AsOfAlignment(
            cutoff=cutoff_text,
            cutoff_precision=str(cutoff_precision),
            session_id="",
            session_close="",
            publication=publication,
            available=False,
            status="unknown_precision",
            reason=(
                f"cutoff precision {cutoff_precision!r} is unknown; expected one of "
                f"{sorted(KNOWN_CUTOFF_PRECISIONS)}. Rejected - never guessed."
            ),
        )
    cutoff_date = _parse_date(cutoff)
    if cutoff_date is None:
        return AsOfAlignment(
            cutoff=cutoff_text,
            cutoff_precision=cutoff_precision,
            session_id="",
            session_close="",
            publication=publication,
            available=False,
            status="unavailable",
            reason=f"cutoff {cutoff!r} is not a parseable UTC date; no session aligned.",
        )
    pub_dt = _parse_utc_instant(publication)
    if pub_dt is None:
        return AsOfAlignment(
            cutoff=cutoff_date.isoformat(),
            cutoff_precision=cutoff_precision,
            session_id="",
            session_close="",
            publication=publication,
            available=False,
            status="unavailable",
            reason="no parseable publication instant; nothing to align (never imputed).",
        )
    pub_iso = _instant_iso(pub_dt)
    day_sessions = [s for s in sessions if s.get("date") == cutoff_date.isoformat()]
    next_date = min(
        (s["date"] for s in sessions if s.get("date", "") > cutoff_date.isoformat()),
        default=None,
    )
    if not day_sessions:
        reason = f"{cutoff_date.isoformat()} is a non-trading date (no session); never imputed."
        reason += (
            f" Next trading session: {next_date}."
            if next_date
            else " No later trading session is served."
        )
        return AsOfAlignment(
            cutoff=cutoff_date.isoformat(),
            cutoff_precision=cutoff_precision,
            session_id="",
            session_close="",
            publication=pub_iso,
            available=False,
            status="non_trading",
            reason=reason,
        )
    # The exchange close is the session date at the documented close hour (the
    # fictional TSTX convention CLOSE_HOUR_UTC in the pinned fixture). The
    # close-RELEASE stamp (release_time, 21:05Z) is published AFTER that close
    # and is never the close itself. A future real-market session may carry an
    # explicit "close_time" instant; it overrides the convention.
    original = min(day_sessions, key=lambda s: (s["vintage"], s["release_time"]))
    explicit_close = original.get("close_time")
    close_dt = (
        _parse_utc_instant(explicit_close)
        if explicit_close is not None
        else datetime.combine(
            cutoff_date, time(hour=MARKET_SESSION_CLOSE_HOUR_UTC), tzinfo=UTC
        )
    )
    symbol = original.get("symbol", "")
    session_id = (
        f"{symbol}:{cutoff_date.isoformat()}" if symbol else cutoff_date.isoformat()
    )
    if close_dt is None:
        return AsOfAlignment(
            cutoff=cutoff_date.isoformat(),
            cutoff_precision=cutoff_precision,
            session_id=session_id,
            session_close="",
            publication=pub_iso,
            available=False,
            status="unavailable",
            reason="session close instant is not parseable; never imputed.",
        )
    close_iso = _instant_iso(close_dt)
    if pub_dt > close_dt:
        reason = (
            f"publication {pub_iso} is after the {cutoff_date.isoformat()} session "
            f"close ({close_iso}); it cannot join that close and joins the next session"
        )
        reason += f" {next_date}." if next_date else " (no later session served)."
        return AsOfAlignment(
            cutoff=cutoff_date.isoformat(),
            cutoff_precision=cutoff_precision,
            session_id=session_id,
            session_close=close_iso,
            publication=pub_iso,
            available=False,
            status="after_close",
            reason=reason,
        )
    return AsOfAlignment(
        cutoff=cutoff_date.isoformat(),
        cutoff_precision=cutoff_precision,
        session_id=session_id,
        session_close=close_iso,
        publication=pub_iso,
        available=True,
        status="ok",
        reason=(
            f"publication {pub_iso} is at or before the {cutoff_date.isoformat()} "
            f"session close ({close_iso}); it joins this session."
        ),
    )


# --- event kinds + resolvers (mirror the ProfileEntityKindRegistry pattern) ------


@dataclass(frozen=True)
class TimelineEventKind:
    """One registered timeline event kind: stable identity + how the shell renders it.

    ``resolver`` maps an entity id to ``{"economies": [iso3, ...], "label": str}``
    (the macro kind resolves REAL panel economies only). ``widget_namespace``
    prefixes the kind's Streamlit widget keys so two kinds never collide; it
    defaults to ``timeline-<id>``.
    """

    id: str
    label: str
    order: int
    capabilities: frozenset[str]
    resolver: Callable[..., dict]
    widget_namespace: str = ""

    def __post_init__(self) -> None:
        if not self.widget_namespace:
            object.__setattr__(self, "widget_namespace", f"timeline-{self.id}")


class TimelineEventKindRegistry:
    """An explicit, ordered collection of timeline event-kind descriptors.

    Mirrors ``features.country_profile.ProfileEntityKindRegistry`` exactly:
    rejects a duplicate id, an empty / non-string id, and any capability outside
    ``KNOWN_TIMELINE_CAPABILITIES`` (an unsupported capability is refused at
    registration, never silently rendered).
    """

    def __init__(self) -> None:
        self._kinds: dict[str, TimelineEventKind] = {}

    def register(self, descriptor: TimelineEventKind) -> TimelineEventKind:
        """Register one kind; refuse duplicates and unsupported capabilities."""
        if not isinstance(descriptor.id, str) or not descriptor.id:
            raise ValueError("timeline event kind id must be a non-empty string")
        if descriptor.id in self._kinds:
            raise ValueError(f"duplicate timeline event kind id {descriptor.id!r}")
        unsupported = descriptor.capabilities - KNOWN_TIMELINE_CAPABILITIES
        if unsupported:
            raise ValueError(
                "unsupported capabilities for timeline event kind "
                f"{descriptor.id!r}: {sorted(unsupported)}"
            )
        self._kinds[descriptor.id] = descriptor
        return descriptor

    def get(self, kind_id: str) -> TimelineEventKind:
        """Look up a registered kind by its stable id (KeyError if absent)."""
        return self._kinds[kind_id]

    def has(self, kind_id: str) -> bool:
        return kind_id in self._kinds

    def ids(self) -> tuple[str, ...]:
        """Registered ids in registration order."""
        return tuple(self._kinds)

    def ordered(self) -> tuple[TimelineEventKind, ...]:
        """Descriptors sorted by their declared order."""
        return tuple(sorted(self._kinds.values(), key=lambda d: d.order))

    def __len__(self) -> int:
        return len(self._kinds)


def _resolve_macro_release(entity_id: str) -> dict:
    """Map a real COUNTRIES iso3 to its economies + label (ValueError if unknown)."""
    country = _COUNTRY_BY_ISO3.get(entity_id)
    if country is None:
        raise ValueError(
            f"unknown economy {entity_id!r}: the macro-release timeline kind resolves "
            "REAL panel economies only (scope.COUNTRIES); no fake ISO3 is accepted."
        )
    return {"economies": [country.iso3], "label": country.name}


# Test-only SECOND event kind: the fictional TSTX instrument (NO real symbol,
# no catalog / COUNTRIES change). It registers through ``register()`` alone and
# reuses the same envelope; it is deliberately NOT registered by
# build_default_timeline_registry. Market behavior stays isolated.
_MARKET_SESSION_SYMBOL = "TSTX"


def resolve_market_session(entity_id: str) -> dict:
    """Map the test-only fictional TSTX symbol to its synthetic entity + label."""
    if entity_id != _MARKET_SESSION_SYMBOL:
        raise ValueError(
            f"unknown market session {entity_id!r}; expected the fictional "
            f"{_MARKET_SESSION_SYMBOL!r} (TEST Equity Index, SYNTHETIC test data - "
            "no real symbol, catalog or COUNTRIES change)."
        )
    return {
        "economies": ["TEST"],
        "label": "TEST Equity Index (TSTX) - SYNTHETIC TEST DATA",
        "symbol": _MARKET_SESSION_SYMBOL,
        "synthetic": True,
    }


MACRO_RELEASE_KIND = TimelineEventKind(
    id="macro_release",
    label="Macro release",
    order=0,
    capabilities=KNOWN_TIMELINE_CAPABILITIES,
    resolver=_resolve_macro_release,
    widget_namespace="timeline-macro_release",
)

MARKET_SESSION_KIND = TimelineEventKind(
    id="market_session",
    label="Market session (test-only)",
    order=1,
    capabilities=frozenset({"chronological_list", "as_of_alignment", "evidence_link"}),
    resolver=resolve_market_session,
    widget_namespace="timeline-market_session",
)


def build_default_timeline_registry() -> TimelineEventKindRegistry:
    """The explicit timeline registry: exactly the real ``macro_release`` kind.

    A second event kind (e.g. the test-only ``market_session``) registers through
    ``registry.register(...)`` with its own descriptor + resolver - no edit to
    this function, the catalog, the scope, the navigation core or the schema.
    """
    registry = TimelineEventKindRegistry()
    registry.register(MACRO_RELEASE_KIND)
    return registry


# --- component-free fallback (survives a rich-component bundle failure) ----------


def timeline_fallback(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict | None = None,
    *,
    economy: str | None = None,
    indicator_id: str | None = None,
    date_from: date | str | None = None,
    date_to: date | str | None = None,
    event_types: Iterable[str] | None = None,
    confirmed_releases: dict | None = None,
) -> str:
    """Component-free text summary that survives a rich-component bundle failure."""
    return build_timeline(
        observations,
        indicator_by_id,
        catalog_by_id,
        economy=economy,
        indicator_id=indicator_id,
        date_from=date_from,
        date_to=date_to,
        event_types=event_types,
        confirmed_releases=confirmed_releases,
    ).text_summary


__all__ = [
    "AS_OF_STATUSES",
    "KNOWN_CUTOFF_PRECISIONS",
    "KNOWN_TIMELINE_CAPABILITIES",
    "LATEST_UPDATES_FEATURE_ID",
    "MACRO_RELEASE_KIND",
    "MARKET_SESSION_KIND",
    "REPLAY_TIMELINE_FEATURE_ID",
    "TIMELINE_EVENT_TYPES",
    "TIMELINE_FEATURE_ID",
    "AsOfAlignment",
    "TimelineEvent",
    "TimelineEventKind",
    "TimelineEventKindRegistry",
    "align_publication_to_session",
    "build_default_timeline_registry",
    "build_latest_updates",
    "build_replay_timeline",
    "build_timeline",
    "resolve_market_session",
    "timeline_fallback",
]
