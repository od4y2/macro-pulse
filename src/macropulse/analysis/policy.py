"""A fixed synthetic policy panel. This module does not estimate real policies."""

from collections import defaultdict
from math import isclose, isfinite, sqrt
from statistics import fmean, variance

_PERIODS = (-3, -2, -1, 0, 1, 2)
_PRE = (-3, -2, -1)
_POST = (0, 1, 2)
_GROUPS = ("treated", "control")
_MIN_REGIONS = 8
_SCENARIOS = {
    "clean",
    "contaminated",
    "missing",
    "staggered",
    "few",
    "shock",
    "anticipation",
    "spillover",
    "incomplete",
}
_METADATA = ("group", "adoption", "anticipation", "shock", "spillover")


def _panel(scenario):
    rows = []
    for group in _GROUPS:
        treated = group == "treated"
        if scenario == "missing" and not treated:
            continue
        for i in range(3 if scenario == "few" else 12):
            contaminated = scenario == "contaminated" and not treated and i == 0
            delayed = scenario == "staggered" and treated and i >= 6
            adoption = int(delayed) if treated or contaminated else None
            for period in _PERIODS:
                anticipation = scenario == "anticipation" and treated
                shock = scenario == "shock" and treated
                spillover = scenario == "spillover" and not treated and i < 6
                value = (
                    50
                    + i / 2
                    + 4 * treated
                    + period
                    + (3 if adoption is not None and period >= adoption else 0)
                    + ((i - 5.5) / 10 if period >= 0 else 0)
                    + (2 if anticipation and period == -1 else 0)
                    + (2 if shock and period >= 0 else 0)
                    + (1 if spillover and period >= 0 else 0)
                )
                rows.append(
                    {
                        "region": f"synthetic-{group}-{i + 1:02d}",
                        "group": group,
                        "period": period,
                        "value": None
                        if scenario == "incomplete"
                        and treated
                        and i == 0
                        and period == 1
                        else value,
                        "unit": "percent",
                        "adoption": adoption,
                        "synthetic": True,
                        "anticipation": anticipation,
                        "shock": shock,
                        "spillover": spillover,
                    }
                )
    return rows


def _value(row):
    value = row.get("value")
    return (
        value
        if type(value) in (int, float) and 0 <= value <= 100 and isfinite(value)
        else None
    )


def _region_change(regions, after, before):
    return [
        fmean(observations[period]["value"] for period in after)
        - fmean(observations[period]["value"] for period in before)
        for observations in regions
    ]


def _contrast(groups, after, before):
    treated, control = (
        _region_change(groups[group], after, before) for group in _GROUPS
    )
    a, b = fmean(treated), fmean(control)
    return {
        "treated": a,
        "control": b,
        "estimate": a - b,
        "se": sqrt(variance(treated) / len(treated) + variance(control) / len(control)),
    }


def _evaluate(panel, scenario):
    """Check design metadata before using the balanced set of synthetic regions."""
    if any(
        row.get("synthetic") is not True
        or not isinstance(row.get("region"), str)
        or not row["region"].startswith("synthetic-")
        for row in panel
    ):
        raise ValueError("A synthetic demonstration panel is required.")

    reasons = []
    by_region = defaultdict(dict)
    disputed = set()
    design = {}
    for row in panel:
        group, region, period = row.get("group"), row["region"], row.get("period")
        attributes = tuple(row.get(field) for field in _METADATA)
        if group not in _GROUPS or type(period) is not int or period not in _PERIODS:
            reasons.append("invalid_panel")
            continue
        if (
            "adoption" not in row
            or (row["adoption"] is not None and type(row["adoption"]) is not int)
            or any(type(row.get(k)) is not bool for k in _METADATA[2:])
        ):
            reasons.append("invalid_panel")
        if region in design and design[region] != attributes:
            disputed.add(region)
            reasons.append("inconsistent_region")
        design[region] = attributes
        if period in by_region[region]:
            reasons.append("duplicate_region_period")
            disputed.add(region)
        by_region[region][period] = row

    roster = {
        f"synthetic-{group}-{i:02d}": group for group in _GROUPS for i in range(1, 13)
    }
    if set(by_region) != set(roster) or any(
        roster.get(k) != v[0] for k, v in design.items()
    ):
        reasons.append("incomplete_panel")
    groups = {group: [] for group in _GROUPS}
    for region, periods in by_region.items():
        if region not in disputed:
            groups[design[region][0]].append(periods)
        if periods.keys() != set(_PERIODS):
            reasons.append("incomplete_panel")

    for group, adoption, anticipation, shock, spillover in design.values():
        if group == "control" and adoption is not None:
            reasons.append("control_adoption")
        if group == "treated" and (type(adoption) is not int or adoption != 0):
            reasons.append("staggered_adoption")
        if any(type(flag) is not bool for flag in (anticipation, shock, spillover)):
            reasons.append("invalid_panel")
        if anticipation:
            reasons.append("anticipation")
        if shock:
            reasons.append("concurrent_shock")
        if spillover:
            reasons.append("spillover")
    if any(row.get("unit") != "percent" for row in panel):
        reasons.append("mixed_units")
    if any(_value(row) is None for row in panel):
        reasons.append("missing_outcome")

    treated, controls = (len(groups[group]) for group in _GROUPS)
    if not controls:
        reasons.append("no_controls")
    if min(treated, controls) < _MIN_REGIONS:
        reasons.append("too_few_regions")

    series = []
    for period in _PERIODS:
        means = {}
        for group, regions in groups.items():
            observed = [
                _value(row)
                for region in regions
                if (row := region.get(period)) is not None
                and row.get("unit") == "percent"
            ]
            available = [value for value in observed if value is not None]
            means[group] = fmean(available) if available else None
        series.append({"period": period, **means})

    result = {
        "schema": "mp-policy-demo-1",
        "synthetic": True,
        "scenario": scenario,
        "status": "descriptive",
        "reasons": list(dict.fromkeys(reasons)),
        "treated": treated,
        "controls": controls,
        "series": series,
        "panel": panel,
        "primary": None,
        "alternative": None,
        "placebo": None,
        "pretrend": [],
    }
    if reasons:
        return result

    result["pretrend"] = [
        {"period": period, **_contrast(groups, (period,), (-1,))} for period in (-3, -2)
    ]
    result["placebo"] = _contrast(groups, (-2,), (-3,))
    # Parallelism is designed into this synthetic exercise. This is not a
    # statistical pretest or an identification rule for observational data.
    if any(
        not isclose(item["estimate"], 0, abs_tol=1e-9) for item in result["pretrend"]
    ):
        result["reasons"] = ["nonparallel_pretrend"]
        return result
    return {
        **result,
        "status": "estimated",
        "primary": _contrast(groups, _POST, (-1,)),
        "alternative": _contrast(groups, _POST, _PRE),
    }


def demonstration(scenario: str) -> dict:
    """Generate one immutable-design scenario from a closed synthetic vocabulary."""
    if not isinstance(scenario, str) or scenario not in _SCENARIOS:
        raise ValueError("Unknown synthetic policy scenario.")
    return _evaluate(_panel(scenario), scenario)
