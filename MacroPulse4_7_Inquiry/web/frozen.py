"""Serve a frozen public macro batch only, without upstream or provider access."""

import json
import sys
from types import SimpleNamespace

from web.dataset import CACHE, Batch
from web.server import Handler, ThreadingHTTPServer


def edition(payload, expected=None):
    """Keep requests pinned to one validated edition, including after rotation."""
    batch = Batch(payload)
    batch.frozen = True
    if expected is not None and batch.batch_id != expected:
        raise ValueError("Batch mismatch")
    return SimpleNamespace(
        batch=batch,
        payload=payload,
        warning="",
        read=lambda refresh=False: (batch, ""),
    )


def frozen():
    doc = json.loads(CACHE.read_bytes())
    return edition(doc["payload"], doc["batch_id"])


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler) as server:
        server.store = frozen()
        server.serve_forever()
