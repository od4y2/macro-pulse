"""Public, isolated ILO examples. The fixture has no network or user storage."""

from copy import deepcopy

import pytest

from web import employment, labor
from web.tests.test_labor_web import batch


def test_latest_uses_a_complete_pair_and_leaves_explicit_years_alone():
    data = batch()
    data.rows.append(dict(data.rows[1], period="2026-01-01"))
    auto = {"country": "CHN", "year": "latest"}
    assert labor.handle(data, auto) == labor.handle(data, dict(auto, year="2025"))
    assert labor.handle(data, dict(auto, year="2026"))["issues"]
    data.rows.pop(2)
    result = labor.handle(data, auto)
    assert result["latest_year"] is None and result["available_inputs"]
    assert "changes" not in result


def sample():
    data = batch()
    data.rows = [
        dict(data.rows[0], period=f"{year}-01-01", value=value, evidence_label="real")
        for year, value in [(2022, 4.98), (2023, 4.67), (2024, 4.59), (2025, 4.615)]
    ]
    return data


def shares(data, key="check", start="2022", end="2025"):
    return labor.handle(data, {"country": "CHN", "share": key, "from": start, "through": end})["rows"]


def test_lookup_with_no_youth_data_and_counterexample():
    data = sample()
    rows = shares(data)
    assert [r["year"] for r in rows if r.get("decline")] == [2023, 2024]
    assert [r["year"] for r in rows if r.get("exception")] == [2024]
    assert [(r["u"], r["p"], r["e"]) for r in rows[1:3]] == [
        (4.67, 65.83, 62.756), (4.59, 64.91, 61.931)
    ]
    data.rows[2]["value"] = 4.58
    assert shares(data, "p", "2024", "2024")[0]["p"] == 64.91
    rows = shares(data)
    assert [r.get("issue") for r in rows] == [None, None, "revision", "revision"]
    assert "exception" not in rows[-2] and "decline" not in rows[-1]


def test_single_value_does_not_require_all_series(monkeypatch):
    data = sample()
    source = deepcopy(employment.supplement())
    monkeypatch.setattr(employment, "supplement", lambda: source)
    source["series"]["e"]["CHN"]["2024"] = 69
    assert shares(data)[2]["issue"] == "identity"
    del source["series"]["e"]["CHN"]["2024"]
    assert shares(data, "p")[2]["p"] == 64.91
    assert shares(data)[2]["issue"] == "missing"
    assert "decline" not in shares(data)[3]
    assert "p" not in shares(data, "p", "2026", "2026")[0]
    for params in ({"share": "x"}, {"share": "p", "year": "2024"}, {"share": "e", "through": "2023"}):
        with pytest.raises(ValueError):
            labor.handle(data, dict(params, country="CHN"))
