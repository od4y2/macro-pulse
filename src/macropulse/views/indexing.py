"""Indexed comparison view-model builders (unit U06).

I(t) = 100 × X(t) / X(base): ONE common base period for every selected
country, so the curves answer RQ2's growth-path question on a shared
reference. Everything here is a deterministic function of the served
(latest-vintage, one-indicator) observation records - no I/O, no clock
reads, no streamlit/plotly imports - so the indexed mode tests as data,
like the rest of the view layer.

Governance carried into the indexed structures:

- eligibility is a closed, catalog-anchored registry: an indicator is
  indexable iff it is in CATALOG and not in INDEX_EXCLUSIONS (growth
  rates, labor-market rates and the policy rate are excluded - relative
  change of a rate misleads). A test pins the partition covers CATALOG
  in BOTH directions, so a new catalog indicator must be classified;
- a base period is eligible iff EVERY selected country has an observed,
  STRICTLY POSITIVE latest-vintage value there - a zero, negative or
  missing base can never produce a curve. Near-zero positive bases are
  eligible and disclosed at full precision, never suppressed;
- I(base) = 100.0 EXACTLY by definition (special-cased: 100.0*x/x is not
  always exactly 100.0 in IEEE754, e.g. x = 0.464);
- values are full precision - no rounding in any data path (rounding is
  a display-time decision only); raw values and provenance (vintage,
  evidence label, quality grade, missing reason) travel UNTOUCHED;
- a missing raw value stays None indexed - never zero-filled, never
  interpolated; the observed structure (gaps, isolated points, bridge
  pairs) is invariant under indexing, so the U04.1 display modes work
  unchanged on indexed ys;
- duplicate (country, period) rows resolve by MAX vintage via the shared
  ``analysis.vintage.resolve_latest`` selector (R04/E4, the same selector
  behind ``pairing._resolve_latest``): rows are partitioned by indicator_id
  (different series never conflict), exact duplicates collapse, conflicting
  records WITHIN an indicator raise ``VintageConflictError`` (never
  first-wins). ``assembly.latest_observed_by_country`` keeps its own legacy
  resolution (a documented residual outside the E4 crosswalk).
"""

from __future__ import annotations

import csv
import io

from macropulse.analysis.vintage import resolve_latest
from macropulse.catalog import CATALOG
from macropulse.views.assembly import (
    MISSING,
    _fmt_value,
    common_observed_periods,
)

# --- eligibility registry (closed, catalog-anchored; U06 design decision 2) ----

_GROWTH_REASON = (
    "already a transformed growth series (annual % change); indexing a "
    "growth rate would compound percentages into a misleading curve"
)
_RATE_REASON = (
    "a labor-market rate (% of a population); relative change of a rate "
    "misleads - percentage-point change is the honest measure"
)
_POLICY_REASON = (
    "a policy interest rate that can sit at or near zero; indexing it "
    "implies relative growth of a policy instrument, which is not meaningful"
)
# U14 addition (the six U06-pinned reasons above stay verbatim): the US-only
# quarterly SAAR level cannot join a CROSS-COUNTRY index; U15's constant-LCU
# GDP family owns cross-country GDP level indexing.
_US_LEVEL_REASON = (
    "a USA-only quarterly SAAR level - cross-country fixed-base indexing "
    "belongs to the U15 constant-LCU GDP family, not this single-country series"
)
_ELIGIBLE_REASON = (
    "a positive level series - relative change from a common base is meaningful"
)
_UNKNOWN_REASON = (
    "no catalog entry for this indicator - indexing eligibility cannot be established"
)

# Exact reasons pinned verbatim by the U06 contract (evidence/U06/contract.md).
INDEX_EXCLUSIONS: dict[str, str] = {
    "gdp_real_growth": _GROWTH_REASON,
    "cpi_inflation": _GROWTH_REASON,
    "unemployment_rate": _RATE_REASON,
    "youth_unemployment_rate": _RATE_REASON,
    "neet_rate": _RATE_REASON,
    "policy_rate": _POLICY_REASON,
    "gdp_real_level_usa": _US_LEVEL_REASON,
    # U15: the international BIS policy-rate pilot is a policy instrument too -
    # the same pinned reason applies (indexing a near-zero rate is meaningless).
    "policy_rate_international": _POLICY_REASON,
}

# The indexable level series, in the exact order pinned by the contract.
# U15 appends gdp_real_level (constant-LCU GDP): a positive level series whose
# common-base index measures each economy's OWN relative growth (the U06 math
# is unchanged). The six U06-pinned entries keep their verbatim order.
INDEX_ELIGIBLE: tuple[str, ...] = (
    "internet_users_pct",
    "mobile_subscriptions_per100",
    "account_ownership_pct",
    "digital_payments_made_pct",
    "tertiary_enrollment",
    "health_expenditure_pct_gdp",
    "gdp_real_level",
)

_CATALOG_IDS = frozenset(ind.indicator_id for ind in CATALOG)


def index_eligibility(indicator_id: str) -> dict:
    """``{"eligible": bool, "reason": str}`` - the closed-registry verdict.

    Eligible iff the id is in CATALOG and not in INDEX_EXCLUSIONS. An
    unknown id is excluded with an explicit "cannot be established"
    reason - never guessed eligible.
    """
    if indicator_id not in _CATALOG_IDS:
        return {"eligible": False, "reason": _UNKNOWN_REASON}
    if indicator_id in INDEX_EXCLUSIONS:
        return {"eligible": False, "reason": INDEX_EXCLUSIONS[indicator_id]}
    return {"eligible": True, "reason": _ELIGIBLE_REASON}


# --- internal machinery (latest-vintage resolution + the indexing rule) --------


def _resolve_latest(observations: list[dict]) -> dict[tuple[str, str], dict]:
    """(country, period) -> the served row at MAX vintage (shared selector).

    Thin delegation to ``analysis.vintage.resolve_latest`` (R04/E4 - THE
    shared version selector, also behind ``pairing._resolve_latest``). The
    client serves ``latest_vintage=True`` (one row per country/period);
    defensively, duplicates resolve by max vintage - strict > on the ISO
    vintage string - WITHIN each indicator_id partition (different
    indicators are different series, never conflicts; the per-indicator
    winners project deterministically back to the (country, period) key).
    Exact duplicates at the max vintage collapse to one; differing
    value/provenance raises ``conflicting_values`` and >1 source identity
    raises ``ambiguous_source`` (never first-wins, never a silent source
    choice). Well-formed single-source distinct-vintage inputs resolve
    exactly as before. The served record itself is kept: every field
    travels untouched.
    """
    return resolve_latest(observations)


def _eligible_bases(
    latest: dict[tuple[str, str], dict], country_order: list[str]
) -> list[str]:
    """Common observed periods where EVERY selected value is strictly > 0.

    Reuses the tested ``common_observed_periods`` intersection (empty
    ``country_order`` -> []; a selected country with zero or NULL-only rows
    -> []; countries outside the order ignored), then drops periods where
    any selected country's value is not strictly positive - a zero or
    negative base can never produce a curve.
    """
    common = common_observed_periods(list(latest.values()), country_order)
    return [
        p for p in common if all(latest[(c, p)]["value"] > 0 for c in country_order)
    ]


def _require_eligible_base(
    latest: dict[tuple[str, str], dict], country_order: list[str], base_period: str
) -> None:
    """ValueError when ``base_period`` is not an eligible common base."""
    bases = _eligible_bases(latest, country_order)
    if base_period not in bases:
        raise ValueError(
            f"base period {base_period!r} is not an eligible common base "
            "(every selected country needs an observed, strictly positive "
            f"value at the base); eligible bases: {bases}"
        )


def _index_value(raw: float | None, base_value: float, at_base: bool) -> float | None:
    """I(t) = 100.0 * raw / base_value, full precision, None preserved.

    I(base) = 100.0 EXACTLY by definition - special-cased because
    100.0*x/x is not always exactly 100.0 in IEEE754 (e.g. x = 0.464
    yields 100.00000000000001). Missing raw stays None: never zero-filled,
    never interpolated.
    """
    if raw is None:
        return None
    if at_base:
        return 100.0
    return 100.0 * raw / base_value


def _rows_by_country(
    latest: dict[tuple[str, str], dict], country_order: list[str]
) -> dict[str, list[dict]]:
    """Per selected country: its resolved rows sorted by period (may be [])."""
    by_country: dict[str, list[dict]] = {c: [] for c in country_order}
    for (country, _period), o in latest.items():
        if country in by_country:
            by_country[country].append(o)
    for rows in by_country.values():
        rows.sort(key=lambda o: o["period"])
    return by_country


# --- public builders (one common base_period for ALL countries) -----------------


def eligible_common_bases(
    observations: list[dict], country_order: list[str]
) -> list[str]:
    """Sorted ascending: the base candidates the selector offers.

    Periods where EVERY country in ``country_order`` has an observed
    (value not None), strictly positive (> 0) latest-vintage value. Empty
    ``country_order`` or no such period -> []. Countries outside the order
    are ignored; a selected country with zero observed rows makes the
    result empty - never silently dropped.
    """
    return _eligible_bases(_resolve_latest(observations), country_order)


def base_values(
    observations: list[dict], country_order: list[str], base_period: str
) -> dict[str, float]:
    """Per-country RAW value at ``base_period``, keys in country_order order.

    One common base period for every country (per-country different bases
    are impossible by construction - a single ``base_period`` parameter).
    Values untouched, full precision. Raises ValueError when
    ``base_period`` is not in ``eligible_common_bases(...)``.
    """
    latest = _resolve_latest(observations)
    _require_eligible_base(latest, country_order, base_period)
    return {c: latest[(c, base_period)]["value"] for c in country_order}


def indexed_series(
    observations: list[dict], country_order: list[str], base_period: str
) -> dict[str, list[dict]]:
    """Per-country indexed rows: one per served row, sorted by period.

    Keys: countries in ``country_order`` with >= 1 served row (the
    ``chart_traces`` skipping rule). Row: ``{"period", "raw", "indexed",
    "vintage", "evidence_label", "quality_grade", "missing_reason"}``.
    ``indexed`` = 100.0 * raw / base_value for observed raw; EXACTLY 100.0
    when period == base_period (by definition, not float division); None
    when raw is None (never zero-filled/interpolated). raw/provenance
    copied untouched; full precision, no rounding. Raises ValueError when
    ``base_period`` is ineligible.
    """
    latest = _resolve_latest(observations)
    _require_eligible_base(latest, country_order, base_period)
    bases = {c: latest[(c, base_period)]["value"] for c in country_order}
    series: dict[str, list[dict]] = {}
    for country, rows in _rows_by_country(latest, country_order).items():
        if not rows:
            continue
        base = bases[country]
        series[country] = [
            {
                "period": o["period"],
                "raw": o["value"],
                "indexed": _index_value(o["value"], base, o["period"] == base_period),
                "vintage": o["vintage"],
                "evidence_label": o["evidence_label"],
                "quality_grade": o["quality_grade"],
                "missing_reason": o["missing_reason"],
            }
            for o in rows
        ]
    return series


def indexed_chart_traces(
    observations: list[dict], country_order: list[str], base_period: str
) -> list[dict]:
    """``line_chart`` traces on indexed ys (``chart_traces`` shape + raw).

    ``{"country", "xs", "ys", "unit", "hover"}``: xs = served periods
    sorted; ys = indexed (None preserved - gaps stay gaps); unit = the raw
    unit string (first served row, mirroring ``chart_traces``); hover =
    one dict per point ``{"vintage", "evidence_label", "quality_grade",
    "missing_reason", "raw_value"}`` so a tooltip always discloses the
    original observation. Countries with no rows skipped. Raises
    ValueError when ``base_period`` is ineligible.
    """
    latest = _resolve_latest(observations)
    _require_eligible_base(latest, country_order, base_period)
    bases = {c: latest[(c, base_period)]["value"] for c in country_order}
    traces = []
    for country, rows in _rows_by_country(latest, country_order).items():
        if not rows:
            continue
        base = bases[country]
        traces.append(
            {
                "country": country,
                "xs": [o["period"] for o in rows],
                "ys": [
                    _index_value(o["value"], base, o["period"] == base_period)
                    for o in rows
                ],
                "unit": rows[0]["unit"],
                "hover": [
                    {
                        "vintage": o["vintage"],
                        "evidence_label": o["evidence_label"],
                        "quality_grade": o["quality_grade"],
                        "missing_reason": o["missing_reason"],
                        "raw_value": o["value"],
                    }
                    for o in rows
                ],
            }
        )
    return traces


def indexed_matrix_rows(
    observations: list[dict], country_order: list[str], base_period: str
) -> list[dict]:
    """``comparison_matrix``-shaped rows on the indexed values.

    The grid is the UNION of all served periods for ``country_order``
    countries (the ``comparison_matrix`` grid rule). Cell = repr(indexed)
    at full precision; a served-but-missing row is named
    ``missing (reason)`` / ``missing (no reason recorded)`` via
    ``_fmt_value``; a period with NO row for the country is ``MISSING``.
    Never blank, never zero. Raises ValueError when ``base_period`` is
    ineligible.
    """
    latest = _resolve_latest(observations)
    _require_eligible_base(latest, country_order, base_period)
    bases = {c: latest[(c, base_period)]["value"] for c in country_order}
    by_country = _rows_by_country(latest, country_order)
    periods = sorted({o["period"] for rows in by_country.values() for o in rows})
    matrix_rows = []
    for period in periods:
        row: dict[str, str] = {"period": period}
        for country in country_order:
            o = latest.get((country, period))
            if o is None:
                row[country] = MISSING
            else:
                indexed = _index_value(
                    o["value"], bases[country], period == base_period
                )
                row[country] = _fmt_value(indexed, o["missing_reason"])
        matrix_rows.append(row)
    return matrix_rows


def indexed_export_csv(
    observations: list[dict],
    country_order: list[str],
    base_period: str,
    indicator_id: str,
) -> str:
    """Long-format indexed CSV (csv module, deterministic, quoted as needed).

    One row per (country in ``country_order`` with served rows, served
    period), sorted country_order then period. Every row is
    self-describing: indicator_id, country, period, raw and indexed values
    (``_fmt_value`` - missing named with its reason, never blank or zero),
    the constant base_period, that country's base_value (repr), unit,
    missing_reason (the row's reason or ''), and full provenance. No
    rounding. Raises ValueError when ``base_period`` is ineligible.
    """
    latest = _resolve_latest(observations)
    _require_eligible_base(latest, country_order, base_period)
    bases = {c: latest[(c, base_period)]["value"] for c in country_order}
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "indicator_id",
            "country_iso3",
            "period",
            "raw_value",
            "indexed_value",
            "base_period",
            "base_value",
            "unit",
            "missing_reason",
            "vintage",
            "evidence_label",
            "quality_grade",
        ]
    )
    for country, rows in _rows_by_country(latest, country_order).items():
        base = bases[country]
        for o in rows:
            indexed = _index_value(o["value"], base, o["period"] == base_period)
            writer.writerow(
                [
                    indicator_id,
                    country,
                    o["period"],
                    _fmt_value(o["value"], o["missing_reason"]),
                    _fmt_value(indexed, o["missing_reason"]),
                    base_period,
                    repr(base),
                    o["unit"],
                    o["missing_reason"] or "",
                    o["vintage"],
                    o["evidence_label"],
                    o["quality_grade"],
                ]
            )
    return buf.getvalue()
