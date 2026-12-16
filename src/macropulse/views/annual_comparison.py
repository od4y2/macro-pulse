"""U16 common-annual comparison basis for MONTHLY rate indicators.

Pure view-model (like ``views.assembly`` / ``views.overview``): NO
streamlit/plotly import, no I/O, no clock, no network - pinned by tests.
The dashboard renders these structures thin; every decision here is
tested as data on isolated synthetic fixtures.

This is NEW presentation logic, deliberately separate from the frozen
``pairing.aggregate_annual_mean`` (an observed-member mean that averages
whatever months happen to be observed). The U16 common-annual basis is
stricter and honest about coverage:

- a calendar year qualifies ONLY when ALL 12 months carry an OBSERVED
  value (``value is not None``) after max-vintage resolution per
  (country, year, month); an incomplete year is EXCLUDED - never
  partial-averaged, never zero-filled;
- the annual mean is the full-precision arithmetic mean of the 12
  observed month-end values, disclosed as a derived mean of 12 monthly
  constituents (``ANNUAL_MEAN_DEFINITION``) - never presented as a
  single served observation, and never mixed with month-end values;
- a year is comparable only when it is complete for EVERY selected
  economy (``common_complete_years``); a selected country with no
  complete year empties the intersection honestly, it is never silently
  dropped;
- incompatible coverage is named explicitly per country/year/month
  (``annual_incompatible_coverage``), the no-comparison state carries a
  recovery message naming each economy's latest complete year
  (``no_common_annual_message``), and latest-available bars whose dates
  differ get an explicit mixed-date notice
  (``mixed_latest_dates_message``).

Vintage resolution: for one (country, year, month) the served row with
the max ``(period, vintage)`` tuple wins - the same tie-break as
``assembly.latest_observed_by_country``. Resolution considers ALL served
rows for the month, including NULL rows: a newer vintage that reports a
month missing supersedes an older observed value (the current vintage is
the honest state; a superseded observation is never kept).
"""

from __future__ import annotations

import calendar

from macropulse.views.labels import quality_badge
from macropulse.views.naming import unit_display

MONTHS_PER_YEAR = 12

ANNUAL_MEAN_DEFINITION = (
    "Annual mean = the arithmetic mean of the 12 observed month-end values "
    "for a calendar year. Only years with all 12 months observed for every "
    "compared economy are used. Month-end values are never mixed with annual "
    "means; an incomplete year is excluded, never partial-averaged or "
    "zero-filled. Each annual mean is a derived value with 12 monthly "
    "constituents, never a single served observation."
)


def _selected(country_order: list[str]) -> list[str]:
    """Selection order preserved, duplicates collapsed (one bar per country)."""
    return list(dict.fromkeys(country_order))


def _resolved_monthly(
    rows: list[dict], countries: list[str]
) -> dict[str, dict[tuple[int, int], dict]]:
    """Per country: the max-vintage served row for each (year, month).

    Only ``frequency == "monthly"`` rows participate (this is the monthly
    basis; annual/quarterly rows are ignored, never converted). Rows for
    countries outside the selection are ignored. The winner is the max
    ``(period, vintage)`` tuple - NULL rows included, so a newer vintage
    reporting a month missing supersedes an older observed value.
    """
    resolved: dict[str, dict[tuple[int, int], dict]] = {c: {} for c in countries}
    for o in rows:
        if o["frequency"] != "monthly":
            continue
        country = o["country_iso3"]
        if country not in resolved:
            continue
        period = o["period"]
        key = (int(period[:4]), int(period[5:7]))
        current = resolved[country].get(key)
        if current is None or (period, o["vintage"]) > (
            current["period"],
            current["vintage"],
        ):
            resolved[country][key] = o
    return resolved


def _observed_months(months: dict[tuple[int, int], dict], year: int) -> dict[int, dict]:
    """The OBSERVED (value not None) rows of ``year``, keyed by month 1..12."""
    observed: dict[int, dict] = {}
    for month in range(1, MONTHS_PER_YEAR + 1):
        o = months.get((year, month))
        if o is not None and o["value"] is not None:
            observed[month] = o
    return observed


def _mean_entry(year: int, observed: dict[int, dict]) -> dict:
    """One complete-year mean entry from exactly 12 observed constituents.

    ``mean`` is the full-precision arithmetic mean (no rounding - display
    rounding is a render-time decision). ``periods`` are the 12 SERVED
    period strings in calendar order, untouched. ``vintage`` is the max
    constituent vintage; ``evidence_label`` is the common constituent
    label ("mixed" when they differ - a mean is never laundered into a
    single provenance); ``quality_grade`` is the common constituent grade
    ("ungraded" when they differ - a derived aggregate is not individually
    graded). ``unit`` is the served unit (one indicator serves one unit).
    """
    constituents = [observed[m] for m in range(1, MONTHS_PER_YEAR + 1)]
    labels = {o["evidence_label"] for o in constituents}
    grades = {o["quality_grade"] for o in constituents}
    return {
        "mean": sum(o["value"] for o in constituents) / MONTHS_PER_YEAR,
        "months": MONTHS_PER_YEAR,
        "year": year,
        "periods": tuple(o["period"] for o in constituents),
        "unit": constituents[0]["unit"],
        "vintage": max(o["vintage"] for o in constituents),
        "evidence_label": next(iter(labels)) if len(labels) == 1 else "mixed",
        "quality_grade": next(iter(grades)) if len(grades) == 1 else "ungraded",
    }


def complete_year_means(
    rows: list[dict], country_order: list[str]
) -> dict[str, dict[int, dict]]:
    """Per country: {year: mean entry} for EVERY 12-complete-month year.

    A year qualifies only when all 12 calendar months have an OBSERVED
    value after max-vintage resolution (NULL or absent months exclude the
    year - never a partial average, never zero-filled). Entry keys:
    ``mean`` (full-precision float), ``months`` (12), ``year`` (int),
    ``periods`` (the 12 served period strings, calendar order), ``unit``,
    ``vintage`` (max constituent), ``evidence_label`` (common or "mixed"),
    ``quality_grade`` (common or "ungraded"). Every selected country is a
    key; a country with no complete year maps to {}. Only monthly rows
    participate; countries outside ``country_order`` are ignored. Empty
    selection -> {}.
    """
    countries = _selected(country_order)
    resolved = _resolved_monthly(rows, countries)
    means: dict[str, dict[int, dict]] = {}
    for country in countries:
        months = resolved[country]
        entries: dict[int, dict] = {}
        for year in sorted({y for y, _ in months}):
            observed = _observed_months(months, year)
            if len(observed) == MONTHS_PER_YEAR:
                entries[year] = _mean_entry(year, observed)
        means[country] = entries
    return means


def common_complete_years(rows: list[dict], country_order: list[str]) -> list[int]:
    """Sorted years complete for EVERY selected country (intersection).

    A selected country with no complete year (or no rows at all) empties
    the intersection honestly - it is never silently dropped from the
    comparison. Empty selection -> [].
    """
    countries = _selected(country_order)
    if not countries:
        return []
    means = complete_year_means(rows, countries)
    return sorted(set.intersection(*(set(means[c]) for c in countries)))


def latest_common_complete_year(
    rows: list[dict], country_order: list[str]
) -> int | None:
    """The latest year complete for every selected country, or None.

    None when no year is common (including an empty selection) - the
    caller shows an explicit state (``no_common_annual_message``), never a
    silently mixed-year comparison.
    """
    years = common_complete_years(rows, country_order)
    return years[-1] if years else None


def common_annual_bars(
    rows: list[dict], country_order: list[str], year: int
) -> list[dict]:
    """Annual-mean bar entries for a COMMON complete year, in selection order.

    Entry keys match the ``assembly`` bar builders exactly so the
    dashboard's ``bar_chart`` accepts them: ``country``, ``period``,
    ``value``, ``unit``, ``vintage``, ``evidence_label``, ``quality_grade``.
    ``period`` is the calendar-year label ``str(year)`` (clearly a year,
    not a month-end date); ``value`` is the full-precision mean of the 12
    observed month-end values - a DERIVED mean, disclosed by
    ``ANNUAL_MEAN_DEFINITION``, never a single served observation.

    ``year`` must be complete for EVERY selected country; otherwise [] is
    returned (the caller shows the explicit incompatible-coverage state).
    A country not complete at that year is never drawn as zero.
    """
    countries = _selected(country_order)
    means = complete_year_means(rows, countries)
    if not countries or any(year not in means[c] for c in countries):
        return []
    bars = []
    for country in countries:
        entry = means[country][year]
        bars.append(
            {
                "country": country,
                "period": str(year),
                "value": entry["mean"],
                "unit": entry["unit"],
                "vintage": entry["vintage"],
                "evidence_label": entry["evidence_label"],
                "quality_grade": entry["quality_grade"],
            }
        )
    return bars


def annual_incompatible_coverage(
    rows: list[dict], country_order: list[str]
) -> list[dict]:
    """Per country: years with SOME observed months but fewer than 12.

    Each incomplete year is named explicitly - ``{"country", "year",
    "observed_months", "missing_months"}`` with ``missing_months`` the
    tuple of unobserved calendar months (1..12, ascending). This drives
    the explicit incompatible-coverage notice: an excluded year is a
    named fact, never a silent drop. A year with zero observed months is
    not listed (nothing was observed to compare). Sorted by country then
    year. Only monthly rows of selected countries participate.
    """
    countries = _selected(country_order)
    resolved = _resolved_monthly(rows, countries)
    coverage = []
    for country in sorted(countries):
        months = resolved[country]
        for year in sorted({y for y, _ in months}):
            observed = _observed_months(months, year)
            if 0 < len(observed) < MONTHS_PER_YEAR:
                coverage.append(
                    {
                        "country": country,
                        "year": year,
                        "observed_months": len(observed),
                        "missing_months": tuple(
                            m
                            for m in range(1, MONTHS_PER_YEAR + 1)
                            if m not in observed
                        ),
                    }
                )
    return coverage


def no_common_annual_message(rows: list[dict], country_order: list[str]) -> str:
    """Explicit recovery message when no common complete year exists.

    Names each selected economy's latest complete year (or "none"), then
    states that no calendar year has all 12 months observed for every
    compared economy, so no annual-mean comparison is drawn - missing is
    never zero-filled or partial-averaged. Nothing is fabricated: a
    country with no complete year is named "none", not given a year.
    """
    countries = _selected(country_order)
    if not countries:
        return "No economies selected: no annual-mean comparison is drawn."
    means = complete_year_means(rows, countries)
    parts = []
    for country in countries:
        years = means[country]
        latest = max(years) if years else None
        parts.append(f"{country}: {latest if latest is not None else 'none'}")
    return (
        "No common complete annual year. Latest complete year by economy - "
        f"{'; '.join(parts)}. No calendar year has all 12 months observed "
        "for every compared economy, so no annual-mean comparison is drawn; "
        "missing months are never zero-filled or partial-averaged."
    )


def mixed_latest_dates_message(entries: list[dict]) -> str | None:
    """Notice naming differing latest-available dates, or None.

    Given bar entries (each with ``country`` and ``period``), returns an
    explicit notice when the periods are not all identical - a
    latest-available comparison across different dates is not a
    common-period comparison and must say so. None for empty/single
    entries or identical periods (nothing to disclose).
    """
    if len(entries) < 2:
        return None
    if len({e["period"] for e in entries}) == 1:
        return None
    named = ", ".join(f"{e['country']} {e['period']}" for e in entries)
    return (
        f"Latest available dates differ: {named} — these are not a "
        "common-period comparison."
    )


def annual_coverage_note(coverage: list[dict]) -> str:
    """Explicit incompatible-coverage notice for the common-annual basis (U16).

    ``coverage`` is the ``annual_incompatible_coverage`` list. Each excluded
    year is named with its observed-month count and the missing calendar
    months, so an incomplete year is a disclosed fact - never a silent drop,
    never partial-averaged or zero-filled. Empty coverage -> "" (the caller
    renders nothing). Pure text; month names via the stdlib calendar.
    """
    if not coverage:
        return ""
    parts = []
    for row in coverage:
        missing = ", ".join(calendar.month_abbr[m] for m in row["missing_months"])
        parts.append(
            f"{row['country']} {row['year']} — {row['observed_months']}/12 "
            f"months observed, missing {missing}"
        )
    return (
        "Excluded incomplete years (never partial-averaged or zero-filled): "
        + "; ".join(parts)
        + "."
    )


def annual_bar_text_summary(entries: list[dict], name: str, year: int | None) -> str:
    """Component-free fallback for the common-annual bar basis (U16).

    Same bullet style as ``summary.bar_text_summary`` (full-precision ``repr``
    value == the table value, period, unit, provenance), but the header and
    every line disclose that the value is a DERIVED annual mean of 12 observed
    month-end constituents - never a single served observation, never mixed
    with month-end values. Empty entries (no common complete year) yield an
    explicit no-bar line; missing is never zero. ``year`` is the common
    complete calendar year (None when there is none).
    """
    if not entries:
        return (
            f"**{name}** — no common complete annual year; no bars are drawn "
            "(missing is never zero)."
        )
    lines = [
        (
            f"**{name}** — common annual mean {year} "
            "(derived mean of 12 observed month-end values), one bar per country:"
        )
    ]
    for e in entries:
        lines.append(
            f"- **{e['country']}** ({unit_display(e['unit'])}): "
            f"{e['value']!r} — annual mean {e['period']}, "
            f"vintage {e['vintage']}, evidence {e['evidence_label']}, "
            f"quality {quality_badge(e['quality_grade'])}"
        )
    return "\n".join(lines)


__all__ = [
    "ANNUAL_MEAN_DEFINITION",
    "MONTHS_PER_YEAR",
    "annual_bar_text_summary",
    "annual_coverage_note",
    "annual_incompatible_coverage",
    "common_annual_bars",
    "common_complete_years",
    "complete_year_means",
    "latest_common_complete_year",
    "mixed_latest_dates_message",
    "no_common_annual_message",
]
