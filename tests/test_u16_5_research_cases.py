"""U16.5 worker B — independent fixture tests for ``features.research_cases``.

ALL DATA HERE IS FICTIONAL / SYNTHETIC / TEST-ONLY (every row
evidence_label="synthetic"). The USA/CHN GDP levels, the USA unemployment /
inflation / policy-rate series and the GDPC1 vintage chain below are invented
fixtures shaped like served ``ObservationOut`` rows — never presented as
observed macro data. No network, no DB, no clock reads.

Two layers, per evidence/U16.5/contract.md:

1. ENGINE CROSS-CHECKS (run against the EXISTING pure engines: pairing /
   regression / indexing / annual_comparison / replay / vintage_archive /
   revisions). They verify every hand-derived expected value used by the
   builder tests and pass independently of Agent A.
2. BUILDER / REGISTRY / PURITY tests against the FIXED module interface.
   ``macropulse.features.research_cases`` is Agent A's file, landing
   concurrently: it is imported guarded and an explicit fixture FAILS (never
   skips, never lowers an assertion) with a pending-A signal until it lands
   (the test_u16_4_chart_spec.py pattern).

INDEPENDENT expected values (a DIFFERENT method than the engines):
- Phillips slope via explicit RAW-MOMENT sums (n*Σxy − Σx*Σy)/(n*Σx² − (Σx)²)
  — the engine uses centered math.fsum; the fictional association is
  POSITIVE (0.7), pinning "do NOT assume a negative sign";
- GDP index via value/base_value*100 (the engine computes 100.0*raw/base and
  special-cases I(base)=100.0 exactly);
- rates headline OLS slope via raw-moment sums on the hand complete-year-mean
  pairs (the mean itself = explicit addition of the 12 month values /12, an
  engine-level intermediate cross-check, not a headline envelope key);
- vintage revision delta via plain subtraction revision − first_release
  (the engine uses exact Decimal(repr) arithmetic).
Headline tolerance 1e-9 throughout.

CONTRACT AMBIGUITY (reported, mirroring U16.4): the contract pins the
FeatureResult envelope and the six parameters metadata keys (sample_period,
countries, variables, lag, source, sample_size) but leaves values-row keys
"case-specific". The scanners below therefore accept a CLOSED list of
engine-native statistic keys at full precision anywhere in values/parameters
and FAIL LOUDLY when the headline statistic is absent — never a text-parse,
never a lowered assertion. Param overrides use the engines' canonical kwarg
names pinned in the contract anchors (lag_steps, base_period, cutoff,
aggregation).

Run:
  PYTHONPATH=src ~/venvs/mp-dev/bin/python -m pytest \
    tests/test_u16_5_research_cases.py -q -p no:cacheprovider
"""

from __future__ import annotations

import copy
import dataclasses
import inspect
import json
import math
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from macropulse.features.result import FeatureResult
from macropulse.views import (
    annual_comparison,
    indexing,
    pairing,
    regression,
    replay,
    revisions,
    vintage_archive,
)

try:
    from macropulse.features import research_cases as rc
except ModuleNotFoundError:  # Agent A's module is landing concurrently.
    rc = None


@pytest.fixture()
def research_cases():
    """Fail (not skip) with an explicit pending-A signal until A's module lands."""
    if rc is None:
        pytest.fail("pending-A: macropulse.features.research_cases has not landed yet")
    return rc


# --- synthetic served-row fixtures (the ObservationOut wire shape) --------------

VINTAGE = "2026-12-16"
RETRIEVAL = "2026-12-16T12:00:00Z"
GDPC1_ID = "gdp_real_level_usa"
GDPC1_UNIT = "billions_chained_2017_usd_saar"
GDPC1_PERIOD = "2024-01-01"  # 2024 Q1 (fictional values, U14-shaped chain)

META = {
    "unemployment_rate": {"name": "Unemployment, total (% of total labor force)"},
    "cpi_inflation": {"name": "Inflation, consumer prices (annual %)"},
    "gdp_real_level": {"name": "Real GDP level (constant local currency)"},
    "policy_rate": {"name": "Short-term policy rate"},
    GDPC1_ID: {"name": "Real GDP level (quarterly, chained 2017 dollars)"},
    "gdp_real_growth": {"name": "Real GDP growth (annual %)"},
}


def _row(
    indicator_id: str,
    period: str,
    value: float | None,
    *,
    unit: str,
    frequency: str,
    code: str,
    country: str = "USA",
    system: str = "world_bank",
    vintage: str = VINTAGE,
    release: str | None = None,
    retrieval: str = RETRIEVAL,
    sa: str = "not_seasonally_adjusted",
) -> dict:
    """One synthetic served observation row (the keys the engines read)."""
    return {
        "indicator_id": indicator_id,
        "country_iso3": country,
        "period": period,
        "value": value,
        "unit": unit,
        "frequency": frequency,
        "seasonal_adjustment": sa,
        "source": {
            "system": system,
            "code": code,
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": release if release is not None else f"{vintage}T13:30:00Z",
        "retrieval_time": retrieval,
        "vintage": vintage,
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None if value is not None else "synthetic_missing_value",
    }


def unemp(period: str, value: float | None) -> dict:
    return _row(
        "unemployment_rate",
        period,
        value,
        unit="percent",
        frequency="annual",
        code="SL.UEM.TOTL.ZS",
    )


def cpi(period: str, value: float | None) -> dict:
    return _row(
        "cpi_inflation",
        period,
        value,
        unit="percent_per_year",
        frequency="annual",
        code="FP.CPI.TOTL.ZG",
    )


def gdp_level(country: str, period: str, value: float | None) -> dict:
    return _row(
        "gdp_real_level",
        period,
        value,
        country=country,
        unit="constant_local_currency",
        frequency="annual",
        code="NY.GDP.MKTP.KN",
    )


def policy(period: str, value: float | None) -> dict:
    return _row(
        "policy_rate",
        period,
        value,
        unit="percent_per_annum",
        frequency="monthly",
        system="fred",
        code="FEDFUNDS",
    )


def gdpc1(
    value: float | None,
    vintage: str,
    *,
    release: str | None = None,
    retrieval: str = RETRIEVAL,
) -> dict:
    """One all-vintage GDPC1 row; default release = vintage midnight UTC
    (the U14 confirmed-release storage convention) != retrieval."""
    return _row(
        GDPC1_ID,
        GDPC1_PERIOD,
        value,
        unit=GDPC1_UNIT,
        frequency="quarterly",
        system="fred",
        code="GDPC1",
        vintage=vintage,
        release=release if release is not None else f"{vintage}T00:00:00Z",
        retrieval=retrieval,
        sa="seasonally_adjusted",
    )


# Phillips: FICTIONAL USA annual 2018-2022 with a POSITIVE association
# (slope +0.7 by hand) — the sign is computed from the data, never assumed.
PHILLIPS_X = {2018: 4.0, 2019: 5.0, 2020: 6.0, 2021: 7.0, 2022: 8.0}
PHILLIPS_Y = {2018: 2.0, 2019: 3.5, 2020: 3.0, 2021: 4.5, 2022: 5.0}


def _phillips_rows(years: list[int] | None = None) -> list[dict]:
    years = sorted(PHILLIPS_X) if years is None else years
    return [unemp(f"{y}-01-01", PHILLIPS_X[y]) for y in years] + [
        cpi(f"{y}-01-01", PHILLIPS_Y[y]) for y in years
    ]


def _raw_moment_slope(xs: list[float], ys: list[float]) -> float:
    """Independent OLS slope via explicit raw sums — NOT the engine's
    centered math.fsum path: (n*Σxy − Σx*Σy) / (n*Σx² − (Σx)²)."""
    n = len(xs)
    sum_x = sum(xs)
    sum_y = sum(ys)
    sum_xy = sum(x * y for x, y in zip(xs, ys, strict=True))
    sum_xx = sum(x * x for x in xs)
    return (n * sum_xy - sum_x * sum_y) / (n * sum_xx - sum_x * sum_x)


# GDP: FICTIONAL constant-LCU levels (different currencies, never sizes).
GDP_LEVELS = {
    "USA": {"2020-01-01": 19000.0, "2021-01-01": 20140.0, "2022-01-01": 20500.0},
    "CHN": {"2020-01-01": 95000.0, "2021-01-01": 102600.0, "2022-01-01": 99750.0},
}


def _gdp_rows(levels: dict) -> list[dict]:
    return [
        gdp_level(c, p, v) for c, periods in levels.items() for p, v in periods.items()
    ]


def _gdp_levels_bad_base(kind: str) -> dict:
    levels = {c: dict(periods) for c, periods in GDP_LEVELS.items()}
    if kind == "zero":
        levels["CHN"]["2020-01-01"] = 0.0
    elif kind == "null":
        levels["CHN"]["2020-01-01"] = None
    elif kind == "absent":
        del levels["CHN"]["2020-01-01"]
    return levels


def _hand_index_set(levels: dict, base_period: str) -> list[float]:
    """Independent indexing: value/base_value*100 for every observed raw."""
    out = []
    for periods in levels.values():
        base = periods[base_period]
        for value in periods.values():
            if value is not None:
                out.append(value / base * 100.0)
    return out


# Rates: FICTIONAL USA monthly policy rate. 2024 is 12-complete (ramp
# 3.1..4.2, hand mean 3.0 + 0.1*78/12 = 3.65); 2025 has only 11 months
# (flat 5.5) — its partial mean must NEVER surface (complete-year basis).
RATES_2024 = {m: round(3.0 + 0.1 * m, 2) for m in range(1, 13)}
RATES_2025_PARTIAL = {m: 5.5 for m in range(1, 12)}
RATES_HAND_MEAN = 3.65


def _policy_year(year: int, values: dict[int, float]) -> list[dict]:
    return [policy(f"{year}-{m:02d}-01", v) for m, v in sorted(values.items())]


def _rates_rows() -> list[dict]:
    return (
        _policy_year(2024, RATES_2024)
        + _policy_year(2025, RATES_2025_PARTIAL)
        + [cpi("2024-01-01", 2.8), cpi("2025-01-01", 3.4)]
    )


def _rates_gap_rows() -> list[dict]:
    """Complete 2022 (flat 2.4) + complete 2024; 2023 has NO policy rows.
    At lag 1 the Y2024 pair breaks (x_no_record at 2023) — never filled."""
    return (
        _policy_year(2022, dict.fromkeys(range(1, 13), 2.4))
        + _policy_year(2024, RATES_2024)
        + [cpi("2023-01-01", 2.1), cpi("2024-01-01", 2.8), cpi("2025-01-01", 3.4)]
    )


# Rates FIT fixture: FOUR complete calendar years (flat months => the hand
# complete-year mean is exactly the flat value) + an incomplete 2025 (11 months
# flat 5.5, never paired). The contracted headline statistic is the OLS SLOPE
# on the complete-year-mean pairs (the mean itself is an engine-level
# intermediate). Hand slopes via raw-moment sums on the (mean_X, CPI_Y) pairs:
#   lag 1: X{2021:2,2022:3,2023:4,2024:5} -> Y{2022:2.5,2023:2.8,2024:3.6,2025:3.9}
#          slope = (4*47.3 - 14*12.8)/(4*54 - 196) = 10/20 = 0.5  (n=4, ok)
#   lag 0: X{2021..2024} -> Y{2021:1.5,2022:2.5,2023:2.8,2024:3.6}
#          slope = (4*39.7 - 14*10.4)/20 = 13.2/20 = 0.66         (n=4, ok)
RATES_FIT_MEANS = {2021: 2.0, 2022: 3.0, 2023: 4.0, 2024: 5.0}
RATES_FIT_CPI = {2021: 1.5, 2022: 2.5, 2023: 2.8, 2024: 3.6, 2025: 3.9}
RATES_FIT_SLOPE_LAG1 = 0.5
RATES_FIT_SLOPE_LAG0 = 0.66
# gap fixture pairs (X2022 mean 2.4 -> Y2023 2.1), (X2024 mean 3.65 -> Y2025 3.4):
# slope = (2*17.45 - 6.05*5.5)/(2*19.0825 - 6.05**2) = 1.625/1.5625 = 1.04 (n=2).
RATES_GAP_SLOPE = 1.04


def _rates_fit_rows() -> list[dict]:
    rows: list[dict] = []
    for year, mean in RATES_FIT_MEANS.items():
        rows += _policy_year(year, dict.fromkeys(range(1, 13), mean))
    rows += _policy_year(2025, RATES_2025_PARTIAL)  # incomplete: never paired
    rows += [cpi(f"{y}-01-01", v) for y, v in RATES_FIT_CPI.items()]
    return rows


def _hand_mean_slope(pairs: list[tuple[float, float]]) -> float:
    """Independent OLS slope on hand complete-year-mean pairs (raw moments)."""
    return _raw_moment_slope([x for x, _ in pairs], [y for _, y in pairs])


# Vintage: FICTIONAL GDPC1 2024Q1 chain. Hand delta 22050.3 − 22000.1 = 50.2
# (plain float subtraction gives 50.19999999999982 — within 1e-9 of 50.2;
# the engine's exact Decimal path gives 50.2).
FIRST = gdpc1(22000.1, "2024-04-25")  # advance estimate, confirmed release
SECOND = gdpc1(22050.3, "2024-05-30")  # later revision, confirmed release
VINTAGE_HAND_DELTA = 50.2


def _vintage_rows() -> list[dict]:
    return [SECOND, FIRST]  # out of order: input order must never matter


def _proxy_rows() -> list[dict]:
    """release_time == retrieval_time: ingestion proxy, NO confirmed release."""
    return [
        gdpc1(22000.1, "2024-04-25", release=RETRIEVAL, retrieval=RETRIEVAL),
        gdpc1(22050.3, "2024-05-30", release=RETRIEVAL, retrieval=RETRIEVAL),
    ]


# --- envelope scanners (closed key lists; full precision; fail loudly) ----------

SLOPE_KEYS = {"slope", "ols_slope", "fit_slope"}
CI_KEYS = {"slope_ci_low", "slope_ci_high", "ci_low", "ci_high", "slope_ci"}
INDEX_KEYS = {"indexed", "index_value", "indexed_value", "index"}
MEAN_KEYS = {
    "mean",
    "annual_mean",
    "x_value",
    "x_mean",
    "annual_means",
    "complete_year_mean",
}
DELTA_KEYS = {"delta", "revision_delta"}
SAMPLE_METADATA_KEYS = {
    "sample_period",
    "countries",
    "variables",
    "lag",
    "source",
    "sample_size",
}
TOL = 1e-9


def _approx(a: float, b: float) -> bool:
    return abs(a - b) <= TOL


def _dicts(obj):
    """Every dict nested anywhere in a values/parameters structure."""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _dicts(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _dicts(v)


def _leaves(value):
    # Descend dicts AND lists/tuples: the headline envelope is values=[{...}],
    # so a dict must never be yielded as an opaque leaf (that would make every
    # numeric presence/absence scan vacuous).
    if isinstance(value, dict):
        for v in value.values():
            yield from _leaves(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _leaves(v)
    else:
        yield value


def _fields(result: FeatureResult, keys: set[str]) -> list:
    """Raw field values (INCLUDING None) under the closed key list."""
    out = []
    for d in _dicts([result.values, result.parameters]):
        for k, v in d.items():
            if k in keys:
                out.append(v)
    return out


def _numbers(result: FeatureResult, keys: set[str]) -> list[float]:
    return [
        v
        for v in _fields(result, keys)
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    ]


def _value_numbers(result: FeatureResult) -> list[float]:
    # Every numeric leaf anywhere in values (_leaves descends dicts + lists).
    return [
        v
        for v in _leaves(result.values)
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    ]


def _envelope_keys(result: FeatureResult) -> list[str]:
    keys: set[str] = set()
    for d in _dicts([result.values, result.parameters]):
        keys.update(d.keys())
    return sorted(keys)


def _assert_headline(
    result: FeatureResult, keys: set[str], expected: float, label: str
) -> None:
    found = _numbers(result, keys)
    assert found, (
        f"{label}: no full-precision statistic under {sorted(keys)} in the "
        f"envelope (keys present: {_envelope_keys(result)})"
    )
    assert any(_approx(v, expected) for v in found), (
        f"{label}: expected {expected!r} (independent hand computation), "
        f"found {found!r}"
    )


def _assert_sample_metadata(result: FeatureResult) -> None:
    missing = SAMPLE_METADATA_KEYS - set(result.parameters)
    assert not missing, f"parameters missing contract metadata: {sorted(missing)}"


def _fit_statuses(result: FeatureResult) -> list[str]:
    """Status strings from fit-like rows only (a pair/replay row's own
    'status' is not the fit status)."""
    out = []
    for d in _dicts([result.values, result.parameters]):
        if not ({"slope", "n", "df", "fit_status"} & set(d)):
            continue
        for k in ("status", "fit_status"):
            if isinstance(d.get(k), str):
                out.append(d[k])
    return out


def _assert_ci_suppressed(result: FeatureResult) -> None:
    for v in _fields(result, CI_KEYS):
        for leaf in _leaves(v):
            assert leaf is None, f"CI fabricated for a short sample: {leaf!r}"


def _assert_delta_unavailable(result: FeatureResult) -> None:
    for v in _fields(result, DELTA_KEYS):
        for leaf in _leaves(v):
            assert leaf is None, f"delta fabricated without proof: {leaf!r}"
    assert not any(v is True for v in _fields(result, {"verified"}))


def _assert_all_finite(result: FeatureResult) -> None:
    for v in _value_numbers(result):
        assert math.isfinite(v), f"non-finite fabricated figure: {v!r}"


def _named(result: FeatureResult) -> str:
    return " ".join(result.warnings + result.exclusions) + " " + result.text_summary


# --- the test-only FIFTH case (fictional; mirrors test_u16_3_market_adapter) -----

FIFTH_CASE_ID = "test-case-five"
FIFTH_VALUES = [1.0, 2.0, 3.0, 4.0]  # hand mean (1+2+3+4)/4 = 2.5


def _fifth_rows() -> list[dict]:
    return [
        _row(
            "gdp_real_growth",
            f"{y}-01-01",
            v,
            unit="percent_per_year",
            frequency="annual",
            code="NY.GDP.MKTP.KD.ZG",
        )
        for y, v in zip(range(2021, 2025), FIFTH_VALUES, strict=True)
    ]


def build_fifth_test_result(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> FeatureResult:
    """The fictional fifth builder: the SAME uniform signature + envelope."""
    observed = [o["value"] for o in observations if o["value"] is not None]
    mean = sum(observed) / len(observed) if observed else None
    merged = {"statistic": "mean", **(params or {})}
    return FeatureResult(
        feature_id=FIFTH_CASE_ID,
        values=[
            {
                "statistic": "mean",
                "value": mean,
                "n": len(observed),
                "evidence_label": "synthetic",
            }
        ],
        text_summary=(
            f"SYNTHETIC TEST DATA (fictional fifth case): mean {mean!r} "
            f"percent_per_year over {len(observed)} fictional years. "
            "Limitation: invented fixture, never observed; no causal claim."
        ),
        units=["percent_per_year"],
        dates=[o["period"] for o in observations],
        warnings=[] if observed else ["no observed values in the fictional fixture"],
        parameters={**merged, "sample_size": len(observed)},
    )


def fifth_fallback(
    observations: list[dict],
    indicator_by_id: dict[str, dict],
    *,
    params: dict | None = None,
) -> str:
    return build_fifth_test_result(
        observations, indicator_by_id, params=params
    ).text_summary


def _fifth_descriptor(module):
    return module.ResearchCaseDescriptor(
        id=FIFTH_CASE_ID,
        title="TEST Fifth Case (fictional)",
        question="SYNTHETIC: what is the mean of the four fictional values?",
        order=5,
        capabilities=frozenset({"descriptive_finding", "evidence_link"}),
        default_params={"statistic": "mean"},
        builder=build_fifth_test_result,
        fallback=fifth_fallback,
        widget_namespace=f"research-case-{FIFTH_CASE_ID}",
    )


# =================================================================================
# LAYER 1 — ENGINE CROSS-CHECKS (existing engines; verify the hand expectations)
# =================================================================================


def _phillips_sample(years: list[int] | None = None, lag: int = 0):
    rows = _phillips_rows(years)
    x_obs = [o for o in rows if o["indicator_id"] == "unemployment_rate"]
    y_obs = [o for o in rows if o["indicator_id"] == "cpi_inflation"]
    return pairing.build_pair_sample(
        x_obs,
        y_obs,
        x_indicator="unemployment_rate",
        y_indicator="cpi_inflation",
        mode="time_series",
        lag_steps=lag,
        x_transform="level",
        y_transform="level",
    )


def test_engine_phillips_fit_matches_raw_moment_slope() -> None:
    sample = _phillips_sample()
    fit = regression.fit_sample(sample)
    years = sorted(PHILLIPS_X)
    expected = _raw_moment_slope(
        [PHILLIPS_X[y] for y in years], [PHILLIPS_Y[y] for y in years]
    )
    # Hand: (5*115 − 30*18)/(5*190 − 900) = 35/50 = +0.7 (POSITIVE fixture).
    assert _approx(expected, 0.7)
    assert fit.n == 5
    assert fit.status == "ok"
    assert _approx(fit.slope, expected)
    assert _approx(fit.intercept, -0.6)  # 3.6 − 0.7*6, hand-derived
    assert fit.slope_ci_low < fit.slope < fit.slope_ci_high


def test_engine_phillips_lag_one_shifts_pairs_by_exact_calendar() -> None:
    sample = _phillips_sample(lag=1)
    fit = regression.fit_sample(sample)
    expected = _raw_moment_slope(
        [PHILLIPS_X[y] for y in (2018, 2019, 2020, 2021)],
        [PHILLIPS_Y[y] for y in (2019, 2020, 2021, 2022)],
    )
    assert _approx(expected, 0.6)  # hand: (4*91 − 22*16)/(4*126 − 484) = 12/20
    assert fit.n == 4
    assert _approx(fit.slope, expected)
    assert sample.matched_y_periods == (
        "2019-01-01",
        "2020-01-01",
        "2021-01-01",
        "2022-01-01",
    )


@pytest.mark.parametrize(
    ("years", "status"),
    [([2022], "insufficient_n"), ([2021, 2022], "insufficient_df")],
    ids=["n1", "n2"],
)
def test_engine_phillips_short_sample_suppresses_ci(years, status) -> None:
    fit = regression.fit_sample(_phillips_sample(years))
    assert fit.n == len(years)
    assert fit.status == status
    assert fit.status != "ok"
    assert fit.slope_ci_low is None
    assert fit.slope_ci_high is None


def test_engine_gdp_index_matches_value_over_base_times_100() -> None:
    rows = _gdp_rows(GDP_LEVELS)
    order = ["USA", "CHN"]
    assert indexing.eligible_common_bases(rows, order) == [
        "2020-01-01",
        "2021-01-01",
        "2022-01-01",
    ]
    series = indexing.indexed_series(rows, order, "2020-01-01")
    for country in order:
        base = GDP_LEVELS[country]["2020-01-01"]
        for row in series[country]:
            raw = GDP_LEVELS[country][row["period"]]
            assert row["raw"] == raw
            if row["period"] == "2020-01-01":
                assert row["indexed"] == 100.0  # EXACT by definition
            else:
                assert _approx(row["indexed"], raw / base * 100.0)
    # Hand headlines: CHN 2021 = 102600/95000*100 = 108.0; USA 2021 = 106.0.
    chn = {r["period"]: r["indexed"] for r in series["CHN"]}
    usa = {r["period"]: r["indexed"] for r in series["USA"]}
    assert _approx(chn["2021-01-01"], 108.0)
    assert _approx(usa["2021-01-01"], 106.0)
    assert _approx(chn["2022-01-01"], 105.0)


@pytest.mark.parametrize("kind", ["zero", "null", "absent"])
def test_engine_gdp_ineligible_base_guard(kind) -> None:
    rows = _gdp_rows(_gdp_levels_bad_base(kind))
    eligible = indexing.eligible_common_bases(rows, ["USA", "CHN"])
    assert "2020-01-01" not in eligible
    assert eligible == ["2021-01-01", "2022-01-01"]
    with pytest.raises(ValueError, match="not an eligible common base"):
        indexing.indexed_series(rows, ["USA", "CHN"], "2020-01-01")


def test_engine_rates_complete_year_mean_and_incomplete_exclusion() -> None:
    rows = _rates_rows()
    means = annual_comparison.complete_year_means(rows, ["USA"])
    assert set(means["USA"]) == {2024}  # 2025 has 11/12 months -> excluded
    entry = means["USA"][2024]
    expected = sum(RATES_2024.values()) / 12  # explicit addition
    assert _approx(expected, RATES_HAND_MEAN)  # hand: 3.0 + 0.1*78/12
    assert _approx(entry["mean"], expected)
    assert entry["months"] == 12
    coverage = annual_comparison.annual_incompatible_coverage(rows, ["USA"])
    assert coverage == [
        {
            "country": "USA",
            "year": 2025,
            "observed_months": 11,
            "missing_months": (12,),
        },
    ]


def _rates_sample(rows: list[dict], lag: int = 1, aggregation="annual_mean"):
    x_obs = [o for o in rows if o["indicator_id"] == "policy_rate"]
    y_obs = [o for o in rows if o["indicator_id"] == "cpi_inflation"]
    return pairing.build_pair_sample(
        x_obs,
        y_obs,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        mode="time_series",
        lag_steps=lag,
        x_transform="level",
        y_transform="level",
        aggregation=aggregation,
    )


def test_engine_rates_lag_one_pairs_complete_year_mean() -> None:
    sample = _rates_sample(_rates_rows(), lag=1)
    assert len(sample.points) == 1
    point = sample.points[0]
    assert point.x_period == "2024-01-01"
    assert point.y_period == "2025-01-01"
    assert _approx(point.x_value, RATES_HAND_MEAN)
    assert point.x_aggregation_n == 12
    assert point.y_value == 3.4


def _rates_complete_sample(rows: list[dict], lag: int):
    """Mirror the builder's COMPLETE-year basis: filter monthly X rows to the
    calendar years that are 12-complete, THEN pair with annual_mean. (Raw
    pairing on unfiltered rows would observed-member-average the partial 2025.)
    """
    x_obs = [o for o in rows if o["indicator_id"] == "policy_rate"]
    y_obs = [o for o in rows if o["indicator_id"] == "cpi_inflation"]
    means = annual_comparison.complete_year_means(x_obs, ["USA"])
    x_complete = [
        o for o in x_obs if int(o["period"][:4]) in means.get(o["country_iso3"], {})
    ]
    return pairing.build_pair_sample(
        x_complete,
        y_obs,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        mode="time_series",
        lag_steps=lag,
        x_transform="level",
        y_transform="level",
        aggregation="annual_mean",
        country_order=["USA"],
    )


def test_engine_rates_fit_slope_matches_raw_moment_on_hand_means() -> None:
    # lag 1: four complete-year-mean pairs -> defined slope 0.5 (status ok).
    sample = _rates_complete_sample(_rates_fit_rows(), lag=1)
    fit = regression.fit_sample(sample)
    pairs = [
        (RATES_FIT_MEANS[y], RATES_FIT_CPI[y + 1]) for y in (2021, 2022, 2023, 2024)
    ]
    expected = _hand_mean_slope(pairs)
    assert _approx(expected, RATES_FIT_SLOPE_LAG1)
    assert fit.n == 4
    assert fit.status == "ok"
    assert _approx(fit.slope, expected)
    assert fit.slope_ci_low < fit.slope < fit.slope_ci_high
    # lag 0: the incomplete 2025 never pairs; slope 0.66 on the four aligned.
    sample0 = _rates_complete_sample(_rates_fit_rows(), lag=0)
    fit0 = regression.fit_sample(sample0)
    pairs0 = [(RATES_FIT_MEANS[y], RATES_FIT_CPI[y]) for y in (2021, 2022, 2023, 2024)]
    expected0 = _hand_mean_slope(pairs0)
    assert _approx(expected0, RATES_FIT_SLOPE_LAG0)
    assert fit0.n == 4
    assert _approx(fit0.slope, expected0)
    assert all(p.x_period != "2025-01-01" for p in sample0.points)


def test_engine_rates_incompatible_without_documented_aggregation_raises() -> None:
    # monthly X annual WITHOUT annual_mean: rejected, never silently resampled.
    with pytest.raises(ValueError, match="incompatible frequencies") as exc:
        _rates_sample(_rates_rows(), lag=1, aggregation=None)
    message = str(exc.value)
    assert "'monthly'" in message
    assert "'annual'" in message


def test_engine_rates_gap_at_lag_is_x_no_record_never_filled() -> None:
    sample = _rates_sample(_rates_gap_rows(), lag=1)
    assert len(sample.points) == 2
    assert {p.x_period for p in sample.points} == {"2022-01-01", "2024-01-01"}
    assert _approx(sample.points[0].x_value, 2.4)
    assert _approx(sample.points[1].x_value, RATES_HAND_MEAN)
    gaps = [
        e
        for e in sample.exclusions
        if e.reason == "x_no_record" and e.x_period == "2023-01-01"
    ]
    assert len(gaps) == 1
    assert gaps[0].y_period == "2024-01-01"
    assert all(p.x_period != "2023-01-01" for p in sample.points)
    # n=2: the slope IS defined (1.04) but the CI is not (insufficient_df).
    fit = regression.fit_sample(sample)
    expected = _hand_mean_slope([(2.4, 2.1), (RATES_HAND_MEAN, 3.4)])
    assert _approx(expected, RATES_GAP_SLOPE)
    assert fit.n == 2
    assert fit.status == "insufficient_df"
    assert _approx(fit.slope, expected)
    assert fit.slope_ci_low is None
    assert fit.slope_ci_high is None


def test_engine_vintage_delta_matches_hand_subtraction() -> None:
    rows = _vintage_rows()
    tp = vintage_archive.three_timepoints(
        rows, "USA", GDPC1_ID, GDPC1_UNIT, GDPC1_PERIOD
    )
    assert tp.first_release == date(2024, 4, 25)
    assert tp.revision_cutoff == date(2024, 5, 30)
    assert tp.first_value == 22000.1
    assert tp.revision_value == 22050.3
    # Independent hand delta (plain subtraction) vs the engine's exact Decimal.
    assert _approx(22050.3 - 22000.1, VINTAGE_HAND_DELTA)
    assert tp.delta == 50.2  # exact Decimal(repr) arithmetic
    assert tp.verified is True
    chains = revisions.build_revision_chains(rows)
    assert len(chains) == 1
    assert chains[0].status == "ok"
    assert chains[0].delta == 50.2


def test_engine_vintage_no_confirmed_release_is_unavailable() -> None:
    rows = _proxy_rows()
    result = replay.replay_at_cutoff(rows, None)
    assert result.archive_state == "unavailable"
    assert result.selections[0].status == "no_confirmed_release"
    assert result.selections[0].selected_value is None
    tp = vintage_archive.three_timepoints(
        rows, "USA", GDPC1_ID, GDPC1_UNIT, GDPC1_PERIOD
    )
    assert tp.verified is False
    assert tp.delta is None


def test_engine_vintage_cutoff_just_before_release_no_lookahead() -> None:
    rows = _vintage_rows()
    before = replay.replay_at_cutoff(rows, date(2024, 4, 24))
    sel = before.selections[0]
    assert sel.status == "after_cutoff"
    assert sel.selected_value is None
    assert sel.selected_row is None
    # The cutoff is INCLUSIVE: on the release day itself the first estimate
    # is public; the later revision is still not.
    on_day = replay.replay_at_cutoff(rows, date(2024, 4, 25))
    assert on_day.selections[0].status == "ok"
    assert on_day.selections[0].selected_value == 22000.1
    assert on_day.selections[0].selected_vintage == "2024-04-25"
    later = replay.replay_at_cutoff(rows, date(2024, 5, 30))
    assert later.selections[0].selected_value == 22050.3


def test_engine_vintage_single_vintage_delta_none() -> None:
    chains = revisions.build_revision_chains([FIRST])
    assert chains[0].status == "single_vintage"
    assert chains[0].delta is None  # UNAVAILABLE, never zero
    tp = vintage_archive.three_timepoints(
        [FIRST], "USA", GDPC1_ID, GDPC1_UNIT, GDPC1_PERIOD
    )
    assert tp.delta is None
    assert tp.verified is False
    assert tp.revision_cutoff is None


# =================================================================================
# LAYER 2 — BUILDERS against the fixed contract (pending-A until the module lands)
# =================================================================================


def test_phillips_headline_slope_matches_independent_hand_computation(
    research_cases,
) -> None:
    result = research_cases.build_phillips_result(_phillips_rows(), META)
    assert isinstance(result, FeatureResult)
    assert result.feature_id == "phillips_curve"
    years = sorted(PHILLIPS_X)
    expected = _raw_moment_slope(
        [PHILLIPS_X[y] for y in years], [PHILLIPS_Y[y] for y in years]
    )
    assert _approx(expected, 0.7)
    assert expected > 0  # the fixture association is POSITIVE: no sign assumption
    _assert_headline(result, SLOPE_KEYS, expected, "phillips slope")
    for v in _numbers(result, SLOPE_KEYS):
        assert _approx(v, expected)
    _assert_sample_metadata(result)
    params = result.parameters
    assert params["sample_size"] == 5  # n = number of pairs
    assert params["lag"] == 0
    assert "USA" in str(params["countries"])
    variables = str(params["variables"])
    assert "unemployment_rate" in variables
    assert "cpi_inflation" in variables
    assert "2018" in str(params["sample_period"])
    assert "2022" in str(params["sample_period"])
    # The contract pins that `source` is carried, not its spelling: accept the
    # served display label OR the raw system token, but BOTH series codes must
    # be named (format-independent, stronger than a single-token check).
    source = str(params["source"])
    assert "SL.UEM.TOTL.ZS" in source
    assert "FP.CPI.TOTL.ZG" in source
    assert result.text_summary.strip()


def test_phillips_params_merge_lag_override(research_cases) -> None:
    result = research_cases.build_phillips_result(
        _phillips_rows(), META, params={"lag_steps": 1}
    )
    expected = _raw_moment_slope(
        [PHILLIPS_X[y] for y in (2018, 2019, 2020, 2021)],
        [PHILLIPS_Y[y] for y in (2019, 2020, 2021, 2022)],
    )
    assert _approx(expected, 0.6)
    _assert_headline(result, SLOPE_KEYS, expected, "phillips lag-1 slope")
    assert result.parameters["lag_steps"] == 1  # canonical merged params
    assert result.parameters["lag"] == 1
    assert result.parameters["sample_size"] == 4


@pytest.mark.parametrize("years", [[2022], [2021, 2022]], ids=["n1", "n2"])
def test_phillips_short_sample_ci_none_status_not_ok(research_cases, years) -> None:
    result = research_cases.build_phillips_result(_phillips_rows(years), META)
    _assert_ci_suppressed(result)
    statuses = _fit_statuses(result)
    assert all(s != "ok" for s in statuses)
    labeled = (
        bool(statuses)
        or any("insufficient" in w.lower() for w in result.warnings)
        or "insufficient" in result.text_summary.lower()
    )
    assert labeled, "a short sample must carry its closed fit-status label"
    assert result.parameters["sample_size"] == len(years)


def test_gdp_headline_index_matches_independent_hand_computation(
    research_cases,
) -> None:
    result = research_cases.build_gdp_result(_gdp_rows(GDP_LEVELS), META)
    assert isinstance(result, FeatureResult)
    assert result.feature_id == "us_china_gdp"
    headline = GDP_LEVELS["CHN"]["2021-01-01"] / GDP_LEVELS["CHN"]["2020-01-01"] * 100
    assert _approx(headline, 108.0)  # 102600/95000*100, hand-derived
    expected_set = _hand_index_set(GDP_LEVELS, "2020-01-01")
    found = _numbers(result, INDEX_KEYS)
    assert found, f"no indexed statistic in envelope: {_envelope_keys(result)}"
    assert any(_approx(v, headline) for v in found)
    # EVERY index number must be an independently computed own-base index —
    # a cross-country SIZE ratio (e.g. 102600/19000*100) is never a member.
    for v in found:
        assert any(_approx(v, e) for e in expected_set), f"fabricated index {v!r}"
    assert any(v == 100.0 for v in found)  # I(base) = 100.0 EXACT
    _assert_sample_metadata(result)
    countries = str(result.parameters["countries"])
    assert "USA" in countries
    assert "CHN" in countries
    assert result.text_summary.strip()


def test_gdp_base_period_override(research_cases) -> None:
    result = research_cases.build_gdp_result(
        _gdp_rows(GDP_LEVELS), META, params={"base_period": "2021-01-01"}
    )
    assert result.parameters["base_period"] == "2021-01-01"  # merged params
    expected_set = _hand_index_set(GDP_LEVELS, "2021-01-01")
    headline = GDP_LEVELS["USA"]["2022-01-01"] / GDP_LEVELS["USA"]["2021-01-01"] * 100
    found = _numbers(result, INDEX_KEYS)
    assert any(_approx(v, headline) for v in found)
    for v in found:
        assert any(_approx(v, e) for e in expected_set), f"fabricated index {v!r}"
    assert any(v == 100.0 for v in found)


@pytest.mark.parametrize("kind", ["zero", "null", "absent"])
def test_gdp_ineligible_base_warns_and_never_fabricates(research_cases, kind) -> None:
    levels = _gdp_levels_bad_base(kind)
    rows = _gdp_rows(levels)
    eligible = indexing.eligible_common_bases(rows, ["USA", "CHN"])
    assert "2020-01-01" not in eligible  # the guard premise, cross-checked
    allowed = [e for b in eligible for e in _hand_index_set(levels, b)]
    # REQUEST the zero/missing base year: the eligible_common_bases guard
    # (indexing.py:156) warns naming the base + draws an EMPTY indexed path
    # (never a raise, never a fabricated index).
    result = research_cases.build_gdp_result(
        rows, META, params={"base_period": "2020-01-01"}
    )
    assert isinstance(result, FeatureResult)
    assert result.warnings, "an ineligible base must be named, never silent"
    assert any("base" in w.lower() for w in result.warnings)
    assert any("2020" in w for w in result.warnings)  # names the ineligible base
    assert _numbers(result, INDEX_KEYS) == []  # empty indexed, never fabricated
    _assert_all_finite(result)
    # DEFAULT params pick the earliest ELIGIBLE base (no warning); every index
    # is an independently computed eligible-base index, never the ineligible one.
    default = research_cases.build_gdp_result(rows, META)
    found = _numbers(default, INDEX_KEYS)
    assert found, "the default path draws an eligible-base indexed path"
    for v in found:
        assert any(_approx(v, e) for e in allowed), f"fabricated index {v!r}"


def test_rates_headline_slope_matches_independent_hand_computation(
    research_cases,
) -> None:
    # The contracted headline statistic is the OLS SLOPE on complete-year-mean
    # pairs (keys: slope, slope_ci_low/high, status, n, complete_years, lag).
    # The complete-year MEAN is an intermediate, verified at engine level
    # (test_engine_rates_complete_year_mean...). Reproduce the slope by hand.
    result = research_cases.build_rates_result(_rates_fit_rows(), META)
    assert isinstance(result, FeatureResult)
    assert result.feature_id == "rates_inflation"
    pairs = [
        (RATES_FIT_MEANS[y], RATES_FIT_CPI[y + 1]) for y in (2021, 2022, 2023, 2024)
    ]
    expected = _hand_mean_slope(pairs)  # raw-moment sums, independent of engine
    assert _approx(expected, RATES_FIT_SLOPE_LAG1)  # hand: 10/20 = 0.5
    _assert_headline(result, SLOPE_KEYS, expected, "rates lag-1 slope")
    for v in _numbers(result, SLOPE_KEYS):
        assert _approx(v, expected)
    # The 11-month 2025 partial mean (5.5) must NEVER surface: the case is the
    # COMPLETE-calendar-year basis, not an observed-member average.
    assert not any(_approx(v, 5.5) for v in _value_numbers(result))
    for cy in _fields(result, {"complete_years"}):
        assert 2025 not in cy  # the incomplete year is never a complete year
    _assert_sample_metadata(result)
    assert result.parameters["lag"] == 1
    assert result.parameters["sample_size"] == 4  # four complete-year pairs
    statuses = _fit_statuses(result)
    assert statuses and all(s == "ok" for s in statuses)
    assert result.text_summary.strip()


def test_rates_lag_zero_override_excludes_incomplete_year(research_cases) -> None:
    result = research_cases.build_rates_result(
        _rates_fit_rows(), META, params={"lag_steps": 0}
    )
    assert result.parameters["lag_steps"] == 0  # canonical merged params
    assert result.parameters["lag"] == 0
    # At lag 0 a partial-averaging implementation would pair X(2025)=5.5 with
    # Y(2025); the complete-year basis forbids it. The four complete years align
    # with CPI 2021..2024 (Y2025 dropped: 2025 incomplete), giving slope 0.66.
    pairs0 = [(RATES_FIT_MEANS[y], RATES_FIT_CPI[y]) for y in (2021, 2022, 2023, 2024)]
    expected = _hand_mean_slope(pairs0)
    assert _approx(expected, RATES_FIT_SLOPE_LAG0)  # hand: 13.2/20 = 0.66
    _assert_headline(result, SLOPE_KEYS, expected, "rates lag-0 slope")
    assert result.parameters["sample_size"] == 4
    assert result.dates == [
        "2021-01-01",
        "2022-01-01",
        "2023-01-01",
        "2024-01-01",
    ]  # Y(2025) absent: 2025 incomplete
    # The 11-month partial mean (5.5) must NEVER surface as a value.
    assert not any(_approx(v, 5.5) for v in _value_numbers(result))
    named = _named(result)
    assert "2025" in named or "incomplete" in named.lower()


def test_rates_incompatible_frequencies_rejected_never_resampled(
    research_cases,
) -> None:
    # Without the documented annual_mean aggregation the monthly X annual
    # pair is incompatible: refused (raise) or explicitly warned — never
    # silently resampled into pairs.
    try:
        result = research_cases.build_rates_result(
            _rates_rows(), META, params={"aggregation": None}
        )
    except ValueError:
        return
    assert result.warnings
    assert any(
        "incompatible" in w.lower() or "frequenc" in w.lower() for w in result.warnings
    )
    assert _numbers(result, MEAN_KEYS) == []
    assert result.parameters.get("sample_size") in (0, None)


def test_rates_gap_at_lag_slope_and_never_filled(research_cases) -> None:
    result = research_cases.build_rates_result(_rates_gap_rows(), META)
    # At lag 1 the Y(2024) pair needs X(2023), which has NO served rows: the
    # x_no_record exclusion drops it (never filled). Only Y(2023)<-X(2022) and
    # Y(2025)<-X(2024) pair, so the matched Y periods are 2023 and 2025 alone.
    assert result.parameters["sample_size"] == 2
    assert result.dates == ["2023-01-01", "2025-01-01"]  # Y(2024) absent
    for d in _dicts(result.values):
        x_period = d.get("x_period")
        assert x_period is None or not str(x_period).startswith("2023")
    # n=2: the slope IS defined (hand 1.04) but the CI is not (insufficient_df).
    expected = _hand_mean_slope([(2.4, 2.1), (RATES_HAND_MEAN, 3.4)])
    assert _approx(expected, RATES_GAP_SLOPE)
    _assert_headline(result, SLOPE_KEYS, expected, "rates gap slope")
    _assert_ci_suppressed(result)
    statuses = _fit_statuses(result)
    assert statuses and all(s != "ok" for s in statuses)
    _assert_all_finite(result)


def test_vintage_headline_delta_matches_independent_subtraction(
    research_cases,
) -> None:
    result = research_cases.build_vintage_result(_vintage_rows(), META)
    assert isinstance(result, FeatureResult)
    assert result.feature_id == "policymakers_knew"
    # Independent method: plain subtraction revision − first_release.
    assert _approx(22050.3 - 22000.1, VINTAGE_HAND_DELTA)
    _assert_headline(result, DELTA_KEYS, VINTAGE_HAND_DELTA, "vintage delta")
    for v in _numbers(result, DELTA_KEYS):
        assert _approx(v, VINTAGE_HAND_DELTA)
    for v in _numbers(result, {"first_value"}):
        assert _approx(v, 22000.1)
    for v in _numbers(result, {"revision_value"}):
        assert _approx(v, 22050.3)
    assert not any(v is False for v in _fields(result, {"verified"}))
    _assert_sample_metadata(result)
    assert GDPC1_ID in str(result.parameters["variables"])
    assert result.text_summary.strip()


def test_vintage_no_confirmed_release_excluded(research_cases) -> None:
    result = research_cases.build_vintage_result(_proxy_rows(), META)
    _assert_delta_unavailable(result)
    named = " ".join(result.warnings + result.exclusions).lower()
    assert "release" in named or "confirmed" in named
    _assert_all_finite(result)


def test_vintage_cutoff_just_before_release_no_lookahead(research_cases) -> None:
    result = research_cases.build_vintage_result(
        _vintage_rows(), META, params={"cutoff": "2024-04-24"}
    )
    # NO look-ahead: the cutoff (2024-04-24) is BEFORE the first confirmed
    # release (2024-04-25), so nothing is public — the headline first-release /
    # revision / delta / verified are gated to None / not-verified, and neither
    # estimate may appear as a value. (Main owns this gating semantics.)
    _assert_delta_unavailable(result)
    nums = _value_numbers(result)
    assert not any(_approx(v, 22000.1) or _approx(v, 22050.3) for v in nums)
    named = " ".join(result.warnings + result.exclusions).lower()
    assert "cutoff" in named or "after_cutoff" in named or "release" in named


def test_vintage_cutoff_on_release_day_is_inclusive(research_cases) -> None:
    result = research_cases.build_vintage_result(
        _vintage_rows(), META, params={"cutoff": "2024-04-25"}
    )
    # INCLUSIVE UTC day cutoff: ON the first-release day (2024-04-25) the first
    # estimate (22000.1) IS public; the later revision (2024-05-30, 22050.3) is
    # NOT yet public, so it must not appear and the revision delta stays None.
    nums = _value_numbers(result)
    assert any(_approx(v, 22000.1) for v in nums)  # first estimate IS public
    assert not any(_approx(v, 22050.3) for v in nums)  # revision is NOT yet
    _assert_delta_unavailable(result)


def test_vintage_single_vintage_delta_none(research_cases) -> None:
    result = research_cases.build_vintage_result([FIRST], META)
    _assert_delta_unavailable(result)
    assert result.warnings, "a single vintage is named, never a zero revision"
    named = _named(result).lower()
    assert "single" in named or "revision" in named or "vintage" in named


def test_builders_never_mutate_the_served_rows(research_cases) -> None:
    fixtures = [
        (research_cases.build_phillips_result, _phillips_rows()),
        (research_cases.build_gdp_result, _gdp_rows(GDP_LEVELS)),
        (research_cases.build_rates_result, _rates_rows()),
        (research_cases.build_vintage_result, _vintage_rows()),
    ]
    for builder, rows in fixtures:
        before = copy.deepcopy(rows)
        builder(rows, META)
        assert rows == before


# =================================================================================
# LAYER 3 — REGISTRY CONTRACT + the test-only FIFTH case + purity
# =================================================================================


def test_known_case_capabilities_exact_closed_vocabulary(research_cases) -> None:
    assert research_cases.KNOWN_CASE_CAPABILITIES == frozenset(
        {
            "scatter_fit",
            "indexed_paths",
            "annual_means_lag",
            "vintage_replay",
            "descriptive_finding",
            "evidence_link",
            "editable_controls",
        }
    )


def test_default_registry_registers_exactly_four_cases_in_order(
    research_cases,
) -> None:
    registry = research_cases.build_default_case_registry()
    expected_ids = (
        "phillips_curve",
        "us_china_gdp",
        "rates_inflation",
        "policymakers_knew",
    )
    assert registry.ids() == expected_ids
    assert len(registry) == 4
    ordered = registry.ordered()
    assert [d.id for d in ordered] == list(expected_ids)
    assert [d.order for d in ordered] == sorted(d.order for d in ordered)
    builders = {
        "phillips_curve": research_cases.build_phillips_result,
        "us_china_gdp": research_cases.build_gdp_result,
        "rates_inflation": research_cases.build_rates_result,
        "policymakers_knew": research_cases.build_vintage_result,
    }
    for d in ordered:
        assert d.builder is builders[d.id]
        assert d.widget_namespace == f"research-case-{d.id}"
        assert d.capabilities <= research_cases.KNOWN_CASE_CAPABILITIES
        assert d.capabilities, "a case declares the capabilities it uses"
        assert isinstance(d.title, str) and d.title
        assert isinstance(d.question, str) and d.question
        assert isinstance(d.default_params, dict)
        assert callable(d.fallback)


def test_registry_get_has_and_missing_id(research_cases) -> None:
    registry = research_cases.build_default_case_registry()
    assert registry.get("phillips_curve") is research_cases.PHILLIPS_DESCRIPTOR
    assert registry.get("us_china_gdp") is research_cases.GDP_DESCRIPTOR
    assert registry.get("rates_inflation") is research_cases.RATES_DESCRIPTOR
    assert registry.get("policymakers_knew") is research_cases.VINTAGE_DESCRIPTOR
    assert registry.has("phillips_curve")
    assert not registry.has("no-such-case")
    with pytest.raises(KeyError):
        registry.get("no-such-case")


def test_duplicate_case_id_rejected(research_cases) -> None:
    registry = research_cases.build_default_case_registry()
    with pytest.raises(ValueError, match="(?i)duplicate"):
        registry.register(
            dataclasses.replace(research_cases.PHILLIPS_DESCRIPTOR, order=9)
        )
    assert len(registry) == 4
    assert registry.ids() == (
        "phillips_curve",
        "us_china_gdp",
        "rates_inflation",
        "policymakers_knew",
    )


@pytest.mark.parametrize("bad_id", ["", 123], ids=["empty", "non-string"])
def test_empty_or_non_string_id_rejected(research_cases, bad_id) -> None:
    registry = research_cases.build_default_case_registry()
    descriptor = dataclasses.replace(research_cases.GDP_DESCRIPTOR, id=bad_id)
    with pytest.raises(ValueError, match="id"):
        registry.register(descriptor)
    assert len(registry) == 4


@pytest.mark.parametrize("transform", ["forecast", "interpolate"])
def test_capability_outside_vocabulary_rejected(research_cases, transform) -> None:
    # A FRESH id (not an already-registered default id) isolates the capability
    # guard: id validation precedes capabilities, so reusing id="rates_inflation"
    # would trip the duplicate-id guard first and mask the unsupported-transform
    # rejection the contract pins.
    registry = research_cases.ResearchCaseRegistry()
    descriptor = dataclasses.replace(
        research_cases.RATES_DESCRIPTOR,
        id="bad_case",
        capabilities=research_cases.RATES_DESCRIPTOR.capabilities | {transform},
    )
    with pytest.raises(ValueError, match=transform):
        registry.register(descriptor)
    assert len(registry) == 0


@pytest.mark.parametrize(
    "case_id",
    ["phillips_curve", "us_china_gdp", "rates_inflation", "policymakers_knew"],
)
def test_descriptor_fallback_is_component_free_text(research_cases, case_id) -> None:
    rows = {
        "phillips_curve": _phillips_rows(),
        "us_china_gdp": _gdp_rows(GDP_LEVELS),
        "rates_inflation": _rates_rows(),
        "policymakers_knew": _vintage_rows(),
    }[case_id]
    descriptor = research_cases.build_default_case_registry().get(case_id)
    text = descriptor.fallback(rows, META)
    assert isinstance(text, str)
    assert text.strip()


# --- the FIFTH case: registration through the SAME boundary, by ONE call ---------


def test_fifth_case_registers_by_only_calling_register(research_cases) -> None:
    registry = research_cases.build_default_case_registry()
    descriptor = _fifth_descriptor(research_cases)
    # ONE call — no edit to the macro calculation, navigation core or schema.
    returned = registry.register(descriptor)
    assert returned is descriptor
    assert len(registry) == 5
    assert registry.has(FIFTH_CASE_ID)
    assert registry.get(FIFTH_CASE_ID) is descriptor
    assert registry.ids() == (
        "phillips_curve",
        "us_china_gdp",
        "rates_inflation",
        "policymakers_knew",
        FIFTH_CASE_ID,
    )


def test_fifth_case_coexists_and_ordered_sorts_by_order(research_cases) -> None:
    registry = research_cases.build_default_case_registry()
    registry.register(_fifth_descriptor(research_cases))
    assert [d.id for d in registry.ordered()][-1] == FIFTH_CASE_ID
    # A FRESH registry with REVERSED registration order proves ordered()
    # sorts by declared order, not registration order.
    fresh = research_cases.ResearchCaseRegistry()
    fresh.register(_fifth_descriptor(research_cases))  # order 5, FIRST
    fresh.register(research_cases.PHILLIPS_DESCRIPTOR)  # order 0-ish, SECOND
    assert [d.id for d in fresh.ordered()] == ["phillips_curve", FIFTH_CASE_ID]
    # The four default builders are untouched by the fifth registration.
    assert (
        registry.get("phillips_curve").builder is research_cases.build_phillips_result
    )
    assert registry.get("us_china_gdp").builder is research_cases.build_gdp_result
    assert registry.get("rates_inflation").builder is research_cases.build_rates_result
    assert (
        registry.get("policymakers_knew").builder is research_cases.build_vintage_result
    )


def test_fifth_case_builder_runs_via_the_same_path(research_cases) -> None:
    registry = research_cases.build_default_case_registry()
    registry.register(_fifth_descriptor(research_cases))
    builder = registry.get(FIFTH_CASE_ID).builder
    result = builder(_fifth_rows(), META, params={"statistic": "mean"})
    assert isinstance(result, FeatureResult)
    assert result.feature_id == FIFTH_CASE_ID
    expected = sum(FIFTH_VALUES) / len(FIFTH_VALUES)  # hand: (1+2+3+4)/4
    assert _approx(expected, 2.5)
    _assert_headline(result, {"value", "mean"}, expected, "fifth-case mean")
    assert result.parameters["statistic"] == "mean"  # merged params
    assert result.parameters["sample_size"] == 4
    assert "SYNTHETIC TEST DATA" in result.text_summary
    fallback_text = registry.get(FIFTH_CASE_ID).fallback(_fifth_rows(), META)
    assert isinstance(fallback_text, str)
    assert fallback_text == result.text_summary


def test_fifth_registration_leaves_default_results_byte_unchanged(
    research_cases,
) -> None:
    rows = _phillips_rows()
    before = research_cases.build_phillips_result(rows, META)
    registry = research_cases.build_default_case_registry()
    registry.register(_fifth_descriptor(research_cases))
    after = registry.get("phillips_curve").builder(rows, META)
    assert json.dumps(after.values, sort_keys=True) == json.dumps(
        before.values, sort_keys=True
    )
    assert after.parameters == before.parameters


def test_duplicate_fifth_and_unsupported_capability_rejected(research_cases) -> None:
    registry = research_cases.build_default_case_registry()
    descriptor = _fifth_descriptor(research_cases)
    registry.register(descriptor)
    with pytest.raises(ValueError, match="(?i)duplicate"):
        registry.register(dataclasses.replace(descriptor, order=9))
    unsupported = dataclasses.replace(
        descriptor, capabilities=descriptor.capabilities | {"forecast"}
    )
    with pytest.raises(ValueError, match="forecast"):
        research_cases.ResearchCaseRegistry().register(unsupported)
    assert len(registry) == 5
    assert registry.ids()[-1] == FIFTH_CASE_ID


# --- purity: source-level pin + FRESH-subprocess probe (the U16.3 pattern) -------

_PURITY_PROBE = """
import sys
import macropulse.features.research_cases
assert "macropulse.features.research_cases" in sys.modules
bad = sorted(m for m in sys.modules if m.split(".")[0] in {"streamlit", "plotly"})
assert not bad, f"impure import: {bad}"
print("PURE")
"""


def test_research_cases_module_imports_no_streamlit_or_plotly(research_cases) -> None:
    # Source-level pin ...
    src = inspect.getsource(research_cases)
    assert "import streamlit" not in src
    assert "import plotly" not in src
    # ... and a FRESH subprocess: the whole import chain stays component-free.
    repo_src = str(Path(__file__).resolve().parents[1] / "src")
    proc = subprocess.run(
        [sys.executable, "-c", _PURITY_PROBE],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "PYTHONPATH": repo_src},
    )
    assert proc.returncode == 0, proc.stderr
    assert "PURE" in proc.stdout
