"""Replay the 2026-12 acceptance case against a local, read-only snapshot.

From the project root: PYTHONPATH=.:src python3 web/tools/verify_jobs.py
"""

import json
from pathlib import Path

from macropulse.analysis.factors import fit
from web.dataset import Batch
from web.factors import study
from web.labor import handle


def verify(data):
    runs = [
        study(
            data,
            {
                "view": "research",
                "country": "USA",
                "factors": "1",
                "start": "1992",
                "end": end,
            },
        )
        for end in ("2023", "2024", "2025")
    ]
    assert [len(r["rows"]) for r in runs] == [32, 33, 33]
    assert runs[0]["rows"] == runs[1]["rows"][:-1]
    assert runs[1]["rows"] == runs[2]["rows"]
    run = runs[0]
    evidence = run["insights"]
    assert not evidence["issue"] and len(evidence["declines"]) == 24
    assert evidence["exceptions"] == [2007, 2011]
    statuses = [item["status"] for item in evidence["candidates"]]
    assert statuses == ["sensitive", "reversal", "uncertain"]
    for year in evidence["exceptions"]:
        labor = handle(data, {"country": "USA", "year": str(year)})
        facts = labor["insights"]["facts"]
        assert all(evidence["facts"][k] == v for k, v in facts.items() if k[0] != "y")
        print(year, facts, next(r for r in run["rows"] if r["year"] == year))
    print("Batch", data.batch_id, "WDI", evidence["source"])
    print("Screen", statuses, "2025 exclusions", runs[-1]["excluded"])
    reduced = [r for r in run["rows"] if not 2020 <= r["year"] <= 2022]
    for model in (run["fit"], run["alternative"], fit(reduced)):
        print("n", model["n"], model["terms"][1])


if __name__ == "__main__":
    cache = Path(__file__).resolve().parents[1] / ".cache" / "batch.json"
    verify(Batch(json.loads(cache.read_text(encoding="utf8"))["payload"]))
