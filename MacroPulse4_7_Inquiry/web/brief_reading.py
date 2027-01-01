"""Edition-bound interpretation. Numeric observations always come from the tables."""

import hashlib
import json
from functools import cache
from pathlib import Path

from web.brief_core import JOB, YOUTH

# Show the underlying comparison alongside the headline, including in exports.
CONTEXT = {
    "growth": ("population", "perCapita", JOB, YOUTH),
}


@cache
def edition():
    try:
        return json.loads(Path(__file__).with_name("brief_readings.json").read_bytes())
    except (OSError, ValueError):
        return {}


def identity(country, topic, batch, series):
    payload = json.dumps(
        [country, topic, batch, series], sort_keys=True, allow_nan=False
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def comparison(series, zh):
    """Align three consecutive annual levels before comparing two growth rates."""
    tables = {s.get("subject", s.get("metric")): dict(s["points"]) for s in series}
    years = list(tables["gdp_real_growth"])[-2:]
    if len(years) != 2 or int(years[0]) + 1 != int(years[1]):
        return None
    prior = str(int(years[0]) - 1)
    rows = []
    for key in ("gdp_real_growth", "population", "perCapita"):
        values = tables.get(key, {})
        if not all(y in values for y in years):
            return None
        rates = [values[y] for y in years]
        if key != "gdp_real_growth":
            if any(values.get(y, 0) <= 0 for y in (prior, *years)):
                return None
            rates = [(values[y] / values[str(int(y) - 1)] - 1) * 100 for y in years]
        rows.append([*rates, rates[1] - rates[0]])
    errors = [
        rows[0][j] - (rows[1][j] + rows[2][j] + rows[1][j] * rows[2][j] / 100)
        for j in (0, 1)
    ]
    difference = max(map(abs, errors))
    return {
        "difference": (
            f"两表推算与 GDP 主序列最多相差 {difference:.2f} 个百分点。总量以主序列为准。"
            if zh
            else f"Derived and reported growth differ by up to {difference:.2f} pp. Use the reported series for total growth."
        )
        if difference >= 0.005
        else "",
        "years": years,
        "rows": rows,
        "method": (
            "人口和人均产出增速按本年值除以上年值减一计算。总量增速约等于两者增速之和加上二者乘积（按小数计算）。变化按未舍入值相减。这是算术拆分，不能据此判断因果。"
            if zh
            else "Population and real output per person use annual percentage changes. Total growth approximately equals their sum plus their product in decimal form. Changes use unrounded values. This accounting identity does not establish causation."
        ),
    }


def enrich(topics, country, batch, *, book=None, source_batch=None):
    if book is None:
        book = edition()
    for notes in topics:
        columns = {
            s.get("metric", s.get("subject")): s
            for n in notes.values()
            for s in n["series"]
        }
        for key, extras in CONTEXT.items():
            if key in notes and notes[key]["series"]:
                notes[key]["series"].extend(columns[k] for k in extras if k in columns)
    for key in topics[0]:
        both = [notes[key] for notes in topics]
        series = [n["series"] for n in both]
        ref = identity(country, key, batch, series)
        item = book.get(country, {}).get(key, {})
        # A different country's update can change the global batch ID.
        # Reuse a reading only for identical bilingual series and context.
        original = identity(country, key, source_batch, series) if source_batch else ref
        for index, note in enumerate(both):
            note["input_id"] = ref
            if key == "growth" and note["series"]:
                table = comparison(note["series"], index == 0)
                if table:
                    note["comparison"] = table
            if item.get("input_id") in (ref, original):
                note["reading"] = item["zh" if not index else "en"]
