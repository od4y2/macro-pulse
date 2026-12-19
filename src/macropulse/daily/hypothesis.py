"""Offline forward tests. No scheduled or published issue is changed here."""

from __future__ import annotations

import json
from calendar import monthrange
from copy import deepcopy
from datetime import date, datetime, timedelta
from hashlib import sha256
from math import isfinite

from .ledger import EVIDENCE, replay


def _digest(value):
    return sha256(
        json.dumps(value, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def _valid(value):
    return type(value) in (int, float) and isfinite(value)


def ex_temp(values):
    """Subtract comparable levels first. A difference in growth rates is invalid."""
    if not all(
        _valid(values.get(k)) for k in ("total", "temp", "total_base", "temp_base")
    ):
        return None
    if not (
        0 <= values["temp"] < values["total"]
        and 0 <= values["temp_base"] < values["total_base"]
    ):
        return None
    return 100 * (
        (values["total"] - values["temp"])
        / (values["total_base"] - values["temp_base"])
        - 1
    )


def jobs_verdict(values):
    if not all(_valid(values.get(k)) for k in ("total3", "temp3")):
        return "missing", "缺少同一期的三个月变动"
    if min(values["temp3"], values["total3"]) >= 0:
        return "weaken", "临时用工止跌，总量未下降"
    other = ex_temp(values)
    if other is None:
        return "missing", "缺少可比的剔除临时用工后序列，不能判定扩散"
    if max(values["temp3"], values["total3"], other) < 0:
        return "support", "临时用工和其余非农就业同时下降"
    if values["temp3"] < 0 <= other:
        return "weaken", "其余非农就业未降，符合局部调整"
    return "mixed", "分项和总量方向不一"


def records(snapshot):
    """One representative per original event, with no inferred release timestamps."""
    for event in snapshot["events"]:
        for row in event["records"]:
            if row["id"] == event["primary_id"] and row["source_role"] in EVIDENCE:
                yield event, row


def nominate(snapshot):
    # A research question is allowed before there is enough history for ranking.
    jobs = []
    for event, r in records(snapshot):
        v = r["values"]
        if (
            r["source"] == "bls"
            and not r["stale"]
            and not r["warning"]
            and r["version"]
            and r["urls"]
            and all(_valid(v.get(k)) for k in ("temp3", "total3"))
        ):
            jobs.append((event, r))
    if not jobs:
        return None
    event, row = max(jobs, key=lambda item: item[1]["observation_period"])
    v = row["values"]
    if not v["temp3"] < 0 < v["total3"] or event["outcome"] == "duplicate":
        return None
    end = date.fromisoformat(row["observation_period"])
    start = end + timedelta(days=1)
    if start.day != 1:
        return None
    target = start.replace(day=monthrange(start.year, start.month)[1])
    claim = {
        "rule": "ex-temp-v1",
        "proposed": snapshot["cutoff"],
        "event": event["id"],
        "origin": row["id"],
        "period": end.isoformat(),
        "version": row["version"],
        "values": deepcopy(v),
        "direction": "down",
        "target": target.isoformat(),
        "through": (target + timedelta(days=35)).isoformat(),
        "mechanism": "需求转弱时，企业可能先减少临时岗位，再减少其他岗位。",
        "alternative": "临时岗位转为正式岗位，或初值经修订后背离消失。",
        "counterexample": "剔除临时用工后，其余岗位未下降。",
        "support": "下一统计月同口径三个月变动均为负，包含剔除临时工后的非农就业。",
        "weaken": "临时工与总量均未下降，或仅临时工下降而其他岗位未降。",
        "missing": "首次可比发布缺项则保留缺证，禁止以后月补位。修订另审。",
    }
    return {**claim, "id": _digest(claim)}


def review(claim, issue, cutoff: datetime):
    """Replay earliest qualifying disclosure, then check revisions separately."""
    if (
        claim["id"] != _digest({k: v for k, v in claim.items() if k != "id"})
        or claim["rule"] != "ex-temp-v1"
    ):
        raise ValueError("freeze changed conditions as a new claim")
    start = datetime.fromisoformat(claim["proposed"])
    if cutoff <= start:
        raise ValueError("review must follow nomination")
    origin = replay(issue, start)
    if not origin or nominate(origin) != claim:
        raise ValueError("missing original evidence")
    first = None
    considered = set()
    changed = False
    failed = False
    for point in issue["ledger"]["issues"]:
        at = datetime.fromisoformat(point["cutoff"])
        if not start < at <= cutoff:
            continue
        failed = any(
            x["key"] == "bls" and x["status"] == "失败" for x in point["coverage"]
        )
        for event, r in records(point):
            if r["source"] != "bls" or r["stale"] or r["warning"]:
                continue
            if event["id"] == claim["event"] and r["version"] != claim["version"]:
                changed = True
            if r["observation_period"] != claim["target"]:
                continue
            if first:
                if event["id"] != first["event"] or r["version"] != first["version"]:
                    changed = True
                continue
            if (
                at.date().isoformat() > claim["through"]
                or datetime.fromisoformat(r["first_seen"]) <= start
            ):
                continue
            if (
                r["publication_precision"] == "timestamp"
                and datetime.fromisoformat(r["published"]) <= start
            ):
                continue
            if event["id"] in considered:
                continue
            considered.add(event["id"])
            if r["outcome"] in {"late", "revised", "duplicate"}:
                changed |= r["outcome"] == "revised"
                continue
            state, reason = jobs_verdict(r["values"])
            first = {
                "event": event["id"],
                "id": r["id"],
                "state": state,
                "reason": reason,
                "version": r["version"],
                "available": r["version_first_seen"],
                "comparison": "timestamp"
                if r["publication_precision"] == "timestamp"
                else "period",
                "other_change": ex_temp(r["values"]),
            }
    state = (
        "revision"
        if changed
        else first["state"]
        if first
        else "failed"
        if failed
        else "missing"
        if cutoff.date().isoformat() > claim["through"]
        else "pending"
    )
    return {
        "claim": claim["id"],
        "as_of": cutoff.isoformat(),
        "state": state,
        "first": first,
        "recheck": "修订可能消除原背离，保留首次判定，另行核对。" if changed else None,
    }
