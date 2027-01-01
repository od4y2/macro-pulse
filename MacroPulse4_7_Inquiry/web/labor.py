"""Read-only, two-year comparison of the World Bank ILO model estimates."""

import re
from datetime import date
from decimal import Decimal

from macropulse.analysis.vintage import VintageConflictError, resolve_latest
from macropulse.lenses.labor import youth_headline_gap_series
from macropulse.metrics.transforms import SeriesPoint, pp_change_series
from web.admission import audit_rows
from web.employment import CODES, DEFINITION, evidence, lookup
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


def _read_pair(batch, country, year, series_rows, indicators=(HEADLINE, YOUTH)):
    cells = {
        (key, period): series_rows.get((key, period), [])
        for key in indicators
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


def _window(country, year, pair):
    """One compact row per calendar year, including the initial baseline.

    The two columns have the same indicator order, units and primary sources
    as _read_pair. Keep individual cells even if the comparison is rejected.
    A second question about employment shares has a separate test and scope.
    """
    timeline, levels, checks = [], [], []
    result = {"timeline": timeline, "levels": levels}
    for end in range(max(1801, year - 9), min(2200, year + 9) + 1):
        cells, issues, _ = pair(end)
        values = {}
        for r in cells:
            values[r["indicator_id"], r["period"]] = [
                r["value"], r["vintage"], r["version"], r["retrieval_time"], r["evidence_label"]
            ]
        for issue in issues:
            values.setdefault((issue["indicator_id"], issue["period"]), issue["reason"])
        for y in ([end - 1, end] if not levels else [end]):
            levels.append([y, *(values[key, f"{y}-01-01"] for key in (HEADLINE, YOUTH))])
        if issues:
            timeline.append([end, issues[0]["reason"]])
        else:
            a, b, c, d = [Decimal(str(cell["value"])) for cell in cells]
            timeline.append([end, float(b - a), float(d - c)])

        # Share checks depend on the two headline cells, not youth availability.
        u, v = levels[-2][1], levels[-1][1]
        if (isinstance(u, str) or isinstance(v, str) or u[1:3] != v[1:3]
                or u[-1] != "real" or v[-1] != "real" or v[0] >= u[0]):
            continue
        check = evidence(country, {f"u.{end-1}": u[0], f"u.{end}": v[0]}, True)
        if not check["issue"]:
            facts = check["facts"]
            if facts[f"e.{end}"] <= facts[f"e.{end-1}"]:
                result["shareChecks"] = {
                    "definition": DEFINITION, "codes": CODES, "rows": checks,
                    "source": check["source"], "collected": check["collected"],
                }
                checks.append([end, *(facts[f"{k}.{y}"] for y in (end - 1, end) for k in ("p", "e"))])
    return result


def handle(batch, params, *, adjacent=False, history=False):
    country = params.get("country")
    year = params.get("year", "")
    follow = year == "latest"
    shares = "share" in params
    if country not in batch.countries or not (
        follow or shares or re.fullmatch(r"[0-9]{4}", year)
    ):
        raise ValueError("Choose an economy and a four-digit end year")
    series_rows = {}
    for row in batch.rows:
        if row["country_iso3"] == country and row["indicator_id"] in (HEADLINE, YOUTH):
            key = (row["indicator_id"], row["period"])
            series_rows.setdefault(key, []).append(row)
    if shares:
        return lookup(
            batch, params,
            lambda end: _read_pair(batch, country, end, series_rows, (HEADLINE,)),
        )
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
    if follow:
        # Without a pair, show diagnostics for the last observed year only.
        year = latest or max(
            (int(p[:4]) for _, p in series_rows if re.fullmatch(r"[0-9]{4}-01-01", p)),
            default=int(batch.retrieved[:4]) - 1,
        )
    else:
        year = int(year)
    if not 1801 <= year <= 2200:
        raise ValueError("Year outside study range")
    result = _result(batch, country, year, latest, pair(year))
    frozen = getattr(batch, "frozen", False) is True
    if (history or adjacent) and frozen:
        result.update(_window(country, year, pair))
    if adjacent and frozen:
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
