"""Guard the chronological screen independently of sources and rendering."""

from random import Random

import pytest

from web import insight_screen
from web.insight_screen import screen, unusual


def panel():
    rng = Random(81)
    lag = 1
    rows = []
    for y in range(1980, 2021):
        growth = rng.gauss(2, 1)
        rows.append(
            {
                "year": y,
                "delta": -growth + rng.gauss(0, 0.12),
                "growth": growth,
                "lag_growth": lag,
                "inflation": rng.gauss(1, 1),
            }
        )
        lag = growth
    return rows


def test_chronological_holdout_gap_reversal_and_coverage():
    rows = panel()
    result = screen(rows, 1980, 2020)
    first = result["candidates"][0]
    assert first["status"] == "stable" and len(result["candidates"]) == 3
    assert [w["n"] for w in first["windows"]] == [21, 19]
    assert screen(rows, 1980, 1981)["candidates"][0]["status"] == "short"
    assert screen(rows[5:], 1980, 2020)["candidates"][0]["status"] == "coverage"
    rows[21]["delta"] = 1e8
    assert screen(rows, 1980, 2020)["candidates"][0] == first
    for r in rows[22:]:
        r["delta"] *= -1
    after = screen(rows, 1980, 2020)["candidates"][0]
    assert after["status"] == "reversal"
    assert after["windows"][0] == first["windows"][0]


def test_trend_and_unusual_years():
    rows = panel()
    for r in rows:
        r["growth"] = r["year"]
    assert screen(rows, 1980, 2020)["candidates"][0]["status"] == "trend"
    rows[-1]["delta"] = 100
    assert 2020 in unusual(rows)
    assert unusual(rows[:-1]) == unusual(rows)[:-1]


def test_collinearity_keeps_all_candidates_and_actual_counts():
    rows = panel()
    for row in rows:
        row["inflation"] = 2 * row["growth"]
    result = screen(rows, 1980, 2020)
    assert len(result["candidates"]) == 3
    assert result["candidates"][0]["status"] == "collinear"
    assert [w["n"] for w in result["candidates"][0]["windows"]] == [21, 19]


@pytest.mark.parametrize(
    ("estimate", "reason"),
    [(0.25, "direction"), (0, "direction"), (-0.49, "magnitude"), (None, "unavailable")],
)
def test_sensitivity_reports_first_failed_pair_only(monkeypatch, estimate, reason):
    rows = panel()
    attempts = []

    def refit(sample, terms):
        missing = [r["year"] for r in rows[:21] if r not in sample]
        attempts.append(missing)
        # Values exactly at either cutoff must still pass.
        value = {(): -1, (1980, 1981): -0.5, (1981, 1982): -1.5}.get(
            tuple(missing), estimate
        )
        if value is None:
            return None, "collinear"
        return {"estimate": value, "se": 0.1}, "ok"

    monkeypatch.setattr(insight_screen, "_term", refit)
    result = insight_screen._candidate(
        insight_screen.CANDIDATES[0], [(rows[:21], 21), (rows[22:], 19)]
    )
    first, later = result["windows"]
    assert result["status"] == "sensitive"
    assert attempts == [[], [1980, 1981], [1981, 1982], [1982, 1983]]
    assert first["n"] == 21 and first["estimate"] == -1
    assert first["sensitivity"] == {
        "omitted": [1982, 1983],
        "n": 19,
        "estimate": estimate,
        "reason": reason,
    }
    assert later == {"n": 19}


@pytest.mark.parametrize("year", [2009, 2020])
def test_later_refit_has_no_invented_successor(monkeypatch, year):
    rows = [r for r in panel() if r["year"] != 2010]

    def refit(sample, terms):
        # Trigger only when this observation alone is omitted.
        fail = len(sample) == 17 and all(r["year"] != year for r in sample)
        return {"estimate": 1 if fail else -1, "se": 0.1}, "ok"

    monkeypatch.setattr(insight_screen, "_term", refit)
    first, later = screen(rows, 1980, 2020)["candidates"][0]["windows"]
    assert "sensitivity" not in first
    assert later["sensitivity"]["omitted"] == [year]
    assert later["n"] == 18 and later["sensitivity"]["n"] == 17
    assert len(rows) == 40
