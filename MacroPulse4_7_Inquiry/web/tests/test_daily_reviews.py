"""Synthetic publications. No production directory, source requests or date assumptions."""

import pytest

from macropulse.daily import archive
from web.daily_reader import read_issue


def stamp(n):
    return f"2026-12-{n:02}"


def row(n, tail=7, change=0, source="nyfed"):
    return {
        "id": source + ":" + stamp(n),
        "day": stamp(n),
        "region": "美国",
        "source": source,
        "metric": "sofr" if source == "nyfed" else "policy",
        "urls": [f"https://{source}.example.org"],
        "stale": False,
        "badge": "新增",
        "published": "",
        "values": {"tail": tail, "change": change, "threshold": 9},
        "secret": "unrelated",
    }


def issue(n=18, after=(), state="待验证", policy=9, first=18):
    sources = [{"key": k, "status": "正常"} for k in ("nyfed", "fed")]
    rows = [row(policy, source="fed"), row(16), row(17), *after]
    link = {
        "id": "us-funding",
        "as_of": stamp(first),
        "through": stamp(n),
        "test": {"day": stamp(17), "limit": 9},
        "origin": [r["id"] for r in rows[:3]],
        "evidence": [r["id"] for r in rows],
        "state": state,
        "update": "review",
        "secret": "unrelated",
    }
    return {
        "cutoff": stamp(n) + "T12:00:00+08:00",
        "edition": stamp(n) + "-120000-abcdef",
        "entries": rows,
        "links": [link],
        "sources": sources,
        "tracking": [],
        "major": [],
        "signals": [],
        "status": "ok",
        "baseline": n == 18,
        "lead": "lead",
        "stamp": stamp(n),
        "made": stamp(n),
        "rule_version": 1,
        "new_count": 0,
        "revised_count": 0,
    }


def publish(folder, *issues):
    history = []
    for d in issues:
        history.insert(0, {"file": d["edition"] + ".html", "label": d["stamp"]})
        archive.publish(folder, {**d, "history": history}, "stub")
    return read_issue(folder, "")


@pytest.mark.parametrize(
    ("points", "state"),
    [
        ([(9, 3), (7, -4), (9, 6)], "支持"),
        ([(13, -2), (10, 2), (5, 0)], "削弱"),
        ([(10, -3), (10, 2), (9, 0)], "证据混合"),
    ],
)
def test_frozen_call_through_selected_cutoff(tmp_path, points, state):
    first = issue()
    three = [row(n, *v) for n, v in zip((18, 21, 22), points, strict=True)]
    last = issue(22, three, state)
    # New daily screen thresholds must never replace the original follow-up test.
    last["entries"][-1]["values"]["threshold"] = 50
    current = publish(tmp_path, first, issue(20, three[:1]), last)
    (track,) = current["timelines"]
    assert track["edition"] == first["edition"] and track["test"]["limit"] == 9
    assert [r["state"] for r in track["reviews"]] == ["待验证", "待验证", state]
    assert [r["day"] for r in track["reviews"][-1]["days"]] == [
        stamp(n) for n in (18, 21, 22)
    ]
    old = read_issue(tmp_path, first["edition"])
    assert len(old["timelines"][0]["reviews"]) == 1
    assert old["timelines"][0]["reviews"][0]["days"] == []
    assert "unrelated" not in str(old)


def test_duplicates_weekend_and_repost_do_not_add_days(tmp_path):
    repeated = [row(18), row(19), row(20)]
    later = issue(21, repeated)
    later["entries"].append({**row(18), "id": "repost"})
    later["links"][0]["update"] = "Repeated rendering"
    result = publish(tmp_path, issue(), issue(20, repeated), later)
    reviews = result["timelines"][0]["reviews"]
    assert len(reviews) == 2
    assert len(reviews[-1]["days"]) == 1
    assert reviews[-1]["state"] == "待验证"


@pytest.mark.parametrize(
    ("fault", "state", "gap"),
    [
        ("source", "资料不足", "source"),
        ("revision", "待复核", "revision"),
        ("altered", "待复核", "rule"),
        ("mismatch", "待复核", "conflict"),
        ("revised_day", "待复核", "revision"),
    ],
)
def test_disputed_scores_keep_original_and_published_explanation(
    tmp_path, fault, state, gap
):
    last = issue(22, [row(18), row(21), row(22)], "支持")
    if fault == "source":
        last["sources"][0]["status"] = "滞后"
    if fault == "revision":
        last["entries"][0]["badge"] = "修订"
    if fault == "altered":
        last["links"][0]["test"]["limit"] = 11
    if fault == "mismatch":
        last["entries"][-1]["values"]["tail"] = 10
    if fault == "revised_day":
        last["entries"][-1]["badge"] = "修订"
    d = publish(tmp_path, issue(), last)
    (track,) = d["timelines"]
    review = track["reviews"][-1]
    assert (review["state"], review["gap"]) == (state, gap)
    if gap == "revision":
        assert "修订" in review["update"]
    assert review["archivedState"] == "支持"
    assert track["state"] == "待验证"
    assert track["test"]["limit"] == 9


def test_new_origin_does_not_steal_old_question(tmp_path):
    new = issue(22, policy=11, first=22)
    d = publish(tmp_path, issue(), new)
    assert len(d["timelines"]) == 2
    assert all(len(t["editions"]) == 1 for t in d["timelines"])


@pytest.mark.parametrize(
    ("status", "position", "revised", "expected"),
    [
        ("滞后", 0, False, ("资料不足", "source")),
        ("滞后", 1, False, ("资料不足", "source")),
        ("正常", 0, False, ("支持", None)),
        ("滞后", 0, True, ("待复核", "revision")),
    ],
)
def test_duplicate_source_cannot_restore_a_score(
    tmp_path, status, position, revised, expected
):
    last = issue(22, [row(18), row(21), row(22)], "支持")
    last["sources"].insert(position, {"key": "nyfed", "status": status})
    last["links"][0]["revised"] = revised
    review = publish(tmp_path, issue(), last)["timelines"][0]["reviews"][-1]
    assert (review["state"], review.get("gap")) == expected
    assert review["archivedState"] == "支持"
    assert review["archivedUpdate"] == "review"


def test_expiry_and_missing_card(tmp_path):
    later = issue(26)
    later["links"] = []
    d = publish(tmp_path, issue(), later)
    assert d["timelines"][0]["reviews"][-1]["state"] == "已过期"


@pytest.mark.parametrize(
    "field", ["cutoff", "rule_version", "through", "origin", "test", "as_of"]
)
def test_legacy_fields_are_not_guessed(tmp_path, field):
    first = issue()
    del (first if field in first else first["links"][0])[field]
    d = publish(tmp_path, first, issue(20, [row(18)]))
    assert not d["timelines"]
    assert read_issue(tmp_path, first["edition"])["links"][0]["id"] == "us-funding"
