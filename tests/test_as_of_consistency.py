"""Synthetic release evidence shared by the research case and timeline."""

from datetime import date, datetime

import pytest

from macropulse.features import (
    align_publication_to_session,
    build_latest_updates,
    build_replay_timeline,
    build_timeline,
    build_vintage_result,
)
from macropulse.views.replay import confirmed_release_index

GROUP = {
    "country_iso3": "USA",
    "indicator_id": "gdp_real_level_usa",
    "period": "2024-01-01",
    "unit": "billions_chained_2017_usd_saar",
}


def _row(vintage, value, **changes):
    return {
        **GROUP,
        "frequency": "quarterly",
        "source": {"system": "fred", "code": "GDPC1"},
        "release_time": f"{vintage}T00:00:00Z",
        "retrieval_time": "2024-06-20T00:00:00Z",
        "vintage": vintage,
        "value": value,
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": "synthetic_missing_value" if value is None else None,
        **changes,
    }


@pytest.fixture
def rows():
    return [_row("2024-04-25", 10.0), _row("2024-05-30", 12.0)]


@pytest.mark.parametrize("cutoff", ["", "2024-02-30", "bad-date", 20240530])
def test_invalid_cutoff_never_switches_to_latest(rows, cutoff):
    with pytest.raises(ValueError, match="cutoff"):
        build_vintage_result(rows, {}, params={"cutoff": cutoff})
    with pytest.raises(ValueError, match="cutoff"):
        build_replay_timeline(rows, {}, **GROUP, cutoff=cutoff)


@pytest.mark.parametrize(
    ("cutoff", "day", "first", "revision"),
    [
        ("2024-04-25T00:01:00+09:00", "2024-04-24", None, None),
        (datetime.fromisoformat("2024-05-30T00:01:00+09:00"), "2024-05-29", 10, None),
        ("2024-05-29T23:59:59-01:00", "2024-05-30", 10, 12),
        (datetime(2024, 5, 30, 12), "2024-05-30", 10, 12),
        (date(2024, 4, 25), "2024-04-25", 10, None),
        (None, None, 10, 12),
    ],
)
def test_both_features_use_the_inclusive_utc_day(rows, cutoff, day, first, revision):
    case = build_vintage_result(rows, {}, params={"cutoff": cutoff})
    timeline = build_replay_timeline(rows, {}, **GROUP, cutoff=cutoff)
    for headline in (case.values[0], timeline.parameters):
        assert headline["cutoff"] == day
        assert headline["first_release_value"] == first
        assert headline["revision_value"] == revision
        assert headline["verified"] is (revision is not None)
        assert headline["delta"] == (2 if revision is not None else None)
    assert case.parameters["cutoff"] == timeline.parameters["selected_cutoff"] == day
    assert timeline.values[-1]["status"] == ("after_cutoff" if first is None else "ok")
    assert timeline.text_summary.startswith(case.values[0]["finding"])


def test_explicit_empty_index_has_no_confirmed_evidence(rows):
    result = build_replay_timeline(rows, {}, **GROUP, confirmed_releases={})
    assert result.parameters["archive_state"] == "unavailable"
    assert result.parameters["first_release"] is None
    assert result.parameters["revision_cutoff"] is None
    assert result.parameters["verified"] is False
    assert result.parameters["delta"] is None
    assert all(row["status"] == "no_confirmed_release" for row in result.values)


def test_partial_index_excludes_other_groups_from_all_three_cutoffs(rows):
    unrelated = _row("2024-01-30", 15.0, period="2023-10-01")
    index = confirmed_release_index([rows[0], unrelated])
    result = build_replay_timeline(
        rows + [unrelated], {}, **GROUP, confirmed_releases=index
    )
    assert result.parameters["first_release"] == "2024-04-25"
    assert result.parameters["revision_cutoff"] is None
    assert result.parameters["revision_value"] is None
    assert result.parameters["verified"] is False
    assert result.values[-1]["selected_vintage"] == "2024-04-25"


@pytest.mark.parametrize("reverse", [False, True])
def test_repeated_snapshot_uses_latest_confirmed_instant_across_features(reverse):
    # The later UTC instant sorts first lexicographically. The last ingestion
    # has only a retrieval proxy, which cannot supersede publication evidence.
    rows = [
        _row("2024-04-25", 10.0, release_time="2024-04-25T00:30:00+08:00"),
        _row("2024-04-25", 10.0, release_time="2024-04-24T23:30:00-08:00"),
        _row("2024-04-25", 10.0, release_time="2024-06-20T00:00:00Z"),
    ]
    if reverse:
        rows.reverse()
    with pytest.raises(ValueError, match="Conflicting evidence"):
        build_timeline([*rows, dict(rows[0], value=11.0)], {})
    for build in (build_timeline, build_latest_updates):
        result = build(rows, {})
        (event,) = result.values
        assert event["confirmed_publication"] == "2024-04-25"
        assert event["value"] == 10
        assert result.provenance[0]["n_rows"] == 1
    timeline = build_replay_timeline(rows, {}, **GROUP, cutoff="2024-04-24")
    assert timeline.values[-1]["status"] == "after_cutoff"
    assert timeline.parameters["n_vintages"] == 1
    case = build_vintage_result(rows, {})
    assert case.values[0]["first_release_value"] == 10
    assert case.parameters["sample_size"] == 1
    assert case.values[0]["delta"] is None


def test_public_revision_with_missing_value_is_unverified():
    rows = [_row("2024-04-25", 10.0), _row("2024-05-30", None)]
    case = build_vintage_result(rows, {})
    assert case.values[0]["verified"] is False
    assert case.values[0]["delta"] is None
    assert "only the first" not in case.text_summary


@pytest.mark.parametrize(
    ("cutoff", "available"),
    [
        ("2024-04-25", False),
        ("2024-04-25T11:59:59-03:00", False),
        ("2024-04-25T12:00:00-03:00", True),
        ("2024-04-26T00:00:00+09:00", True),
    ],
)
def test_instant_precision_requires_publication_by_cutoff_and_close(cutoff, available):
    sessions = [
        {
            "date": "2024-04-25",
            "vintage": "2024-04-25",
            "release_time": "2024-04-25T16:05:00Z",
        }
    ]
    result = align_publication_to_session(
        sessions,
        "2024-04-25T15:00:00Z",
        cutoff=cutoff,
        cutoff_precision="instant",
    )
    assert result.available is available
    assert result.status == ("ok" if available else "unavailable")
    if available:
        assert result.cutoff == "2024-04-25T15:00:00Z"
