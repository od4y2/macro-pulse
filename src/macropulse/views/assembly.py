"""Pure view-model builders for the dashboard (unit S14).

Everything here is a deterministic function from API response records to
display structures - no I/O, no clock reads, so every view can be tested
as data. Rendering (Streamlit/Plotly) stays in ``app/dashboard.py`` and
stays thin.

Governance carried into display structures:

- values are never rounded, converted, or imputed; a missing value is
  marked ``missing`` with its reason, never blank or zero;
- every observation keeps its provenance (source, vintage, evidence
  label, quality grade, release/retrieval times);
- chart series keep ``None`` for missing points so charts render gaps,
  never interpolated lines;
- an OBSERVED point a line cannot reach (both grid neighbours missing -
  the survey-wave shape, e.g. Findex account ownership) is reported by
  ``isolated_point_indices`` so the renderer marks it explicitly:
  a gap must stay a gap, but a real observation must never be invisible;
- U04.1: ``bridge_pairs`` reports consecutive OBSERVED index pairs
  separated by missing intervals - the endpoint set for the optional
  visual-only dashed bridges of the ``connect_all`` display mode. Pure
  indices; no value is invented, and the analytical join rule
  (``connected_observed_pairs``) is unchanged.
"""

from __future__ import annotations

import json
from itertools import pairwise

from macropulse.analysis.vintage import (
    VintageConflictError,
    latest_by_indicator,
    resolve_latest,
)
from macropulse.briefing.claims import consecutive_periods
from macropulse.selection import source_of

MISSING = "missing"


def _fmt_value(value: float | None, missing_reason: str | None) -> str:
    """Full-precision value; missing is named, never blank or zero."""
    if value is None:
        reason = missing_reason or "no reason recorded"
        return f"{MISSING} ({reason})"
    return repr(value)


def country_view_rows(observations: list[dict]) -> list[dict]:
    """Country-view rows: latest-vintage observations with full provenance.

    Input is the client's ``observations(..., latest_vintage=True)``
    payload for one country (any indicators). Rows are sorted by
    indicator, then period; every provenance field the service serves is
    carried through to a column.
    """
    observations = latest_by_indicator(observations)
    rows = [
        {
            "indicator_id": o["indicator_id"],
            "period": o["period"],
            "value": _fmt_value(o["value"], o["missing_reason"]),
            "unit": o["unit"],
            "frequency": o["frequency"],
            "vintage": o["vintage"],
            "evidence_label": o["evidence_label"],
            "quality_grade": o["quality_grade"],
            "source": f"{o['source']['system']} · {o['source']['code']}",
            "source_role": o["source"]["role"],
            "release_time": o["release_time"],
            "retrieval_time": o["retrieval_time"],
            "missing_reason": o["missing_reason"] or "",
        }
        for o in observations
    ]
    rows.sort(key=lambda r: (r["indicator_id"], r["period"]))
    return rows


def provenance_rows(observations: list[dict]) -> list[dict]:
    """Provenance view: ALL vintages for one country + indicator.

    Rows are sorted by period then vintage so a revision reads top-down
    as a chain; a superseded vintage is visible next to the one that
    replaced it. The latest vintage per period is flagged - the flag is
    computed by period, not by row order.
    """
    show_roles = len({source_of(o) for o in observations}) > 1
    groups: dict[tuple, list[dict]] = {}
    for row in observations:
        key = (row["country_iso3"], row["indicator_id"], row["period"], source_of(row))
        groups.setdefault(key, []).append(row)
    rows = []
    for key in sorted(groups):
        members = groups[key]
        conflict = None
        try:
            latest = next(iter(resolve_latest(members).values()))
        except VintageConflictError as exc:
            conflict = exc.reason
            latest = None
        for o in sorted(
            members,
            key=lambda row: (
                row["vintage"],
                json.dumps(row, sort_keys=True, default=str),
            ),
        ):
            rows.append(
                {
                    "period": o["period"],
                    "vintage": o["vintage"],
                    "value": _fmt_value(o["value"], o["missing_reason"]),
                    "is_latest_vintage": o == latest,
                    **({"conflict_reason": conflict} if conflict else {}),
                    "quality_grade": o["quality_grade"],
                    "evidence_label": o["evidence_label"],
                    "source": " · ".join(
                        source_of(o) if show_roles else source_of(o)[:2]
                    ),
                    "release_time": o["release_time"],
                    "retrieval_time": o["retrieval_time"],
                    "missing_reason": o["missing_reason"] or "",
                }
            )
    rows.sort(key=lambda r: (r["period"], r["vintage"], r["source"]))
    return rows


def comparison_matrix(observations: list[dict], country_order: list[str]) -> list[dict]:
    """Comparison table: one row per period, one column per country.

    The period grid is the union of observed periods across the
    (latest-vintage, one-indicator) selection. Values are full-precision;
    a cell without an observation is named missing (with reason when the
    row carries one) - never blank, never zero. Countries outside
    ``country_order`` are ignored.
    """
    observations = latest_by_indicator(observations)
    values: dict[tuple[str, str], dict] = {}
    for o in observations:
        values[(o["period"], o["country_iso3"])] = o
    periods = sorted({p for p, _ in values})
    rows = []
    for period in periods:
        row: dict[str, str] = {"period": period}
        for country in country_order:
            o = values.get((period, country))
            if o is None:
                row[country] = MISSING
            else:
                row[country] = _fmt_value(o["value"], o["missing_reason"])
        rows.append(row)
    return rows


def chart_traces(observations: list[dict], country_order: list[str]) -> list[dict]:
    """Plotly-ready traces: one per country, ``None`` y for missing points.

    Values stay raw (no rounding); missing periods carry ``None`` so the
    dashboard renders them as gaps - an interpolated line through a
    missing period would fabricate data. Each trace also carries
    ``hover`` - one provenance record per point (vintage, evidence
    label, quality grade, missing reason) - so chart tooltips show the
    same provenance the tables do (S15).
    """
    observations = latest_by_indicator(observations)
    by_country: dict[str, list[dict]] = {c: [] for c in country_order}
    for o in observations:
        by_country.setdefault(o["country_iso3"], []).append(o)
    traces = []
    for country in country_order:
        obs = sorted(by_country.get(country, []), key=lambda o: o["period"])
        if not obs:
            continue
        traces.append(
            {
                "country": country,
                "xs": [o["period"] for o in obs],
                "ys": [o["value"] for o in obs],  # raw values, None for missing
                "unit": obs[0]["unit"],
                "hover": [
                    {
                        "vintage": o["vintage"],
                        "evidence_label": o["evidence_label"],
                        "quality_grade": o["quality_grade"],
                        "missing_reason": o["missing_reason"],
                    }
                    for o in obs
                ],
            }
        )
    return traces


def isolated_point_indices(xs: list, ys: list) -> list[int]:
    """Indices of observed points no line segment can ever reach.

    A point is isolated when its value is present but BOTH neighbours on
    the trace's period grid (previous and next position, as served) are
    missing - so with gaps left unconnected the point would render as
    nothing at all. This is the survey-wave shape (Findex account
    ownership: five observed years, every neighbour a recorded gap).
    The renderer marks these points explicitly; the gaps around them
    stay gaps. Pure index arithmetic - no values are invented, and dense
    series (any observed neighbour) return few or no indices.
    """
    indices = []
    for i, y in enumerate(ys):
        if y is None:
            continue
        prev_observed = i > 0 and ys[i - 1] is not None
        next_observed = i + 1 < len(ys) and ys[i + 1] is not None
        if not prev_observed and not next_observed:
            indices.append(i)
    return indices


def connected_observed_pairs(ys: list) -> list[tuple[int, int]]:
    """Index pairs a line trace may join: adjacent observed positions.

    The rendering contract for every line chart (pinned 2026-11-02 after
    the opt-in connector was withdrawn): a segment exists only between
    two CONSECUTIVE grid positions that are both observed. An observed
    period separated from the next observed period by even one missing
    period yields NO pair - the "observed - missing - observed" shape
    renders disconnected, never bridged - and sparse survey waves yield
    none at all, staying discrete points (``isolated_point_indices``
    gives them markers). This is exactly the segment set Plotly draws
    for ``connectgaps=False``, which the dashboard sets unconditionally;
    the function exists so the rule is testable data, not a renderer
    flag nobody reads. Pure: indices in, index pairs out, no values
    invented or interpolated.
    """
    return [
        (i, i + 1)
        for i in range(len(ys) - 1)
        if ys[i] is not None and ys[i + 1] is not None
    ]


def bridge_pairs(ys: list) -> list[tuple[int, int]]:
    """Index pairs the U04.1 ``connect_all`` display mode may bridge.

    Consecutive OBSERVED positions separated by at least one missing
    period: each pair is two GENUINE observation endpoints, so a dashed
    visual-only bridge between them never interpolates, never replaces a
    NULL, and never extends beyond the first/last observation (leading
    and trailing missing runs are outside every pair by construction).
    This is a VIEW preference, not an analytical change: the analytical
    join rule stays ``connected_observed_pairs`` (consecutive observed
    only), and no calculation, table or export ever sees a bridge. Pure
    index arithmetic - no values invented. Dense series yield no pairs.
    """
    observed = [i for i, y in enumerate(ys) if y is not None]
    return [(a, b) for a, b in pairwise(observed) if b > a + 1]


def briefing_highlights(observations: list[dict]) -> list[dict]:
    """Headline tile data for the briefing tab: latest value per indicator.

    Input is the client's ``observations(..., latest_vintage=True)``
    payload for one country. Only rows a briefing statement could cite
    are considered (``evidence_label == "real"`` with a value); anything
    else - missing rows, excluded evidence - never reaches a tile.

    Per indicator the latest observed period becomes the tile; a prior
    value (and therefore a direction) is carried ONLY when the two
    periods are exactly one frequency step apart, via the briefing
    layer's ``consecutive_periods`` - the same no-comparison-across-gaps
    rule the change claims honor, so a tile never implies a trend the
    claims would refuse to state. Values stay raw; rounding is a
    render-time decision (``briefing.prose.display_value``). Nothing is
    zero-filled, computed, or imputed. Sorted by indicator_id -
    deterministic, never merit-based.
    """
    observations = latest_by_indicator(observations)
    usable = [
        o
        for o in observations
        if o["evidence_label"] == "real" and o["value"] is not None
    ]
    by_indicator: dict[str, list[dict]] = {}
    for o in usable:
        by_indicator.setdefault(o["indicator_id"], []).append(o)

    highlights = []
    for indicator_id in sorted(by_indicator):
        series = sorted(by_indicator[indicator_id], key=lambda o: o["period"])
        latest = series[-1]
        prior_period: str | None = None
        prior_value: float | None = None
        direction: str | None = None
        if len(series) >= 2:
            candidate = series[-2]
            if consecutive_periods(
                candidate["period"], latest["period"], latest["frequency"]
            ):
                prior_period = candidate["period"]
                prior_value = candidate["value"]
                direction = (
                    "up"
                    if latest["value"] > prior_value
                    else "down"
                    if latest["value"] < prior_value
                    else "unchanged"
                )
        highlights.append(
            {
                "indicator_id": indicator_id,
                "unit": latest["unit"],
                "period": latest["period"],
                "value": latest["value"],
                "prior_period": prior_period,
                "prior_value": prior_value,
                "direction": direction,
            }
        )
    return highlights


def coverage_counts(observations: list[dict], country_order: list[str]) -> list[dict]:
    """Per-country observed/missing counts over the shared period grid.

    The grid is the union of periods across the (latest-vintage,
    one-indicator) selection; a country with no observation for a period
    counts as missing there. ``missing`` splits into two kinds, which
    are different facts and must never be conflated:

    - ``source_no_data``: a row EXISTS with a NULL value - the provider
      was asked and itself reported no value for that period (e.g. a
      non-survey year of a survey series). A confirmed source gap, not
      a retrieval omission.
    - ``no_record``: the grid has the period but the country has NO row
      at all - expected but missing; a retrieval/recording gap.

    ``missing == source_no_data + no_record`` always holds. This is a
    count, not a coverage judgment - S09's gate thresholds are not
    applied here.
    """
    observations = latest_by_indicator(observations)
    periods = sorted({o["period"] for o in observations})
    period_set = set(periods)
    observed_by_country: dict[str, set[str]] = {c: set() for c in country_order}
    rows_by_country: dict[str, set[str]] = {c: set() for c in country_order}
    for o in observations:
        rows_by_country.setdefault(o["country_iso3"], set()).add(o["period"])
        if o["value"] is not None:
            observed_by_country.setdefault(o["country_iso3"], set()).add(o["period"])
    rows = []
    for country in country_order:
        observed = observed_by_country.get(country, set()) & period_set
        recorded = rows_by_country.get(country, set()) & period_set
        source_no_data = len(recorded - observed)
        no_record = len(period_set - recorded)
        rows.append(
            {
                "country": country,
                "observed": len(observed),
                "missing": len(period_set) - len(observed),
                "source_no_data": source_no_data,
                "no_record": no_record,
                "total_periods": len(periods),
                "first_observed": min(observed) if observed else None,
                "last_observed": max(observed) if observed else None,
            }
        )
    return rows


# --- U03: sparse-series legibility (range defaults + explicit states) ----------


def observed_span(observations: list[dict]) -> tuple[str, str] | None:
    """(first, last) period among OBSERVED (value not None) rows, or None.

    The first/last VALID observation - the U03 default chart window. Missing
    rows never extend it. Pure period arithmetic on the served records; no
    value or period is invented. None when nothing is observed (an
    all-missing series).
    """
    periods = sorted(o["period"] for o in observations if o["value"] is not None)
    if not periods:
        return None
    return periods[0], periods[-1]


def grid_span(observations: list[dict]) -> tuple[str, str] | None:
    """(min, max) period across ALL served rows - the full-history window.

    Includes missing rows: the grid the source served, not just the observed
    span. None on empty input. Pure; no period is manufactured.
    """
    periods = sorted({o["period"] for o in observations})
    if not periods:
        return None
    return periods[0], periods[-1]


def default_chart_range(observations: list[dict]) -> tuple[str, str] | None:
    """The initial chart window: the observed span when any value exists.

    U03: a sparse series is legible on first visit when the window is the
    first/last VALID observation, not the full served grid. With no observed
    value the window falls back to the served grid so an all-missing series
    still shows its (empty) extent alongside an explicit no-data state -
    never an invented observation. None on empty input.
    """
    return observed_span(observations) or grid_span(observations)


def filter_by_period(
    observations: list[dict], start: str | None, end: str | None
) -> list[dict]:
    """Rows whose period lies in [start, end] (inclusive), all fields kept.

    A pure date-filter primitive: ``start``/``end`` are ISO period strings
    (None = unbounded on that side). ISO date strings compare
    lexicographically in calendar order, so the bound test is exact for the
    served ISO periods. Every provenance field travels with each kept row;
    nothing is filled, rounded or invented. A range that excludes every
    observed value yields only missing rows (or none) - the caller shows an
    explicit no-data state, never a fabricated observation.
    """
    kept = []
    for o in observations:
        p = o["period"]
        if start is not None and p < start:
            continue
        if end is not None and p > end:
            continue
        kept.append(o)
    return kept


def coverage_state(observations: list[dict]) -> str:
    """Explicit legibility state for a selection: empty/no_data/single/ok.

    - ``empty``: no served rows at all.
    - ``no_data``: rows exist but NONE is observed (all missing) - the chart
      would be blank, so the caller must say so explicitly.
    - ``single``: exactly one observed value - no trend can be drawn.
    - ``ok``: two or more observed values.

    Pure count of observed rows (value not None); never a coverage judgment
    or an S09 gate threshold. For a single-country latest-vintage selection
    one row == one period, so the count is the observed-period count.
    """
    if not observations:
        return "empty"
    observed = sum(1 for o in observations if o["value"] is not None)
    if observed == 0:
        return "no_data"
    if observed == 1:
        return "single"
    return "ok"


# --- U05: comparison controls (presets, common periods, bars, heatmap) ----------


def covered_countries(observations: list[dict], country_order: list[str]) -> list[str]:
    """Countries of ``country_order`` with at least one OBSERVED row.

    "Observed" is the ``coverage_counts`` rule: ``value is not None`` (the
    evidence label is NOT filtered here - coverage is about values, not
    provenance). Registration order is preserved; countries outside
    ``country_order`` and countries with only NULL rows never appear.
    Pure: no value is rounded, converted, imputed or zero-filled.
    """
    observed = {o["country_iso3"] for o in observations if o["value"] is not None}
    return [c for c in country_order if c in observed]


def comparison_presets(covered: list[str], registered: list[str]) -> list[dict]:
    """Ordered AVAILABLE comparison presets (U05).

    Each preset is ``{"key", "label", "countries", "help"}``; the help
    sentence documents membership. Availability rules:

    - ``default`` / ``all-covered`` exist only when ``covered`` is
      non-empty; the default takes the first three covered economies in
      registration order (at most three).
    - ``us-chn`` exists only when BOTH USA and CHN are REGISTERED -
      "where available" means registered, coverage is not required (the
      preset may honestly lead to a missing-country state).
    """
    presets: list[dict] = []
    if covered:
        first_three = covered[:3]
        presets.append(
            {
                "key": "default",
                "label": "Default (3 covered)",
                "countries": first_three,
                "help": (
                    "At most three covered economies, first in registration "
                    f"order: {', '.join(first_three)}."
                ),
            }
        )
    if "USA" in registered and "CHN" in registered:
        presets.append(
            {
                "key": "us-chn",
                "label": "US–China",
                "countries": ["USA", "CHN"],
                "help": (
                    "USA and CHN, available whenever both are registered "
                    "(coverage is not required)."
                ),
            }
        )
    if covered:
        presets.append(
            {
                "key": "all-covered",
                "label": "All covered",
                "countries": list(covered),
                "help": (
                    f"All {len(covered)} covered "
                    + ("economy" if len(covered) == 1 else "economies")
                    + f": {', '.join(covered)}."
                ),
            }
        )
    return presets


def common_observed_periods(
    observations: list[dict], country_order: list[str]
) -> list[str]:
    """Sorted periods where EVERY country in ``country_order`` is observed.

    The intersection of the per-country observed-period sets - a selected
    country with zero rows (or only NULL rows) makes the result empty,
    honestly: it is never silently dropped from the comparison. Empty
    ``country_order`` yields [] (no selection, no common period).
    """
    observations = latest_by_indicator(observations)
    if not country_order:
        return []
    observed_by_country: dict[str, set[str]] = {c: set() for c in country_order}
    for o in observations:
        if o["value"] is not None and o["country_iso3"] in observed_by_country:
            observed_by_country[o["country_iso3"]].add(o["period"])
    common = set.intersection(*(observed_by_country[c] for c in country_order))
    return sorted(common)


def latest_common_period(
    observations: list[dict], country_order: list[str]
) -> str | None:
    """The latest period observed for EVERY selected country, or None.

    ISO period strings sort in calendar order, so the last element of
    ``common_observed_periods`` is the max. None when no period is common
    (including an empty selection) - the caller shows an explicit state,
    never a silently mixed-date comparison.
    """
    periods = common_observed_periods(observations, country_order)
    return periods[-1] if periods else None


def latest_observed_by_country(
    observations: list[dict], country_order: list[str]
) -> dict[str, dict | None]:
    """Per country: the observed row with max period (tie: max vintage).

    Keys are EVERY country in ``country_order``; a country with no
    observed row maps to None (never a fabricated row). The row is the
    served record itself - every provenance field travels untouched.
    """
    observations = latest_by_indicator(observations)
    latest: dict[str, dict | None] = {c: None for c in country_order}
    for o in observations:
        country = o["country_iso3"]
        if o["value"] is None or country not in latest:
            continue
        current = latest[country]
        if current is None or (o["period"], o["vintage"]) > (
            current["period"],
            current["vintage"],
        ):
            latest[country] = o
    return latest


def _bar_entry(o: dict) -> dict:
    """One bar entry: raw value + the provenance a bar hover/label needs.

    ``value`` is never None here - both bar builders admit observed rows
    only. Nothing is rounded, converted or imputed.
    """
    return {
        "country": o["country_iso3"],
        "period": o["period"],
        "value": o["value"],
        "unit": o["unit"],
        "vintage": o["vintage"],
        "evidence_label": o["evidence_label"],
        "quality_grade": o["quality_grade"],
    }


def common_period_bars(
    observations: list[dict], country_order: list[str], period: str
) -> list[dict]:
    """One entry per country OBSERVED at ``period``, in country_order.

    Countries not observed at that period (NULL row or no row) are
    EXCLUDED - never drawn as zero; the caller names them. On duplicate
    rows for one country/period the max vintage wins (the same
    latest-vintage tie-break as ``latest_observed_by_country``).
    """
    observations = latest_by_indicator(observations)
    by_country: dict[str, dict] = {}
    for o in observations:
        if o["period"] != period or o["value"] is None:
            continue
        current = by_country.get(o["country_iso3"])
        if current is None or o["vintage"] > current["vintage"]:
            by_country[o["country_iso3"]] = o
    return [_bar_entry(by_country[c]) for c in country_order if c in by_country]


def latest_available_bars(
    observations: list[dict], country_order: list[str]
) -> list[dict]:
    """Each country's OWN latest observed row as a bar entry, order kept.

    Countries with no observed value are skipped (the caller names them);
    the entries' periods DIFFER across countries - the latest-available
    mode must disclose each bar's own date (``LATEST_AVAILABLE_NOTE``).
    """
    latest = latest_observed_by_country(observations, country_order)
    return [_bar_entry(latest[c]) for c in country_order if latest[c] is not None]


def heatmap_matrix(observations: list[dict], country_order: list[str]) -> dict:
    """Country-by-time matrix: raw z values + per-cell state/provenance.

    The period grid is the union of ALL served periods (including NULL
    rows) - exactly the ``comparison_matrix`` grid, so the heatmap and the
    table are cell-by-cell identical: ``z[j][i]`` is None exactly when the
    table cell is "missing"/"missing (reason)"; otherwise
    ``_fmt_value(z[j][i], reason)`` equals that table cell string.

    Cell states keep the two kinds of missing apart (``coverage_counts``):
    ``source_no_data`` (a row exists with a NULL value, reason carried) vs
    ``no_record`` (no row at all - vintage/evidence/quality None). A real
    0.0 is an OBSERVED cell; missing is never zero. ``unit`` is the single
    served unit, None when empty or mixed (a shared color scale would
    mislead). Row-less countries keep their (all-missing) row. Empty
    input: periods [], one empty z/cells list per country.
    """
    observations = latest_by_indicator(observations)
    values: dict[tuple[str, str], dict] = {}
    for o in observations:
        values[(o["period"], o["country_iso3"])] = o
    periods = sorted({p for p, _ in values})
    countries = list(country_order)
    z: list[list[float | None]] = []
    cells: list[list[dict]] = []
    for country in countries:
        z_row: list[float | None] = []
        cell_row: list[dict] = []
        for period in periods:
            o = values.get((period, country))
            if o is None:
                z_row.append(None)
                cell_row.append(
                    {
                        "state": "no_record",
                        "value": None,
                        "vintage": None,
                        "evidence_label": None,
                        "quality_grade": None,
                        "missing_reason": None,
                    }
                )
            else:
                z_row.append(o["value"])
                cell_row.append(
                    {
                        "state": (
                            "observed" if o["value"] is not None else "source_no_data"
                        ),
                        "value": o["value"],
                        "vintage": o["vintage"],
                        "evidence_label": o["evidence_label"],
                        "quality_grade": o["quality_grade"],
                        "missing_reason": o["missing_reason"],
                    }
                )
        z.append(z_row)
        cells.append(cell_row)
    units = {o["unit"] for o in observations}
    return {
        "periods": periods,
        "countries": countries,
        "z": z,
        "cells": cells,
        "unit": next(iter(units)) if len(units) == 1 else None,
    }
