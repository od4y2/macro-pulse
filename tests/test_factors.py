import numpy as np
import pytest

from macropulse.analysis.factors import fit


def annual_rows():
    rng = np.random.default_rng(802)
    years = [year for year in range(1995, 2025) if year not in {2001, 2006, 2020}]
    rows = []
    for year in years:
        growth, inflation, lag = rng.normal([2.5, 2.0, 2.4], [1.2, 1.4, 1.1])
        delta = 0.4 - 0.65 * growth + 0.2 * inflation + 0.1 * lag + rng.normal(0, 0.35)
        rows.append(
            {
                "year": year,
                "delta": float(delta),
                "growth": float(growth),
                "inflation": float(inflation),
                "lag_growth": float(lag),
            }
        )
    return rows


@pytest.mark.parametrize(
    "predictors",
    [
        ("growth", "inflation"),
        ("lag_growth", "inflation", "growth"),
    ],
)
def test_fit_matches_independent_calendar_sandwich(predictors):
    rows = annual_rows()
    result = fit(list(reversed(rows)), predictors)
    assert result["status"] == "ok"
    assert result["bandwidth"] == 1
    assert any("gaps" in warning for warning in result["warnings"])
    matrix = np.array([[1, *(row[name] for name in predictors)] for row in rows])
    y = np.array([row["delta"] for row in rows])
    estimates = np.linalg.lstsq(matrix, y, rcond=None)[0]
    residuals = y - matrix @ estimates
    scores = matrix * residuals[:, None]
    years = np.array([row["year"] for row in rows])
    lag_one = np.abs(years[:, None] - years[None, :]) == 1
    weights = np.eye(len(rows)) + 0.5 * lag_one
    inverse = np.linalg.inv(matrix.T @ matrix)
    covariance = (
        inverse
        @ (scores.T @ weights @ scores)
        @ inverse
        * len(rows)
        / (len(rows) - matrix.shape[1])
    )
    se = np.sqrt(np.diag(covariance))
    assert result["n"] == len(rows)
    assert result["r2"] == pytest.approx(
        1 - (residuals @ residuals) / np.sum((y - y.mean()) ** 2)
    )
    assert [term["name"] for term in result["terms"]] == ["intercept", *predictors]
    for key, expected in (
        ("estimate", estimates),
        ("se", se),
        ("low", estimates - 1.959963984540054 * se),
        ("high", estimates + 1.959963984540054 * se),
    ):
        np.testing.assert_allclose(
            [term[key] for term in result["terms"]], expected, rtol=1e-10, atol=1e-12
        )


def test_sample_floor_and_bad_inputs():
    rows = annual_rows()
    assert fit(rows[:11])["status"] == "short"
    assert fit(rows[:15], ("growth", "inflation", "lag_growth"))["status"] == "short"
    assert fit(rows[:16], ("growth", "inflation", "lag_growth"))["status"] == "ok"
    assert fit(rows + [rows[0]])["status"] == "invalid"
    assert fit(rows, ("growth", "growth"))["status"] == "invalid"
    assert fit(rows, ("unknown",))["status"] == "invalid"
    for bad in (float("inf"), float("nan"), True, None):
        assert fit([{**rows[0], "growth": bad}, *rows[1:]])["status"] == "invalid"


def test_degenerate_and_trending_series_do_not_report_intervals():
    rows = annual_rows()
    cases = [
        ("collinear", [{**row, "growth": 2.0} for row in rows]),
        ("collinear", [{**row, "delta": 1.0} for row in rows]),
        ("collinear", [{**row, "inflation": row["growth"] * 3 + 1} for row in rows]),
        (
            "collinear",
            [
                {**row, "inflation": row["growth"] * 3 + row["inflation"] * 1e-10}
                for row in rows
            ],
        ),
        (
            "trend",
            [{**row, "growth": row["year"] + row["growth"] * 0.001} for row in rows],
        ),
        (
            "perfect",
            [
                {**row, "delta": 1 - row["growth"] + 0.5 * row["inflation"]}
                for row in rows
            ],
        ),
    ]
    for status, sample in cases:
        result = fit(sample)
        assert result["status"] == status
        assert result["terms"] == [] and result["r2"] is None and result["warnings"]
    assert fit(rows, levels=True)["status"] == "trend"


def test_degenerate_one_coefficient_and_joint_trend():
    g = [1, -1] + [0] * 10
    residual = [0, 0, 1, 1, -1, -1] + [0] * 6
    c = [0, 0] + [1, -1] * 5
    rows = [
        {
            "year": 2000 + i,
            "growth": g[i],
            "inflation": c[i],
            "delta": g[i] + residual[i],
        }
        for i in range(12)
    ]
    assert fit(rows)["status"] == "invalid"
    rows = [
        {
            "year": 2000 + i,
            "growth": 2 + (-1) ** i,
            "inflation": 2 - (-1) ** i + i / 10,
            "delta": i % 3 - 1,
        }
        for i in range(12)
    ]
    assert fit(rows)["status"] == "trend"
