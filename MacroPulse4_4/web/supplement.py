"""Read-only reference series. These do not join the primary panel."""

from functools import cache
import json
from pathlib import Path


@cache
def _table(filename):
    return json.loads((Path(__file__).parent / "src" / filename).read_bytes())


def supplement(batch, params):
    iso = params.get("country")
    if set(params) != {"country", "kind", "view"} or iso not in batch.countries:
        raise ValueError("Invalid reference series request")
    kind = params["kind"]
    if kind == "history":
        return _table("researchHistory.json")[iso]
    if kind == "debt":
        return _table("researchDebt.json").get(iso, {})
    series = _table("separateSeries.json")
    if kind == "neet":
        return series["neet"][iso]
    if kind == "euro" and iso == "DEU":
        return series["euro"]
    if kind == "bls" and iso == "USA":
        return series["bls"]
    raise ValueError("Unavailable reference series")
