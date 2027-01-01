"""Serve one published Daily edition. Never collect, generate, or write an issue."""

import json
import sys
from collections import Counter
from html import unescape
from os import environ
from pathlib import Path

from macropulse.daily import archive, page
from macropulse.daily.policy_watch import policy_watch

if __package__:
    from .daily_audit import audit_issue, employment_context
    from .daily_reviews import card_view, cutoff, timelines
else:
    from daily_audit import audit_issue, employment_context
    from daily_reviews import card_view, cutoff, timelines

PROJECT = Path(__file__).resolve().parents[1]


def reader_directory(project: Path) -> Path:
    override = environ.get("MACROPULSE_DAILY_DIRECTORY")
    return (
        Path(override).expanduser().resolve()
        if override
        else archive.reader_directory(project)
    )


DIRECTORY = reader_directory(PROJECT)


class EditionMissing(Exception):
    pass


def entry_view(entry: dict) -> dict:
    # Reuse the labels, units, number formatting and link rules of the offline issue.
    labels = page._METRICS.get(entry["metric"], {})
    metrics = []
    for key, value in entry["values"].items():
        if key not in labels or not page._num(value):
            continue
        label, unit = labels[key]
        if (entry["source"], entry["metric"], key) == ("ecb", "policy", "rate"):
            label = "存款便利利率"
        metrics.append([label, page._quantity(value, unit)])
    urls = [
        unescape(safe)
        for url in dict.fromkeys(entry["urls"])
        if (safe := page._https(url))
    ]
    keys = [
        "id",
        "source",
        "org",
        "region",
        "topic",
        "day",
        "title",
        "fact",
        "why",
        "caveat",
        "next",
        "metric",
        "first",
        "badge",
        "stale",
        "warning",
        "provisional",
        "published",
        "start",
        "period",
        "effective",
        "version",
        "prior_version",
    ]
    return {
        **{k: entry[k] for k in keys if k in entry and type(entry[k]) in (str, bool)},
        "values": {
            k: v for k, v in entry["values"].items() if k in labels and page._num(v)
        },
        "trend": [v for v in entry.get("trend", []) if page._num(v)],
        "urls": urls,
        "metrics": metrics,
    }


def project(rows, keys):
    return [
        {k: r[k] for k in keys.split() if k in r and type(r[k]) in (int, str)}
        for r in rows
    ]


def reading_history(folder: Path, issue: dict):
    """Bounded public event/version index. Never read beyond this edition."""
    keys = [h["file"][:-5] for h in issue["history"] if h["file"].endswith(".html")]
    keys = list(dict.fromkeys([issue["edition"]] + [k for k in keys if k < issue["edition"]]))
    rows, previous = [], {}
    for i, key in enumerate(keys[:31]):
        try:
            volume = issue if not i else archive.read(folder, key)
            if volume["edition"] != key:
                raise ValueError("mismatched archive")
            sources = volume["sources"]
            failed = {s["key"] for s in sources if s["status"] != "正常"}
            ok = {s["key"] for s in sources} - failed
            changes, verified = [], set()
            incomplete = bool(failed or not ok)
            ids = Counter(r.get("id") for r in volume["entries"])
            for r in volume["entries"]:
                if r.get("stale"):
                    continue
                if (
                    r.get("source") not in ok or r.get("warning")
                    or not isinstance(r.get("values"), dict)
                    or not all(isinstance(r.get(k), str) and r[k] for k in ("id", "version"))
                    or ids[r["id"]] != 1
                ):
                    incomplete = True
                    continue
                verified.add(r["source"])
                if r.get("badge") in ("新增", "修订"):
                    # Preserve the public fact from the edition that reported this
                    # version. A later correction must not relabel an earlier event.
                    change = [r["source"], r["id"], r["version"], r["badge"] == "修订"]
                    label = r.get("fact") or r.get("title")
                    if isinstance(label, str) and label:
                        change.append(label)
                    changes.append(change)
                if i == 1:
                    previous[r["source"], r["id"], r["metric"]] = r
            rows.append(dict(edition=key, changes=changes, incomplete=incomplete or verified != ok))
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            rows.append(dict(edition=key, changes=[], incomplete=True))
            if i == 1:
                previous.clear()
    before = {}
    for row in issue["entries"]:
        old = previous.get((row.get("source"), row.get("id"), row.get("metric")))
        if old and row.get("prior_version") == old["version"] and row.get("badge") == "修订":
            # Damage in an optional prior issue must not hide the current publication.
            try:
                before[row["id"]] = entry_view(old)["metrics"]
            except (KeyError, TypeError, ValueError, AttributeError):
                rows[1]["incomplete"] = True
    return dict(readings=rows, before=before)


def read_issue(folder: Path, requested: str, download: bool = False) -> dict | str:
    current = archive.latest(folder)
    if not current:
        raise EditionMissing()
    key = requested or current["edition"]
    if not archive.NAME.fullmatch(key) or not any(
        item["file"] == key + ".html" for item in current["history"]
    ):
        raise EditionMissing()
    latest = key == current["edition"]
    try:
        issue = current if latest else archive.read(folder, key)
    except FileNotFoundError:
        raise EditionMissing() from None
    if issue["edition"] != key:
        raise ValueError("Edition mismatch")
    show_policy = environ.get("MACROPULSE_DAILY_POLICY", "1") == "1"
    if download:
        # An attachment only, without links to sibling files on the server.
        return page.render(issue, [], include_policy=show_policy)
    failed = False
    check_file = folder / "last-check.json"
    if latest and check_file.is_file():
        try:
            check = json.loads(check_file.read_text(encoding="utf8"))
            failed = not check["ok"] and check["time"] >= issue["cutoff"]
        except (ValueError, TypeError, KeyError, OSError):
            failed = True
    fields = (
        "edition",
        "stamp",
        "made",
        "status",
        "baseline",
        "lead",
        "major",
        "signals",
        "new_count",
        "revised_count",
    )
    dt = cutoff(issue)
    return {
        **{k: issue[k] for k in fields},
        "entries": [
            entry_view(entry)
            | (
                {"annual_context": context}
                if (context := employment_context(issue, entry))
                else {}
            )
            for entry in issue["entries"]
        ],
        "cutoff": issue["cutoff"] if dt else None,
        "rule_version": issue.get("rule_version")
        if type(issue.get("rule_version")) is int
        else None,
        "links": [card_view(c, dt) for c in issue["links"]],
        "sources": project(issue["sources"], "key name status count detail"),
        "tracking": project(issue["tracking"], "title state detail"),
        "timelines": timelines(folder, issue),
        "policy": policy_watch(issue) if show_policy else None,
        "audit": audit_issue(folder, issue)
        if environ.get("MACROPULSE_DAILY_EDITORIAL", "1") == "1"
        else None,
        "history": project(current["history"], "file label"),
        **reading_history(folder, issue),
        "latest": current["edition"],
        "failed": failed,
    }


if __name__ == "__main__":
    try:
        data = read_issue(DIRECTORY, sys.argv[1], sys.argv[2] == "download")
        print(
            data
            if isinstance(data, str)
            else json.dumps(data, ensure_ascii=False, allow_nan=False)
        )
    except EditionMissing:
        raise SystemExit(4) from None
    except (OSError, KeyError, ValueError, TypeError):
        raise SystemExit(1) from None
