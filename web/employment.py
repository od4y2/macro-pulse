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
