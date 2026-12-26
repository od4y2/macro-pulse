from web.tests.test_comparison_web import compare, fixture, sample


def test_different_adjustments_remain_visible_for_audit():
    rows = [sample("USA", 2025, 2), sample("BRA", 2025, 3)]
    rows[1]["seasonal_adjustment"] = "seasonally_adjusted"
    matrix = compare(fixture(*rows))
    assert len(set(matrix["adjustments"])) == 2
    assert matrix["cells"][1][0]["value"] == 3
