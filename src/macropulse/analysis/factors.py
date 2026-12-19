"""Descriptive multifactor annual OLS with calendar-year HAC intervals."""

import math
from statistics import correlation

from .inference import REL_TOL, hac_covariance

_PREDICTORS = {"growth", "inflation", "lag_growth"}
_BANDWIDTH = 1
_NORMAL_975 = 1.959963984540054
_RANK_TOL = 1e-8
_TREND_THRESHOLD = 0.98


def _center(values):
    units = max(map(abs, values))
    if units == 0:
        return None
    scaled = [value / units for value in values]
    mean = math.fsum(scaled) / len(scaled)
    centered = [value - mean for value in scaled]
    rms = math.sqrt(math.sumprod(centered, centered) / len(scaled))
    if rms <= REL_TOL:
        return None
    return [value / rms for value in centered], units, mean, rms


def _qr(columns):
    """Orthogonalize the standardized design twice to distinguish near rank loss."""
    size = len(columns)
    basis = []
    upper = [[0.0] * size for _ in range(size)]
    for j, column in enumerate(columns):
        remaining = column[:]
        for _ in range(2):
            for i, q in enumerate(basis):
                component = math.sumprod(q, remaining)
                upper[i][j] += component
                remaining = [
                    v - component * u for u, v in zip(q, remaining, strict=True)
                ]
        norm = math.hypot(*remaining)
        if norm <= _RANK_TOL * math.hypot(*column):
            return None
        upper[j][j] = norm
        basis.append([value / norm for value in remaining])
    return basis, upper


def _solve(upper, response):
    solved = list(response)
    for i in range(len(solved) - 1, -1, -1):
        tail = math.sumprod(upper[i][i + 1 :], solved[i + 1 :])
        solved[i] = (solved[i] - tail) / upper[i][i]
    return solved


def _bread(upper, scale, shift, response_scale):
    size = len(upper)
    inverse_columns = [
        _solve(upper, [float(i == j) for i in range(size)]) for j in range(size)
    ]
    inverse_rows = list(zip(*inverse_columns, strict=True))
    inverse_gram = [
        [math.sumprod(left, right) for right in inverse_rows] for left in inverse_rows
    ]
    intercept = [
        math.fsum(
            [response_scale * inverse_gram[0][j]]
            + [s * inverse_gram[i][j] for i, s in enumerate(shift, start=1)]
        )
        for j in range(size)
    ]
    return [intercept] + [
        [s * value for value in row]
        for s, row in zip(scale, inverse_gram[1:], strict=True)
    ]


def fit(
    rows: list[dict],
    predictors: tuple[str, ...] = ("growth", "inflation"),
    *,
    levels: bool = False,
) -> dict:
    """Fit annual unemployment changes with an intercept and selected predictors.

    The 95% intervals use asymptotic normal critical values. Missing calendar
    years remain gaps for the lag-one covariance. The fit is descriptive.
    """
    n = len(rows) if isinstance(rows, list) else 0
    result = {"n": n, "terms": [], "r2": None, "bandwidth": _BANDWIDTH}

    def unavailable(status, warning):
        return {**result, "status": status, "warnings": [warning]}

    if (
        not isinstance(rows, list)
        or not isinstance(predictors, tuple)
        or not predictors
        or any(
            not isinstance(name, str) or name not in _PREDICTORS for name in predictors
        )
        or len(set(predictors)) != len(predictors)
        or type(levels) is not bool
    ):
        return unavailable(
            "invalid", "Use annual rows and distinct supported predictors."
        )

    names = ("delta", *predictors)
    observations = []
    try:
        for row in rows:
            if (
                not isinstance(row, dict)
                or type(row.get("year")) is not int
                or not 1 <= row["year"] <= 9999
            ):
                return unavailable(
                    "invalid", "Each observation needs an integer calendar year."
                )
            values = [row.get(name) for name in names]
            if any(
                type(value) not in (int, float) or not math.isfinite(value)
                for value in values
            ):
                return unavailable(
                    "invalid", "Every selected series needs finite numeric values."
                )
            observations.append((row["year"], *(float(value) for value in values)))
    except OverflowError:
        return unavailable(
            "invalid", "Every selected series needs finite numeric values."
        )

    observations.sort()
    years = tuple(row[0] for row in observations)
    if len(set(years)) != n:
        return unavailable("invalid", "Duplicate calendar years cannot be fit.")
    if levels:
        return unavailable(
            "trend",
            "Use unemployment changes and growth or inflation rates, not raw levels.",
        )
    size = 1 + len(predictors)
    minimum = max(12, 4 * size)
    if n < minimum:
        return unavailable(
            "short", f"At least {minimum} annual observations are required."
        )

    columns = list(zip(*observations, strict=True))[1:]
    centered = [_center(column) for column in columns]
    for name, column in zip(names, centered, strict=True):
        if column is None:
            return unavailable("collinear", f"{name} is constant or nearly constant.")
        if abs(correlation(years, column[0])) >= _TREND_THRESHOLD:
            return unavailable("trend", f"{name} is nearly a linear time trend.")

    normalized_x, units, means, spread = zip(*centered[1:], strict=True)
    design = [[1.0] * n, *normalized_x]
    qr = _qr(design)
    if qr is None:
        return unavailable(
            "collinear", "The selected predictors are collinear or nearly collinear."
        )
    basis, upper = qr
    # A combination of individually stationary-looking series may reproduce time.
    time_projection = math.fsum(correlation(years, q) ** 2 for q in basis[1:])
    if time_projection >= _TREND_THRESHOLD**2:
        return unavailable("trend", "The predictors jointly trace a linear time trend.")
    _, response_scale, mean_y, _ = centered[0]
    response = [value / response_scale for value in columns[0]]
    try:
        beta = _solve(upper, [math.sumprod(q, response) for q in basis])
        design_rows = list(zip(*design, strict=True))
        residuals = [
            value - math.sumprod(row, beta)
            for value, row in zip(response, design_rows, strict=True)
        ]
        total = math.fsum((value - mean_y) ** 2 for value in response)
        error = math.sumprod(residuals, residuals)
        if math.sqrt(error) <= REL_TOL * math.sqrt(total):
            return unavailable(
                "perfect", "Perfect or nearly perfect fit has no reliable HAC interval."
            )

        scale = [
            response_scale / sd / unit for sd, unit in zip(spread, units, strict=True)
        ]
        shift = [
            -mean * response_scale / sd for mean, sd in zip(means, spread, strict=True)
        ]
        estimates = [
            math.fsum(
                [
                    response_scale * beta[0],
                    *[s * b for s, b in zip(shift, beta[1:], strict=True)],
                ]
            ),
            *[s * b for s, b in zip(scale, beta[1:], strict=True)],
        ]
        scores = [
            [e * x for x in row] for e, row in zip(residuals, design_rows, strict=True)
        ]
        covariance = hac_covariance(
            scores, _bread(upper, scale, shift, response_scale), years, _BANDWIDTH
        )
        terms = []
        for i, (name, estimate) in enumerate(
            zip(("intercept", *predictors), estimates, strict=True)
        ):
            se = math.sqrt(covariance[i][i])
            # A few perfectly fitted leverage points can carry the entire
            # variation of one predictor, even with ample residuals elsewhere.
            units = response_scale if i == 0 else scale[i - 1]
            if se <= REL_TOL * units * math.sqrt(error) / n:
                return unavailable("invalid", "Degenerate HAC variance.")
            margin = _NORMAL_975 * se
            terms.append(
                {
                    "name": name,
                    "estimate": estimate,
                    "low": estimate - margin,
                    "high": estimate + margin,
                    "se": se,
                }
            )
        r2 = 1 - error / total
        if not math.isfinite(r2) or any(
            not math.isfinite(term[key])
            for term in terms
            for key in ("estimate", "low", "high", "se")
        ):
            return unavailable(
                "invalid", "Numerical failure prevented finite estimates."
            )
    except (ArithmeticError, ValueError):
        return unavailable("invalid", "Numerical failure prevented finite estimates.")

    warnings = ["Associations are descriptive. HAC normal intervals are asymptotic."]
    if years[-1] - years[0] + 1 > n:
        warnings.append(
            "Calendar gaps are retained. Missing years contribute no lag-one pairs."
        )
    return {**result, "status": "ok", "terms": terms, "r2": r2, "warnings": warnings}
