"""Build the question guide's dated WDI supplement. No database writes.

Run from web/ with python3 tools/research_wdi.py [directory of CODE.zip files].
Without a directory, fetch only the public indicator archives listed below.
"""

import csv
import io
import json
import math
import sys
from datetime import date
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

COUNTRIES = ["BRA", "CHN", "DEU", "GBR", "IND", "JPN", "KOR", "MEX", "USA", "ZAF"]
CODES = (
    "GC.TAX.TOTL.CN",
    "GC.TAX.TOTL.GD.ZS",
    "GC.DOD.TOTL.GD.ZS",
    "SP.DYN.CBRT.IN",
    "SP.DYN.TFRT.IN",
    "SP.POP.TOTL",
    "NY.GDP.PCAP.KD",
    "NE.EXP.GNFS.KD.ZG",
    "NE.IMP.GNFS.KD.ZG",
)


def read_indicator(code, archive):
    with ZipFile(archive) as source:
        (name,) = [n for n in source.namelist() if n.startswith(f"API_{code}_DS2_")]
        stream = io.StringIO(source.read(name).decode("utf-8-sig"))
    meta = csv.reader(stream)
    if next(meta)[:2] != ["Data Source", "World Development Indicators"]:
        raise ValueError(code)
    next(meta)
    key, stamp = next(meta)[:2]
    if key != "Last Updated Date":
        raise ValueError(code)
    updated = date.fromisoformat(stamp)
    next(meta)
    values = {}
    for row in csv.DictReader(stream):
        iso = row["Country Code"]
        if iso not in COUNTRIES:
            continue
        if row["Indicator Code"] != code or iso in values:
            raise ValueError((code, iso))
        values[iso] = {
            year: float(v)
            for year, v in row.items()
            if year and year.isdigit() and 2010 <= int(year) <= updated.year and v
        }
        if not all(math.isfinite(v) for v in values[iso].values()):
            raise ValueError((code, iso))
    if sorted(values) != sorted(COUNTRIES):
        raise ValueError(code)
    return {"updated": stamp, "years": values}


def main():
    result = {}
    for code in CODES:
        if len(sys.argv) > 1:
            archive = Path(sys.argv[1]) / f"{code}.zip"
        else:
            url = f"https://api.worldbank.org/v2/en/indicator/{code}?downloadformat=csv"
            with urlopen(url, timeout=30) as response:
                archive = io.BytesIO(response.read())
        result[code] = read_indicator(code, archive)
    output = Path(__file__).resolve().parents[1] / "src" / "researchWdi.json"
    output.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
