"""Published edition selection without access to live archives or network."""

import json

import pytest

from macropulse.daily import archive
from web.daily_reader import EditionMissing, read_issue

OLD = "2026-01-02-080000-abcdef"
NEW = "2026-01-03-080000-123abc"


def snapshot(folder):
    return {p.name: p.read_bytes() for p in folder.iterdir()}


def publish(folder, key, *prior, entries=()):
    stamp = key[:10] + " 08:00"
    issue = {
        "edition": key,
        "stamp": stamp,
        "made": stamp,
        "cutoff": key[:10] + "T08:00:00+08:00",
        "status": "fixture",
        "baseline": False,
        "lead": "档案 " + key,
        "major": [],
        "signals": [],
        "links": [],
        "sources": [],
        "tracking": [],
        "new_count": 0,
        "revised_count": 0,
        "entries": list(entries),
        "history": [{"file": k + ".html", "label": k[:10]} for k in (key, *prior)],
    }
    archive.publish(folder, issue, "fixture")


def test_only_indexed_issues_can_be_read_or_downloaded(tmp_path):
    with pytest.raises(EditionMissing):
        read_issue(tmp_path, "")
    publish(tmp_path, OLD)
    assert read_issue(tmp_path, "")["edition"] == OLD
    policy = {
        "metric": "policy",
        "source": "ecb",
        "values": {"rate": 2.5},
        "urls": ["https://example.org/data", "invalid"],
    }
    publish(tmp_path, NEW, OLD, entries=[policy])
    before = snapshot(tmp_path)
    historical = read_issue(tmp_path, OLD, download=True)
    assert "档案 " + OLD in historical and NEW not in historical
    current = read_issue(tmp_path, "")
    assert current["edition"] == NEW
    assert current["entries"][0]["metrics"] == [["存款便利利率", "2.5%"]]
    assert current["entries"][0]["urls"] == ["https://example.org/data"]
    old = read_issue(tmp_path, OLD)
    assert old["edition"] == OLD and old["latest"] == NEW
    assert len(old["history"]) == 2
    assert old["entries"] == []
    for invalid in ["../" + OLD, "last-check", "2026-01-04-080000-aaaaaa"]:
        with pytest.raises(EditionMissing):
            read_issue(tmp_path, invalid, True)
    assert snapshot(tmp_path) == before


def test_failed_refresh_preserves_last_issue(tmp_path):
    publish(tmp_path, OLD)
    publish(tmp_path, NEW, OLD)
    check = tmp_path / "last-check.json"
    check.write_text(json.dumps({"ok": False, "time": "2026-01-04T08:00:00+08:00"}))
    before = snapshot(tmp_path)
    current = read_issue(tmp_path, "")
    assert current["failed"] and current["edition"] == NEW
    assert not read_issue(tmp_path, OLD)["failed"]
    assert snapshot(tmp_path) == before
