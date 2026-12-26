"""Turn verified records into an as-observed edition. No I/O, LLM or clock reads."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from copy import deepcopy
from datetime import date, datetime, timedelta

from . import cross, ledger
from .china import SH
from .links import connect


def _version(row):
    # The first observations in a rolling feed lose comparison history as
    # dates move forward. Never mislabel that change as a source revision.
    fields = dict(row["values"])
    if row["metric"] == "sofr":
        fields = {k: fields[k] for k in ("rate", "p99", "volume")}
    payload = [
        row["title"],
        row["published"],
        row.get("effective"),
        fields,
        row.get("provisional"),
    ]
    source_fields = {
        key: row[key]
        for key in ("quote", "subject", "observation_period", "disagreement")
        if key in row
    }
    if not row["metric"] or row.get("fact_is_source"):
        source_fields["fact"] = row.get("fact")
    if source_fields:
        payload.append(source_fields)
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def merge(incoming, old, info, cutoff, *, excluded=None):
    today = cutoff.date()
    seen = {s["key"]: s["status"] for s in info}
    previous = {r["id"]: r for r in old.get("entries", [])}
    records = {}
    for original in incoming:
        reason = ledger.exclusion(original, cutoff)
        if reason:
            if excluded is not None:
                excluded[original["source"], reason] += 1
            continue
        row = deepcopy(original)
        key = row["id"]
        before = previous.get(key)
        version = _version(row)
        if before and _version(before) == version:
            # Preserve archived identifiers when the version schema gains source fields.
            version = before["version"]
        prior = old.get("success", {}).get(row["source"])
        if before:
            if row.get("warning") and not before.get("warning") and before["values"]:
                if excluded is not None:
                    excluded[row["source"], "unidentified"] += 1
                continue
            badge = (
                "留档"
                if before["version"] == version
                else ("补全" if before.get("warning") else "修订")
            )
        elif not prior:
            badge = "基线"
        elif ledger.publication(row)[1] <= datetime.fromisoformat(prior):
            badge = "补收"
        else:
            badge = "新增"
        first = before["first"] if before else cutoff.strftime("%Y-%m-%d %H:%M")
        first_seen = (
            before.get("first_seen", old["cutoff"]) if before else cutoff.isoformat()
        )
        changed = before and before["version"] != version
        version_first_seen = (
            before.get("version_first_seen", old["cutoff"])
            if before and not changed
            else cutoff.isoformat()
        )
        revisions = list(before.get("revisions", [])) if before else []
        if changed:
            revisions.append(
                {
                    "version": version,
                    "prior_version": before["version"],
                    "first_seen": version_first_seen,
                }
            )
        row.update(
            first=first,
            first_seen=first_seen,
            version=version,
            version_first_seen=version_first_seen,
            revisions=revisions,
            badge=badge,
            stale=seen.get(row["source"]) not in ("正常", "部分"),
        )
        if revisions:
            row["prior_version"] = revisions[-1]["prior_version"]
        # Keep derived windows frozen unless the observed record itself changed.
        if (
            before
            and before["version"] == version
            and row["metric"] == "sofr"
            and "threshold" not in row["values"]
        ):
            row.update(
                {k: deepcopy(before[k]) for k in ("values", "trend", "why", "kind")}
            )
        records[key] = row
    for key, row in previous.items():
        age = (today - date.fromisoformat(row["day"])).days
        keep = {"jobs": 75, "policy": 125, "wages": 125}.get(row["metric"], 45)
        if key not in records and 0 <= age <= keep:
            archived = deepcopy(row)
            archived.setdefault("first_seen", old["cutoff"])
            archived.setdefault("version_first_seen", old["cutoff"])
            records[key] = dict(archived, badge="留档", stale=True)
    return sorted(
        records.values(),
        key=lambda r: (r["day"], r["published"], r["id"]),
        reverse=True,
    )


def _labor(rows):
    jobs = [r for r in rows if r["metric"] == "jobs"]
    if len(jobs) < 2 or jobs[0]["stale"] or jobs[0].get("warning"):
        return
    latest, prior = jobs[:2]
    current = date.fromisoformat(latest["day"])
    if (current.replace(day=1) - timedelta(days=1)).isoformat() != prior["day"]:
        return
    # Both the prior archived release and current vintage must show the split.
    if (
        latest["values"]["months"] >= 2
        and all(
            r["values"]["temp3"] * r["values"]["total3"] < 0 for r in (latest, prior)
        )
        and latest["values"]["temp3"] * prior["values"]["temp3"] > 0
    ):
        latest.update(
            kind="signal",
            why="连续两个月留存的就业报告中，临时用工和全部非农就业的三个月变动方向相反。",
        )
        latest["comparison"] = prior["id"]


def select(rows, kind, day, baseline):
    # A busy policy calendar never takes a slot reserved for a small signal.
    candidates = []
    metrics = set()
    for r in rows:
        metric = r["metric"]
        ident = (r["source"], metric)
        if metric and ident in metrics:
            continue
        if metric:
            metrics.add(ident)
        if r["kind"] != kind or r["stale"] or r.get("warning"):
            continue
        if (day - date.fromisoformat(r["day"])).days > {
            "sofr": 6,
            "breadth": 16,
            "jobs": 45,
            "wages": 35,
        }.get(metric, 18):
            continue
        if not baseline and r["badge"] == "留档":
            continue
        if (
            not baseline
            and metric in ("policy", "fuel_policy", "debt_plan")
            and r["badge"] not in ("新增", "修订")
        ):
            continue
        candidates.append(r)
    candidates.sort(key=lambda r: r["badge"] in ("修订", "新增"), reverse=True)
    diverse = []
    for r in candidates:
        if not any(x["region"] == r["region"] for x in diverse):
            diverse.append(r)
    return (diverse + [r for r in candidates if r not in diverse])[:3]


def _intro(picks, signals, new, revised, baseline, rows):
    if not baseline and not (picks or signals):
        if not (new or revised):
            return "已核对的来源没有新增或修订。旧线索仍按提出时的条件等待下一次验证。"
        current = next(
            (
                r
                for r in rows
                if r["badge"] in ("新增", "修订")
                and r["metric"]
                and not r["stale"]
                and not r.get("warning")
            ),
            None,
        )
        if current:
            return f"{current['org']} · {current['day']}　{current['fact']} 本期未触发新的重点观察条件。"
        return "资料库有更新。本期未发现达到筛选条件的重大变化或新线索。"
    parts = []
    for r in signals + picks:
        v = r["values"]
        if r["metric"] == "wages":
            delta = round(v["headline_next"] - v["headline_now"], 2)
            raw = round(v["raw_next"] - v["raw_now"], 2)
            headline = f"相差 {abs(delta):g} 个百分点" if delta else "持平"
            actual = f"相差 {abs(raw):g} 个百分点" if raw else "持平"
            text = f"欧央行跟踪的 {v['year_now']} 和 {v['year_next']} 年协议工资增速，平摊一次性支付后{headline}，按支付时点看则{actual}。"
        elif r["metric"] == "breadth":
            text = f"中国生产资料中，涨价品种占比从 {v['previous']:g}% 变为 {v['share']:g}%，本期仍有 {v['down']} 种降价。"
        else:
            text = r["fact"]
        parts.append(text)
        if len(parts) == 2:
            break
    return "".join(parts) or "已建立首期档案。当前没有满足入选标准的主题。"


def build(incoming, info, old, now: datetime, mode: str) -> dict:
    if now.utcoffset() is None:
        raise ValueError("timezone required")
    now = now.astimezone(SH)
    if old and datetime.fromisoformat(old["cutoff"]) > now:
        raise ValueError("cannot rewrite past observations")
    stamp = now.strftime("%Y-%m-%d %H:%M")
    excluded = Counter(
        {
            (source["key"], reason): count
            for source in info
            for reason, count in source.get("excluded", {}).items()
        }
    )
    rows = merge(incoming, old, info, now, excluded=excluded)
    groups = list(ledger.group(rows, ledger.latest_events(old)))
    evidence = []
    for _, primary, _, _, prior in groups:
        role = ledger.source_role(primary)
        if not primary.get("warning") and role in ledger.EVIDENCE:
            if (
                prior
                and prior["revision_chain"]
                and role == "correction"
                and prior["primary_id"] != primary["id"]
                and not primary["stale"]
            ):
                primary["badge"] = "修订"
            evidence.append(primary)
    _labor(evidence)
    first = not old
    major = select(evidence, "major", now.date(), first)
    signals = select(evidence, "signal", now.date(), first)
    memory = {
        c["id"]: c
        for c in old.get("questions", [])
        if (now.date() - date.fromisoformat(c["as_of"])).days <= 120
    }
    args = (evidence, list(memory.values()), now.date().isoformat())
    links = connect(*args) + cross.connect(*args)
    by_id = {r["id"]: r for r in rows}
    links.sort(
        key=lambda h: (
            h["id"] in memory and h["state"] != memory[h["id"]]["state"],
            any(by_id[i]["badge"] in ("新增", "修订") for i in h["evidence"]),
            max(by_id[i]["day"] for i in h["evidence"]),
        ),
        reverse=True,
    )
    active = {link["id"] for link in links}
    track = []
    for link in links:
        former = memory.get(link["id"])
        continuing = former and link["origin"] == former["origin"]
        if continuing and link["update"].startswith("首次提出"):
            link["update"] = "尚无新一期可比数据，保留首次提出的验证条件。"
        # Original observations remain reachable when later ones augment the test.
        if continuing:
            link["evidence"] = list(
                dict.fromkeys(
                    [i for i in link["origin"] if i in by_id] + link["evidence"]
                )
            )
        if not continuing or (former["state"], former["update"]) != (
            link["state"],
            link["update"],
        ):
            track.append(
                {
                    "title": link["title"],
                    "state": link["state"],
                    "detail": link["update"] if continuing else link["next"],
                }
            )
        memory[link["id"]] = link
    for key, link in memory.items():
        if key not in active and link["state"] == "待验证":
            track.append(
                {
                    "title": link["title"],
                    "state": "待复查",
                    "detail": "本期缺少可比的新证据。" + link["next"],
                }
            )
    for r in evidence:
        if r["badge"] == "修订" and not r["stale"]:
            track.append(
                {"title": r["title"], "state": "资料修订", "detail": r["fact"]}
            )
    new = sum(r["badge"] == "新增" for r in evidence)
    revised = sum(r["badge"] == "修订" for r in evidence)
    passed = {r["key"]: now.isoformat() for r in info if r["status"] == "正常"}
    success = {**old.get("success", {}), **passed}
    coverage = "已核对" if len(passed) == len(info) else "部分来源有缺口"
    issue = {
        "stamp": stamp,
        "made": stamp,
        "cutoff": now.isoformat(),
        "mode": mode,
        "status": f"{mode} · {coverage}",
        "baseline": first,
        "lead": _intro(major, signals, new, revised, first, evidence),
        "major": [r["id"] for r in major],
        "signals": [r["id"] for r in signals],
        "entries": rows,
        "links": links,
        "sources": info,
        "new_count": new,
        "revised_count": revised,
        "tracking": track,
        "questions": list(memory.values()),
        "success": success,
        "rule_version": 1,
    }
    issue["ledger"] = ledger.freeze(issue, old, groups, excluded)
    return issue
