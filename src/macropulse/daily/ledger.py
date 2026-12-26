"""Frozen Daily source coverage and event evidence.

A collector may supply event_id, original_url or correction_of (source row ID)
to explicitly link documents. source_role may be announcement, correction,
reprint or commentary. Optional quote and observation_period come from the
source. Missing publication times support period comparisons only.

Each issue stores the source ledger and its preceding snapshots. replay returns
a detached snapshot of the last edition issued at or before an aware cutoff.
It returns None before the first available snapshot. Legacy issues can be
replayed from their own archived cutoff.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import UTC, date, datetime, time, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo

from .china import SH
from .sources import LOCAL_ZONE, NEW_YORK

EVIDENCE = {"announcement", "correction"}
_ROLES = EVIDENCE | {"reprint", "commentary"}
_SOURCE_ZONE = {
    **LOCAL_ZONE,
    "nbs": SH,
    "ndrc": SH,
    "usdebt": NEW_YORK,
    "nyfed": NEW_YORK,
    "bls": NEW_YORK,
    "ust": NEW_YORK,
    "fx": ZoneInfo("Europe/Berlin"),
    "bis": UTC,  # The dated BIS republication feed defines its day in UTC.
}
_LAST_LOCAL_DAY = timezone(timedelta(hours=-12))
_OUTCOMES = {
    "新增": "new",
    "补收": "late",
    "修订": "revised",
    "补全": "revised",
    "留档": "duplicate",
    "基线": "baseline",
}
_CORRECTION = re.compile(
    r"^(?:correction\b|corrigendum\b|更正公告|更正[：:])", re.IGNORECASE
)


def source_role(row):
    role = row.get("source_role")
    if role is not None and role not in _ROLES:
        return "commentary"
    if role in ("commentary", "reprint"):
        return role
    if row["source"] == "bis":
        return "commentary"
    if row.get("original_url") and not row.get("correction_of"):
        return "reprint"
    if role in EVIDENCE:
        return role
    if row.get("correction_of") or _CORRECTION.match(row.get("title", "")):
        return "correction"
    return "announcement"


def publication(row):
    """Report timestamp precision and the conservative availability bound."""
    value = row.get("published")
    stamp = datetime.fromisoformat(value) if value else None
    offset = stamp.tzinfo if stamp and stamp.utcoffset() is not None else None
    if offset is not None and row.get("publication_precision") != "date":
        return "timestamp", stamp
    zone = _SOURCE_ZONE.get(row["source"], offset or _LAST_LOCAL_DAY)
    day = stamp.date() if stamp else date.fromisoformat(row["day"])
    bound = datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone)
    return ("date" if stamp else "period"), bound


def exclusion(row, cutoff):
    for field in ("first_seen", "version_first_seen"):
        observed = row.get(field)
        if observed:
            seen = datetime.fromisoformat(observed)
            if seen.utcoffset() is None:
                raise ValueError(f"{field} timezone required")
            if seen > cutoff:
                return "not_yet_observed"
    precision, public = publication(row)
    if public <= cutoff:
        return None
    return "period_open" if precision == "period" else "publication_after_cutoff"


def valid_source_url(value):
    if (
        not isinstance(value, str)
        or not value
        or "\\" in value
        or any(char.isspace() or ord(char) < 32 for char in value)
    ):
        return False
    try:
        url = urlsplit(value)
        return bool(
            url.scheme == "https"
            and url.hostname
            and not url.username
            and not url.password
        )
    except ValueError:
        return False


def _url(value):
    url = urlsplit(value)
    return urlunsplit((url.scheme.lower(), url.netloc.lower(), url.path, url.query, ""))


def group(rows, prior_events):
    """Keep publisher records separate and link only explicitly matched events."""
    owners = {}
    prior_by_id = {event["id"]: event for event in prior_events}
    references = {_url(r["original_url"]) for r in rows if r.get("original_url")}
    claims = defaultdict(set)
    for row in rows:
        urls = row.get("urls") or []
        if urls and _url(urls[0]) in references:
            claims[_url(urls[0])].add(row["id"])
    for event in prior_events:
        for key in event["aliases"]:
            owners[key] = event["id"]

    aliases = {}
    for row in rows:
        keys = [f"record:{row['id']}"]
        if row.get("event_id"):
            keys.append(f"event:{row['event_id']}")
        if row.get("correction_of"):
            keys.append(f"record:{row['correction_of']}")
        if row.get("original_url"):
            url = _url(row["original_url"])
            keys.append(f"original:{url}")
            if len(claims[url]) == 1:
                keys.append(f"record:{next(iter(claims[url]))}")
        if row.get("urls") and source_role(row) in EVIDENCE:
            url = _url(row["urls"][0])
            if len(claims[url]) == 1 or f"original:{url}" in owners:
                keys.append(f"original:{url}")
        aliases[row["id"]] = keys

    parent = {}

    def root(key):
        while key in parent:
            key = parent[key]
        return key

    for record_id, keys in aliases.items():
        keys = keys + [owners[key] for key in keys if key in owners]
        base = root(record_id)
        for key in keys:
            other = root(key)
            if other != base:
                parent[other] = base

    grouped = defaultdict(list)
    for row in rows:
        grouped[root(row["id"])].append(row)

    for members in grouped.values():
        keys = sorted({key for row in members for key in aliases[row["id"]]})
        known_ids = dict.fromkeys(owners[key] for key in keys if key in owners)
        existing = [prior_by_id[key] for key in known_ids]
        primary = max(
            members,
            key=lambda row: (
                not row.get("warning"),
                source_role(row) in EVIDENCE,
                source_role(row) == "correction",
                not row["stale"],
            ),
        )
        old = next(
            (event for event in existing if event["primary_id"] == primary["id"]),
            existing[0] if existing else None,
        )
        ident = old["id"] if old else primary["id"]
        for event in existing:
            keys.extend(event["aliases"])
        yield ident, primary, members, sorted(set(keys)), old


def _record(row, cutoff):
    precision, _ = publication(row)
    return {
        "id": row["id"],
        "source": row["source"],
        "source_role": source_role(row),
        "subject": row.get("subject") or row.get("org"),
        "title": row["title"],
        "fact": row.get("fact"),
        "quote": row.get("quote"),
        "urls": row.get("urls", []),
        "original_url": row.get("original_url"),
        "correction_of": row.get("correction_of"),
        "observation_period": row.get("observation_period") or row["day"],
        "published": row.get("published") or None,
        "publication_precision": precision,
        "first_seen": row.get("first_seen") or cutoff,
        "version_first_seen": row.get("version_first_seen") or cutoff,
        "version": row.get("version"),
        "outcome": "missing_source" if row.get("stale") else _OUTCOMES[row["badge"]],
        "revisions": row.get("revisions", []),
        "values": row["values"],
        "warning": row.get("warning"),
        "stale": row.get("stale", False),
        "disagreement": row.get("disagreement"),
    }


def _snapshot(issue, groups, excluded):
    cutoff = issue["cutoff"]
    coverage = deepcopy(issue.get("sources", []))
    covered = {source["key"] for source in coverage}
    for key in sorted({r["source"] for r in issue["entries"]} - covered):
        coverage.append(
            {"key": key, "status": "未覆盖", "detail": "本期未提供覆盖记录"}
        )
    for source in coverage:
        source["reason"] = {
            "失败": "source_unavailable",
            "滞后": "source_stale",
            "部分": "partial_coverage",
            "未覆盖": "source_not_covered",
        }.get(source["status"])
    selected = set(issue.get("major", [])) | set(issue.get("signals", []))
    events = []
    for ident, primary, members, aliases, prior in groups:
        outcome = _OUTCOMES[primary["badge"]]
        if primary["stale"]:
            outcome = "missing_source"
        reason = None
        if primary["id"] not in selected:
            reason = (
                "source_not_current"
                if primary["stale"]
                else "unidentified"
                if primary.get("warning")
                else "clue_only"
                if source_role(primary) not in EVIDENCE
                else "previously_observed"
                if outcome == "duplicate"
                else "did_not_meet_selection"
            )
        evidence = source_role(primary) in EVIDENCE and not primary.get("warning")
        revision_chain = list(prior.get("revision_chain", [])) if prior else []
        if evidence and not primary["stale"]:
            version = primary["version"]
            prior_version = revision_chain[-1]["version"] if revision_chain else None
            if (
                not revision_chain
                or prior_version != version
                or revision_chain[-1]["record_id"] != primary["id"]
            ):
                revision_chain.append(
                    {
                        "record_id": primary["id"],
                        "version": version,
                        "prior_version": prior_version,
                        "first_seen": primary.get("version_first_seen", cutoff),
                    }
                )
        events.append(
            {
                "id": ident,
                "primary_id": primary["id"],
                "aliases": aliases,
                "first_seen": prior["first_seen"]
                if prior
                else primary.get("first_seen", cutoff),
                "outcome": outcome,
                "revision_chain": revision_chain,
                "selection_reason": reason,
                "records": [_record(row, cutoff) for row in members],
            }
        )
    return deepcopy(
        {
            "cutoff": cutoff,
            "coverage": coverage,
            "events": events,
            "excluded": [
                {"source": key, "reason": reason, "count": count}
                for (key, reason), count in sorted(excluded.items())
            ],
        }
    )


def _snapshots(issue):
    if not issue:
        return []
    if issue.get("ledger"):
        return issue["ledger"]["issues"]
    return [_snapshot(issue, group(issue.get("entries", []), []), Counter())]


def latest_events(issue):
    history = _snapshots(issue)
    return history[-1]["events"] if history else []


def freeze(issue, old, groups, excluded):
    history = _snapshots(old)
    return {
        "schema_version": 1,
        "issues": [*history, _snapshot(issue, groups, excluded)],
    }


def replay(issue: dict, cutoff: datetime) -> dict | None:
    """Return the edition's frozen source snapshot in effect at cutoff."""
    if cutoff.utcoffset() is None:
        raise ValueError("timezone required")
    return next(
        (
            deepcopy(snapshot)
            for snapshot in reversed(_snapshots(issue))
            if datetime.fromisoformat(snapshot["cutoff"]) <= cutoff
        ),
        None,
    )
