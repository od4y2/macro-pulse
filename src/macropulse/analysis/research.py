"""Unified research engine (unit R05, audit A3).

The computation cores of the U07 paired-sample engine (formerly
``views.pairing``) and the U08 regression engine (formerly
``views.regression``) live HERE, moved verbatim - identical definitions,
field names/order, signatures, closed vocabularies and pinned methodology
strings. The views modules are compatibility + display layers re-exporting
these names (object identity preserved); analysis NEVER imports views or
features.

One auditable pair per scatter point: X at t-k paired with Y at t
(positive k = X taken k frequency steps BEFORE Y). Everything here is a
deterministic function of the served observation records - no I/O, no
clock reads, no streamlit/plotly imports - so the engine tests as data.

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

Governance carried into the estimates:

- the covariance/assumption/sample-policy wording is PINNED verbatim in
  ``COVARIANCE_ESTIMATOR`` / ``OLS_ASSUMPTIONS`` / ``SAMPLE_POLICY`` (the
  frontend embeds them unchanged);
- undefined estimates are labeled through the closed ``FIT_STATUSES``
  vocabulary and suppressed (None), NEVER fabricated: no interval when
  df < 1, no correlation when a leg has zero variance;
- sums are compensated (``math.fsum``); the Student-t 97.5th percentile is
  computed from the regularized incomplete beta function (Lentz continued
  fraction + ``math.lgamma``) with bisection - no scipy;
- association is DESCRIPTIVE, never causation: time-series pairs are
  serially correlated and trending, and slope differences across windows
  are not a significance test (no causal claim anywhere).

The R05 typed surface (``ResearchRequest`` / ``compute_pair_research`` /
``PairResearch`` / ``research_manifest``) is THE one entry point: validate
-> optional complete-12 pre-filter (the rates-case basis, via the shared
``analysis.aggregation`` kernel) -> build the sample ONCE -> fit ONCE ->
collect aggregation/policy facts. ``sample_identity`` + the manifest are
deterministic (no clock reads) and tamper-evident: unknown values are
null, never fabricated.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date

import macropulse.analysis.aggregation as aggregation_kernel
from macropulse.analysis.aggregation import (
    POLICY_COMPLETE_12,
    POLICY_PARTIAL_OBSERVED,
    AnnualMean,
)
from macropulse.analysis.vintage import resolve_latest
from macropulse.catalog import CATALOG
from macropulse.metrics import transforms
from macropulse.metrics.transforms import FREQUENCY_STEP_MONTHS

# The display literal for a missing estimate. views.assembly.MISSING is the
# same closed string ("missing"); the note strings below are built with it
# byte-identically (a parity test pins the equality, so drift is impossible).
MISSING_TEXT = "missing"

# Re-export of the aggregation policy name (the rates-case complete basis).
ANNUAL_POLICY_COMPLETE = POLICY_COMPLETE_12

ALGORITHM_VERSION = "r05-research-v1"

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


# A two-economy time series is still one sequence of observations, not a
# panel. Keep the original country key for X. The separate Y key travels with
# both the sample and its points, including through lag and window checks.
# The subclasses leave the original dataclasses and v1 archives unchanged.
@dataclass(frozen=True)
class CrossCountryPoint(PairedPoint):
    y_country_iso3: str


@dataclass(frozen=True)
class CrossCountrySample(PairSample):
    y_country_iso3: str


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

    Thin delegation to the shared ``analysis.aggregation`` kernel
    (``aggregate_annual_rows``) - the frozen U07 observation-shaped
    projection, byte-identical: group by (country_iso3, calendar year of
    period); value = arithmetic mean of the OBSERVED (non-NULL) member
    values; missing members are NOT counted and NEVER filled. Output
    period = f"{year}-01-01"; unit unchanged; vintage = max CONTRIBUTOR
    vintage (observed members; with zero observed members, max member
    vintage - the year was still served); evidence_label = "real" iff
    EVERY contributing observed member is "real", else "excluded" (a
    synthetic or mixed aggregate is never laundered into real);
    quality_grade = "ungraded" (an aggregate is not individually graded -
    disclosed, never fabricated); missing_reason = None when valued,
    "no_observed_members" when the year has zero observed members (value
    None).

    Returns observation-shaped dicts (the template member's keys, the
    computed fields overridden) sorted by (country_iso3, period). Input
    is expected to be latest-vintage rows (one per country/period) -
    ``build_pair_sample`` resolves vintages BEFORE aggregating so a
    superseded vintage never double-counts in a mean. The observed
    contributor count is recoverable from the input rows;
    ``build_pair_sample`` records it as ``x_aggregation_n``.
    """
    return aggregation_kernel.aggregate_annual_rows(observations)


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
    sample, _facts, _x_latest, _y_latest = _build_pair_sample_core(
        x_obs,
        y_obs,
        x_indicator=x_indicator,
        y_indicator=y_indicator,
        mode=mode,
        lag_steps=lag_steps,
        x_transform=x_transform,
        y_transform=y_transform,
        date_range=date_range,
        aggregation=aggregation,
        country_order=country_order,
    )
    return sample


def _build_pair_sample_core(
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
    y_country: str | None = None,
) -> tuple[
    PairSample,
    tuple[AggregationFact, ...],
    dict[tuple[str, str], dict],
    dict[tuple[str, str], dict],
]:
    """The pairing core PLUS rich facts (the public signature stays frozen).

    Returns (sample, aggregation_facts, x_latest, y_latest): the same
    sample ``build_pair_sample`` returns, the AnnualMean-derived facts for
    every aggregated (leg, country, year) group (empty when no aggregation
    applied), and the latest-resolved rows BEFORE aggregation (the served
    rows behind each leg - the source disclosure). The sample itself is
    byte-identical to the frozen U07 projection.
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
    # The served rows behind each leg (pre-aggregation) - source disclosure.
    x_pre = x_latest
    y_pre = y_latest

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
    y_countries = (y_country,) if y_country else countries
    x_legs = _legs_by_country(x_latest, x_transform, frequency, countries)
    y_legs = _legs_by_country(y_latest, y_transform, frequency, y_countries)
    axis = {"y_country_iso3": y_country} if y_country else {}
    point_type = CrossCountryPoint if y_country else PairedPoint
    sample_type = CrossCountrySample if y_country else PairSample

    # Rule 7: a cross-section has no time lag (documented, forced to 0).
    lag = 0 if mode == "cross_section" else lag_steps
    step_months = FREQUENCY_STEP_MONTHS[frequency]

    points: list[PairedPoint] = []
    exclusions: list[PairExclusion] = []

    def make_point(
        country: str, x_period: str, y_period: str, x_entry: dict, y_entry: dict
    ) -> PairedPoint:
        xr, yr = x_entry["row"], y_entry["row"]
        return point_type(
            **axis,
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
                y_counts.get((y_country or country, int(y_period[:4])))
                if y_aggregated
                else None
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
            yc = y_country or c
            x_leg, y_leg = x_legs[c], y_legs[yc]
            for t in sorted(set(x_leg) | set(y_leg)):
                if not in_window(t):
                    exclusions.append(
                        PairExclusion(
                            yc,
                            t,
                            None,
                            "y",
                            "out_of_range",
                            f"Y period {t} is outside the selected window "
                            f"{window[0]}..{window[1]}",
                        )
                    )
                    continue
                failure = _leg_failure(yc, t, None, "y", y_leg.get(t), y_transform)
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
    sample = sample_type(
        **axis,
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

    # R05 rich facts: one AnnualMean per aggregated (leg, country, year),
    # from the SAME latest-resolved rows the aggregate was built from
    # (the shared kernel; identical mean/vintage/evidence semantics).
    facts: list[AggregationFact] = []
    if x_aggregated:
        x_means = aggregation_kernel.annual_means(
            list(x_pre.values()), countries, policy=POLICY_PARTIAL_OBSERVED
        )
        for country in countries:
            for year in sorted(x_means[country]):
                facts.append(_aggregation_fact("x", x_means[country][year]))
    if y_aggregated:
        y_means = aggregation_kernel.annual_means(
            list(y_pre.values()), y_countries, policy=POLICY_PARTIAL_OBSERVED
        )
        for country in y_countries:
            for year in sorted(y_means[country]):
                facts.append(_aggregation_fact("y", y_means[country][year]))
    return sample, tuple(facts), x_pre, y_pre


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


# =============================================================================
# The U08 regression engine (moved verbatim from views.regression)
# =============================================================================

# --- closed vocabularies + pinned methodology text (exact per the contract) -----

FIT_STATUSES = (
    "ok",  # n>=3, Sxx>0, Syy>0, df>=1: every estimate defined
    "insufficient_df",  # n==2, Sxx>0, Syy>0: slope/intercept/r/R² defined (R²=1),
    #   df==0 -> SE/CI suppressed (None), labeled
    "constant_x",  # n>=2, Sxx==0: slope/intercept/r/R²/SE/CI all None
    "constant_y",  # n>=2, Sxx>0, Syy==0: slope=0.0, intercept=mean(Y),
    #   r/R²/SE/CI None (zero Y variance -> correlation undefined)
    "insufficient_n",  # n==1: only n defined; everything else None
    "empty",  # n==0: only n defined; everything else None
)
CI_LEVEL = 0.95
COVARIANCE_ESTIMATOR = (
    "Sample covariance with the (n-1) denominator ( unbiased sample covariance ); "
    "Pearson product-moment r = cov(X,Y) / (s_X * s_Y) using the same (n-1) sample "
    "standard deviations. OLS slope = Sxy / Sxx with Sxy = sum((x-xbar)(y-ybar)), "
    "Sxx = sum((x-xbar)^2); intercept = ybar - slope*xbar."
)
OLS_ASSUMPTIONS = (
    "Classical linear model: linearity in parameters, exogeneity E[error|X]=0, "
    "homoskedastic errors, and no serial correlation for the slope standard error "
    "to be valid; the exact Student-t interval additionally assumes normally "
    "distributed errors. Time-series pairs are serially correlated and trending, "
    "so the standard error and interval are DESCRIPTIVE, not reliable inference. "
    "R² = 1 - SSE/SST (equals r² for simple OLS with intercept)."
)
SAMPLE_POLICY = (
    "The U07 paired sample: both legs observed, one max-vintage row per "
    "(country, period), transforms applied before pairing on exact calendar keys; "
    "missing legs are excluded, never zero-filled or interpolated. n is the number "
    "of pairs. Window membership is by the Y observation year (inclusive)."
)

# Human-readable status explanations: closed per status (deterministic text).
_STATUS_NOTES = {
    "ok": (
        "ok: n>=3 with both X and Y varying; slope, intercept, Pearson r, R², "
        "SE and the 95% Student-t slope interval are defined. The interval is "
        "descriptive (time-series pairs are serially correlated and trending); "
        "association is not causation."
    ),
    "insufficient_df": (
        "insufficient_df: n=2 gives df=0; slope, intercept, r and R² are "
        f"defined (R²=1) but SE and the 95% slope interval are {MISSING_TEXT} "
        "(suppressed, never fabricated)."
    ),
    "constant_x": (
        "constant_x: X has zero variance (Sxx=0); slope, intercept, r, R², "
        f"SE and the 95% slope interval are all {MISSING_TEXT}."
    ),
    "constant_y": (
        "constant_y: Y has zero variance (Syy=0); slope=0.0 and "
        f"intercept=mean(Y), but r, R², SE and the 95% slope interval are {MISSING_TEXT} "
        "(zero Y variance makes correlation undefined)."
    ),
    "insufficient_n": (
        f"insufficient_n: n=1; only n is defined, every estimate is {MISSING_TEXT}."
    ),
    "empty": (
        f"empty: n=0; the paired sample has no points, every estimate is {MISSING_TEXT}."
    ),
}
_PERFECT_FIT_NOTE = (
    "ok: perfect fit (SSE=0); SE=0 and the 95% slope interval is degenerate "
    "at the slope. The line passes through every pair exactly."
)


# --- frozen structures (exact field names/order pinned by the contract) ---------


@dataclass(frozen=True)
class RegressionFit:
    """One auditable OLS fit; undefined estimates are None, never invented."""

    n: int
    status: str  # one of FIT_STATUSES
    slope: float | None
    intercept: float | None
    pearson_r: float | None
    r_squared: float | None
    slope_std_err: float | None
    slope_ci_low: float | None
    slope_ci_high: float | None
    df: int  # max(n-2, 0)
    ci_level: float  # CI_LEVEL (0.95)
    x_mean: float | None  # None when n==0
    y_mean: float | None
    sxx: float | None  # None when n<2
    syy: float | None
    sse: float | None  # residual SS; None when slope undefined
    note: str  # human-readable status explanation (closed per status)


@dataclass(frozen=True)
class Window:
    """One historical window; end_year None == "latest" (max Y year)."""

    label: str  # e.g. "1990-2007" (ASCII hyphen; display may en-dash)
    start_year: int
    end_year: int | None  # None == "latest" (resolve to max Y year in sample)


@dataclass(frozen=True)
class WindowFit:
    """A window's fit plus its nominal vs ACTUAL coverage (never assumed)."""

    window: Window
    nominal_start_year: int
    nominal_end_year: int | None  # the requested end (None == latest)
    resolved_end_year: int | None  # latest -> max Y year; None when sample empty
    actual_start_year: int | None  # min Y year with a pair inside the window
    actual_end_year: int | None  # max Y year with a pair inside the window
    fit: RegressionFit


# --- Student-t 97.5th percentile via the regularized incomplete beta ------------

_BETA_EPS = 1e-14
_BETA_FPMIN = 1e-300
_BETA_MAXIT = 500


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta (modified Lentz method)."""
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < _BETA_FPMIN:
        d = _BETA_FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, _BETA_MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < _BETA_FPMIN:
            d = _BETA_FPMIN
        c = 1.0 + aa / c
        if abs(c) < _BETA_FPMIN:
            c = _BETA_FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < _BETA_FPMIN:
            d = _BETA_FPMIN
        c = 1.0 + aa / c
        if abs(c) < _BETA_FPMIN:
            c = _BETA_FPMIN
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < _BETA_EPS:
            return h
    raise RuntimeError("incomplete-beta continued fraction did not converge")


def _betai(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b) (lgamma prefactor + Lentz CF)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_bt = (
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log1p(-x)
    )
    bt = math.exp(log_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def student_t_ppf_975(df: int) -> float:
    """Two-sided 95% Student-t critical value = the 97.5th percentile of t_df.

    df must be an integer >= 1 (df<=0 or non-int raises ValueError). Inverts
    CDF(t) = 1 - 0.5*I_{df/(df+t^2)}(df/2, 1/2) = 0.975 by bisection, with the
    regularized incomplete beta computed from a Lentz continued fraction and
    math.lgamma (NO scipy). Deterministic; agrees with the published
    constants within 1e-6 (pinned in tests/test_regression.py).
    """
    if isinstance(df, bool) or not isinstance(df, int) or df < 1:
        raise ValueError(f"df must be an integer >= 1; got {df!r}")
    a = df / 2.0
    b = 0.5

    def cdf(t: float) -> float:
        return 1.0 - 0.5 * _betai(a, b, df / (df + t * t))

    lo = 0.0
    hi = 1.0
    while cdf(hi) < 0.975:
        hi *= 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid == lo or mid == hi:
            break
        if cdf(mid) < 0.975:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# --- the OLS engine (compensated sums; closed status precedence) ----------------


def fit_ols(xs: Sequence[float], ys: Sequence[float]) -> RegressionFit:
    """OLS of Y on X WITH an intercept; Pearson r, R², SE and the 95% CI.

    len(xs)!=len(ys) raises ValueError. Status precedence (closed):
    n==0 -> empty; n==1 -> insufficient_n; n>=2 with Sxx==0 -> constant_x;
    else Syy==0 -> constant_y (slope 0.0, intercept mean(Y)); else df==0
    (n==2) -> insufficient_df (r=sign(slope)*1.0, R²=1.0, SE/CI None);
    else ok. A perfect fit (SSE==0, n>=3) keeps status ok with SE=0 and the
    degenerate interval [slope, slope]; an interval is NEVER produced when
    df < 1. All sums use math.fsum (compensated).
    """
    if len(xs) != len(ys):
        raise ValueError(
            f"xs and ys must have equal lengths; got {len(xs)} and {len(ys)}"
        )
    n = len(xs)
    df = max(n - 2, 0)
    x_mean = math.fsum(xs) / n if n else None
    y_mean = math.fsum(ys) / n if n else None
    sxx: float | None = None
    syy: float | None = None
    sse: float | None = None
    slope: float | None = None
    intercept: float | None = None
    pearson_r: float | None = None
    r_squared: float | None = None
    slope_std_err: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None

    if n == 0:
        status = "empty"
    elif n == 1:
        status = "insufficient_n"
    else:
        dx = [x - x_mean for x in xs]
        dy = [y - y_mean for y in ys]
        sxx = math.fsum(d * d for d in dx)
        syy = math.fsum(d * d for d in dy)
        sxy = math.fsum(u * v for u, v in zip(dx, dy, strict=True))
        if sxx == 0.0:
            status = "constant_x"
        elif syy == 0.0:
            status = "constant_y"
            slope = 0.0
            intercept = y_mean
            # Residuals are identically zero: every y equals mean(Y).
            sse = math.fsum((y - y_mean) ** 2 for y in ys)
        else:
            slope = sxy / sxx
            intercept = y_mean - slope * x_mean
            sse = math.fsum(
                (y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys, strict=True)
            )
            if df == 0:
                status = "insufficient_df"
                pearson_r = math.copysign(1.0, slope)
                r_squared = 1.0
            else:
                status = "ok"
                pearson_r = sxy / math.sqrt(sxx * syy)
                r_squared = 1.0 - sse / syy
                slope_std_err = math.sqrt(sse / df) / math.sqrt(sxx)
                t_crit = student_t_ppf_975(df)
                ci_low = slope - t_crit * slope_std_err
                ci_high = slope + t_crit * slope_std_err

    note = _PERFECT_FIT_NOTE if status == "ok" and sse == 0.0 else _STATUS_NOTES[status]
    return RegressionFit(
        n=n,
        status=status,
        slope=slope,
        intercept=intercept,
        pearson_r=pearson_r,
        r_squared=r_squared,
        slope_std_err=slope_std_err,
        slope_ci_low=ci_low,
        slope_ci_high=ci_high,
        df=df,
        ci_level=CI_LEVEL,
        x_mean=x_mean,
        y_mean=y_mean,
        sxx=sxx,
        syy=syy,
        sse=sse,
        note=note,
    )


def fit_sample(sample: PairSample) -> RegressionFit:
    """Fit the U07 paired values in sample order; metadata stays untouched."""
    xs = [p.x_value for p in sample.points]
    ys = [p.y_value for p in sample.points]
    return fit_ols(xs, ys)


def fitted_line(
    fit: RegressionFit, x_values: Sequence[float]
) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """Overlay endpoints ((xmin, yhat(xmin)), (xmax, yhat(xmax))), or None.

    Defined only when slope AND intercept are not None and x_values is
    non-empty; yhat(x) = intercept + slope*x. The frontend draws this as an
    annotation trace over the unchanged U07 markers.
    """
    if fit.slope is None or fit.intercept is None or len(x_values) == 0:
        return None
    x_min = min(x_values)
    x_max = max(x_values)
    return (
        (x_min, fit.intercept + fit.slope * x_min),
        (x_max, fit.intercept + fit.slope * x_max),
    )


# --- editable historical-window comparison (annual within-country only) ---------


def default_windows() -> tuple[Window, ...]:
    """The pinned default windows (the third runs to the latest Y year)."""
    return (
        Window("1990-2007", 1990, 2007),
        Window("2008-2019", 2008, 2019),
        Window("2020-latest", 2020, None),
    )


def compare_windows(
    sample: PairSample, windows: Sequence[Window]
) -> tuple[WindowFit, ...]:
    """Fit each window's Y-year subset; report nominal AND actual coverage.

    GUARD: window comparison requires compatible ANNUAL within-country data
    (frequency=="annual" AND mode=="time_series"); anything else raises
    ValueError naming frequency+mode (the caller renders the unavailable
    state BEFORE calling, mirroring U07's incompatible-frequency guard).
    Each window is validated (int years; start<=end when end is not None).
    Membership is by int(p.y_period[:4]) in [start, resolved_end] inclusive;
    end_year None resolves to the max Y year across the sample (None when
    empty). One WindowFit per window, in order; an empty subset is the empty
    fit with coverage None - never a fabricated estimate.
    """
    if sample.frequency != "annual" or sample.mode != "time_series":
        raise ValueError(
            "window comparison requires frequency 'annual' and mode "
            f"'time_series'; got frequency={sample.frequency!r}, "
            f"mode={sample.mode!r}"
        )
    years = [int(p.y_period[:4]) for p in sample.points]
    latest_year = max(years) if years else None
    out: list[WindowFit] = []
    for window in windows:
        if isinstance(window.start_year, bool) or not isinstance(
            window.start_year, int
        ):
            raise ValueError(  # noqa: TRY004 - contract pins ValueError here
                f"window {window.label!r} start_year must be an int; "
                f"got {window.start_year!r}"
            )
        if window.end_year is not None and (
            isinstance(window.end_year, bool) or not isinstance(window.end_year, int)
        ):
            raise ValueError(
                f"window {window.label!r} end_year must be an int or None; "
                f"got {window.end_year!r}"
            )
        if window.end_year is not None and window.start_year > window.end_year:
            raise ValueError(
                f"window {window.label!r} is reversed: start_year "
                f"{window.start_year} > end_year {window.end_year}"
            )
        resolved_end = window.end_year if window.end_year is not None else latest_year
        if resolved_end is None:
            subset: list[PairedPoint] = []
            subset_years: list[int] = []
        else:
            members = [
                (p, year)
                for p, year in zip(sample.points, years, strict=True)
                if window.start_year <= year <= resolved_end
            ]
            subset = [p for p, _year in members]
            subset_years = [year for _p, year in members]
        fit = fit_ols([p.x_value for p in subset], [p.y_value for p in subset])
        out.append(
            WindowFit(
                window=window,
                nominal_start_year=window.start_year,
                nominal_end_year=window.end_year,
                resolved_end_year=resolved_end,
                actual_start_year=min(subset_years) if subset_years else None,
                actual_end_year=max(subset_years) if subset_years else None,
                fit=fit,
            )
        )
    return tuple(out)


# =============================================================================
# R05 typed unified surface (the ONE entry point + the reproducible manifest)
# =============================================================================


@dataclass(frozen=True)
class ResearchRequest:
    """One validated research request (the canonical parameter source).

    ``country_order`` is deduped, selection order kept (an empty tuple
    means no explicit selection - the sample builder then uses the sorted
    union of countries present in BOTH inputs). ``annual_policy`` is the
    closed None | "complete_12" annual basis selector: None keeps the
    documented partial-observed bridge (the lab policy_rate preset); the
    rates CASE passes "complete_12" (all 12 months observed, never
    partial-averaged).
    """

    x_indicator: str
    y_indicator: str
    mode: str
    lag_steps: int
    x_transform: str
    y_transform: str
    date_range: tuple[str, str] | None
    aggregation: str | None
    country_order: tuple[str, ...]
    annual_policy: str | None


@dataclass(frozen=True)
class CrossCountryRequest(ResearchRequest):
    """Match one ordered pair of distinct economies by calendar period."""

    y_country_iso3: str

    def __post_init__(self):
        if (
            self.mode != "time_series"
            or len(self.country_order) != 1
            or not self.y_country_iso3
            or self.y_country_iso3 == self.country_order[0]
        ):
            raise ValueError("Expected one distinct economy per time-series axis")


@dataclass(frozen=True)
class AggregationFact:
    """One aggregated (leg, country, year): the disclosed annual-mean facts."""

    leg: str  # "x" | "y"
    country_iso3: str
    year: int
    expected_months: int
    observed_months: int
    periods: tuple[str, ...]
    missing_months: tuple[int, ...]
    vintage: str
    evidence_label: str
    quality_grade: str
    latest_verified_availability: str | None
    availability_unknown_reason: str | None


@dataclass(frozen=True)
class IncompleteYear:
    """One EXCLUDED incomplete year under the complete-12 basis (named, never silent)."""

    country_iso3: str
    year: int
    observed_months: int
    missing_months: tuple[int, ...]


@dataclass(frozen=True)
class AnnualPolicyFacts:
    """The complete-12 basis facts: complete years + named incomplete years.

    ``complete_years`` is (country, years) in selection order (years
    ascending); ``incomplete_years`` names every year with SOME observed
    months but fewer than 12 (a zero-observed year is not listed - nothing
    was observed to compare).
    """

    policy: str
    complete_years: tuple[tuple[str, tuple[int, ...]], ...]
    incomplete_years: tuple[IncompleteYear, ...]


@dataclass(frozen=True)
class PairResearch:
    """The ONE computation result: request + sample + fit + disclosed facts.

    ``x_sources``/``y_sources`` are the canonical-JSON sorted unique served
    source dicts behind each leg (the latest-resolved rows). The sample is
    built ONCE and the fit computed ONCE - no duplicate fitting, no
    divergent projection.
    """

    request: ResearchRequest
    sample: PairSample
    fit: RegressionFit
    x_sources: tuple[str, ...]
    y_sources: tuple[str, ...]
    aggregation_facts: tuple[AggregationFact, ...]
    annual_policy_facts: AnnualPolicyFacts | None


def request_from_preset(
    preset_key: str,
    *,
    lag_steps: int | None = None,
    date_range: tuple[str, str] | None = None,
    country_order: list[str] | None = None,
    aggregation: str | None = None,
    annual_policy: str | None = None,
) -> ResearchRequest:
    """The SINGLE parameter-mapping site: preset registry + overrides -> request.

    The preset supplies x/y indicator, mode, transforms and the default
    lag/aggregation; an explicit override wins (None means "use the
    preset default" for lag_steps/aggregation). ``annual_policy`` defaults
    to None - the lab policy_rate preset stays the partial-observed
    bridge (NO complete-year filter); the rates CASE passes
    "complete_12". Unknown preset key or annual policy raises ValueError
    (closed vocabularies, never guessed).
    """
    preset = preset_for_key(preset_key)
    if annual_policy not in (None, ANNUAL_POLICY_COMPLETE):
        raise ValueError(f"unknown annual policy {annual_policy!r}")
    return ResearchRequest(
        x_indicator=preset["x_indicator"],
        y_indicator=preset["y_indicator"],
        mode=preset["mode"],
        lag_steps=preset["lag_steps"] if lag_steps is None else lag_steps,
        x_transform=preset["x_transform"],
        y_transform=preset["y_transform"],
        date_range=None if date_range is None else tuple(date_range),
        aggregation=preset["aggregation"] if aggregation is None else aggregation,
        country_order=(
            tuple(dict.fromkeys(country_order)) if country_order is not None else ()
        ),
        annual_policy=annual_policy,
    )


def _aggregation_fact(leg: str, mean: AnnualMean) -> AggregationFact:
    """Project one kernel AnnualMean onto the typed (leg, country, year) fact."""
    return AggregationFact(
        leg=leg,
        country_iso3=mean.country_iso3,
        year=mean.year,
        expected_months=mean.expected_months,
        observed_months=mean.observed_months,
        periods=mean.periods,
        missing_months=mean.missing_months,
        vintage=mean.vintage,
        evidence_label=mean.evidence_label,
        quality_grade=mean.quality_grade,
        latest_verified_availability=mean.latest_verified_availability,
        availability_unknown_reason=mean.availability_unknown_reason,
    )


def _complete_year_side(
    rows: list[dict], indicator_id: str, countries: list[str]
) -> tuple[list[dict], dict[str, tuple[int, ...]] | None, list[IncompleteYear] | None]:
    """The rates-case complete-year pre-filter for ONE monthly side.

    EXACTLY the ``build_rates_result`` semantics: ``complete_year_means``
    (via the shared kernel) resolves the monthly rows per country, and
    only rows whose calendar year is complete for their country are kept
    (a partial year is excluded, never partial-averaged). A non-monthly
    side is returned UNFILTERED (None facts - nothing to filter). Also
    names the incomplete years (0 < observed < 12), mirroring
    ``annual_incompatible_coverage``.
    """
    if indicator_frequency(indicator_id) != "monthly":
        return rows, None, None
    means = aggregation_kernel.annual_means(rows, countries, policy=POLICY_COMPLETE_12)
    filtered = [
        o for o in rows if int(o["period"][:4]) in means.get(o["country_iso3"], {})
    ]
    complete = {c: tuple(sorted(means[c])) for c in countries}
    resolved = aggregation_kernel.resolve_monthly(rows, countries)
    incomplete: list[IncompleteYear] = []
    for country in countries:
        months = resolved[country]
        for year in sorted({y for y, _ in months}):
            observed = [
                m
                for m in range(1, aggregation_kernel.EXPECTED_MONTHS + 1)
                if (year, m) in months and months[(year, m)]["value"] is not None
            ]
            if 0 < len(observed) < aggregation_kernel.EXPECTED_MONTHS:
                incomplete.append(
                    IncompleteYear(
                        country_iso3=country,
                        year=year,
                        observed_months=len(observed),
                        missing_months=tuple(
                            m
                            for m in range(1, aggregation_kernel.EXPECTED_MONTHS + 1)
                            if m not in observed
                        ),
                    )
                )
    return filtered, complete, incomplete


def _merge_policy_facts(
    countries: list[str],
    x_complete: dict[str, tuple[int, ...]] | None,
    x_incomplete: list[IncompleteYear] | None,
    y_complete: dict[str, tuple[int, ...]] | None,
    y_incomplete: list[IncompleteYear] | None,
) -> AnnualPolicyFacts:
    """Combine the monthly side(s)' complete-year facts (selection order).

    With ONE monthly side (the documented rates shape) this is exactly
    that side's complete/incomplete years. With two monthly sides a year
    is complete only when complete for BOTH (intersection); incomplete
    years are named once per (country, year), X before Y.
    """
    complete_years: list[tuple[str, tuple[int, ...]]] = []
    for country in countries:
        years: set[int] | None = None
        for leg_complete in (x_complete, y_complete):
            if leg_complete is None:
                continue
            leg_years = set(leg_complete[country])
            years = leg_years if years is None else years & leg_years
        complete_years.append(
            (country, tuple(sorted(years)) if years is not None else ())
        )
    incomplete: list[IncompleteYear] = []
    seen: set[tuple[str, int]] = set()
    for leg_incomplete in (x_incomplete, y_incomplete):
        if leg_incomplete is None:
            continue
        for item in leg_incomplete:
            key = (item.country_iso3, item.year)
            if key not in seen:
                seen.add(key)
                incomplete.append(item)
    return AnnualPolicyFacts(
        policy=ANNUAL_POLICY_COMPLETE,
        complete_years=tuple(complete_years),
        incomplete_years=tuple(incomplete),
    )


def compute_pair_research(
    request: ResearchRequest, x_obs: list[dict], y_obs: list[dict]
) -> PairResearch:
    """THE one entry point: validate -> pre-filter -> sample ONCE -> fit ONCE.

    (1) validate the closed annual policy (the sample builder validates
    mode/transforms/lag/aggregation/date_range and the frequency guard);
    (2) when annual_policy == "complete_12", pre-filter the monthly
    side(s) to complete calendar years EXACTLY as build_rates_result does
    today (complete_year_means semantics via the shared kernel; keep only
    rows whose year is complete for that country); (3) build_pair_sample;
    (4) fit_sample ONCE; (5) collect the aggregation facts for aggregated
    legs + the annual policy facts. Incompatible frequencies WITHOUT the
    documented annual_mean bridge raise ValueError (the guard, as today).
    """
    if request.annual_policy not in (None, ANNUAL_POLICY_COMPLETE):
        raise ValueError(f"unknown annual policy {request.annual_policy!r}")
    countries = list(dict.fromkeys(request.country_order))
    y_country = (
        request.y_country_iso3 if isinstance(request, CrossCountryRequest) else None
    )
    x_rows = x_obs
    y_rows = y_obs
    if y_country:
        x_rows = [o for o in x_obs if o["country_iso3"] == countries[0]]
        y_rows = [o for o in y_obs if o["country_iso3"] == y_country]
    policy_facts: AnnualPolicyFacts | None = None
    if request.annual_policy == ANNUAL_POLICY_COMPLETE:
        selection = countries + [y_country] if y_country else countries
        if not selection:
            # No explicit selection: mirror the sample builder's sorted
            # union of countries present in BOTH inputs.
            selection = sorted(
                {o["country_iso3"] for o in x_obs} & {o["country_iso3"] for o in y_obs}
            )
        x_rows, x_complete, x_incomplete = _complete_year_side(
            x_rows, request.x_indicator, selection
        )
        y_rows, y_complete, y_incomplete = _complete_year_side(
            y_rows, request.y_indicator, selection
        )
        policy_facts = _merge_policy_facts(
            selection, x_complete, x_incomplete, y_complete, y_incomplete
        )
    sample, aggregation_facts, x_latest, y_latest = _build_pair_sample_core(
        x_rows,
        y_rows,
        x_indicator=request.x_indicator,
        y_indicator=request.y_indicator,
        mode=request.mode,
        lag_steps=request.lag_steps,
        x_transform=request.x_transform,
        y_transform=request.y_transform,
        date_range=request.date_range,
        aggregation=request.aggregation,
        country_order=countries if countries else None,
        y_country=y_country,
    )
    fit = fit_sample(sample)
    return PairResearch(
        request=request,
        sample=sample,
        fit=fit,
        x_sources=_served_sources(x_latest),
        y_sources=_served_sources(y_latest),
        aggregation_facts=aggregation_facts,
        annual_policy_facts=policy_facts,
    )


def _served_sources(latest: dict[tuple[str, str], dict]) -> tuple[str, ...]:
    """Canonical-JSON sorted unique served source dicts behind one leg."""
    return tuple(
        sorted(
            {
                canonical_json(row["source"])
                for row in latest.values()
                if isinstance(row.get("source"), dict)
            }
        )
    )


# --- canonical serialization + the tamper-evident sample identity ---------------


def canonical_json(value: object) -> str:
    """Deterministic canonical JSON: sorted keys, UTF-8, compact, finite.

    json.dumps(sort_keys=True, ensure_ascii=False, allow_nan=False,
    separators=(",", ":")) - ISO date strings stay strings; finite floats
    round-trip EXACTLY (Python repr shortest round-trip); NaN/Infinity
    raise (never serialized).
    """
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )


def _sample_parameters(sample: PairSample) -> dict:
    """The canonical identity parameters of a sample (the pinned key set)."""
    return {
        "mode": sample.mode,
        "x_indicator": sample.x_indicator,
        "y_indicator": sample.y_indicator,
        "x_transform": sample.x_transform,
        "y_transform": sample.y_transform,
        "lag_steps": sample.lag_steps,
        "frequency": sample.frequency,
        "vintage_policy": sample.vintage_policy,
        "aggregation": sample.aggregation,
        "x_unit": sample.x_unit,
        "y_unit": sample.y_unit,
        "date_range": list(sample.date_range)
        if sample.date_range is not None
        else None,
        "countries": list(sample.countries),
        **(
            {"y_country_iso3": sample.y_country_iso3}
            if isinstance(sample, CrossCountrySample)
            else {}
        ),
    }


def _ordered_rows(sample: PairSample) -> list[dict]:
    """Full 21-field point dicts in canonical (country, y_period, x_period) order."""
    return sorted(
        (asdict(p) for p in sample.points),
        key=lambda d: (d["country_iso3"], d["y_period"], d["x_period"]),
    )


def sample_identity(sample: PairSample) -> str:
    """sha256 hex of the canonical parameters + ordered-rows structure.

    Tamper-evident and shuffle-invariant: the rows are the full 21-field
    point dicts in canonical (country_iso3, y_period, x_period) order, so
    any input permutation yields the identical identity; changing a
    value, a parameter or a row changes it.
    """
    payload = {"parameters": _sample_parameters(sample), "rows": _ordered_rows(sample)}
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def research_manifest(
    sample: PairSample,
    fit: RegressionFit,
    *,
    window_fits: Sequence[WindowFit] = (),
    aggregation_facts: Sequence[AggregationFact] = (),
    annual_policy_facts: AnnualPolicyFacts | None = None,
    x_sources: Sequence[str] = (),
    y_sources: Sequence[str] = (),
    snapshot: str | None = None,
    code_sha: str | None = None,
    pairs_csv_sha256: str | None = None,
    regression_csv_sha256: str | None = None,
) -> dict:
    """The deterministic research manifest (NO clock reads; unknown -> null).

    Reconstruction contract: manifest rows + parameters rebuild the
    PairSample whose ``pair_export_csv`` bytes equal the original; the
    manifest fit (+ windows) rebuilds the ``regression_export_csv`` bytes;
    recomputing ``sample_identity`` from the manifest rows + parameters
    equals the recorded ``sample_id`` (tamper-evident). The CSV hashes are
    recorded SEPARATELY from code_sha; unknown values are null, NEVER
    fabricated.
    """
    parameters = _sample_parameters(sample)
    parameters["annual_policy"] = (
        annual_policy_facts.policy if annual_policy_facts is not None else None
    )
    manifest = {
        "manifest_version": 2 if isinstance(sample, CrossCountrySample) else 1,
        "algorithm_version": ALGORITHM_VERSION,
        "sample_id": sample_identity(sample),
        "indicators": {
            "x": {
                "indicator_id": sample.x_indicator,
                "unit": sample.x_unit,
                "sources": sorted(set(x_sources)),
            },
            "y": {
                "indicator_id": sample.y_indicator,
                "unit": sample.y_unit,
                "sources": sorted(set(y_sources)),
            },
        },
        "parameters": parameters,
        "rows": _ordered_rows(sample),
        "exclusions": [asdict(e) for e in sample.exclusions],
        "matched_y_periods": list(sample.matched_y_periods),
        "fit": asdict(fit),
        "windows": [asdict(w) for w in window_fits],
        "aggregation": [asdict(f) for f in aggregation_facts],
        "annual_policy": (
            asdict(annual_policy_facts) if annual_policy_facts is not None else None
        ),
        "snapshot": snapshot,
        "code_sha": code_sha,
        "csv_sha256": {
            "pairs": pairs_csv_sha256,
            "regression": regression_csv_sha256,
        },
    }

    # Hash the recorded research specification, not execution time, output
    # formatting or fitted coefficients. Sample ID already binds ordered rows.
    # Unknown provenance remains null/empty: a digest does not certify it.
    specification = {
        key: manifest[key]
        for key in (
            "algorithm_version",
            "sample_id",
            "parameters",
            "indicators",
            "annual_policy",
            "snapshot",
            "code_sha",
        )
    }
    for key in ("aggregation", "exclusions"):
        specification[key] = sorted(manifest[key], key=canonical_json)
    specification["windows"] = [
        {k: v for k, v in window.items() if k != "fit"}
        for window in manifest["windows"]
    ]
    manifest["research_run_id"] = hashlib.sha256(
        canonical_json(specification).encode("utf-8")
    ).hexdigest()
    return manifest


def manifest_json(manifest: dict) -> str:
    """The canonical-JSON text of a research manifest (deterministic bytes)."""
    return canonical_json(manifest)
