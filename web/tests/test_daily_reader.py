"""Published edition selection without access to live archives or network."""

import json

import pytest

from macropulse.daily import archive
from web.daily_reader import EditionMissing, read_issue

OLD = "2026-01-02-080000-abcdef"
NEW = "2026-01-03-080000-123abc"


def publish(folder, key, history):
    stamp = key[:10] + " 08:00"
    issue = {
        "edition": key,
        "stamp": stamp,
        "made": stamp,
        "cutoff": key[:10] + "T08:00:00+08:00",
        "status": "fixture",
        "baseline": False,
        "lead": key,
        "major": [],
        "signals": [],
        "links": [],
        "sources": [],
        "tracking": [],
        "new_count": 0,
        "revised_count": 0,
        "entries": [
            {
                "metric": "policy",
                "source": "ecb",
                "values": {"rate": 2.5},
                "urls": ["https://example.org/data", "invalid"],
            }
        ],
        "history": [{"file": k + ".html", "label": k[:10]} for k in history],
    }
    archive.publish(folder, issue, "fixture")


def test_only_indexed_issues(tmp_path):
    with pytest.raises(EditionMissing):
        read_issue(tmp_path, "")
    publish(tmp_path, OLD, [OLD])
    assert read_issue(tmp_path, "")["edition"] == OLD
    publish(tmp_path, NEW, [NEW, OLD])
    assert read_issue(tmp_path, "")["edition"] == NEW
    old = read_issue(tmp_path, OLD)
    assert old["edition"] == OLD and old["latest"] == NEW
    assert len(old["history"]) == 2
    assert old["entries"][0]["metrics"] == [["存款便利利率", "2.5%"]]
    assert old["entries"][0]["urls"] == ["https://example.org/data"]
    for invalid in ["../" + OLD, "last-check", "2026-01-04-080000-aaaaaa"]:
        with pytest.raises(EditionMissing):
            read_issue(tmp_path, invalid, True)


def test_failed_refresh_preserves_last_issue(tmp_path):
    publish(tmp_path, OLD, [OLD])
    publish(tmp_path, NEW, [NEW, OLD])
    check = tmp_path / "last-check.json"
    check.write_text(json.dumps({"ok": False, "time": "2026-01-04T08:00:00+08:00"}))
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    current = read_issue(tmp_path, "")
    assert current["failed"] and current["edition"] == NEW
    assert not read_issue(tmp_path, OLD)["failed"]
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
