"""Read-only policy context for a single frozen Daily edition.

Market windows describe co-occurrence. Only the edition's own links are
published hypotheses. No wall clock, new observations or retrospective scores.
"""

from collections import Counter
from datetime import date, datetime
from math import isfinite
from statistics import median

from . import ledger
from .china import SH
from .cross import CURRENCIES, SUPPLEMENT
from .policy_topics import market_title, topics
from .sources import LOCAL_ZONE, SOURCES

BANKS = {key: SOURCES[key] for key in LOCAL_ZONE}
POLICIES = {
    **dict.fromkeys(BANKS, "policy"),
    "ndrc": "fuel_policy",
    "usdebt": "debt_plan",
}


def _day(value):
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _visible(row, cutoff):
    try:
        return (
            date.fromisoformat(row["day"]) <= cutoff.date()
            and ledger.source_role(row) in ledger.EVIDENCE
            and not ledger.exclusion(row, cutoff)
        )
    except (ValueError, KeyError, TypeError, OverflowError):
        return False


def _role(row, start, end):
    # Compare calendar dates only. The daily quotes have no intraday timestamps.
    stamp = datetime.fromisoformat(row["published"])
    if stamp.tzinfo and row.get("publication_precision") != "date":
        stamp = stamp.astimezone(LOCAL_ZONE[row["source"]])
    day = max(date.fromisoformat(row["day"]), stamp.date())
    if day > end or (end - day).days > 21:
        return None
    if day in (start, end):
        return "边界日"
    effective = _day(row.get("effective"))
    if effective and effective > end:
        return "公告后尚未生效"
    return "背景" if day < start else "窗口内公告"


def _window(fx, ust, decisions, links):
    start, end = _day(fx.get("start")), _day(fx["day"])
    if (
        not start
        or fx["start"] != ust.get("start")
        or fx["urls"][0] == ust["urls"][0]
        or not 5 <= (end - start).days <= 12
    ):
        return None
    moves = {k: fx.get("values", {}).get(k) for k in CURRENCIES}
    bp = ust.get("values", {}).get("two5")
    if not all(_number(n) for n in [*moves.values(), bp]):
        return None
    if min(moves.values()) <= -100:
        return None
    extra = fx.get("fx_supplement")
    supplement = None
    if isinstance(extra, dict):
        supplement = {
            k: extra[k] if _number(extra.get(k)) else None for k in SUPPLEMENT
        }
    roles = {}
    seen = set()
    for row in decisions:
        if row["source"] in seen:
            continue
        role = _role(row, start, end)
        if role:
            roles[row["id"]] = role
            seen.add(row["source"])
    # The common USD denominator cancels. Keep the original nine-currency
    # benchmark and this bilateral comparison separate.
    eur_per_gbp = None
    if {"boe", "ecb"} <= seen:
        eur_per_gbp = 100 * ((100 + moves["EUR"]) / (100 + moves["GBP"]) - 1)
    up = sum(n > 0 for n in moves.values())
    down = sum(n < 0 for n in moves.values())
    return {
        "title": market_title(up, down, bp),
        "start": fx["start"],
        "end": fx["day"],
        "fx": fx["id"],
        "ust": ust["id"],
        "roles": roles,
        "bp": bp,
        "supplement": supplement,
        "eur_per_gbp": eur_per_gbp,
        "median": median(moves.values()),
        "up": up,
        "down": down,
        "peers": {
            key: median(n for k, n in moves.items() if k != key)
            for key in ("EUR", "JPY", "GBP")
        },
        "ideas": [k for k, ids in links.items() if {fx["id"], ust["id"]} <= ids],
    }


def policy_watch(issue):
    try:
        cutoff = datetime.fromisoformat(issue["cutoff"])
        if cutoff.utcoffset() is None:
            return None
        cutoff = cutoff.astimezone(SH)
    except (KeyError, TypeError, ValueError, OverflowError):
        return None

    # A correction and the superseded document may both be in the archive.
    # Respect the primary version selected by this edition, never a newer one.
    primary = None
    if issue.get("ledger"):
        snapshot = ledger.replay(issue, cutoff)
        if not snapshot or snapshot["cutoff"] != issue["cutoff"]:
            return None
        primary = {
            r["id"]: r["version"]
            for event in snapshot["events"]
            for r in event["records"]
            if r["id"] == event["primary_id"]
        }
    coverage = {s["key"]: s["status"] for s in issue["sources"]}
    counts = Counter(r.get("id") for r in issue["entries"])
    uncovered = [k for k in POLICIES if coverage.get(k, "未覆盖") == "未覆盖"]
    gaps = {k for k in POLICIES if k not in uncovered and coverage[k] != "正常"}
    rows, markets = [], {}
    valid = set()
    for row in issue["entries"]:
        key, source = row.get("id"), row.get("source")
        if not key or not _visible(row, cutoff):
            continue
        if primary is not None and key not in primary:
            continue
        verified = (
            coverage.get(source) == "正常"
            and (primary is None or primary[key] == row.get("version"))
            and not row.get("stale")
            and not row.get("warning")
            and not row.get("provisional")
            and not row.get("disagreement")
            and isinstance(row.get("version"), str)
            and row["version"].strip()
            and bool(row.get("urls"))
            and ledger.valid_source_url(row["urls"][0])
            and (row.get("metric") not in POLICIES.values() or row.get("published"))
            and counts[key] == 1
        )
        if verified:
            valid.add(key)
        if (
            source in POLICIES
            and row.get("metric") == POLICIES[source]
            and row.get("kind") == "major"
        ):
            if not verified and source not in uncovered and not row.get("stale"):
                gaps.add(source)
            if counts[key] == 1:
                rows.append(row)
        elif source in ("fx", "ust") and row.get("metric") == source and verified:
            pair = markets.setdefault(row["day"], {})
            pair[source] = row if source not in pair else None

    idea_counts = Counter(c.get("id") for c in issue["links"])
    links = {
        c["id"]: set(c["evidence"])
        for c in issue["links"]
        if c.get("id")
        and idea_counts[c["id"]] == 1
        and c.get("evidence")
        and valid.issuperset(c["evidence"])
    }
    rows.sort(key=lambda row: (row["day"], row["id"]), reverse=True)
    decisions, changes, upcoming = [], [], []
    for row in rows:
        key = row["id"]
        status = row.get("badge", "留档") if key in valid else "待核对"
        if status in ("新增", "修订") and not issue.get("baseline"):
            changes.append(key)
        effective = _day(row.get("effective"))
        if key in valid and effective and 0 < (effective - cutoff.date()).days <= 30:
            upcoming.append((effective, key))
        decisions.append(
            {
                "id": key,
                "status": status,
                "ideas": [k for k, ids in links.items() if key in ids],
            }
        )
    decisions.sort(key=lambda d: d["id"] not in changes)
    windows = []
    verified_rows = [row for row in rows if row["id"] in valid]
    banks = [row for row in verified_rows if row["source"] in BANKS]
    for _, pair in sorted(markets.items(), reverse=True):
        if not pair.get("fx") or not pair.get("ust"):
            continue
        window = _window(pair["fx"], pair["ust"], banks, links)
        if window and window["roles"]:
            windows.append(window)
    records = sorted(
        (r for r in issue["entries"] if r.get("id") in valid),
        key=lambda r: (r["day"], r["id"]),
        reverse=True,
    )
    return {
        "topics": topics(records, verified_rows, links, windows, changes),
        "decisions": decisions,
        "changes": changes,
        "upcoming": [key for _, key in sorted(upcoming)],
        "windows": windows,
        "gaps": sorted(gaps),
        "uncovered": uncovered,
    }
