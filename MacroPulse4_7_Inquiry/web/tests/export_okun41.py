"""Map a synthetic teaching CSV to the production Okun calculation boundary."""

import csv
import json
import sys

from macropulse.analysis.okun import INDICATORS, Window
from macropulse.analysis.okun_results import analyze
from macropulse.analysis.research import indicator_unit


def _input(year, indicator, value):
    return {
        "country_iso3": "SYN",
        "indicator_id": indicator,
        "period": f"{year}-01-01",
        "vintage": f"{year}-01-01",
        "value": float(value) if value else None,
        "frequency": "annual",
        "unit": indicator_unit(indicator),
        "missing_reason": None if value else "absent",
        "source": {"system": "synthetic", "code": indicator},
        "quality_grade": "ungraded",
        "evidence_label": "synthetic",
    }


def series(data, name):
    rows = [
        _input(item["year"], indicator, item[column])
        for item in data
        for indicator, column in zip(INDICATORS, ("g", name), strict=True)
    ]
    years = [int(item["year"]) for item in data]
    return Window.from_selected("SYN", rows, min(years), max(years))


def project(result):
    fit = result["diagnostics"]
    return {
        "n": result["n"],
        **{
            field: fit[field]
            for field in ("slope", "se", "lower", "upper", "direction")
        },
        "loo_min": fit["loo"]["min"],
        "loo_max": fit["loo"]["max"],
        "flip": bool(fit["loo"]["flips"]),
        "lag1_slope": fit["lag"]["slope"],
    }


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as csv_file:
        data = list(csv.DictReader(csv_file))
    lab = {
        name: project(analyze(series(data, name)))
        for name in data[0]
        if name not in {"year", "g"}
    }
    print(json.dumps({"lab": lab}, allow_nan=False))
