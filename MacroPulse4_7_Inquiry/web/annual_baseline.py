"""Read only the immediately preceding confirmed annual publication."""

import gzip
import hashlib
import json
import sqlite3
import zlib
from contextlib import closing
from datetime import datetime
from functools import lru_cache

from web.daily_reader import DIRECTORY
from web.dataset import CACHE, Batch, encoded

METRICS = {"unemployment_rate", "gdp_real_growth", "cpi_inflation"}
COUNTRIES = {"CHN", "USA"}


@lru_cache(maxsize=1)
def _project(body, expected, first, current):
    # Schedule appends releases to a single seed and retains just three full
    # editions. Verify the original bytes before selecting the six series.
    data = json.loads(body)["payload"] if first else json.loads(gzip.decompress(body))
    if hashlib.sha256(encoded(data)).hexdigest() != expected:
        raise ValueError("Invalid predecessor")
    rows = data["rows"]
    if (
        len(rows) >= len(current.rows)
        or rows != current.rows[:len(rows)]
        or datetime.fromisoformat(data["retrieved"]) >= datetime.fromisoformat(current.retrieved)
    ):
        raise ValueError("Invalid publication order")
    part = Batch({
        **data,
        "countries": [c for c in data["countries"] if c["iso3"] in COUNTRIES],
        "indicators": [m for m in data["indicators"] if m["indicator_id"] in METRICS],
        "rows": [
            r for r in rows
            if r["country_iso3"] in COUNTRIES and r["indicator_id"] in METRICS
        ],
    })
    return dict(part.overview("unemployment_rate"), batch_id=expected, frozen=True)


def handle(batch, params):
    if set(params) != {"view"}:
        raise ValueError("Invalid annual baseline parameters")
    result = {"batch_id": batch.batch_id, "previous": None, "status": "missing"}
    seed = getattr(batch, "source_batch", None)
    if not seed or not getattr(batch, "frozen", False):
        return result
    path = DIRECTORY.parent / "updates.sqlite3"
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.2)) as db:
            row = db.execute(
                """SELECT c.seq, p.batch, p.payload FROM editions c
                   LEFT JOIN editions p ON p.seq = c.seq - 1 AND p.seed = c.seed
                   WHERE c.batch = ? AND c.seed = ?""",
                (batch.batch_id, seed),
            ).fetchone()
        if not row or (row[0] != 1 and not row[1]):
            return result
        seq, prior, body = row
        # Only publication #1 can prove the packaged seed was its predecessor.
        # Never skip a missing, corrupt or differently seeded intermediate batch.
        if seq == 1:
            prior, body = seed, CACHE.read_bytes()
        previous = _project(body, prior, seq == 1, batch)
        return dict(result, previous=previous, status="verified")
    except (OSError, sqlite3.Error, zlib.error, EOFError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return dict(result, status="unverified")
