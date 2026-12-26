"""Rebuild the dated ILOEST supplement from World Bank public WDI CSV ZIPs.

Run from web/ with python3 tools/insights_wdi.py [.cache/insights].
Only the no-argument form downloads archives. Neither mode accesses the database.
"""

import csv
import hashlib
import io
import json
import math
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

from research_wdi import COUNTRIES

SERIES = {
    "u": ("SL.UEM.TOTL.ZS", "Unemployment, total (% of total labor force)"),
    "p": (
        "SL.TLF.CACT.ZS",
        "Labor force participation rate, total (% of total population ages 15+)",
    ),
    "e": ("SL.EMP.TOTL.SP.ZS", "Employment to population ratio, 15+, total (%)"),
}


def parse(archive, code, title):
    with ZipFile(io.BytesIO(archive)) as source:
        (name,) = [n for n in source.namelist() if n.startswith(f"API_{code}_DS2_")]
        stream = io.StringIO(source.read(name).decode("utf-8-sig"))
    meta = csv.reader(stream)
    if next(meta)[:2] != ["Data Source", "World Development Indicators"]:
        raise ValueError(code)
    next(meta)
    key, stamp = next(meta)[:2]
    if (
        key != "Last Updated Date"
        or date.fromisoformat(stamp) > datetime.now(UTC).date()
    ):
        raise ValueError(code)
    next(meta)
    values = {}
    for row in csv.DictReader(stream):
        iso = row["Country Code"]
        if iso not in COUNTRIES:
            continue
        if (
            row["Indicator Code"] != code
            or row["Indicator Name"] != title + " (modeled ILO estimate)"
            or iso in values
        ):
            raise ValueError((code, iso))
        # No forecasts, annual estimates for ongoing years or zero imputation.
        values[iso] = {
            y: float(v)
            for y, v in row.items()
            if y and y.isdigit() and 1991 <= int(y) < int(stamp[:4]) and v
        }
        if not all(math.isfinite(v) and 0 <= v <= 100 for v in values[iso].values()):
            raise ValueError((code, iso))
    if sorted(values) != sorted(COUNTRIES):
        raise ValueError(code)
    return stamp, values


def main():
    rows, hashes, dates, retrieved = {}, {}, set(), []
    for key, (code, title) in SERIES.items():
        if len(sys.argv) > 1:
            path = Path(sys.argv[1]) / f"{code}.zip"
            archive = path.read_bytes()
            retrieved.append(datetime.fromtimestamp(path.stat().st_mtime, UTC))
        else:
            url = f"https://api.worldbank.org/v2/en/indicator/{code}?downloadformat=csv"
            with urlopen(url, timeout=45) as response:
                archive = response.read()
            retrieved.append(datetime.now(UTC))
        stamp, rows[key] = parse(archive, code, title)
        hashes[code] = hashlib.sha256(archive).hexdigest()
        dates.add(stamp)
    (stamp,) = dates
    if date.fromisoformat(stamp) > min(retrieved).date():
        raise ValueError("WDI update after capture")
    data = {
        "updated": stamp,
        "collected": max(retrieved).isoformat(timespec="seconds"),
        "sha256": hashes,
        "series": rows,
    }
    path = Path(__file__).resolve().parents[1] / "insights_wdi.json"
    path.write_text(json.dumps(data, allow_nan=False, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
