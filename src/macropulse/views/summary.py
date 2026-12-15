"""Lightweight plain-text summaries for the dashboard (unit U02).

First-visit reliability: the country/comparison/provenance values normally
render only inside rich JS components (``st.plotly_chart`` needs the plotly.js
bundle; ``st.dataframe`` needs the glide-data-grid bundle). If a static bundle
fails to load on a first visit, those regions render blank with no exception
and no numbers. These builders produce a markdown text summary that
``st.markdown`` renders natively (no component bundle), so the headline values
and their provenance survive a component failure.

Governance carried through:

- Pure functions of the served observations plus caller-supplied metadata -
  no I/O, no clock, and NO import of streamlit or plotly (the independence is
  the point; a test pins it). They therefore test as data, like the rest of
  the view layer.
- Values are formatted by the SAME tested assembly builders the tables use
  (``country_view_rows`` / ``comparison_matrix`` / ``provenance_rows``), so the
  text matches the tables exactly: full precision (``repr``), a missing value
  named with its reason, never blank, zero, rounded, converted or imputed.
- Units, periods, vintage, evidence label and quality grade travel with every
  value; the latest OBSERVED period is the headline, and an indicator/country
  with nothing observed says so (naming the latest missing period) rather than
  inventing a number.
"""

from __future__ import annotations

from macropulse.views.assembly import (
    comparison_matrix,
    country_view_rows,
    provenance_rows,
)
from macropulse.views.labels import quality_badge
from macropulse.views.naming import display_name, unit_display

# Rendered above the text summary so a reader knows it is the component-free
# fallback, not a duplicate of the chart.
SUMMARY_PREAMBLE = (
    "Plain-text summary — renders even if the charts or tables fail to load. "
    "Values exactly as served (full precision); missing values are named."
)


def _latest_observed(group: list[dict]) -> dict | None:
    """Latest period WITH a value, or None when nothing is observed."""
    observed = [o for o in group if o["value"] is not None]
    if not observed:
        return None
    return max(observed, key=lambda o: o["period"])


def _latest_period(group: list[dict]) -> dict:
    """Latest period regardless of missingness (for naming a gap)."""
    return max(group, key=lambda o: o["period"])


def _observed_line(name: str, unit: str, latest: dict, value_str: str) -> str:
    """One markdown bullet: headline value (table-formatted) + provenance."""
    return (
        f"- **{name}** ({unit}): {value_str} — period {latest['period']}, "
        f"vintage {latest['vintage']}, evidence {latest['evidence_label']}, "
        f"quality {quality_badge(latest['quality_grade'])}"
    )


def _gap_line(name: str, unit: str, group: list[dict]) -> str:
    """One markdown bullet naming a series with no observed value."""
    last = _latest_period(group)
    reason = last["missing_reason"] or "no reason recorded"
    return (
        f"- **{name}** ({unit}): no observed value — latest period "
        f"{last['period']} is missing ({reason}); vintage {last['vintage']}, "
        f"evidence {last['evidence_label']}, quality "
        f"{quality_badge(last['quality_grade'])}"
    )


def country_text_summary(
    observations: list[dict], indicator_by_id: dict[str, dict]
) -> str:
    """Headline latest-observed value per indicator for one country.

    ``indicator_by_id`` maps indicator_id -> the served indicator record
    (for the display name); an unknown indicator falls back to its code,
    never a guessed name. Empty input yields an explicit "no observations"
    line rather than an empty string.
    """
    if not observations:
        return "No observations for this selection."
    # Reuse the tested table formatting so text values == table values.
    formatted = {
        (r["indicator_id"], r["period"]): r["value"]
        for r in country_view_rows(observations)
    }
    by_indicator: dict[str, list[dict]] = {}
    for o in observations:
        by_indicator.setdefault(o["indicator_id"], []).append(o)
    lines = []
    for indicator_id in sorted(by_indicator):
        group = by_indicator[indicator_id]
        meta = indicator_by_id.get(indicator_id, {})
        name = display_name(indicator_id, meta.get("name", indicator_id))
        latest = _latest_observed(group)
        unit = unit_display((latest or _latest_period(group))["unit"])
        if latest is None:
            lines.append(_gap_line(name, unit, group))
        else:
            value_str = formatted[(indicator_id, latest["period"])]
            lines.append(_observed_line(name, unit, latest, value_str))
    return "\n".join(lines)


def comparison_text_summary(
    observations: list[dict],
    country_order: list[str],
    indicator_by_id: dict[str, dict],
) -> str:
    """Headline latest-observed value per country for one indicator.

    Countries with no observation are named (no invented value); the period
    grid and missingness stay exactly as served. Empty input yields an
    explicit line.
    """
    if not observations:
        return "No observations for this selection."
    # Reuse the tested matrix formatting (per country/period value strings).
    matrix = comparison_matrix(observations, country_order)
    formatted = {
        (iso3, row["period"]): row[iso3] for row in matrix for iso3 in country_order
    }
    by_country: dict[str, list[dict]] = {}
    for o in observations:
        by_country.setdefault(o["country_iso3"], []).append(o)
    indicator_id = observations[0]["indicator_id"]
    meta = indicator_by_id.get(indicator_id, {})
    name = display_name(indicator_id, meta.get("name", indicator_id))
    lines = [f"**{name}** — latest observed value per country:"]
    for iso3 in country_order:
        group = by_country.get(iso3, [])
        if not group:
            lines.append(f"- **{iso3}**: no record for this indicator")
            continue
        latest = _latest_observed(group)
        unit = unit_display((latest or _latest_period(group))["unit"])
        if latest is None:
            lines.append(_gap_line(iso3, unit, group))
        else:
            value_str = formatted[(iso3, latest["period"])]
            lines.append(_observed_line(iso3, unit, latest, value_str))
    return "\n".join(lines)


def provenance_text_summary(observations: list[dict]) -> str:
    """Vintage-chain headline for one country + indicator (all vintages).

    Counts come from the tested ``provenance_rows`` builder; the newest
    vintage per period is flagged in the table. Empty input yields an
    explicit line.
    """
    if not observations:
        return "No observations (any vintage) for this selection."
    rows = provenance_rows(observations)
    periods = {r["period"] for r in rows}
    with_revisions = sum(
        1 for p in periods if sum(1 for r in rows if r["period"] == p) > 1
    )
    latest_rows = sum(1 for r in rows if r["is_latest_vintage"])
    return (
        f"- Rows (all vintages): {len(rows)}\n"
        f"- Distinct periods: {len(periods)}\n"
        f"- Periods with more than one vintage (revisions): {with_revisions}\n"
        f"- Rows at the newest vintage for their period: {latest_rows}\n"
        "Superseded vintages are retained for transparency; nothing is overwritten."
    )


def failure_recovery_message(api_url: str, error: object) -> str:
    """Readable context + a BOUNDED recovery instruction for a query failure.

    Names what failed and where, then gives a single recovery path (reload or
    press Retry once). No automatic retry loop is implied or performed here.
    Pure string builder; ``error`` is the caught exception (its text is shown
    verbatim, never a guessed cause).
    """
    return (
        f"The query service at {api_url} could not be reached or answered with "
        f"an error, so no data is shown rather than inferred.\n\n"
        f"Details: {error}\n\n"
        "**Recover:** reload the page, or press **Retry** once to re-fetch. If "
        "it persists, confirm the query service is running (see docs/Dashboard.md). "
        "Retries are bounded — there is no automatic retry loop."
    )
