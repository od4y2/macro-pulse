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
    _fmt_value,
    comparison_matrix,
    country_view_rows,
    covered_countries,
    latest_observed_by_country,
    provenance_rows,
)
from macropulse.views.labels import (
    ASSUMPTIONS_NOTE,
    BRIEFING_THEMATIC_NOTE,
    CONFLICTING_TIMESTAMP_NOTE,
    COVARIANCE_NOTE,
    NO_CAUSAL_NOTE,
    REVISION_NOTE,
    SAMPLE_POLICY_NOTE,
    WINDOW_NOTE,
    _fit_ci_text,
    _fit_estimate_text,
    _matched_span_text,
    _pair_indicator_name,
    _pair_mode_label,
    _pair_transform_label,
    _window_coverage_text,
    _window_nominal_text,
    _window_size_flag,
    quality_badge,
)
from macropulse.views.naming import display_name, unit_display
from macropulse.views.revisions import RevisionChain, revision_delta_display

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


# --- U05: comparison bar/heatmap fallbacks and empty-state recovery --------------


def bar_text_summary(entries: list[dict], mode: str, meta: dict) -> str:
    """Component-free fallback for the bar views (U05), rendered FIRST.

    ``mode`` is "common" (one shared period) or "latest" (each country's
    own latest observed period - the dates differ and every line discloses
    its own). ``meta`` carries the indicator display name under "name"
    (optional, falls back to "Comparison") and the shared period under
    "period" (common mode; falls back to the entries' own period). One
    line per country in entry order: full-precision value (``repr`` -
    exactly the table formatting), period, unit and provenance, in the
    same bullet style as ``comparison_text_summary``. Empty entries yield
    an explicit no-bar line; an unknown mode raises ValueError.
    """
    if mode not in ("common", "latest"):
        raise ValueError(f"unknown bar mode {mode!r}; expected 'common' or 'latest'")
    name = meta.get("name") or "Comparison"
    if not entries:
        return (
            f"**{name}** — no observed value for any selected country; "
            "no bars are drawn (missing is never zero)."
        )
    if mode == "common":
        period = meta.get("period") or entries[0]["period"]
        header = f"**{name}** — common period {period}, one bar per country:"
    else:
        header = (
            f"**{name}** — latest available per country "
            "(each bar's own observed period; the dates differ):"
        )
    lines = [header]
    for e in entries:
        lines.append(
            _observed_line(e["country"], unit_display(e["unit"]), e, repr(e["value"]))
        )
    return "\n".join(lines)


def heatmap_text_summary(matrix: dict) -> str:
    """Counts-only fallback for the heatmap (U05) - no table reference.

    N countries × M periods; K observed cells, L missing cells. Missing is
    blank, never zero; a real 0.0 counts as observed. Reused on Overview,
    so the text must not assume the comparison matrix table is present.
    """
    n = len(matrix["countries"])
    m = len(matrix["periods"])
    observed = sum(1 for row in matrix["z"] for v in row if v is not None)
    missing = n * m - observed
    return (
        f"Heatmap: {n} {'country' if n == 1 else 'countries'} × "
        f"{m} {'period' if m == 1 else 'periods'}; "
        f"{observed} observed {'cell' if observed == 1 else 'cells'}, "
        f"{missing} missing {'cell' if missing == 1 else 'cells'} "
        "(blank - never zero)."
    )


def empty_comparison_message(
    all_obs: list[dict], selected: list[str], indicator_id: str
) -> str:
    """Recovery when the filtered selection has NO rows (U05).

    Names the selected countries without rows, states whether the
    indicator has any coverage at all (observed values elsewhere, rows
    without values, or nothing served), and gives concrete recovery:
    press the "All covered" / "Default (3 covered)" preset, select a
    covered country, or choose another indicator. Never infers a value.
    """
    served = {o["country_iso3"] for o in all_obs}
    without_rows = [c for c in selected if c not in served]
    covered = covered_countries(all_obs, sorted(served))
    names = ", ".join(without_rows or selected) or "none"
    lines = [
        (
            f"**{indicator_id}** has no rows for the selected countries "
            f"({names}); nothing is inferred or zero-filled."
        )
    ]
    if covered:
        lines.append(
            "This indicator IS covered elsewhere: observed values exist for "
            + ", ".join(covered)
            + "."
        )
        lines.append(
            '**Recover:** press the "All covered" or "Default (3 covered)" '
            f"preset, select a covered country ({', '.join(covered[:3])}), "
            "or choose another indicator."
        )
    elif all_obs:
        lines.append(
            "Rows are served for this indicator but NONE has an observed "
            "value, so no country is covered."
        )
        lines.append(
            "**Recover:** choose another indicator - no preset can select "
            "a covered country for this one."
        )
    else:
        lines.append("No rows are served for this indicator at all.")
        lines.append(
            "**Recover:** choose another indicator - no preset can select "
            "a covered country for this one."
        )
    return "\n".join(lines)


def no_common_period_message(observations: list[dict], country_order: list[str]) -> str:
    """Recovery when NO period is observed for ALL selected countries.

    Names each selected country's last observed period (or "no observed
    value"), states the no-common-period fact, and offers concrete
    recovery: the Line or Country-by-time heatmap views (each country's
    own dates, gaps named), deselecting uncovered countries, another
    indicator, or the latest-available bar mode (each bar's date is
    disclosed). Never mixes dates silently.
    """
    latest = latest_observed_by_country(observations, country_order)
    lines = [
        (
            "**No common period** - no period is observed for ALL selected "
            "countries, so a common-period bar comparison cannot be drawn."
        )
    ]
    for country in country_order:
        row = latest[country]
        if row is None:
            lines.append(f"- **{country}**: no observed value")
        else:
            lines.append(f"- **{country}**: last observed period {row['period']}")
    lines.append(
        "**Recover:** switch to the Line or Country-by-time heatmap view "
        "(each country's own dates, gaps named), deselect uncovered "
        "countries, choose another indicator, or use the latest-available "
        "bar mode (each bar's own date is disclosed)."
    )
    return "\n".join(lines)


# --- U06: indexed comparison fallback (component-free, rendered FIRST) ----------


def indexed_text_summary(
    indicator_name: str,
    country_order: list[str],
    base_period: str,
    base_values: dict[str, float],
    series: dict[str, list[dict]],
) -> str:
    """Component-free fallback for the Indexed line mode (U06), rendered FIRST.

    Names the indicator, the ONE common base period (= 100 for every
    selected country), each country's base value (``repr`` - full
    precision), the formula I(t) = 100 × X(t) / X(base), and each country's
    latest OBSERVED indexed value + its period (max observed period, with
    provenance in the same bullet style as ``comparison_text_summary``).
    A country whose served rows are all missing is named as having no
    observed value (the latest missing period and its reason); a country
    with no rows at all is named as having no record - never a fabricated
    index. Deterministic; no rounding, no interpolation, no zero-fill.
    """
    lines = [
        (
            f"**{indicator_name}** — indexed to the common base {base_period} "
            "(= 100 for every selected country); I(t) = 100 × X(t) / X(base)."
        ),
        "Base values: " + " · ".join(f"{c} {v!r}" for c, v in base_values.items()),
    ]
    for country in country_order:
        rows = series.get(country, [])
        if not rows:
            lines.append(f"- **{country}**: no record for this indicator")
            continue
        observed = [r for r in rows if r["indexed"] is not None]
        if not observed:
            last = max(rows, key=lambda r: r["period"])
            reason = last["missing_reason"] or "no reason recorded"
            lines.append(
                f"- **{country}**: no observed value — latest period "
                f"{last['period']} is missing ({reason}); vintage "
                f"{last['vintage']}, evidence {last['evidence_label']}, "
                f"quality {quality_badge(last['quality_grade'])}"
            )
            continue
        latest = max(observed, key=lambda r: r["period"])
        lines.append(
            f"- **{country}**: indexed {latest['indexed']!r} — period "
            f"{latest['period']}, vintage {latest['vintage']}, evidence "
            f"{latest['evidence_label']}, "
            f"quality {quality_badge(latest['quality_grade'])}"
        )
    return "\n".join(lines)


# --- U07: Research lab paired-sample fallback (component-free, rendered FIRST) ---


def pair_text_summary(sample) -> str:
    """Component-free fallback for the Research lab paired sample (U07),
    rendered FIRST (U02).

    Starts with ``SUMMARY_PREAMBLE``, then names the mode, the X/Y indicator
    names + units, transforms (applied before pairing), lag, frequency,
    vintage policy, aggregation (if any), the pair count, the matched
    Y-period span and the exclusion count. Each selected country gets its
    latest pair (max Y period, tie: max X period) as a headline bullet at
    FULL precision (``repr``) with both legs' periods, vintages, evidence
    labels and quality grades; an aggregated leg discloses its contributing
    observed-member count. A country with no pair is named; a zero-pair
    sample is named honestly (no fabricated value, no invented span). Ends
    with the association-not-causation + serial-correlation caveat: U07 is
    descriptive association only, never inference or a causal claim.

    ``sample`` is a PairSample-shaped object whose points/exclusions expose
    the pinned PairedPoint/PairExclusion fields (attribute access). Pure:
    no streamlit/plotly import, no I/O, no clock; deterministic.
    """
    n = len(sample.points)
    step_word = "step" if sample.lag_steps == 1 else "steps"
    pair_word = "pair" if n == 1 else "pairs"
    aggregation = sample.aggregation if sample.aggregation is not None else "none"
    lines = [
        SUMMARY_PREAMBLE,
        (
            f"**Paired sample** — {_pair_mode_label(sample.mode)}: "
            f"X = {_pair_indicator_name(sample.x_indicator)} "
            f"({unit_display(sample.x_unit)}), "
            f"Y = {_pair_indicator_name(sample.y_indicator)} "
            f"({unit_display(sample.y_unit)})."
        ),
        (
            f"- **Transforms** X: {_pair_transform_label(sample.x_transform)} · "
            f"Y: {_pair_transform_label(sample.y_transform)} — applied before "
            "pairing on exact calendar keys"
        ),
        (
            f"- **Lag** k={sample.lag_steps} {sample.frequency} {step_word} — "
            "X at t-k paired with Y at t"
        ),
        (
            f"- **Frequency** {sample.frequency} · "
            f"**Vintage policy** {sample.vintage_policy}"
        ),
        f"- **Aggregation** {aggregation}",
        (
            f"- **Pairs** {n} {pair_word} · matched Y periods "
            f"{_matched_span_text(sample.matched_y_periods)}"
        ),
        (
            f"- **Exclusions** {len(sample.exclusions)} — named in the exclusions "
            "table; a pair requires both legs observed, missing is never filled"
        ),
    ]
    if n == 0:
        lines.append(
            "- **No pairs** — this sample is empty by design; no value is "
            "inferred, interpolated or zero-filled."
        )
    by_country: dict[str, list] = {}
    for p in sample.points:
        by_country.setdefault(p.country_iso3, []).append(p)
    for country in sample.countries:
        pts = by_country.get(country, [])
        if not pts:
            lines.append(
                f"- **{country}**: no pair — every candidate excluded "
                "(see the exclusions table)"
            )
            continue
        latest = max(pts, key=lambda p: (p.y_period, p.x_period))
        x_agg = (
            f" (annual mean of {latest.x_aggregation_n} observed members)"
            if latest.x_aggregation_n is not None
            else ""
        )
        y_agg = (
            f" (annual mean of {latest.y_aggregation_n} observed members)"
            if latest.y_aggregation_n is not None
            else ""
        )
        lines.append(
            f"- **{country}**: X {latest.x_value!r} ({latest.x_period})"
            f"{x_agg} · Y {latest.y_value!r} ({latest.y_period}){y_agg} — "
            f"vintage X {latest.x_vintage} / Y {latest.y_vintage}, "
            f"evidence X {latest.x_evidence_label} / "
            f"Y {latest.y_evidence_label}, "
            f"quality X {quality_badge(latest.x_quality_grade)} / "
            f"Y {quality_badge(latest.y_quality_grade)}"
        )
    lines.append(
        "Association is not causation; time-series pairs are serially "
        "correlated, so treat any pattern as descriptive, not inference."
    )
    return "\n".join(lines)


# --- U08: regression / window-comparison fallbacks (component-free, FIRST) -------


def regression_text_summary(sample, fit) -> str:
    """Component-free fallback for the U08 regression panel, rendered FIRST (U02).

    Starts with ``SUMMARY_PREAMBLE``, then names the X/Y indicator names + units,
    n, slope, intercept, Pearson r, R², SE, the 95% slope CI, df and status at
    FULL precision (``assembly._fmt_value`` via the labels helpers; undefined
    estimates named by status, never fabricated), discloses the covariance
    estimator, OLS assumptions and sample policy (B's pinned constants, verbatim)
    and ends with the no-causal-claim + serial-correlation caveat. ``sample`` is
    a PairSample-shaped object; ``fit`` is B's RegressionFit (attribute access).
    Pure: no component bundle, no I/O, no clock; deterministic.
    """
    pair_word = "pair" if fit.n == 1 else "pairs"
    lines = [
        SUMMARY_PREAMBLE,
        (
            f"**Regression** — descriptive OLS fit of Y on X with an intercept: "
            f"X = {_pair_indicator_name(sample.x_indicator)} "
            f"({unit_display(sample.x_unit)}), "
            f"Y = {_pair_indicator_name(sample.y_indicator)} "
            f"({unit_display(sample.y_unit)})."
        ),
        f"- **n** {fit.n} {pair_word} · **df** {fit.df} · **status** {fit.status}",
        (
            f"- **Slope** {_fit_estimate_text(fit, fit.slope)} · "
            f"**Intercept** {_fit_estimate_text(fit, fit.intercept)}"
        ),
        (
            f"- **Pearson r** {_fit_estimate_text(fit, fit.pearson_r)} · "
            f"**R²** {_fit_estimate_text(fit, fit.r_squared)}"
        ),
        (
            f"- **Slope SE** {_fit_estimate_text(fit, fit.slope_std_err)} · "
            f"**{fit.ci_level:.0%} slope CI** {_fit_ci_text(fit)}"
        ),
        f"- **Status note** {fit.note}",
        f"- **Covariance estimator** {COVARIANCE_NOTE}",
        f"- **Assumptions** {ASSUMPTIONS_NOTE}",
        f"- **Sample policy** {SAMPLE_POLICY_NOTE}",
        NO_CAUSAL_NOTE,
    ]
    return "\n".join(lines)


def window_comparison_summary(sample, window_fits) -> str:
    """Component-free fallback for the U08 window comparison, rendered FIRST.

    Starts with ``SUMMARY_PREAMBLE``, names the X/Y indicators + units and the
    Y-year membership rule, then one bullet per window (in order): label, nominal
    range, actual coverage, n, slope, the 95% slope CI, R² and status at FULL
    precision. Empty windows are named (nothing fitted, no value fabricated) and
    sparse windows flagged (wide interval, descriptive only). Ends with the
    WINDOW_NOTE caution verbatim (trends/autocorrelation/structural change; no
    significance from slope differences alone). Pure; deterministic.
    """
    lines = [
        SUMMARY_PREAMBLE,
        (
            f"**Window comparison** — X = "
            f"{_pair_indicator_name(sample.x_indicator)} "
            f"({unit_display(sample.x_unit)}), "
            f"Y = {_pair_indicator_name(sample.y_indicator)} "
            f"({unit_display(sample.y_unit)}); membership by the Y observation "
            "year (inclusive)."
        ),
    ]
    if not window_fits:
        lines.append("- **No windows** — no window fits to compare.")
    for wf in window_fits:
        fit = wf.fit
        pair_word = "pair" if fit.n == 1 else "pairs"
        lines.append(
            f"- **{wf.window.label}** (nominal {_window_nominal_text(wf)}): "
            f"actual coverage {_window_coverage_text(wf)} · "
            f"n {fit.n} {pair_word}{_window_size_flag(fit)} · "
            f"slope {_fit_estimate_text(fit, fit.slope)} · "
            f"{fit.ci_level:.0%} CI {_fit_ci_text(fit)} · "
            f"R² {_fit_estimate_text(fit, fit.r_squared)} · status {fit.status}"
        )
    lines.append(WINDOW_NOTE)
    return "\n".join(lines)


# --- U09: revision explorer fallback (component-free, rendered FIRST) -------------


def revision_text_summary(chains: list[RevisionChain]) -> str:
    """Component-free fallback for the U09 revision explorer, rendered FIRST.

    Starts with ``SUMMARY_PREAMBLE``, then names the selection (country /
    indicator / unit), the chain count and how many chains carry a comparable
    revision (status ok), and one bullet per period: first stored -> latest
    stored vintage and value at FULL precision (``assembly._fmt_value`` -
    missing named with its reason, never blank or zero) plus the revision via
    B's ``revision_delta_display`` (single vintage -> "unavailable (single
    vintage)", NEVER a zero; a genuine 0.0 revision reads "0 pp"). A flagged
    timestamp conflict is disclosed verbatim. Closes with REVISION_NOTE (the
    no-causal / no-forecast caveat). Empty chains -> an honest "no stored
    vintages" summary, still preamble-first. ``chains`` are B's RevisionChain
    objects (attribute access). Pure: no component bundle, no I/O, no clock;
    deterministic.
    """
    if not chains:
        lines = [
            SUMMARY_PREAMBLE,
            (
                "**Revision explorer** — no stored vintages for this "
                "selection; no revision can be computed (unavailable, "
                "never zero)."
            ),
            REVISION_NOTE,
        ]
        return "\n".join(lines)
    countries = sorted({c.country_iso3 for c in chains})
    indicators = sorted({c.indicator_id for c in chains})
    units = sorted({c.unit for c in chains})
    n_ok = sum(1 for c in chains if c.status == "ok")
    chain_word = "chain" if len(chains) == 1 else "chains"
    lines = [
        SUMMARY_PREAMBLE,
        (
            f"**Revision explorer** — {', '.join(countries)} · "
            f"{', '.join(_pair_indicator_name(i) for i in indicators)} "
            f"({', '.join(unit_display(u) for u in units)}):"
        ),
        (
            f"- **Chains** {len(chains)} period {chain_word} · {n_ok} with a "
            "comparable revision (status ok)"
        ),
    ]
    for c in chains:
        unit = unit_display(c.unit)
        if c.first_stored is None or c.latest_stored is None:
            lines.append(
                f"- **{c.period}** ({unit}): no stored vintage - revision "
                f"{revision_delta_display(c)}"
            )
            continue
        first, latest = c.first_stored, c.latest_stored
        first_text = _fmt_value(first.value, first.missing_reason)
        latest_text = _fmt_value(latest.value, latest.missing_reason)
        vintage_word = "vintage" if c.n_vintages == 1 else "vintages"
        lines.append(
            f"- **{c.period}** ({unit}, {c.n_vintages} {vintage_word}): "
            f"first stored {first.vintage} {first_text} -> "
            f"latest stored {latest.vintage} {latest_text} · "
            f"revision {revision_delta_display(c)}"
        )
    if any(c.timestamp_conflict for c in chains):
        lines.append(CONFLICTING_TIMESTAMP_NOTE)
    lines.append(REVISION_NOTE)
    return "\n".join(lines)


# --- U10: historical replay / latest-releases fallbacks (component-free, FIRST) ---


def replay_text_summary(result) -> str:
    """Component-free fallback for the U10 historical replay panel, rendered
    FIRST (U02).

    Starts with ``SUMMARY_PREAMBLE``, then names the mode ("latest" or the
    historical cutoff date), the replayed/excluded period counts and the archive
    state (available / incomplete / unavailable). ``result`` is a ReplayResult-
    shaped object (attribute access: mode, cutoff, n_ok, n_groups,
    n_excluded_no_release, n_excluded_after_cutoff, archive_state,
    confirmed_release_count, selections) - duck-typed so this module never
    imports the concurrently-built replay engine at module load. When the
    archive is unavailable it explicitly reports UNAVAILABLE history (no
    confirmed release metadata; nothing fabricated). Closes with the
    descriptive / no-causal-claim caveat. Pure: no component bundle, no I/O, no
    clock; deterministic.
    """
    if result.mode == "latest":
        mode_text = "latest (no historical cutoff)"
    else:
        mode_text = f"historical cutoff {result.cutoff.isoformat()}"
    n_excluded = result.n_excluded_no_release + result.n_excluded_after_cutoff
    ok_word = "period" if result.n_ok == 1 else "periods"
    group_word = "group" if result.n_groups == 1 else "groups"
    lines = [
        SUMMARY_PREAMBLE,
        f"**Historical replay** — mode {mode_text}.",
        (
            f"- **Replayed** {result.n_ok} {ok_word} (status ok) of "
            f"{result.n_groups} period {group_word}"
        ),
        (
            f"- **Excluded** {n_excluded} - no confirmed release "
            f"{result.n_excluded_no_release} · after cutoff "
            f"{result.n_excluded_after_cutoff}"
        ),
        (
            f"- **Archive** {result.archive_state} · "
            f"{result.confirmed_release_count} confirmed release dates"
        ),
    ]
    if result.archive_state == "unavailable":
        lines.append(
            "- **History unavailable** - no confirmed public release metadata; "
            "every period is unverifiable and excluded (nothing fabricated)."
        )
        lines.append(
            "History is UNAVAILABLE: release_time is an ingestion proxy (it equals "
            "retrieval_time) and the release calendar is unpopulated, so no "
            "confirmed release date is claimed."
        )
    elif result.archive_state == "incomplete":
        lines.append(
            "Incomplete archive: some periods have a confirmed public release and "
            "are replayed; others are excluded and named in the exclusions report "
            "- never filled or implied."
        )
    lines.append(
        "Replay is descriptive: it shows which observations were demonstrably "
        "available at the cutoff. No causal claim is made."
    )
    return "\n".join(lines)


def latest_releases_text_summary(rows: list[dict]) -> str:
    """Component-free fallback for the U10 Overview latest-releases panel,
    rendered FIRST (U02).

    Starts with ``SUMMARY_PREAMBLE``, then distinguishes the latest STORED
    snapshot (vintage + period) from confirmed PUBLIC availability per headline
    indicator, and names every series whose public availability is unavailable
    (no confirmed release date - never implied). ``rows`` are
    ``replay.latest_releases_rows`` output (indicator_id, title,
    latest_stored_vintage, latest_stored_period, latest_confirmed_release,
    public_availability, source, source_url). Empty rows yield an explicit
    no-indicator line, still preamble-first. Pure: no component bundle, no I/O,
    no clock; deterministic.
    """
    lines = [
        SUMMARY_PREAMBLE,
        (
            "**Latest releases** — per headline indicator, the latest stored "
            "snapshot (vintage) is distinct from confirmed public availability:"
        ),
    ]
    if not rows:
        lines.append("- No headline indicators to report.")
        return "\n".join(lines)
    for r in rows:
        stored = (
            f"stored vintage {r['latest_stored_vintage']} "
            f"(period {r['latest_stored_period']})"
        )
        if r["public_availability"] == "confirmed":
            public = f"public release {r['latest_confirmed_release']} (confirmed)"
        else:
            public = "public availability unavailable (no confirmed release date)"
        lines.append(f"- **{r['title']}**: {stored} · {public}")
    unavailable = [r["title"] for r in rows if r["public_availability"] != "confirmed"]
    if unavailable:
        lines.append(
            "**Unavailable series** (no confirmed public release date): "
            + ", ".join(unavailable)
            + "."
        )
    return "\n".join(lines)


# --- U11: thematic AI briefing fallback (component-free, rendered FIRST) ----------


def briefing_text_summary(sections: list[dict], summary_lead: str) -> str:
    """Component-free fallback for the U11 thematic briefing, rendered FIRST (U02).

    Starts with ``SUMMARY_PREAMBLE``, then wraps ``summary_lead`` (the
    deterministic thematic lead from ``briefing_view.briefing_summary``,
    rendered VERBATIM - never re-typed or altered) and one bullet per theme
    section in presentation order: the theme label, its validated-entry count
    and each entry's title, display value, unit and period exactly as served by
    the view helper; a theme with no validated entries is named by its own
    ``empty_reason`` (never a placeholder). Closes with BRIEFING_THEMATIC_NOTE
    (display rounding; full precision + provenance in the methodology expander
    and the Country table; nothing imputed or zero-filled).

    ``sections`` are ``briefing_view.briefing_themes`` output dicts (theme,
    label, entries, empty_reason) - duck-typed so this module never imports the
    concurrently-built briefing view at module load. Empty sections yield an
    explicit no-section line and an empty lead an explicit no-lead line, both
    still preamble-first. The body is a markdown STRING rendered by st.markdown;
    it renders no standalone preamble line, so the Overview/Country/Comparison/
    Provenance count-of-4 invariant is preserved. Pure: no component bundle, no
    I/O, no clock; deterministic.
    """
    lines = [
        SUMMARY_PREAMBLE,
        (
            "**Thematic briefing** — component-free text of the evidence-linked "
            "presentation (validated claims only):"
        ),
    ]
    if summary_lead:
        lines.append(summary_lead)
    else:
        lines.append("- No briefing lead to report.")
    if not sections:
        lines.append("- No thematic sections to report.")
    for section in sections:
        label = section["label"]
        entries = section["entries"]
        if not entries:
            reason = (
                section.get("empty_reason")
                or "no validated observations in this briefing"
            )
            lines.append(f"- **{label}**: {reason}")
            continue
        entry_word = "observation" if len(entries) == 1 else "observations"
        detail = "; ".join(
            f"{e['title']} {e['value_display']} {e['unit_display']} ({e['period']})"
            for e in entries
        )
        lines.append(f"- **{label}**: {len(entries)} validated {entry_word} — {detail}")
    lines.append(BRIEFING_THEMATIC_NOTE)
    return "\n".join(lines)
