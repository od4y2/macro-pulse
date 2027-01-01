"""One annual common sample for the growth and employment study."""

import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from statistics import fmean

from macropulse.analysis.factors import fit
from web.admission import audit_rows
from web.insights import factor_reading

G, U, C = "gdp_real_growth", "unemployment_rate", "cpi_inflation"
FIELDS = {
    "growth": (G, 0),
    "lag_growth": (G, 1),
    "inflation": (C, 0),
    "unemployment": (U, 0),
    "previous": (U, 1),
}


def _cells(data, country, start, end):
    # Audit a whole series, not just the final joined years. No fallback to
    # an older vintage or a different provider to complete a lagged row.
    rows = [
        r
        for r in data.rows
        if r["country_iso3"] == country
        and r["indicator_id"] in (G, U, C)
        and str(start - 1) <= r["period"][:4] <= str(end)
    ]
    by_date = defaultdict(list)
    for row, record in zip(rows, audit_rows(rows, data.batch_id), strict=True):
        by_date[row["indicator_id"], row["period"][:4]].append(record)
    cells = {}
    for key, versions in sorted(by_date.items()):
        failed = next((r for r in versions if not r["admitted"]), None)
        item = failed or max(versions, key=lambda r: r["vintage"])
        reason = None
        if failed:
            reason = failed["reasons"][0]
        elif not item["has_value"]:
            reason = "missing"
        elif item["source"]["role"] != "primary" or item["frequency"] != "annual":
            reason = "source"
        cells[key] = {
            "value": item["value"] if not reason else None,
            "reason": reason,
            "code": item["source"]["code"],
            "vintage": item["vintage"],
            "version": item["version"],
            "unit": item["unit"],
            "publication": item["publication"] if not reason else None,
            "quality": item["evidence_label"],
        }
    return cells


def study(data, p):
    if set(p) != {"view", "country", "factors", "start", "end"} or p["factors"] != "1":
        raise ValueError("Unknown factor study configuration")
    start, end = int(p["start"]), int(p["end"])
    if not (
        1801 <= start <= end <= 2200
        and end - start < 100
        and str(start) == p["start"]
        and str(end) == p["end"]
    ):
        raise ValueError("Select a period of at most 100 years")
    country = p["country"]
    cells = _cells(data, country, start, end)
    rows, excluded = [], []
    for year in range(start, end + 1):
        inputs = {
            name: cells.get((key, str(year - lag)), {"reason": "missing"})
            for name, (key, lag) in FIELDS.items()
        }
        reasons = {k: cell["reason"] for k, cell in inputs.items() if cell["reason"]}
        if reasons:
            excluded.append({"year": year, "reasons": reasons})
            continue
        values = {k: cell["value"] for k, cell in inputs.items()}
        change = Decimal(str(values["unemployment"])) - Decimal(str(values["previous"]))
        rows.append({"year": year, **values, "delta": float(change)})
    groups = []
    for name, key in (("current", "growth"), ("lag", "lag_growth")):
        for positive in (True, False):
            subset = [r["delta"] for r in rows if (r[key] > 0) == positive]
            groups.append(
                {
                    "timing": name,
                    "positive": positive,
                    "n": len(subset),
                    "mean": fmean(subset) if subset else None,
                }
            )
    return {
        "schema": "mp-factors-1",
        "sample_id": hashlib.sha256(
            json.dumps(
                ["mp-factors-1", country, start, end, data.batch_id, rows, excluded],
                sort_keys=True,
                allow_nan=False,
                separators=(",", ":"),
            ).encode()
        ).hexdigest(),
        "id": f"growth-jobs-1-{country}-{start}-{end}",
        "question": "Economic growth and employment opportunities",
        "country": country,
        "start": start,
        "end": end,
        "batch_id": data.batch_id,
        "code": getattr(data, "code_sha", None),
        "rows": rows,
        "insights": factor_reading(
            country, start, end, data.batch_id, rows, cells, FIELDS
        ),
        "excluded": excluded,
        "evidence": [
            {"indicator": k, "year": int(t), **v} for (k, t), v in cells.items()
        ],
        "groups": groups,
        "fit": fit(rows),
        "alternative": fit(rows, ("lag_growth", "inflation")),
        "method": "Annual unemployment rate change (pp) on intercept, real GDP growth and CPI inflation (%). Alternative uses prior calendar year growth. Bartlett HAC(1), n/(n-p), asymptotic 95% intervals. Association only.",
    }
