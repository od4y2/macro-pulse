"""Pure revision-chain engine (unit U09, Revision Explorer).

Consumes the RAW all-vintage observation dicts (the S03 ``ObservationOut``
wire shape, NOT the formatted provenance rows) and reveals the effect of
revisions WITHOUT implying unavailable history. Everything here is a
deterministic function of the served records - no I/O, no clock reads, no
streamlit/plotly/numpy imports - so the engine tests as data, like the
rest of the view layer.

Governance carried into the chains:

- a chain groups rows by the IDENTICAL economy, indicator, unit and
  observation period; points are ordered by the VERIFIED vintage date
  (release_time, retrieval_time as deterministic tie-breaks), never by
  an unverified timestamp: a release_time order that disagrees with the
  vintage order is FLAGGED (``timestamp_conflict``), not silently
  reordered;
- FIRST STORED is the earliest STORED vintage - not a confirmed first
  release (the release calendar is unpopulated; release_time is a
  retrieval proxy per S06/S07). The UI disclosure prose lives in
  views.labels (frontend), never here;
- the revision is latest minus earliest comparable value in exact
  ``Decimal(repr(...))`` arithmetic - the U04 overview convention is
  REUSED (``_diff`` / ``change_display``), never re-derived. A single
  vintage is UNAVAILABLE, never zero; identical repeated values are a
  GENUINE zero revision (status "ok", delta 0.0);
- a missing or non-finite endpoint suppresses the delta
  ("no_comparable"); missing values are never zero-filled or
  interpolated, and units/dates/metadata/quality/missingness travel
  untouched on every point;
- when NO period has more than one stored vintage, the honest state is
  the coverage explanation (``no_multivintage_message``) plus the
  verified alternative (``vintage_coverage``): disjoint vintages are
  separate stored coverage spans, NEVER a fabricated revision chain;
- source rows are only READ - nothing here overwrites them.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from macropulse.selection import validate_vintages
from macropulse.views.assembly import MISSING, _fmt_value
from macropulse.views.overview import _diff, change_display, source_label, source_url

# --- closed vocabularies (exact per evidence/U09/contract.md) --------------------

REVISION_STATUSES = ("ok", "single_vintage", "no_comparable", "empty")

REVISION_CSV_HEADER = (
    "country_iso3",
    "indicator_id",
    "unit",
    "period",
    "vintage",
    "value",
    "release_time",
    "retrieval_time",
    "source_system",
    "source_code",
    "evidence_label",
    "quality_grade",
    "missing_reason",
    "n_vintages",
    "revision_delta",
)

# Closed display text for the unavailable statuses. "ok" reuses the
# tested overview.change_display convention (signed pp / unit, exact
# Decimal); a single vintage is NEVER rendered as a zero.
_UNAVAILABLE_DISPLAY = {
    "single_vintage": "unavailable (single vintage)",
    "no_comparable": "not comparable (missing endpoint)",
    "empty": "unavailable (no stored vintage)",
}


# --- frozen structures (exact field names/order pinned by the contract) ---------


@dataclass(frozen=True)
class VintagePoint:
    """One stored vintage of one observation period; provenance untouched."""

    vintage: str  # ISO date string (the verified stored snapshot date)
    value: float | None  # None == missing, never imputed
    release_time: str  # ISO datetime (retrieval proxy per S06/S07)
    retrieval_time: str  # ISO datetime
    source_system: str
    source_code: str
    evidence_label: str
    quality_grade: str
    missing_reason: str | None


@dataclass(frozen=True)
class RevisionChain:
    """One auditable revision chain: identical economy/indicator/unit/period."""

    country_iso3: str
    indicator_id: str
    unit: str
    period: str  # ISO date string (the observation period)
    points: tuple[VintagePoint, ...]  # (vintage, release_time, retrieval_time) ASC
    first_stored: VintagePoint | None  # points[0] (earliest stored vintage)
    latest_stored: VintagePoint | None  # points[-1] (latest stored vintage)
    n_vintages: int
    status: str  # one of REVISION_STATUSES
    delta: float | None  # exact latest-first comparable difference; None if unavailable
    timestamp_conflict: bool  # release_time order disagrees with vintage order


# --- internal machinery ----------------------------------------------------------


def _vintage_point(o: dict) -> VintagePoint:
    """One served row -> a frozen point; every consumed field travels as-is."""
    return VintagePoint(
        vintage=o["vintage"],
        value=o["value"],
        release_time=o["release_time"],
        retrieval_time=o["retrieval_time"],
        source_system=o["source"]["system"],
        source_code=o["source"]["code"],
        evidence_label=o["evidence_label"],
        quality_grade=o["quality_grade"],
        missing_reason=o["missing_reason"],
    )


def _point_key(p: VintagePoint) -> tuple[str, str, str]:
    """The verified ordering key: vintage primary, release/retrieval tie-breaks."""
    return (p.vintage, p.release_time, p.retrieval_time)


def _group_key(o: dict) -> tuple[str, str, str, str]:
    """A revision compares ONLY identical economy/indicator/unit/period rows."""
    return (o["country_iso3"], o["indicator_id"], o["unit"], o["period"])


# --- the chain builder (closed status precedence; vintage-ordered always) --------


def build_revision_chains(observations: list[dict]) -> list[RevisionChain]:
    """Group the raw all-vintage rows into auditable revision chains.

    Group by (country_iso3, indicator_id, unit, period); order each
    group's points by (vintage, release_time, retrieval_time) ASC - the
    vintage is the VERIFIED stored snapshot date, so an unverified
    release_time never reorders the chain (a disagreement is flagged as
    ``timestamp_conflict``, detected by comparing the release_time-sorted
    sequence against the vintage-ordered one; stable ties keep the
    vintage order and are NOT a conflict). first_stored = points[0],
    latest_stored = points[-1]; n_vintages = len(points) (each served row
    in the group is one stored vintage snapshot).

    Status precedence (closed): n==0 -> "empty" (delta None); n==1 ->
    "single_vintage" (delta None - UNAVAILABLE, never zero); n>=2 with a
    missing (None) or non-finite endpoint -> "no_comparable" (delta
    None); else "ok" with delta = float(Decimal(repr(latest.value)) -
    Decimal(repr(first.value))) via the reused overview._diff. Identical
    repeated values are "ok" with delta 0.0 (a GENUINE zero revision).

    Chains sort by (period, country_iso3, indicator_id) for stable
    display; empty input -> []. Source dicts are only read, never
    mutated; missing values are never zero-filled or interpolated.
    """
    validate_vintages(observations)
    groups: dict[tuple[str, str, str, str], list[dict]] = {}
    for o in observations:
        groups.setdefault(_group_key(o), []).append(o)

    chains: list[RevisionChain] = []
    for (country, indicator, unit, period), members in groups.items():
        by_vintage = {
            p.vintage: p
            for p in sorted((_vintage_point(o) for o in members), key=_point_key)
        }
        points = tuple(by_vintage.values())
        first = points[0] if points else None
        latest = points[-1] if points else None
        n = len(points)
        delta: float | None = None
        if n == 0:
            status = "empty"
        elif n == 1:
            status = "single_vintage"
        else:
            diff = (
                _diff(latest.value, first.value)
                if first.value is not None and latest.value is not None
                else None
            )
            if diff is None:
                status = "no_comparable"
            else:
                status = "ok"
                delta = float(diff)
        conflict = sorted(points, key=lambda p: p.release_time) != list(points)
        chains.append(
            RevisionChain(
                country_iso3=country,
                indicator_id=indicator,
                unit=unit,
                period=period,
                points=points,
                first_stored=first,
                latest_stored=latest,
                n_vintages=n,
                status=status,
                delta=delta,
                timestamp_conflict=conflict,
            )
        )
    chains.sort(key=lambda c: (c.period, c.country_iso3, c.indicator_id))
    return chains


# --- display shaping (reuse the overview conventions; unavailable named) ---------


def revision_delta_display(chain: RevisionChain) -> str:
    """The revision as display text, per the closed status vocabulary.

    "ok" reuses overview.change_display(latest.value, first.value, unit):
    signed percentage points for the PERCENT_UNITS family ("+0.7 pp",
    "0 pp", "-0.7 pp"), else the unit's own display text - exact Decimal
    arithmetic, never a binary-float artifact. "single_vintage" ->
    "unavailable (single vintage)" (NEVER "0"); "no_comparable" ->
    "not comparable (missing endpoint)"; "empty" -> "unavailable (no
    stored vintage)". An unknown status raises ValueError (closed
    vocabulary, never guessed).
    """
    if chain.status == "ok":
        return change_display(
            chain.latest_stored.value, chain.first_stored.value, chain.unit
        )
    if chain.status in _UNAVAILABLE_DISPLAY:
        return _UNAVAILABLE_DISPLAY[chain.status]
    raise ValueError(f"unknown revision status {chain.status!r}")


def revision_history_rows(chains: list[RevisionChain]) -> list[dict]:
    """One history row per chain, in chain order; keys EXACTLY pinned.

    Values are full-precision via assembly._fmt_value (a missing value is
    named "missing (<reason>)", never blank or zero); revision =
    revision_delta_display; source = source_label of the latest_stored
    source dict; source_url = source_url(...) or "" (never invented). An
    empty chain (no stored point) names its absent endpoints MISSING and
    its absent source through source_label's own unknown-system text.
    """
    rows: list[dict] = []
    for chain in chains:
        first, latest = chain.first_stored, chain.latest_stored
        source = (
            {"system": latest.source_system, "code": latest.source_code}
            if latest is not None
            else {}
        )
        rows.append(
            {
                "period": chain.period,
                "unit": chain.unit,
                "n_vintages": chain.n_vintages,
                "first_stored_vintage": first.vintage if first is not None else MISSING,
                "first_stored_value": (
                    _fmt_value(first.value, first.missing_reason)
                    if first is not None
                    else MISSING
                ),
                "latest_stored_vintage": (
                    latest.vintage if latest is not None else MISSING
                ),
                "latest_stored_value": (
                    _fmt_value(latest.value, latest.missing_reason)
                    if latest is not None
                    else MISSING
                ),
                "revision": revision_delta_display(chain),
                "status": chain.status,
                "source": source_label(source),
                "source_url": source_url(source) or "",
            }
        )
    return rows


def revision_bar_rows(chains: list[RevisionChain]) -> list[dict]:
    """One bar row per chain: keys ["period", "delta", "status", "unit"].

    delta is the chain's exact float, or None for EVERY unavailable
    status - the chart names those periods, never plots a fake 0.
    """
    return [
        {
            "period": chain.period,
            "delta": chain.delta,
            "status": chain.status,
            "unit": chain.unit,
        }
        for chain in chains
    ]


# --- auditable export (one row PER VINTAGE POINT; visible == exported) -----------


def revision_export_csv(chains: list[RevisionChain]) -> str:
    """Full chain audit CSV: ONE data row PER VINTAGE POINT, in chain order.

    Exact pinned REVISION_CSV_HEADER (15 cols); csv writer defaults
    (\\r\\n terminator, QUOTE_MINIMAL); values full-precision repr; a
    missing value exports as the empty string with its missing_reason
    named in its own column (never zero-filled); missing_reason None ->
    ""; revision_delta = repr(chain.delta) or "" when None, repeated on
    every point of the chain alongside n_vintages.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(REVISION_CSV_HEADER)
    for chain in chains:
        delta_cell = repr(chain.delta) if chain.delta is not None else ""
        for p in chain.points:
            writer.writerow(
                [
                    chain.country_iso3,
                    chain.indicator_id,
                    chain.unit,
                    chain.period,
                    p.vintage,
                    repr(p.value) if p.value is not None else "",
                    p.release_time,
                    p.retrieval_time,
                    p.source_system,
                    p.source_code,
                    p.evidence_label,
                    p.quality_grade,
                    p.missing_reason or "",
                    chain.n_vintages,
                    delta_cell,
                ]
            )
    return buf.getvalue()


# --- the verified alternative (coverage spans, never a fabricated chain) ---------


def vintage_coverage(observations: list[dict]) -> list[dict]:
    """Per (indicator_id, vintage): the stored coverage span, sorted.

    Keys ["indicator_id", "vintage", "n_periods", "first_period",
    "last_period"]; n_periods counts DISTINCT stored periods (a served
    NULL row is stored coverage too - its missingness stays named on the
    row). Sorted by (indicator_id, vintage). This is the verified
    alternative for DISJOINT vintages (e.g. gdp_real_growth's two
    non-overlapping spans): separate stored series, never merged into a
    revision chain. Empty input -> [].
    """
    periods_by_key: dict[tuple[str, str], set[str]] = {}
    for o in observations:
        periods_by_key.setdefault((o["indicator_id"], o["vintage"]), set()).add(
            o["period"]
        )
    return [
        {
            "indicator_id": indicator_id,
            "vintage": vintage,
            "n_periods": len(periods),
            "first_period": min(periods),
            "last_period": max(periods),
        }
        for (indicator_id, vintage), periods in sorted(periods_by_key.items())
    ]


def no_multivintage_message(observations: list[dict]) -> str:
    """Honest coverage explanation for the no-multi-vintage state.

    Names the count of stored vintages (and their dates) and the rule
    that a revision needs at least 2 stored vintages of the SAME economy,
    indicator, unit and observation period - so a single-vintage
    selection is UNAVAILABLE, not zero. When gdp_real_growth holds two
    DISJOINT vintages, names them as separate stored coverage spans (the
    verified alternative), never a revision chain. Empty input names the
    empty coverage (0 stored vintages). If some period DOES hold >1
    vintage the message says so honestly instead of claiming the
    no-multivintage state - it never fabricates a revision.
    """
    groups: dict[tuple[str, str, str, str], list[dict]] = {}
    for o in observations:
        groups.setdefault(_group_key(o), []).append(o)
    rule = (
        "A revision needs at least 2 stored vintages of the SAME economy, "
        "indicator, unit and observation period"
    )
    if not observations:
        return (
            "No stored observations for this selection: 0 stored vintages "
            f"across 0 observation period groups. {rule}, so no revision can "
            "be computed - unavailable, not zero."
        )
    vintages = sorted({o["vintage"] for o in observations})
    vintage_word = "vintage" if len(vintages) == 1 else "vintages"
    group_word = "group" if len(groups) == 1 else "groups"
    named = ", ".join(vintages)
    n_multi = sum(1 for members in groups.values() if len(members) > 1)
    if n_multi == 0:
        message = (
            "No observation period has more than one stored vintage for this "
            f"selection: {len(vintages)} stored {vintage_word} ({named}) across "
            f"{len(groups)} observation period {group_word}, each with a single "
            f"stored vintage. {rule}, so every revision is unavailable - not zero."
        )
    else:
        message = (
            f"More than one stored vintage exists for {n_multi} of {len(groups)} "
            f"observation period {group_word} ({len(vintages)} stored {vintage_word}: "
            f"{named}). {rule}; only those periods have a computable revision."
        )
    gdp = [o for o in observations if o["indicator_id"] == "gdp_real_growth"]
    gdp_vintages = sorted({o["vintage"] for o in gdp})
    if len(gdp_vintages) == 2:
        period_sets = [
            {o["period"] for o in gdp if o["vintage"] == v} for v in gdp_vintages
        ]
        if period_sets[0].isdisjoint(period_sets[1]):
            spans = "; ".join(
                f"vintage {c['vintage']} covers {c['first_period']} to "
                f"{c['last_period']} ({c['n_periods']} "
                + ("period" if c["n_periods"] == 1 else "periods")
                + ")"
                for c in vintage_coverage(gdp)
            )
            message += (
                " gdp_real_growth stores two disjoint coverage spans (a "
                f"verified alternative, never a revision chain): {spans}."
            )
    return message
