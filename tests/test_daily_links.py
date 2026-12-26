from copy import deepcopy

from macropulse.daily.links import connect

DAY = "2026-12-19"


def event(source, metric, day, **values):
    key = f"{source}-{metric}-{day}"
    return {
        "source": source,
        "metric": metric,
        "day": day,
        "published": day,
        "kind": "major",
        "id": key,
        "fact": "核对用样本",
        "region": {"ecb": "欧元区", "nbs": "中国"}.get(source, "美国"),
        "urls": [f"https://example.org/{key}"],
        "values": values,
    }


PRICE = dict(event("nbs", "ppi", "2026-12-09", mom=-0.3), period="2026-11")
GOODS = dict(
    event(
        "nbs", "breadth", "2026-12-14", share=38, previous=14, up=19, down=24, total=50
    ),
    period="2026-12-10",
)
WAGE = event(
    "ecb",
    "wages",
    "2026-12-18",
    year_now=2026,
    year_next=2027,
    headline_now=2.3,
    headline_next=2.7,
    raw_now=2.7,
    raw_next=2.7,
    coverage_now=47.5,
    coverage_next=30.6,
)
ECB = event("ecb", "policy", "2026-12-17", change=25)
FED = event("fed", "policy", "2026-12-09", change=25)


def test_only_comparable_verifiable_events():
    for missing in [
        dict(ECB, kind="library"),
        dict(ECB, stale=True),
        dict(ECB, id=WAGE["id"]),
        dict(ECB, day="2026-09-17"),
        dict(ECB, urls=WAGE["urls"]),
        dict(ECB, published="2026-12-19T18:00:00Z"),
        dict(ECB, region="日本"),
        FED,
    ]:
        assert not connect([WAGE, missing], [], DAY)
    assert not connect([GOODS, dict(PRICE, period="2026-10")], [], DAY)
    assert not connect([GOODS, PRICE, dict(PRICE, values={"mom": 0.1})], [], DAY)
    base = connect([GOODS, PRICE, WAGE, ECB], [], DAY)
    assert len(base) == 2
    assert connect([WAGE, ECB, GOODS, PRICE, WAGE, ECB], [], DAY) == base
    replay = connect([GOODS, PRICE, WAGE, ECB], base, DAY)
    assert [r["state"] for r in replay] == ["待验证", "待验证"]


def test_prices_two_independent_checks_and_frozen_baseline():
    first = connect([GOODS, PRICE], [], DAY)
    snapshot = deepcopy(first)
    latest = dict(
        event("nbs", "breadth", "2027-01-04", share=80, total=50), period="2026-12-31"
    )

    def next_period(share):
        followup = dict(
            event("nbs", "breadth", "2026-12-24", share=share, total=50),
            period="2026-12-20",
        )
        return connect([followup, PRICE], first, "2026-12-25")

    def review(interim, mom):
        ppi = dict(event("nbs", "ppi", "2027-01-09", mom=mom), period="2026-12")
        result = connect([latest, ppi], interim, "2027-01-10")[0]
        assert result["support"] == first[0]["support"]
        return result["state"]

    held = next_period(38)
    assert review(held, -0.2) == "支持"
    assert review(held, -0.4) == "证据混合"
    assert review(next_period(14), -0.3) == "削弱"
    assert review(first, -0.2) == "资料不足"
    assert first == snapshot


def test_wages_need_higher_coverage_and_matching_years():
    first = connect([ECB, WAGE], [], DAY)
    assert "0.4 个百分点" in first[0]["hypothesis"]
    changed = dict(WAGE, values=dict(WAGE["values"], coverage_next=38, raw_next=2.9))
    assert connect([ECB, changed], first, DAY)[0]["state"] == "待验证"
    policy = event("ecb", "policy", "2027-02-09")

    def review(**changes):
        later = event("ecb", "wages", "2027-02-10", **(WAGE["values"] | changes))
        return connect([policy, later], first, "2027-02-11")[0]["state"]

    assert review(raw_next=3) == "待验证"
    assert review(coverage_next=38) == "削弱"
    assert review(coverage_next=38, raw_next=2.9) == "支持"
    assert (
        review(coverage_next=38, raw_next=2.9, year_now=2027, year_next=2028)
        == "已过期"
    )


def test_funding_observations_use_original_threshold():
    rates = [
        event("nyfed", "sofr", "2026-12-09", rate=3.91),
        event("nyfed", "sofr", "2026-12-17", rate=4.17, threshold=9, tail=7),
    ]
    assert not connect([FED, rates[0]], [], DAY)
    first = connect([FED, *rates], [], DAY)
    assert "+26" in first[0]["hypothesis"]
    new = [
        event(
            "nyfed", "sofr", f"2026-12-{d}", rate=4.17, threshold=12, tail=10, change=1
        )
        for d in [18, 21, 22]
    ]
    assert connect([FED, *rates, *new], first, "2026-12-23")[0]["state"] == "削弱"
    for item in new:
        item["values"]["tail"] = 9
    assert connect([FED, *rates, *new], first, "2026-12-23")[0]["state"] == "支持"


def test_jobs_requires_persistent_divergence():
    j = event("bls", "jobs", "2026-11-30", total3=0.1, temp3=-0.1, months=1)
    assert not connect([FED, dict(j, comparison="prior-release")], [], DAY)
    j["values"]["months"] = 2
    assert not connect([FED, j], [], DAY)
    j["comparison"] = "prior-release"
    first = connect([FED, j], [], DAY)
    fresh = event("bls", "jobs", "2026-12-31", total3=0.1, temp3=0, months=0)
    assert connect([FED, fresh], first, "2027-01-09")[0]["state"] == "削弱"


def test_reverse_direction_and_no_future_updates_on_replay():
    goods = dict(GOODS, values=dict(GOODS["values"], previous=66))
    price = dict(PRICE, values={"mom": 0.4})
    first = connect([goods, price], [], DAY)
    assert "放缓" in first[0]["title"]
    check = dict(
        event("nbs", "breadth", "2026-12-24", share=38, total=50), period="2026-12-20"
    )
    interim = connect([check, price], first, "2026-12-25")
    ppi = dict(event("nbs", "ppi", "2027-01-09", mom=0.3), period="2026-12")
    last = connect([check, ppi], interim, "2027-01-10")
    assert last[0]["state"] == "支持"
    assert connect([goods, price, check, ppi], last, DAY) == first
    assert not connect([check, ppi], last, "2027-02-01")


def test_revision_is_not_a_new_observation():
    first = connect([GOODS, PRICE], [], DAY)
    revised = connect([GOODS, dict(PRICE, badge="修订")], first, DAY)
    assert revised[0]["state"] == "待复核"
    assert connect([GOODS, PRICE], revised, "2026-12-20")[0]["state"] == "待复核"


def test_older_policy_is_only_used_to_check_existing_question():
    base = connect([WAGE, ECB], [], DAY)
    archived = dict(ECB, stale=True)
    current = event(
        "ecb",
        "wages",
        "2027-02-10",
        **dict(WAGE["values"], coverage_next=39, raw_next=3),
    )
    assert not connect([current, archived], [], "2027-02-11")
    follow = connect([current, archived], base, "2027-02-11")
    assert follow[0]["state"] == "支持" and follow[0]["evidence"] == [
        ECB["id"],
        current["id"],
    ]
