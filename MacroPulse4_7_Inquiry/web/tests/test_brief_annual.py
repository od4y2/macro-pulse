"""Arithmetic and coverage boundaries specific to the annual briefing notes."""

from math import prod

from web.brief_annual import annual, _trade, _series


def _values(note):
    return {row["subject"]: dict(row["points"]) for row in note["series"]}


def test_missing_trade_does_not_hide_tax_or_imply_zero_debt():
    notes = annual("CHN", True)
    trade = notes["trade"]
    assert {s["source"] for s in trade["series"]} == {"IMF · WEO · TX_RPCH", "IMF · WEO · TM_RPCH"}
    assert "+7.64 个百分点" in trade["finding"]
    missing = _trade({k: _series("ZZZ", k, True) for k in ("imports","exports")},True)
    assert missing["series"] == []
    assert "暂不能判断" in missing["finding"]
    tax = notes["fiscal"]
    assert _values(tax).keys() == {"taxShare", "revenue"}
    assert "-0.62 个百分点" in tax["finding"]
    assert "-4.30%" in tax["context"]


def test_tax_gap_breaks_comparison_and_debt_keeps_own_year():
    tax = annual("IND", False)["fiscal"]
    values = _values(tax)
    assert list(values["taxShare"]) == ["2022"]
    assert "Missing 2021" in tax["finding"]
    assert "2018" in tax["context"] and max(values["debt"]) == "2018"


def test_japan_contributions_from_annual_settlements_only():
    tax = annual("JPN", True)["fiscal"]
    assert {r["source"] for r in tax["series"]} == {"MOF"}
    values = _values(tax)
    changes = {k: v["2025"] - v["2024"] for k, v in values.items()}
    assert "个人所得税" in tax["finding"] and "4,047,938" in tax["finding"]
    residual = changes.pop("revenue") - sum(changes.values())
    assert f"{residual:+,}" in tax["context"]


def test_short_and_compounded_trade_rankings_can_disagree():
    trade = annual("BRA", False)["trade"]
    data = _values(trade)
    assert "+1.69 pp" in trade["finding"]
    assert "trailed" in trade["context"]
    for rates in data.values():
        cumulative = 100 * (prod(1 + rates[y] / 100 for y in ("2023", "2024", "2025")) - 1)
        assert f"{cumulative:+.2f}%" in trade["context"]


def test_total_and_per_person_changes_choose_same_year():
    note = annual("MEX", True)["population"]
    data = _values(note)
    assert "人口增长，总产出跟上了吗" in note["title"]

    def output(year):
        return data["perCapita"][year] * data["population"][year]

    change = (output("2025") / output("2024") - 1) * 100
    assert f"{change:+.2f}%" in note["context"]
    assert "2024 年粗出生率" in note["limit"] and "2025 年总人口" in note["finding"]


def test_insufficient_evidence_without_country_results():
    assert all(not note["series"] for note in annual("ZZZ", False).values())
