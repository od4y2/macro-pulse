"""Annual ILOEST evidence. Only the supplemental triplet shares a WDI update."""

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import lru_cache
from math import isfinite
from pathlib import Path

WDI = Path(__file__).with_name("insights_wdi.json")
CODES = {"u": "SL.UEM.TOTL.ZS", "p": "SL.TLF.CACT.ZS", "e": "SL.EMP.TOTL.SP.ZS"}
POPULATION = "all_sexes_15_plus"
DEFINITION = "annual-%-ILOEST-15+-labor-force-vs-population"
# Values published to .001 pp. Three independent roundings can compound.
ROUNDING = Decimal(".001501")


def rate(value):
    if type(value) not in (float, int) or not isfinite(value) or not 0 <= value <= 100:
        raise ValueError("invalid rate")
    return Decimal(str(value))


def employment_share(u, p, *, population, participation_population):
    """Compute only after the same country, year, unit and edition have been joined."""
    if population != POPULATION or participation_population != population:
        raise ValueError("population")
    return rate(p) * (1 - rate(u) / 100)


@lru_cache(maxsize=1)
def supplement():
    source = json.loads(WDI.read_text(encoding="utf8"))
    updated = date.fromisoformat(source["updated"])
    collected = datetime.fromisoformat(source["collected"])
    if (
        not updated <= collected.date()
        or collected > datetime.now(UTC)
        or set(source["sha256"]) != set(CODES.values())
        or set(source["series"]) != set(CODES)
    ):
        raise ValueError("version")
    return source


def evidence(country, facts, real):
    """All-or-none across the exact unemployment years. No bridging or backfills.

    Use the WDI unemployment copy to verify compatibility and the identity.
    The main batch vintage remains independently visible in the original result.
    """
    if not real:
        return {"issue": "unverified"}
    try:
        source = supplement()
        series = source["series"]
        extra = {}
        for key, value in facts.items():
            if not key.startswith("u."):
                continue
            year = key[2:]
            if int(year) >= int(source["updated"][:4]):
                return {"issue": "incomplete"}
            u, p, e = (series[k][country][year] for k in ("u", "p", "e"))
            if rate(u) != rate(value):
                return {"issue": "revision"}
            implied = employment_share(
                u, p, population=POPULATION, participation_population=POPULATION
            )
            if abs(rate(e) - implied) > ROUNDING:
                return {"issue": "identity"}
            extra[f"p.{year}"] = p
            extra[f"e.{year}"] = e
        return {
            "issue": None,
            "source": source["updated"],
            "collected": source["collected"],
            "facts": {**facts, **extra},
        }
    except KeyError:
        return {"issue": "missing"}
    except (OSError, ValueError, TypeError, OverflowError):
        return {"issue": "unavailable"}


def lookup(batch, params, read_unemployment):
    """Read each supplemental series independently. Audit only adjacent pairs."""
    country, share = params["country"], params["share"]
    if share not in ("p", "e", "check") or set(params) - {
        "view", "country", "share", "from", "through"
    }:
        raise ValueError("Invalid labor lookup")
    for key in ("from", "through"):
        if key in params and (len(params[key]) != 4 or not params[key].isdecimal()):
            raise ValueError("Invalid year")
    source = supplement()
    cutoff = int(source["updated"][:4]) - 1
    start = int(params.get("from", 1991))
    end = int(params.get("through", max(start, cutoff)))
    if not 1801 <= start <= end <= 2200 or ("through" in params and "from" not in params):
        raise ValueError("Invalid range")
    rows = []
    for year in range(start, end + 1):
        row = {"year": year}
        for key in CODES:
            try:
                value = source["series"][key][country][str(year)]
                if year <= cutoff:
                    rate(value)
                    row[key] = value
            except (KeyError, ValueError, TypeError, OverflowError):
                pass
        if rows and share == "check":
            inputs, issues, _ = read_unemployment(year)
            if issues:
                row["issue"] = issues[0]["reason"]
            else:
                facts = {f"u.{r['period'][:4]}": r["value"] for r in inputs}
                real = all(r["evidence_label"] == "real" for r in inputs)
                row["issue"] = evidence(country, facts, real)["issue"]
                row["vintage"] = inputs[0]["vintage"]
                row["version"] = inputs[0]["version"]
                if not row["issue"]:
                    row["decline"] = row["u"] < rows[-1]["u"]
                    row["exception"] = row["decline"] and row["e"] <= rows[-1]["e"]
        rows.append(row)
    return {
        "method": "ilo-share-v1", "share": share, "country": country,
        "definition": DEFINITION, "retrieved": batch.retrieved, "revision": batch.revision,
        "batch_id": batch.batch_id, "source": source["updated"],
        "collected": source["collected"], "codes": CODES, "rows": rows,
    }
