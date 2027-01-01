"""Attach a deterministic, language-independent reading to one applied run."""

from web.employment import CODES, DEFINITION, evidence
from web.insight_screen import screen


def _reading(kind, country, start, end, batch, years, facts, verified):
    supplemental = evidence(country, facts, verified) if years else {"issue": "empty"}
    facts = supplemental.get("facts", facts)
    # Labor has just one change. Factor rows already contain both calendar bases.
    changes = years if kind == "factors" else [end]
    declines = [y for y in changes if facts[f"u.{y}"] < facts[f"u.{y - 1}"]]
    exceptions = [
        y
        for y in declines
        if not supplemental["issue"] and facts[f"e.{y}"] <= facts[f"e.{y - 1}"]
    ]
    # Explicit exception search, never presented as an estimate of an effect.
    focus = (exceptions or declines or years)[-1] if years else None
    return {
        "rules": "jobs-1",
        "finding": kind,
        "definition": DEFINITION,
        "country": country,
        "start": start,
        "end": end,
        "years": years,
        "batch": batch,
        "source": None,
        "collected": None,
        "facts": facts,
        "codes": CODES if not supplemental["issue"] else {"u": CODES["u"]},
        "focus": focus,
        "declines": declines,
        "exceptions": exceptions,
        "candidates": [],
        "unusual": [],
        "split": None,
        **supplemental,
    }


def labor_reading(country, year, batch, inputs):
    keys = {"unemployment_rate": "u", "youth_unemployment_rate": "y"}
    facts = {f"{keys[r['indicator_id']]}.{r['period'][:4]}": r["value"] for r in inputs}
    real = all(r["evidence_label"] == "real" for r in inputs)
    return _reading(
        "labor", country, year - 1, year, batch, [year - 1, year], facts, real
    )


def factor_reading(country, start, end, batch, rows, cells, fields):
    years = [r["year"] for r in rows]
    facts = {}
    keys = {
        "unemployment": "u",
        "previous": "u",
        "growth": "g",
        "lag_growth": "g",
        "inflation": "c",
    }
    verified = True
    for r in rows:
        for name, (indicator, lag) in fields.items():
            year = r["year"] - lag
            facts[f"{keys[name]}.{year}"] = r[name]
            verified &= cells[indicator, str(year)]["quality"] == "real"
    reading = _reading("factors", country, start, end, batch, years, facts, verified)
    return {**reading, **screen(rows, start, end)}
