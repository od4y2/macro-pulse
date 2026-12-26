"""Offline regressions for point-in-time discovery and its evidence trail."""

import json
import random
from datetime import date, timedelta
from pathlib import Path

import pytest

from macropulse.daily.discovery import discover


def point(series, period, value, **extras):
    return {
        "id": f"{series}/{period}",
        "series": series,
        "period": period,
        "value": value,
        "frequency": "annual",
        "unit": "index",
        "subject": "USA",
        "version": "v1",
        "first_seen": f"{period}T14:00:00Z",
        "published": f"{period}T13:00:00Z",
        **extras,
    }


def path(series, start, differences, **kwargs):
    rows = [point(series, f"{start}-01-01", 100, **kwargs)]
    for year, change in enumerate(differences, start=start + 1):
        rows.append(
            point(series, f"{year}-01-01", rows[-1]["value"] + change, **kwargs)
        )
    return rows


def candidate(result, kind, series=None):
    return next(
        c
        for c in result["candidates"]
        if c["kind"] == kind and (series is None or c["series"] == series)
    )


def test_history_anomaly_diffusion_turning_and_structural_change():
    history = [-1, 0, 1] * 8
    rows = path("total", 1980, history + [-9, -10])
    for series in ("a", "b", "c"):
        rows.extend(
            path(series, 1980, history + [9, 10], parent="total", component=True)
        )
    rows.extend(path("turn", 1978, history + [-9, -10, 9, 10]))
    rows.extend(path("shift", 2000, history + [8, 9, 10] * 8))
    result = discover(rows, "2050-01-01")
    assert candidate(result, "anomaly", ["a"])["tier"] == "eligible"
    assert (
        candidate(result, "component_divergence", ["total", "a"])["tier"] == "eligible"
    )
    assert (
        candidate(result, "diffusion", ["total", "a", "b", "c"])["metrics"]["fraction"]
        == 1
    )
    assert candidate(result, "turning_point", ["turn"])["tier"] == "eligible"
    assert candidate(result, "structural_change", ["shift"])["tier"] == "eligible"


def test_dates_versions_and_revised_snapshots():
    rows = path("total", 1990, [-1, 0, 1] * 5 + [9, 10])
    latest = rows[-1]
    future = {
        **latest,
        "id": "unavailable-v2",
        "value": 999,
        "version": "v2",
        "version_first_seen": "2025-07-01T05:00:00+08:00",
        "revised": True,
    }
    known = {
        **latest,
        "id": "available-v2",
        "value": latest["value"] + 1,
        "version": "v2",
        "version_first_seen": "2025-05-01T06:00:00+08:00",
        "revised": True,
    }
    april = discover(rows + [future, known], "2025-04-30T21:00:00Z")
    assert candidate(april, "anomaly")["tier"] == "eligible"
    may = discover(rows + [future, known], "2025-04-30T23:00:00Z")
    signal = candidate(may, "anomaly")
    assert signal["tier"] == "explore" and "revised_snapshot" in signal["reasons"]
    assert (
        "available-v2" in signal["evidence"]
        and "unavailable-v2" not in signal["evidence"]
    )
    assert {
        "id": "unavailable-v2",
        "phase": "calibration",
        "reason": "unavailable_at_cutoff",
    } in may["excluded"]
    versions = may["visible_versions"]["calibration"]
    assert {latest["id"], "available-v2"} <= {record["id"] for record in versions}
    assert "unavailable-v2" not in {record["id"] for record in versions}
    assert (
        discover(list(reversed(rows + [future, known])), "2025-04-30T23:00:00Z") == may
    )


def test_sparse_and_unknown_inputs_have_no_unjustified_anomaly_rank():
    sparse = [point("sparse", f"{year}-01-01", year) for year in range(2000, 2024, 2)]
    undated = path("undated", 1990, [-1, 0, 1] * 5 + [9, 10], first_seen=None)
    result = discover(sparse + undated, "2025-01-01")
    assert candidate(result, "anomaly", ["sparse"])["tier"] == "reject"
    assert candidate(result, "anomaly", ["sparse"])["score"] == 0
    signal = candidate(result, "anomaly", ["undated"])
    assert signal["tier"] == "explore" and "unknown_visibility" in signal["reasons"]
    assert all(c["kind"] != "diffusion" for c in result["candidates"])
    assert json.dumps(result, allow_nan=False)


def test_treasury_daily_history_uses_weekdays():
    base = date(2024, 3, 1)
    days = [base + timedelta(days=index) for index in range(32)]
    weekdays = [day for day in days if day.weekday() < 5]
    rows, accrual = [], 100
    for index, day in enumerate(weekdays):
        accrual += [-1, 0, 1][index % 3] if index < len(weekdays) - 2 else 10
        rows.append(point("treasury", day.isoformat(), accrual, frequency="daily"))
    result = discover(rows, "2024-04-02")
    assert candidate(result, "anomaly")["tier"] == "eligible"


def test_independent_holdout_cannot_change_nomination_or_calibration():
    rng = random.Random(13)
    changes = [rng.gauss(0, 1) for _ in range(47)]
    left = path("x", 1970, changes[:32])
    right = path("y", 1970, [2 * value + 0.04 for value in changes[:32]])
    held_x = path("x", 2004, changes[33:])
    held_y = path("y", 2004, [2 * value + 0.04 for value in changes[33:]])
    wrong_y = path("y", 2004, [-2 * value for value in changes[33:]])
    no_holdout = discover(left + right, "2003-12-31")
    good_holdout = discover(
        left + right, "2003-12-31", holdout=held_x + held_y, holdout_cutoff="2021-12-31"
    )
    bad_holdout = discover(
        left + right,
        "2003-12-31",
        holdout=held_x + wrong_y,
        holdout_cutoff="2021-12-31",
    )
    assert candidate(good_holdout, "pair")["metrics"]["holdout"]["status"] == "passed"
    assert (
        candidate(bad_holdout, "pair")["metrics"]["holdout"]["status"]
        == "low_incremental_information"
    )
    assert candidate(no_holdout, "pair")["metrics"]["adjusted_p"] <= 0.05
    assert no_holdout["attempts"]["multiplicity_family"] == 3
    for result in (good_holdout, bad_holdout):
        assert no_holdout["inputs"]["calibration"] == result["inputs"]["calibration"]
        assert no_holdout["excluded"] == result["excluded"]
        assert no_holdout["thresholds"] == result["thresholds"]
        for before, after in zip(
            no_holdout["candidates"], result["candidates"], strict=True
        ):
            assert {k: v for k, v in before.items() if k != "metrics"} == {
                k: v for k, v in after.items() if k != "metrics"
            }
            assert {k: v for k, v in before["metrics"].items() if k != "holdout"} == {
                k: v for k, v in after["metrics"].items() if k != "holdout"
            }

    overlaps = discover(
        left + right, "2003-12-31", holdout=left, holdout_cutoff="2021-12-31"
    )
    assert not overlaps["inputs"]["holdout"]
    assert overlaps["holdout_excluded"][0]["reason"] == "overlaps_calibration_period"


def test_shared_trend_shocks_and_multiple_comparisons():
    rng = random.Random(361)
    xs = [10 + rng.uniform(-1, 1) for _ in range(30)]
    ys = [15 + rng.uniform(-1, 1) for _ in range(30)]
    xs[14], ys[14] = 110, 250
    left, right = path("x", 1990, xs), path("y", 1990, ys)
    left[15]["shock"] = True
    result = discover(left + right, "2025-12-31")
    signal = candidate(result, "pair")
    assert signal["tier"] == "explore"
    assert {"flagged_shock", "common_shock_sensitive"} <= set(signal["reasons"])
    metrics = signal["metrics"]
    assert metrics["level_r"] > 0.95 and metrics["change_r"] > 0.95
    assert abs(metrics["shock_excluded_r"]) < 0.35
    assert {"2005-01-01", "2006-01-01"} <= set(metrics["shock_excluded_periods"])
    assert metrics["adjusted_p"] >= metrics["raw_p"]
    assert "2005" in metrics["leave_one_year_out"]


def test_real_wdi_overlap_and_increment_against_simple_baselines():
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "web/src/researchWdi.json").read_text())
    groups = {
        "fertility": {
            "SP.DYN.CBRT.IN": "births_per_1000",
            "SP.DYN.TFRT.IN": "births_per_woman",
        },
        "tax_revenue": {
            "GC.TAX.TOTL.CN": "current_lcu",
            "GC.TAX.TOTL.GD.ZS": "percent_gdp",
        },
    }
    rows = [
        point(
            key,
            f"{year}-01-01",
            value,
            id=f"WDI:{key}:{country}:{year}",
            subject=country,
            unit=unit,
            family=family,
            version=data[key]["updated"],
            first_seen=None,
            published=None,
        )
        for family, series in groups.items()
        for key, unit in series.items()
        for country, values in data[key]["years"].items()
        for year, value in values.items()
        if value is not None
    ]
    result = discover(rows, "2026-12-01")
    controls = {
        (c["subject"], tuple(c["series"])): c
        for c in result["candidates"]
        if c["kind"] == "pair" and "definition_or_component_overlap" in c["reasons"]
    }
    assert len(controls) >= 17
    weak_controls = [
        controls["JPN", ("SP.DYN.CBRT.IN", "SP.DYN.TFRT.IN")],
        controls["GBR", ("GC.TAX.TOTL.CN", "GC.TAX.TOTL.GD.ZS")],
    ]
    for signal in weak_controls:
        metrics = signal["metrics"]
        assert (
            signal["tier"] == "explore"
            and "low_incremental_information" in signal["reasons"]
        )
        assert metrics["level_r"] > 0.75
        assert metrics["holdout"]["status"] == "calibration_evidence_limited"
        diagnostic = metrics["snapshot_benchmark"]
        assert diagnostic["status"] == "snapshot_descriptive_only"
        assert diagnostic["evaluation_from"] > diagnostic["calibration_through"]
        assert diagnostic["mae_gain"] < 0
    assert (
        controls["BRA", ("SP.DYN.CBRT.IN", "SP.DYN.TFRT.IN")]["metrics"][
            "snapshot_benchmark"
        ]["mae_gain"]
        > 0
    )


@pytest.mark.parametrize("cutoff", ["20260101", "2026-01-01T00:00:00", "missing"])
def test_cutoff_requires_explicit_calendar_or_time_zone(cutoff):
    with pytest.raises(ValueError, match="cutoff"):
        discover([], cutoff)


def test_component_units_cannot_be_joined():
    rows = path("total", 2000, [-1, 0, 1] * 6 + [-10, -12])
    rows += path("part", 2000, [-1, 0, 1] * 6 + [10, 12], parent="total", unit="money")
    assert (
        "incompatible_basis"
        in candidate(discover(rows, "2024-01-01"), "component_divergence")["reasons"]
    )
