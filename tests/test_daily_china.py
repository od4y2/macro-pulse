"""Artificial counts keep tests independent from network and revisions."""

from datetime import UTC, datetime

import pytest

from macropulse.daily import archive, china


def _prices(month, period, published, up, down, last="丁"):
    rows = "".join(
        f"<tr><td>{name}</td><td>吨</td><td>5</td><td>0.1</td><td>0.0</td></tr>"
        for name in ["甲", "乙", "丙", last]
    )
    return (
        f'<meta name="ArticleTitle" content="2026年{month}月{period}旬{china.PRICES}"><meta name="PubDate" content="2026/12/{published} 09:30">'
        f"4种重要生产资料市场价格的监测显示，本旬与上旬相比，{up}种产品价格上涨，{down}种下降，1种持平。"
        f"<table>{rows}</table>"
    ).encode()


def test_periods_cutoff_and_comparability():
    first = _prices(11, "下", "04", 1, 2)
    last = _prices(12, "上", "14", 2, 1)
    pair = [("now", last), ("previous", first)]
    day = datetime(2026, 12, 14, 1, 30, tzinfo=UTC)
    row = china.breadth(pair, day)
    assert row["values"]["delta"] == 25 and row["trend"] == [25, 50]
    assert row["kind"] == "signal" and row["period"] == "2026-12-10"
    assert row["published"] == "2026-12-14T09:30:00+08:00"
    with pytest.raises(ValueError):
        china.breadth(pair, day.replace(minute=29))
    for old in (
        _prices(11, "中", "04", 1, 2),
        _prices(11, "下", "04", 1, 2, "戊"),
        _prices(11, "下", "04", 1, 1),
    ):
        with pytest.raises(ValueError):
            china.breadth([pair[0], ("old", old)], day)


def test_archive_switch_and_outage(tmp_path):
    base = {"edition": "2026-12-19-080000-abc123", "value": 9}
    with archive.exclusive(tmp_path):
        with pytest.raises(BlockingIOError), archive.exclusive(tmp_path):
            pytest.fail("overlapping writer")
        archive.publish(tmp_path, base, "ok")
    with pytest.raises(FileExistsError):
        archive.publish(tmp_path, base, "changed")
    archive.publish(tmp_path, base, "outage", failed=True)
    assert archive.latest(tmp_path) == base
    assert (tmp_path / (base["edition"] + ".html")).read_text() == "ok"
    assert "outage" in (tmp_path / "index.html").read_text()


def test_fuel_reads_the_applied_change_and_the_next_no_change_separately():
    files = {china.FUEL_INDEX: b""}
    for day, change, body in [
        (
            "10",
            "调整",
            "自12月10日24时起，国内汽、柴油（标准品）价格每吨分别应上调440元、420元，调控后实际上调345元、335元。",
        ),
        ("20", "不作调整", "本次汽、柴油价格不作调整。"),
    ]:
        title = "国内成品油价格" + change
        path = f"202612/t202612{day}_1.html"
        files[china.FUEL_INDEX] += (
            f'<li><a href="./{path}">{title}</a><span>2026/12/{day}</span></li>'.encode()
        )
        files[china.FUEL_INDEX + path] = (
            f'<meta name="PubDate" content="2026-12-{day} 09:00:00"><meta name="ArticleTitle" content="{title}"><div>{body}</div>'.encode()
        )
    latest, prior = china.fuel_decisions(
        files.__getitem__, datetime(2026, 12, 21, tzinfo=UTC)
    )
    assert latest["values"] == {"gasoline": 0, "diesel": 0}
    assert prior["values"] == {"gasoline": 345, "diesel": 335}
    assert prior["effective"] == "2026-12-11"
