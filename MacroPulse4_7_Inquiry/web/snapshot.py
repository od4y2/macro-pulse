"""Build a local, read-only Overview snapshot from the project's query service."""

from __future__ import annotations

import json
import math
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from macropulse.analysis.vintage import latest_by_indicator
from macropulse.catalog import CATALOG
from macropulse.views.client import (
    LegacyRevisionUnavailable,
    QueryServiceClient,
    QueryServiceError,
)
from macropulse.views.labels import freshness_summary
from macropulse.views.overview import HEADLINE_INDICATORS, overview_cards

OUTPUT = Path(__file__).resolve().parent / "public" / "overview.json"
SERVICE = "http://127.0.0.1:8001"


def build(client: QueryServiceClient, *, previously_pinned: bool = False) -> dict:
    if client.health().get("status") != "ok":
        raise ValueError("Unhealthy query service")
    try:
        revision = client.dataset_revision()["revision"]
    except LegacyRevisionUnavailable:
        if previously_pinned:
            raise
        revision = None
    countries = client.countries(revision=revision)
    meta = {i["indicator_id"]: i for i in client.indicators(revision=revision)}
    catalog = {item.indicator_id: item for item in CATALOG}
    grouped = {c["iso3"]: [] for c in countries}
    for key in HEADLINE_INDICATORS:
        if key not in meta:
            continue
        rows = client.observations(
            indicator_id=key, latest_vintage=True, revision=revision
        )
        for row in latest_by_indicator(rows):
            if row["indicator_id"] != key or row["country_iso3"] not in grouped:
                raise ValueError("Unexpected observation identity")
            if row["value"] is not None and not math.isfinite(row["value"]):
                raise ValueError("Nonfinite observation")
            grouped[row["country_iso3"]].append(row)
    if not any(r["value"] is not None for rows in grouped.values() for r in rows):
        raise ValueError("No headline observations")
    now = datetime.now(UTC)
    economies = []
    for c in countries:
        rows = grouped[c["iso3"]]
        cards = overview_cards(rows, meta, catalog)
        fresh = {
            f["indicator_id"]: f["state"] for f in freshness_summary(rows, now.date())
        }
        for card in cards:
            key = card["indicator_id"]
            card["freshness"] = fresh.get(key, "no_data")
            if card["latest"]:
                latest = card["latest"]
                latest["source"] = {k: latest["source"][k] for k in ("system", "code")}
            card["points"] = [
                {
                    **{
                        k: r.get(k)
                        for k in (
                            "period",
                            "value",
                            "missing_reason",
                            "vintage",
                            "evidence_label",
                            "quality_grade",
                        )
                    },
                    "provider": r["source"]["system"],
                    "code": r["source"]["code"],
                }
                for r in sorted(rows, key=lambda r: r["period"])
                if r["indicator_id"] == key
            ]
        economies.append({"iso": c["iso3"], "name": c["name"], "cards": cards})
    # When the selected country's latest period is older, ask the same Python
    # model for the peer change as of that period, never its newer change.
    periods = {
        (card["indicator_id"], card["latest"]["period"])
        for economy in economies
        for card in economy["cards"]
        if card["latest"]
    }
    for economy in economies:
        for card in economy["cards"]:
            latest = card["latest"]
            if not latest:
                continue
            key = card["indicator_id"]
            for point in card["points"]:
                date = point["period"]
                if (key, date) not in periods or point["value"] is None:
                    continue
                if date == latest["period"]:
                    point["display"] = latest["value_display"]
                    continue
                earlier = [
                    row
                    for row in grouped[economy["iso"]]
                    if row["indicator_id"] == key and row["period"] <= date
                ]
                match = next(
                    c
                    for c in overview_cards(earlier, meta, catalog)
                    if c["indicator_id"] == key
                )
                point["display"] = match["latest"]["value_display"]
                point["change"] = match["change"]
    if revision and client.dataset_revision()["revision"] != revision:
        raise ValueError("Dataset changed during read")
    return {
        "schema": 1,
        "retrieved": now.isoformat(),
        "revision": revision,
        "economies": economies,
    }


def save(data: dict, output: Path) -> None:
    payload = json.dumps(
        data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=output.parent, suffix=".tmp", delete=False
    ) as f:
        tmp = Path(f.name)
        try:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(output)
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        pinned = OUTPUT.exists() and bool(json.loads(OUTPUT.read_text())["revision"])
        data = build(QueryServiceClient(SERVICE), previously_pinned=pinned)
        save(data, OUTPUT)
        print(
            f"Snapshot {data['retrieved']} · {len(data['economies'])} economies · pinned={bool(data['revision'])}"
        )
    except (ValueError, KeyError, TypeError, OSError, QueryServiceError) as error:
        print(
            f"Snapshot not updated ({type(error).__name__}). Check the local API on 8001."
        )
        raise SystemExit(1) from None
