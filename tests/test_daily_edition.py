from datetime import UTC, datetime, timedelta

from macropulse.daily.edition import build

clock = datetime(2026, 11, 10, 0, tzinfo=UTC)
sources = [{"key": "test", "status": "正常"}]


def sample(i, public="2026-11-09", kind="major"):
    return {
        "id": i,
        "source": "test",
        "day": public[:10],
        "published": public,
        "kind": kind,
        "metric": "",
        "values": {"value": 1},
        "title": "合成",
        "region": "测试",
        "org": "测试机构",
        "fact": "合成样例",
        "urls": ["https://example.org"],
    }


def test_rare_event_survives_crowding_and_no_repetition():
    items = [sample(str(i)) for i in range(5)] + [
        sample("tiny", kind="signal"),
        sample("future", "2026-11-10T09:00+08:00"),
    ]
    first = build(items, sources, {}, clock, "测试")
    assert (
        len(first["major"]) == 3
        and first["signals"] == ["tiny"]
        and first["new_count"] == 0
    )
    assert "future" not in [r["id"] for r in first["entries"]]
    new = build(items, sources, first, clock + timedelta(hours=1), "测试")
    assert new["new_count"] == 1 and new["major"] == ["future"] and not new["signals"]
    again = build(items, sources, new, clock + timedelta(hours=2), "测试")
    assert not again["new_count"] and not again["revised_count"] and not again["major"]


def test_late_arrival_correction_and_unavailable():
    item = sample("item")
    old = build([item], sources, {}, clock, "测试")
    today = build(
        [dict(item, values={"value": 2}), sample("late", "2026-11-04")],
        sources,
        old,
        clock + timedelta(days=1),
        "测试",
    )
    assert today["new_count"] == 0 and today["revised_count"] == 1
    assert [r["badge"] for r in today["entries"]] == ["修订", "补收"]
    assert old["entries"][0]["values"]["value"] == 1
    missed = build(
        [],
        [{"key": "test", "status": "失败"}],
        today,
        clock + timedelta(days=2),
        "测试",
    )
    assert missed["success"] == today["success"] and all(
        r["stale"] for r in missed["entries"]
    )


def test_prior_release_and_revised_history_both_required_for_labor():
    def labor(day, months):
        return dict(
            sample(day, day, "library"),
            metric="jobs",
            published="",
            values={"temp3": -0.1, "total3": 0.2, "months": months},
        )

    before = build([labor("2026-10-31", 1)], sources, {}, clock, "样本")
    next_month = clock + timedelta(days=30)
    episode = build([labor("2026-11-30", 2)], sources, before, next_month, "样本")
    assert episode["signals"] == ["2026-11-30"]
    assert not build([labor("2026-11-30", 1)], sources, before, next_month, "样本")[
        "signals"
    ]
    assert not build([labor("2026-11-30", 2)], sources, {}, next_month, "样本")[
        "signals"
    ]
    assert not build([], sources, before, next_month, "样本")["signals"]
