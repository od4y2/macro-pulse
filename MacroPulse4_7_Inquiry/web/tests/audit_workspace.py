"""Read-only cross-check of the current full workspace cache against 8001."""

import io
import json
import zipfile
from base64 import b64decode
from collections import Counter

from macropulse.analysis import research as lab
from macropulse.views import assembly
from macropulse.views.overview import overview_cards
from scripts.verify_research import _verify
from web import comparison, research
from web.dataset import CACHE, SERVICE, Batch, QueryServiceClient


def check(path=CACHE):
    cache = json.loads(path.read_bytes())
    batch = Batch(cache["payload"])
    assert batch.batch_id == cache["batch_id"]
    service = QueryServiceClient(SERVICE)
    pin = batch.revision
    assert service.countries(revision=pin) == cache["payload"]["countries"]
    assert service.indicators(revision=pin) == cache["payload"]["indicators"]
    totals = Counter()
    print(
        batch.retrieved,
        batch.batch_id[:12],
        len(batch.rows),
        "all vintages",
        pin or "unpinned",
    )
    latest = []
    for key in batch.meta:
        supplied = service.observations(
            indicator_id=key, latest_vintage=True, revision=pin
        )
        assert supplied
        latest.extend(supplied)
        screen = batch.overview(key)
        matrix = comparison.handle(
            batch,
            {
                "view": "comparison",
                "country": "USA",
                "metric": key,
                "range": "All",
                "countries": ",".join(batch.countries),
            },
        )
        original = assembly.heatmap_matrix(supplied, list(batch.countries))
        assert matrix["periods"] == original["periods"]
        for line, values in zip(matrix["cells"], original["z"], strict=True):
            assert [c["value"] for c in line] == values
            totals["heatmap"] += len(line)
        for e in screen["economies"]:
            c = next(c for c in e["cards"] if c["indicator_id"] == key)
            rows = sorted(
                (r for r in supplied if r["country_iso3"] == e["iso"]),
                key=lambda r: r["period"],
            )
            for p, r in zip(c["points"], rows, strict=True):
                for field in (
                    "period",
                    "value",
                    "missing_reason",
                    "evidence_label",
                    "quality_grade",
                    "vintage",
                ):
                    assert p[field] == r[field], (key, e["iso"], field)
                assert (p["provider"], p["code"]) == (
                    r["source"]["system"],
                    r["source"]["code"],
                )
                totals["null" if p["value"] is None else "nonempty"] += 1
            valued = [r for r in rows if r["value"] is not None]
            assert bool(c["latest"]) == bool(valued)
            if valued:
                assert all(
                    c["latest"][k] == valued[-1][k]
                    for k in ("value", "period", "unit", "frequency")
                )
                totals["available"] += 1
            else:
                totals["unavailable"] += 1
    for e in batch.economies:
        rows = [r for r in latest if r["country_iso3"] == e["iso"]]
        ref = overview_cards(rows, batch.meta)
        for c, r in zip(e["cards"][:4], ref, strict=True):
            assert c["indicator_id"] == r["indicator_id"] and c["change"] == r["change"]
        profile = comparison.handle(
            batch, {"view": "country", "country": e["iso"], "metric": "gdp_real_growth"}
        )
        for item in profile["items"]:
            c = next(c for c in e["cards"] if c["indicator_id"] == item["indicator_id"])
            last = c["latest"] or {}
            assert (item["latest_period"], item["latest_value"]) == (
                last.get("period"),
                last.get("value"),
            )
            totals["profiles"] += 1
    print(dict(totals))
    for p in lab.PAIR_PRESETS:
        study = research.handle(
            batch,
            {
                "view": "research",
                "country": "USA",
                "mode": p["mode"],
                "x": p["x_indicator"],
                "y": p["y_indicator"],
                "tx": p["x_transform"],
                "ty": p["y_transform"],
                "lag": str(p["lag_steps"]),
                "annual": "1" if p["aggregation"] else "0",
            },
        )
        files = study["downloads"]
        with zipfile.ZipFile(io.BytesIO(b64decode(files["research.zip"]))) as z:
            _verify({k: z.read(k) for k in z.namelist()})
            assert all(z.read(k) == files[k].encode() for k in z.namelist())
        print(
            p["key"], study["fit"]["n"], len(study["excluded"]), study["sampleId"][:12]
        )
    if pin:
        assert service.dataset_revision()["revision"] == pin


if __name__ == "__main__":
    check()
