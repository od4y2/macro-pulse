"""Synthetic monthly releases on either side of a frozen nomination."""

from copy import deepcopy
from datetime import datetime

import pytest

from macropulse.daily import edition, experiment, hypothesis

START = datetime.fromisoformat("2025-02-07T17:00:00Z")
END = datetime.fromisoformat("2025-03-07T17:00:00Z")


def release(period, published, **values):
    return {
        "id": "bls:" + period,
        "org": "Fixture",
        "source": "bls",
        "kind": "library",
        "metric": "jobs",
        "day": period,
        "region": "美国",
        "observation_period": period,
        "published": published,
        "title": "合成就业记录",
        "urls": ["https://example.org/release"],
        "quote": "就业资料仅用于独立样例。",
        "fact": "隔离样例",
        "values": {"months": 1, **values},
    }


def build(row, clock, old=None):
    return edition.build(
        [row], [{"key": "bls", "status": "正常"}], old or {}, clock, "隔离样例"
    )


def first():
    return build(
        release("2025-01-31", "2025-02-07T15:00:00Z", temp3=-1, total3=0.3), START
    )


def next_release(**values):
    return release("2025-02-28", "2025-03-07T15:00:00Z", **values)


def test_unselected_evidence_to_followup():
    base = first()
    assert not base["major"] and not base["signals"]
    original = deepcopy(base)
    trial = experiment.run(base, START)
    assert trial["analysis"]["inputs"]["calibration"][0]["period"] == "2025-01-01"
    assert not trial["daily"] and not trial["trial"]["ballot"]["items"]
    assert trial["hypothesis"]["counterexample"] and trial["research"] == [
        "bls:2025-01-31"
    ]
    assert experiment.desk(trial, {"bls:2025-01-31"})[0]["tier"] == "research"
    assert not experiment.desk(trial, {"other"})
    claim = trial["hypothesis"]
    for total, state in ((910, "support"), (999, "weaken")):
        row = next_release(
            total=total,
            temp=90,
            total_base=1000,
            temp_base=100,
            total3=(total / 1000 - 1) * 100,
            temp3=-10,
        )
        second = build(row, END, base)
        assert hypothesis.review(claim, second, END)["state"] == state
        replay = experiment.run(second, START)
        for field in ("analysis", "hypothesis", "daily", "decisions", "trial"):
            assert replay[field] == trial[field]
    assert base == original
    with pytest.raises(ValueError):
        hypothesis.review({**claim, "target": "2025-03-31"}, second, END)


def test_missing_revision_and_late_evidence_do_not_score_as_support():
    base = first()
    claim = experiment.run(base, START)["hypothesis"]
    row = next_release(total3=-1, temp3=-10)
    second = build(row, END, base)
    assert hypothesis.review(claim, second, END)["state"] == "missing"
    after = datetime.fromisoformat("2025-03-12T17:00:00Z")
    revised = build(
        next_release(
            total3=-1, temp3=-10, total=990, temp=90, total_base=1000, temp_base=100
        ),
        after,
        second,
    )
    result = hypothesis.review(claim, revised, after)
    assert result["state"] == "revision" and result["first"]["state"] == "missing"
    later = datetime.fromisoformat("2025-04-15T17:00:00Z")
    assert (
        hypothesis.review(claim, build(row, later, base), later)["state"] == "missing"
    )
    assert (
        hypothesis.jobs_verdict(
            {
                "total3": -2,
                "temp3": 1,
                "total": 980,
                "total_base": 1000,
                "temp": 101,
                "temp_base": 100,
            }
        )[0]
        == "mixed"
    )


def test_mock_uses_visible_original_only():
    initial = first()
    r = initial["ledger"]["issues"][0]["events"][0]["records"][0]
    citation = experiment.citation(r)

    def run(cite):
        data = {
            r["id"]: {
                "findings": [
                    {
                        "kind": "followup",
                        "code": "original_release",
                        "citations": [cite],
                    }
                ]
            }
        }
        return experiment.run(initial, START, replies=data)["adapter"][0]

    assert run(citation)["verified"]
    assert run({**citation, "version": "later"})["fallback"] == "unverified"


def test_late_first_disclosure_cannot_become_a_fresh_duplicate():
    base = first()
    claim = experiment.run(base, START)["hypothesis"]
    row = next_release(temp3=1, total3=1)
    second = build(row, END, base)
    second["ledger"]["issues"][-1]["events"][0]["records"][0]["outcome"] = "late"
    after = datetime.fromisoformat("2025-03-12T17:00:00Z")
    duplicate = build(row, after, second)
    assert hypothesis.review(claim, duplicate, after)["first"] is None


def test_revision_trial_and_primary_record_remain_separate():
    original = first()
    time = datetime.fromisoformat("2025-02-12T15:00:00Z")
    correction = release("2025-01-31", "2025-02-12T13:00:00Z", temp3=1, total3=0.3)
    correction["kind"] = "major"
    updated = build(correction, time, original)
    report = experiment.run(updated, time)
    assert len(report["trial"]["ballot"]["items"]) == 1
    assert len(report["daily"]) == 1
    assert report["decisions"][0]["tier"] == "correct"
    assert not report["hypothesis"]
    assert (
        hypothesis.review(experiment.run(original, START)["hypothesis"], updated, time)[
            "state"
        ]
        == "revision"
    )
    assert experiment.run(updated, START)["daily"] == []


def test_failure_and_recovery_are_evaluated_as_of_cutoff():
    original = first()
    failure = edition.build(
        [], [{"key": "bls", "status": "失败"}], original, END, "隔离样例"
    )
    claim = experiment.run(original, START)["hypothesis"]
    assert hypothesis.review(claim, failure, END)["state"] == "failed"
    assert experiment.run(failure, END)["coverage"][0]["reason"] == "source_unavailable"
