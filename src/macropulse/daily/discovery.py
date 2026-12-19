"""Deterministic, point-in-time nomination for publicly traceable observations."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
from itertools import combinations, pairwise
from json import dumps
from math import isfinite
from statistics import StatisticsError, correlation, mean, median

from macropulse.analysis.research import _betai, fit_ols

RULE_VERSION = "discovery-rules-v1"
FEATURE_VERSION = "discovery-features-v1"
THRESHOLDS = {
    "maximum_periods": 60,
    "history_changes": 12,
    "pair_changes": 12,
    "minimum_coverage": 0.75,
    "holdout_changes": 6,
    "holdout_mae_gain": 0.1,
    "pair_correlation": 0.5,
    "sensitivity_correlation": 0.35,
    "adjusted_alpha": 0.05,
    "robust_z": 3.5,
    "persistent_z": 2,
    "structural_changes_per_regime": 12,
    "diffusion_components": 3,
    "diffusion_fraction": 0.75,
}
STEP = {"annual": 12, "quarterly": 3, "monthly": 1, "daily": 1, "business_daily": 1}
DAILY = {"daily", "business_daily"}
BLOCKING = {
    "incompatible_basis",
    "constant_or_too_few_changes",
    "no_component_evidence",
    "no_opposite_anomalous_changes",
    "no_turning_point",
    "no_stable_level_shift",
    "no_diffusion",
    "no_anomaly",
    "too_sparse",
    "too_few_history_changes",
    "too_few_pair_changes",
    "too_few_regime_changes",
    "too_few_independent_components",
}
LIMITS = {"unknown_visibility", "revised_snapshot", "flagged_shock"}


@dataclass(frozen=True)
class Point:
    id: str
    series: str
    period: str
    value: float
    frequency: str
    unit: str
    subject: str
    version: str
    first_seen: str | None
    published: str | None
    version_first_seen: str | None
    family: str | None
    parent: str | None
    component: bool
    revised: bool
    shock: bool

    @property
    def slot(self):
        return _slot(self.period, self.frequency)


def _day(raw):
    try:
        parsed = date.fromisoformat(raw)
        return parsed if parsed.isoformat() == raw else None
    except (TypeError, ValueError):
        return None


def _instant(raw):
    if not isinstance(raw, str):
        return None
    try:
        parsed = datetime.fromisoformat(raw)
        return parsed.astimezone(UTC) if parsed.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def _slot(day, frequency):
    if frequency in DAILY:
        return date.fromisoformat(day).toordinal()
    return int(day[:4]) * 12 + int(day[5:7]) - 1


def _business(slots, frequency):
    return frequency == "business_daily" or (
        frequency == "daily"
        and not any(date.fromordinal(slot).weekday() >= 5 for slot in slots)
    )


def _previous(slot, frequency, business):
    if business and slot > 3 and date.fromordinal(slot).weekday() == 0:
        return slot - 3
    return slot - STEP[frequency]


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _point(row, cutoff):
    if not isinstance(row, dict):
        return None, "invalid_input"
    required = ("id", "series", "period", "frequency", "unit", "subject", "version")
    if any(not _text(row.get(key)) for key in required):
        return None, "missing_identity"
    period = _day(row["period"])
    step = STEP.get(row["frequency"])
    if (
        not period
        or step is None
        or (
            row["frequency"] not in DAILY
            and (period.day != 1 or (period.month - 1) % step)
        )
        or (row["frequency"] == "business_daily" and period.weekday() >= 5)
    ):
        return None, "invalid_period_grid"
    if period > cutoff.date():
        return None, "period_after_cutoff"
    visibility_fields = ("first_seen", "published", "version_first_seen")
    seen, published, version_seen = (
        _instant(row.get(key)) for key in visibility_fields
    )
    if any(stamp and stamp > cutoff for stamp in (seen, published, version_seen)):
        return None, "unavailable_at_cutoff"
    for key, stamp in zip(
        visibility_fields, (seen, published, version_seen), strict=True
    ):
        if row.get(key) is not None and stamp is None:
            return None, "invalid_visibility_timestamp"
    if any(
        row.get(key) is not None and not _text(row[key]) for key in ("family", "parent")
    ):
        return None, "invalid_definition"
    if any(
        key in row and type(row[key]) is not bool
        for key in ("component", "revised", "shock")
    ):
        return None, "invalid_flag"
    component = row.get("component", bool(row.get("parent")))
    if component and (not row.get("parent") or row["parent"] == row["series"]):
        return None, "invalid_component_definition"
    value = row.get("value")
    if type(value) not in (int, float) or not -1e100 <= value <= 1e100:
        return None, "missing_or_nonfinite_value"
    return Point(
        **{key: row[key] for key in required},
        value=float(value),
        first_seen=seen.isoformat() if seen else None,
        published=published.isoformat() if published else None,
        version_first_seen=version_seen.isoformat() if version_seen else None,
        family=row.get("family"),
        parent=row.get("parent"),
        component=component,
        revised=row.get("revised", False),
        shock=row.get("shock", False),
    ), None


def _inputs(rows, cutoff, phase):
    exclusions, records, cells = [], defaultdict(set), defaultdict(list)

    def exclude(evidence, reason):
        exclusions.append({"id": evidence, "phase": phase, "reason": reason})

    for row in rows:
        point, reason = _point(row, cutoff)
        if reason:
            evidence = row.get("id") if isinstance(row, dict) else None
            exclude(evidence if _text(evidence) else None, reason)
        else:
            records[point.id].add(point)
    for evidence, instances in sorted(records.items()):
        if len(instances) != 1:
            exclude(evidence, "conflicting_evidence_id")
            continue
        point = next(iter(instances))
        cells[point.subject, point.series, point.period].append(point)

    selected = defaultdict(list)

    def latest_time(point):
        return max(
            point.first_seen,
            point.published,
            point.version_first_seen or point.first_seen,
        )

    for (subject, series, _), versions in sorted(cells.items()):
        # An undated version cannot overwrite a date-backed snapshot.
        dated = [p for p in versions if p.first_seen and p.published]
        ranked = dated or versions
        visible = max((latest_time(p) if dated else "") for p in ranked)
        winners = [p for p in ranked if (latest_time(p) if dated else "") == visible]
        if len(winners) != 1 or len({p.version for p in versions}) != len(versions):
            for point in versions:
                exclude(point.id, "ambiguous_version")
            continue
        current = winners[0]
        selected[subject, series].append(current)
        for point in versions:
            if point != current:
                exclude(point.id, "superseded_version")
    for key, points in selected.items():
        if len({p.frequency for p in points}) > 1:
            continue
        last = points[-1].slot
        frequency = points[-1].frequency
        business = _business(
            [p.slot for p in points if p.frequency == frequency], frequency
        )
        first = last
        for _ in range(THRESHOLDS["maximum_periods"] - 1):
            first = _previous(first, frequency, business)
        for point in points:
            if point.slot < first:
                exclude(point.id, "outside_fixed_window")
        selected[key] = [point for point in points if point.slot >= first]
    snapshots = [
        asdict(p) for group in cells.values() for p in sorted(group, key=lambda p: p.id)
    ]
    return selected, exclusions, snapshots


def _basis(points):
    return {(p.frequency, p.unit, p.family, p.parent, p.component) for p in points}


def _changes(points):
    if len(_basis(points)) != 1:
        return {}
    frequency = points[-1].frequency
    business = _business([p.slot for p in points], frequency)
    return {
        current.slot: (current.value - previous.value, previous, current)
        for previous, current in pairwise(points)
        if previous.slot == _previous(current.slot, frequency, business)
    }


def _coverage(slots, frequency):
    if not slots:
        return 0.0
    first, last = min(slots), max(slots)
    if not _business(slots, frequency):
        return len(slots) / ((last - first) // STEP[frequency] + 1)
    expected = sum(
        date.fromordinal(slot).weekday() < 5 for slot in range(first, last + 1)
    )
    return len(slots) / expected if expected else 0.0


def _adjacent(slots, frequency):
    business = _business(slots, frequency)
    return all(a == _previous(b, frequency, business) for a, b in pairwise(slots))


def _z(value, history):
    center = median(history)
    mad = median(abs(v - center) for v in history)
    if mad == 0:
        return None
    score = (value - center) / (1.4826 * mad)
    return max(-1e6, min(1e6, score))


def _limitations(points):
    return sorted(
        {
            reason
            for p in points
            for reason, applies in (
                ("unknown_visibility", not p.published or not p.first_seen),
                ("revised_snapshot", p.revised),
                ("flagged_shock", p.shock),
            )
            if applies
        }
    )


def _candidate(kind, series, evidence, reasons, score=0.0, metrics=None, *, extra=""):
    subject, frequency = evidence[-1].subject, evidence[-1].frequency
    periods = [p.period for p in evidence]
    reasons = sorted(set(reasons + _limitations(evidence)))
    tier = (
        "reject"
        if BLOCKING.intersection(reasons)
        else "explore"
        if reasons
        else "eligible"
    )
    digest = sha256(
        dumps([RULE_VERSION, kind, subject, series, max(periods), extra]).encode()
    ).hexdigest()
    return {
        "id": f"{kind}-{digest[:20]}",
        "kind": kind,
        "subject": subject,
        "series": list(series),
        "frequency": frequency,
        "evidence": sorted({p.id for p in evidence}),
        "window": [min(periods), max(periods)],
        "tier": tier,
        "reasons": reasons,
        "score": 0.0 if tier == "reject" or not isfinite(score) else score,
        "metrics": metrics or {},
    }


def _history(points):
    changes = _changes(points)
    values = [value for value, _, _ in changes.values()]
    periods = list(changes)
    reasons = []
    if len(_basis(points)) > 1:
        reasons.append("incompatible_basis")
    if _coverage(periods, points[-1].frequency) < THRESHOLDS["minimum_coverage"]:
        reasons.append("too_sparse")
    if len(values) < THRESHOLDS["history_changes"] + 2:
        reasons.append("too_few_history_changes")
    elif periods[-1] != points[-1].slot or not _adjacent(
        periods[-2:], points[-1].frequency
    ):
        reasons.append("too_sparse")
    return changes, values, reasons


def _latest_z(points):
    _, values, reasons = _history(points)
    if reasons:
        return None, None, reasons
    prior_z, latest_z = (_z(v, values[:-2]) for v in values[-2:])
    if latest_z is None:
        return None, None, ["constant_or_too_few_changes"]
    return prior_z, latest_z, []


def _history_candidates(points):
    key = (points[-1].series,)
    prior, latest, reasons = _latest_z(points)
    if latest is not None:
        if abs(latest) < THRESHOLDS["robust_z"]:
            reasons.append("no_anomaly")
        elif prior * latest <= 0 or abs(prior) < THRESHOLDS["persistent_z"]:
            reasons.append("isolated_jump")
    anomaly = _candidate(
        "anomaly",
        key,
        points,
        reasons,
        abs(latest or 0),
        {
            "latest_z": latest,
            "prior_z": prior,
            "baseline": "median_and_mad_of_prior_changes",
        },
    )
    changes, values, reasons = _history(points)
    minimum = THRESHOLDS["history_changes"]
    if len(values) < minimum + 4:
        turn_reasons = [*reasons, "too_few_history_changes"]
        scores = []
    else:
        tail = list(changes)[-4:]
        if not _adjacent(tail, points[-1].frequency):
            reasons.append("too_sparse")
        scores = [_z(v, values[:-4]) for v in values[-4:]]
        turn_reasons = list(reasons)
        if (
            None in scores
            or not all(abs(z) >= THRESHOLDS["persistent_z"] for z in scores)
            or not (
                scores[0] * scores[1] > 0
                and scores[2] * scores[3] > 0
                and scores[1] * scores[2] < 0
            )
        ):
            turn_reasons.append("no_turning_point")
    turning = _candidate(
        "turning_point",
        key,
        points,
        turn_reasons,
        min((abs(z) for z in scores if z is not None), default=0.0),
        {
            "change_z": scores,
            "baseline": "prior_change_distribution",
            "confirmation_periods": 2,
        },
    )
    pivot = len(values) // 2
    regime_z = None
    if pivot < THRESHOLDS["structural_changes_per_regime"]:
        structural_reasons = [*reasons, "too_few_regime_changes"]
    else:
        structural_reasons = list(reasons)
        regime_z = _z(median(values[pivot:]), values[:pivot])
        direction = (
            sum((v - median(values[:pivot])) * regime_z > 0 for v in values[pivot:])
            if regime_z is not None
            else 0
        )
        if (
            regime_z is None
            or abs(regime_z) < THRESHOLDS["robust_z"]
            or direction / len(values[pivot:]) < THRESHOLDS["diffusion_fraction"]
        ):
            structural_reasons.append("no_stable_level_shift")
    structural = _candidate(
        "structural_change",
        key,
        points,
        structural_reasons,
        abs(regime_z or 0),
        {
            "median_change_shift_z": regime_z,
            "fixed_split": changes[list(changes)[pivot]][2].period if pivot else None,
            "baseline": "first_half_median_change",
        },
    )
    return anomaly, turning, structural


def _components(groups):
    siblings = defaultdict(list)
    for (subject, _), points in groups.items():
        for parent in sorted({p.parent for p in points if p.parent and p.component}):
            siblings[subject, parent].append(points)
    for (subject, parent), children in sorted(siblings.items()):
        parent_points = groups.get((subject, parent), [])
        for child in children:
            reasons = []
            parent_z = child_z = None
            if not parent_points:
                reasons.append("no_component_evidence")
            elif (
                parent_points[-1].period,
                parent_points[-1].frequency,
                parent_points[-1].unit,
            ) != (
                child[-1].period,
                child[-1].frequency,
                child[-1].unit,
            ):
                reasons.append("incompatible_basis")
            else:
                _, parent_z, parent_reasons = _latest_z(parent_points)
                _, child_z, child_reasons = _latest_z(child)
                reasons.extend(parent_reasons + child_reasons)
                if not reasons and (
                    child_z * parent_z >= 0
                    or min(abs(child_z), abs(parent_z)) < THRESHOLDS["persistent_z"]
                ):
                    reasons.append("no_opposite_anomalous_changes")
            yield _candidate(
                "component_divergence",
                (parent, child[-1].series),
                parent_points + child,
                reasons,
                min(abs(parent_z or 0), abs(child_z or 0)),
                {
                    "component_z": child_z,
                    "parent_z": parent_z,
                    "baseline": "each_series_own_history",
                },
            )
        reasons = []
        if any(
            len(_basis(child)) != 1 or child[-1].parent != parent for child in children
        ):
            reasons.append("incompatible_basis")
        if (
            len(
                {
                    (child[-1].period, child[-1].frequency, child[-1].unit)
                    for child in children
                }
            )
            != 1
        ):
            reasons.append("incompatible_basis")
        families = [child[-1].family for child in children if child[-1].family]
        if len(families) != len(set(families)):
            reasons.append("overlapping_components")
        scores = [_latest_z(child)[1] for child in children]
        if (
            any(z is None for z in scores)
            or len(scores) < THRESHOLDS["diffusion_components"]
        ):
            reasons.append("too_few_independent_components")
        up = sum(z is not None and z >= THRESHOLDS["persistent_z"] for z in scores)
        down = sum(z is not None and z <= -THRESHOLDS["persistent_z"] for z in scores)
        fraction = max(up, down) / len(children)
        if fraction < THRESHOLDS["diffusion_fraction"]:
            reasons.append("no_diffusion")
        yield _candidate(
            "diffusion",
            (parent, *(child[-1].series for child in children)),
            [p for child in children for p in child],
            reasons,
            fraction,
            {
                "components": len(children),
                "up": up,
                "down": down,
                "fraction": fraction,
                "baseline": "each_component_own_history",
            },
        )


def _r(xs, ys):
    try:
        result = correlation(xs, ys)
        return max(-1.0, min(1.0, result)) if isfinite(result) else None
    except StatisticsError:
        return None


def _p(r, n):
    return _betai((n - 2) / 2, 0.5, 1 - r**2) if r is not None and n > 2 else None


def _matched(left, right, lag):
    xs, ys = _changes(left), _changes(right)
    if not left or not right:
        return []
    frequency = right[-1].frequency
    business = _business([p.slot for p in left + right], frequency)
    matches = []
    for slot, row in ys.items():
        x_slot = _previous(slot, frequency, business) if lag else slot
        if x_slot in xs:
            matches.append((xs[x_slot], row))
    return matches


def _change_r(matched):
    return _r([x[0] for x, _ in matched], [y[0] for _, y in matched])


def _sensitivity(matched, r):
    years = sorted(
        {p.period[:4] for pair in matched for _, *points in pair for p in points}
    )
    leave_out = {}
    for year in years:
        remaining = [
            (x, y)
            for x, y in matched
            if all(p.period[:4] != year for _, *points in (x, y) for p in points)
        ]
        leave_out[year] = _change_r(remaining) if len(remaining) >= 8 else None
    x_changes = [x[0] for x, _ in matched]
    y_changes = [y[0] for _, y in matched]
    clean, excluded = [], []
    for x, y in matched:
        flagged = any(p.shock for _, *points in (x, y) for p in points)
        x_z, y_z = _z(x[0], x_changes), _z(y[0], y_changes)
        both_extreme = (
            x_z is not None
            and y_z is not None
            and min(abs(x_z), abs(y_z)) >= THRESHOLDS["robust_z"]
        )
        if flagged or both_extreme:
            excluded.append(y[2].period)
        else:
            clean.append((x, y))
    shock_r = _change_r(clean) if len(clean) >= 8 else None
    threshold = THRESHOLDS["sensitivity_correlation"]
    stable = all(
        test is not None and test * r > 0 and abs(test) >= threshold
        for test in leave_out.values()
    )
    shock_stable = shock_r is not None and shock_r * r > 0 and abs(shock_r) >= threshold
    return leave_out, shock_r, stable, shock_stable, excluded


def _same_direction(value, baseline):
    return value is not None and value * baseline > 0


def _benchmark(calibration, held):
    ys = [y[0] for _, y in calibration]
    fit = fit_ols([x[0] for x, _ in calibration], ys)
    if fit.slope is None or fit.intercept is None:
        return None
    frequency = held[-1][1][2].frequency
    business = _business([y[2].slot for _, y in held], frequency)
    comparable = [
        (x, previous_y, y)
        for (_, previous_y), (x, y) in pairwise(held)
        if previous_y[2].slot == _previous(y[2].slot, frequency, business)
    ]
    if not comparable:
        return None
    average = mean(ys)
    mean_mae = mean(abs(y[0] - average) for _, _, y in comparable)
    persistence_mae = mean(abs(y[0] - previous_y[0]) for _, previous_y, y in comparable)
    model_mae = mean(
        abs(y[0] - (fit.intercept + fit.slope * x[0])) for x, _, y in comparable
    )
    baseline_mae = min(mean_mae, persistence_mae)
    gain = (baseline_mae - model_mae) / baseline_mae if baseline_mae > 0 else None
    return {
        "n_comparable": len(comparable),
        "mean_change_mae": mean_mae,
        "persisted_change_mae": persistence_mae,
        "baseline_mae": baseline_mae,
        "model_mae": model_mae,
        "mae_gain": gain if gain is not None and isfinite(gain) else None,
    }


def _validate_pair(matched, left, right, lag, r):
    matched_holdout = _matched(left, right, lag)
    result = {
        "n": len(matched_holdout),
        "baseline": "calibration_mean_and_persisted_change",
        "status": "insufficient_holdout",
    }
    if len(matched_holdout) < THRESHOLDS["holdout_changes"]:
        return result
    evidence = [p for pair in matched_holdout for _, *points in pair for p in points]
    if _limitations(evidence):
        return {**result, "status": "holdout_evidence_limited"}
    benchmark = _benchmark(matched, matched_holdout)
    if not benchmark or benchmark["n_comparable"] < THRESHOLDS["holdout_changes"] - 1:
        return {**result, "status": "insufficient_holdout"}
    holdout_r = _change_r(matched_holdout)
    gain = benchmark["mae_gain"]
    passed = (
        _same_direction(holdout_r, r)
        and gain is not None
        and gain >= THRESHOLDS["holdout_mae_gain"]
    )
    return {
        **result,
        **benchmark,
        "status": "passed" if passed else "low_incremental_information",
        "change_r": holdout_r,
        "evidence": sorted({p.id for p in evidence}),
    }


def _snapshot_benchmark(matched):
    """A fixed chronological diagnostic for undated supplementary snapshots."""
    split = len(matched) // 2
    training, held = matched[:split], matched[split + 1 :]
    if len(training) < 6 or len(held) < 6:
        return None
    benchmark = _benchmark(training, held)
    if not benchmark or benchmark["n_comparable"] < 5:
        return None
    return {
        **benchmark,
        "status": "snapshot_descriptive_only",
        "calibration_through": training[-1][1][2].period,
        "evaluation_from": held[0][1][1].period,
        "evaluation_through": held[-1][1][2].period,
    }


def _pair(left, right, lag, holdout):
    x, y = left[-1], right[-1]
    reasons = []
    if x.frequency != y.frequency or len(_basis(left)) != 1 or len(_basis(right)) != 1:
        reasons.append("incompatible_basis")
    if (
        (x.family and x.family == y.family)
        or x.parent == y.series
        or y.parent == x.series
        or (x.parent and x.parent == y.parent)
    ):
        reasons.append("definition_or_component_overlap")
    matched = [] if "incompatible_basis" in reasons else _matched(left, right, lag)
    raw_right = {p.slot: p for p in right}
    raw = [(p.value, raw_right[p.slot].value) for p in left if p.slot in raw_right]
    raw_r = _r([a for a, _ in raw], [b for _, b in raw])
    r = _change_r(matched)
    leave_out, shock_r, shock_periods = {}, None, []
    if len(matched) < THRESHOLDS["pair_changes"]:
        reasons.append("too_few_pair_changes")
    elif r is None:
        reasons.append("constant_or_too_few_changes")
    else:
        coverage = _coverage([b[2].slot for _, b in matched], y.frequency)
        if coverage < THRESHOLDS["minimum_coverage"]:
            reasons.append("too_sparse")
        if abs(r) < THRESHOLDS["pair_correlation"]:
            reasons.append("weak_detrended_association")
            if raw_r is not None and abs(raw_r) >= THRESHOLDS["pair_correlation"]:
                reasons.append("shared_trend")
        leave_out, shock_r, stable, shock_stable, shock_periods = _sensitivity(
            matched, r
        )
        if not stable:
            reasons.append("leave_one_year_out_sensitive")
        if not shock_stable:
            reasons.append("common_shock_sensitive")
    nominal_p = _p(r, len(matched))
    serial_product = 0.0
    if len(matched) > 3:
        business = _business([b[2].slot for _, b in matched], y.frequency)
        consecutive = [
            (a, b)
            for a, b in pairwise(matched)
            if a[1][2].slot == _previous(b[1][2].slot, y.frequency, business)
        ]
        serial_x = _r(
            [a[0][0] for a, _ in consecutive], [b[0][0] for _, b in consecutive]
        )
        serial_y = _r(
            [a[1][0] for a, _ in consecutive], [b[1][0] for _, b in consecutive]
        )
        serial_product = max(0.0, (serial_x or 0) * (serial_y or 0))
    effective_n = len(matched) * (1 - serial_product) / (1 + serial_product)
    adjusted_input = _p(r, effective_n) if effective_n >= 8 else None
    evidence = [
        p for pair in matched for _, *points in pair for p in points
    ] or left + right
    limits = _limitations(evidence)
    validation = {
        "status": "insufficient_holdout",
        "baseline": "calibration_mean_and_persisted_change",
        "n": 0,
    }
    if r is not None and not limits and not reasons:
        held_x = holdout.get((x.subject, x.series), [])
        held_y = holdout.get((y.subject, y.series), [])
        if (
            held_x
            and held_y
            and _basis(held_x) == _basis(left)
            and _basis(held_y) == _basis(right)
        ):
            validation = _validate_pair(matched, held_x, held_y, lag, r)
    elif limits:
        validation["status"] = "calibration_evidence_limited"
    else:
        validation["status"] = "calibration_screen_failed"
    snapshot_benchmark = (
        _snapshot_benchmark(matched)
        if not lag and "unknown_visibility" in limits
        else None
    )
    if (
        snapshot_benchmark
        and snapshot_benchmark["mae_gain"] is not None
        and snapshot_benchmark["mae_gain"] < THRESHOLDS["holdout_mae_gain"]
    ):
        reasons.append("low_incremental_information")
    return _candidate(
        "lag" if lag else "pair",
        (x.series, y.series),
        evidence,
        reasons,
        abs(r or 0),
        {
            "lag": lag,
            "n": len(matched),
            "level_r": raw_r,
            "change_r": r,
            "effective_n": effective_n,
            "raw_p": nominal_p,
            "serial_adjusted_p": adjusted_input,
            "adjusted_p": None,
            "leave_one_year_out": leave_out,
            "shock_excluded_r": shock_r,
            "shock_excluded_periods": shock_periods,
            "snapshot_benchmark": snapshot_benchmark,
            "holdout": validation,
        },
        extra=str(lag),
    )


def _correct(candidates):
    tests = sorted(
        (c for c in candidates if c["kind"] in {"pair", "lag"}),
        key=lambda c: (
            c["metrics"]["serial_adjusted_p"]
            if c["metrics"]["serial_adjusted_p"] is not None
            else 1,
            c["id"],
        ),
    )
    floor = 0.0
    for rank, candidate in enumerate(tests):
        stats = candidate["metrics"]
        p = stats["serial_adjusted_p"]
        if p is not None:
            floor = max(floor, min(1.0, p * (len(tests) - rank)))
            stats["adjusted_p"] = floor
        if p is None or floor > THRESHOLDS["adjusted_alpha"]:
            candidate["reasons"].append("multiplicity_threshold_not_met")
            if candidate["tier"] == "eligible":
                candidate["tier"] = "explore"
    return len(tests)


def _cutoff(raw):
    day = _day(raw)
    return datetime.combine(day, time.max, UTC) if day else _instant(raw)


def discover(
    rows: list[dict],
    cutoff: str,
    *,
    holdout: list[dict] | None = None,
    holdout_cutoff: str | None = None,
) -> dict:
    """Nominate at a fixed UTC cutoff and optionally validate in a later window."""
    end = _cutoff(cutoff)
    if end is None:
        raise ValueError("cutoff must be an ISO day or timezone-aware instant")
    held_end = _cutoff(holdout_cutoff) if holdout_cutoff is not None else None
    if holdout_cutoff is not None and (held_end is None or held_end <= end):
        raise ValueError("holdout cutoff must be after the calibration cutoff")
    calibration, exclusions, calibration_versions = _inputs(rows, end, "calibration")
    held, held_exclusions, held_rows, holdout_versions = {}, [], [], []
    for row in holdout or []:
        period = _day(row.get("period")) if isinstance(row, dict) else None
        evidence = row.get("id") if isinstance(row, dict) else None
        reason = None
        if held_end is None:
            reason = "holdout_cutoff_required"
        elif period and period <= end.date():
            reason = "overlaps_calibration_period"
        if reason:
            held_exclusions.append(
                {
                    "id": evidence if _text(evidence) else None,
                    "phase": "holdout",
                    "reason": reason,
                }
            )
        else:
            held_rows.append(row)
    if held_end is not None:
        held, rejected, holdout_versions = _inputs(held_rows, held_end, "holdout")
        held_exclusions.extend(rejected)
    training_ids = {p.id for points in calibration.values() for p in points}
    repeated = training_ids & {p.id for points in held.values() for p in points}
    if repeated:
        held_exclusions.extend(
            {
                "id": evidence,
                "phase": "holdout",
                "reason": "calibration_evidence_overlap",
            }
            for evidence in sorted(repeated)
        )
        held = {
            key: [p for p in points if p.id not in repeated]
            for key, points in held.items()
        }

    candidates = [
        candidate
        for points in calibration.values()
        for candidate in _history_candidates(points)
    ]
    candidates.extend(_components(calibration))
    by_subject = defaultdict(list)
    for (subject, _), points in calibration.items():
        by_subject[subject].append(points)
    for groups in by_subject.values():
        for left, right in combinations(groups, 2):
            candidates.extend(
                (
                    _pair(left, right, 0, held),
                    _pair(left, right, 1, held),
                    _pair(right, left, 1, held),
                )
            )
    pair_tests = _correct(candidates)
    exclusion_order = lambda record: (
        record["phase"],
        record["id"] or "",
        record["reason"],
    )
    return {
        "cutoff": end.isoformat(),
        "rule_version": RULE_VERSION,
        "feature_version": FEATURE_VERSION,
        "thresholds": dict(THRESHOLDS),
        "windows": {
            "calibration_cutoff": end.isoformat(),
            "holdout_start": (end.date() + timedelta(days=1)).isoformat()
            if held_end is not None
            else None,
            "holdout_cutoff": held_end.isoformat() if held_end is not None else None,
        },
        "validation": {
            "pair_scope": "same_subject_and_native_frequency",
            "transform": "consecutive_first_difference",
            "lags": [0, 1],
            "correction": "Holm across all attempted pair and lag tests, including unavailable tests",
            "serial_adjustment": "effective n using positive product of lag-one autocorrelations",
            "sensitivity": "leave one calendar year and its dependent changes out; exclude flagged shocks and joint extreme changes",
            "baseline": "compare holdout MAE against both calibration mean change and persisted change",
            "interpretation": "Descriptive association with independent temporal validation, no forecast or causal claim.",
        },
        "attempts": {
            "total": len(candidates),
            "multiplicity_family": pair_tests,
            "by_kind": dict(sorted(Counter(c["kind"] for c in candidates).items())),
        },
        "inputs": {
            "calibration": [
                asdict(p) for points in calibration.values() for p in points
            ],
            "holdout": [asdict(p) for points in held.values() for p in points],
        },
        "excluded": sorted(exclusions, key=exclusion_order),
        "holdout_excluded": sorted(held_exclusions, key=exclusion_order),
        "visible_versions": {
            "calibration": calibration_versions,
            "holdout": holdout_versions,
        },
        "candidates": sorted(
            candidates, key=lambda candidate: (candidate["kind"], candidate["id"])
        ),
    }
