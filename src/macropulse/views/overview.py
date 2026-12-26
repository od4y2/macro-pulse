"""U04 Overview: the headline cards behind the entry-point view.

Pure view-model (like ``views.summary``): NO streamlit/plotly import and
no app code at import - pinned by tests. The dashboard renders these
cards thin; every decision here is tested as data on isolated synthetic
fixtures.

Governance carried from the earlier units:

- the latest value is the latest OBSERVED row (a NULL tail row never
  wins); missing is named with its reason, never imputed or zero-filled;
- a previous change is shown ONLY when a valued prior period is exactly
  one frequency step before the latest (``briefing.claims.
  consecutive_periods`` - the briefing change-claim rule; a comparison
  across a gap would mislead about timing). Rate differences are
  percentage points ("pp") for the percent-family units, computed in
  exact ``Decimal(repr(...))`` arithmetic and rounded for display by the
  tested ``briefing.prose.display_value`` (2 decimals, ROUND_HALF_UP);
- units, periods, vintage, evidence label, quality grade and the served
  source travel with every card; a source link is built ONLY from a
  known provider template for the SERVED system + code (an unknown
  system gets its name as text, never an invented URL);
- an unavailable series is an explicit card with a reason - never a
  placeholder figure;
- the ten-year trend range is a VIEW DEFAULT (U03): it chooses the
  chart's initial window, clamped to the observed span; the trace data
  keeps every served period.
"""

from __future__ import annotations

import math
from datetime import date
from decimal import Decimal

from macropulse.briefing.claims import consecutive_periods
from macropulse.briefing.prose import display_value
from macropulse.selection import select_observations
from macropulse.views.assembly import coverage_state, observed_span
from macropulse.views.naming import display_name, unit_display

# The four verified headline series, in card order. policy_rate is
# USA-only in the catalog (FRED FEDFUNDS); every other economy gets an
# explicit unavailable card for it, never a placeholder.
HEADLINE_INDICATORS = (
    "gdp_real_growth",
    "cpi_inflation",
    "unemployment_rate",
    "policy_rate",
)

TREND_YEARS = 10

# Closed percent-family set (catalog units): a difference between two
# such rates is percentage points. Any other unit shows its own unit.
PERCENT_UNITS = frozenset(
    {
        "percent",
        "percent_per_year",
        "percent_per_annum",
        "percent_gross",
        "percent_of_adults",
        "percent_of_gdp",
    }
)

# Canonical provider page templates, keyed by the SERVED source system.
# Live verification recorded in evidence/U04/source-links-run.txt: the
# FRED series page resolves (HTTP 200, exact title); the WB codes are
# machine-verified against the provider's keyless API (the HTML pages
# are bot-challenged from the build environment - a recorded limitation,
# see evidence/U04/limitations.md). An unmapped system gets NO url.
SOURCE_URL_TEMPLATES = {
    "world_bank": "https://data.worldbank.org/indicator/{code}",
    "fred": "https://fred.stlouisfed.org/series/{code}",
}

SOURCE_SYSTEM_NAMES = {
    "world_bank": "World Bank",
    "fred": "FRED",
    "ilostat": "ILOSTAT",
}


def source_url(source: dict) -> str | None:
    """Provider page for the served system + code, or None (never invented)."""
    template = SOURCE_URL_TEMPLATES.get(source.get("system"))
    code = source.get("code")
    if template is None or not code:
        return None
    return template.format(code=code)


def source_label(source: dict) -> str:
    """Human-readable provider + code, always available even without a URL."""
    system = source.get("system") or "unknown"
    name = SOURCE_SYSTEM_NAMES.get(system, system)
    code = source.get("code") or "no code"
    return f"{name} {code}"


def latest_observed(rows: list[dict]) -> dict | None:
    """The newest row that actually carries a value.

    NULL rows (even newer ones) never win; ties on period break by
    vintage so the choice is deterministic. None when nothing is
    observed - the caller names that explicitly.
    """
    valued = [
        r
        for r in select_observations(rows, require_source=False)
        if r.get("value") is not None
    ]
    if not valued:
        return None
    return max(valued, key=lambda r: (r["period"], r.get("vintage") or ""))


def consecutive_prior(latest: dict, rows: list[dict]) -> dict | None:
    """The valued row exactly one frequency step before ``latest``.

    Reuses the briefing change-claim rule (``consecutive_periods``): no
    comparison across a gap. Raises ValueError for an unknown frequency
    (the caller turns that into an explicit no-comparison reason).
    """
    priors = [
        r
        for r in select_observations(rows, require_source=False)
        if r.get("value") is not None
        and r["period"] < latest["period"]
        and consecutive_periods(r["period"], latest["period"], latest["frequency"])
    ]
    if not priors:
        return None
    return max(priors, key=lambda r: (r["period"], r.get("vintage") or ""))


def _diff(latest_value: float, prior_value: float) -> Decimal | None:
    """Exact decimal difference; None when either value is non-finite."""
    if not (math.isfinite(latest_value) and math.isfinite(prior_value)):
        return None
    return Decimal(repr(latest_value)) - Decimal(repr(prior_value))


def change_display(latest_value: float, prior_value: float, unit: str) -> str:
    """Signed previous-period change, percentage points for rate units.

    4.1 - 3.9 renders "+0.2 pp" (exact Decimal subtraction - the binary
    float artifact 0.20000000000000018 never reaches the display). Zero
    is "0 pp"; a nonzero difference that rounds to zero keeps
    display_value's "<0.01" honesty rather than fabricating a zero.
    Non-finite input is named, never rendered as a number.
    """
    suffix = "pp" if unit in PERCENT_UNITS else unit_display(unit)
    diff = _diff(latest_value, prior_value)
    if diff is None:
        return "not comparable (non-finite value)"
    if diff == 0:
        return f"0 {suffix}"
    sign = "+" if diff > 0 else "-"
    return f"{sign}{display_value(float(abs(diff)))} {suffix}"


def ten_year_range(
    rows: list[dict], years: int = TREND_YEARS
) -> tuple[str, str] | None:
    """Initial trend window: ``years`` back from the latest OBSERVED period.

    A VIEW DEFAULT only (U03): the chart trace keeps every served period.
    Clamped to the observed span when history is shorter; a Feb-29 target
    in a non-leap year clamps to day 28. None when nothing is observed.
    """
    if years < 1:
        raise ValueError(f"years must be >= 1, got {years!r}")
    span = observed_span(rows)
    if span is None:
        return None
    start_obs, end_obs = date.fromisoformat(span[0]), date.fromisoformat(span[1])
    try:
        target = end_obs.replace(year=end_obs.year - years)
    except ValueError:  # Feb 29 -> non-leap target year
        target = end_obs.replace(year=end_obs.year - years, day=28)
    start = max(start_obs, target)
    return (start.isoformat(), end_obs.isoformat())


def overview_cards(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict | None = None,
) -> list[dict]:
    """One card per headline series, in HEADLINE_INDICATORS order.

    ``observations`` are the latest-vintage rows served for ONE economy
    (any indicators; non-headline rows are ignored). ``indicator_by_id``
    is the wire metadata; ``catalog_by_id`` (optional) supplies the
    code-level catalog entries used ONLY to name a coverage restriction
    on an unavailable card (e.g. policy_rate covers USA only).

    Card states reuse the U03 coverage vocabulary: "ok" / "single"
    (value shown) and "unavailable" (explicit reason, no figure).
    """
    by_indicator: dict[str, list[dict]] = {}
    for o in observations:
        by_indicator.setdefault(o["indicator_id"], []).append(o)

    cards: list[dict] = []
    for indicator_id in HEADLINE_INDICATORS:
        meta = indicator_by_id.get(indicator_id)
        rows = by_indicator.get(indicator_id, [])
        card: dict = {
            "indicator_id": indicator_id,
            "title": display_name(indicator_id, meta["name"] if meta else indicator_id),
            "state": "unavailable",
            "unavailable_reason": None,
            "latest": None,
            "change": None,
            "change_reason": None,
        }
        if meta is None:
            card["unavailable_reason"] = "Not registered in the query service."
            cards.append(card)
            continue

        latest = latest_observed(rows)
        if latest is None:
            if rows:
                newest = max(rows, key=lambda r: r["period"])
                reason = newest.get("missing_reason") or "no reason recorded"
                card["unavailable_reason"] = (
                    f"No observed value in the latest vintage: {len(rows)} "
                    f"served periods, all missing (newest {newest['period']}: "
                    f"{reason})."
                )
            else:
                note = ""
                entry = (catalog_by_id or {}).get(indicator_id)
                countries = getattr(
                    getattr(entry, "primary_source", None), "countries", None
                )
                if countries:
                    note = " The catalog covers " + ", ".join(countries) + " only."
                card["unavailable_reason"] = (
                    "No observations served for this economy." + note
                )
            cards.append(card)
            continue

        card["state"] = coverage_state(rows)  # "ok" or "single"
        card["latest"] = {
            "period": latest["period"],
            "value": latest["value"],
            "value_display": display_value(latest["value"]),
            "unit": latest["unit"],
            "unit_display": unit_display(latest["unit"]),
            "frequency": latest["frequency"],
            "vintage": latest["vintage"],
            "evidence_label": latest["evidence_label"],
            "quality_grade": latest["quality_grade"],
            "source": latest["source"],
            "source_label": source_label(latest["source"]),
            "source_url": source_url(latest["source"]),
        }
        try:
            prior = consecutive_prior(latest, rows)
        except ValueError as exc:
            card["change_reason"] = f"No comparison made: {exc}"
            cards.append(card)
            continue
        if prior is None:
            card["change_reason"] = (
                "No observed period exactly one frequency step before the "
                "latest - no comparison across gaps."
            )
            cards.append(card)
            continue
        diff = _diff(latest["value"], prior["value"])
        card["change"] = {
            "prior_period": prior["period"],
            "prior_value": prior["value"],
            "prior_value_display": display_value(prior["value"]),
            "change_display": change_display(
                latest["value"], prior["value"], latest["unit"]
            ),
            "direction": (
                None
                if diff is None
                else "up"
                if diff > 0
                else "down"
                if diff < 0
                else "unchanged"
            ),
        }
        cards.append(card)
    return cards


def overview_text_summary(cards: list[dict]) -> str:
    """Component-free markdown summary of the cards (U02 fallback rule).

    Rendered BEFORE the metrics/charts so the headline numbers survive a
    rich-component bundle failure. Values match the cards (display-
    rounded, 2 decimals); full precision and every served period stay in
    the Country view table. Unavailable series are named with their
    reason - never a placeholder figure.
    """
    lines = []
    for c in cards:
        if c["state"] == "unavailable":
            lines.append(f"- **{c['title']}** — unavailable: {c['unavailable_reason']}")
            continue
        latest = c["latest"]
        parts = [
            (
                f"**{c['title']}**: {latest['value_display']} "
                f"{latest['unit_display']} ({latest['period']})"
            )
        ]
        if c["change"] is not None:
            parts.append(
                f"{c['change']['change_display']} vs {c['change']['prior_period']}"
            )
        else:
            parts.append(c["change_reason"] or "no consecutive prior period")
        parts.append(
            f"vintage {latest['vintage']}, evidence {latest['evidence_label']}, "
            f"source {latest['source_label']}"
        )
        lines.append("- " + " · ".join(parts))
    lines.append(
        "Values rounded for display (2 decimals); full precision, every "
        "served period and all provenance fields are in the Country view "
        "table. Nothing is imputed or zero-filled."
    )
    return "\n".join(lines)


__all__ = [
    "HEADLINE_INDICATORS",
    "PERCENT_UNITS",
    "SOURCE_URL_TEMPLATES",
    "TREND_YEARS",
    "change_display",
    "consecutive_prior",
    "latest_observed",
    "overview_cards",
    "overview_text_summary",
    "source_label",
    "source_url",
    "ten_year_range",
]
