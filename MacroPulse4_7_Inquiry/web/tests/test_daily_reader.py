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


def test_three_readings_and_missing_middle(tmp_path):
    third = "2026-01-04-080000-aaa111"
    def write(key, *prior, entries):
        publish(tmp_path, key, *prior, entries=entries)
        path = tmp_path / (key + ".json")
        data = json.loads(path.read_text())
        data["sources"] = [{"key": "ecb", "status": "正常"}]
        path.write_text(json.dumps(data))
    row = dict(id="a", source="ecb", metric="policy", values={"rate": 2}, urls=[], version="v1", badge="基线")
    changed = dict(row, version="v2", prior_version="v1", badge="修订", values={"rate": 2.5})
    write(OLD, entries=[row])
    write(NEW, OLD, entries=[changed])
    write(third, NEW, OLD, entries=[dict(changed, badge="留档"), dict(row, id="b", badge="新增")])
    report = read_issue(tmp_path, "")
    assert [r["changes"] for r in report["readings"]] == [[["ecb","b","v1",False]], [["ecb","a","v2",True]], []]
    assert read_issue(tmp_path, NEW)["before"]["a"][0][1] == "2%"
    assert len(read_issue(tmp_path, OLD)["readings"]) == 1
    (tmp_path / (NEW+".json")).unlink()
    assert read_issue(tmp_path, "")["readings"][1]["incomplete"]


@pytest.mark.parametrize("missing", ["values", "urls", "version"])
def test_broken_prior_record_does_not_suppress_current_revision(tmp_path, missing):
    previous = dict(id="a", source="ecb", metric="policy", values={"rate": 2},
                    urls=[], version="v1", badge="基线")
    changed = dict(previous, values={"rate": 2.5}, prior_version="v1", version="v2", badge="修订")
    del previous[missing]
    for key, prior, entry in [(OLD, (), previous), (NEW, (OLD,), changed)]:
        publish(tmp_path, key, *prior, entries=[entry])
        path = tmp_path / (key + ".json")
        volume = json.loads(path.read_text())
        volume["sources"] = [{"key": "ecb", "status": "正常", "count": 1}]
        path.write_text(json.dumps(volume))
    report = read_issue(tmp_path, "")
    assert report["entries"][0]["metrics"] == [["存款便利利率", "2.5%"]]
    assert report["before"] == {}
    assert report["readings"][0] == dict(edition=NEW, changes=[["ecb", "a", "v2", True]], incomplete=False)
    assert report["readings"][1]["incomplete"]


def test_daily_change_facts_are_bound_to_one_record_and_edition(tmp_path):
    row = dict(id="a", source="ecb", metric="policy", values={"rate": 2}, urls=[],
               version="v1", badge="新增", fact="Old 2%")
    corrected = dict(row, version="v2", values={"rate": 3}, fact="Revision 3%",
                     prior_version="v1", badge="修订")
    duplicate = dict(row, id="b", fact="Ambiguous")
    for key, prior, records in [(OLD, (), [row]), (NEW, (OLD,), [corrected, duplicate, duplicate])]:
        publish(tmp_path, key, *prior, entries=records)
        path = tmp_path / (key + ".json")
        volume = json.loads(path.read_text())
        volume["sources"] = [{"key": "ecb", "status": "正常", "count": len(records)}]
        path.write_text(json.dumps(volume))
    current, previous = read_issue(tmp_path, "")["readings"]
    assert current["incomplete"]
    assert current["changes"] == [["ecb", "a", "v2", True, "Revision 3%"]]
    assert previous["changes"] == [["ecb", "a", "v1", False, "Old 2%"]]
    assert read_issue(tmp_path, OLD)["readings"] == [previous]
