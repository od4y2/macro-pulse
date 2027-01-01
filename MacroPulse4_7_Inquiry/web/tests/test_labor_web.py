"""Synthetic four-cell checks. No query service, data files or database."""

import json
from types import SimpleNamespace

import pytest

from web.labor import HEADLINE, YOUTH, handle


def batch(values=(6, 5, 12, 11.5)):
    rows = []
    for i, value in enumerate(values):
        rows.append(
            {
                "indicator_id": HEADLINE if i < 2 else YOUTH,
                "country_iso3": "CHN",
                "period": f"{2024 + i % 2}-01-01",
                "unit": "percent",
                "value": value,
                "frequency": "annual",
                "source": {
                    "system": "world_bank",
                    "code": "SL.UEM.TOTL.ZS" if i < 2 else "SL.UEM.1524.ZS",
                },
                "vintage": "2026-03-05",
                "release_time": "2026-03-05T08:00:00Z",
                "retrieval_time": "2026-03-05T09:00:00Z",
                "quality_grade": "ungraded",
                "evidence_label": "synthetic",
            }
        )
    return SimpleNamespace(
        rows=rows,
        countries={"CHN": "China"},
        batch_id="batch",
        revision=None,
        retrieved="2026-03-05T10:00:00Z",
    )


def result(data):
    return json.loads(
        json.dumps(handle(data, {"country": "CHN", "year": "2025"}), allow_nan=False)
    )


def test_same_direction_wider_gap_and_release_times():
    data = batch()
    data.rows[1]["release_time"] = data.rows[1]["retrieval_time"]
    data.rows.reverse()
    out = result(data)
    assert out["changes"] == {"headline": -1, "youth": -0.5, "gap": 0.5}
    assert out["direction"] == "same"
    assert out["gaps"] == [6, 6.5]
    assert out["unit"] == "percentage_points"
    assert out["revision"] is None
    assert len(out["inputs"]) == 4
    assert out["inputs"][0]["publication"].startswith("2026-03-05T08")
    assert out["inputs"][1]["publication"] is None
    assert out["inputs"][2]["evidence_label"] == "synthetic"


def test_latest_pair_requires_two_adjacent_admitted_years_and_keeps_requested_year():
    data = batch()
    data.rows.extend([
        {**r, "period": f"{year}-01-01"}
        for year in (2026, 2028)
        for r in (data.rows[1], data.rows[3])
    ])
    original = result(data)
    assert original["year"] == 2025 and original["latest_year"] == 2026
    assert original["inputs"][1]["period"] == "2025-01-01"
    missing = handle(data, {"country": "CHN", "year": "2028"})
    assert missing["latest_year"] == 2026 and missing["issues"] and "inputs" not in missing
    data.rows[5]["vintage"] = "2026-03-04"
    assert result(data)["latest_year"] == 2025
    data.rows[3]["value"] = None
    assert result(data)["latest_year"] is None


def test_latest_pair_skips_conflicting_versions_without_filling_missing_years():
    data = batch()
    data.rows.append({**data.rows[1], "value": 99})
    assert result(data)["latest_year"] is None


def test_direction_before_rounding_and_no_floating_point_drift():
    out = result(batch((5, 4.99999999, 6, 6.00000001)))
    assert out["direction"] == "opposite"
    assert out["changes"]["gap"] == 2e-8
    assert result(batch((5, 5, 6, 5)))["direction"] == "flat"
    assert result(batch((4.1, 4.2, 12.5, 12.6)))["changes"]["gap"] == 0


def test_same_direction_rise_can_reduce_a_signed_gap():
    out = result(batch((7, 9, 6, 7)))
    assert out["direction"] == "same"
    assert out["gaps"] == [-1, -2]
    assert out["changes"] == {"headline": 2, "youth": 1, "gap": -1}


@pytest.mark.parametrize(
    ("patch", "reason"),
    [
        ({"country_iso3": "USA"}, "missing"),
        ({"period": "2023-01-01"}, "missing"),
        ({"value": None}, "missing"),
        ({"value": float("nan")}, "value"),
        ({"batch_id": "other"}, "batch"),
        ({"unit": "fraction"}, "unit"),
        ({"frequency": "monthly"}, "frequency"),
        ({"source": {"system": "fred", "code": "UNRATE"}}, "source"),
        ({"vintage": "2026-03-06"}, "vintage"),
        ({"vintage": None}, "conflict"),
    ],
)
def test_no_partial_arithmetic(patch, reason):
    data = batch()
    data.rows[2].update(patch)
    out = result(data)
    assert any(
        i["reason"] == reason
        and i["period"] == "2024-01-01"
        and i["indicator_id"] == YOUTH
        for i in out["issues"]
    )
    assert not {"changes", "direction", "gaps", "inputs"} & out.keys()
    if reason == "vintage":
        assert len(out["available_inputs"]) == 4
    else:
        assert all(
            (r["indicator_id"], r["period"]) != (YOUTH, "2024-01-01")
            for r in out["available_inputs"]
        )


def test_unmatched_latest_year_exposes_only_selected_original_values():
    data = batch()
    data.rows.append({**data.rows[1], "period": "2026-01-01", "value": 0})
    out = handle(data, {"country": "CHN", "year": "2026"})
    assert out["latest_year"] == 2025
    assert [
        (r["indicator_id"], r["period"], r["value"]) for r in out["available_inputs"]
    ] == [
        (HEADLINE, "2025-01-01", 5),
        (HEADLINE, "2026-01-01", 0),
        (YOUTH, "2025-01-01", 11.5),
    ]
    empty = handle(data, {"country": "CHN", "year": "2030"})
    assert not empty["available_inputs"]
    assert len(empty["issues"]) == 4


def test_revision_conflict_and_no_older_substitution():
    data = batch()
    data.rows.append({**data.rows[0], "value": 8})
    assert result(data)["issues"][0]["reason"] == "conflict"
    data.rows[-1]["vintage"] = "2026-03-06"
    assert result(data)["issues"][0]["reason"] == "vintage"


@pytest.mark.parametrize(
    "params",
    [
        {"country": "USA", "year": "2025"},
        {"country": "CHN", "year": "25"},
        {"country": "CHN"},
    ],
)
def test_bad_params(params):
    with pytest.raises(ValueError):
        handle(batch(), params)
