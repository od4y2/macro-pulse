"""Read-only, two-year comparison of the World Bank ILO model estimates."""

import math
import re
from datetime import date
from decimal import Decimal

from macropulse.analysis.publication import confirmed_publication
from macropulse.analysis.vintage import VintageConflictError, resolve_latest
from macropulse.catalog import CATALOG
from macropulse.lenses.labor import youth_headline_gap_series
from macropulse.metrics.transforms import SeriesPoint, pp_change_series

HEADLINE = "unemployment_rate"
YOUTH = "youth_unemployment_rate"
SOURCES = {
    ind.indicator_id: ind.primary_source
    for ind in CATALOG
    if ind.indicator_id in (HEADLINE, YOUTH)
}


def _check(row, batch_id):
    source = row.get("source") or {}
    expected = SOURCES[row["indicator_id"]]
    value = row.get("value")
    if row.get("batch_id", batch_id) != batch_id:
        return "batch"
    if row.get("frequency") != "annual":
        return "frequency"
    if row.get("unit") != "percent":
        return "unit"
    if (source.get("system"), source.get("code")) != (expected.system, expected.code):
        return "source"
    try:
        if date.fromisoformat(row["vintage"]).isoformat() != row["vintage"]:
            return "vintage"
    except (TypeError, ValueError):
        return "vintage"
    if value is None or row.get("missing_reason"):
        return "missing"
    if (
        type(value) not in (float, int)
        or not 0 <= value <= 100
        or not math.isfinite(value)
    ):
        return "value"
    return None


def _input(row):
    release, _ = confirmed_publication(row)
    return {
        **{
            k: row.get(k)
            for k in (
                "country_iso3",
                "indicator_id",
                "period",
                "value",
                "unit",
                "frequency",
                "vintage",
                "quality_grade",
                "evidence_label",
                "retrieval_time",
            )
        },
        "source": {k: row["source"][k] for k in ("system", "code")},
        "publication": release.isoformat() if release else None,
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
    for (key, period), rows in cells.items():
        try:
            row = resolve_latest(rows).get((country, period))
            reason = _check(row, batch.batch_id) if row else "missing"
        except VintageConflictError as exc:
            reason = "unit" if exc.reason == "mixed_units" else "conflict"
        if reason:
            issues.append({"indicator_id": key, "period": period, "reason": reason})
        else:
            inputs.append(_input(row))
    # Never step back to an older vintage just to complete the four cells.
    if len({r["vintage"] for r in inputs}) > 1:
        issues.extend(
            {
                "indicator_id": r["indicator_id"],
                "period": r["period"],
                "reason": "vintage",
                "vintage": r["vintage"],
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
