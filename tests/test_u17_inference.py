"""Independent OLS and covariance references for the U17 annual estimator."""

import numpy as np
import pytest

from macropulse.analysis.inference import infer
from macropulse.analysis.research import PairedPoint, PairSample

RTOL = 1e-9
ATOL = 1e-10

# Two-sided 95% Student t table values for n - 2 degrees of freedom.
T_CRITICAL = {3: 3.18244630528371, 6: 2.44691185114497}


def sample_from_xy(xs, ys, years):
    points = tuple(
        PairedPoint(
            country_iso3="USA",
            x_period=f"{year}-01-01",
            y_period=f"{year}-01-01",
            x_value=float(x),
            y_value=float(y),
            x_unit="percent",
            y_unit="percent_per_year",
            x_vintage="2026-09-10",
            y_vintage="2026-09-10",
            x_evidence_label="synthetic",
            y_evidence_label="synthetic",
            x_quality_grade="ungraded",
            y_quality_grade="ungraded",
            x_transform="level",
            y_transform="level",
            lag_steps=0,
            frequency="annual",
            mode="time_series",
            aggregation=None,
            x_aggregation_n=None,
            y_aggregation_n=None,
        )
        for x, y, year in zip(xs, ys, years, strict=True)
    )
    return PairSample(
        mode="time_series",
        x_indicator="unemployment_rate",
        y_indicator="cpi_inflation",
        x_transform="level",
        y_transform="level",
        lag_steps=0,
        frequency="annual",
        vintage_policy="latest",
        aggregation=None,
        x_unit="percent",
        y_unit="percent_per_year",
        date_range=None,
        countries=("USA",),
        points=points,
        exclusions=(),
        matched_y_periods=tuple(sorted(point.y_period for point in points)),
    )


def _assert_fit(fit, coefficients, residuals, matrix, df):
    assert fit.status == "ok"
    assert fit.df == df
    slope = coefficients[1]
    se = np.sqrt(matrix[1, 1])
    half_width = T_CRITICAL[df] * se
    np.testing.assert_allclose(
        (fit.intercept, fit.slope, fit.slope_se, fit.ci_low, fit.ci_high),
        (coefficients[0], slope, se, slope - half_width, slope + half_width),
        rtol=RTOL,
        atol=ATOL,
    )
    np.testing.assert_allclose(fit.residuals, residuals, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(fit.covariance, matrix, rtol=RTOL, atol=ATOL)


def _reference(xs, ys, years, bandwidth):
    x = np.column_stack((np.ones(len(xs)), xs))
    coefficients = np.linalg.lstsq(x, ys, rcond=None)[0]
    residuals = ys - x @ coefficients
    bread = np.linalg.inv(x.T @ x)
    df = len(xs) - x.shape[1]
    if bandwidth is None:
        covariance = (residuals @ residuals / df) * bread
    else:
        years = np.asarray(years)
        distances = np.abs(years[:, None] - years[None, :])
        weights = np.maximum(1 - distances / (bandwidth + 1), 0)
        scores = x * residuals[:, None]
        covariance = len(xs) / df * bread @ scores.T @ weights @ scores @ bread
    return coefficients, residuals, covariance, df


def test_classical_fit_matches_hand_calculated_matrix():
    # Centered x makes X'X diagonal with entries 5 and 10. RSS is 14.
    xs = [-2, -1, 0, 1, 2]
    residuals = [1, -2, 2, -2, 1]
    ys = [3 + 2 * x + error for x, error in zip(xs, residuals, strict=True)]
    sample = sample_from_xy(xs, ys, range(2000, 2005))

    fit = infer(sample, covariance="classical")

    _assert_fit(fit, (3, 2), residuals, np.diag([14 / 15, 14 / 30]), 3)


@pytest.mark.parametrize("bandwidth", [0, 2, None])
def test_heteroskedastic_fit_matches_numpy_reference(bandwidth):
    xs = [1, 2, 3, 4, 5, 6, 7, 8]
    ys = np.array([1, 3, 4, 6, 4, 12, 5, 16], dtype=float)
    years = range(2000, 2008)
    sample = sample_from_xy(xs, ys, years)

    classical = infer(sample, covariance="classical")
    hac = infer(sample, covariance="hac", bandwidth=bandwidth)

    assert hac.bandwidth == (2 if bandwidth is None else bandwidth)
    _assert_fit(classical, *_reference(xs, ys, years, None))
    _assert_fit(hac, *_reference(xs, ys, years, hac.bandwidth))
    assert (hac.intercept, hac.slope) == pytest.approx(
        (classical.intercept, classical.slope), rel=RTOL, abs=ATOL
    )
    assert not np.isclose(hac.slope_se, classical.slope_se)


def test_hac_uses_calendar_lags_for_serially_correlated_residuals():
    xs = [0, 1, 0, 1, 0, 1, 0, 1]
    ys = np.array([4, 7, 5, 3, 0, 1, 0, 1], dtype=float)
    years = [2000, 2001, 2002, 2005, 2006, 2007, 2010, 2011]
    sample = sample_from_xy(xs, ys, years)

    fit = infer(sample, covariance="hac", bandwidth=2)

    reference = _reference(xs, ys, years, 2)
    _assert_fit(fit, *reference)
    positional_covariance = _reference(xs, ys, range(8), 2)[2]
    assert not np.allclose(fit.covariance, positional_covariance, rtol=RTOL, atol=ATOL)
    residuals = reference[1]
    expected_correlation = np.corrcoef(
        residuals[[0, 1, 3, 4, 6]], residuals[[1, 2, 4, 5, 7]]
    )[0, 1]
    assert fit.serial_correlation == pytest.approx(
        expected_correlation, rel=RTOL, abs=ATOL
    )


@pytest.mark.parametrize(
    ("xs", "ys"),
    [
        pytest.param([1, 1, 1, 1, 1], [1, 2, 3, 4, 5], id="rank-deficient"),
        pytest.param([1, 2], [3, 4], id="short-window"),
        pytest.param([1, 2, 3, 4, 5], [3, 3, 3, 3, 3], id="constant-outcome"),
    ],
)
@pytest.mark.parametrize("covariance", ["classical", "hac"])
def test_invalid_fits_suppress_intervals(xs, ys, covariance):
    sample = sample_from_xy(xs, ys, range(2000, 2000 + len(xs)))

    fit = infer(sample, covariance=covariance)

    assert fit.status != "ok"
    assert fit.ci_low is None
    assert fit.ci_high is None


@pytest.mark.parametrize("bandwidth", [-1, 5, 1.5])
def test_hac_rejects_invalid_bandwidth(bandwidth):
    sample = sample_from_xy([1, 2, 3, 4, 5], [3, 6, 4, 8, 7], range(2000, 2005))

    with pytest.raises(ValueError):
        infer(sample, covariance="hac", bandwidth=bandwidth)
