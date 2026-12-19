from datetime import UTC, datetime

import pytest

from macropulse.daily import intake


def test_reject_untrusted_urls():
    for url in (
        "https://www.bis.org@invalid.test/rss",
        "http://www.bis.org",
        "https://www.stats.gov.cn.evil.invalid",
    ):
        with pytest.raises(ValueError):
            intake.fetch(url)


def test_source_failure_is_local(monkeypatch):
    def fixture(key, get, now):
        if key == "fed":
            raise OSError("redact me")
        return [{"id": key, "source": key, "kind": "library", "day": "2026-12-18"}]

    monkeypatch.setattr(intake.sources, "collect", fixture)
    monkeypatch.setattr(intake.cross, "collect", fixture)
    info, rows = intake.collect(
        datetime(2026, 12, 19, 6, tzinfo=UTC), lambda _: b"invalid html"
    )
    assert {s["key"] for s in info if s["status"] == "失败"} == {"fed", "nbs"}
    assert len(rows) == len(info) - 2 and "redact me" not in repr(info)
