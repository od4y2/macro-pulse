"""Export the two-year employment fixture through the real labor service."""

import argparse
import csv
import json
from pathlib import Path

from web.labor import handle
from web.tests.test_labor_web import batch


def export(path):
    with path.open(newline="", encoding="utf-8") as file:
        years = sorted(csv.DictReader(file), key=lambda row: int(row["year"]))
    if len(years) != 2 or int(years[1]["year"]) - int(years[0]["year"]) != 1:
        raise ValueError("The employment fixture must contain two consecutive years")
    fixture = batch(tuple(float(row[key]) for key in ("all", "youth") for row in years))
    for index, row in enumerate(fixture.rows):
        row["period"] = f"{years[index % 2]['year']}-01-01"
        row["vintage"] = "2026-09-10"
        row.pop("release_time")
    result = handle(fixture, {"country": "CHN", "year": years[-1]["year"]})
    if result["issues"]:
        raise ValueError(f"The labor service rejected the fixture: {result['issues']}")
    changes = result["changes"]
    return {"jobs": {
        "all_change": changes["headline"],
        "youth_change": changes["youth"],
        "before": result["gaps"][0],
        "after": result["gaps"][1],
        "gap_change": changes["gap"],
    }}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    print(json.dumps(export(args.fixture), allow_nan=False))
