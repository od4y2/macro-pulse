"""Independent matrix references for U18's 2008 split and trailing windows."""

import numpy as np
import pytest
from test_u17_inference import sample_from_xy

from macropulse.analysis.stability import analyze

T_CRITICAL = {8: 2.306004135204166, 15: 2.131449545559323, 16: 2.119905299221011}


def _assert_close(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=1e-8, atol=1e-9)


def _ols(design, ys):
    coefficients = np.linalg.lstsq(design, ys, rcond=None)[0]
    return coefficients, ys - design @ coefficients


def _hac_se(design, residuals, years, bandwidth, same_side=None):
    n, k = design.shape
    distances = np.abs(years[:, None] - years[None, :])
    weights = np.maximum(1 - distances / (bandwidth + 1), 0)
    if same_side is not None:
        weights *= same_side
    influence = np.linalg.pinv(design)[-1] * residuals
    return np.sqrt(n / (n - k) * influence @ weights @ influence)


def _t_pvalue(statistic, df):
    # Transform t = sqrt(df) * tan(theta) and integrate the Student tail.
    nodes, weights = np.polynomial.legendre.leggauss(64)
    upper = np.pi / 2

    def area(lower):
        half_width = (upper - lower) / 2
        angles = (upper + lower) / 2 + half_width * nodes
        return half_width * (weights @ np.cos(angles) ** (df - 1))

    return area(np.arctan(abs(statistic) / np.sqrt(df))) / area(0)


@pytest.mark.parametrize(
    ("intercept_shift", "slope_shift", "missing_year", "joint_break", "slope_break"),
    [
        pytest.param(0, 0, None, False, False, id="noisy-null"),
        pytest.param(4, 0, None, True, False, id="intercept-only"),
        pytest.param(0, 1.5, None, True, True, id="slope-break"),
        pytest.param(1, 1.5, 2009, True, True, id="calendar-gap"),
    ],
)
def test_split_matches_separate_ols_and_full_calendar_interaction(
    intercept_shift, slope_shift, missing_year, joint_break, slope_break
):
    years = np.arange(1998, 2018)
    xs = np.array([0, 2, 1, 4, 3, 2, 5, 4, 3, 6, 5, 2, 3, 6, 4, 7, 5, 8, 6, 5])
    noise = (
        np.array([3, -4, 1, 6, -2, -3, 4, 8, -6, 3, -4, 1, -3, 6, 7, -8, 3, -5, 3, 8])
        / 10
    )
    ys = 1 - 0.5 * xs + (years >= 2008) * (intercept_shift + slope_shift * xs) + noise
    keep = years != missing_year
    years, xs, ys = years[keep], xs[keep], ys[keep]
    post = years >= 2008
    split = analyze(sample_from_xy(xs, ys, years)).split

    restricted = np.column_stack((np.ones(xs.size), xs))
    before, before_errors = _ols(restricted[~post], ys[~post])
    after, after_errors = _ols(restricted[post], ys[post])
    _, restricted_errors = _ols(restricted, ys)
    unrestricted = np.column_stack((restricted, post, xs * post))
    coefficients, errors = _ols(unrestricted, ys)
    rss_restricted = restricted_errors @ restricted_errors
    rss_unrestricted = before_errors @ before_errors + after_errors @ after_errors
    df = xs.size - 4
    chow_f = (rss_restricted - rss_unrestricted) / 2 / (rss_unrestricted / df)
    chow_p = (1 + 2 * chow_f / df) ** (-df / 2)
    bandwidth = int(4 * (xs.size / 100) ** (2 / 9))
    se = _hac_se(unrestricted, errors, years, bandwidth)
    interaction = coefficients[-1]
    width = T_CRITICAL[df] * se

    assert split.status == "ok"
    assert (split.n_before, split.n_after) == ((~post).sum(), post.sum())
    assert (split.df_den, split.bandwidth) == (df, bandwidth)
    _assert_close((split.before_slope, split.after_slope), (before[1], after[1]))
    _assert_close(
        (split.rss_restricted, split.rss_unrestricted),
        (rss_restricted, rss_unrestricted),
    )
    _assert_close((split.chow_f, split.chow_p), (chow_f, chow_p))
    _assert_close(interaction, after[1] - before[1])
    _assert_close((split.interaction, split.interaction_se), (interaction, se))
    _assert_close(
        (split.ci_low, split.ci_high), (interaction - width, interaction + width)
    )
    _assert_close(split.interaction_p, _t_pvalue(interaction / se, df))
    assert (split.chow_p < 0.05) == joint_break
    assert (split.interaction_p < 0.05) == slope_break

    within_group = post[:, None] == post[None, :]
    assert not np.isclose(
        se, _hac_se(unrestricted, errors, years, bandwidth, within_group)
    )
    if missing_year is not None:
        assert not np.isclose(
            se, _hac_se(unrestricted, errors, np.arange(xs.size), bandwidth)
        )


def test_trailing_windows_use_ten_calendar_years_and_exclude_future_observations():
    years = np.arange(2001, 2015)
    years = years[years != 2003]
    xs = np.arange(years.size) % 4
    ys = 3 - 0.4 * xs + np.sin(years)
    ys[-1] = 10_000
    actual = analyze(sample_from_xy(xs, ys, years))
    windows = {window.end: window for window in actual.windows}
    assert tuple(windows) == tuple(range(2001, 2015))
    for end, n in [(2001, 1), (2003, 2), (2012, 9)]:
        window = windows[end]
        assert (window.start, window.n) == (end - 9, n)
        assert window.status != "ok"
        assert (window.slope, window.ci_low, window.ci_high) == (None, None, None)

    window = windows[2013]
    assert (window.start, window.end, window.n, window.status) == (2004, 2013, 10, "ok")
    use = (2004 <= years) & (years <= 2013)
    design = np.column_stack((np.ones(10), xs[use]))
    coefficients, residuals = _ols(design, ys[use])
    slope = coefficients[1]
    bandwidth = int(4 * (10 / 100) ** (2 / 9))
    half_width = T_CRITICAL[8] * _hac_se(design, residuals, years[use], bandwidth)
    assert window.bandwidth == bandwidth
    _assert_close(
        (window.slope, window.ci_low, window.ci_high),
        (slope, slope - half_width, slope + half_width),
    )
    truncated = analyze(sample_from_xy(xs[:-1], ys[:-1], years[:-1])).windows[-1]
    assert truncated == window


@pytest.mark.parametrize("case", ["short", "singular", "constant", "exact"])
def test_unavailable_split_has_missing_statistics(case):
    years = np.arange(2004 if case == "short" else 2002, 2016)
    post = years >= 2008
    xs = np.arange(years.size) % 4
    if case == "singular":
        xs[~post] = 1
    ys = 2 + xs + np.sin(years)
    if case == "constant":
        ys = np.full(years.size, 3)
    if case == "exact":
        ys = 2 + xs + post * (1 + 3 * xs)
    split = analyze(sample_from_xy(xs, ys, years)).split

    assert split.status != "ok"
    assert (split.n_before, split.n_after) == ((~post).sum(), post.sum())
    assert (split.chow_f, split.chow_p, split.interaction_p) == (None, None, None)
    assert (split.interaction_se, split.ci_low, split.ci_high) == (None, None, None)
