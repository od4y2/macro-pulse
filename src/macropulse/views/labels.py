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

from macropulse.catalog import CATALOG
from macropulse.metrics.transforms import FREQUENCY_STEP_MONTHS
from macropulse.views.assembly import (
    _fmt_value,
    coverage_counts,
    coverage_state,
    observed_span,
)
from macropulse.views.naming import display_name, unit_display
from macropulse.views.regression import (
    COVARIANCE_ESTIMATOR,
    FIT_STATUSES,
    OLS_ASSUMPTIONS,
    SAMPLE_POLICY,
)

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


# --- U07: Research lab pairing notes, caption and recovery messages --------------

# Exact strings pinned by the U07 contract (evidence/U07/contract.md, section A):
# the dashboard and the tests assert them verbatim. The ASCII hyphens in "t-k"
# are part of the contract - do not "fix" them to en dashes.

PAIRING_NOTE = (
    "Each point is one auditable pair: X at t-k paired with Y at t (positive k). "
    "Transforms are applied before pairing on exact calendar keys; missing legs "
    "are excluded, never filled. Association is not causation; time-series pairs "
    "are serially correlated, so treat any pattern as descriptive, not inference."
)
LAG_NOTE = (
    "Lag k (frequency steps): X is taken k steps before Y. k=0 pairs the same "
    "period. Calendar keys are exact (a missing month breaks the pair); pairs "
    "never shift by row number across a gap."
)
CROSS_SECTION_NOTE = (
    "Cross-sectional sample: one pair per economy at a single common observed "
    "period (lag forced to 0). This is not a within-country time series."
)

# Readable mode/transform labels mirroring the U07 contract's pinned
# SAMPLE_MODE_LABELS / PAIR_TRANSFORM_LABELS. The canonical maps live in
# views.pairing (the pairing engine); the view layer keeps its own copy so
# labels/summary stay importable without the engine. An unknown key renders
# as itself - visible, never silently mapped to something real.
_PAIR_MODE_LABELS = {
    "time_series": "Within-country time series",
    "cross_section": "Cross-sectional (one period)",
}
_PAIR_TRANSFORM_LABELS = {
    "level": "Level (raw)",
    "yoy": "Year-over-year % change",
    "pp_change": "Percentage-point change (1 step)",
}

# Fixed order for naming missing-leg exclusion reasons (deterministic text
# regardless of the exclusions' own order).
_MISSING_LEG_REASONS = (
    "x_no_record",
    "x_missing",
    "y_no_record",
    "y_missing",
    "transform_missing",
)
_MISSING_LEG_GLOSSES = {
    "x_no_record": "no row at the exact X calendar period",
    "x_missing": "X row present, value missing",
    "y_no_record": "no row at the Y period",
    "y_missing": "Y row present, value missing",
    "transform_missing": "transform produced no value, e.g. insufficient history",
}


def _pair_indicator_name(indicator_id: str) -> str:
    """Catalog display name for an indicator; an unknown id keeps its code
    (never a guessed name - the same rule as the text summaries)."""
    meta = next((i for i in CATALOG if i.indicator_id == indicator_id), None)
    return display_name(indicator_id, meta.name if meta is not None else indicator_id)


def _pair_mode_label(mode: str) -> str:
    return _PAIR_MODE_LABELS.get(mode, mode)


def _pair_transform_label(transform: str) -> str:
    return _PAIR_TRANSFORM_LABELS.get(transform, transform)


def _matched_span_text(matched_y_periods) -> str:
    """Matched Y-period span wording, shared by the caption and the summary.
    Empty is named honestly (no matched period), never rendered as a span."""
    periods = sorted(matched_y_periods)
    if not periods:
        return "no matched Y period"
    if len(periods) == 1:
        return f"{periods[0]} (1 period)"
    return f"{periods[0]} to {periods[-1]} ({len(periods)} periods)"


def pair_caption(sample) -> str:
    """Labelled pairing caption for the Research lab scatter (U07).

    ``sample`` is a PairSample-shaped object (the pairing engine's frozen
    dataclass or any stand-in exposing the same fields). One short-labelled
    line per fact - mode, X/Y indicators with units and transforms, lag,
    frequency, vintage policy, aggregation, the requested Y window, and the
    pair count with the matched Y-period span - in the ``chart_caption``
    style. Every number derives from the sample passed in; a zero-pair
    sample reads "0 pairs ... no matched Y period", never an invented span.
    Pure: catalog metadata only, no I/O, no streamlit.
    """
    n = len(sample.points)
    countries = sample.countries
    economy_word = "economy" if len(countries) == 1 else "economies"
    step_word = "step" if sample.lag_steps == 1 else "steps"
    pair_word = "pair" if n == 1 else "pairs"
    aggregation = sample.aggregation if sample.aggregation is not None else "none"
    if sample.date_range is not None:
        window = f"{sample.date_range[0]} to {sample.date_range[1]} (inclusive)"
    else:
        window = "full served range"
    lines = [
        f"**Mode** {_pair_mode_label(sample.mode)}",
        (
            f"**X** {_pair_indicator_name(sample.x_indicator)} "
            f"({unit_display(sample.x_unit)}) — "
            f"transform {_pair_transform_label(sample.x_transform)}"
        ),
        (
            f"**Y** {_pair_indicator_name(sample.y_indicator)} "
            f"({unit_display(sample.y_unit)}) — "
            f"transform {_pair_transform_label(sample.y_transform)}"
        ),
        (
            f"**Lag** k={sample.lag_steps} {sample.frequency} {step_word} — "
            "X at t-k paired with Y at t"
        ),
        (
            f"**Frequency** {sample.frequency} · "
            f"**Vintage policy** {sample.vintage_policy}"
        ),
        f"**Aggregation** {aggregation}",
        f"**Y window** {window}",
        (
            f"**Pairs** {n} {pair_word} across {len(countries)} {economy_word} · "
            f"matched Y periods {_matched_span_text(sample.matched_y_periods)}"
        ),
    ]
    return "  \n".join(lines)


def frequency_incompatibility_message(
    x_indicator: str, x_freq: str, y_indicator: str, y_freq: str
) -> str:
    """Incompatible-frequency guard (U07): name BOTH indicators and BOTH
    frequencies, state that no pairing is possible without compatible
    frequencies or a documented aggregation, and give the recovery paths.
    The caller renders this BEFORE calling the pairing engine (a raise
    there is only a guard). Pure; unknown indicator ids keep their codes."""
    return (
        f"Incompatible frequencies: {_pair_indicator_name(x_indicator)} "
        f"({x_indicator}) is {x_freq}; {_pair_indicator_name(y_indicator)} "
        f"({y_indicator}) is {y_freq}. No pairing is possible without "
        "compatible frequencies or a documented aggregation. Enable the "
        "documented annual-mean aggregation (mean of observed members, "
        "disclosed on every pair) or choose indicators with a common frequency."
    )


def aggregation_note(method: str) -> str:
    """Disclosure for a documented aggregation (U07). ``annual_mean``: the
    mean of OBSERVED members only - missing months are never counted and
    never filled; the aggregate is not a raw observation and its quality
    grade is ungraded (an aggregate is not individually graded). An unknown
    method raises ValueError - a disclosure is never guessed."""
    if method != "annual_mean":
        raise ValueError(
            f"unknown aggregation method {method!r}; expected 'annual_mean'"
        )
    return (
        "Documented aggregation (annual_mean): each aggregated value is the "
        "arithmetic mean of the OBSERVED members of its calendar year. Missing "
        "months are never counted and never filled. The aggregate is not a raw "
        "observation; its quality grade is ungraded (an aggregate is not "
        "individually graded). The count of contributing observed members "
        "travels on every pair and export row."
    )


def empty_pair_message(sample) -> str:
    """Recovery when a sample has ZERO pairs (U07): name WHY from the
    sample's own exclusions - no common observed period (cross-section),
    candidates outside the requested Y window, or missing legs (with the
    closed reason vocabulary and counts) - plus concrete recovery. A sample
    with no exclusions at all had nothing served to pair. Never infers a
    value; nothing is interpolated or zero-filled. Pure."""
    reasons: dict[str, int] = {}
    for e in sample.exclusions:
        reasons[e.reason] = reasons.get(e.reason, 0) + 1
    lines = [
        (
            f"**No pairs** — {_pair_indicator_name(sample.x_indicator)} "
            f"({sample.x_indicator}) vs {_pair_indicator_name(sample.y_indicator)} "
            f"({sample.y_indicator}) produced 0 auditable pairs; nothing is "
            "interpolated or zero-filled."
        )
    ]
    if not sample.exclusions:
        lines.append(
            "No candidate rows were served for this selection - there is "
            "nothing to pair (no record, never a value of zero)."
        )
    else:
        if "no_common_period" in reasons:
            lines.append(
                f"**No common period** ({reasons['no_common_period']}) - the "
                "selected economies share no observed Y period, so no "
                "cross-sectional pair exists."
            )
        if "out_of_range" in reasons:
            window = (
                f"{sample.date_range[0]} to {sample.date_range[1]}"
                if sample.date_range is not None
                else "the requested window"
            )
            lines.append(
                f"**Out of range** ({reasons['out_of_range']}) - candidate "
                f"Y periods fall outside {window}."
            )
        present = [r for r in _MISSING_LEG_REASONS if r in reasons]
        if present:
            counts = ", ".join(f"{r} x{reasons[r]}" for r in present)
            glosses = "; ".join(f"{r}: {_MISSING_LEG_GLOSSES[r]}" for r in present)
            lines.append(
                f"**Missing legs** {counts} - a pair requires BOTH legs "
                f"observed, never filled ({glosses})."
            )
    lines.append(
        "**Recover:** widen the Y date window, reduce the lag (a positive k "
        "shifts X before the served grid), choose covered economies or "
        "indicators, or switch a transform to Level (raw)."
    )
    return "  \n".join(lines)


# --- U08: regression / window-comparison notes, captions and recovery ------------

# Exact strings pinned by the U08 contract (evidence/U08/contract.md, section A):
# the dashboard and the tests assert them verbatim. The ASCII hyphens and the
# "Do NOT" emphasis are part of the contract - do not "fix" them to en dashes.

REGRESSION_NOTE = (
    "Descriptive ordinary-least-squares fit of Y on X with an intercept, on the "
    "U07 paired sample. Pearson r, R², n and a 95% Student-t slope interval are "
    "reported where valid; undefined estimates are labeled, never fabricated. "
    "Association is not causation."
)
NO_CAUSAL_NOTE = (
    "No causal claim is made. A fitted slope or a correlation describes "
    "association in this sample only; it does not identify a causal effect. "
    "Time-series pairs are serially correlated and trending, so treat the fit and "
    "interval as descriptive, not inference."
)
WINDOW_NOTE = (
    "Editable historical windows (default 1990-2007, 2008-2019, 2020-latest) for "
    "compatible annual within-country data. Membership is by the Y observation "
    "year; actual coverage is reported and may be narrower than the nominal "
    "window. Trends, autocorrelation and structural changes differ across "
    "windows. Do NOT infer statistical significance from slope differences alone "
    "- no formal test of slope equality is performed; the comparison is "
    "descriptive."
)

# B's pinned estimator / assumptions / sample-policy constants, rendered VERBATIM
# (imported from views.regression - the single source of truth, never re-typed).
COVARIANCE_NOTE = COVARIANCE_ESTIMATOR
ASSUMPTIONS_NOTE = OLS_ASSUMPTIONS
SAMPLE_POLICY_NOTE = SAMPLE_POLICY

# Presentation convention: a window with at most this many pairs reads "sparse"
# (few pairs -> a wide, descriptive interval). The real 2020-latest Phillips
# window (n=5) is the pinned example; n=0 is named empty, never sparse.
SPARSE_WINDOW_MAX_N = 5

# Closed status reasons for an undefined fit (mirrors regression.FIT_STATUSES).
# "ok" is intentionally absent: a defined fit has no unavailable state.
_FIT_UNAVAILABLE_REASONS = {
    "constant_x": (
        "X is constant across the paired sample (zero X variance), so no slope "
        "or intercept can be estimated"
    ),
    "constant_y": (
        "Y is constant across the paired sample (zero Y variance): the slope is "
        "0, but correlation, R², SE and the interval are undefined"
    ),
    "insufficient_df": (
        "only 2 pairs (df=0): slope, intercept, r and R² are defined, but the "
        "standard error and the 95% interval are undefined"
    ),
    "insufficient_n": "only 1 pair: no relationship can be estimated from it",
    "empty": "the sample has no pairs: there is nothing to fit",
}


def _fit_estimate_text(fit, value) -> str:
    """Full-precision estimate text (assembly._fmt_value); an undefined estimate
    is named by the fit's status, never fabricated as a number or zero."""
    return _fmt_value(value, f"undefined: {fit.status}")


def _fit_ci_text(fit) -> str:
    """The slope interval at FULL precision, or missing named by status. Never
    an interval when either bound is undefined (df<1) - no fabricated bounds."""
    if fit.slope_ci_low is not None and fit.slope_ci_high is not None:
        return f"[{fit.slope_ci_low!r}, {fit.slope_ci_high!r}]"
    return _fmt_value(None, f"undefined: {fit.status}")


def _window_nominal_text(wf) -> str:
    """Nominal window range; a 'latest' end is named and, when resolved, the
    resolved end year is disclosed (an empty sample leaves it unresolved)."""
    end = "latest" if wf.nominal_end_year is None else str(wf.nominal_end_year)
    text = f"{wf.nominal_start_year}-{end}"
    if wf.nominal_end_year is None:
        if wf.resolved_end_year is not None:
            text += f" (resolved end {wf.resolved_end_year})"
        else:
            text += " (latest unresolved: empty sample)"
    return text


def _window_coverage_text(wf) -> str:
    """Actual Y-year coverage of the pairs inside the window; an empty window
    is named honestly (no pairs), never rendered as a span."""
    if wf.actual_start_year is None or wf.actual_end_year is None:
        return "no pairs in this window"
    return f"{wf.actual_start_year}-{wf.actual_end_year}"


def _window_size_flag(fit) -> str:
    """Presentation flag: an empty window is named (nothing fitted); a sparse
    window (<= SPARSE_WINDOW_MAX_N pairs) is flagged wide-interval/descriptive."""
    if fit.n == 0:
        return " · empty window (no pairs; nothing fitted, no value fabricated)"
    if fit.n <= SPARSE_WINDOW_MAX_N:
        return f" · sparse (n={fit.n}: wide interval, descriptive only)"
    return ""


def regression_caption(fit) -> str:
    """Labelled regression caption (U08): n, slope, intercept, Pearson r, R²,
    SE, the 95% slope CI, df and status - one short-labelled line per fact in
    the pair_caption style, full precision via assembly._fmt_value. Undefined
    estimates are named by status, never fabricated; the status line carries
    the engine's own note. Pure: no I/O, no streamlit/plotly.
    """
    pair_word = "pair" if fit.n == 1 else "pairs"
    lines = [
        (f"**Regression** OLS fit of Y on X with an intercept · status {fit.status}"),
        f"**n** {fit.n} {pair_word} · **df** {fit.df}",
        (
            f"**Slope** {_fit_estimate_text(fit, fit.slope)} · "
            f"**Intercept** {_fit_estimate_text(fit, fit.intercept)}"
        ),
        (
            f"**Pearson r** {_fit_estimate_text(fit, fit.pearson_r)} · "
            f"**R²** {_fit_estimate_text(fit, fit.r_squared)}"
        ),
        (
            f"**Slope SE** {_fit_estimate_text(fit, fit.slope_std_err)} · "
            f"**{fit.ci_level:.0%} slope CI** {_fit_ci_text(fit)}"
        ),
        f"**Status** {fit.status} — {fit.note}",
    ]
    return "  \n".join(lines)


def window_caption(wf) -> str:
    """Labelled window caption (U08): label, nominal range, actual coverage, n,
    slope, the 95% slope CI, R² and status. Full precision; an empty/sparse
    window is named honestly; undefined estimates named by status. Pure."""
    fit = wf.fit
    pair_word = "pair" if fit.n == 1 else "pairs"
    lines = [
        f"**Window** {wf.window.label} · nominal {_window_nominal_text(wf)}",
        f"**Actual coverage** {_window_coverage_text(wf)}",
        (
            f"**n** {fit.n} {pair_word}{_window_size_flag(fit)} · "
            f"**Slope** {_fit_estimate_text(fit, fit.slope)}"
        ),
        (
            f"**{fit.ci_level:.0%} slope CI** {_fit_ci_text(fit)} · "
            f"**R²** {_fit_estimate_text(fit, fit.r_squared)}"
        ),
        f"**Status** {fit.status} — {fit.note}",
    ]
    return "  \n".join(lines)


def fit_unavailable_message(fit) -> str:
    """Recovery when a fit is UNDEFINED (U08): name the closed status reason
    (constant_x / constant_y / insufficient_df / insufficient_n / empty), state
    that undefined estimates are labeled never fabricated, and give concrete
    recovery. A defined fit (status 'ok') has no unavailable state and raises;
    an unknown status raises (closed vocabulary). Pure."""
    if fit.status == "ok":
        raise ValueError(
            "fit_unavailable_message called for a defined fit (status 'ok'); "
            "every estimate is available - there is no unavailable state"
        )
    reason = _FIT_UNAVAILABLE_REASONS.get(fit.status)
    if reason is None:
        raise ValueError(
            f"unknown fit status {fit.status!r}; expected one of {FIT_STATUSES}"
        )
    return (
        f"**Fit unavailable** ({fit.status}) — {reason}. "
        f"n={fit.n}; undefined estimates are labeled, never fabricated. "
        "**Recover:** widen the Y date window, reduce the lag, or choose "
        "indicators/economies with variation in both legs."
    )


def window_unavailable_message(sample) -> str:
    """Recovery when window comparison is INCOMPATIBLE (U08): name the sample's
    frequency + mode and state that historical windows need compatible ANNUAL
    within-country time-series data. A compatible sample (annual time_series)
    has windows available and raises - the caller renders this BEFORE calling
    compare_windows (mirrors U07's incompatible-frequency guard). Pure."""
    if sample.frequency == "annual" and sample.mode == "time_series":
        raise ValueError(
            "window_unavailable_message called for a compatible sample "
            "(annual time_series); window comparison IS available"
        )
    return (
        f"**Window comparison unavailable** — this sample is {sample.frequency} "
        f"(mode {sample.mode}: {_pair_mode_label(sample.mode)}). Historical-window "
        "comparison needs compatible ANNUAL within-country time-series data "
        "(frequency 'annual', mode 'time_series'); membership is by the Y "
        "observation year. **Recover:** choose annual indicators and the "
        "within-country time-series mode, or read the full-sample fit "
        "descriptively."
    )


# --- U09: revision explorer notes and captions -----------------------------------

# Exact strings pinned by the U09 contract (evidence/U09/contract.md, section A):
# the dashboard and the tests assert them verbatim. The ASCII " - " hyphens are
# part of the contract - do not "fix" them to en dashes.

REVISION_NOTE = (
    "Revisions are descriptive: the latest stored value minus the earliest "
    "comparable stored value for the same economy, indicator, unit and observation "
    "period. A revision is not a causal effect and implies no forecast."
)
FIRST_STORED_NOTE = (
    "First stored is the earliest vintage held in the database - not a confirmed "
    "first release. The release calendar is unpopulated and release_time is a "
    "retrieval proxy, so no confirmed first-release date is claimed."
)
SINGLE_VINTAGE_NOTE = (
    "Only one stored vintage for this period - a revision is unavailable, not zero."
)
NO_MULTIVINTAGE_NOTE = (
    "No observation period has more than one stored vintage for this selection, so "
    "no revision can be computed. Stored vintages are shown as separate coverage "
    "spans (a verified alternative), never merged into a revision chain."
)
CONFLICTING_TIMESTAMP_NOTE = (
    "Release timestamps disagree with vintage order for some periods; chains are "
    "ordered by the verified vintage date and the conflict is flagged, not silently "
    "reordered."
)


def revision_bar_caption(rows: list[dict]) -> str:
    """Caption for the revision bar chart (U09): what a bar IS, how many
    periods are plotted, and which periods are unavailable - named, never
    plotted as zero. ``rows`` are ``revisions.revision_bar_rows`` output
    (period, delta, status, unit). Every count and period name derives from
    the rows passed in; beyond OBSERVED_PERIODS_LIST_MAX the unavailable
    periods are counted and named in the history table instead. Pure: no
    I/O, no streamlit/plotly.
    """
    ok = [r for r in rows if r["delta"] is not None]
    unavailable = [r for r in rows if r["delta"] is None]
    ok_word = "period" if len(ok) == 1 else "periods"
    lines = [
        (
            "**Revision bars** latest stored minus earliest comparable stored "
            "value per period (same economy, indicator, unit and observation "
            "period)."
        ),
        f"**Plotted** {len(ok)} {ok_word} with a comparable revision",
    ]
    if unavailable:
        un_word = "period" if len(unavailable) == 1 else "periods"
        if len(unavailable) <= OBSERVED_PERIODS_LIST_MAX:
            detail = " (" + ", ".join(r["period"] for r in unavailable) + ")"
        else:
            detail = " (each named in the history table)"
        lines.append(
            f"**Unavailable** {len(unavailable)} {un_word} - named, never "
            f"plotted as zero{detail}"
        )
    return "  \n".join(lines)


def revision_history_caption(rows: list[dict]) -> str:
    """Caption for the revision history table (U09): one row per observation
    period - first stored and latest stored vintage with their values, the
    stored-vintage count, the revision and its status - with the latest
    stored source linked on every row. ``rows`` are
    ``revisions.revision_history_rows`` output. Every stored vintage is
    retained (never overwritten); the full per-vintage audit travels in the
    CSV export. Every count derives from the rows passed in. Pure: no I/O,
    no streamlit/plotly.
    """
    n = len(rows)
    vintages = sum(r["n_vintages"] for r in rows)
    period_word = "period" if n == 1 else "periods"
    vintage_word = "vintage" if vintages == 1 else "vintages"
    lines = [
        (
            "**Revision history** one row per observation period: first stored "
            "and latest stored vintage with their values, the stored-vintage "
            "count, the revision and its status."
        ),
        f"**Coverage** {n} {period_word} · {vintages} stored {vintage_word}",
        (
            "**Sources** each row links the latest stored vintage's source; "
            "every stored vintage is retained, never overwritten (the full "
            "per-vintage audit is the CSV export)."
        ),
    ]
    return "  \n".join(lines)


# --- U10: historical replay and latest-releases notes and captions ---------------

# Exact strings pinned by the U10 contract (evidence/U10/contract.md, section A):
# the dashboard and the tests assert them verbatim. The ASCII " - " hyphens are
# part of the contract - do not "fix" them to en dashes. REPLAY_TIMEZONE_NOTE is
# pinned word-for-word (UTC timestamps + an inclusive UTC-day cutoff).

REPLAY_NOTE = (
    "Historical replay selects, for each observation period, the latest confirmed "
    "public release at or before the chosen UTC-day cutoff - a historical view "
    "separate from freshness. Rows without a verifiable confirmed release are "
    "excluded and reported, never filled or implied. Replay is descriptive; no "
    "causal claim is made."
)
REPLAY_TIMEZONE_NOTE = (
    "Confirmed release timestamps are UTC; the cutoff is a UTC day (inclusive)."
)
REPLAY_UNAVAILABLE_NOTE = (
    "History is UNAVAILABLE: no confirmed public release metadata exists for this "
    "selection. release_time is an ingestion proxy (it equals retrieval_time) and "
    "the release calendar is unpopulated, so no confirmed release date is claimed "
    "and nothing is fabricated. Every period is unverifiable and excluded."
)
REPLAY_INCOMPLETE_NOTE = (
    "Incomplete archive: some observation periods have a confirmed public release "
    "and are replayed; others have no verifiable release at or before the cutoff "
    "and are excluded. Every excluded period is named in the exclusions report - "
    "never filled or implied."
)
REPLAY_NO_RELEASE_NOTE = (
    "A period with no confirmed public release date is unverifiable and excluded "
    "from the replay - never shown as a value, a zero or an implied release."
)
REPLAY_LATEST_NOTE = (
    "Latest mode: each period shows its latest confirmed public release, with no "
    "historical cutoff. This is not a historical replay; choose a cutoff to see "
    "what was demonstrably available at an earlier date."
)

# Fixed order for naming replay exclusion reasons (deterministic text regardless
# of the exclusions' own order); mirrors the closed REPLAY_STATUSES vocabulary
# (every non-ok status). An unexpected reason is still named, never dropped.
_REPLAY_EXCLUSION_REASONS = ("no_confirmed_release", "after_cutoff", "empty")


def replay_history_caption(rows: list[dict]) -> str:
    """Caption for the replay history table (U10): one row per observation
    period - the selected vintage and value, its confirmed public release date
    and the replay status. ``rows`` are ``replay.replay_history_rows`` output
    (period, unit, selected_vintage, selected_value, confirmed_release, status,
    n_confirmed, n_available_at_cutoff, source, source_url). Every count and
    period name derives from the rows passed in; excluded periods are named,
    never filled or implied. Pure: no I/O, no streamlit/plotly.
    """
    if not rows:
        return "No observations to replay."
    ok = [r for r in rows if r["status"] == "ok"]
    excluded = [r for r in rows if r["status"] != "ok"]
    ok_word = "period" if len(ok) == 1 else "periods"
    lines = [
        (
            "**Replay history** one row per observation period: the selected "
            "vintage and value, its confirmed public release date and the replay "
            "status."
        ),
        (
            f"**Replayed** {len(ok)} {ok_word} with a confirmed public release "
            "(status ok)"
        ),
    ]
    if excluded:
        ex_word = "period" if len(excluded) == 1 else "periods"
        if len(excluded) <= OBSERVED_PERIODS_LIST_MAX:
            detail = " (" + ", ".join(r["period"] for r in excluded) + ")"
        else:
            detail = " (each named in the exclusions report)"
        lines.append(
            f"**Excluded** {len(excluded)} {ex_word} - named, never filled or "
            f"implied{detail}"
        )
    return "  \n".join(lines)


def replay_exclusions_caption(rows: list[dict]) -> str:
    """Caption for the replay exclusions report (U10): one row per excluded
    period with its reason and stored-vintage count. ``rows`` are
    ``replay.replay_exclusions_rows`` output (period, reason, detail,
    n_vintages). Reasons are counted in a fixed order and periods named (beyond
    OBSERVED_PERIODS_LIST_MAX they are counted and named in the table instead).
    Every count derives from the rows passed in; nothing is filled or implied.
    Pure: no I/O, no streamlit/plotly.
    """
    if not rows:
        return "No excluded periods to report."
    n = len(rows)
    period_word = "period" if n == 1 else "periods"
    reasons: dict[str, int] = {}
    for r in rows:
        reasons[r["reason"]] = reasons.get(r["reason"], 0) + 1
    ordered = [reason for reason in _REPLAY_EXCLUSION_REASONS if reason in reasons]
    ordered += sorted(set(reasons) - set(_REPLAY_EXCLUSION_REASONS))
    reason_text = " · ".join(f"{reason} x{reasons[reason]}" for reason in ordered)
    lines = [
        (
            f"**Exclusions** {n} {period_word} excluded from the replay - named, "
            "never filled or implied."
        ),
        f"**Reasons** {reason_text}",
    ]
    if n <= OBSERVED_PERIODS_LIST_MAX:
        lines.append("**Periods** " + ", ".join(r["period"] for r in rows))
    else:
        lines.append(f"**Periods** {n} periods (each named in the exclusions table)")
    return "  \n".join(lines)


def latest_releases_caption(rows: list[dict]) -> str:
    """Caption for the Overview latest-releases panel (U10): per headline
    indicator, the latest STORED snapshot (vintage) is shown separately from
    confirmed PUBLIC availability. ``rows`` are ``replay.latest_releases_rows``
    output (indicator_id, title, latest_stored_vintage, latest_stored_period,
    latest_confirmed_release, public_availability, source, source_url). Series
    with no confirmed release date are named unavailable, never implied. Every
    count derives from the rows passed in. Pure: no I/O, no streamlit/plotly.
    """
    if not rows:
        return "No headline indicators to report."
    confirmed = [r for r in rows if r["public_availability"] == "confirmed"]
    unavailable = [r for r in rows if r["public_availability"] != "confirmed"]
    conf_word = "indicator" if len(confirmed) == 1 else "indicators"
    lines = [
        (
            "**Latest releases** per headline indicator: the latest stored "
            "snapshot (vintage) is shown separately from confirmed public "
            "availability."
        ),
        (
            f"**Confirmed** {len(confirmed)} {conf_word} with a confirmed public "
            "release date"
        ),
    ]
    if unavailable:
        un_word = "indicator" if len(unavailable) == 1 else "indicators"
        if len(unavailable) <= OBSERVED_PERIODS_LIST_MAX:
            detail = " (" + ", ".join(r["title"] for r in unavailable) + ")"
        else:
            detail = " (each named in the panel)"
        lines.append(
            f"**Unavailable** {len(unavailable)} {un_word} - no confirmed release "
            f"date, named never implied{detail}"
        )
    return "  \n".join(lines)


# --- U11: evidence-linked AI briefing notes --------------------------------------

# Exact strings pinned by the U11 contract (evidence/U11/contract.md): the
# dashboard and the tests assert them verbatim. The ASCII " - " hyphens are
# part of the contract - do not "fix" them to en dashes. Every note is
# banned-phrase-free (check_prose): no causal/advice/forecast/merit literal.

BRIEFING_THEMATIC_NOTE = (
    "Thematic presentation: every entry derives from a validated claim and the "
    "observation it cites - nothing else is shown. Values are display-rounded "
    "(2 decimals); full precision and every provenance field stay in the "
    "methodology expander and the Country table. Nothing is imputed or "
    "zero-filled; a missing value is named with its reason, never shown as zero."
)
BRIEFING_METHODOLOGY_NOTE = (
    "Methodology (expandable): per-claim period, source, vintage and "
    "calculation, every adjudicated claim - including rejected ones with their "
    "honest status - the deterministic-fallback label when applicable, and the "
    "full auditable briefing document. Rejected claims are recorded, never "
    "shown as statements."
)
BRIEFING_CONFLICT_NOTE = (
    "Conflicting signals compare directions only across compatible time "
    "windows: equal frequency and aligned consecutive periods. Incompatible "
    "windows are named, never compared. The comparison is descriptive; no "
    "causal claim is made."
)
BRIEFING_PREVIEW_NOTE = (
    "The Overview preview shows an existing matching verified briefing only. "
    "It is read-only and makes no generation request. To create one, press "
    "Generate briefing on the AI briefing tab - each press is one paid "
    "generation."
)
BRIEFING_STALE_NOTE = (
    "The stored briefing was invalidated: its context (economy / as-of date / "
    "data version) changed. Press Generate briefing to run the current context."
)


# --- U14: vintage archive, release-evidence marks and three-point notes ------------

# Exact strings pinned by the U14 contract (evidence/U14/contract.md, Subagent A):
# the dashboard and the tests assert them verbatim. The ASCII " - " hyphens are
# part of the contract - do not "fix" them to en dashes. The archive view is
# STORED-snapshot visibility (ALFRED), never a public-availability claim; the
# official replay stays the U10 confirmed-release engine.

ARCHIVE_VIEW_NOTE = "Archive view as of the cutoff: the latest STORED vintage visible at that date (ALFRED archive visibility). This is an archive view, not a claim of confirmed public availability - official replay above selects by confirmed public release."
CONFIRMED_RELEASE_NOTE = "Confirmed releases for this selection come from the official FRED release calendar (release 53, Gross Domestic Product) mapped to ALFRED vintages: a vintage whose date is an official release date carries that publication DATE. Date precision only - the calendar publishes dates, not timestamps; stored at midnight UTC and replayed at UTC-day granularity. Vintages without an official release date stay archive-only."
FIRST_RELEASE_MARKS_NOTE = "First stored, earliest archive-visible and confirmed first release are marked separately. First stored is the earliest vintage held in the database; earliest archive-visible is the earliest ALFRED vintage carrying the period; confirmed first release is the earliest official-calendar-mapped publication - never inferred from ingestion."
SAME_VALUE_NOTE = "Same-value vintages are retained and annotated separately: a republication with an unchanged value is a genuine zero revision, not a missing revision."
THREE_POINT_NOTE = "Three-point comparison: the day before the first confirmed release (nothing public yet), the first confirmed release, and the first later confirmed release with a different value. Deltas are exact; an unavailable point is named, never zero-filled."


def archive_history_caption(rows: list[dict]) -> str:
    """Caption for the archive-history table (U14): one row per observation
    period - the latest STORED vintage visible at the cutoff, its value and
    the archive status. ``rows`` are ``vintage_archive.archive_history_rows``
    output (period, unit, selected_vintage, selected_value, status,
    n_visible_at_cutoff, source, source_url). This is the ARCHIVE VIEW
    (ALFRED stored-snapshot visibility), NOT confirmed public availability -
    official replay by confirmed public release is the separate U10 view.
    Every count and period name derives from the rows passed in; excluded
    periods are named, never filled or implied. Pure: no I/O, no
    streamlit/plotly.
    """
    if not rows:
        return "No observations in the archive view."
    ok = [r for r in rows if r["status"] == "ok"]
    excluded = [r for r in rows if r["status"] != "ok"]
    ok_word = "period" if len(ok) == 1 else "periods"
    lines = [
        (
            "**Archive history** one row per observation period: the latest "
            "stored vintage visible at the cutoff, its value and the archive "
            "status - an archive view (ALFRED visibility), not confirmed "
            "public availability."
        ),
        (
            f"**Visible** {len(ok)} {ok_word} with a stored vintage at or "
            "before the cutoff (status ok)"
        ),
    ]
    if excluded:
        ex_word = "period" if len(excluded) == 1 else "periods"
        if len(excluded) <= OBSERVED_PERIODS_LIST_MAX:
            detail = " (" + ", ".join(r["period"] for r in excluded) + ")"
        else:
            detail = " (each named in the exclusions report)"
        lines.append(
            f"**Excluded** {len(excluded)} {ex_word} - named, never filled or "
            f"implied{detail}"
        )
    lines.append(
        "**Sources** each row links the selected stored vintage's source; "
        "official replay by confirmed public release is the separate U10 view."
    )
    return "  \n".join(lines)


def vintage_marks_caption(rows: list[dict]) -> str:
    """Caption for the release-evidence marks table (U14): per observation
    period, first stored / earliest archive-visible / confirmed first release
    are marked SEPARATELY (never inferred from ingestion), with the stored
    vintage count and the value-change vs same-value transition counts (a
    same-value republication is a genuine zero revision, annotated
    separately). ``rows`` are ``vintage_archive.vintage_marks`` output. Every
    count derives from the rows passed in; periods without a confirmed first
    release are named unavailable, never implied. Pure: no I/O, no
    streamlit/plotly.
    """
    if not rows:
        return "No vintage marks to report."
    n = len(rows)
    vintages = sum(r["n_vintages"] for r in rows)
    changes = sum(r["n_value_changes"] for r in rows)
    same = sum(r["n_same_value_transitions"] for r in rows)
    confirmed = [r for r in rows if r["confirmed_first_release"] is not None]
    unconfirmed = [r for r in rows if r["confirmed_first_release"] is None]
    period_word = "period" if n == 1 else "periods"
    vintage_word = "vintage" if vintages == 1 else "vintages"
    change_word = "change" if changes == 1 else "changes"
    same_word = "transition" if same == 1 else "transitions"
    conf_word = "period" if len(confirmed) == 1 else "periods"
    lines = [
        (
            "**Vintage marks** per observation period: first stored, earliest "
            "archive-visible and confirmed first release are marked separately "
            "- never inferred from ingestion."
        ),
        f"**Coverage** {n} {period_word} · {vintages} stored {vintage_word}",
        (
            f"**Transitions** {changes} value {change_word} · {same} same-value "
            f"{same_word} (a genuine zero revision, annotated separately)"
        ),
        (
            f"**Confirmed first release** {len(confirmed)} {conf_word} with an "
            "official-calendar-mapped publication date"
        ),
    ]
    if unconfirmed:
        un_word = "period" if len(unconfirmed) == 1 else "periods"
        if len(unconfirmed) <= OBSERVED_PERIODS_LIST_MAX:
            detail = " (" + ", ".join(r["period"] for r in unconfirmed) + ")"
        else:
            detail = " (each named in the marks table)"
        lines.append(
            f"**Unavailable** {len(unconfirmed)} {un_word} - no confirmed first "
            f"release, named never implied{detail}"
        )
    return "  \n".join(lines)


def three_point_caption(comparison_rows: list[dict]) -> str:
    """Caption for the three-point comparison table (U14): the day before the
    first confirmed release, the first confirmed release and the first later
    confirmed release with a different value. ``comparison_rows`` are the
    THREE display rows of ``vintage_archive.three_timepoints`` (timepoint,
    cutoff, status, vintage, value, confirmed_release). Every count derives
    from the rows passed in; an unavailable point is named by its timepoint,
    never zero-filled. The fixed revision-fallback line discloses (main
    approval 2026-12-16) that with no later distinct revision the
    after-revision point falls back to the latest confirmed release, and
    with only ONE confirmed release the comparison is not verified
    (verified False) - never a fabricated second value. Pure: no I/O, no
    streamlit/plotly.
    """
    if not comparison_rows:
        return "No three-point comparison to report."
    ok = [r for r in comparison_rows if r["status"] == "ok"]
    unavailable = [r for r in comparison_rows if r["status"] != "ok"]
    lines = [
        (
            "**Three-point comparison** the day before the first confirmed "
            "release, the first confirmed release and the first later confirmed "
            "release with a different value - deltas exact, an unavailable "
            "point named never zero-filled."
        ),
        (
            "**Revision fallback** with no later confirmed release carrying a "
            "different value, the after-revision point falls back to the latest "
            "confirmed release (a genuine zero revision when values repeat); "
            "with only one confirmed release there is no revision point and the "
            "comparison is not verified (verified False) - never a fabricated "
            "second value."
        ),
        (
            f"**Points** {len(ok)} of {len(comparison_rows)} with a confirmed "
            "release at the cutoff (status ok)"
        ),
    ]
    if unavailable:
        point_word = "point" if len(unavailable) == 1 else "points"
        names = ", ".join(r["timepoint"] for r in unavailable)
        lines.append(
            f"**Unavailable** {len(unavailable)} {point_word} - named, never "
            f"zero-filled ({names})"
        )
    return "  \n".join(lines)
