"""Read-only, two-year comparison of the World Bank ILO model estimates."""

import re
from datetime import date
from decimal import Decimal

from macropulse.analysis.vintage import VintageConflictError, resolve_latest
from macropulse.lenses.labor import youth_headline_gap_series
from macropulse.metrics.transforms import SeriesPoint, pp_change_series
from web.admission import audit_rows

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


def handle(batch, params):
    country = params.get("country")
    year = params.get("year", "")
    if country not in batch.countries or not re.fullmatch(r"[0-9]{4}", year):
        raise ValueError("Choose an economy and a four-digit end year")
    year = int(year)
    if not 1801 <= year <= 2200:
        raise ValueError("Year outside study range")
    periods = [date(y, 1, 1) for y in (year - 1, year)]
    cells = {(key, p.isoformat()): [] for key in (HEADLINE, YOUTH) for p in periods}
    for row in batch.rows:
        cell = (row["indicator_id"], row["period"])
        if row["country_iso3"] == country and cell in cells:
            cells[cell].append(row)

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
    result = {
        "method": "labor-v1",
        "country": country,
        "year": year,
        "batch_id": batch.batch_id,
        "revision": batch.revision,
        "retrieved": batch.retrieved,
        "issues": issues,
        "admission": admission,
    }
    if issues:
        return result

    # Both shared primitives use subtraction only. Decimal preserves exact
    # equality for e.g. two identical changes in decimal survey rates.
    def series(key):
        return {
            date.fromisoformat(r["period"]): Decimal(str(r["value"]))
            for r in inputs
            if r["indicator_id"] == key
        }

    headline, youth = series(HEADLINE), series(YOUTH)
    gap = youth_headline_gap_series(headline, youth)
    h, y = _change(headline), _change(youth)
    return {
        **result,
        "inputs": inputs,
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
