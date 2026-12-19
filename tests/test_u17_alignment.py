import json
from dataclasses import replace

import pytest
import test_u16_5_research_cases as fixtures

from macropulse.analysis.inference import infer
from macropulse.analysis.lag_comparison import (
    compare_lags,
    export_inference,
    inference_record,
)
from macropulse.analysis.research import (
    compute_pair_research,
    request_from_preset,
    sample_identity,
)


def test_common_intersects_actual_dates_and_tracks_exclusions():
    x = [
        fixtures.unemp(f"{y}-01-01", v)
        for y, v in fixtures.PHILLIPS_X.items()
        if y != 2020
    ]
    y = [fixtures.cpi(f"{y}-01-01", v) for y, v in fixtures.PHILLIPS_Y.items()]
    req = request_from_preset("phillips", country_order=["USA"])
    first = compute_pair_research(req, x, y)
    later = compute_pair_research(replace(req, lag_steps=1), x, y)
    before = sample_identity(first.sample)
    result = compare_lags(first, later, common=True)
    assert (
        result.primary.sample.matched_y_periods
        == result.alternative.sample.matched_y_periods
        == ("2019-01-01", "2022-01-01")
    )
    assert [p.x_period for p in result.alternative.sample.points] == [
        "2018-01-01",
        "2021-01-01",
    ]
    assert any(
        e.reason == "outside_common_dates" for e in result.primary.sample.exclusions
    )
    assert result.primary.fit.n == 2 and infer(result.primary.sample).ci_low is None
    assert (
        sample_identity(first.sample) == before
        and compare_lags(first, later, common=False).primary is first
    )
    with pytest.raises(ValueError):
        compare_lags(first, first, common=True)


def test_reproducible_export_identity():
    rows = fixtures._phillips_rows()
    run = compute_pair_research(
        request_from_preset("phillips", country_order=["USA"]),
        [r for r in rows if r["indicator_id"] == "unemployment_rate"],
        [r for r in rows if r["indicator_id"] == "cpi_inflation"],
    )
    record = inference_record(
        run, infer(run.sample, covariance="hac"), "private_db.1:2", None
    )
    raw = export_inference([record], mode="hac", common=False, automatic=True)
    assert "private_db" not in raw
    sample = json.loads(raw)["samples"][0]
    assert sample["sample_id"] == sample_identity(run.sample)
    assert len(set(sample["observation_pair_ids"])) == 5
    assert sample["inference"]["slope"] == pytest.approx(0.7)
