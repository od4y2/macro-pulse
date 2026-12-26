"""Synthetic editions replay the baseline, repeat, outage and recovery sequence."""

from copy import deepcopy

from macropulse.daily import ledger
from macropulse.daily.cross import CURRENCIES
from macropulse.daily.policy_watch import policy_watch


def record(source, day, **fields):
    date = f"2026-12-{day:02}"
    metric = source if source in ("fx", "ust") else "policy"
    return {
        "id": f"{source}:{day}",
        "source": source,
        "day": date,
        "metric": metric,
        "kind": "major",
        "badge": "留档",
        "version": "v1",
        "title": source,
        "stale": False,
        "published": date + "T12:00:00+00:00",
        "values": {},
        "urls": ["https://example.org/" + source],
        **fields,
    }


def sample():
    return {
        "cutoff": "2026-12-21T08:00:00+08:00",
        "sources": [
            {"key": k, "status": "正常"} for k in ("fed", "ecb", "boj", "fx", "ust")
        ],
        "entries": [
            record("fed", 9),
            record("ecb", 17, effective="2026-12-23"),
            record("boj", 18),
            record(
                "fx",
                18,
                start="2026-12-11",
                values={**dict.fromkeys(CURRENCIES, 1), "JPY": -1},
            ),
            record("ust", 18, start="2026-12-11", values={"two5": 7}),
        ],
        "links": [{"id": "usd-yields", "evidence": ["fx:18", "ust:18"]}],
    }


def test_four_issues_preserve_decisions_without_turning_recovery_into_news():
    issue = sample()
    for badge, status in [
        ("基线", "正常"),
        ("留档", "正常"),
        ("留档", "失败"),
        ("留档", "正常"),
    ]:
        issue["sources"][0]["status"] = status
        for row in issue["entries"]:
            row["badge"] = badge
        before = deepcopy(issue)
        view = policy_watch(issue)
        assert issue == before
        assert len(view["decisions"]) == 3
        assert view["changes"] == []
        assert view["upcoming"] == ["ecb:17"]
        assert ("fed:9" in view["windows"][0]["roles"]) == (status == "正常")
        assert view["gaps"] == (["fed"] if status == "失败" else [])


def test_only_matching_windows_link_to_decisions_known_by_the_endpoint():
    issue = sample()
    issue["entries"].extend(
        [
            record("boj", 20, badge="新增"),
            record("ecb", 19, source_role="reprint"),
            record("fed", 19, kind="library"),
            record("fed", 22),
            record("fx", 16, start="2026-12-09", values=dict.fromkeys(CURRENCIES, 0)),
            record("ust", 16, start="2026-12-09", values={"two5": -3}),
        ]
    )
    view = policy_watch(issue)
    assert view["changes"] == ["boj:20"]
    assert {d["id"] for d in view["decisions"]} == {
        "fed:9",
        "ecb:17",
        "boj:18",
        "boj:20",
    }
    current, earlier = view["windows"]
    assert current["roles"] == {
        "fed:9": "背景",
        "ecb:17": "公告后尚未生效",
        "boj:18": "边界日",
    }
    assert current["median"] == 1 and current["up"] == 8
    assert "升值" in current["title"] and "上行" in current["title"]
    assert "持平" in earlier["title"] and "下行" in earlier["title"]
    assert current["peers"]["JPY"] == 1
    assert current["ideas"] == ["usd-yields"]
    assert earlier["roles"] == {"fed:9": "边界日"} and not earlier["ideas"]


def test_ambiguous_versions_gaps_and_mismatched_dates_do_not_form_links():
    for patch in (
        {"stale": True},
        {"start": "2026-12-10"},
        {"version": ""},
        {"values": {"two5": None}},
        {"warning": "gap"},
        {"urls": ["https://"]},
        {"urls": ["https://example.org/fx"]},
    ):
        issue = sample()
        issue["entries"][-1].update(patch)
        assert not policy_watch(issue)["windows"], patch
    issue = sample()
    issue["entries"].append(dict(issue["entries"][0], version="v2"))
    issue["entries"][1]["version_first_seen"] = "2026-12-22T12:00:00Z"
    assert [d["id"] for d in policy_watch(issue)["decisions"]] == ["boj:18"]


def test_ledger_correction_replaces_original_but_cannot_precede_local_publication():
    issue = sample()
    correction = record(
        "boj",
        17,
        badge="修订",
        correction_of="boj:18",
        published="2026-12-18T18:00:00Z",
    )
    issue["entries"].append(correction)
    issue["ledger"] = ledger.freeze(issue, None, ledger.group(issue["entries"], []), {})
    view = policy_watch(issue)
    assert view["changes"] == ["boj:17"]
    assert "boj:18" not in {d["id"] for d in view["decisions"]}
    assert "boj:17" not in view["windows"][0]["roles"]


def test_euros_per_pound_uses_both_returns_and_both_verified_announcements():
    issue = sample()
    issue["sources"].append({"key": "boe", "status": "正常"})
    issue["entries"].append(record("boe", 17))
    issue["entries"][3]["values"].update(EUR=2, GBP=-1)
    pair = policy_watch(issue)["windows"][0]["eur_per_gbp"]
    assert round((1 + pair / 100) * 0.99, 8) == 1.02
    issue["sources"][1]["status"] = "失败"
    assert policy_watch(issue)["windows"][0]["eur_per_gbp"] is None


def test_energy_and_borrowing_use_only_matching_series_and_times():
    issue = sample()
    issue["sources"].extend(
        {"key": key, "status": "正常"} for key in ("ndrc", "usdebt", "nbs")
    )
    fuel = record(
        "ndrc",
        10,
        metric="fuel_policy",
        values={"gasoline": -100, "diesel": -90},
        effective="2026-12-11",
        caveat="不同品级",
        next="再看下一旬",
    )
    reading = record(
        "nbs",
        21,
        metric="fuel_prices",
        values={"gasoline": -1, "diesel": -2},
        start="2026-12-11",
        period="2026-12-20",
        published="2026-12-21T00:00Z",
    )
    plan = record(
        "usdebt",
        3,
        metric="debt_plan",
        values={"two0": 60, "ten0": 40},
        caveat="发行计划",
        next="核对投标",
    )
    ust = issue["entries"][-1]
    ust["values"]["ten5"] = 9
    issue["entries"] += [fuel, reading, plan]

    def topics():
        return {t["id"]: t for t in policy_watch(issue)["topics"]}

    first = topics()
    assert first["cn-fuel"]["observations"] == ["nbs:21"]
    assert first["us-debt"]["observations"] == ["ust:18"]
    assert "扩大 2 个基点" in first["us-debt"]["summary"]
    assert "还需" not in first["us-debt"]["summary"]
    assert "柴油跌幅更大" in first["cn-fuel"]["title"]
    assert first["usd-yields"]["policies"] == ["boj:18", "ecb:17", "fed:9"]
    fuel["effective"] = "2026-12-15"
    ust["start"] = "2026-12-02"
    later = topics()
    assert not later["cn-fuel"]["observations"] and not later["us-debt"]["observations"]
    assert "usd-yields" not in later
