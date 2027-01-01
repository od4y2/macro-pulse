"""Stateless annual CSV calculations for explicit loopback requests."""

import csv
import hashlib
import io
import re
from datetime import date
from collections import defaultdict

from macropulse.analysis.factors import fit
from macropulse.analysis.research import fit_ols
from web.admission import audit_rows


def _cutoff_reason(record, day):
    """All timestamps from admission are normalized to UTC. Include the entire day."""
    if not record["admitted"]:
        return "admission"
    if not day:
        return None
    if not record["publication_eligible"]:
        return "unknown"
    # first_collected can describe the initial observation, not this revision.
    for field in (
        "period",
        "publication",
        "vintage",
        "first_collected",
        "retrieval_time",
    ):
        if not record[field] or date.fromisoformat(record[field][:10]) > day:
            return "later"
    return None


def _eligible(batch, iso, day):
    """One admission and revision rule for coverage and annual joins."""
    if iso not in batch.countries:
        raise ValueError
    rows = [r for r in batch.rows if r["country_iso3"] == iso]
    grouped = defaultdict(dict)
    total = defaultdict(int)
    blocked = defaultdict(lambda: defaultdict(int))
    for r in audit_rows(rows, batch.batch_id):
        key = r["indicator_id"]
        total[key] += 1
        reason = _cutoff_reason(r, day)
        if reason:
            blocked[key][reason] += 1
            continue
        old = grouped[key].get(r["period"])
        if not old or r["vintage"] > old["vintage"]:
            grouped[key][r["period"]] = r
    return grouped, total, blocked


def inventory(batch, params):
    iso = params["country"]
    day = date.fromisoformat(params["day"]) if params.get("day") else None
    if day and day.isoformat() != params["day"]:
        raise ValueError
    year = params.get("year")
    if year and (not re.fullmatch("[0-9]{4}", year) or not 1801 <= int(year) <= 2200):
        raise ValueError
    grouped, total, blocked = _eligible(batch, iso, day)
    result = []
    for key, meta in batch.meta.items():
        records = grouped[key]
        observed = sorted(k for k, r in records.items() if r["has_value"])
        if year:
            observed = [k for k in observed if k.startswith(year)]
        last = records[observed[-1]] if observed else {}
        result.append(
            dict(
                key=key,
                count=len(observed),
                stored=total[key],
                blocked=dict(blocked[key]),
                frequency=last.get("frequency", meta["frequency"]),
                unit=meta["unit"],
                first=next(iter(observed), None),
                last={
                    k: last.get(k)
                    for k in (
                        "period",
                        "value",
                        "publication",
                        "vintage",
                        "source",
                        "retrieval_time",
                        "version",
                    )
                },
            )
        )
    return result


HEADER = ("iso", "year", "frequency", "unit", "wage", "cpi", "jobs")


def _parse(raw):
    if not isinstance(raw, str) or len(raw) > 60000:
        return {"error": "size"}
    reader = csv.reader(io.StringIO(raw.lstrip("\ufeff")), strict=True)
    if tuple(next(reader, [])) != HEADER:
        return {"error": "header"}
    data = {}
    country = None
    for fields in reader:
        line = reader.line_num
        if not fields:
            continue
        if len(fields) != 7:
            return {"error": "fields", "line": line}
        iso, year, frequency, unit, *cells = fields
        if not re.fullmatch("[A-Z]{3}", iso) or country not in (None, iso):
            return {"error": "iso", "line": line}
        if frequency != "annual" or unit != "%":
            return {"error": "annual %", "line": line}
        if not re.fullmatch("[0-9]{4}", year) or not 1801 <= int(year) <= 2200:
            return {"error": "year", "line": line}
        year = int(year)
        if year in data:
            return {"error": "duplicate", "line": line}
        country = iso
        values = {}
        for name, cell in zip(HEADER[4:], cells, strict=True):
            if not cell:
                values[name] = None
            elif (
                not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", cell)
                or not -100 <= float(cell) <= 10000
                or (name == "jobs" and not 0 <= float(cell) <= 100)
            ):
                return {"error": name, "line": line}
            else:
                values[name] = float(cell)
        data[year] = values
    if not data:
        return {"error": "empty"}
    return {
        "iso": country,
        "data": data,
        "input": hashlib.sha256(raw.encode()).hexdigest(),
    }


def _join_official(parsed, batch, keys):
    iso = parsed["iso"]
    if not batch or iso not in batch.countries:
        return False
    grouped, _, _ = _eligible(batch, iso, None)
    evidence = {}
    for name in keys:
        metric = {"cpi": "cpi_inflation", "jobs": "unemployment_rate"}[name]
        records = grouped[metric]
        evidence[name] = {}
        for year, values in parsed["data"].items():
            row = records.get(f"{year}-01-01")
            # A missing new vintage supersedes the earlier value. Never bridge
            # a gap or fall back to the user's own column or another country.
            values[name] = None
            if not row or row["frequency"] != "annual" or not row["has_value"]:
                continue
            values[name] = row["value"]
            evidence[name][year] = {
                k: row[k] for k in ("version", "vintage", "publication")
            }
            evidence[name][year]["code"] = row["source"]["code"]
    parsed.update(batch=batch.batch_id, official=evidence)
    return True


def _derive(data, formula, operands, weight):
    for row in data.values():
        wage, cpi = (row[k] for k in operands)
        row[formula] = None
        if wage is None or cpi is None:
            continue
        if formula == "spread":
            row[formula] = wage - cpi
        elif formula == "blend":
            row[formula] = (weight * wage + (100 - weight) * cpi) / 100
        elif cpi > -100:
            row[formula] = 100 * ((1 + wage / 100) / (1 + cpi / 100) - 1)


def _pair(sample):
    if len(sample) < 3:
        return None
    model = fit_ols([t[1] for t in sample], [t[2] for t in sample])
    return model.pearson_r if model.status == "ok" else None


def calculate(p, batch=None):
    if not isinstance(p, dict):
        return {"error": "fields"}
    try:
        parsed = _parse(p.get("csv"))
    except csv.Error:
        return {"error": "fields"}
    if "error" in parsed:
        return parsed
    data = parsed["data"]
    formula = p.get("formula", "real")
    official = p.get("official", [])
    if not isinstance(official, list) or any(
        k not in ("cpi", "jobs") for k in official
    ):
        return {"error": "fields"}
    if official and not _join_official(parsed, batch, official):
        return {"error": "coverage"}
    operands = ("wage", "cpi") if formula != "blend" else (p.get("a"), p.get("b"))
    weight = p.get("weight", 50)
    if (
        formula not in ("real", "spread", "blend")
        or not all(k in HEADER[4:] for k in operands)
        or operands[0] == operands[1]
        or type(weight) is not int
        or not 1 <= weight <= 99
    ):
        return {"error": "formula"}
    _derive(data, formula, operands, weight)
    start, end, lag, window = (p.get(k) for k in ("start", "end", "lag", "window"))
    if not all(type(v) is int for v in (start, end, lag, window)) or not (
        1801 <= start <= end <= 2200 and 0 <= lag <= 10 and 3 <= window <= 100
    ):
        return {"error": "range"}
    x, y, z = (p.get(k) for k in ("x", "y", "z"))
    if (
        not all(k in (*HEADER[4:], formula) for k in (x, y, z))
        or len({x, y, z}) != 3
        or type(p.get("change")) is not bool
    ):
        return {"error": "variables"}

    reasons = defaultdict(list)

    def read(year, key, target):
        # Lag and difference use calendar offsets, including pre-range inputs.
        values = []
        for t in [year, year - 1] if p["change"] else [year]:
            row = data.get(t)
            if not row:
                reasons[target].append([key, t, "year"])
            elif row[key] is None:
                missing = (
                    [k for k in operands if row[k] is None] if key == formula else [key]
                )
                for field in missing or ["denominator"]:
                    reasons[target].append([key, t, field])
            else:
                values.append(row[key])
        if len(values) == 1 + p["change"]:
            return values[0] - values[1] if p["change"] else values[0]
        return None

    points, multi, excluded, rolling = [], [], [], []
    for year in range(start, end + 1):
        a, b, c = read(year - lag, x, year), read(year, y, year), read(year, z, year)
        if a is None or b is None:
            excluded.append([year, x if a is None else y, "pair"])
            continue
        points.append([year, a, b])
        if c is not None:
            multi.append(dict(year=year, growth=a, inflation=c, delta=b))
        else:
            excluded.append([year, z, "OLS"])
        span = [t for t in points if t[0] > year - window]
        if len(span) == window:
            rolling.append([year, _pair(span)])
    model = fit(multi)
    for term in model["terms"]:
        term["name"] = {"growth": x, "inflation": z}.get(term["name"], term["name"])
    return dict(
        **parsed,
        version=3 if official or formula == "blend" else 2,
        formula=formula,
        reasons=dict(reasons),
        common=[[r["year"], r["growth"], r["delta"], r["inflation"]] for r in multi],
        points=points,
        excluded=excluded,
        rolling=rolling,
        r=_pair(points),
        model=model,
    )
