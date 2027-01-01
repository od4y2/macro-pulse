"""Disclosure thresholds, point-only challenges and common target dates."""

import pytest

from web.tests.test_okun_window import G, U, panel, study


@pytest.mark.parametrize(
    "n,status",
    [(9, "missing"), (10, "descriptive"), (19, "descriptive"), (20, "estimated")],
)
def test_minimum_effective_years(n, status):
    data = panel(range(2000, 2001 + n))
    result = study(data, okun="run")
    assert result["status"] == status and result["n"] == n
    fit = result["diagnostics"]
    if n < 10:
        assert fit is None
    elif n < 20:
        assert fit["slope"] is not None and result["reason"] == "short"
        assert all(fit[k] is None for k in ("lower", "upper", "se", "direction"))
    else:
        assert fit["lower"] < fit["slope"] < fit["upper"]
        assert fit["lag"]["same"] == fit["slope"]


@pytest.mark.parametrize("indicator", [G, U])
def test_constant_axis_suppresses_point_and_interval(indicator):
    data = panel(range(2000, 2021))
    for record in data.rows:
        if record["indicator_id"] == indicator:
            record["value"] = 0.1
    result = study(data, okun="run")
    assert result["reason"] == "constant" and result["diagnostics"] is None


def _design(points):
    data = panel(range(2000, 2001 + len(points)))
    level = 10
    data.rows[1]["value"] = level
    for i, (x, y) in enumerate(points, start=1):
        level += y
        data.rows[2 * i]["value"] = x
        data.rows[2 * i + 1]["value"] = level
    return study(data, okun="run")


def test_perfect_line_has_no_inference():
    result = _design([(1, -1), (-1, 1)] * 10)
    assert result["reason"] == "residuals" and result["status"] == "descriptive"
    assert result["diagnostics"]["slope"] == -1
    assert result["diagnostics"]["direction"] is None


def test_deleting_a_pair_can_reach_zero_or_fail_without_being_a_flip():
    balanced = [(1, 1), (1, -1), (-1, 1), (-1, -1)] * 3
    loo = _design(balanced[:4] + [(4, 3)] + balanced[4:])["diagnostics"]["loo"]
    assert len(loo["estimates"]) == 13 and loo["zeros"] == [2005]
    assert not loo["flips"] and loo["min"] == 0
    singular = _design([(0, 1), (0, -1)] * 6 + [(1, 2)])["diagnostics"]["loo"]
    assert singular["invalid"] == 1
    assert singular["estimates"][-1] == {"year": 2013, "slope": None}


def test_gap_blocks_hac_and_lag_uses_only_common_dates():
    data = panel(range(2000, 2022))
    data.rows.pop(20)  # 2010 growth. 2011 remains in the primary sample.
    preview = study(data)
    result = study(data, okun="run")
    for field in ("sampleId", "rows", "excluded", "sources"):
        assert result[field] == preview[field]
    assert result["n"] == 20 and result["reason"] == "gaps"
    fit = result["diagnostics"]
    assert fit["direction"] is None and fit["se"] is None
    lag = fit["lag"]
    assert lag["n"] == 19
    assert lag["years"] == [y for y in range(2001, 2022) if y not in (2010, 2011)]
    assert lag["same"] != fit["slope"]
