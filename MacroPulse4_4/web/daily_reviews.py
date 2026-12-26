"""Replay immutable Daily cards up to the selected cutoff. No collector or clock."""

import hashlib
import json
from datetime import date, datetime, timedelta
from math import isfinite

from macropulse.daily import archive, ledger
from macropulse.daily.china import SH
from macropulse.daily.hypothesis import jobs_verdict

CARD = [
    "id",
    "title",
    "state",
    "relation",
    "hypothesis",
    "alternative",
    "support",
    "weaken",
    "next",
    "update",
]
TEST = {
    "us-funding": {"day", "limit"},
    "us-jobs": {"day"},
    "eu-wages": {"day", "year", "coverage"},
    "cn-prices": {"share", "previous", "total", "mom", "month", "next"},
    "usd-yields": {"day", "rule", "two", "two5", "moves", "quotes", "yield", "dollar"},
}
NESTED = {
    "rule": {"breadth", "median", "bp"},
    "moves": {
        "up",
        "down",
        "total",
        "median",
        "EUR",
        "JPY",
        "GBP",
        "AUD",
        "NZD",
        "CHF",
        "CAD",
        "SEK",
        "NOK",
    },
    "quotes": {"EUR", "USD", "JPY", "GBP", "AUD", "NZD", "CHF", "CAD", "SEK", "NOK"},
}
SCORES = {"支持", "削弱", "证据混合"}


def number(v):
    return type(v) in (int, float) and isfinite(v)


def day(value):
    try:
        dt = date.fromisoformat(value)
        return dt if dt.isoformat() == value else None
    except (ValueError, TypeError):
        return None


def cutoff(issue):
    try:
        dt = datetime.fromisoformat(issue["cutoff"])
        return dt.astimezone(SH) if dt.tzinfo else None
    except (KeyError, ValueError, TypeError, OverflowError):
        return None


def valid_test(key, test):
    if not isinstance(test, dict) or set(test) != TEST.get(key):
        return False
    for field, v in test.items():
        if field in NESTED:
            if (
                not isinstance(v, dict)
                or set(v) != NESTED[field]
                or not all(map(number, v.values()))
            ):
                return False
        elif field in ("day", "next"):
            if not day(v):
                return False
        elif field == "month":
            if not isinstance(v, str) or not day(v + "-01"):
                return False
        elif not number(v):
            return False
    return key != "us-funding" or test["limit"] >= 0


def ids(items):
    return (
        isinstance(items, list)
        and all(isinstance(k, str) and k for k in items)
        and len(set(items)) == len(items)
    )


def card_view(card, dt):
    """Even a legacy card with no reliable matching keys remains readable."""
    result = {k: card.get(k, "") if isinstance(card.get(k), str) else "" for k in CARD}
    result["evidence"] = card["evidence"] if ids(card.get("evidence")) else []
    start, end = day(card.get("as_of")), day(card.get("through"))
    if (
        dt
        and start
        and end
        and start <= end <= dt.date()
        and card.get("origin")
        and ids(card["origin"])
        and result["evidence"]
        and valid_test(result["id"], card.get("test"))
        and type(card.get("revised", False)) is bool
    ):
        result.update({k: card[k] for k in ("origin", "test", "as_of", "through")})
        result["revised"] = card.get("revised", False)
    return result


def indexed(entries, dt):
    rows = {}
    seen = set()
    for r in entries:
        key = r.get("id")
        if not isinstance(key, str):
            continue
        if key in seen:
            # An identical repost adds no day. Conflicting copies cannot be scored.
            if rows.get(key) != r:
                rows.pop(key, None)
            continue
        seen.add(key)
        try:
            if (
                day(r.get("day"))
                and day(r["day"]) <= dt.date()
                and ledger.source_role(r) in ledger.EVIDENCE
                # Legacy period-only checks use the frozen issue as the proof
                # of inclusion. They do not claim an intraday publication.
                and (
                    not any(
                        r.get(k)
                        for k in ("published", "first_seen", "version_first_seen")
                    )
                    or ledger.exclusion(r, dt) is None
                )
                and r.get("urls")
                and str(r["urls"][0]).startswith("https://")
                and type(r.get("stale")) is bool
                and not r.get("warning")
            ):
                rows[key] = r
        except (KeyError, ValueError, TypeError, IndexError):
            continue
    return rows


def funding_check(track, rows, through):
    """Check an archived judgment against the original rule. Never promote a pending one."""
    anchor = day(track["test"]["day"])
    limit = track["test"]["limit"]
    days = []
    for key in sorted(rows):
        r = rows[key]
        dt = day(r["day"])
        if (
            r["source"] != "nyfed"
            or r["metric"] != "sofr"
            or r.get("region") != "美国"
            or key != "nyfed:" + r["day"]
            or dt.weekday() >= 5
            or r["stale"]
            or not anchor < dt <= min(through, anchor + timedelta(days=8))
        ):
            continue
        v = r.get("values", {})
        if not all(number(v.get(k)) for k in ("tail", "change")):
            return days, "资料不足"
        days.append(
            {"id": key, "day": r["day"], "tail": v["tail"], "change": v["change"]}
        )
        if len(days) == 3:
            break
    if len(days) < 3:
        return days, "已过期" if (through - anchor).days > 8 else "待验证"
    quiet = all(r["tail"] <= limit for r in days)
    wide = sum(r["tail"] > limit and abs(r["change"]) <= 2 for r in days)
    return days, "支持" if quiet else "削弱" if wide >= 2 else "证据混合"


def version(r):
    return [r.get("version"), r.get("values")]


def _sources_available(rows, used, sources):
    # A successful duplicate must not mask a failed source in the same edition.
    normal = {s["key"] for s in sources}
    normal.difference_update(s["key"] for s in sources if s.get("status") != "正常")
    return all(
        key in rows and not rows[key]["stale"] and rows[key]["source"] in normal
        for key in used
    )


def _review_state(track, card, issue, rows, original, *, days, expected, used):
    """Preserve revision and rule warnings even when later evidence is missing."""
    latest = track["reviews"][-1] if track["reviews"] else None
    origin = track["origin"]
    if (
        (card and card["revised"])
        or (latest and latest.get("gap") == "revision")
        or (
            latest
            and any(
                k in rows
                and (rows[k].get("badge") == "修订" or version(rows[k]) != original[k])
                for k in origin
            )
        )
        or any(rows[d["id"]].get("badge") == "修订" for d in days)
    ):
        return "待复核", "revision"
    if card and (
        card["test"] != track["test"] or issue["rule_version"] != track["rule_version"]
    ):
        return "待复核", "rule"
    state = card["state"] if card else "资料不足"
    if state == "已过期" or expected == "已过期":
        return "已过期", "expired"
    if not _sources_available(rows, used, issue["sources"]):
        return "资料不足", "source"
    if not card or expected == "资料不足":
        return "资料不足", "evidence"
    evidence = card["evidence"]
    if state in SCORES and (
        not set(evidence).difference(origin)
        or (
            expected
            and (expected != state or any(d["id"] not in evidence for d in days))
        )
    ):
        return "待复核", "conflict"
    return state, None


def review(track, card, issue, rows, dt, original):
    key, origin = track["id"], track["origin"]
    through = card["through"] if card else dt.date().isoformat()
    evidence = card["evidence"] if card else []
    update = card["update"] if card else ""
    latest = track["reviews"][-1] if track["reviews"] else None
    days, expected = [], None
    if key == "us-funding":
        days, expected = funding_check(track, rows, day(through))
    if key == "us-jobs" and card and card["state"] == "支持":
        followups = [
            rows[k]
            for k in evidence
            if k in rows and k not in origin and rows[k].get("metric") == "jobs"
        ]
        if not followups or jobs_verdict(followups[0]["values"])[0] != "support":
            expected = "资料不足"
    used = list(dict.fromkeys([*origin, *evidence, *(d["id"] for d in days)]))
    state, gap = _review_state(
        track, card, issue, rows, original, days=days, expected=expected, used=used
    )
    fingerprint = hashlib.sha256(
        json.dumps(
            [
                track["edition"],
                key,
                state,
                gap,
                [(k, version(rows.get(k, {}))) for k in sorted(used)],
            ],
            sort_keys=True,
            allow_nan=False,
        ).encode()
    ).hexdigest()
    if latest and fingerprint == latest["fingerprint"]:
        return
    explanation = update if not gap else ""
    if gap == "revision":
        explanation = "依据有修订，保留原判断与原线，等待复核。"
    track["reviews"].append(
        dict(
            edition=issue["edition"],
            through=through,
            cutoff=issue["cutoff"],
            state=state,
            update=explanation,
            days=days,
            evidence=evidence,
            archivedState=card["state"] if card else "",
            archivedUpdate=update,
            fingerprint=fingerprint,
            **({"gap": gap} if gap else {}),
        )
    )


def timelines(folder, selected):
    end = cutoff(selected)
    if not end or type(selected.get("rule_version")) is not int:
        return []
    tracks, originals = {}, {}
    # Only follow the chosen edition's own commit chain, oldest first.
    files = [
        item["file"][:-5]
        for item in selected["history"]
        if item["file"].endswith(".html")
    ]
    if not files or files[0] != selected["edition"] or len(set(files)) != len(files):
        return []
    previous = None
    for key in reversed(files):
        try:
            issue = (
                selected if key == selected["edition"] else archive.read(folder, key)
            )
            dt = cutoff(issue)
            if (
                not dt
                or dt > end
                or (previous and dt < previous)
                or issue["edition"] != key
            ):
                continue
            previous = dt
            if type(issue.get("rule_version")) is not int:
                continue
            rows = indexed(issue["entries"], dt)
            cards = [card_view(c, dt) for c in issue["links"]]
            for c in cards:
                if (
                    "test" not in c
                    or c["through"] != dt.date().isoformat()
                    or sum(x["id"] == c["id"] for x in cards) != 1
                ):
                    continue
                identity = c["id"], c["as_of"], tuple(c["origin"])
                if identity not in tracks:
                    if (
                        issue["rule_version"] != 1
                        or c["as_of"] != c["through"]
                        or not set(c["origin"]) <= rows.keys()
                        or c["state"] != "待验证"
                        or c["revised"]
                        or not set(c["origin"]) <= set(c["evidence"])
                    ):
                        continue
                    if c["id"] == "us-funding":
                        anchor = "nyfed:" + c["test"]["day"]
                        if (
                            anchor not in c["origin"]
                            or rows[anchor]["metric"] != "sofr"
                            or rows[anchor]["values"].get("threshold")
                            != c["test"]["limit"]
                        ):
                            continue
                    tracks[identity] = dict(
                        c,
                        edition=key,
                        editions=[],
                        reviews=[],
                        rule_version=issue["rule_version"],
                    )
                    originals[identity] = {k: version(rows[k]) for k in c["origin"]}
                track = tracks[identity]
                track["editions"].append(key)
                review(track, c, issue, rows, dt, originals[identity])
            for identity, track in tracks.items():
                if (
                    key not in track["editions"]
                    and track["reviews"]
                    and track["reviews"][-1]["state"] in {"待验证", "资料不足"}
                    and all(x["id"] != track["id"] for x in cards)
                ):
                    review(track, None, issue, rows, dt, originals[identity])
        except (
            KeyError,
            ValueError,
            OSError,
            TypeError,
            AttributeError,
            OverflowError,
        ):
            # A broken prior file must not prevent reading the selected archive.
            continue
    return sorted(
        (t for t in tracks.values() if t["reviews"]),
        key=lambda t: (
            t["reviews"][-1]["edition"] == selected["edition"]
            and len(t["reviews"]) > 1,
            t["reviews"][-1]["state"] != "待验证",
        ),
        reverse=True,
    )
