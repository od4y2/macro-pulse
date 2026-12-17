"""Shared named annual-aggregation kernel (unit R05, audit E2).

ONE pure kernel behind BOTH documented annual policies, so the U07
partial-observed bridge and the U16 common-annual basis can never drift:

- ``POLICY_PARTIAL_OBSERVED`` ("partial_observed"): the U07 documented
  bridge - the arithmetic mean of the OBSERVED members of a year
  (monthly OR quarterly), missing members neither counted nor filled,
  the contributor count disclosed; an aggregate is never a raw
  observation. Input rows are expected to be latest-vintage resolved by
  the caller (as ``build_pair_sample`` does today).
- ``POLICY_COMPLETE_12`` ("complete_12"): the U16 common-annual basis -
  a calendar year qualifies ONLY when ALL 12 months carry an OBSERVED
  value after max-(period, vintage) resolution per (country, year,
  month) INCLUDING NULL rows (a newer vintage reporting a month missing
  supersedes an older observed value); an incomplete year is EXCLUDED,
  never partial-averaged, never zero-filled.

``resolve_monthly`` reproduces the frozen ``annual_comparison``
resolution semantics and adds ONE defensive guard: two rows with
identical (country, period, vintage) but DIFFERENT values raise
``ValueError`` naming "conflicting duplicate month" (impossible under
uq_observation_identity; exact duplicates collapse). The guard applies
ONLY to ``resolve_monthly`` - the legacy partial-observed projection
``aggregate_annual_rows`` preserves the CURRENT duplicate handling
verbatim (byte parity outranks the new guard on that path).

Availability governance (``latest_verified_availability``): the MAX
release_time over the OBSERVED constituents, and ONLY when EVERY
observed constituent has a known release_time; otherwise None with a
named reason ("no_observed_members" | "unknown_release_time").
``retrieval_time`` is NEVER substituted; the FIRST month's release never
represents the year (max, all-known rule). ISO strings or datetime
objects are accepted; a row without a release_time key is unknown. A
naive (offset-less) release is read as UTC (the shared vintage.py
convention); the result is the canonical UTC ISO string of the latest
verified instant.

Pure module: stdlib only - no I/O, no clock reads, no streamlit/plotly/
DB/views/features imports. Dependency direction: views -> analysis.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

# --- closed named policies (exact tokens pinned by the R05 contract) ------------

POLICY_PARTIAL_OBSERVED = "partial_observed"
POLICY_COMPLETE_12 = "complete_12"
ANNUAL_POLICIES = (POLICY_PARTIAL_OBSERVED, POLICY_COMPLETE_12)
EXPECTED_MONTHS = 12


@dataclass(frozen=True)
class AnnualMean:
    """One aggregated (country, year) under a NAMED policy, with rich facts.

    ``mean``: partial - the mean of OBSERVED members (None iff zero
    observed); complete_12 - the mean of the 12 observed month-end values
    (None unless all 12 are observed, and only complete years are
    emitted). ``observed_months`` is the ACTUAL contributor count;
    ``periods`` are the constituent served period strings in calendar
    order (the observed members). ``vintage``/``evidence_label``/
    ``quality_grade`` carry the legacy semantics of the policy (see
    ``annual_means``). Availability follows the max/all-known rule -
    never a retrieval_time substitute, never the first month's release.
    """

    country_iso3: str
    year: int
    policy: str
    mean: float | None
    expected_months: int
    observed_months: int
    periods: tuple[str, ...]
    missing_months: tuple[int, ...]
    unit: str
    vintage: str
    evidence_label: str
    quality_grade: str
    latest_verified_availability: str | None
    availability_unknown_reason: str | None


# --- availability (max over observed constituents, all-known rule) --------------


def _release_instant(row: dict) -> datetime | None:
    """The row's release_time as an aware UTC datetime, or None (UNKNOWN).

    Accepts an ISO string or a datetime object; a missing key, None, an
    empty/unparseable string is UNKNOWN. ``retrieval_time`` is NEVER
    consulted. A naive datetime/ISO string is read as UTC (the shared
    ``analysis.vintage`` convention).
    """
    raw = row.get("release_time")
    if isinstance(raw, datetime):
        parsed = raw
    elif isinstance(raw, str) and raw:
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _verified_availability(
    observed: list[dict],
) -> tuple[str | None, str | None]:
    """(latest_verified_availability, availability_unknown_reason).

    MAX release_time over the OBSERVED constituents iff EVERY observed
    constituent has a known release_time; else None + the named reason.
    The first month's release never represents the year.
    """
    if not observed:
        return None, "no_observed_members"
    instants: list[datetime] = []
    for o in observed:
        instant = _release_instant(o)
        if instant is None:
            return None, "unknown_release_time"
        instants.append(instant)
    return max(instants).isoformat(), None


# --- monthly resolution (U16 semantics + the conflicting-duplicate guard) -------


def resolve_monthly(
    rows: list[dict], countries: list[str]
) -> dict[str, dict[tuple[int, int], dict]]:
    """Per country: the max-vintage served row for each (year, month).

    Only ``frequency == "monthly"`` rows participate (the monthly basis;
    annual/quarterly rows are ignored, never converted). Rows for
    countries outside the selection are ignored. The winner is the max
    ``(period, vintage)`` tuple - NULL rows included, so a newer vintage
    reporting a month missing supersedes an older observed value.

    Defensive guard (R05): two rows with identical (country, period,
    vintage) but DIFFERENT values raise ``ValueError`` naming
    "conflicting duplicate month" - impossible under
    uq_observation_identity, never a silent first-wins choice. Exact
    duplicates collapse; equal-value ties keep the first served row (the
    frozen resolution semantics, unchanged).
    """
    resolved: dict[str, dict[tuple[int, int], dict]] = {c: {} for c in countries}
    seen: dict[tuple[str, str, str], dict] = {}
    for o in rows:
        if o["frequency"] != "monthly":
            continue
        country = o["country_iso3"]
        if country not in resolved:
            continue
        period = o["period"]
        vintage = o["vintage"]
        identity = (country, period, vintage)
        prior = seen.get(identity)
        if prior is None:
            seen[identity] = o
        elif o["value"] != prior["value"]:
            values = sorted((repr(prior["value"]), repr(o["value"])))
            raise ValueError(
                f"conflicting duplicate month: {country} {period} vintage "
                f"{vintage} has differing values {values[0]} and {values[1]}"
            )
        key = (int(period[:4]), int(period[5:7]))
        current = resolved[country].get(key)
        if current is None or (period, vintage) > (
            current["period"],
            current["vintage"],
        ):
            resolved[country][key] = o
    return resolved


def _observed_months(months: dict[tuple[int, int], dict], year: int) -> dict[int, dict]:
    """The OBSERVED (value not None) rows of ``year``, keyed by month 1..12."""
    observed: dict[int, dict] = {}
    for month in range(1, EXPECTED_MONTHS + 1):
        o = months.get((year, month))
        if o is not None and o["value"] is not None:
            observed[month] = o
    return observed


def _missing_months(observed: list[dict]) -> tuple[int, ...]:
    """Calendar months (1..12, ascending) with no OBSERVED constituent."""
    covered = {int(o["period"][5:7]) for o in observed}
    return tuple(m for m in range(1, EXPECTED_MONTHS + 1) if m not in covered)


# --- the ONE shared kernel (both named policies, rich AnnualMean facts) ---------


def annual_means(
    rows: list[dict], countries: list[str], *, policy: str
) -> dict[str, dict[int, AnnualMean]]:
    """Per selected country: {year: AnnualMean} under the NAMED policy.

    ``partial_observed`` (the U07 bridge): groups the latest-resolved
    input rows by (country, calendar year) - monthly OR quarterly
    members; the caller resolves vintages FIRST (as today). Every group
    is emitted, including a zero-observed year (mean None). mean = the
    arithmetic mean of the OBSERVED members (missing members neither
    counted nor filled); vintage = max CONTRIBUTOR vintage (zero
    observed -> max member vintage - the year was still served);
    evidence_label = "real" iff EVERY observed member is "real", else
    "excluded"; quality_grade = "ungraded" (an aggregate is not
    individually graded).

    ``complete_12`` (the U16 basis): ``resolve_monthly`` first (NULL rows
    included); ONLY years with all 12 months OBSERVED are emitted.
    mean = the full-precision mean of the 12 observed month-end values;
    periods = the 12 served period strings in calendar order; vintage =
    max constituent vintage; evidence_label = the common constituent
    label ("mixed" when they differ); quality_grade = the common grade
    ("ungraded" when they differ).

    Every selected country is a key (a country with no qualifying year
    maps to {}); duplicates in ``countries`` collapse, selection order
    kept. Unknown policy raises ValueError (closed vocabulary).
    """
    if policy not in ANNUAL_POLICIES:
        raise ValueError(f"unknown annual policy {policy!r}")
    selected = list(dict.fromkeys(countries))
    out: dict[str, dict[int, AnnualMean]] = {c: {} for c in selected}

    if policy == POLICY_COMPLETE_12:
        resolved = resolve_monthly(rows, selected)
        for country in selected:
            months = resolved[country]
            for year in sorted({y for y, _ in months}):
                observed = _observed_months(months, year)
                if len(observed) != EXPECTED_MONTHS:
                    continue
                constituents = [observed[m] for m in range(1, EXPECTED_MONTHS + 1)]
                labels = {o["evidence_label"] for o in constituents}
                grades = {o["quality_grade"] for o in constituents}
                availability, reason = _verified_availability(constituents)
                out[country][year] = AnnualMean(
                    country_iso3=country,
                    year=year,
                    policy=policy,
                    mean=sum(o["value"] for o in constituents) / EXPECTED_MONTHS,
                    expected_months=EXPECTED_MONTHS,
                    observed_months=len(constituents),
                    periods=tuple(o["period"] for o in constituents),
                    missing_months=(),
                    unit=constituents[0]["unit"],
                    vintage=max(o["vintage"] for o in constituents),
                    evidence_label=(
                        next(iter(labels)) if len(labels) == 1 else "mixed"
                    ),
                    quality_grade=(
                        next(iter(grades)) if len(grades) == 1 else "ungraded"
                    ),
                    latest_verified_availability=availability,
                    availability_unknown_reason=reason,
                )
        return out

    # partial_observed: the caller passes latest-resolved rows (one per
    # country/period); group by (country, year), monthly OR quarterly.
    groups: dict[tuple[str, int], list[dict]] = {}
    for o in rows:
        country = o["country_iso3"]
        if country not in out:
            continue
        key = (country, int(o["period"][:4]))
        groups.setdefault(key, []).append(o)
    for (country, year), members in groups.items():
        members = sorted(members, key=lambda o: (o["period"], o["vintage"]))
        observed = [o for o in members if o["value"] is not None]
        if observed:
            mean = sum(o["value"] for o in observed) / len(observed)
            vintage = max(o["vintage"] for o in observed)
            evidence = (
                "real"
                if all(o["evidence_label"] == "real" for o in observed)
                else "excluded"
            )
        else:
            mean = None
            vintage = max(o["vintage"] for o in members)
            evidence = "excluded"
        availability, reason = _verified_availability(observed)
        out[country][year] = AnnualMean(
            country_iso3=country,
            year=year,
            policy=policy,
            mean=mean,
            expected_months=EXPECTED_MONTHS,
            observed_months=len(observed),
            periods=tuple(o["period"] for o in observed),
            missing_months=_missing_months(observed),
            unit=members[0]["unit"],
            vintage=vintage,
            evidence_label=evidence,
            quality_grade="ungraded",
            latest_verified_availability=availability,
            availability_unknown_reason=reason,
        )
    return out


# --- the legacy observation-shaped projection (U07, byte-identical) -------------


def aggregate_annual_rows(observations: list[dict]) -> list[dict]:
    """Documented annual mean: monthly/quarterly rows -> one row per year.

    Group by (country_iso3, calendar year of period). value = arithmetic
    mean of the OBSERVED (non-NULL) member values; missing members are
    NOT counted and NEVER filled. Output period = f"{year}-01-01"; unit
    unchanged; vintage = max CONTRIBUTOR vintage (observed members; with
    zero observed members, max member vintage - the year was still
    served); evidence_label = "real" iff EVERY contributing observed
    member is "real", else "excluded" (a synthetic or mixed aggregate is
    never laundered into real); quality_grade = "ungraded" (an aggregate
    is not individually graded - disclosed, never fabricated);
    missing_reason = None when valued, "no_observed_members" when the
    year has zero observed members (value None).

    Returns observation-shaped dicts (the template member's keys, the
    computed fields overridden) sorted by (country_iso3, period). Input
    is expected to be latest-vintage rows (one per country/period) -
    ``build_pair_sample`` resolves vintages BEFORE aggregating so a
    superseded vintage never double-counts in a mean. The observed
    contributor count is recoverable from the input rows;
    ``build_pair_sample`` records it as ``x_aggregation_n``.

    This is the frozen U07 projection: ANY frequency members are grouped
    as served, and the legacy duplicate handling is preserved VERBATIM
    (the R05 conflicting-duplicate guard applies only to
    ``resolve_monthly``, never here - byte parity outranks the guard).
    """
    groups: dict[tuple[str, int], list[dict]] = {}
    for o in observations:
        key = (o["country_iso3"], int(o["period"][:4]))
        groups.setdefault(key, []).append(o)

    out: list[dict] = []
    for (country, year), members in groups.items():
        members = sorted(members, key=lambda o: (o["period"], o["vintage"]))
        observed = [o for o in members if o["value"] is not None]
        row = dict(members[0])  # same keys; unit/indicator/source travel
        row["period"] = f"{year}-01-01"
        row["quality_grade"] = "ungraded"
        if observed:
            row["value"] = sum(o["value"] for o in observed) / len(observed)
            row["vintage"] = max(o["vintage"] for o in observed)
            row["evidence_label"] = (
                "real"
                if all(o["evidence_label"] == "real" for o in observed)
                else "excluded"
            )
            row["missing_reason"] = None
        else:
            row["value"] = None
            row["vintage"] = max(o["vintage"] for o in members)
            row["evidence_label"] = "excluded"
            row["missing_reason"] = "no_observed_members"
        out.append(row)
    out.sort(key=lambda o: (o["country_iso3"], o["period"]))
    return out
