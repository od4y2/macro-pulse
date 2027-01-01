"""Gaps and rejected observations specific to the raw-window research preset."""

from types import SimpleNamespace

import pytest

from web.okun import handle
from web.tests.test_research_web import CAT, row

G, U = "gdp_real_growth", "unemployment_rate"


def panel(years=range(2014, 2026)):
    return SimpleNamespace(
        batch_id="synthetic",
        countries={"USA", "CHN"},
        meta={k: {"unit": CAT[k].unit, "frequency": "annual"} for k in (G, U)},
        rows=[
            record for y in years for record in (row(G, y, y % 5), row(U, y, 4 + y % 3))
        ],
    )


def study(data, **params):
    return handle(
        data, {"view": "research", "country": "USA", "okun": "preview", **params}
    )


def test_raw_window_before_transformation_and_vintage_selection():
    data = panel()
    data.rows += [
        row(U, 2014, 20),  # Conflicting values outside the selected window.
        row(U, 2015, 8, vintage="2025-03-01", release="2025-02-22T00:00:00Z"),
        {**row(U, 2015, 10), "country_iso3": "CHN"},
    ]
    answer = study(data, start="2015", end="2025")
    assert answer["n"] == 10 and answer["reason"] == "short"
    assert answer["excluded"] == [{"year": 2015, "reasons": ["boundary"]}]
    assert answer["rows"][0] == {
        "year": 2016,
        "u": 4,
        "previous": 8,
        "g": 1,
        "change": -4,
        "lag": 0,
    }
    assert answer["sources"][1]["observations"][0] == {
        "year": 2015,
        "vintage": "2025-03-01",
        "version": "2025-03-01",
        "publication": "2025-02-22T00:00:00+00:00",
    }
    assert answer["status"] == "preview" and answer["diagnostics"] is None
    assert study(data)["reason"] == "conflict"
    assert study(data, country="CHN")["reason"] == "no_pairs"


def test_missing_outcome_breaks_two_changes_and_missing_growth_one():
    data = panel()
    data.rows = [
        r
        for r in data.rows
        if not (r["period"].startswith("2018") and r["indicator_id"] == U)
    ]
    for r in data.rows:
        if r["period"].startswith("2022") and r["indicator_id"] == G:
            r.update(value=None, missing_reason="absent")
    answer = study(data)
    assert answer["gaps"] == [2018, 2019, 2022]
    assert answer["excluded"][1:] == [
        {"year": 2018, "reasons": ["unemployment"]},
        {"year": 2019, "reasons": ["previous"]},
        {"year": 2022, "reasons": ["growth"]},
    ]
    assert answer["rows"][-3]["lag"] is None


@pytest.mark.parametrize(
    "patch",
    [
        {"source": row("youth_unemployment_rate", 2014, 1)["source"]},
        {"frequency": "monthly", "source": {"system": "fred", "code": "UNRATE"}},
        {"value": float("nan")},
        {"value": True},
    ],
)
def test_bad_outcome_cannot_enter_raw_sample(patch):
    data = panel()
    data.rows[1].update(patch)
    answer = study(data)
    assert answer["reason"] == "admission" and answer["rows"] == []


@pytest.mark.parametrize(
    "params",
    [
        {"start": "2015"},
        {"start": "2025", "end": "2015"},
        {"y": "youth_unemployment_rate"},
    ],
)
def test_malformed_window_and_indicator_overrides_are_not_ignored(params):
    with pytest.raises(ValueError):
        study(panel(), **params)
