from copy import deepcopy

import pytest

from macropulse.daily import blind

CUTOFF = "2026-05-03T12:00:00+00:00"


def candidate(name, hour=1, **extra):
    return {
        "id": name,
        "event_id": name,
        "title": f"Headline {name}",
        "body": f"Evidence {name}",
        "published": f"2026-05-03T{hour:02}:00+00:00",
        "precision": "timestamp",
        "first_seen": f"2026-05-03T{hour:02}:30+00:00",
        "eligible": True,
        "legacy_score": hour,
        "score": hour,
        **extra,
    }


def grade(value=1, **extra):
    return {
        "reason": "Evidence checked against its stated period",
        "reading_value": value,
        **dict.fromkeys(blind.RATING_FLAGS, False),
        **extra,
    }


def picked(trial, arm):
    return [row for rows in trial["key"]["selections"][arm].values() for row in rows]


def ratings(trial, **scores):
    return {
        row["ballot_id"]: grade(scores.get(row["body"], 1))
        for row in trial["ballot"]["items"]
    }


def test_balanced_anonymous_interpretation_with_cutoff_and_periods():
    rows = [
        candidate("a", 2, score=4, ai_body="Alternative explanation"),
        candidate("b", 3, legacy_score=9),
        candidate("a2", 4, event_id="a", score=10, ai_body="Better explanation"),
        candidate("closed", precision="date", published="2026-05-02"),
        candidate(
            "period", precision="period", published="", observation_period="2026-04"
        ),
        candidate("future", 15),
        candidate("late-revision", 2, version_first_seen="2026-05-04T02:00+00:00"),
    ]
    trial = blind.prepare(rows, CUTOFF, seed=9, limit=2)
    assert trial == blind.prepare(reversed(rows), CUTOFF, seed=9, limit=2)
    assert all(
        set(card) == {"ballot_id", "title", "body"} for card in trial["ballot"]["items"]
    )
    assert "future" not in repr(trial) and "late-revision" not in repr(trial)
    assert all(len(picked(trial, arm)) == 2 for arm in blind.ARMS)
    assert all(
        len(choices["period"]) == 1 for choices in trial["key"]["selections"].values()
    )
    assert [row["id"] for row in picked(trial, "statistical")] == [
        row["id"] for row in picked(trial, "statistical_ai")
    ]
    assert len(trial["ballot"]["items"]) < 2 * len(blind.ARMS)
    assert "Alternative explanation" not in repr(trial["ballot"])
    assert any(row["body"] == "Better explanation" for row in trial["ballot"]["items"])
    votes = ratings(trial)
    with pytest.raises(ValueError, match="all ballot IDs"):
        blind.reveal(trial, {})
    no_reason = deepcopy(votes)
    next(iter(no_reason.values()))["reason"] = " "
    with pytest.raises(ValueError, match="needs a reason"):
        blind.reveal(trial, no_reason)
    report = blind.reveal(trial, votes)
    assert report["arms"]["recent"]["reading_value"] == 2


def test_nomination_changes_candidates_at_fixed_editorial_style():
    rows = [
        candidate("a", score=5, ai_score=0),
        candidate("b", score=1, ai_score=8, ai_body="Edited presentation"),
    ]
    trial = blind.prepare(rows, CUTOFF, limit=1, mode="nomination")
    assert picked(trial, "statistical")[0]["id"] == "a"
    assert picked(trial, "statistical_ai")[0]["id"] == "b"
    assert "Edited presentation" not in repr(trial["ballot"])


def test_identical_cards_are_shared_and_never_consume_two_slots_per_arm():
    rows = [
        candidate("exact", title="Same headline", body="Same evidence"),
        candidate(
            "period",
            title="Same headline",
            body="Same  evidence",
            published="",
            precision="period",
        ),
        candidate("unique", published="", precision="period", score=0, legacy_score=0),
    ]
    trial = blind.prepare(rows, CUTOFF)
    assert len(trial["ballot"]["items"]) == 2
    for arm in blind.ARMS:
        cards = {row["ballot_id"] for row in picked(trial, arm)}
        assert len(cards) == 2


def test_audit_distinguishes_coverage_extraction_threshold_and_rank():
    rows = [
        candidate("winner", score=10),
        candidate("ranked", score=1),
        candidate("below", eligible=False, score=None),
    ]
    official = [
        {"event_id": "winner", "covered": True},
        {"event_id": "uncovered", "covered": False, "important": True},
        {"event_id": "missing", "covered": True, "important": True},
        {"event_id": "future", "covered": False, "published": "2026-05-04T00:00+00:00"},
    ]
    trial = blind.prepare(rows, CUTOFF, limit=1)
    result = blind.audit(trial, official, limit=4, seed=6)
    assert result["counts"] == {
        "not_covered": 1,
        "extraction_omission": 1,
        "rule_not_triggered": 1,
        "ranked_out": 1,
    }
    assert len(result["sample"]) == 4
    assert result["important_omissions"] == ["missing", "uncovered"]
    assert "future" not in repr(result)


def test_promotion_requires_independent_day_types_repeat_gain_and_no_extra_omissions():
    quiet = blind.reveal(blind.prepare([], CUTOFF), {})
    assert quiet["quiet"] and not quiet["comparable"]
    quiet["day_type"] = "quiet"

    def report(day, kind):
        trial = blind.prepare([candidate("item", ai_body="Interpretation")], day)
        votes = ratings(trial, **{"Evidence item": 0, "Interpretation": 2})
        for card in trial["ballot"]["items"]:
            if card["body"] == "Interpretation":
                votes[card["ballot_id"]]["new_verifiable_question"] = True
        return dict(blind.reveal(trial, votes), day_type=kind)

    policy = report("2026-05-04T12:00+00:00", "policy")
    revision = report("2026-05-05T12:00+00:00", "revision")
    reports = [quiet, policy, revision]
    assert blind.promotion(reports)["eligible"]
    wording_only = deepcopy(reports)
    for edition in wording_only:
        edition["arms"]["statistical_ai"]["actionable"] = 0
    assert blind.promotion(wording_only)["blockers"] == [
        "no_actionable_interpretation_gain"
    ]
    assert "duplicate_issue_day" in blind.promotion([*reports, revision])["blockers"]
    revision["audit"] = {"statistical_ai": {"important_omissions": ["key event"]}}
    assert blind.promotion(reports)["blockers"] == ["more_important_omissions"]
    revision["arms"]["statistical_ai"]["misleading"] = 1
    assert "more_misleading" in blind.promotion(reports)["blockers"]
