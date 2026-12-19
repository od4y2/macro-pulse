import json
from datetime import UTC, datetime, timedelta

from macropulse.daily import archive, runner

NOW = datetime(2026, 12, 19, tzinfo=UTC)


def fake(now):
    return [
        {"key": "nbs", "name": "样本", "status": "正常", "detail": "测试", "count": 1}
    ], [
        {
            "id": "synthetic",
            "source": "nbs",
            "day": "2026-12-18",
            "region": "中国",
            "org": "合成",
            "published": "2026-12-18",
            "title": "测试",
            "fact": "演练",
            "kind": "library",
            "topic": "测试",
            "metric": "",
            "values": {},
            "urls": [],
            "trend": [],
            "next": "",
            "why": "",
            "caveat": "",
        }
    ]


def test_shanghai_guard_and_real_time_catchup(tmp_path):
    assert not runner.due(NOW - timedelta(seconds=1), {})
    assert runner.due(NOW, {})
    assert (
        runner.refresh(tmp_path, scheduled=True, clock=lambda: NOW, collector=fake)
        == "published"
    )
    first = archive.latest(tmp_path)
    path = tmp_path / first["history"][0]["file"]
    text = path.read_bytes()
    assert first["mode"] == "晨刊"
    assert not runner.due(NOW + timedelta(hours=23, minutes=59), first)
    assert (
        runner.refresh(
            tmp_path, scheduled=True, clock=lambda: NOW, collector=lambda _: 1 / 0
        )
        == "current"
    )
    late = NOW + timedelta(days=3, hours=5)
    assert (
        runner.refresh(tmp_path, scheduled=True, clock=lambda: late, collector=fake)
        == "published"
    )
    issue = archive.latest(tmp_path)
    assert len(issue["history"]) == 2 and issue["stamp"] == "2026-12-22 13:00"
    assert issue["mode"] == "延迟补收" and path.read_bytes() == text
    assert not issue["new_count"] and not issue["revised_count"]


def test_failure_keeps_latest_and_retry(tmp_path):
    runner.refresh(tmp_path, clock=lambda: NOW, collector=fake)
    old = archive.latest(tmp_path)
    later = NOW + timedelta(days=1)

    def outage(now):
        return [dict(fake(now)[0][0], status="失败", count=0)], []

    assert (
        runner.refresh(tmp_path, clock=lambda: later, collector=outage) == "unavailable"
    )
    assert archive.latest(tmp_path) == old and runner.due(later, old)
    assert "更新失败" in (tmp_path / "index.html").read_text()
    assert not json.loads((tmp_path / "last-check.json").read_text())["ok"]
    runner.refresh(tmp_path, clock=lambda: later, collector=fake)
    assert runner.check_status(tmp_path)["last_check_ok"]
