"""Collect the public panel, preserving prior releases and their original provenance."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import UTC

from macropulse.analysis.vintage import latest_by_indicator
from macropulse.connectors.fred import FredConnector
from macropulse.connectors.pages import original_pages
from macropulse.ops.providers import (
    SeriesTarget,
    default_connector_factory,
    fetch_target,
)
from macropulse.ops.refresh import plan_series
from macropulse.ops.retry import fetch_with_retries
from macropulse.pipeline.normalize import normalize_series

JOBS = {"unemployment_rate", "youth_unemployment_rate"}


def panel(payload):
    """Only request approved primary series already present in this release."""
    result = defaultdict(dict)
    for row in latest_by_indicator(payload["rows"]):
        src = row["source"]
        target = SeriesTarget(
            row["indicator_id"], row["country_iso3"], src["system"], src["code"]
        )
        if src["role"] != "primary" or row["evidence_label"] != "real":
            raise ValueError("Unexpected seed data")
        result[target][row["period"]] = row
    if set(result) != set(plan_series()):
        raise ValueError("Catalog and published series differ")
    return result


def collect(target, key):
    if target.system == "fred":
        if not key:
            raise ValueError("Missing FRED credential")
        client = FredConnector(api_key=key)
    else:
        client = default_connector_factory(target.system)
    return fetch_with_retries(lambda: fetch_target(client, target)).series


def validated_rows(target, old, series):
    if (
        (series.country_iso3, series.system, series.series_id) != target[1:]
        or series.evidence_label != "real"
        or not series.points
        or len(series.points) > 5000
        or not series.raw_payload
    ):
        raise ValueError("Invalid series identity or coverage")
    withdrawals = set()
    if series.system == "world_bank":
        for page in original_pages(series.raw_payload):
            for row in json.loads(page)[1]:
                if (
                    row["countryiso3code"] != target.country_iso3
                    or row["indicator"]["id"].lower() != target.code.lower()
                ):
                    raise ValueError("World Bank response mismatch")
                if "value" in row and row["value"] is None:
                    withdrawals.add(row["date"] + "-01-01")
    received = series.retrieval_time.astimezone(UTC)
    stamp = received.isoformat().replace("+00:00", "Z")
    template = next(iter(old.values()))
    rows = {}
    for record in normalize_series(series, target.indicator_id):
        period = record.period.isoformat()
        if (
            period in rows
            or record.vintage > received.date()
            or record.period > received.date()
            or any(
                template[k] != getattr(record, k)
                for k in ("unit", "frequency", "seasonal_adjustment")
            )
            or (record.value is not None and not math.isfinite(record.value))
        ):
            raise ValueError("Invalid observation")
        rows[period] = dict(
            template,
            period=period,
            value=record.value,
            missing_reason=record.missing_reason,
            release_time=stamp,
            retrieval_time=stamp,
            vintage=record.vintage.isoformat(),
            quality_grade=record.quality_grade,
            evidence_label=record.evidence_label,
        )
    # A dated, explicit historical null is a revision. An omitted period,
    # an empty field or losing the latest observation is not a complete read.
    known = {period for period, row in old.items() if row["value"] is not None}
    lost = known.difference(p for p, row in rows.items() if row["value"] is not None)
    if lost and (
        max(known) in lost or not lost <= withdrawals or not lost <= rows.keys()
    ):
        raise ValueError("Lost prior coverage")
    changed = []
    for period, row in rows.items():
        before = old.get(period)
        if before and (before["value"], before["missing_reason"]) == (
            row["value"],
            row["missing_reason"],
        ):
            continue
        if before and row["vintage"] <= before["vintage"]:
            raise ValueError("Conflicting or older vintage")
        if before or row["value"] is not None:
            changed.append(row)
    return list(rows.values()) if target.indicator_id in JOBS else changed


def additions(current, ready):
    """Publish matched employment vintages together, keeping both old versions."""
    delta = []
    paired = defaultdict(list)
    for target, rows in ready.items():
        if target.indicator_id in JOBS:
            paired[target.country_iso3].append((target, rows))
        else:
            delta.extend(rows)
    for group in paired.values():
        if len(group) != len(JOBS):
            continue
        candidates = [
            (row, current[target].get(row["period"]))
            for target, rows in group
            for row in rows
        ]
        if not any(row["value"] != (old or {}).get("value") for row, old in candidates):
            continue
        if len({row["vintage"] for row, _ in candidates}) != 1:
            raise ValueError("Employment vintages differ")
        delta.extend(
            row for row, old in candidates if not old or row["vintage"] > old["vintage"]
        )
    return sorted(
        delta, key=lambda r: (r["indicator_id"], r["country_iso3"], r["period"])
    )


def build(payload, delta, stamp, seed):
    from web.brief_topics import handle
    from web.frozen import edition

    from web.labor import handle as labor

    if not delta:
        return None
    current = edition(dict(payload, retrieved=stamp, rows=payload["rows"] + delta))
    current.batch.source_batch = seed
    for iso in current.batch.countries:
        result = handle(current.batch, {"country": iso, "view": "brief-topics"})
        if [len(topics) for topics in result["topics"]] != [8, 8]:
            raise ValueError("Incomplete briefing")
    if not labor(current.batch, {"country": "CHN", "year": "2023"})["inputs"]:
        raise ValueError("Missing headline evidence")
    return current
