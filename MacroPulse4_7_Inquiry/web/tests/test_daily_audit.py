"""Independent fixtures for the read-only Daily audit."""

from copy import deepcopy
from datetime import datetime

from macropulse.daily import archive
from web.daily_audit import _arms, audit_issue, briefing_context, employment_context
from web.daily_reader import reader_directory

BASE = "2026-12-18-080000-aaaaaa"
REPEAT = "2026-12-19-080000-bbbbbb"
NEXT = "2026-12-20-080000-cccccc"


def job(version="jobs-v1"):
    return {
        "id": "bls:jobs:2026-11",
        "source": "bls",
        "org": "BLS",
        "region": "美国",
        "metric": "jobs",
        "title": "Monthly jobs",
        "fact": "Monthly jobs and temporary help",
        "day": "2026-11-30",
        "period": "2026-11",
        "published": "",
        "first": "2026-12-18 08:00",
        "version": version,
        "stale": False,
        "badge": "基线",
        "values": {"temp3": -0.5, "total3": 0.6},
        "urls": ["https://example.org/jobs"],
    }


def issue(key, prior, version="jobs-v1"):
    return {
        "edition": key,
        "cutoff": key[:10] + "T08:00:00+08:00",
        "rule_version": 1,
        "entries": [job(version)],
        "major": [],
        "signals": [],
        "links": [],
        "history": [{"file": k + ".html"} for k in [key, *prior]],
    }


def test_archived_cutoff_replay_reserves_only_independent_dates(tmp_path):
    old = issue(BASE, [])
    repeat = issue(REPEAT, [BASE])
    revised = issue(NEXT, [REPEAT, BASE], "jobs-v2")
    revised["entries"][0]["badge"] = "修订"
    for edition in (old, repeat, revised):
        archive.publish(tmp_path, edition, "<p>Fixture</p>")
    original = {file.name: file.read_bytes() for file in tmp_path.iterdir()}
    archived = deepcopy(revised)
    audit = audit_issue(tmp_path, revised)
    assert revised == archived
    assert [day["status"] for day in audit["history"]] == [
        "independent",
        "repeated_evidence",
        "independent",
    ]
    assert audit["independent_days"] == 2
    assert audit["holdout_edition"] == NEXT
    assert audit["rows"][0]["selection"] == "unselected"
    assert audit["rows"][0]["archived_reason"] is None
    assert audit["rows"][0]["version_first_seen"] is None
    assert audit["rows"][0]["exclusions"] == ["publication_unknown"]
    assert audit["comparison"]["comparable_count"] == 0
    assert audit_issue(tmp_path, old)["holdout_edition"] is None
    assert {file.name: file.read_bytes() for file in tmp_path.iterdir()} == original


def test_equal_arm_budget_and_event_deduplication():
    rows = [
        {
            "id": key,
            "event": event,
            "source": "fixture",
            "published": f"2026-12-{day}T08:00:00+08:00",
            "exclusions": reasons,
        }
        for key, event, day, reasons in [
            ("future", "future", 22, ["after_cutoff"]),
            ("correction", "event-1", 19, []),
            ("original", "event-1", 17, []),
            ("relevant", "event-2", 18, []),
            ("unselected", "event-3", 16, []),
        ]
    ]
    compare = _arms(
        {"major": ["original", "correction", "relevant"], "signals": ["future"]},
        rows,
        {"daily": ["relevant", "correction", "future"]},
    )
    assert compare["comparable_count"] == 2
    assert compare["arms"] == {
        "recent": ["correction", "relevant"],
        "published_rule": ["original", "relevant"],
        "quantitative": ["relevant", "correction"],
    }
    assert compare["review_omission"] == "unselected"


def test_briefing_and_reader_use_the_same_monthly_origin(tmp_path):
    original = issue(BASE, [])
    archive.publish(tmp_path, original, "<p>Fixture</p>")
    context = employment_context(original, original["entries"][0])
    assert context == {
        "edition": BASE,
        "record": "bls:jobs:2026-11",
        "version": "jobs-v1",
        "period": "2026-11",
        "country": "USA",
        "annual_end": 2025,
    }
    stamp = datetime.fromisoformat(original["cutoff"])
    assert briefing_context(tmp_path, "USA", stamp) == context
    assert briefing_context(tmp_path, "CHN", stamp) is None
    assert briefing_context(tmp_path, "USA", stamp.replace(hour=7)) is None
    original["entries"][0]["version_first_seen"] = "2026-12-19T08:00:00+08:00"
    assert employment_context(original, original["entries"][0]) is None


def test_reader_respects_explicit_directory_and_keeps_frozen_default(
    tmp_path, monkeypatch
):
    project = tmp_path / "candidate"
    copy = project / "logs" / "daily"
    original = tmp_path / "macro-pulse-daily" / "logs" / "daily"
    copy.mkdir(parents=True)
    original.mkdir(parents=True)
    monkeypatch.delenv("MACROPULSE_DAILY_DIRECTORY", raising=False)
    assert reader_directory(project) == copy
    monkeypatch.setenv("MACROPULSE_DAILY_DIRECTORY", str(original))
    assert reader_directory(project) == original
    assert copy.is_dir()
