"""Presentation labels for the dashboard (unit S15): freshness, quality
badges, chart captions.

Everything here is a deterministic function of the served observations
plus a caller-supplied ``as_of`` date - no clock reads, no I/O - so label
semantics are tested as data, like the rest of the view layer.

Conventions (documented, consistent with S09's direction and S12's
resolvable rule - presentation conventions live in code and tests, not
in reviewer memory):

- Freshness is measured from the last OBSERVED period to ``as_of``, in
  frequency steps (FREQUENCY_STEP_MONTHS). ``current`` when the age is
  fewer than FRESHNESS_LAG_STEPS steps - one full publication interval
  of slack, since e.g. an annual 2025 observation legitimately publishes
  during 2026 - ``lagging`` at FRESHNESS_LAG_STEPS steps or more,
  ``no_data`` when nothing is observed. It is arithmetic on observation
  dates, not a claim about scheduled releases: the release calendar is
  unpopulated by S07 decision, so no "expected release" is invented.
- Quality badges decorate the closed S07 grade vocabulary. A grade
  outside that vocabulary renders as ``unknown(<grade>)`` - visible,
  never silently mapped to something real.
"""

from __future__ import annotations

from datetime import date, datetime

from macropulse.metrics.transforms import FREQUENCY_STEP_MONTHS
from macropulse.views.assembly import (
    coverage_counts,
    coverage_state,
    observed_span,
)
from macropulse.views.naming import unit_display

FRESHNESS_STATES = ("current", "lagging", "no_data")

# Presentation convention: age (in frequency steps) at which a series
# reads "lagging". Documented in the module docstring and the legend.
FRESHNESS_LAG_STEPS = 2

# S07 grade semantics, one line each (rendered in the legend).
GRADE_MEANINGS = {
    "flagged": "a data-quality flag is attached to the observation",
    "ungraded": "evidence label is not 'real' (mocked/synthetic/cached data)",
    "revised": "a newer vintage exists for the same period",
    "official": "real evidence, latest vintage, no flags",
    "preliminary": "reserved (S07): no source exposes release-stage metadata",
    "estimated": "reserved (S07): no source exposes estimation metadata",
}

# Badge symbol per grade. Symbols are decoration; the grade word always
# travels with them (see quality_badge), so a badge never replaces the
# label it decorates.
QUALITY_BADGES = {
    "flagged": "⚠",
    "ungraded": "◌",
    "revised": "↻",
    "official": "●",
    "preliminary": "◐",
    "estimated": "◑",
}


def quality_badge(grade: str) -> str:
    """``"● official"`` for a known grade; ``"unknown(<grade>)"`` otherwise."""
    if grade in QUALITY_BADGES:
        return f"{QUALITY_BADGES[grade]} {grade}"
    return f"unknown({grade})"


def freshness_summary(observations: list[dict], as_of: date) -> list[dict]:
    """Per (country, indicator) freshness rows, computed from ``as_of``.

    ``age_months`` is calendar arithmetic (year/month difference), so it
    is exact for annual/quarterly steps; ``age_steps`` divides by the
    series' frequency step. Ages are reported as computed - a negative
    age (as_of before the last observed period) is shown, not clamped:
    it signals out-of-order as_of use rather than being hidden.
    """
    groups: dict[tuple[str, str], list[dict]] = {}
    for o in observations:
        groups.setdefault((o["country_iso3"], o["indicator_id"]), []).append(o)

    rows: list[dict] = []
    for (country, indicator), obs_list in sorted(groups.items()):
        observed = [o for o in obs_list if o["value"] is not None]
        if not observed:
            rows.append(
                {
                    "country_iso3": country,
                    "indicator_id": indicator,
                    "last_observed": None,
                    "age_months": None,
                    "age_steps": None,
                    "days_since_retrieval": None,
                    "state": "no_data",
                }
            )
            continue
        last = max(observed, key=lambda o: o["period"])
        frequency = last["frequency"]
        if frequency not in FREQUENCY_STEP_MONTHS:
            raise ValueError(
                f"unknown frequency {frequency!r} for {indicator}; "
                f"expected one of {sorted(FREQUENCY_STEP_MONTHS)}"
            )
        last_period = date.fromisoformat(last["period"])
        age_months = (as_of.year - last_period.year) * 12 + (
            as_of.month - last_period.month
        )
        age_steps = age_months / FREQUENCY_STEP_MONTHS[frequency]
        last_retrieval = max(
            datetime.fromisoformat(o["retrieval_time"]) for o in observed
        )
        rows.append(
            {
                "country_iso3": country,
                "indicator_id": indicator,
                "last_observed": last["period"],
                "age_months": age_months,
                "age_steps": age_steps,
                "days_since_retrieval": (as_of - last_retrieval.date()).days,
                "state": ("current" if age_steps < FRESHNESS_LAG_STEPS else "lagging"),
            }
        )
    return rows


def merge_freshness(
    coverage_rows: list[dict], freshness_rows: list[dict]
) -> list[dict]:
    """Join freshness states onto coverage counts (comparison view).

    ``coverage_rows`` come from ``assembly.coverage_counts`` (key
    ``country``); ``freshness_rows`` from ``freshness_summary`` filtered
    to one indicator (key ``country_iso3``). A country with no
    freshness row gets ``state="no_data"`` and ``None`` fields - never
    a guessed age.
    """
    by_country = {f["country_iso3"]: f for f in freshness_rows}
    merged = []
    for c in coverage_rows:
        f = by_country.get(c["country"])
        merged.append(
            {
                **c,
                "last_observed": f["last_observed"] if f else None,
                "age_steps": f["age_steps"] if f else None,
                "state": f["state"] if f else "no_data",
            }
        )
    return merged


# Presentation convention: at most this many distinct observed periods
# are listed by name in the missingness note (a survey-wave series has
# a handful; an annual series has 60+ and gets a count instead).
OBSERVED_PERIODS_LIST_MAX = 10


def missingness_note(observations: list[dict]) -> str | None:
    """Caption text distinguishing the two kinds of chart gaps.

    The chart leaves gaps for missing periods (never interpolated, never
    zero-filled, never bridged by a line), but "missing" is two different
    facts and this note keeps them apart:

    - **source-confirmed gaps** - a row exists with a NULL value and a
      recorded ``missing_reason``: the provider was asked and itself
      reports no value for that period (the non-survey years of a survey
      series such as the Findex). NOT a retrieval omission.
    - **unrecorded grid periods** - the shared period grid (the union
      across the selection) has the period but a country has no row at
      all: expected but missing, i.e. a retrieval/recording gap.

    Observed periods are listed by name when there are few enough to
    read (survey waves), counted otherwise. ``None`` when nothing is
    missing - no note is better than an empty one. Pure: every claim in
    the text derives from the observations passed in.
    """
    if not observations:
        return None
    grid = sorted({o["period"] for o in observations})
    countries = sorted({o["country_iso3"] for o in observations})
    recorded: dict[str, dict[str, dict]] = {c: {} for c in countries}
    for o in observations:
        recorded[o["country_iso3"]][o["period"]] = o

    observed_periods = sorted(
        {o["period"] for o in observations if o["value"] is not None}
    )
    reasons: dict[str, int] = {}
    source_gaps = 0
    unrecorded: dict[str, int] = {}
    for country in countries:
        rows = recorded[country]
        for period in grid:
            row = rows.get(period)
            if row is None:
                unrecorded[country] = unrecorded.get(country, 0) + 1
            elif row["value"] is None:
                source_gaps += 1
                reason = row["missing_reason"] or "no reason recorded"
                reasons[reason] = reasons.get(reason, 0) + 1
    if not source_gaps and not unrecorded:
        return None

    # Second-round refinement (2026-11-01): one labelled line per fact
    # instead of a run-on " · " chain. The labels are short (Observed /
    # Source-confirmed gaps / Unrecorded) but every number, reason and
    # period name comes from the observations passed in, and the two
    # kinds of "missing" stay strictly distinguished - the source
    # itself reporting no value is never lumped with a retrieval gap.
    if len(observed_periods) <= OBSERVED_PERIODS_LIST_MAX:
        parts = ["**Observed** " + ", ".join(observed_periods)]
    else:
        parts = [f"**Observed** {len(observed_periods)} periods"]
    if source_gaps:
        reason_text = ", ".join(
            f"{reason} x{count}" for reason, count in sorted(reasons.items())
        )
        parts.append(
            f"**Source-confirmed gaps** {source_gaps} period"
            f"{'' if source_gaps == 1 else 's'} the source itself reports "
            f"no value for ({reason_text}) - not retrieval omissions"
        )
    if unrecorded:
        total = sum(unrecorded.values())
        detail = ", ".join(f"{c} x{n}" for c, n in sorted(unrecorded.items()))
        parts.append(
            f"**Unrecorded** {total} grid period"
            f"{'' if total == 1 else 's'} with no record at all ({detail}) "
            "- expected but missing (a retrieval/recording gap)"
        )
    parts.append("Nothing is interpolated or zero-filled.")
    return "  \n".join(parts)


def chart_caption(observations: list[dict]) -> str:
    """Labelled provenance summary for a chart, built from the data shown.

    Second-round refinement (2026-11-01): the single " · "-chained line
    became one short-labelled line per fact (Coverage / Evidence /
    Vintage / Missing, rendered as markdown line breaks by st.caption),
    so the eye can find one fact without re-reading the whole chain.
    Counts (economies, periods, missing points), evidence labels, and
    the vintage range all come from the observations rendered - the
    caption cannot claim anything the chart does not show. The Missing
    line states the standing rendering rule: gaps are drawn as gaps
    (lines join consecutive observed periods only - never bridged,
    never interpolated, never zero-filled).
    """
    if not observations:
        return "No observations."
    countries = sorted({o["country_iso3"] for o in observations})
    periods = sorted({o["period"] for o in observations})
    evidence = sorted({o["evidence_label"] for o in observations})
    vintages = sorted({o["vintage"] for o in observations})
    missing = sum(1 for o in observations if o["value"] is None)
    lines = [
        "**Coverage** "
        + (
            f"{len(countries)} economy"
            if len(countries) == 1
            else f"{len(countries)} economies"
        )
        + f" · {len(periods)} periods ({periods[0]} to {periods[-1]})",
        f"**Evidence** {', '.join(evidence)}",
        f"**Vintage** {vintages[0]}"
        if len(vintages) == 1
        else f"**Vintage** {vintages[0]} to {vintages[-1]}",
    ]
    if missing:
        lines.append(
            f"**Missing** {missing} point{'' if missing == 1 else 's'} - "
            "drawn as gaps, named in the tables"
        )
    return "  \n".join(lines)


# --- U03: coverage caption, explicit states, metadata-gated survey label -------


def coverage_caption(observations: list[dict]) -> str:
    """Observed count/span vs the served grid, missingness kinds kept apart.

    U03: a sparse series must show how many values exist and over what span,
    SEPARATELY from the full grid the source served, and source-confirmed
    gaps (the source itself reports no value) SEPARATELY from retrieval
    failures (a grid period with no row at all). The split reuses the tested
    ``assembly.coverage_counts``; the observed span reuses
    ``assembly.observed_span``. Every number derives from the observations
    passed in - nothing is invented. For the synthetic 1960-2025 survey
    fixture this reads: Observed 5 values (2011-01-01 to 2024-01-01), Grid 66
    periods (1960-01-01 to 2025-01-01), Source-confirmed gaps 61, No record 0.
    """
    if not observations:
        return "No observations."
    countries = sorted({o["country_iso3"] for o in observations})
    counts = coverage_counts(observations, countries)
    observed_values = sum(c["observed"] for c in counts)
    source_gaps = sum(c["source_no_data"] for c in counts)
    no_record = sum(c["no_record"] for c in counts)
    grid_periods = sorted({o["period"] for o in observations})
    span = observed_span(observations)
    lines = []
    if span is not None:
        first, last = span
        window = first if first == last else f"{first} to {last}"
        lines.append(
            f"**Observed** {observed_values} value"
            f"{'' if observed_values == 1 else 's'} ({window})"
        )
    else:
        lines.append("**Observed** 0 values - no period has a value")
    lines.append(
        f"**Grid** {len(grid_periods)} period"
        f"{'' if len(grid_periods) == 1 else 's'} "
        f"({grid_periods[0]} to {grid_periods[-1]})"
    )
    lines.append(
        f"**Source-confirmed gaps** {source_gaps} - the source itself reports "
        "no value (not retrieval failures)"
    )
    lines.append(
        f"**No record** {no_record} - grid cells with no row at all "
        "(a retrieval/recording gap)"
    )
    return "  \n".join(lines)


def coverage_state_note(observations: list[dict]) -> str | None:
    """Explicit single-observation / no-data / empty message (U03), or None.

    None for the normal ``ok`` state (two or more observed values) - no note
    is better than an empty one. ``single`` names the one observed period;
    ``no_data`` states that every served period is missing (with the count);
    ``empty`` states nothing was served. Pure: every claim derives from the
    observations passed in; nothing is interpolated, zero-filled or invented.
    """
    state = coverage_state(observations)
    if state == "ok":
        return None
    if state == "empty":
        return "No observations served for this selection."
    if state == "single":
        period = next(o["period"] for o in observations if o["value"] is not None)
        return (
            f"**Single observation** ({period}) - one value only; no trend or "
            "comparison can be drawn from it."
        )
    # no_data: rows exist but none is observed.
    n = len({o["period"] for o in observations})
    return (
        f"**No observed values** - all {n} served period"
        f"{'' if n == 1 else 's'} are missing (named with their reason in the "
        "table). The chart is empty by design; nothing is interpolated or "
        "zero-filled."
    )


# Catalog metadata fields that can support a survey label. The API wire
# IndicatorOut carries no survey flag, so the gate reads the catalog text.
SURVEY_METADATA_FIELDS = ("coverage", "comparability_notes", "limitations")


def survey_supported(metadata: dict[str, str]) -> bool:
    """True only when the indicator metadata explicitly describes a survey.

    U03: survey labels are used ONLY when supported by metadata. The gate
    reads the catalog's coverage / comparability_notes / limitations text
    (case-insensitive substring "survey"); absent or empty metadata never
    qualifies, so a dense annual series is never mislabeled as survey waves.
    """
    return any(
        "survey" in (metadata.get(field) or "").lower()
        for field in SURVEY_METADATA_FIELDS
    )


def survey_wave_note(metadata: dict[str, str]) -> str | None:
    """A metadata-gated survey-wave label, or None when unsupported (U03)."""
    if not survey_supported(metadata):
        return None
    return (
        "**Survey waves** this indicator is survey-based: values exist only "
        "for survey years. The periods between are source-confirmed gaps (the "
        "source reports no value), not retrieval failures; nothing is "
        "interpolated between waves."
    )


# --- U05: comparison-view captions and recovery messages ------------------------

# Exact strings pinned by the U05 design contract (evidence/U05/design-notes.md,
# Contract 2): the dashboard, the browser harness and the tests assert them
# verbatim. The ASCII hyphens and the en dash in "US–China" are part of the
# contract - do not "fix" them to em dashes.

LATEST_AVAILABLE_NOTE = (
    "Latest-available mode: each bar is that country's own latest observed "
    "period - the dates differ across countries and are shown on every bar. "
    "This is not a common-period comparison."
)

HEATMAP_ENCODING_NOTE = (
    "Rows are countries, columns are every served period. Colored cells are "
    "observed values (hover for value and provenance); blank cells are "
    "missing - never zero."
)


def common_period_caption(period: str) -> str:
    """Caption for the common-period bar view: one shared date, no mixing."""
    return (
        f"Common period: {period} - the latest period observed for every "
        f"selected country. No dates are mixed."
    )


def mixed_units_message(units) -> str:
    """Mixed-unit guard: name the served units, refuse a shared scale.

    ``units`` is any iterable of the served unit tokens. A shared axis or
    color scale across different units would mislead, so only the tables
    are shown. Units are named in readable form (``unit_display``), sorted
    so the message is deterministic regardless of input order.
    """
    names = ", ".join(unit_display(u) for u in sorted(units))
    return (
        f"Mixed units in this selection: {names}. A shared axis or color "
        "scale would mislead, so only the tables are shown - no chart is "
        "drawn and nothing is converted."
    )


def empty_selection_message() -> str:
    """Empty-selection recovery: press a preset or pick countries manually."""
    return (
        "Select at least one country to compare. Recover: press a preset "
        "(Default (3 covered) / US–China / All covered) or pick countries "
        "manually in the Countries selector."
    )


# --- U06: indexed value mode (labels, formula note, recovery messages) -----------

# Exact strings pinned by the U06 contract (evidence/U06/contract.md): the
# dashboard and the tests assert them verbatim. The multiplication sign in
# INDEX_FORMULA_NOTE and the middle dots in indexed_base_caption are part of
# the contract - do not "fix" them to ASCII.

VALUE_MODES = ("raw", "indexed")
VALUE_MODE_LABELS = {"raw": "Raw values", "indexed": "Indexed (base = 100)"}


def value_mode_for_label(label: str) -> str:
    """UI option label -> value-mode key; unknown label raises (never guessed)."""
    for key, text in VALUE_MODE_LABELS.items():
        if text == label:
            return key
    raise ValueError(f"unknown value-mode label {label!r}")


INDEX_FORMULA_NOTE = (
    "Indexed mode: I(t) = 100 × X(t) / X(base). One common base period for "
    "every selected country; the base is 100 by definition. Values are full "
    "precision (rounding only at display time); raw observations are "
    "unchanged - the tables below stay raw."
)


def indexed_base_caption(base_period: str, base_values: dict[str, float]) -> str:
    """The common base + every country's base value at FULL precision.

    Dict insertion order is country_order; a near-zero positive base is
    disclosed here, never suppressed (U06 design decision 5).
    """
    return f"Base {base_period} (= 100): " + " · ".join(
        f"{c} {v!r}" for c, v in base_values.items()
    )


def index_exclusion_message(indicator_id: str, reason: str) -> str:
    """Indexed-mode guard for an excluded indicator: name it, say why, recover."""
    return (
        f"Indexed mode is unavailable for {indicator_id}: {reason}. Switch to "
        "Raw values, or choose an eligible indicator."
    )


def no_eligible_base_message(country_order: list[str]) -> str:
    """Recovery when no period is an eligible common base for the selection."""
    return (
        f"No common base period: the selected countries ({', '.join(country_order)}) "
        "never share an observed, strictly positive value in the same period. "
        "Indexed mode needs one common base for every country. Change the "
        "country selection, choose another indicator, or switch to Raw values."
    )
