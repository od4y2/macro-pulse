from datetime import UTC, date, datetime

import pytest

from macropulse.selection import SelectionError, Source, select_observations

PRIMARY = Source("fred", "SYNTHETIC", "primary")
ROW = {
    "indicator_id": "demo",
    "country_iso3": "USA",
    "period": "2025-01-01",
    "source": PRIMARY._asdict(),
    "value": 10,
    "unit": "index",
    "vintage": "2025-02-01",
    "frequency": "annual",
    "seasonal_adjustment": "varies",
    "evidence_label": "synthetic",
    "quality_grade":"ungraded","missing_reason":None,
    "release_time": "2025-02-02T12:00:00Z",
    "retrieval_time": "2025-03-01T00:00:00Z",
}


def test_sources_never_stitch_across_periods_or_roles():
    for period in (ROW["period"], "2026-01-01"):
        other = dict(
            ROW, period=period, source=PRIMARY._replace(role="fallback")._asdict()
        )
        for rows in ([ROW, other], [other, ROW]):
            with pytest.raises(SelectionError, match="ambiguous source"):
                select_observations(rows)
            assert select_observations(rows, source=PRIMARY) == [ROW]
    with pytest.raises(SelectionError, match="incomplete source"):
        select_observations([dict(ROW, source={})])
    assert len(select_observations([ROW, dict(ROW, indicator_id="other")])) == 2


def test_eligibility_precedes_resolution_and_missing_is_a_result():
    later = dict(
        ROW,
        vintage="2025-02-03",
        value=None,
        missing_reason="withheld",
        release_time="2025-02-04T00:00:01Z",
    )
    assert select_observations([later, ROW, ROW]) == [later]
    assert select_observations([later, ROW], archive_day=date(2025, 2, 3)) == [later]
    future = dict(later, unit="percent")
    from macropulse.views.replay import replay_at_cutoff

    alternate = dict(future, source=PRIMARY._replace(role="fallback")._asdict())
    assert replay_at_cutoff([alternate, ROW], date(2025, 2, 3)).selected_rows == (ROW,)
    assert select_observations(
        [future, ROW], cutoff=datetime(2025, 2, 4, tzinfo=UTC)
    ) == [ROW]
    with pytest.raises(SelectionError, match="inconsistent"):
        select_observations([future, ROW])
    assert not select_observations(
        [dict(ROW, release_time=ROW["retrieval_time"])], cutoff=date(2025, 3, 1)
    )
