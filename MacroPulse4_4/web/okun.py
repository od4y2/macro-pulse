"""Map a public research query to the annual Okun preset and its audited inputs."""

from macropulse.analysis.okun import INDICATORS, METHOD, Window, missing, selection
from macropulse.analysis.okun_results import analyze
from macropulse.analysis.vintage import VintageConflictError, latest_by_indicator
from web.admission import CAT, audit_rows


def _bounds(params):
    if "start" not in params and "end" not in params:
        return None, None
    a, b = params.get("start", ""), params.get("end", "")
    if not (
        all(len(y) == 4 and y.isascii() and y.isdecimal() for y in (a, b))
        and 1801 <= int(a) <= int(b) <= 2200
    ):
        raise ValueError("Expected an inclusive raw year window")
    return int(a), int(b)


def _sources(latest, records):
    audit = {(r["indicator_id"], r["period"], r["vintage"]): r for r in records}
    sources = []
    for key in INDICATORS:
        inputs = [
            audit[key, row["period"], row["vintage"]]
            for row in latest
            if row["indicator_id"] == key
        ]
        if not inputs:
            continue
        sources.append(
            {
                "indicator": key,
                "system": inputs[0]["source"]["system"],
                "code": inputs[0]["source"]["code"],
                "adjustments": sorted(
                    {r.get("seasonal_adjustment") or "unknown" for r in latest if r["indicator_id"] == key}
                ),
                "versions": sorted({r["version"] for r in inputs}),
                "publications": sorted(
                    {r["publication"] for r in inputs if r["publication"]}
                ),
                "observations": [
                    {
                        "year": int(r["period"][:4]),
                        "version": r["version"],
                        "vintage": r["vintage"],
                        "publication": r["publication"],
                    }
                    for r in sorted(inputs, key=lambda r: r["period"])
                ],
            }
        )
    return sources


def handle(data, params):
    country = params.get("country")
    if (
        params.get("view") != "research"
        or params.get("okun") not in {"preview", "run"}
        or country not in data.countries
        or set(params) - {"view", "country", "okun", "start", "end"}
    ):
        raise ValueError("Invalid annual Okun study")
    start, end = _bounds(params)
    rows = selection(data.rows, country, start, end)
    result = {
        "country": country,
        "batch": data.batch_id,
        "method": METHOD,
        "synthetic": any(r.get("evidence_label") == "synthetic" for r in rows),
        "start": start,
        "end": end,
        "frequency": "annual",
        "units": {"g": "%", "u": "%", "change": "pp"},
        "formula": "u(t) − u(t−1) = α + β g(t) + ε(t)",
        "sources": [],
    }
    records = audit_rows(rows, data.batch_id)
    if any("revision_conflict" in r["reasons"] for r in records):
        return {**result, **missing("conflict")}
    if any(
        not r["admitted"]
        or r["frequency"] != "annual"
        or r["source"]["role"] != "primary"
        or data.meta.get(r["indicator_id"], {}).get("unit")
        != CAT[r["indicator_id"]].unit
        or data.meta[r["indicator_id"]].get("frequency") != "annual"
        for r in records
    ):
        return {**result, **missing("admission")}
    try:
        latest = latest_by_indicator(rows)
    except VintageConflictError:
        return {**result, **missing("conflict")}
    if start is None:
        if not latest:
            return {**result, **missing("no_pairs")}
        years = [int(row["period"][:4]) for row in latest]
        start, end = min(years), max(years)
        result.update(start=start, end=end)
    result["sources"] = _sources(latest, records)
    window = Window.from_selected(country, latest, start, end)
    study = analyze(window) if params["okun"] == "run" else window.preview()
    return {**result, **study}
