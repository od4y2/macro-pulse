"""One validated local batch shared by the browser views. Never opens a DB."""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import threading
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from macropulse.analysis.vintage import latest_by_indicator
from macropulse.briefing.prose import display_value
from macropulse.views.client import (
    DatasetRevisionConflict,
    LegacyRevisionUnavailable,
    QueryServiceClient,
    QueryServiceError,
)
from macropulse.views.labels import freshness_summary
from macropulse.views.naming import display_name, unit_display
from macropulse.views.overview import (
    HEADLINE_INDICATORS,
    change_display,
    consecutive_prior,
    latest_observed,
    source_label,
    source_url,
)
from web.snapshot import SERVICE, save

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache" / "batch.json"
TTL = 900


def encoded(value):
    return json.dumps(
        value, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


def code_version():
    # This preview combines several trees. Do not record an unrelated parent HEAD.
    if not (ROOT.parent / ".git").exists():
        return None
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=2,
        ).strip()
    except (subprocess.SubprocessError, OSError):
        return None


def summary(rows, meta):
    key = meta["indicator_id"]
    latest = latest_observed(rows)
    card = {
        "indicator_id": key,
        "title": display_name(key, meta["name"]),
        "latest": None,
        "change": None,
        "change_reason": None,
        "unavailable_reason": None,
    }
    if latest is None:
        reason = rows[-1].get("missing_reason") if rows else None
        card["unavailable_reason"] = reason or (
            "This series covers the United States only."
            if key in ("policy_rate", "gdp_real_level_usa")
            else "No observation available for this economy."
        )
        return card
    source = {field: latest["source"][field] for field in ("system", "code")}
    card["latest"] = {
        field: latest[field]
        for field in (
            "value",
            "period",
            "unit",
            "frequency",
            "quality_grade",
            "vintage",
            "evidence_label",
        )
    }
    card["latest"].update(
        source=source,
        source_label=source_label(source),
        source_url=source_url(source),
        unit_display=unit_display(latest["unit"]),
        value_display=display_value(latest["value"]),
    )
    prior = consecutive_prior(latest, rows)
    if prior:
        a, b = latest["value"], prior["value"]
        card["change"] = {
            "prior_period": prior["period"],
            "prior_value": b,
            "prior_value_display": display_value(b),
            "change_display": change_display(a, b, latest["unit"]),
            "direction": "up" if a > b else "down" if a < b else "unchanged",
        }
    else:
        card["change_reason"] = "No observation in the preceding period."
    return card


class Batch:
    def __init__(self, payload):
        if payload["schema"] != 2:
            raise ValueError("Unexpected schema")
        self.revision = payload["revision"]
        self.retrieved = payload["retrieved"]
        stamp = datetime.fromisoformat(self.retrieved)
        self.rows = payload["rows"]
        self.countries = {c["iso3"]: c["name"] for c in payload["countries"]}
        self.meta = {i["indicator_id"]: i for i in payload["indicators"]}
        self.code_sha = code_version()
        self.batch_id = hashlib.sha256(encoded(payload)).hexdigest()
        if not self.rows or not any(r["value"] is not None for r in self.rows):
            raise ValueError("Empty result")
        for row in self.rows:
            meta = self.meta[row["indicator_id"]]
            source = row["source"]
            if (
                row["country_iso3"] not in self.countries
                or not source
                or not source.get("code")
                or not source.get("system")
                or row["unit"] != meta["unit"]
                or row["frequency"] != meta["frequency"]
                or (row["value"] is not None and not math.isfinite(row["value"]))
            ):
                raise ValueError("Invalid observation metadata")

        latest = latest_by_indicator(self.rows)
        grouped = defaultdict(list)
        for r in latest:
            grouped[(r["country_iso3"], r["indicator_id"])].append(r)
        for series in grouped.values():
            series.sort(key=lambda r: r["period"])
        fresh = {
            (f["country_iso3"], f["indicator_id"]): f["state"]
            for f in freshness_summary(latest, stamp.date())
        }
        self.economies = []
        order = list(dict.fromkeys([*HEADLINE_INDICATORS, *self.meta]))
        for iso, name in self.countries.items():
            cards = []
            for key in order:
                if key not in self.meta:
                    continue
                rows = grouped[iso, key]
                # latest_by_indicator has already validated the whole series and
                # resolved every vintage. Only the latest valued cell and its
                # immediate predecessor can contribute to this summary. Keep
                # missing cells in place, including an all-missing tail.
                end = next(
                    (i + 1 for i in reversed(range(len(rows))) if rows[i]["value"] is not None),
                    len(rows),
                )
                card = summary(rows[max(0, end - 2) : end], self.meta[key])
                card["freshness"] = fresh.get((iso, key), "no_data")
                if rows:
                    card["adjustments"] = sorted(
                        {r.get("seasonal_adjustment") or "unknown" for r in rows}
                    )
                cards.append(card)
            self.economies.append({"iso": iso, "name": name, "cards": cards})
        peers = defaultdict(set)
        for e in self.economies:
            for c in e["cards"]:
                if c["latest"]:
                    peers[c["indicator_id"]].add(c["latest"]["period"])
        for e in self.economies:
            for c in e["cards"]:
                key = c["indicator_id"]
                rows = grouped[e["iso"], key]
                points = []
                for i, r in enumerate(rows):
                    point = {
                        field: r.get(field)
                        for field in (
                            "period",
                            "value",
                            "missing_reason",
                            "vintage",
                            "evidence_label",
                            "quality_grade",
                        )
                    }
                    point.update(
                        provider=r["source"]["system"], code=r["source"]["code"]
                    )
                    if r["period"] in peers[key] and r["value"] is not None:
                        # The preceding record suffices because gaps forbid a change.
                        past = summary(rows[max(0, i - 1) : i + 1], self.meta[key])
                        point.update(
                            change=past["change"],
                            display=past["latest"]["value_display"],
                        )
                    points.append(point)
                c["points"] = points

    def overview(self, metric, warning=""):
        if metric not in self.meta:
            raise ValueError("Unknown indicator")
        # The discovery screen and its comparisons share one admitted catalogue.
        keys = {*HEADLINE_INDICATORS, metric, "policy_rate_international", "youth_unemployment_rate"}
        return {
            "schema": 2,
            "batch_id": self.batch_id,
            "revision": self.revision,
            "retrieved": self.retrieved,
            **({"frozen": True} if getattr(self, "frozen", False) else {}),
            "cached": bool(warning),
            "warning": warning,
            "economies": [
                {
                    **e,
                    "cards": [
                        c if c["indicator_id"] in keys else {**c, "points": []}
                        for c in e["cards"]
                    ],
                }
                for e in self.economies
            ],
        }


def load(client, previously_pinned=False):
    if client.health().get("status") != "ok":
        raise QueryServiceError("Offline")
    try:
        revision = client.dataset_revision()["revision"]
    except LegacyRevisionUnavailable:
        if previously_pinned or not client.legacy_allowed:
            raise DatasetRevisionConflict("Lost pin") from None
        revision = None
    payload = {
        "schema": 2,
        "revision": revision,
        "countries": client.countries(revision=revision),
        "indicators": client.indicators(revision=revision),
        "rows": client.observations(revision=revision),
    }
    if revision and client.dataset_revision()["revision"] != revision:
        raise DatasetRevisionConflict("Changed during read")
    payload["retrieved"] = datetime.now(UTC).isoformat()
    return payload


class Store:
    def __init__(self, path=CACHE, client=None):
        self.client = client or QueryServiceClient(SERVICE, timeout=8, retries=0)
        self.lock = threading.Lock()
        self.path = path
        self.batch = None
        self.warning = ""
        self.expires = 0
        try:
            saved = json.loads(path.read_text())
            candidate = Batch(saved["payload"])
            if candidate.batch_id == saved["batch_id"]:
                self.batch = candidate
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            pass

    def read(self, refresh=False):
        requested = time.monotonic()
        with self.lock:
            if (
                self.batch
                and (not refresh or self.expires - TTL >= requested)
                and time.monotonic() < self.expires
            ):
                return self.batch, self.warning
            try:
                payload = load(self.client, bool(self.batch and self.batch.revision))
                candidate = Batch(payload)
                save({"payload": payload, "batch_id": candidate.batch_id}, self.path)
            except (
                QueryServiceError,
                ValueError,
                KeyError,
                TypeError,
                OSError,
                AttributeError,
            ) as exc:
                if not self.batch:
                    raise
                self.warning = (
                    "Revision conflict."
                    if isinstance(exc, DatasetRevisionConflict)
                    else "Refresh failed or incomplete."
                )
                self.expires = time.monotonic() + 30
            else:
                self.batch = candidate
                self.warning = ""
                self.expires = time.monotonic() + TTL
            return self.batch, self.warning
