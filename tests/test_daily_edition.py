from datetime import UTC, datetime, timedelta

from macropulse.daily.edition import build

clock = datetime(2026, 11, 10, 0, tzinfo=UTC)
sources = [{"key": "test", "status": "正常"}]


def sample(i, public="2026-11-08", kind="major"):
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


def test_ledger_freezes_reprints_late_items_and_corrections_across_editions():
    from macropulse.daily.ledger import replay

    primary = dict(
        sample("primary", "2026-11-09T10:00+08:00"),
        urls=["https://example.org/original"],
        quote="Original release",
        observation_period="2026-10",
        subject="合成主体",
    )
    first = build([primary], sources, {}, clock, "样本")
    reprint = dict(
        sample("reprint", "2026-11-10T12:00+08:00"),
        source="wire",
        original_url="https://example.org/original#figures",
        quote="Rendition",
    )
    dissent = dict(
        sample("dissent", "2026-11-10T13:00+08:00"),
        source="wire",
        source_role="commentary",
        original_url="https://example.org/original",
        disagreement="口径不同",
        quote="Dissenting commentary",
    )
    clue = dict(dissent, id="clue", original_url="https://example.org/unknown")
    correction = dict(
        sample("correction", "2026-11-12T07:00+08:00"),
        correction_of="primary",
        values={"value": 2},
        quote="Amended release",
    )
    late = sample("late", "2026-11-07T08:00+08:00")
    coverage = [*sources, {"key": "wire", "status": "正常"}]
    next_cutoff = clock + timedelta(days=1)
    second = build(
        [primary, reprint, dissent, clue, correction, late],
        coverage,
        first,
        next_cutoff,
        "样本",
    )
    third_cutoff = clock + timedelta(days=2)
    third = build(
        [primary, reprint, correction, late],
        [*sources, {"key": "wire", "status": "失败"}],
        second,
        third_cutoff,
        "样本",
    )
    older = replay(third, clock)
    assert older == replay(first, clock)
    assert replay(third, clock - timedelta(seconds=1)) is None
    initial = older["events"][0]["records"][0]
    assert initial["values"] == {"value": 1}
    assert initial["observation_period"] == "2026-10"
    assert initial["subject"] == "合成主体"
    assert datetime.fromisoformat(initial["first_seen"]) == clock

    between = replay(third, next_cutoff)
    events = {event["id"]: event for event in between["events"]}
    assert events["late"]["outcome"] == "late"
    assert events["primary"]["outcome"] == "duplicate"
    assert events["clue"]["selection_reason"] == "clue_only"
    assert "clue" not in second["major"]
    assert between["excluded"] == [
        {"source": "test", "reason": "publication_after_cutoff", "count": 1}
    ]
    citations = {row["id"]: row for row in events["primary"]["records"]}
    assert citations["reprint"]["original_url"].endswith("#figures")
    assert citations["dissent"]["disagreement"] == "口径不同"
    assert "Amended release" not in repr(between)
    current = replay(third, third_cutoff)
    changed = next(event for event in current["events"] if event["id"] == "primary")
    assert third["major"] == ["correction"]
    assert changed["outcome"] == "revised"
    assert [x["record_id"] for x in changed["revision_chain"]] == [
        "primary",
        "correction",
    ]
    assert changed["revision_chain"][1]["prior_version"] == initial["version"]
    assert current["coverage"][1]["reason"] == "source_unavailable"
    citations["primary"]["values"]["value"] = 99
    assert replay(third, next_cutoff) != between


def test_legacy_ledger_replay_and_conservative_publication_precision():
    from macropulse.daily.ledger import replay

    date_only = sample("date-only", "2026-11-10")
    period_only = dict(sample("period-only", "2026-11-10"), published="")
    first_seen_later = dict(
        sample("observed-later"), first_seen=(clock + timedelta(days=1)).isoformat()
    )
    item = sample("legacy")
    issue = build(
        [item, date_only, period_only, first_seen_later], sources, {}, clock, "样本"
    )
    assert [row["id"] for row in issue["entries"]] == ["legacy"]
    issues = issue.pop("ledger")["issues"]
    assert {row["reason"] for row in issues[0]["excluded"]} == {
        "publication_after_cutoff",
        "period_open",
        "not_yet_observed",
    }
    for key in ("first_seen", "version_first_seen", "revisions"):
        issue["entries"][0].pop(key)
    later = clock + timedelta(days=1, hours=12)
    current = build(
        [item, date_only, period_only, first_seen_later], sources, issue, later, "样本"
    )
    assert replay(current, clock) == replay(issue, clock)
    values = {e["id"]: e["records"][0] for e in replay(current, later)["events"]}
    assert values["date-only"]["publication_precision"] == "date"
    assert values["period-only"]["publication_precision"] == "period"
    assert datetime.fromisoformat(values["observed-later"]["first_seen"]) == later


def test_excludes_revision_until_version_first_seen():
    from macropulse.daily.ledger import replay

    original = sample("item")
    baseline = build([original], sources, {}, clock, "样本")
    later = clock + timedelta(days=2)
    revision = dict(
        original,
        fact="修订内容",
        first_seen=clock.isoformat(),
        version_first_seen=later.isoformat(),
    )
    between = build([revision], sources, baseline, clock + timedelta(days=1), "样本")
    assert between["entries"][0]["fact"] == original["fact"]
    assert between["revised_count"] == 0
    assert "修订内容" not in repr(replay(between, clock + timedelta(days=1)))
    updated = build([revision], sources, between, later, "样本")
    assert updated["revised_count"] == 1
    assert updated["entries"][0]["fact"] == revision["fact"]


def test_closed_observation_periods_use_source_local_midnight():
    from macropulse.daily.ledger import exclusion

    cutoff = datetime(2026, 5, 3, 1, tzinfo=UTC)
    dated = dict(sample("dated", "2026-05-02"), source="nyfed")
    period = dict(dated, published="")
    unknown = dict(dated, source="unknown")
    assert exclusion(dated, cutoff) == "publication_after_cutoff"
    assert exclusion(period, cutoff) == "period_open"
    assert exclusion(dated, cutoff + timedelta(hours=3)) is None
    assert exclusion(period, cutoff + timedelta(hours=3)) is None
    assert exclusion(unknown, cutoff + timedelta(hours=3)) == "publication_after_cutoff"
    assert exclusion(unknown, cutoff + timedelta(hours=11)) is None


def test_reprint_correction_title_and_unknown_roles_stay_as_clues():
    from macropulse.daily.ledger import replay

    unsigned = dict(
        sample("reprinted"),
        title="Correction: updated estimates",
        original_url="https://example.org/reference",
    )
    unknown = dict(sample("unknown"), source_role="unverified")
    issue = build([unsigned, unknown], sources, {}, clock, "样本")
    assert not issue["major"]
    events = replay(issue, clock)["events"]
    assert {e["selection_reason"] for e in events} == {"clue_only"}
    assert {e["records"][0]["source_role"] for e in events} == {"reprint", "commentary"}


def test_late_observation_without_publication_and_derived_fact_comparison():
    from macropulse.daily.ledger import replay

    prior = datetime(2026, 5, 1, 12, tzinfo=UTC)
    original = dict(sample("calculated", "2026-04-30"), metric="custom")
    baseline = build([original], sources, {}, prior, "样本")
    late = dict(sample("late", "2026-03-01"), published="")
    current = prior + timedelta(days=2)
    issue = build(
        [dict(original, fact="Derived commentary"), late],
        sources,
        baseline,
        current,
        "样本",
    )
    outcomes = {e["id"]: e["outcome"] for e in replay(issue, current)["events"]}
    assert issue["revised_count"] == 0
    assert outcomes == {"calculated": "duplicate", "late": "late"}


def test_intake_coverage_counts_only_rows_visible_at_cutoff(monkeypatch):
    from macropulse.daily import intake
    from macropulse.daily.ledger import replay

    cutoff = datetime(2026, 5, 3, 1, tzinfo=UTC)
    old = dict(sample("old", "2026-04-15"), source="ust", published="")
    open_period = dict(sample("open", "2026-05-02"), source="ust", published="")
    future = dict(
        sample("future", "2026-05-04T08:00+00:00"),
        source="ust",
        warning="This future warning must stay out of coverage",
    )
    candidates = [old, open_period, future]
    monkeypatch.setattr(intake.cross, "collect", lambda *args: candidates)
    info, rows = intake.one("ust", lambda _: b"", cutoff)
    assert [row["id"] for row in rows] == ["old"]
    assert info["status"] == "滞后" and info["count"] == 1
    assert info["detail"] == "最新观察期末 2026-04-15"
    issue = build(rows, [info], {}, cutoff, "样本")
    assert replay(issue, cutoff)["excluded"] == [
        {"source": "ust", "reason": "period_open", "count": 1},
        {"source": "ust", "reason": "publication_after_cutoff", "count": 1},
    ]
    candidates.remove(old)
    info, rows = intake.one("ust", lambda _: b"", cutoff)
    issue = build(rows, [info], {}, cutoff, "样本")
    assert not rows and not issue["success"]
    assert info["status"] == "失败" and info["count"] == 0
    assert sum(info["excluded"].values()) == 2
