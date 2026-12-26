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


def _two_sources(now, gap="失败"):
    sources, rows = fake(now)
    sources.append(dict(sources[0], key="fed", status=gap, count=int(gap != "失败")))
    if gap != "失败":
        rows.append(dict(rows[0], source="fed", id="fed:example"))
    return sources, rows


def _tick(folder, hours, collector=None):
    return runner.refresh(
        folder,
        scheduled=True,
        clock=lambda: NOW + timedelta(hours=hours),
        collector=collector,
    )


def test_hourly_recovery_uses_real_cutoff_and_preserves_morning(tmp_path, monkeypatch):
    from macropulse.daily import intake

    probes = []

    def collect(now, *, recover):
        probes.append(recover)
        return _two_sources(now, "正常")

    monkeypatch.setattr(intake, "collect", collect)
    assert _tick(tmp_path, -1) == "current"
    assert _tick(tmp_path, 0, _two_sources) == "published"
    old = archive.latest(tmp_path)
    assert not runner.check_status(tmp_path)["coverage_complete"]
    assert _tick(tmp_path, 0.9) == "current"
    assert _tick(tmp_path, 1.5) == "published"
    issue = archive.latest(tmp_path)
    assert issue["mode"] == "来源补核" and issue["stamp"] == "2026-12-19 09:30"
    assert issue["history"][1:] == old["history"]
    assert archive.read(tmp_path, old["edition"]) == old
    assert runner.check_status(tmp_path)["coverage_complete"]
    assert _tick(tmp_path, 2) == "current"
    assert probes == [{"fed"}]
    assert _tick(tmp_path, 24, _two_sources) == "published"
    assert runner.check_status(tmp_path)["recovery_count"] == 0


def test_recovery_bounded_and_no_publication_on_regression(tmp_path):
    assert _tick(tmp_path, 0, lambda now: _two_sources(now, "部分")) == "published"
    index = (tmp_path / "index.html").read_bytes()

    def swapped(now):
        info, rows = _two_sources(now, "正常")
        info[0].update(status="失败", count=0)
        return info, rows[1:]

    def no_fetch(_):
        raise AssertionError("unexpected request")

    assert _tick(tmp_path, 1, swapped) == "unavailable"
    assert _tick(tmp_path, 1.5, no_fetch) == "current"
    assert _tick(tmp_path, 2, _two_sources) == "unavailable"
    assert _tick(tmp_path, 3, _two_sources) == "unavailable"
    assert _tick(tmp_path, 4, no_fetch) == "current"
    assert runner.check_status(tmp_path)["recovery_count"] == 3
    assert (tmp_path / "index.html").read_bytes() == index
    assert len(list(tmp_path.glob("20*.json"))) == 1
    assert _tick(tmp_path, 24, lambda now: _two_sources(now, "滞后")) == "published"
    assert _tick(tmp_path, 25, no_fetch) == "current"


def test_recovery_probe_only_then_all_sources_once(monkeypatch):
    from macropulse.daily import intake

    calls = []
    status = "失败"

    def one(key, get, cutoff):
        calls.append(key)
        return {"key": key, "status": status}, []

    monkeypatch.setattr(intake, "one", one)
    intake.collect(NOW, recover={"fed"})
    assert calls == ["fed"]
    calls.clear()
    status = "正常"
    info, _ = intake.collect(NOW, recover={"fed"})
    assert calls[0] == "fed" and sorted(calls) == sorted(intake.NAMES)
    assert [s["key"] for s in info] == list(intake.NAMES)


def test_recovery_error_diagnostics_do_not_log_request(monkeypatch):
    import httpx

    from macropulse.daily import intake

    def fail(*args):
        raise OSError("sensitive") from error

    monkeypatch.setattr(intake.sources, "collect", fail)
    req = httpx.Request("GET", "https://example.test/?sensitive")
    for error, detail in [
        (httpx.ReadTimeout("sensitive"), "来源请求超时"),
        (httpx.ConnectError("sensitive"), "无法连接来源"),
        (
            httpx.HTTPStatusError(
                "sensitive", request=req, response=httpx.Response(503)
            ),
            "来源返回 HTTP 503",
        ),
    ]:
        info, rows = intake.one("fed", None, NOW)
        assert not rows and info["status"] == "失败" and info["detail"] == detail
