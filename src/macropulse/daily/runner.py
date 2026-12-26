"""Single-pass acquisition, recoverable publication and Shanghai schedule guard."""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from . import archive
from .china import SH

MAX_RECOVERIES = 3


def due(now: datetime, previous: dict) -> bool:
    """One current edition after 08:00. Never simulate missed historical issues."""
    if now.utcoffset() is None:
        raise ValueError("timezone required")
    here = now.astimezone(SH)
    slot = here.replace(hour=8, minute=0, second=0, microsecond=0)
    if here < slot:
        if not previous:
            return False
        # Don't collect yesterday's data as today's release before the morning run.
        slot -= timedelta(days=1)
    return not previous or datetime.fromisoformat(previous["cutoff"]) < slot


def _recovery(directory, start, old):
    """The hourly launch agent can repair today's gaps without republishing ties."""
    if not old:
        return set(), 0
    cutoff = datetime.fromisoformat(old["cutoff"]).astimezone(SH)
    gaps = {s["key"] for s in old["sources"] if s["status"] in ("失败", "部分")}
    if not gaps or start.hour < 8 or start.date() != cutoff.date():
        return set(), 0
    last, count = cutoff, 0
    path = directory / "last-check.json"
    if path.exists():
        try:
            attempt = json.loads(path.read_text(encoding="utf8"))
            when = datetime.fromisoformat(attempt["time"]).astimezone(SH)
            attempts = int(attempt.get("recovery_count", 0))
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            # Do not start extra requests if we cannot verify the retry budget.
            return set(), 0
        if when >= cutoff:
            last, count = when, attempts
    # A second login or a manual clock check in the same hour must not refetch.
    if start < last or start.hour <= last.hour or not 0 <= count < MAX_RECOVERIES:
        return set(), 0
    return gaps, count + 1


def _improved(old, info):
    before = {s["key"]: s["status"] for s in old["sources"]}
    after = {s["key"]: s["status"] for s in info}
    return (
        before.keys() <= after.keys()
        and any(after[k] == "正常" and v in ("失败", "部分") for k, v in before.items())
        and all(v == "失败" or after[k] in (v, "正常") for k, v in before.items())
    )


def refresh(
    directory: Path, *, scheduled=False, clock=lambda: datetime.now(SH), collector=None
):
    with archive.exclusive(directory):
        old = archive.latest(directory)
        start = clock().astimezone(SH)
        gaps, recovery_count = set(), 0
        if scheduled and not due(start, old):
            gaps, recovery_count = _recovery(directory, start, old)
            if not gaps:
                return "current"
        if old and start < datetime.fromisoformat(old["cutoff"]):
            raise ValueError("time reversed")
        # Everything below this point is skipped for a routine clock check.
        from . import edition, intake, page

        if collector is not None:
            info, rows = collector(start)
        elif gaps:
            info, rows = intake.collect(start, recover=gaps)
        else:
            info, rows = intake.collect(start)
        end = clock().astimezone(SH)
        if end < start:
            raise ValueError("time reversed")
        ok = any(s["status"] in ("正常", "部分") for s in info) and bool(rows)
        if gaps:
            ok = ok and _improved(old, info)
        attempt = {
            "ok": ok,
            "time": end.isoformat(),
            "sources": info,
            "recovery_count": recovery_count,
        }
        archive.atomic(
            directory / "last-check.json", json.dumps(attempt, ensure_ascii=False)
        )
        if not ok:
            if gaps:
                # A probe may only have checked the missing feeds. Leave the
                # complete prior source table and index intact.
                return "unavailable"
            if old:
                # Keep the immutable edition, including its original timestamp.
                notice = f"{end:%Y-%m-%d %H:%M} 更新失败，以下保留上次成功版本"
                display = dict(
                    old, status=notice, sources=info, lead=notice + "。" + old["lead"]
                )
                archive.publish(
                    directory, old, page.render(display, old["history"]), failed=True
                )
            return "unavailable"
        mode = "手动检查"
        if gaps:
            mode = "来源补核"
        elif scheduled:
            mode = "晨刊" if start.hour == 8 and start.minute < 10 else "延迟补收"
        issue = edition.build(rows, info, old, end, mode)
        key = end.strftime("%Y-%m-%d-%H%M%S-") + secrets.token_hex(3)
        history = [
            {"label": issue["stamp"], "file": key + ".html"},
            *old.get("history", []),
        ]
        issue.update(edition=key, history=history, started=start.isoformat())
        archive.publish(directory, issue, page.render(issue, history))
        return "published"


def check_status(folder):
    issue = archive.latest(folder)
    if not issue:
        return {"status": "empty"}
    state = folder / "last-check.json"
    attempt = json.loads(state.read_text(encoding="utf8")) if state.exists() else {}
    return {
        "latest": issue["stamp"],
        "mode": issue["status"],
        "records": len(issue["entries"]),
        "questions": [h["id"] for h in issue["links"]],
        "sources": {i["key"]: i["status"] for i in issue["sources"]},
        "coverage_complete": bool(issue["sources"])
        and all(s["status"] == "正常" for s in issue["sources"]),
        "recovery_count": attempt.get("recovery_count", 0),
        "last_check_ok": attempt.get("ok"),
        "last_check": attempt.get("time"),
    }
