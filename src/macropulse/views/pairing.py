"""Paired-sample view-model builders (unit U07, Research Lab).

One auditable pair per scatter point: X at t-k paired with Y at t
(positive k = X taken k frequency steps BEFORE Y). Everything here is a
deterministic function of the served observation records - no I/O, no
clock reads, no streamlit/plotly imports - so the paired sample tests as
data, like the rest of the view layer.

Governance carried into the paired structures:

- TRANSFORM BEFORE PAIRING on EXACT calendar keys: the S08 primitive
  ``transforms._shift_months`` finds the X period t-k (never a row-index
  shift across a gap); lag months = lag_steps * FREQUENCY_STEP_MONTHS;
- a pair exists only when BOTH legs are observed; missing values are
  never zero-filled or interpolated, and every dropped leg is named in
  the closed ``EXCLUSION_REASONS`` vocabulary;
- VINTAGE_POLICY "latest": one row per (country, period) at MAX vintage
  via the shared ``analysis.vintage.resolve_latest`` selector (R04/E4,
  the same selector behind ``indexing._resolve_latest``): rows are
  partitioned by indicator_id (different series never conflict), exact
  duplicates collapse, conflicting records WITHIN an indicator raise
  ``VintageConflictError`` (never first-wins), so duplicate vintages never
  create duplicate pairs;
- incompatible frequencies pair only through the DOCUMENTED
  ``annual_mean`` aggregation: the mean of OBSERVED members, missing
  months neither counted nor filled, the contributor count disclosed
  (``x_aggregation_n`` / ``y_aggregation_n``), quality "ungraded" - an
  aggregate is never a raw observation;
- units/dates/vintage/evidence/quality travel UNTOUCHED on every pair;
  values stay full precision (rounding is a display-time decision);
- time_series pairs are serially correlated and association is never
  causation - the caveat strings live in views.labels (U07 frontend).
  This module computes pairs, never a fit or a causal claim (U08).
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date

from macropulse.analysis.vintage import resolve_latest
from macropulse.catalog import CATALOG
from macropulse.metrics import transforms
from macropulse.metrics.transforms import FREQUENCY_STEP_MONTHS
from macropulse.views.assembly import MISSING, _fmt_value

# --- closed vocabularies (exact keys pinned by evidence/U07/contract.md) --------

PAIR_TRANSFORMS = ("level", "yoy", "pp_change")
PAIR_TRANSFORM_LABELS = {
    "level": "Level (raw)",
    "yoy": "Year-over-year % change",
    "pp_change": "Percentage-point change (1 step)",
}

SAMPLE_MODES = ("time_series", "cross_section")
SAMPLE_MODE_LABELS = {
    "time_series": "Within-country time series",
    "cross_section": "Cross-sectional (one period)",
}

# One vintage per (country, period): max vintage, deterministic.
VINTAGE_POLICY = "latest"

EXCLUSION_REASONS = (
    "x_no_record",
    "x_missing",
    "y_no_record",
    "y_missing",
    "transform_missing",
    "out_of_range",
    "no_common_period",
)

AGGREGATION_ANNUAL_MEAN = "annual_mean"


def pair_transform_for_label(label: str) -> str:
    """UI option label -> transform key; unknown label raises (never guessed)."""
    for key, text in PAIR_TRANSFORM_LABELS.items():
        if text == label:
            return key
    raise ValueError(f"unknown pair-transform label {label!r}")


def sample_mode_for_label(label: str) -> str:
    """UI option label -> sample-mode key; unknown label raises (never guessed)."""
    for key, text in SAMPLE_MODE_LABELS.items():
        if text == label:
            return key
    raise ValueError(f"unknown sample-mode label {label!r}")


# --- paired structures (exact field names/order pinned by the contract) ---------


@dataclass(frozen=True)
class PairedPoint:
    """One auditable pair: both legs OBSERVED, provenance untouched."""

    country_iso3: str
    x_period: str  # ISO; the X leg period (t-k for time_series, t for cross_section)
    y_period: str  # ISO; the Y leg period t
    x_value: float  # non-None (a pair exists only when BOTH legs are observed)
    y_value: float  # non-None
    x_unit: str
    y_unit: str
    x_vintage: str
    y_vintage: str
    x_evidence_label: str
    y_evidence_label: str
    x_quality_grade: str
    y_quality_grade: str
    x_transform: str
    y_transform: str
    lag_steps: int
    frequency: str
    mode: str
    aggregation: str | None
    x_aggregation_n: int | None  # observed members behind an aggregated X leg
    y_aggregation_n: int | None


@dataclass(frozen=True)
class PairExclusion:
    """One named reason a candidate pair did not become a point."""

    country_iso3: str
    y_period: str
    x_period: str | None  # the sought X period (None when not applicable)
    leg: str  # "x" | "y"
    reason: str  # one of EXCLUSION_REASONS
    detail: str  # human-readable, names the period/reason


@dataclass(frozen=True)
class PairSample:
    """The full auditable sample: points + exclusions + the settings used."""

    mode: str
    x_indicator: str
    y_indicator: str
    x_transform: str
    y_transform: str
    lag_steps: int
    frequency: str
    vintage_policy: str
    aggregation: str | None
    x_unit: str
    y_unit: str
    date_range: tuple[str, str] | None
    countries: tuple[str, ...]
    points: tuple[PairedPoint, ...]
    exclusions: tuple[PairExclusion, ...]
    matched_y_periods: tuple[str, ...]  # sorted Y periods with >= 1 pair


# --- catalog metadata (frequency/unit are catalog facts, never row guesses) -----

_CATALOG_BY_ID = {ind.indicator_id: ind for ind in CATALOG}


def _catalog_entry(indicator_id: str):
    entry = _CATALOG_BY_ID.get(indicator_id)
    if entry is None:
        raise ValueError(f"unknown indicator {indicator_id!r}")
    return entry


def indicator_frequency(indicator_id: str) -> str:
    """The catalog primary frequency; unknown indicator raises ValueError."""
    return _catalog_entry(indicator_id).frequency


def indicator_unit(indicator_id: str) -> str:
    """The catalog unit; unknown indicator raises ValueError."""
    return _catalog_entry(indicator_id).unit


def frequencies_compatible(x_freq: str, y_freq: str) -> bool:
    """Equal frequencies pair directly; anything else needs an aggregation."""
    return x_freq == y_freq


# --- documented aggregation (higher frequency -> annual, observed members only) -


def aggregate_annual_mean(observations: list[dict]) -> list[dict]:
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


def _observed_year_counts(
    latest: dict[tuple[str, str], dict],
) -> dict[tuple[str, int], int]:
    """(country, year) -> count of OBSERVED rows - the aggregation_n source."""
    counts: dict[tuple[str, int], int] = {}
    for (country, period), o in latest.items():
        key = (country, int(period[:4]))
        counts[key] = counts.get(key, 0) + (1 if o["value"] is not None else 0)
    return counts


# --- internal machinery (vintage resolution + transform BEFORE pairing) ---------


def _resolve_latest(observations: list[dict]) -> dict[tuple[str, str], dict]:
    """(country, period) -> the served row at MAX vintage (shared selector).

    Thin delegation to ``analysis.vintage.resolve_latest`` (R04/E4 - THE
    shared version selector, also behind ``indexing._resolve_latest``):
    strict > on the ISO vintage string WITHIN each indicator_id partition
    (different indicators are different series, never conflicts; the
    per-indicator winners project deterministically back to the (country,
    period) key); exact duplicates at the max vintage collapse to one;
    differing value/provenance raises ``conflicting_values`` and >1 source
    identity raises ``ambiguous_source`` (never first-wins, never a silent
    source choice). Well-formed single-source distinct-vintage inputs
    resolve exactly as before. The served record itself is kept -
    every field travels untouched.
    """
    return resolve_latest(observations)


def _transformed_leg(
    rows: list[dict], transform: str, frequency: str
) -> dict[str, dict]:
    """Period -> transformed leg record for one country's resolved rows.

    TRANSFORM BEFORE PAIRING (rule 5): the SeriesPoint list is built from
    the resolved rows (a NULL row keeps its reason, defaulting to
    "input_missing"), the selected transform runs on the WHOLE series,
    and outputs are keyed by EXACT period. ``kind`` separates the three
    ways a leg can fail: a raw NULL row (``*_missing``, the row's own
    reason) vs a transform that could not produce a value from an
    OBSERVED input (``transform_missing``, the transform's reason) - an
    absent period is ``*_no_record`` and never reaches this map.
    """
    rows = sorted(rows, key=lambda o: o["period"])
    points = [
        transforms.SeriesPoint(
            date.fromisoformat(o["period"]),
            o["value"],
            (o["missing_reason"] or "input_missing")
            if o["value"] is None
            else o["missing_reason"],
        )
        for o in rows
    ]
    if transform == "level":
        # Identity: the raw value as-is; missing stays missing.
        derived = [
            transforms.DerivedPoint(p.period, p.value, p.missing_reason, (p.period,))
            for p in points
        ]
    elif transform == "yoy":
        derived = transforms.yoy(points)
    else:  # pp_change (closed key, validated by the caller)
        derived = transforms.pp_change_series(points, FREQUENCY_STEP_MONTHS[frequency])

    leg: dict[str, dict] = {}
    for o, dp in zip(rows, derived, strict=True):
        if o["value"] is None:
            kind, reason = "raw_missing", o["missing_reason"] or "no reason recorded"
        elif dp.value is None:
            kind, reason = "transform_missing", dp.missing_reason
        else:
            kind, reason = "observed", None
        leg[o["period"]] = {
            "row": o,
            "value": dp.value,
            "kind": kind,
            "reason": reason,
        }
    return leg


def _legs_by_country(
    latest: dict[tuple[str, str], dict],
    transform: str,
    frequency: str,
    countries: tuple[str, ...],
) -> dict[str, dict[str, dict]]:
    """Per selected country: its transformed leg (empty when it has no rows)."""
    rows_by_country: dict[str, list[dict]] = {c: [] for c in countries}
    for (country, _period), o in latest.items():
        if country in rows_by_country:
            rows_by_country[country].append(o)
    return {
        c: _transformed_leg(rows, transform, frequency)
        for c, rows in rows_by_country.items()
    }


def _leg_failure(
    country: str,
    y_period: str,
    x_period: str | None,
    leg: str,
    entry: dict | None,
    transform: str,
) -> PairExclusion | None:
    """The exclusion for a failed leg, or None when the leg is observed.

    Closed reason mapping (rules 5/6): absent period -> ``{leg}_no_record``;
    raw NULL row -> ``{leg}_missing`` (the row's reason named); a transform
    that failed on an OBSERVED input -> ``transform_missing`` (the
    transform's missing_reason named).
    """
    if entry is not None and entry["kind"] == "observed":
        return None
    period = x_period if leg == "x" else y_period
    if entry is None:
        reason = f"{leg}_no_record"
        detail = f"no {leg.upper()} record at {period}"
    elif entry["kind"] == "raw_missing":
        reason = f"{leg}_missing"
        detail = f"{leg.upper()} value missing at {period}: {entry['reason']}"
    else:
        reason = "transform_missing"
        detail = f"{leg.upper()} {transform} missing at {period}: {entry['reason']}"
    return PairExclusion(country, y_period, x_period, leg, reason, detail)


# --- the auditable core ----------------------------------------------------------


def build_pair_sample(
    x_obs: list[dict],
    y_obs: list[dict],
    *,
    x_indicator: str,
    y_indicator: str,
    mode: str,
    lag_steps: int,
    x_transform: str,
    y_transform: str,
    date_range: tuple[str, str] | None = None,
    aggregation: str | None = None,
    country_order: list[str] | None = None,
) -> PairSample:
    """Build the paired sample: transforms first, exact-calendar pairing second.

    Rules (evidence/U07/contract.md, the auditable core):

    1. closed-key validation - unknown mode/transform/aggregation, a
       non-int or negative lag, or a reversed date_range raise ValueError;
    2. the pairing frequency is the shared frequency when compatible;
       otherwise ONLY ``annual_mean`` with an annual lower frequency and
       a monthly/quarterly higher frequency pairs (at "annual") - any
       other combination raises naming both frequencies (the caller
       renders the incompatible state BEFORE calling; this is a guard).
       With compatible frequencies no aggregation is applied;
    3. one vintage per (country, period) = MAX vintage, resolved BEFORE
       aggregation and pairing via the shared ``analysis.vintage``
       selector (duplicates never double-count; conflicting ties raise
       ``VintageConflictError``, never first-wins);
    4. countries = ``country_order`` when given (order kept, duplicates
       dropped) else the sorted union of countries present in BOTH
       inputs; date_range windows the Y periods (inclusive);
    5. transforms run on each country's full resolved series BEFORE any
       pairing, keyed by exact period;
    6. time_series: iterate the served period grid (union of the X and Y
       periods, so an absent Y leg is named too); at each in-range t the
       Y leg must be observed, then X is sought at EXACTLY
       ``_shift_months(t, -lag_steps * step)`` - k=0 pairs the same
       period, a gap breaks the pair (never a row-index shift);
    7. cross_section: lag forced to 0; pair at the latest COMMON observed
       transformed-Y period across the selected countries (within the
       window); none -> one ``no_common_period`` exclusion per country;
    8. points/exclusions sorted by (country_iso3, y_period, x_period);
       matched_y_periods = sorted distinct Y periods with >= 1 pair;
    9. missing is never zero-filled/interpolated; a pair requires BOTH
       legs observed; units/dates/vintage/evidence/quality travel
       untouched (an aggregated leg carries the aggregate's documented
       provenance and its observed-member count).
    """
    if mode not in SAMPLE_MODES:
        raise ValueError(f"unknown sample mode {mode!r}")
    if x_transform not in PAIR_TRANSFORMS:
        raise ValueError(f"unknown pair transform {x_transform!r}")
    if y_transform not in PAIR_TRANSFORMS:
        raise ValueError(f"unknown pair transform {y_transform!r}")
    if isinstance(lag_steps, bool) or not isinstance(lag_steps, int) or lag_steps < 0:
        raise ValueError(f"lag_steps must be an integer >= 0; got {lag_steps!r}")
    if aggregation not in (None, AGGREGATION_ANNUAL_MEAN):
        raise ValueError(f"unknown aggregation {aggregation!r}")
    window: tuple[str, str] | None = None
    if date_range is not None:
        start, end = date_range
        if date.fromisoformat(start) > date.fromisoformat(end):
            raise ValueError(f"date_range start {start!r} is after end {end!r}")
        window = (start, end)

    x_freq = indicator_frequency(x_indicator)
    y_freq = indicator_frequency(y_indicator)

    # Rule 2: the pairing frequency (the raise is a guard - the caller
    # renders the explicit incompatible-frequency state before calling).
    if frequencies_compatible(x_freq, y_freq):
        frequency = x_freq
        applied_aggregation = None
    elif aggregation == AGGREGATION_ANNUAL_MEAN and "annual" in (x_freq, y_freq):
        frequency = "annual"
        applied_aggregation = AGGREGATION_ANNUAL_MEAN
    else:
        raise ValueError(
            f"incompatible frequencies: {x_indicator} is {x_freq!r}, "
            f"{y_indicator} is {y_freq!r}; pairing requires compatible "
            "frequencies or the documented annual_mean aggregation "
            "(monthly/quarterly -> annual)"
        )

    # Rule 3: vintage resolution BEFORE aggregation/pairing.
    x_latest = _resolve_latest(x_obs)
    y_latest = _resolve_latest(y_obs)

    # Rule 2: aggregate the HIGHER-frequency side; the observed-member
    # count per (country, year) is disclosed on every pair of that leg.
    x_aggregated = applied_aggregation is not None and x_freq != "annual"
    y_aggregated = applied_aggregation is not None and y_freq != "annual"
    x_counts: dict[tuple[str, int], int] = {}
    y_counts: dict[tuple[str, int], int] = {}
    if x_aggregated:
        x_counts = _observed_year_counts(x_latest)
        x_latest = {
            (o["country_iso3"], o["period"]): o
            for o in aggregate_annual_mean(list(x_latest.values()))
        }
    if y_aggregated:
        y_counts = _observed_year_counts(y_latest)
        y_latest = {
            (o["country_iso3"], o["period"]): o
            for o in aggregate_annual_mean(list(y_latest.values()))
        }

    # Rule 4: country selection + the Y-period window.
    if country_order is not None:
        countries = tuple(dict.fromkeys(country_order))
    else:
        x_countries = {c for c, _ in x_latest}
        y_countries = {c for c, _ in y_latest}
        countries = tuple(sorted(x_countries & y_countries))

    # Rule 5: transform BEFORE pairing, per country, on exact period keys.
    x_legs = _legs_by_country(x_latest, x_transform, frequency, countries)
    y_legs = _legs_by_country(y_latest, y_transform, frequency, countries)

    # Rule 7: a cross-section has no time lag (documented, forced to 0).
    lag = 0 if mode == "cross_section" else lag_steps
    step_months = FREQUENCY_STEP_MONTHS[frequency]

    points: list[PairedPoint] = []
    exclusions: list[PairExclusion] = []

    def make_point(
        country: str, x_period: str, y_period: str, x_entry: dict, y_entry: dict
    ) -> PairedPoint:
        xr, yr = x_entry["row"], y_entry["row"]
        return PairedPoint(
            country_iso3=country,
            x_period=x_period,
            y_period=y_period,
            x_value=x_entry["value"],
            y_value=y_entry["value"],
            x_unit=xr["unit"],
            y_unit=yr["unit"],
            x_vintage=xr["vintage"],
            y_vintage=yr["vintage"],
            x_evidence_label=xr["evidence_label"],
            y_evidence_label=yr["evidence_label"],
            x_quality_grade=xr["quality_grade"],
            y_quality_grade=yr["quality_grade"],
            x_transform=x_transform,
            y_transform=y_transform,
            lag_steps=lag,
            frequency=frequency,
            mode=mode,
            aggregation=applied_aggregation,
            x_aggregation_n=(
                x_counts.get((country, int(x_period[:4]))) if x_aggregated else None
            ),
            y_aggregation_n=(
                y_counts.get((country, int(y_period[:4]))) if y_aggregated else None
            ),
        )

    def in_window(period: str) -> bool:
        return window is None or window[0] <= period <= window[1]

    if mode == "cross_section":
        # Rule 7: the latest COMMON observed transformed-Y period across
        # the selected countries (intersection; a country with none makes
        # it empty - never silently dropped).
        observed_y = {
            c: {
                p
                for p, e in y_legs[c].items()
                if e["kind"] == "observed" and in_window(p)
            }
            for c in countries
        }
        common = (
            set.intersection(*(observed_y[c] for c in countries))
            if countries
            else set()
        )
        if not common:
            detail = (
                "no common observed Y period across the selected countries "
                f"({', '.join(countries)})"
            )
            if window is not None:
                detail += f" within {window[0]}..{window[1]}"
            for c in countries:
                exclusions.append(
                    PairExclusion(c, "", None, "y", "no_common_period", detail)
                )
        else:
            t = max(common)
            for c in countries:
                x_entry = x_legs[c].get(t)
                failure = _leg_failure(c, t, t, "x", x_entry, x_transform)
                if failure is not None:
                    exclusions.append(failure)
                    continue
                points.append(make_point(c, t, t, x_entry, y_legs[c][t]))
    else:
        # Rule 6: the served period grid (union of X and Y periods, so a
        # period where the Y leg is absent is named, not silently skipped).
        for c in countries:
            x_leg, y_leg = x_legs[c], y_legs[c]
            for t in sorted(set(x_leg) | set(y_leg)):
                if not in_window(t):
                    exclusions.append(
                        PairExclusion(
                            c,
                            t,
                            None,
                            "y",
                            "out_of_range",
                            f"Y period {t} is outside the selected window "
                            f"{window[0]}..{window[1]}",
                        )
                    )
                    continue
                failure = _leg_failure(c, t, None, "y", y_leg.get(t), y_transform)
                if failure is not None:
                    exclusions.append(failure)
                    continue
                # EXACT calendar key via the S08 primitive - never a
                # row-index shift across a gap.
                x_period = transforms._shift_months(
                    date.fromisoformat(t), -lag * step_months
                ).isoformat()
                x_entry = x_leg.get(x_period)
                failure = _leg_failure(c, t, x_period, "x", x_entry, x_transform)
                if failure is not None:
                    exclusions.append(failure)
                    continue
                points.append(make_point(c, x_period, t, x_entry, y_leg[t]))

    # Rule 8: deterministic order + the matched-period span.
    points.sort(key=lambda p: (p.country_iso3, p.y_period, p.x_period))
    exclusions.sort(key=lambda e: (e.country_iso3, e.y_period, e.x_period or ""))
    return PairSample(
        mode=mode,
        x_indicator=x_indicator,
        y_indicator=y_indicator,
        x_transform=x_transform,
        y_transform=y_transform,
        lag_steps=lag,
        frequency=frequency,
        vintage_policy=VINTAGE_POLICY,
        aggregation=applied_aggregation,
        x_unit=indicator_unit(x_indicator),
        y_unit=indicator_unit(y_indicator),
        date_range=window,
        countries=countries,
        points=tuple(points),
        exclusions=tuple(exclusions),
        matched_y_periods=tuple(sorted({p.y_period for p in points})),
    )


# --- display/export shaping (one row per point; exclusions stay separate) -------

_PAIR_CSV_HEADER = (
    "country_iso3",
    "x_period",
    "y_period",
    "x_value",
    "y_value",
    "x_unit",
    "y_unit",
    "x_vintage",
    "y_vintage",
    "x_evidence_label",
    "y_evidence_label",
    "x_quality_grade",
    "y_quality_grade",
    "x_transform",
    "y_transform",
    "lag_steps",
    "frequency",
    "mode",
    "aggregation",
    "x_aggregation_n",
    "y_aggregation_n",
)


def pair_export_csv(sample: PairSample) -> str:
    """Long-format pairs CSV: ONE data row PER POINT (visible == exported).

    Exact pinned header; csv writer defaults (\\r\\n terminator,
    QUOTE_MINIMAL); values full-precision repr; aggregation and the
    aggregation counts are the empty string when None. NO exclusion rows
    here - exclusions are displayed separately; the pairs CSV is exactly
    the points.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_PAIR_CSV_HEADER)
    for p in sample.points:
        writer.writerow(
            [
                p.country_iso3,
                p.x_period,
                p.y_period,
                repr(p.x_value),
                repr(p.y_value),
                p.x_unit,
                p.y_unit,
                p.x_vintage,
                p.y_vintage,
                p.x_evidence_label,
                p.y_evidence_label,
                p.x_quality_grade,
                p.y_quality_grade,
                p.x_transform,
                p.y_transform,
                p.lag_steps,
                p.frequency,
                p.mode,
                p.aggregation if p.aggregation is not None else "",
                p.x_aggregation_n if p.x_aggregation_n is not None else "",
                p.y_aggregation_n if p.y_aggregation_n is not None else "",
            ]
        )
    return buf.getvalue()


def pair_matrix_rows(sample: PairSample) -> list[dict]:
    """Text-equivalent matched-dates table: one row per point, repr cells."""
    return [
        {
            "country_iso3": p.country_iso3,
            "x_period": p.x_period,
            "y_period": p.y_period,
            "x_value": _fmt_value(p.x_value, None),
            "y_value": _fmt_value(p.y_value, None),
            "x_unit": p.x_unit,
            "y_unit": p.y_unit,
            "x_vintage": p.x_vintage,
            "y_vintage": p.y_vintage,
            "x_evidence_label": p.x_evidence_label,
            "y_evidence_label": p.y_evidence_label,
            "x_quality_grade": p.x_quality_grade,
            "y_quality_grade": p.y_quality_grade,
        }
        for p in sample.points
    ]


def exclusion_rows(sample: PairSample) -> list[dict]:
    """One row per exclusion; an unapplicable period renders MISSING."""
    return [
        {
            "country_iso3": e.country_iso3,
            "y_period": e.y_period or MISSING,
            "x_period": e.x_period if e.x_period is not None else MISSING,
            "leg": e.leg,
            "reason": e.reason,
            "detail": e.detail,
        }
        for e in sample.exclusions
    ]


# --- presets (exact registry pinned by the contract) -----------------------------

PAIR_PRESETS = (
    {
        "key": "phillips",
        "label": "Phillips curve",
        "x_indicator": "unemployment_rate",
        "y_indicator": "cpi_inflation",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 0,
        "mode": "time_series",
        "aggregation": None,
        "description": (
            "Unemployment rate (X) vs consumer-price inflation (Y), within "
            "country, annual. A negative association is the classic Phillips "
            "curve; association is not causation."
        ),
    },
    {
        "key": "okun",
        "label": "Okun",
        "x_indicator": "gdp_real_growth",
        "y_indicator": "unemployment_rate",
        "x_transform": "level",
        "y_transform": "pp_change",
        "lag_steps": 0,
        "mode": "time_series",
        "aggregation": None,
        "description": (
            "Real GDP growth (X) vs the percentage-point change in "
            "unemployment (Y), within country, annual. Okun's law relates "
            "growth to falling unemployment; association is not causation."
        ),
    },
    {
        "key": "policy_rate",
        "label": "Policy rate",
        "x_indicator": "policy_rate",
        "y_indicator": "cpi_inflation",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 0,
        "mode": "time_series",
        "aggregation": "annual_mean",
        "description": (
            "Policy rate (X, monthly, USA) vs inflation (Y, annual, USA). "
            "Frequencies differ; a DOCUMENTED annual mean of the observed "
            "policy-rate months is applied (disclosed, never a raw "
            "observation). USA only."
        ),
    },
    {
        "key": "financial_inclusion",
        "label": "Financial inclusion",
        "x_indicator": "internet_users_pct",
        "y_indicator": "account_ownership_pct",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 0,
        "mode": "cross_section",
        "aggregation": None,
        "description": (
            "Internet use (X) vs account ownership (Y) across economies at "
            "one common observed period (cross-sectional, not a time "
            "series). Findex waves are sparse; uncovered economies are named."
        ),
    },
)


def preset_for_key(key: str) -> dict:
    """The preset dict for a registry key; unknown key raises ValueError."""
    for preset in PAIR_PRESETS:
        if preset["key"] == key:
            return preset
    raise ValueError(f"unknown pair preset key {key!r}")
