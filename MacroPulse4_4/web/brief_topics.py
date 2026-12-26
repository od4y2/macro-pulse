"""Read-only public research notes with an optional snapshot edition."""

import json
from functools import cache
from pathlib import Path

from web.brief_annual import annual
from web.brief_core import bilingual_core
from web.brief_reading import enrich

# Sections cite dated releases. A reader may browse countries with coverage
# without treating an example elsewhere as a finding for the selected country.
COLLECTIONS = {
    "consumption": {"CHN": [2], "JPN": [0, 1], "GBR": [1], "BRA": [0]},
    "industry": {"CHN": [0, 1], "DEU": [0, 1], "BRA": [1]},
}


@cache
def archive():
    return json.loads((Path(__file__).parent / "src/countryIssues.json").read_bytes())


def handle(batch, params):
    country = params.get("country")
    if set(params) != {"country", "view"} or country not in batch.countries:
        raise ValueError("Unknown country or option")
    # Return the dated feature for the current country only. Keep its release
    # dates and citations out of the local numerical sample and the AI request.
    topics = [
        notes | annual(country, zh)
        for notes, zh in zip(bilingual_core(batch, country), (True, False), strict=True)
    ]
    enrich(topics, country, batch.batch_id, source_batch=getattr(batch, "source_batch", None))
    return {
        "batch": batch.batch_id,
        "country": country,
        "topics": topics,
        "feature": archive().get(country),
        "collections": {
            key: {iso: indices for iso, indices in sections.items() if iso in batch.countries}
            for key, sections in COLLECTIONS.items()
        },
    }
