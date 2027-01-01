"""Country and comparison projections of a single immutable query batch."""

from __future__ import annotations

from collections import defaultdict

from macropulse.analysis.vintage import latest_by_indicator
from macropulse.catalog import CATALOG
from macropulse.features.country_profile import (
    build_country_profile,
    build_peer_comparison,
)
from macropulse.views import annual_comparison, assembly, indexing
from macropulse.views.gdp_levels import GDP_INDICATOR_ID, GDP_RELATIVE_GROWTH_NOTE
from macropulse.views.international_rates import convention_warning, definition_note
from macropulse.views.naming import unit_display
from macropulse.views.overview import source_label
from macropulse.views.theme import series_style

_CATALOG = {i.indicator_id: i for i in CATALOG}


def _selection(raw, options):
    parts = raw.split(",")
    if len(set(parts)) != len(parts) or not all(c in options for c in parts):
        raise ValueError("Invalid selection")
    return parts


def _month(iso):
    return 12 * int(iso[:4]) + int(iso[5:7])


def _window(rows, span):
    """Same display window as Overview, anchored to each series' last value."""
    if span == "All":
        return rows, {}
    length = {"5Y": 60, "10Y": 120}[span]
    starts = {}
    for r in rows:
        if r["value"] is not None:
            key = (r["country_iso3"], r["indicator_id"])
            starts[key] = max(starts.get(key, 0), _month(r["period"]) - length)
    return [
        r
        for r in rows
        if _month(r["period"]) >= starts.get((r["country_iso3"], r["indicator_id"]), 0)
    ], starts


def _styles(countries, focus):
    return {c: series_style(c, c == focus) for c in countries}


def _notes(metric, countries):
    if metric != "policy_rate_international":
        return []
    return [
        x
        for x in [
            convention_warning(countries),
            *(definition_note(c) for c in countries),
        ]
        if x
    ]


def _country(data, params, country, metric, span):
    peer = params.get("peer", "")
    if peer and (peer not in data.countries or country == peer):
        raise ValueError("Invalid peer")
    selected = _selection(params.get("indicators", metric), data.meta)
    as_of = data.retrieved[:10]
    own = latest_by_indicator([r for r in data.rows if r["country_iso3"] == country])
    profile = build_country_profile(
        own,
        data.meta,
        _CATALOG,
        economy=country,
        as_of=as_of,
        data_version=data.batch_id,
    )
    items = []
    for item in profile.values:
        if "status" not in item:
            continue
        entry = _CATALOG[item["indicator_id"]]
        items.append(
            {
                **item,
                "unit_display": unit_display(item["unit"]),
                "limits": entry.limitations,
                "comparability": entry.comparability_notes,
            }
        )

    def profile_window(values):
        calendar = params.get("calendar")
        if calendar is None:
            return _window(values, span)[0]
        start, end = calendar.split("-")
        if (len(start) != 4 or len(end) != 4 or not start.isdecimal() or not end.isdecimal()
                or not 1801 <= int(start) <= int(end) <= 2200 or span == "All"
                or int(end) - int(start) + 1 != int(span[:-1])):
            raise ValueError("Invalid profile calendar")
        other = _window([r for r in values if r["frequency"] != "annual"], span)[0]
        return other + [r for r in values if r["frequency"] == "annual" and start <= r["period"][:4] <= end]

    rows = profile_window([o for o in own if o["indicator_id"] in selected])
    history = [
        {
            **{
                k: r.get(k)
                for k in (
                    "indicator_id",
                    "period",
                    "value",
                    "unit",
                    "frequency",
                    "vintage",
                    "evidence_label",
                    "quality_grade",
                    "missing_reason",
                )
            },
            "source": source_label(r.get("source") or {}),
        }
        for r in sorted(rows, key=lambda o: o["period"], reverse=True)
    ]
    pair = [country, peer] if peer else [country]
    bars, warnings = [], []
    if peer:
        candidates = latest_by_indicator(
            [
                r
                for r in data.rows
                if r["indicator_id"] == metric and r["country_iso3"] in pair
            ]
        )
        candidates = profile_window(candidates)
        if len({r["frequency"] for r in candidates}) > 1:
            warnings = ["The selected series use different frequencies."]
        else:
            result = build_peer_comparison(
                candidates,
                data.meta,
                _CATALOG,
                economy=country,
                peer=peer,
                indicator_id=metric,
                as_of=as_of,
            )
            bars, warnings = result.values, result.warnings
    # The cross-indicator profile has its own explicit calendar filter.
    # Monthly / quarterly readings are not implicitly promoted to annual values.
    annual_values = defaultdict(dict)
    for row in own:
        if row["frequency"] == "annual" and row["value"] is not None:
            annual_values[row["period"][:4]][row["indicator_id"]] = row["value"]
    return {
        "annual_values": dict(annual_values),
        "items": items,
        "served": profile.parameters["n_served"],
        "history": history,
        "styles": _styles(pair, country),
        "bars": bars,
        "warnings": [*warnings, *_notes(metric, pair)],
    }


def _comparison(data, params, country, metric, span):
    group = _selection(params.get("countries", country), data.countries)
    all_rows = latest_by_indicator(
        [o for o in data.rows if o["indicator_id"] == metric]
    )
    selected = [r for r in all_rows if r["country_iso3"] in group]
    calendar = None
    if "cmp_from" in params or "cmp_through" in params:
        begin, end = params.get("cmp_from", ""), params.get("cmp_through", "")
        if (
            "range" in params
            or "opt_interval" in params
            or data.meta[metric].get("frequency") != "annual"
            or any(r["frequency"] != "annual" for r in selected)
            or not all(
                len(y) == 4 and y.isascii() and y.isdecimal() and 1801 <= int(y) <= 2200
                for y in (begin, end)
            )
            or begin > end
        ):
            raise ValueError("Invalid comparison calendar window")
        rows = [r for r in selected if begin <= r["period"][:4] <= end]
        calendar = range(int(begin), int(end) + 1)
        starts = {}
    else:
        rows, starts = _window(selected, span)
    registered = list(data.countries)
    presets = assembly.comparison_presets(
        assembly.covered_countries(all_rows, registered), registered
    )
    units = {o["unit"] for o in rows}
    frequencies = {o["frequency"] for o in rows}
    if len(units) > 1 or len(frequencies) > 1:
        return {
            "blocked": "Units or frequencies differ. Select a compatible group.",
            "presets": presets,
        }
    frequency = next(iter(frequencies), data.meta[metric].get("frequency", ""))
    unit = next(iter(units), data.meta[metric].get("unit", ""))
    cross_currency = len(group) > 1 and (
        metric == GDP_INDICATOR_ID or unit == "constant_local_currency"
    )
    eligibility = indexing.index_eligibility(metric)
    bases = (
        indexing.eligible_common_bases(rows, group) if eligibility["eligible"] else []
    )
    base = params.get("base") or (bases[0] if bases else None)
    if base is not None and base not in bases:
        raise ValueError("Invalid common base")
    by_period = defaultdict(dict)
    if base:
        for iso, points in indexing.indexed_series(rows, group, base).items():
            by_period[iso] = {p["period"]: p["indexed"] for p in points}
    matrix = assembly.heatmap_matrix(rows, group)
    periods = matrix["periods"]
    if calendar is not None:
        # Preserve the source dates. Populate absent years only in the display
        # matrix, never in the observations used to compute bases or means.
        observed = {int(date[:4]): date for date in periods}
        if len(observed) != len(periods):
            raise ValueError("Multiple annual dates within the same year")
        expanded = [observed.get(year, f"{year:04}-01-01") for year in calendar]
        for row in matrix["cells"]:
            by_date = dict(zip(periods, row, strict=True))
            row[:] = [
                by_date.get(date) or {
                    "state": "no_record",
                    "value": None,
                    "vintage": None,
                    "evidence_label": None,
                    "quality_grade": None,
                    "missing_reason": None,
                }
                for date in expanded
            ]
        periods = expanded
    sources = {
        (r["country_iso3"], r["period"]): source_label(r.get("source") or {})
        for r in rows
    }
    coverage = []
    for iso, cells in zip(group, matrix["cells"], strict=True):
        start = starts.get((iso, metric), 0)
        for date, cell in zip(periods, cells, strict=True):
            if _month(date) < start:
                cell["state"] = "outside_window"
            cell["source"] = sources.get((iso, date))
            cell["indexed"] = by_period[iso].get(date)
        coverage.append(
            {
                "country": iso,
                **{
                    state: sum(c["state"] == state for c in cells)
                    for state in (
                        "observed",
                        "source_no_data",
                        "no_record",
                        "outside_window",
                    )
                },
            }
        )

    months = frequency == "monthly"
    annual = params.get("annual", "0")
    if annual not in ("1", "0") or (annual == "1" and not months):
        raise ValueError("Invalid annual basis")
    if cross_currency:
        # Only raw bars use "common". Calendar coverage is the intersection
        # of the indexed cells above, independent of the currencies.
        common, incomplete = [], []
    elif annual == "1":
        common = [str(y) for y in annual_comparison.common_complete_years(rows, group)]
        incomplete = annual_comparison.annual_incompatible_coverage(rows, group)
    else:
        common = assembly.common_observed_periods(rows, group)
        incomplete = []
    period = params.get("period") or (common[-1] if common else None)
    if period is not None and period not in common:
        raise ValueError("Invalid common period")
    bars = []
    if period is not None:
        bars = (
            annual_comparison.common_annual_bars(rows, group, int(period))
            if annual == "1"
            else assembly.common_period_bars(rows, group, period)
        )

    return {
        "countries": group,
        "adjustments": sorted({r.get("seasonal_adjustment") or "unknown" for r in rows}),
        "presets": presets,
        "coverage": coverage,
        "styles": _styles(group, country),
        "frequency": frequency,
        "unit": unit_display(unit),
        "raw_unit": unit,
        "common": common,
        "bars": bars,
        "incomplete": incomplete,
        "periods": periods,
        "cells": matrix["cells"],
        "cross_currency": cross_currency,
        "notes": (
            [GDP_RELATIVE_GROWTH_NOTE] if cross_currency else _notes(metric, group)
        ),
        "eligible": eligibility["eligible"],
        "reason": eligibility["reason"],
        "bases": bases,
        "base": base,
    }


def handle(data, params: dict[str, str]) -> dict:
    country, metric, span = (
        params.get("country"),
        params.get("metric"),
        params.get("range", "10Y"),
    )
    if (
        country not in data.countries
        or metric not in data.meta
        or span not in ("5Y", "10Y", "All")
    ):
        raise ValueError("Invalid selection")
    if params.get("view") == "country":
        if "cmp_from" in params or "cmp_through" in params:
            raise ValueError("Calendar comparison dates are not profile dates")
        return _country(data, params, country, metric, span)
    if params.get("view") == "comparison":
        return _comparison(data, params, country, metric, span)
    raise ValueError("Unknown view")
