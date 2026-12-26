"""U11 Evidence-Linked AI Briefing: the thematic presentation view-model.

Pure view helper (like ``views.overview`` / ``views.summary``): NO
streamlit/plotly import, no app code, no I/O, no clock reads - pinned by a
source-level test. The dashboard renders these structures thin; every
decision here is tested as data on isolated synthetic fixtures.

The briefing ENGINE (``macropulse.briefing``) is unchanged. This module
presents the SERVED validated claims (the ``BriefingClaimOut`` wire shape
``{claim_text, evidence_refs, validated}``) together with the fetched
latest-vintage observations, preserving the S16 discipline at the view
layer: prose derives ONLY from validated structured inputs.

Governance carried into the presentation:

- only observations cited by VALIDATED claims are presented (the 6-field
  observation identity resolves each ``evidence_refs`` entry); a rejected
  claim's citations never reach a thematic entry;
- non-real evidence (mocked/synthetic/cached/external) is NEVER presented
  as observed; a series whose latest cited row is NULL is named missing
  with its reason - never zero-filled or interpolated;
- a previous-period calculation is attached ONLY when a validated CHANGE
  claim cites the series AND a valued prior period sits exactly one
  frequency step before the latest (``briefing.claims.consecutive_periods``
  via ``views.overview.consecutive_prior`` - no comparison across a gap).
  Rate differences are percentage points ("pp") for the percent-family
  units, computed in exact ``Decimal(repr(...))`` arithmetic and rounded
  for display by the tested ``briefing.prose.display_value``; the formula
  reproduces the served endpoints with an ASCII " - " hyphen;
- units, periods, vintage, evidence label, quality grade and the served
  source travel with every entry; a source link is built ONLY from a known
  provider template for the SERVED system + code (never an invented URL);
- conflicting signals compare directions ONLY across compatible windows
  (equal frequency AND the same aligned consecutive ``(prior, current)``
  window); incompatible windows are named, never compared; the note is
  descriptive (passes ``check_prose``) - no causal/forecast/advice/merit;
- the methodology audit names EVERY served claim (validated AND rejected);
  the wire carries no rejection reason, so a rejected claim gets the honest
  generic label - never an invented specific reason;
- the Overview preview is a READ-ONLY match of an existing verified
  briefing to the Overview economy; it never triggers a request;
- observation/publication/ingestion/freshness stay distinct: this module
  reads no clock and implies no release date from ingestion.

``briefing_summary`` returns the deterministic LEAD text only (no leading
``SUMMARY_PREAMBLE``); ``views.summary.briefing_text_summary`` prepends the
preamble exactly once and wraps this lead for the component-free fallback.
"""

from __future__ import annotations

import math
from decimal import Decimal

from macropulse.briefing.claims import consecutive_periods
from macropulse.briefing.prose import display_value
from macropulse.selection import validate_series
from macropulse.views.naming import display_name, unit_display
from macropulse.views.overview import (
    change_display,
    consecutive_prior,
    latest_observed,
    source_label,
    source_url,
)
from macropulse.views.pairing import frequencies_compatible

# --- closed vocabularies (insertion order = presentation order) -----------------

BRIEFING_THEMES = (
    "growth",
    "labour",
    "inflation",
    "monetary",
    "digital",
    "health",
    "other",
)

THEME_LABELS = {
    "growth": "Growth",
    "labour": "Labour",
    "inflation": "Inflation",
    "monetary": "Monetary conditions",
    "digital": "Digital inclusion",
    "health": "Health and resilience",
    "other": "Other indicators",
}

# All 15 catalog indicators (U14 added gdp_real_level_usa to the growth
# theme; U15 adds gdp_real_level to growth and policy_rate_international to
# monetary); an unknown id -> "other" (never guessed). The coverage of this map
# against catalog.CATALOG is pinned by a test.
INDICATOR_THEME = {
    "gdp_real_growth": "growth",
    "gdp_real_level_usa": "growth",
    "gdp_real_level": "growth",
    "unemployment_rate": "labour",
    "youth_unemployment_rate": "labour",
    "neet_rate": "labour",
    "tertiary_enrollment": "labour",
    "cpi_inflation": "inflation",
    "policy_rate": "monetary",
    "policy_rate_international": "monetary",
    "internet_users_pct": "digital",
    "mobile_subscriptions_per100": "digital",
    "account_ownership_pct": "digital",
    "digital_payments_made_pct": "digital",
    "health_expenditure_pct_gdp": "health",
}

CONFLICT_STATUSES = ("divergent", "aligned", "no_compatible_window", "insufficient")

# The honest generic rejection label: the served BriefingClaimOut wire has
# NO reason field, so a rejected claim's specific reason is never invented.
_REJECTED_LABEL = "rejected during validation (reason recorded in the run audit)"

# The missing marker matches the house ``assembly.MISSING`` vocabulary; a
# NULL value is named with its reason, never blank or zero.
_MISSING = "missing"


def theme_for_indicator(indicator_id: str) -> str:
    """The closed theme for an indicator; unknown id -> "other" (never guessed)."""
    return INDICATOR_THEME.get(indicator_id, "other")


def _ref_key(ref: dict) -> tuple:
    """The 6-field observation identity carried by a served evidence_ref."""
    return (
        ref["indicator_id"],
        ref["country_iso3"],
        ref["period"],
        ref["vintage"],
        ref["source_system"],
        ref["source_code"],
    )


def _obs_key(o: dict) -> tuple:
    """The same 6-field identity for a served ObservationOut dict."""
    return (
        o["indicator_id"],
        o["country_iso3"],
        o["period"],
        o["vintage"],
        o["source"]["system"],
        o["source"]["code"],
    )


def _change_refs(claim: dict) -> tuple[dict, dict] | None:
    """``(prior_ref, current_ref)`` for a served CHANGE claim, else None.

    The wire carries no ``kind`` field; a change claim is the one that cites
    exactly TWO endpoints ``[prior, current]`` for one (indicator, country)
    with the prior period strictly before the current. Level/availability
    claims cite a single endpoint and never match.
    """
    refs = claim.get("evidence_refs") or []
    if len(refs) != 2:
        return None
    prior, current = refs[0], refs[-1]
    if prior["indicator_id"] != current["indicator_id"]:
        return None
    if prior["country_iso3"] != current["country_iso3"]:
        return None
    if prior["period"] >= current["period"]:
        return None
    return prior, current


def claim_calculation(prior_value: float, value: float, unit: str) -> dict:
    """The reproduced previous-period arithmetic for one cited change.

    ``delta_display`` reuses ``overview.change_display`` (percentage points
    for the percent-family units, the unit's own text otherwise; "0 pp" for
    an unchanged pair; "<0.01" honesty; non-finite -> "not comparable
    (non-finite value)"). ``formula`` preserves both operands. ``direction``
    comes from exact ``Decimal(repr(value)) - Decimal(repr(prior_value))``
    (the binary-float artifact never reaches it); None when non-finite.
    ``comparable`` is False exactly when either endpoint is non-finite.
    """
    comparable = math.isfinite(prior_value) and math.isfinite(value)
    delta_display = change_display(value, prior_value, unit)

    # Rounded endpoints can visibly contradict a full-precision delta.
    # Keep the exact operands, dropping only insignificant trailing zeros.
    def operand(x):
        if not math.isfinite(x):
            return display_value(x)
        return format(Decimal(repr(x)).normalize(), "f")

    formula = f"{operand(value)} - {operand(prior_value)}"
    direction: str | None = None
    if comparable:
        diff = Decimal(repr(value)) - Decimal(repr(prior_value))
        direction = "up" if diff > 0 else "down" if diff < 0 else "unchanged"
    return {
        "comparable": comparable,
        "delta_display": delta_display,
        "formula": formula,
        "direction": direction,
    }


def _title(indicator_id: str, indicator_by_id: dict[str, dict]) -> str:
    meta = indicator_by_id.get(indicator_id)
    return display_name(indicator_id, meta["name"] if meta else indicator_id)


def _entry_base(row: dict, indicator_id: str, indicator_by_id: dict[str, dict]) -> dict:
    """The provenance fields every entry carries, untouched from the row."""
    return {
        "indicator_id": indicator_id,
        "title": _title(indicator_id, indicator_by_id),
        "period": row["period"],
        "unit": row["unit"],
        "unit_display": unit_display(row["unit"]),
        "vintage": row["vintage"],
        "evidence_label": row["evidence_label"],
        "quality_grade": row["quality_grade"],
        "source_label": source_label(row["source"]),
        "source_url": source_url(row["source"]),
    }


def briefing_themes(
    observations: list[dict],
    claims: list[dict],
    indicator_by_id: dict[str, dict],
) -> list[dict]:
    """Thematic sections built ONLY from observations cited by validated claims.

    ``observations`` are the latest-vintage rows served for ONE economy (the
    briefing country); ``claims`` are the served ``BriefingClaimOut`` dicts;
    ``indicator_by_id`` is the wire metadata (for the display name).

    The set of cited observation identities is built from VALIDATED claims'
    ``evidence_refs`` (6-field). Only those observations are presented, and
    only real-evidence rows (non-real is never presented as observed). Per
    cited series the latest OBSERVED row becomes the entry (a NULL tail never
    wins); a series with no valued cited row is named missing with its reason.
    A calculation is attached ONLY when a validated CHANGE claim cites the
    series AND a consecutive prior exists; otherwise ``change_reason`` names
    the absence honestly. Sections come back in ``BRIEFING_THEMES`` order; a
    theme with no entries carries an explicit ``empty_reason`` (never a
    placeholder figure). Entries within a theme are sorted by indicator_id.
    """
    validate_series(observations)
    cited: set[tuple] = set()
    change_keys: set[tuple] = set()
    for claim in claims:
        if not claim.get("validated"):
            continue
        for ref in claim.get("evidence_refs") or []:
            cited.add(_ref_key(ref))
        endpoints = _change_refs(claim)
        if endpoints is not None:
            _prior, current = endpoints
            change_keys.add((current["country_iso3"], current["indicator_id"]))

    # Present ONLY cited, real-evidence observations (non-real never presented).
    by_indicator: dict[str, list[dict]] = {}
    for o in observations:
        if o["evidence_label"] != "real" or _obs_key(o) not in cited:
            continue
        by_indicator.setdefault(o["indicator_id"], []).append(o)

    entries_by_theme: dict[str, list[dict]] = {t: [] for t in BRIEFING_THEMES}
    for indicator_id in sorted(by_indicator):
        rows = by_indicator[indicator_id]
        theme = theme_for_indicator(indicator_id)
        latest = latest_observed(rows)
        if latest is None:
            newest = max(rows, key=lambda r: (r["period"], r.get("vintage") or ""))
            reason = newest.get("missing_reason") or "no reason recorded"
            entry = _entry_base(newest, indicator_id, indicator_by_id)
            entry["value_display"] = f"{_MISSING} ({reason})"
            entry["calculation"] = None
            entry["change_reason"] = None
            entries_by_theme[theme].append(entry)
            continue

        entry = _entry_base(latest, indicator_id, indicator_by_id)
        entry["value_display"] = display_value(latest["value"])
        has_change = (latest["country_iso3"], indicator_id) in change_keys
        try:
            prior = consecutive_prior(latest, rows)
        except ValueError:
            prior = None  # unknown frequency -> no comparison across it
        if has_change and prior is not None:
            entry["calculation"] = claim_calculation(
                prior["value"], latest["value"], latest["unit"]
            )
            entry["change_reason"] = None
        else:
            entry["calculation"] = None
            entry["change_reason"] = (
                "no consecutive prior period"
                if has_change
                else "no validated change claim"
            )
        entries_by_theme[theme].append(entry)

    sections: list[dict] = []
    for theme in BRIEFING_THEMES:
        entries = entries_by_theme[theme]
        label = THEME_LABELS[theme]
        sections.append(
            {
                "theme": theme,
                "label": label,
                "entries": entries,
                "empty_reason": (
                    None
                    if entries
                    else f"No validated {label} observations in this briefing."
                ),
            }
        )
    return sections


def briefing_summary(sections: list[dict], claims: list[dict]) -> str:
    """The deterministic thematic LEAD (markdown, banned-phrase-free).

    Returns the lead text ONLY - no leading ``SUMMARY_PREAMBLE`` (the
    component-free wrapper ``views.summary.briefing_text_summary`` prepends
    the preamble exactly once). Counts the presented validated value
    statements / recorded missing / rejected claims, names the economies and
    indicators covered, and lists the theme labels with coverage. No
    merit/causal/forecast/advice phrasing; passes ``check_prose``. Empty
    inputs yield an honest zero-coverage lead (no crash).
    """
    entries = [e for s in sections for e in s.get("entries", [])]
    valued = [e for e in entries if not e["value_display"].startswith(_MISSING)]
    missing = [e for e in entries if e["value_display"].startswith(_MISSING)]
    indicators = sorted({e["indicator_id"] for e in entries})
    economies = sorted(
        {
            ref["country_iso3"]
            for c in claims
            if c.get("validated")
            for ref in c.get("evidence_refs") or []
        }
    )
    n_rejected = sum(1 for c in claims if not c.get("validated"))
    covered = [(s["label"], len(s["entries"])) for s in sections if s.get("entries")]

    economy_word = "economy" if len(economies) == 1 else "economies"
    indicator_word = "indicator" if len(indicators) == 1 else "indicators"
    lines = [
        (
            f"**AI briefing** - {len(economies)} {economy_word} "
            f"({', '.join(economies) or 'none'}), {len(indicators)} "
            f"{indicator_word} covered."
        ),
        (
            f"- **Validated value statements** {len(valued)} - "
            f"**recorded missing** {len(missing)} - "
            f"**rejected claims** {n_rejected}."
        ),
    ]
    if covered:
        theme_text = ", ".join(f"{label} ({n})" for label, n in covered)
        lines.append(f"- **Themes with coverage**: {theme_text}.")
    else:
        lines.append("- **Themes with coverage**: none (no validated entries).")
    lines.append(
        "Values rounded for display (2 decimals); full precision and provenance "
        "are in the methodology expander and the Country table. Nothing is "
        "imputed or zero-filled."
    )
    return "\n".join(lines)


def _resolved_change_claims(
    observations: list[dict], claims: list[dict], indicator_by_id: dict[str, dict]
) -> list[dict]:
    """Validated change claims resolved to their cited observations.

    Each carries the indicator/country, frequency, the aligned consecutive
    ``(prior_period, period)`` window, the exact-Decimal direction and the
    display delta. A claim whose endpoints are not served, not valued, not
    consecutive, or non-finite is skipped (never compared on invented data).
    """
    validate_series(observations)
    obs_by_key = {_obs_key(o): o for o in observations}
    resolved: list[dict] = []
    for claim in claims:
        if not claim.get("validated"):
            continue
        endpoints = _change_refs(claim)
        if endpoints is None:
            continue
        prior_ref, current_ref = endpoints
        prior = obs_by_key.get(_ref_key(prior_ref))
        current = obs_by_key.get(_ref_key(current_ref))
        if prior is None or current is None:
            continue
        if prior["value"] is None or current["value"] is None:
            continue
        frequency = current["frequency"]
        try:
            consecutive = consecutive_periods(
                prior["period"], current["period"], frequency
            )
        except ValueError:
            continue
        if not consecutive:
            continue
        calc = claim_calculation(prior["value"], current["value"], current["unit"])
        if calc["direction"] is None:
            continue  # non-finite endpoint -> no direction to compare
        resolved.append(
            {
                "indicator_id": current["indicator_id"],
                "country_iso3": current["country_iso3"],
                "label": _title(current["indicator_id"], indicator_by_id),
                "frequency": frequency,
                "prior_period": prior["period"],
                "period": current["period"],
                "direction": calc["direction"],
                "delta_display": calc["delta_display"],
            }
        )
    resolved.sort(key=lambda r: (r["country_iso3"], r["indicator_id"], r["period"]))
    return resolved


def conflicting_signals(
    observations: list[dict],
    claims: list[dict],
    indicator_by_id: dict[str, dict],
) -> list[dict]:
    """Cross-indicator direction comparison ONLY across compatible windows.

    Two validated change claims compare only when their frequencies are
    compatible (``views.pairing.frequencies_compatible``) AND they share the
    same aligned consecutive ``(prior_period, period)`` window. The mapping is
    the purely descriptive, model-free direction-vector reading (authoritative
    governance note in the contract): OPPOSITE directions (one up, other down)
    -> "divergent"; the SAME direction (both up or both down) -> "aligned". It
    deliberately encodes no expected economic co-movement and judges no
    direction "good" for an indicator (that would be a banned merit/causal
    interpretation). Incompatible frequencies or misaligned windows are named
    "no_compatible_window" and NEVER compared. Fewer than two resolved
    validated change claims yields a single "insufficient" row. Results are
    sorted by the indicator pair; the note is descriptive and passes
    ``check_prose``. An empty list means no cross-indicator pair exists.
    """
    resolved = _resolved_change_claims(observations, claims, indicator_by_id)
    if len(resolved) < 2:
        return [
            {
                "indicator_a": None,
                "indicator_b": None,
                "label_a": None,
                "label_b": None,
                "period": None,
                "prior_period": None,
                "direction_a": None,
                "direction_b": None,
                "status": "insufficient",
                "note": (
                    "Fewer than two validated change claims - no cross-indicator "
                    "direction comparison."
                ),
            }
        ]

    rows: list[dict] = []
    for i in range(len(resolved)):
        for j in range(i + 1, len(resolved)):
            x, y = resolved[i], resolved[j]
            if x["indicator_id"] == y["indicator_id"]:
                continue  # cross-INDICATOR only
            if x["country_iso3"] != y["country_iso3"]:
                continue  # one economy per briefing - no cross-country leakage
            a, b = sorted((x, y), key=lambda r: r["indicator_id"])
            compatible = frequencies_compatible(a["frequency"], b["frequency"]) and (
                a["prior_period"],
                a["period"],
            ) == (b["prior_period"], b["period"])
            if compatible:
                # Authoritative model-free mapping: SAME direction -> aligned;
                # OPPOSITE directions -> divergent (no economic co-movement or
                # merit assumption). Equal vectors align; differing vectors diverge.
                aligned = a["direction"] == b["direction"]
                status = "aligned" if aligned else "divergent"
                period, prior_period = a["period"], a["prior_period"]
                if aligned:
                    tail = f"directions align (both {a['direction']})."
                else:
                    tail = f"directions diverge ({a['direction']} vs {b['direction']})."
                note = (
                    f"{a['label']} {a['direction']} ({a['delta_display']}) and "
                    f"{b['label']} {b['direction']} ({b['delta_display']}) over the "
                    f"same {a['frequency']} window {prior_period} -> {period}; {tail}"
                )
            else:
                status = "no_compatible_window"
                period, prior_period = None, None
                note = (
                    f"{a['label']} ({a['frequency']} {a['prior_period']} -> "
                    f"{a['period']}) and {b['label']} ({b['frequency']} "
                    f"{b['prior_period']} -> {b['period']}) have no compatible "
                    "window - directions are not compared."
                )
            rows.append(
                {
                    "indicator_a": a["indicator_id"],
                    "indicator_b": b["indicator_id"],
                    "label_a": a["label"],
                    "label_b": b["label"],
                    "period": period,
                    "prior_period": prior_period,
                    "direction_a": a["direction"],
                    "direction_b": b["direction"],
                    "status": status,
                    "note": note,
                }
            )
    rows.sort(key=lambda r: (r["indicator_a"], r["indicator_b"]))
    return rows


def methodology_rows(claims: list[dict], observations: list[dict]) -> list[dict]:
    """One audit row per SERVED claim (validated AND rejected), in served order.

    period/vintage/source_label come from ``evidence_refs[-1]`` (the current
    endpoint). A change claim matched to its cited observations carries the
    reproduced calculation ``"<delta_display> = <formula>"``; otherwise None.
    A rejected claim gets the honest generic label (the wire has no reason
    field - a specific reason is NEVER invented); validated rows get None.
    A claim with no evidence_refs names no endpoint (None), never a guess.
    """
    validate_series(observations)
    obs_by_key = {_obs_key(o): o for o in observations}
    rows: list[dict] = []
    for claim in claims:
        refs = claim.get("evidence_refs") or []
        validated = bool(claim.get("validated"))
        if refs:
            endpoint = refs[-1]
            indicator_id = endpoint["indicator_id"]
            country_iso3 = endpoint["country_iso3"]
            period = endpoint["period"]
            vintage = endpoint["vintage"]
            label = source_label(
                {"system": endpoint["source_system"], "code": endpoint["source_code"]}
            )
        else:
            indicator_id = country_iso3 = period = vintage = label = None

        calculation: str | None = None
        endpoints = _change_refs(claim)
        if endpoints is not None:
            prior_ref, current_ref = endpoints
            prior = obs_by_key.get(_ref_key(prior_ref))
            current = obs_by_key.get(_ref_key(current_ref))
            if (
                prior is not None
                and current is not None
                and prior["value"] is not None
                and current["value"] is not None
            ):
                calc = claim_calculation(
                    prior["value"], current["value"], current["unit"]
                )
                calculation = f"{calc['delta_display']} = {calc['formula']}"

        rows.append(
            {
                "claim_text": claim.get("claim_text"),
                "validated": validated,
                "indicator_id": indicator_id,
                "country_iso3": country_iso3,
                "period": period,
                "vintage": vintage,
                "source_label": label,
                "calculation": calculation,
                "rejection_reason": None if validated else _REJECTED_LABEL,
            }
        )
    return rows


def briefing_preview(result: dict | None, overview_iso3: str) -> dict | None:
    """READ-ONLY match of an existing verified briefing to the Overview economy.

    None when ``result`` is None, its country differs from ``overview_iso3``,
    or it is not verified (verified = at least one claim with validated True;
    a deterministic fallback IS verified - its claims are validated). Never
    triggers a request: a pure function of its inputs. ``summary_line`` is a
    short banned-phrase-free lead.
    """
    if result is None:
        return None
    if result.get("country_iso3") != overview_iso3:
        return None
    claims = result.get("claims") or []
    n_validated = sum(1 for c in claims if c.get("validated"))
    if n_validated == 0:
        return None
    n_rejected = sum(1 for c in claims if not c.get("validated"))
    country_iso3 = result["country_iso3"]
    status = result.get("status")
    service_count = result.get("service_validated", n_validated)
    summary = (
        f"{country_iso3}: {service_count} validated statement(s), "
        f"{len(claims) - service_count} rejected claim(s) - status {status}."
    )
    if service_count != n_validated:
        summary = (
            f"Service audit · {summary} Local checks retained {n_validated} "
            "statement(s) supported by real observations. All others are excluded."
        )
    return {
        "country_iso3": country_iso3,
        "status": status,
        "model": result.get("model"),
        "run_id": result.get("id"),
        "n_validated": n_validated,
        "n_rejected": n_rejected,
        "summary_line": summary,
    }


def briefing_fingerprint(
    country_iso3: str, as_of: str | None, data_version: str
) -> str:
    """Deterministic context key for a briefing (economy / as-of / data version)."""
    return f"{country_iso3}|{as_of or 'latest'}|{data_version}"


def briefing_is_stale(result: dict | None, fingerprint: str) -> bool:
    """True when a stored briefing's context fingerprint no longer matches.

    The dashboard stamps ``context_fingerprint`` into the result at generation
    time; a changed economy / as-of / data version invalidates it. None result
    is never stale (nothing stored to invalidate).
    """
    return result is not None and result.get("context_fingerprint") != fingerprint


__all__ = [
    "BRIEFING_THEMES",
    "CONFLICT_STATUSES",
    "INDICATOR_THEME",
    "THEME_LABELS",
    "briefing_fingerprint",
    "briefing_is_stale",
    "briefing_preview",
    "briefing_summary",
    "briefing_themes",
    "claim_calculation",
    "conflicting_signals",
    "methodology_rows",
    "theme_for_indicator",
]
