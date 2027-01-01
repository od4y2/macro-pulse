"""Deterministic briefing questions, using isolated observation fixtures only."""

from types import SimpleNamespace

from web.brief_core import ACCOUNT, CPI, GDP, JOB, PAY, RATE, YOUTH, core
from web.tests.test_research_web import row


def _observed(key, year, value, month=1):
    r = row(key, year, value, vintage="2026-12-01")
    r.update(evidence_label="real", period=f"{year}-{month:02}-01")
    if key == RATE:
        r["source"]["system"] = "bis"
    return r


def _topics(rows, zh=True):
    batch = SimpleNamespace(
        countries={"USA"},
        rows=rows,
        batch_id="fixture",
        retrieved="2026-12-21T09:00:00+00:00",
    )
    return core(batch, "USA", zh)


def test_cpi_keeps_own_last_year_and_growth_rebound_need_not_recover_level():
    topics = _topics(
        [
            _observed(GDP, 2023, -10),
            _observed(GDP, 2024, -5),
            _observed(GDP, 2025, 5),
            _observed(CPI, 2023, 10),
            _observed(CPI, 2024, 2),
            _observed(CPI, 2025, None),
        ]
    )
    g, c = topics["growth"], topics["prices"]
    assert "89.775" in g["context"] and "低于" in g["context"]
    assert "2024" in c["finding"] and "2025" not in c["finding"]
    assert "102" in c["finding"] and "112.2" in c["context"]


def test_mixed_vintages_disclosed_and_latest_missing_cell_blocks_chaining():
    previous = _observed(GDP, 2024, 4.9583)
    r = _observed(GDP, 2025, 4.9599)
    r["vintage"] = "2026-11-01"
    report = _topics([previous, r], False)["growth"]
    assert "0.0016 pp" in report["finding"]
    assert "2026-11-01" in report["series"][0]["version"]
    assert "2026-12-01" in report["series"][0]["version"]
    missing = _observed(GDP, 2024, None)
    previous["vintage"] = "2026-11-01"
    result = _topics([previous, missing, r, _observed(GDP, 2023, 1)])["growth"]
    assert result["series"][0]["points"] == [["2025", 4.9599]]
    assert "暂不判断" in result["finding"]


def test_historical_policy_series_and_same_endpoints_keep_intermediate_moves():
    series = [_observed(RATE, 1997, 3, 12)] + [
        _observed(RATE, 1998, 2.75 if m == 11 else 3, m) for m in range(1, 13)
    ]
    data = _topics(series)["rates"]
    assert "历史" in data["finding"] and "25 个基点" in data["finding"]
    assert "首尾相同" in data["context"] and "2.75%" in data["context"]
    assert len(data["series"][0]["points"]) == 13
    gap = _topics(series[:-2] + series[-1:], False)["rates"]
    assert "month is missing" in gap["finding"] and "unavailable" in gap["context"]


def test_survey_uses_common_wave_and_keeps_unmatched_observation_separate():
    data = _topics(
        [
            _observed(PAY, 2017, 60),
            _observed(PAY, 2021, 81),
            _observed(ACCOUNT, 2017, 74),
            _observed(ACCOUNT, 2021, 90),
            _observed(ACCOUNT, 2024, 99),
        ]
    )["structure"]
    assert "2021" in data["finding"] and "9 个百分点" in data["finding"]
    assert "下降 5 个百分点" in data["context"] and "2024" in data["context"]
    assert data["series"][1]["points"][-1] == ["2024", 99]


def test_jobs_locates_latest_counterexample_and_rejects_synthetic_tail():
    data = _topics(
        [
            _observed(JOB, 2022, 4),
            _observed(JOB, 2023, 3),
            _observed(JOB, 2024, 2),
            _observed(YOUTH, 2022, 12),
            _observed(YOUTH, 2023, 13),
            _observed(YOUTH, 2024, 12),
            row(YOUTH, 2025, 50),
            row(JOB, 2025, 4),
        ],
        False,
    )["jobs"]
    assert "2024" in data["finding"] and "10 pp" in data["finding"]
    assert "2023" in data["context"] and "down 1 pp" in data["context"]
    assert "up 1 pp" in data["context"]


def test_bilingual_reports_share_a_single_revision_selection(monkeypatch):
    from unittest.mock import Mock

    from web import brief_core

    batch = SimpleNamespace(
        countries={"USA"},
        rows=[_observed(GDP, 2022, 2), _observed(GDP, 2023, 3)],
        batch_id="fixture",
        retrieved="2026-12-21T09:00:00+00:00",
    )
    audit = Mock(wraps=brief_core._eligible)
    monkeypatch.setattr(brief_core, "_eligible", audit)
    cn, en = brief_core.bilingual_core(batch, "USA")
    audit.assert_called_once_with(batch, "USA", None)
    assert cn["growth"]["title"] != en["growth"]["title"]
    assert cn["growth"]["series"][0]["points"] == en["growth"]["series"][0]["points"]
