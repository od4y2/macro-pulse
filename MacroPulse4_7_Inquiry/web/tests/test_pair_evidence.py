"""Pair-level evidence must be reproducible without fetching new data."""

import json
from base64 import b64decode
from dataclasses import replace
from pathlib import Path
from random import Random

import pytest

from macropulse.analysis.pair_evidence import growth_pace, refit, view_evidence
from scripts.verify_research import verify
from web import review
from web.tests.test_research_web import row, study

pytest_plugins = ["web.tests.test_research_web"]


def checked(data, view="all"):
    raw = b64decode(data["downloads"]["research.zip"])
    result = review.inspect(raw, report=True, view=view)
    assert result["run"]["sources"] == data["sources"]
    assert result["run"]["evidence"] == data["evidence"]
    assert result["run"]["sample_id"] == data["sampleId"]
    assert "pair-reading/2" in result["html"]
    return result["html"]


def test_visible_exceptions_and_first_sensitive_year(batch):
    fixture = json.loads(Path(__file__).with_name("mp313.json").read_text())
    batch.rows = [
        r
        for year, x, y in fixture["fixtures"]["china"]["rows"]
        for r in (row("unemployment_rate", year, x), row("cpi_inflation", year, y))
    ]
    data = study(batch)
    for view, n, count in (("all", 35, 10), ("marked", 32, 13), ("later", 30, None)):
        entry = data["evidence"][view]
        html = checked(data, view)
        assert entry["n"] == n and entry["full"] == 35
        assert entry["synthetic"] and "合成数据练习" in html
        assert "完整样本及原始精度" in html
        points = [p for p in data["points"] if p["y_period"] not in entry["removed"]]
        assert len(points) == n
        table = html.split('<details class="records">')[1].split("</details>")[0]
        assert table.count("<td>USA</td>") == n
        assert not any(date in table for date in entry["removed"])
        if count is None:
            assert entry["opposite"] is entry["sensitivity"] is None
            assert "与图中总体方向相反的配对" not in html
            continue
        mx = sum(p["x_value"] for p in points) / n
        my = sum(p["y_value"] for p in points) / n
        expected = [
            p["y_period"]
            for p in points
            if (p["x_value"] - mx) * (p["y_value"] - my) > 0
        ]
        assert entry["opposite"] == expected and len(expected) == count
        assert f"配对 {count}/{n} 组" in html
        if view == "marked":
            assert entry["sensitivity"] == {
                "years": [1992],
                "n": 31,
                "r": pytest.approx(-0.05826732582),
            }
            assert "试删 1992 年，n = 32 → 31，r = -0.209 → -0.058" in html
            assert [p[:4] for p in entry["removed"]] == ["1993", "1994", "1995"]
        else:
            assert entry["sensitivity"] is None
            assert entry["outliers"][0]["year"] == 2002
            assert "2002 年 X = 4.24" in html


@pytest.mark.parametrize("axis", ["x", "y"])
def test_mixed_coverage_by_calendar_leg(batch, axis):
    batch.rows += [
        {
            **row("policy_rate", year, year % 7 + month / 10),
            "period": f"{year}-{month:02d}-01",
            "source": {"system": "fred", "role": "primary", "code": "FEDFUNDS"},
        }
        for year in range(1995, 2006)
        if year != 2000
        for month in range(1, 4 if year == 1997 else 13)
    ]
    data = study(batch, **{axis: "policy_rate"}, annual="1", lag="1")
    summary = data["evidence"]["all"]
    assert summary["gaps"] == [2001 if axis == "x" else 2000]
    assert not summary["complete"]
    (leg,) = summary["aggregation"]
    assert leg["axis"] == axis and leg["size"] == 12
    assert all(
        m["country"] == "USA"
        and m["year"] != "2000"
        and m["count"] == (3 if m["year"] == "1997" else 12)
        for m in leg["members"]
    )
    assert all(
        int(p["y_period"][:4]) - int(p["x_period"][:4]) == 1 for p in data["points"]
    )
    for view, detail in data["evidence"].items():
        assert len(detail["aggregation"][0]["members"]) == detail["n"]
        report = checked(data, view)
        assert "跨国比较页要求每年 12 个月齐全" in report
        assert "fred / FEDFUNDS" in report
        if view == "all":
            assert "1997 (3/12)" in report


def test_true_gaps_and_zero_mad_do_not_become_changes_or_anomalies(batch):
    data = study(batch, ty="pp_change")
    assert data["evidence"]["all"]["gaps"] == [2007, 2008]
    for p in batch.rows:
        if p["indicator_id"] == "unemployment_rate":
            p["value"] = 5 if p["period"] < "2024" else 40
    entry = study(batch)["evidence"]["all"]
    assert not any(e["axis"] == "x" for e in entry["outliers"])


def test_consecutive_growth_groups_require_three_years_each(batch):
    growth = dict(enumerate([1, 3, 1, 3, 2, 2, 1, 0, -1], 2000))
    unemployment = {year: year % 4 for year in growth}
    pace = growth_pace(growth, unemployment)
    assert pace["steady"] == {"years": [2001, 2003, 2005], "mean": 1}
    assert pace["slower"] == {
        "years": [2002, 2004, 2006],
        "mean": pytest.approx(-1 / 3),
    }
    assert pace["nonpositive"] == [2007, 2008] and pace["unmatched"] == [2000]
    batch.rows = [
        r
        for y in growth
        for r in (
            row("gdp_real_growth", y, growth[y]),
            row("unemployment_rate", y, unemployment[y]),
        )
    ]
    for x, y in (
        ("gdp_real_growth", "unemployment_rate"),
        ("unemployment_rate", "gdp_real_growth"),
    ):
        data = study(batch, x=x, y=y)
        assert data["evidence"]["all"]["pace"] == pace
        assert "零增长或负增长 2 年" in checked(data)
        assert study(batch, x=x, y=y, lag="1")["evidence"]["all"]["pace"] is None
    missing = growth_pace(growth, {**unemployment, 2003: None})
    assert missing["steady"]["mean"] is missing["slower"]["mean"] is None
    assert missing["unmatched"] == [2000, 2003, 2004]
    assert growth_pace({2000: 1, 2002: 2}, unemployment) is None


def test_source_and_version_only_use_public_identifiers(batch):
    batch.code_sha = "12ab34cd" * 5
    for p in batch.rows:
        p["source"]["url"] = "https://example.invalid/PRIVATE-DRAFT"
    data = study(batch)
    report = checked(data)
    assert batch.code_sha in report
    assert "PRIVATE-DRAFT" not in report
    assert "PRIVATE-DRAFT" not in str(data["sources"])


@pytest.mark.parametrize("delta", [False, True])
def test_first_trigger_agrees_with_independent_annual_refits(batch, delta):
    data = study(batch, ty="pp_change" if delta else "level")
    run = verify(review._Upload(b64decode(data["downloads"]["research.zip"])))
    rng = Random(347)
    cases = 0
    for _ in range(60):
        pts = [
            replace(p, x_value=rng.uniform(-3, 3), y_value=rng.uniform(-3, 3))
            for p in run.sample.points
            if rng.random() < 0.75
        ]
        fit = refit(pts)
        if fit.n < 5 or abs(fit.pearson_r) < 0.1:
            continue
        cases += 1
        expected = None
        for p in pts:
            year = int(p.y_period[:4])
            excluded = [
                int(q.y_period[:4])
                for q in pts
                if year <= int(q.y_period[:4]) <= year + int(delta)
            ]
            other = refit([q for q in pts if int(q.y_period[:4]) not in excluded])
            r = other.pearson_r
            if r is None or abs(r - fit.pearson_r) > abs(fit.pearson_r) / 2:
                expected = {"years": excluded, "n": other.n, "r": r}
                break
        assert view_evidence(run.sample, pts, fit)["sensitivity"] == expected
    assert cases >= 25
