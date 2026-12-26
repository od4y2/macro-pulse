"""Read-only, two-year comparison of the World Bank ILO model estimates."""

import re
from datetime import date
from decimal import Decimal

from macropulse.analysis.vintage import VintageConflictError, resolve_latest
from macropulse.lenses.labor import youth_headline_gap_series
from macropulse.metrics.transforms import SeriesPoint, pp_change_series
from web.admission import audit_rows
from web.insights import labor_reading

HEADLINE = "unemployment_rate"
YOUTH = "youth_unemployment_rate"


def _input(row, record):
    return {
        **record,
        "country_iso3": row["country_iso3"],
        "quality_grade": row.get("quality_grade"),
        "retrieval_time": row.get("retrieval_time"),
    }


def _change(series):
    points = [SeriesPoint(period, value, None) for period, value in series.items()]
    return float(pp_change_series(points, lag_months=12)[-1].value)


def _read_pair(batch, country, year, series_rows):
    cells = {
        (key, period): series_rows.get((key, period), [])
        for key in (HEADLINE, YOUTH)
        for period in (f"{year - 1}-01-01", f"{year}-01-01")
    }
    inputs, issues = [], []
    rows = [row for cell in cells.values() for row in cell]
    admission = audit_rows(rows, batch.batch_id)
    records = {id(row): record for row, record in zip(rows, admission, strict=True)}
    for (key, period), cell in cells.items():
        rejected = next(
            (records[id(r)] for r in cell if not records[id(r)]["admitted"]), None
        )
        if rejected:
            reason = rejected["reasons"][0]
            if reason == "revision_conflict" or (
                reason == "vintage" and rejected["vintage"] is None
            ):
                reason = "conflict"
        else:
            try:
                row = resolve_latest(cell).get((country, period))
                record = records[id(row)] if row else None
                if record is None or not record["has_value"]:
                    reason = "missing"
                elif record["source"]["role"] != "primary":
                    reason = "source"
                else:
                    reason = None
            except VintageConflictError as exc:
                reason = "unit" if exc.reason == "mixed_units" else "conflict"
        if reason:
            issues.append({"indicator_id": key, "period": period, "reason": reason})
        else:
            inputs.append(_input(row, record))
    # Never step back to an older vintage just to complete the four cells.
    if len({(r["vintage"], r["version"]) for r in inputs}) > 1:
        issues.extend(
            {
                "indicator_id": r["indicator_id"],
                "period": r["period"],
                "reason": "vintage",
                "vintage": r["vintage"],
                "version": r["version"],
            }
            for r in inputs
        )
    return inputs, issues, admission


def handle(batch, params, *, adjacent=False):
    country = params.get("country")
    year = params.get("year", "")
    if country not in batch.countries or not re.fullmatch(r"[0-9]{4}", year):
        raise ValueError("Choose an economy and a four-digit end year")
    year = int(year)
    if not 1801 <= year <= 2200:
        raise ValueError("Year outside study range")
    series_rows = {}
    for row in batch.rows:
        if row["country_iso3"] == country and row["indicator_id"] in (HEADLINE, YOUTH):
            key = (row["indicator_id"], row["period"])
            series_rows.setdefault(key, []).append(row)
    # Queries for the current, next and latest years may overlap. Reuse only
    # the admission audit within this request, never across batches.
    checked = {}

    def pair(end):
        if end not in checked:
            checked[end] = _read_pair(batch, country, end, series_rows)
        return checked[end]

    # Offer a separate shortcut only after applying the exact same source,
    # vintage and conflict checks. Never replace the requested observations.
    shared = {
        int(period[:4]) for indicator, period in series_rows
        if indicator == HEADLINE and (YOUTH, period) in series_rows
        and re.fullmatch(r"[0-9]{4}-01-01", period)
    }
    latest = None
    for end in sorted(shared, reverse=True):
        if 1801 <= end <= 2200 and end - 1 in shared and not pair(end)[1]:
            latest = end
            break
    result = _result(batch, country, year, latest, pair(year))
    if adjacent and getattr(batch, "frozen", False) is True:
        result["adjacent"] = [
            _result(batch, country, end, latest, pair(end))
            for end in (year - 1, year + 1)
            if 1801 <= end <= 2200
        ]
    return result


def _result(batch, country, year, latest, pair):
    inputs, issues, admission = pair
    result = {
        "method": "labor-v1",
        "country": country,
        "year": year,
        "latest_year": latest,
        "batch_id": batch.batch_id,
        "revision": batch.revision,
        "retrieved": batch.retrieved,
        "issues": issues,
        "admission": admission,
    }
    if issues:
        # The home story can show individually admitted readings while leaving
        # the comparable inputs and derived results unavailable.
        return {**result, "available_inputs": inputs}

    # Both shared primitives use subtraction only. Decimal preserves exact
    # equality for e.g. two identical changes in decimal survey rates.
    def series(key):
        return {
            date.fromisoformat(r["period"]): Decimal(str(r["value"]))
            for r in inputs
            if r["indicator_id"] == key
        }

    periods = [date(y, 1, 1) for y in (year - 1, year)]
    headline, youth = series(HEADLINE), series(YOUTH)
    gap = youth_headline_gap_series(headline, youth)
    h, y = _change(headline), _change(youth)
    return {
        **result,
        "inputs": inputs,
        "insights": labor_reading(country, year, batch.batch_id, inputs),
        "unit": "percentage_points",
        "formulas": {"gap": "youth - headline", "change": "current - previous"},
        "gaps": [float(gap[p]) for p in periods],
        "changes": {"headline": h, "youth": y, "gap": _change(gap)},
        "direction": "flat"
        if h == 0 or y == 0
        else "opposite"
        if (h > 0) != (y > 0)
        else "same",
        "scope": "Two annual estimates only. The total includes youth. No test of significance, causation or trend.",
    }
