from copy import deepcopy
from math import sqrt

import pytest

from macropulse.analysis.policy import _evaluate, demonstration


def test_clean_fixture_and_independent_region_uncertainty():
    result = demonstration("clean")
    assert result["schema"] == "mp-policy-demo-1" and result["synthetic"] is True
    assert result["status"] == "estimated" and result["reasons"] == []
    assert result["treated"] == result["controls"] == 12
    assert len(result["panel"]) == 24 * 6
    assert result["series"][0] == {"period": -3, "treated": 53.75, "control": 49.75}
    assert result["series"][-1] == {"period": 2, "treated": 61.75, "control": 54.75}
    # Arithmetic progression with step .1 has sample variance 13/100.
    se = sqrt(2 * (13 / 100) / 12)
    assert result["primary"] == pytest.approx(
        {"treated": 5, "control": 2, "estimate": 3, "se": se}
    )
    assert result["alternative"] == pytest.approx(
        {"treated": 6, "control": 3, "estimate": 3, "se": se}
    )
    assert result["placebo"] == pytest.approx(
        {"treated": 1, "control": 1, "estimate": 0, "se": 0}
    )
    assert [item["estimate"] for item in result["pretrend"]] == pytest.approx([0, 0])
    assert "p" not in result["primary"]


def test_independent_unequal_changes_and_pretrend_failure():
    panel = demonstration("clean")["panel"]
    for row in panel:
        i = int(row["region"].rsplit("-", 1)[1])
        treated = row["group"] == "treated"
        profile = [53, 54, 55, 58, 60, 62] if treated else [48, 49, 50, 51, 52, 53]
        shift = (1 if treated else 2) * (1 if i <= 6 else -1)
        row["value"] = profile[row["period"] + 3] + (shift if row["period"] >= 0 else 0)
    result = _evaluate(panel, "clean")
    assert result["status"] == "estimated"
    for field in ("primary", "alternative"):
        assert result[field]["estimate"] == pytest.approx(3)
        assert result[field]["se"] == pytest.approx(sqrt(5 / 11))
    for row in panel:
        if row["group"] == "treated" and row["period"] in {-3, -2}:
            row["value"] += -1 - row["period"]
    result = _evaluate(panel, "clean")
    assert (
        result["status"] == "descriptive"
        and "nonparallel_pretrend" in result["reasons"]
    )
    assert result["primary"] is result["alternative"] is None
    assert result["placebo"]["estimate"] == pytest.approx(-1)
    assert [item["estimate"] for item in result["pretrend"]] == pytest.approx([2, 1])


@pytest.mark.parametrize(
    ("scenario", "reason"),
    [
        ("contaminated", "control_adoption"),
        ("missing", "no_controls"),
        ("staggered", "staggered_adoption"),
        ("few", "too_few_regions"),
        ("shock", "concurrent_shock"),
        ("anticipation", "anticipation"),
        ("spillover", "spillover"),
        ("incomplete", "missing_outcome"),
    ],
)
def test_compromised_designs_are_descriptive(scenario, reason):
    result = demonstration(scenario)
    assert result["scenario"] == scenario and result["status"] == "descriptive"
    assert reason in result["reasons"]
    assert result["primary"] is result["alternative"] is result["placebo"] is None
    assert len(result["series"]) == 6


def test_design_cannot_be_repaired_by_duplicate_rows_or_cross_group_regions():
    panel = demonstration("clean")["panel"]
    duplicated = [panel[0], *panel[:-1]]
    result = _evaluate(duplicated, "clean")
    assert {"duplicate_region_period", "incomplete_panel"} <= set(result["reasons"])
    assert result["status"] == "descriptive" and result["primary"] is None

    overlap = deepcopy(panel)
    for row in overlap:
        if row["region"] == "synthetic-control-01":
            row["region"] = "synthetic-treated-01"
    result = _evaluate(overlap, "clean")
    assert "inconsistent_region" in result["reasons"]
    assert result["treated"] == result["controls"] == 11
    assert result["primary"] is None


def test_no_controls_mixed_units_and_late_contamination():
    panel = demonstration("clean")["panel"]
    result = _evaluate([row for row in panel if row["group"] == "treated"], "clean")
    assert {"no_controls", "too_few_regions"} <= set(result["reasons"])
    assert all(item["control"] is None for item in result["series"])
    assert result["primary"] is None

    mixed = deepcopy(panel)
    mixed[-1]["unit"] = "ratio"
    result = _evaluate(mixed, "clean")
    assert "mixed_units" in result["reasons"] and result["primary"] is None

    for row in panel:
        if row["region"] == "synthetic-control-12":
            row["adoption"] = 2
    result = _evaluate(panel, "clean")
    assert "control_adoption" in result["reasons"] and result["primary"] is None


def test_only_closed_synthetic_contract():
    with pytest.raises(ValueError, match="Unknown synthetic"):
        demonstration("real-policy")
    panel = demonstration("clean")["panel"]
    panel[0]["synthetic"] = False
    with pytest.raises(ValueError, match="synthetic demonstration"):
        _evaluate(panel, "clean")


def test_roster_and_explicit_exposure_on_every_row():
    rows = demonstration("clean")["panel"]
    assert _evaluate(rows[6:], "clean")["primary"] is None
    for pos, key, value in (
        (72, "adoption", None),
        (0, "adoption", False),
        (0, "anticipation", 0),
    ):
        panel = deepcopy(rows)
        if value is None:
            del panel[pos][key]
        else:
            panel[pos][key] = value
        assert _evaluate(panel, "clean")["primary"] is None
