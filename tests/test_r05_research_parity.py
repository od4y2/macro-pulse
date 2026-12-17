"""R05 Agent B - independent parity tests for the unified research engine.

ALL DATA HERE IS FICTIONAL / SYNTHETIC / TEST-ONLY (every fixture row is
evidence_label="synthetic" or "real"-labeled synthetic test data). Fully
isolated: no DB, no network, no paid calls, no live providers, no clock
reads. Run:

  ~/venvs/mp-dev/bin/python /Users/henryliu/.macropulse/refactor/\
refactor-20261217/run_pytest.py r05_b_focused \
    tests/test_r05_research_parity.py -k test_legacy

INDEPENDENT golden expectations (never the engine under test):
- OLS goldens are hand-computed literals on exact-binary fixtures plus an
  exact ``fractions.Fraction`` two-pass centered reference (the engine uses
  compensated ``math.fsum``); Student-t critical values are the PUBLISHED
  constants, never the engine's incomplete-beta inversion;
- canonical JSON / sample identity goldens use a stdlib ``json``/``hashlib``
  reference implementation of the frozen contract formula;
- CSV goldens are hand-built byte strings (headers, repr precision, CRLF).

Naming / timing: ``test_legacy_*`` pin the frozen pre-refactor baseline
(evidence/R05/contract.md section 2) and import only EXISTING modules at
module top. ``test_unified_*`` / ``test_policy_*`` / ``test_manifest_*`` /
``test_boundary_*`` are the pending-integration set: they import the NEW
``analysis.research`` / ``analysis.aggregation`` API (and main's features
integration) INSIDE the test function and fail (never skip) until landed.
"""

from __future__ import annotations

import ast
import copy
import dataclasses
import hashlib
import inspect
import json
import math
import os
import random
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from macropulse.analysis import vintage as vintage_mod
from macropulse.views import annual_comparison, pairing, regression
from macropulse.views.assembly import MISSING

# --- synthetic served-row fixtures (never live data) ----------------------------

VINTAGE = "2026-09-10"
SOURCE = {"system": "world_bank", "code": "SYNTHETIC", "role": "primary"}


def _obs(
    indicator: str = "unemployment_rate",
    period: str = "2020-01-01",
    value: float | None = 5.0,
    *,
    country: str = "USA",
    unit: str = "percent",
    vintage: str = VINTAGE,
    evidence: str = "synthetic",
    grade: str = "ungraded",
    missing_reason: str | None = None,
    source: dict | None = None,
    **extra,
) -> dict:
    """One synthetic annual-shaped observation row (the keys engines read)."""
    row = {
        "indicator_id": indicator,
        "country_iso3": country,
        "period": period,
        "value": value,
        "unit": unit,
        "vintage": vintage,
        "evidence_label": evidence,
        "quality_grade": grade,
        "missing_reason": missing_reason,
        "source": dict(SOURCE) if source is None else source,
    }
    row.update(extra)
    return row


def _mrow(
    period: str,
    value: float | None,
    *,
    country: str = "USA",
    indicator: str = "policy_rate",
    unit: str = "percent_per_annum",
    frequency: str = "monthly",
    vintage: str = "2026-12-16",
    evidence: str = "synthetic",
    grade: str = "ungraded",
    release: str | None = None,
    retrieval: str = "2026-12-16T10:00:00Z",
    missing_reason: str | None = None,
) -> dict:
    """One synthetic monthly wire row (release != retrieval, both known)."""
    return {
        "indicator_id": indicator,
        "country_iso3": country,
        "period": period,
        "value": value,
        "unit": unit,
        "frequency": frequency,
        "vintage": vintage,
        "evidence_label": evidence,
        "quality_grade": grade,
        "missing_reason": missing_reason
        if value is not None
        else (missing_reason or "synthetic_missing_value"),
        "release_time": release if release is not None else f"{vintage}T09:00:00Z",
        "retrieval_time": retrieval,
        "source": {"system": "bis", "code": "SYNTHETIC", "role": "primary"},
    }


def _months(year: int, values, **kw) -> list[dict]:
    """12 monthly rows; ``values`` is a month->value map or a constant."""
    if not callable(values) and not isinstance(values, dict):
        const = values
        values = lambda m: const
    get = values if callable(values) else values.__getitem__
    return [_mrow(f"{year}-{m:02d}-01", get(m), **kw) for m in range(1, 13)]


def _cpi(period: str, value: float | None, **kw) -> dict:
    return _obs("cpi_inflation", period, value, unit="percent_per_year", **kw)


def _varied_year_rows() -> list[dict]:
    """2020: 10 observed (1,3,5x8 -> 44/10=4.4) + 2 newer-vintage NULLs."""
    rows = [
        _mrow("2020-01-01", 1.0, vintage="2026-01-01"),
        _mrow("2020-02-01", None, vintage="2026-12-01"),
        _mrow("2020-03-01", 3.0, vintage="2026-03-01"),
        _mrow("2020-04-01", None, vintage="2026-12-01"),
    ]
    rows += [_mrow(f"2020-{m:02d}-01", 5.0, vintage="2026-02-01") for m in range(5, 13)]
    return rows


def _tiny_sample():
    """X=[1,2,3], Y=[2,4,6] annual 2001-2003 - a PERFECT fit (slope 2)."""
    x = [_obs(period=f"{y}-01-01", value=float(y - 2000)) for y in (2001, 2002, 2003)]
    y = [_cpi(f"{y}-01-01", 2.0 * (y - 2000)) for y in (2001, 2002, 2003)]
    return pairing.build_pair_sample(
        x,
        y,
        x_indicator="unemployment_rate",
        y_indicator="cpi_inflation",
        mode="time_series",
        lag_steps=0,
        x_transform="level",
        y_transform="level",
    )


def _policy_sample():
    """Monthly policy rate 12x2.0 (2020) -> annual mean vs annual CPI 3.0."""
    x = _months(2020, 2.0, vintage=VINTAGE)
    y = [_cpi("2020-01-01", 3.0)]
    return pairing.build_pair_sample(
        x,
        y,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        mode="time_series",
        lag_steps=0,
        x_transform="level",
        y_transform="level",
        aggregation="annual_mean",
        country_order=["USA"],
    )


def _cross_section_sample():
    x, y = [], []
    for country, internet, account in (
        ("USA", 70.0, 90.0),
        ("BRA", 60.0, 80.0),
        ("CHN", 50.0, 70.0),
    ):
        x.append(
            _obs(
                "internet_users_pct",
                "2021-01-01",
                internet,
                country=country,
            )
        )
        y.append(
            _obs(
                "account_ownership_pct",
                "2021-01-01",
                account,
                country=country,
                unit="percent_of_adults",
            )
        )
    return pairing.build_pair_sample(
        x,
        y,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
        lag_steps=0,
        x_transform="level",
        y_transform="level",
        country_order=["USA", "BRA", "CHN"],
    )


# --- independent numeric references (NEVER the engine under test) ---------------

# Published two-sided 95% Student-t critical values (standard tables).
T_PUBLISHED = {
    1: 12.706204736432095,
    2: 4.302652729911275,
    3: 3.182446305284263,
    4: 2.7764451051977987,
    5: 2.5705818366147395,
    17: 2.1098155778331806,
}


def _ref_ols(xs: list[float], ys: list[float]) -> dict:
    """Exact-rational two-pass centered OLS (fractions.Fraction).

    A DIFFERENT method than the engine's compensated math.fsum path: all
    sums/means/slope/intercept/SSE are exact rationals, converted to float
    only at the end; r/SE use math.sqrt on the exact rational moments.
    """
    n = len(xs)
    fx = [Fraction(x) for x in xs]
    fy = [Fraction(y) for y in ys]
    mx = sum(fx) / n
    my = sum(fy) / n
    sxx = sum((x - mx) ** 2 for x in fx)
    syy = sum((y - my) ** 2 for y in fy)
    sxy = sum((x - mx) * (y - my) for x, y in zip(fx, fy))
    slope = sxy / sxx
    intercept = my - slope * mx
    sse = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(fx, fy))
    df = n - 2
    r = float(sxy) / math.sqrt(float(sxx) * float(syy))
    se = math.sqrt(float(sse) / df) / math.sqrt(float(sxx))
    t = T_PUBLISHED[df]
    return {
        "slope": float(slope),
        "intercept": float(intercept),
        "pearson_r": r,
        "r_squared": 1.0 - float(sse) / float(syy),
        "slope_std_err": se,
        "slope_ci_low": float(slope) - t * se,
        "slope_ci_high": float(slope) + t * se,
        "x_mean": float(mx),
        "y_mean": float(my),
        "sxx": float(sxx),
        "syy": float(syy),
        "sse": float(sse),
    }


def _ref_canonical(value) -> str:
    """stdlib reference for the frozen canonical_json formula."""
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )


_IDENTITY_KEYS = (
    "mode",
    "x_indicator",
    "y_indicator",
    "x_transform",
    "y_transform",
    "lag_steps",
    "frequency",
    "vintage_policy",
    "aggregation",
    "x_unit",
    "y_unit",
    "date_range",
    "countries",
)


def _ref_sample_identity(sample) -> str:
    """sha256 of the contract's canonical parameters+rows payload (stdlib)."""
    params = {}
    for key in _IDENTITY_KEYS:
        val = getattr(sample, key)
        if key in ("date_range", "countries"):
            val = list(val) if val is not None else None
        params[key] = val
    rows = [
        dataclasses.asdict(p)
        for p in sorted(
            sample.points, key=lambda p: (p.country_iso3, p.y_period, p.x_period)
        )
    ]
    payload = _ref_canonical({"parameters": params, "rows": rows})
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# --- pending-A import helpers (fail, NEVER skip) ---------------------------------


def _research():
    try:
        from macropulse.analysis import research
    except ModuleNotFoundError:
        pytest.fail("pending-A: macropulse.analysis.research has not landed yet")
    return research


def _aggregation():
    try:
        from macropulse.analysis import aggregation
    except ModuleNotFoundError:
        pytest.fail("pending-A: macropulse.analysis.aggregation has not landed yet")
    return aggregation


# --- frozen baseline literals (hand-transcribed from the pre-refactor source) ---

PAIR_CSV_HEADER = (
    "country_iso3,x_period,y_period,x_value,y_value,x_unit,y_unit,x_vintage,"
    "y_vintage,x_evidence_label,y_evidence_label,x_quality_grade,"
    "y_quality_grade,x_transform,y_transform,lag_steps,frequency,mode,"
    "aggregation,x_aggregation_n,y_aggregation_n"
)
REG_CSV_HEADER = (
    "scope,label,n,status,slope,intercept,pearson_r,r_squared,slope_std_err,"
    "slope_ci_low,slope_ci_high,df,ci_level,actual_start_year,actual_end_year"
)

NOTE_OK = (
    "ok: n>=3 with both X and Y varying; slope, intercept, Pearson r, R², "
    "SE and the 95% Student-t slope interval are defined. The interval is "
    "descriptive (time-series pairs are serially correlated and trending); "
    "association is not causation."
)
NOTE_INSUFFICIENT_DF = (
    "insufficient_df: n=2 gives df=0; slope, intercept, r and R² are "
    "defined (R²=1) but SE and the 95% slope interval are missing "
    "(suppressed, never fabricated)."
)
NOTE_CONSTANT_X = (
    "constant_x: X has zero variance (Sxx=0); slope, intercept, r, R², "
    "SE and the 95% slope interval are all missing."
)
NOTE_CONSTANT_Y = (
    "constant_y: Y has zero variance (Syy=0); slope=0.0 and "
    "intercept=mean(Y), but r, R², SE and the 95% slope interval are missing "
    "(zero Y variance makes correlation undefined)."
)
NOTE_INSUFFICIENT_N = (
    "insufficient_n: n=1; only n is defined, every estimate is missing."
)
NOTE_EMPTY = "empty: n=0; the paired sample has no points, every estimate is missing."
NOTE_PERFECT_FIT = (
    "ok: perfect fit (SSE=0); SE=0 and the 95% slope interval is degenerate "
    "at the slope. The line passes through every pair exactly."
)

COVARIANCE_ESTIMATOR = (
    "Sample covariance with the (n-1) denominator ( unbiased sample covariance ); "
    "Pearson product-moment r = cov(X,Y) / (s_X * s_Y) using the same (n-1) sample "
    "standard deviations. OLS slope = Sxy / Sxx with Sxy = sum((x-xbar)(y-ybar)), "
    "Sxx = sum((x-xbar)^2); intercept = ybar - slope*xbar."
)
OLS_ASSUMPTIONS = (
    "Classical linear model: linearity in parameters, exogeneity E[error|X]=0, "
    "homoskedastic errors, and no serial correlation for the slope standard error "
    "to be valid; the exact Student-t interval additionally assumes normally "
    "distributed errors. Time-series pairs are serially correlated and trending, "
    "so the standard error and interval are DESCRIPTIVE, not reliable inference. "
    "R² = 1 - SSE/SST (equals r² for simple OLS with intercept)."
)
SAMPLE_POLICY = (
    "The U07 paired sample: both legs observed, one max-vintage row per "
    "(country, period), transforms applied before pairing on exact calendar keys; "
    "missing legs are excluded, never zero-filled or interpolated. n is the number "
    "of pairs. Window membership is by the Y observation year (inclusive)."
)

ANNUAL_MEAN_DEFINITION = (
    "Annual mean = the arithmetic mean of the 12 observed month-end values "
    "for a calendar year. Only years with all 12 months observed for every "
    "compared economy are used. Month-end values are never mixed with annual "
    "means; an incomplete year is excluded, never partial-averaged or "
    "zero-filled. Each annual mean is a derived value with 12 monthly "
    "constituents, never a single served observation."
)

PRESETS_LITERAL = (
    {
        "key": "phillips",
        "label": "Phillips curve",
        "x_indicator": "unemployment_rate",
        "y_indicator": "cpi_inflation",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 0,
        "mode": "time_series",
        "aggregation": None,
        "description": (
            "Unemployment rate (X) vs consumer-price inflation (Y), within "
            "country, annual. A negative association is the classic Phillips "
            "curve; association is not causation."
        ),
    },
    {
        "key": "okun",
        "label": "Okun",
        "x_indicator": "gdp_real_growth",
        "y_indicator": "unemployment_rate",
        "x_transform": "level",
        "y_transform": "pp_change",
        "lag_steps": 0,
        "mode": "time_series",
        "aggregation": None,
        "description": (
            "Real GDP growth (X) vs the percentage-point change in "
            "unemployment (Y), within country, annual. Okun's law relates "
            "growth to falling unemployment; association is not causation."
        ),
    },
    {
        "key": "policy_rate",
        "label": "Policy rate",
        "x_indicator": "policy_rate",
        "y_indicator": "cpi_inflation",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 0,
        "mode": "time_series",
        "aggregation": "annual_mean",
        "description": (
            "Policy rate (X, monthly, USA) vs inflation (Y, annual, USA). "
            "Frequencies differ; a DOCUMENTED annual mean of the observed "
            "policy-rate months is applied (disclosed, never a raw "
            "observation). USA only."
        ),
    },
    {
        "key": "financial_inclusion",
        "label": "Financial inclusion",
        "x_indicator": "internet_users_pct",
        "y_indicator": "account_ownership_pct",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 0,
        "mode": "cross_section",
        "aggregation": None,
        "description": (
            "Internet use (X) vs account ownership (Y) across economies at "
            "one common observed period (cross-sectional, not a time "
            "series). Findex waves are sparse; uncovered economies are named."
        ),
    },
)


def _build(x, y, **kw):
    defaults = {
        "x_indicator": "unemployment_rate",
        "y_indicator": "cpi_inflation",
        "mode": "time_series",
        "lag_steps": 0,
        "x_transform": "level",
        "y_transform": "level",
    }
    return pairing.build_pair_sample(x, y, **{**defaults, **kw})


# ================================================================================
# LEGACY: aggregate_annual_mean (partial-observed bridge) - hand-built goldens
# ================================================================================


def test_legacy_aggregate_partial_observed_exact_dict():
    expected = {
        "indicator_id": "policy_rate",
        "country_iso3": "USA",
        "period": "2020-01-01",
        "value": 4.4,  # (1+3+5*8)/10 = 44/10, full precision
        "unit": "percent_per_annum",
        "vintage": "2026-03-01",  # max OBSERVED contributor (NULLs newer)
        "evidence_label": "excluded",  # synthetic members, never laundered
        "quality_grade": "ungraded",
        "missing_reason": None,
        "release_time": "2026-01-01T09:00:00Z",  # template = first sorted
        "retrieval_time": "2026-12-16T10:00:00Z",
        "frequency": "monthly",
        "source": {"system": "bis", "code": "SYNTHETIC", "role": "primary"},
    }
    assert pairing.aggregate_annual_mean(_varied_year_rows()) == [expected]


def test_legacy_aggregate_template_is_first_sorted_member():
    old = _obs(
        period="2020-01-01",
        value=1.0,
        vintage="2026-01-01",
        source={"system": "wb", "code": "OLD", "role": "primary"},
        frequency="monthly",
    )
    new = _obs(
        period="2020-01-01",
        value=3.0,
        vintage="2026-02-01",
        source={"system": "wb", "code": "NEW", "role": "primary"},
        frequency="monthly",
    )
    feb = _obs(period="2020-02-01", value=5.0, vintage="2026-01-15")
    out = pairing.aggregate_annual_mean([new, feb, old])
    assert len(out) == 1
    row = out[0]
    # BOTH same-period members count (current duplicate handling verbatim).
    assert row["value"] == 3.0  # (1+3+5)/3
    assert row["vintage"] == "2026-02-01"  # max observed contributor
    assert row["source"]["code"] == "OLD"  # template = (period, vintage) first
    assert row["frequency"] == "monthly"  # extra template keys travel
    assert row["missing_reason"] is None


def test_legacy_aggregate_zero_observed_exact_dict():
    rows = [_mrow(f"2020-{m:02d}-01", None, vintage="2026-01-01") for m in range(1, 12)]
    rows.append(_mrow("2020-12-01", None, vintage="2026-12-01"))
    expected = {
        "indicator_id": "policy_rate",
        "country_iso3": "USA",
        "period": "2020-01-01",
        "value": None,
        "unit": "percent_per_annum",
        "vintage": "2026-12-01",  # zero observed -> max MEMBER vintage
        "evidence_label": "excluded",
        "quality_grade": "ungraded",
        "missing_reason": "no_observed_members",
        "release_time": "2026-01-01T09:00:00Z",
        "retrieval_time": "2026-12-16T10:00:00Z",
        "frequency": "monthly",
        "source": {"system": "bis", "code": "SYNTHETIC", "role": "primary"},
    }
    assert pairing.aggregate_annual_mean(rows) == [expected]


def test_legacy_aggregate_quarterly_members():
    rows = [
        _obs(period=f"2020-{m:02d}-01", value=float(i + 1), frequency="quarterly")
        for i, m in enumerate((1, 4, 7, 10))
    ]
    out = pairing.aggregate_annual_mean(rows)
    assert len(out) == 1
    assert out[0]["value"] == 2.5  # (1+2+3+4)/4
    assert out[0]["period"] == "2020-01-01"
    assert out[0]["frequency"] == "quarterly"
    assert out[0]["vintage"] == VINTAGE


def test_legacy_aggregate_shuffled_input_identical():
    rows = _varied_year_rows()
    baseline = pairing.aggregate_annual_mean(rows)
    shuffled = list(rows)
    random.Random(20261217).shuffle(shuffled)
    assert pairing.aggregate_annual_mean(shuffled) == baseline
    assert pairing.aggregate_annual_mean(list(reversed(rows))) == baseline


def test_legacy_aggregate_multi_country_year_sorted():
    rows = [
        _obs(country="USA", period="2020-01-01", value=1.0),
        _obs(country="USA", period="2020-02-01", value=3.0),
        _obs(country="BRA", period="2020-01-01", value=2.0),
        _obs(country="BRA", period="2020-02-01", value=4.0),
        _obs(country="USA", period="2019-01-01", value=10.0),
        _obs(country="BRA", period="2021-01-01", value=6.0),
    ]
    out = pairing.aggregate_annual_mean(rows)
    assert [(r["country_iso3"], r["period"], r["value"]) for r in out] == [
        ("BRA", "2020-01-01", 3.0),
        ("BRA", "2021-01-01", 6.0),
        ("USA", "2019-01-01", 10.0),
        ("USA", "2020-01-01", 2.0),
    ]


def test_legacy_aggregate_empty_and_single_member():
    assert pairing.aggregate_annual_mean([]) == []
    row = _obs(period="2020-05-01", value=7.25, vintage="2026-05-01")
    out = pairing.aggregate_annual_mean([row])
    assert out[0]["value"] == 7.25
    assert out[0]["vintage"] == "2026-05-01"
    assert out[0]["period"] == "2020-01-01"
    assert out[0]["evidence_label"] == "excluded"


def test_legacy_aggregate_evidence_real_iff_all_observed_real():
    def rows(labels):
        return [
            _obs(period=f"2020-{m:02d}-01", value=1.0, evidence=lab)
            for m, lab in enumerate(labels, start=1)
        ]

    assert (
        pairing.aggregate_annual_mean(rows(["real", "real"]))[0]["evidence_label"]
        == "real"
    )
    assert (
        pairing.aggregate_annual_mean(rows(["real", "synthetic"]))[0]["evidence_label"]
        == "excluded"
    )
    # NULL members do not vote: only OBSERVED contributors decide.
    mixed = rows(["real", "real"]) + [
        _obs(period="2020-03-01", value=None, evidence="synthetic")
    ]
    assert pairing.aggregate_annual_mean(mixed)[0]["evidence_label"] == "real"


def test_legacy_aggregate_does_not_mutate_input():
    rows = _varied_year_rows()
    before = copy.deepcopy(rows)
    pairing.aggregate_annual_mean(rows)
    assert rows == before


def test_legacy_aggregate_precision_no_rounding():
    rows = [
        _obs(period="2020-01-01", value=0.1),
        _obs(period="2020-02-01", value=0.2),
    ]
    out = pairing.aggregate_annual_mean(rows)
    assert out[0]["value"] == 0.15000000000000002  # (0.1+0.2)/2, unrounded
    assert repr(out[0]["value"]) == "0.15000000000000002"


# ================================================================================
# LEGACY: complete_year_means (complete_12 basis) - exact entry dicts
# ================================================================================


def test_legacy_complete_year_entry_exact_dict():
    rows = _months(2024, lambda m: 0.5 * m)  # sum 39.0 / 12 = 3.25
    means = annual_comparison.complete_year_means(rows, ["USA"])
    entry = means["USA"][2024]
    assert entry == {
        "mean": 3.25,
        "months": 12,
        "year": 2024,
        "periods": tuple(f"2024-{m:02d}-01" for m in range(1, 13)),
        "unit": "percent_per_annum",
        "vintage": "2026-12-16",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
    }
    assert set(entry) == {
        "mean",
        "months",
        "year",
        "periods",
        "unit",
        "vintage",
        "evidence_label",
        "quality_grade",
    }


def test_legacy_complete_year_null_month_excludes():
    rows = _months(2024, 2.0)
    rows[6] = _mrow("2024-07-01", None)
    assert annual_comparison.complete_year_means(rows, ["USA"]) == {"USA": {}}


def test_legacy_complete_year_absent_month_excludes():
    rows = _months(2024, 2.0)[:11]  # December absent
    assert annual_comparison.complete_year_means(rows, ["USA"]) == {"USA": {}}


def test_legacy_complete_year_newer_null_supersedes_observed():
    rows = _months(2024, 2.0)
    rows[2] = _mrow("2024-03-01", 1.0, vintage="2026-01-15")
    rows.append(_mrow("2024-03-01", None, vintage="2026-06-15"))
    assert annual_comparison.complete_year_means(rows, ["USA"]) == {"USA": {}}
    coverage = annual_comparison.annual_incompatible_coverage(rows, ["USA"])
    assert coverage == [
        {"country": "USA", "year": 2024, "observed_months": 11, "missing_months": (3,)}
    ]


def test_legacy_complete_year_max_period_vintage_winner():
    # Base months carry an EARLIER vintage so the March winner's vintage is
    # the max constituent (otherwise the 11 default-vintage months dominate).
    rows = _months(2024, 2.0, vintage="2026-01-01")
    rows[2] = _mrow("2024-03-01", 1.0, vintage="2026-01-15")
    rows.append(_mrow("2024-03-01", 4.0, vintage="2026-06-15"))
    entry = annual_comparison.complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["mean"] == 26.0 / 12.0  # (11*2 + 4)/12, full precision
    assert entry["mean"] == 2.1666666666666665
    assert entry["vintage"] == "2026-06-15"


def test_legacy_complete_year_vintage_max_constituent():
    rows = [
        _mrow(f"2024-{m:02d}-01", 1.0, vintage=f"2026-{m:02d}-15") for m in range(1, 13)
    ]
    entry = annual_comparison.complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["vintage"] == "2026-12-15"


def test_legacy_complete_year_evidence_and_grade_common_or_mixed():
    rows = _months(2024, 1.0, evidence="real", grade="revised")
    entry = annual_comparison.complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["evidence_label"] == "real"
    assert entry["quality_grade"] == "revised"
    rows[3] = _mrow("2024-04-01", 1.0, evidence="synthetic", grade="revised")
    entry = annual_comparison.complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["evidence_label"] == "mixed"
    assert entry["quality_grade"] == "revised"
    rows[3] = _mrow("2024-04-01", 1.0, evidence="real", grade="ungraded")
    entry = annual_comparison.complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["evidence_label"] == "real"
    assert entry["quality_grade"] == "ungraded"


def test_legacy_complete_year_periods_calendar_order_under_shuffle():
    rows = _months(2024, 1.0)
    random.Random(7).shuffle(rows)
    entry = annual_comparison.complete_year_means(rows, ["USA"])["USA"][2024]
    assert entry["periods"] == tuple(f"2024-{m:02d}-01" for m in range(1, 13))


def test_legacy_complete_year_monthly_rows_only():
    annual = [
        _obs(period=f"2024-{m:02d}-01", value=1.0, frequency="annual")
        for m in range(1, 13)
    ]
    quarterly = [
        _mrow(f"2024-{m:02d}-01", 1.0, frequency="quarterly") for m in (1, 4, 7, 10)
    ]
    assert annual_comparison.complete_year_means(annual + quarterly, ["USA"]) == {
        "USA": {}
    }


def test_legacy_complete_year_zero_is_observed():
    entry = annual_comparison.complete_year_means(_months(2024, 0.0), ["USA"])["USA"][
        2024
    ]
    assert entry["mean"] == 0.0
    assert entry["months"] == 12


def test_legacy_complete_year_only_complete_years_emitted():
    rows = _months(2023, 1.0) + _months(2024, 2.0)[:11]
    means = annual_comparison.complete_year_means(rows, ["USA"])
    assert set(means["USA"]) == {2023}


def test_legacy_complete_year_country_selection_and_dedup():
    rows = _months(2024, 1.0, country="USA") + _months(2024, 2.0, country="CHN")
    means = annual_comparison.complete_year_means(rows, ["USA", "USA"])
    assert list(means) == ["USA"]
    means = annual_comparison.complete_year_means(rows, ["USA", "BRA"])
    assert means["BRA"] == {}
    assert means["USA"][2024]["mean"] == 1.0
    assert annual_comparison.complete_year_means(rows, []) == {}


def test_legacy_common_complete_years_intersection_and_latest():
    rows = (
        _months(2022, 1.0, country="USA")
        + _months(2023, 1.0, country="USA")
        + _months(2023, 2.0, country="CHN")
        + _months(2024, 2.0, country="CHN")
    )
    assert annual_comparison.common_complete_years(rows, ["USA", "CHN"]) == [2023]
    assert annual_comparison.latest_common_complete_year(rows, ["USA", "CHN"]) == 2023
    partial = _months(2023, 2.0, country="CHN")[:11]
    rows2 = _months(2023, 1.0, country="USA") + partial
    assert annual_comparison.common_complete_years(rows2, ["USA", "CHN"]) == []
    assert annual_comparison.latest_common_complete_year(rows2, ["USA", "CHN"]) is None


def test_legacy_common_annual_bars_year_label_and_order():
    rows = _months(2024, 1.0, country="USA") + _months(2024, 3.0, country="BRA")
    bars = annual_comparison.common_annual_bars(rows, ["BRA", "USA"], 2024)
    assert [b["country"] for b in bars] == ["BRA", "USA"]
    assert bars[0]["period"] == "2024"
    assert bars[0]["value"] == 3.0
    assert bars[1]["value"] == 1.0
    assert annual_comparison.common_annual_bars(rows, ["BRA", "USA"], 2023) == []


def test_legacy_annual_mean_definition_verbatim():
    assert annual_comparison.MONTHS_PER_YEAR == 12
    assert annual_comparison.ANNUAL_MEAN_DEFINITION == ANNUAL_MEAN_DEFINITION


def test_legacy_annual_message_helpers_exact():
    rows = _months(2024, 1.0, country="USA")[:11]
    msg = annual_comparison.no_common_annual_message(rows, ["USA"])
    assert msg == (
        "No common complete annual year. Latest complete year by economy - "
        "USA: none. No calendar year has all 12 months observed "
        "for every compared economy, so no annual-mean comparison is drawn; "
        "missing months are never zero-filled or partial-averaged."
    )
    coverage = annual_comparison.annual_incompatible_coverage(rows, ["USA"])
    note = annual_comparison.annual_coverage_note(coverage)
    assert note == (
        "Excluded incomplete years (never partial-averaged or zero-filled): "
        "USA 2024 — 11/12 months observed, missing Dec."
    )
    assert annual_comparison.annual_coverage_note([]) == ""
    assert annual_comparison.mixed_latest_dates_message([]) is None
    same = [{"country": "USA", "period": "2024"}, {"country": "BRA", "period": "2024"}]
    assert annual_comparison.mixed_latest_dates_message(same) is None
    differ = [
        {"country": "USA", "period": "2024"},
        {"country": "BRA", "period": "2023"},
    ]
    assert annual_comparison.mixed_latest_dates_message(differ) == (
        "Latest available dates differ: USA 2024, BRA 2023 — these are not a "
        "common-period comparison."
    )


# ================================================================================
# LEGACY: CSV export golden byte strings
# ================================================================================


def test_legacy_pair_csv_header_exact_21_columns():
    assert pairing._PAIR_CSV_HEADER == tuple(PAIR_CSV_HEADER.split(","))
    assert len(pairing._PAIR_CSV_HEADER) == 21


def test_legacy_pair_export_csv_golden_bytes():
    sample = _tiny_sample()
    row = (
        "USA,{p},{p},{x},{y},percent,percent_per_year,{v},{v},"
        "synthetic,synthetic,ungraded,ungraded,level,level,0,annual,"
        "time_series,,,\r\n"
    )
    expected = (
        PAIR_CSV_HEADER
        + "\r\n"
        + "".join(
            row.format(
                p=f"{y}-01-01", x=f"{y - 2000}.0", y=f"{2 * (y - 2000)}.0", v=VINTAGE
            )
            for y in (2001, 2002, 2003)
        )
    )
    assert pairing.pair_export_csv(sample) == expected


def test_legacy_pair_export_csv_empty_sample_header_only():
    sample = _build([], [])
    assert pairing.pair_export_csv(sample) == PAIR_CSV_HEADER + "\r\n"


def test_legacy_pair_export_csv_aggregated_cells_golden():
    sample = _policy_sample()
    expected = (
        PAIR_CSV_HEADER
        + "\r\n"
        + (
            "USA,2020-01-01,2020-01-01,2.0,3.0,percent_per_annum,percent_per_year,"
            f"{VINTAGE},{VINTAGE},excluded,synthetic,ungraded,ungraded,level,level,"
            "0,annual,time_series,annual_mean,12,\r\n"
        )
    )
    assert pairing.pair_export_csv(sample) == expected
    point = sample.points[0]
    assert point.x_aggregation_n == 12
    assert point.y_aggregation_n is None
    assert point.aggregation == "annual_mean"


def test_legacy_pair_export_csv_full_precision_repr():
    x = [_obs("gdp_real_growth", "2020-01-01", 2.5, unit="percent_per_year")]
    y = [
        _obs(period="2019-01-01", value=4.022),
        _obs(period="2020-01-01", value=4.198),
    ]
    sample = _build(x, y, y_transform="pp_change")
    assert len(sample.points) == 1
    assert sample.points[0].y_value == 0.17600000000000016  # 4.198-4.022
    text = pairing.pair_export_csv(sample)
    assert "0.17600000000000016" in text
    assert "0.176\n" not in text  # never display-rounded


def test_legacy_pair_export_csv_quote_minimal():
    x = [_obs(period="2020-01-01", value=1.0, unit="percent, sa")]
    y = [_cpi("2020-01-01", 2.0)]
    text = pairing.pair_export_csv(_build(x, y))
    assert '"percent, sa"' in text


def test_legacy_regression_csv_header_exact_15_columns():
    assert regression._REGRESSION_CSV_HEADER == tuple(REG_CSV_HEADER.split(","))
    assert len(regression._REGRESSION_CSV_HEADER) == 15


def test_legacy_regression_csv_golden_perfect_fit_and_window():
    sample = _tiny_sample()
    fit = regression.fit_ols([1.0, 2.0, 3.0], [2.0, 4.0, 6.0])
    windows = (regression.Window("2001-2002", 2001, 2002),)
    wfs = regression.compare_windows(sample, windows)
    expected = (
        REG_CSV_HEADER + "\r\n"
        "full,unemployment_rate~cpi_inflation,3,ok,2.0,0.0,1.0,1.0,0.0,2.0,2.0,"
        "1,0.95,2001,2003\r\n"
        "window,2001-2002,2,insufficient_df,2.0,0.0,1.0,1.0,,,,0,0.95,"
        "2001,2002\r\n"
    )
    assert regression.regression_export_csv(sample, fit, wfs) == expected


def test_legacy_regression_csv_constant_x_golden():
    x = [_obs(period=f"{y}-01-01", value=5.0) for y in (2001, 2002, 2003)]
    y = [_cpi(f"{y}-01-01", float(y - 2000)) for y in (2001, 2002, 2003)]
    sample = _build(x, y)
    fit = regression.fit_sample(sample)
    expected = (
        REG_CSV_HEADER + "\r\n"
        "full,unemployment_rate~cpi_inflation,3,constant_x,,,,,,,,1,0.95,"
        "2001,2003\r\n"
    )
    assert regression.regression_export_csv(sample, fit, ()) == expected


def test_legacy_regression_csv_constant_y_golden():
    x = [_obs(period=f"{y}-01-01", value=float(y - 2000)) for y in (2001, 2002, 2003)]
    y = [_cpi(f"{y}-01-01", 7.0) for y in (2001, 2002, 2003)]
    sample = _build(x, y)
    fit = regression.fit_sample(sample)
    expected = (
        REG_CSV_HEADER + "\r\n"
        "full,unemployment_rate~cpi_inflation,3,constant_y,0.0,7.0,,,,,,1,"
        "0.95,2001,2003\r\n"
    )
    assert regression.regression_export_csv(sample, fit, ()) == expected


def test_legacy_regression_csv_empty_sample_golden():
    sample = _build([], [])
    fit = regression.fit_sample(sample)
    wfs = regression.compare_windows(sample, regression.default_windows())
    full = "full,unemployment_rate~cpi_inflation,0,empty,,,,,,,,0,0.95,,\r\n"
    windows = "".join(
        f"window,{w.label},0,empty,,,,,,,,0,0.95,,\r\n"
        for w in regression.default_windows()
    )
    assert regression.regression_export_csv(sample, fit, wfs) == (
        REG_CSV_HEADER + "\r\n" + full + windows
    )


# ================================================================================
# LEGACY: build_pair_sample economics (transform BEFORE exact-calendar pairing)
# ================================================================================


def test_legacy_transform_before_pairing_yoy_gap_annual():
    x = [
        _obs(period="2001-01-01", value=4.0),
        _obs(period="2003-01-01", value=5.0),
    ]
    y = [
        _cpi("2000-01-01", 100.0),
        _cpi("2001-01-01", 110.0),
        _cpi("2003-01-01", 121.0),  # 2002 ABSENT: yoy must fail, not row-shift
    ]
    sample = _build(x, y, y_transform="yoy")
    assert [(p.x_period, p.y_period) for p in sample.points] == [
        ("2001-01-01", "2001-01-01")
    ]
    assert sample.points[0].y_value == 10.000000000000009  # 100*(110/100-1)
    reasons = {(e.y_period, e.reason) for e in sample.exclusions}
    assert ("2003-01-01", "transform_missing") in reasons
    assert ("2000-01-01", "transform_missing") in reasons
    detail = next(e.detail for e in sample.exclusions if e.y_period == "2003-01-01")
    assert detail == "Y yoy missing at 2003-01-01: insufficient_history"


def test_legacy_yoy_exact_calendar_gap_never_row_index():
    periods = ("2023-01-01", "2024-01-01", "2024-02-01")
    x = [_obs(period=p, value=4.0) for p in periods]
    y = [_cpi(p, v) for p, v in zip(periods, (100.0, 110.0, 120.0))]
    sample = _build(x, y, y_transform="yoy")
    assert [p.y_period for p in sample.points] == ["2024-01-01"]
    assert sample.points[0].y_value == 10.000000000000009
    # Frequency is the CATALOG primary frequency (annual here), never inferred
    # from period spacing; the 12-month yoy step still breaks across the gap.
    assert sample.frequency == "annual"
    assert any(
        e.y_period == "2024-02-01" and e.reason == "transform_missing"
        for e in sample.exclusions
    )


def test_legacy_pp_change_exact_calendar_gap():
    # Annual catalog frequency -> the pp_change step is 12 CALENDAR months.
    # 2021 is absent, so 2022 must fail (never row-shift back to 2020).
    x = [_obs(period=f"{y}-01-01", value=2.0) for y in (2020, 2022, 2023)]
    y = [
        _obs(period="2020-01-01", value=3.0),
        _obs(period="2022-01-01", value=4.0),  # 2021 absent
        _obs(period="2023-01-01", value=5.0),
    ]
    sample = _build(x, y, y_transform="pp_change")
    assert [(p.y_period, p.y_value) for p in sample.points] == [
        ("2023-01-01", 1.0)  # 5.0 - 4.0, exact calendar step
    ]
    assert any(
        e.y_period == "2022-01-01" and e.reason == "transform_missing"
        for e in sample.exclusions
    )


def test_legacy_lag_sign_x_at_t_minus_k():
    years = (2018, 2019, 2020, 2021, 2022)
    x = [_obs(period=f"{y}-01-01", value=float(y - 2017)) for y in years]
    y = [_cpi(f"{y}-01-01", float(y - 2008)) for y in years]
    sample = _build(x, y, lag_steps=2)
    assert [(p.x_period, p.y_period) for p in sample.points] == [
        ("2018-01-01", "2020-01-01"),
        ("2019-01-01", "2021-01-01"),
        ("2020-01-01", "2022-01-01"),
    ]
    assert all(p.lag_steps == 2 for p in sample.points)
    # Every Y year is observed; only the two earliest X lookbacks (2016, 2017)
    # are absent, so the only named reason is x_no_record.
    assert {e.reason for e in sample.exclusions} == {"x_no_record"}
    zero = _build(x, y, lag_steps=0)
    assert all(p.x_period == p.y_period for p in zero.points)
    assert len(zero.points) == 5


def test_legacy_quarterly_lag_step_three_months():
    periods = ("2020-01-01", "2020-04-01", "2020-07-01", "2020-10-01", "2021-01-01")
    rows = [
        _obs(
            "gdp_real_level_usa",
            p,
            float(i + 1),
            unit="billions_chained_2017_usd_saar",
            frequency="quarterly",
        )
        for i, p in enumerate(periods)
    ]
    sample = pairing.build_pair_sample(
        rows,
        rows,
        x_indicator="gdp_real_level_usa",
        y_indicator="gdp_real_level_usa",
        mode="time_series",
        lag_steps=1,
        x_transform="level",
        y_transform="level",
    )
    assert sample.frequency == "quarterly"
    assert [(p.x_period, p.y_period) for p in sample.points] == [
        ("2020-01-01", "2020-04-01"),
        ("2020-04-01", "2020-07-01"),
        ("2020-07-01", "2020-10-01"),
        ("2020-10-01", "2021-01-01"),
    ]


def test_legacy_cross_section_latest_common_and_lag_forced_zero():
    x, y = [], []
    for country, xv, yv in (
        ("USA", 70.0, 90.0),
        ("BRA", 60.0, 80.0),
        ("CHN", 50.0, 70.0),
    ):
        for year in (2021, 2024):
            x.append(_obs("internet_users_pct", f"{year}-01-01", xv, country=country))
            y.append(
                _obs(
                    "account_ownership_pct",
                    f"{year}-01-01",
                    None if (country == "CHN" and year == 2024) else yv,
                    country=country,
                    unit="percent_of_adults",
                )
            )
    sample = pairing.build_pair_sample(
        x,
        y,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
        lag_steps=3,
        x_transform="level",
        y_transform="level",
        country_order=["USA", "BRA", "CHN"],
    )
    assert sample.lag_steps == 0  # cross-section forces lag 0
    assert len(sample.points) == 3
    assert {p.y_period for p in sample.points} == {"2021-01-01"}  # latest COMMON
    assert sample.countries == ("USA", "BRA", "CHN")


def test_legacy_cross_section_no_common_period_named():
    x = [
        _obs("internet_users_pct", "2021-01-01", 70.0, country="USA"),
        _obs("internet_users_pct", "2022-01-01", 60.0, country="BRA"),
    ]
    y = [
        _obs(
            "account_ownership_pct",
            "2021-01-01",
            90.0,
            country="USA",
            unit="percent_of_adults",
        ),
        _obs(
            "account_ownership_pct",
            "2022-01-01",
            80.0,
            country="BRA",
            unit="percent_of_adults",
        ),
    ]
    sample = pairing.build_pair_sample(
        x,
        y,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
        lag_steps=0,
        x_transform="level",
        y_transform="level",
        country_order=["USA", "BRA"],
    )
    assert sample.points == ()
    assert len(sample.exclusions) == 2
    for e in sample.exclusions:
        assert e.reason == "no_common_period"
        assert e.y_period == ""
        assert e.x_period is None
        assert e.detail == (
            "no common observed Y period across the selected countries (USA, BRA)"
        )
    rows = pairing.exclusion_rows(sample)
    assert rows[0]["y_period"] == MISSING
    assert rows[0]["x_period"] == MISSING


def test_legacy_exclusion_reasons_closed_vocabulary():
    assert pairing.EXCLUSION_REASONS == (
        "x_no_record",
        "x_missing",
        "y_no_record",
        "y_missing",
        "transform_missing",
        "out_of_range",
        "no_common_period",
    )
    x = [
        _obs(period="2020-01-01", value=None, missing_reason="synthetic_missing_value")
    ]
    y = [_cpi("2021-01-01", 2.0)]
    sample = _build(x, y, date_range=("2020-01-01", "2020-01-01"))
    assert sample.exclusions
    assert all(e.reason in pairing.EXCLUSION_REASONS for e in sample.exclusions)


@pytest.mark.parametrize(
    ("x_rows", "y_rows", "reason", "detail"),
    [
        (
            [
                _obs(
                    period="2020-01-01",
                    value=None,
                    missing_reason="synthetic_missing_value",
                )
            ],
            [_cpi("2020-01-01", 2.0)],
            "x_missing",
            "X value missing at 2020-01-01: synthetic_missing_value",
        ),
        ([], [_cpi("2020-01-01", 2.0)], "x_no_record", "no X record at 2020-01-01"),
        (
            [_obs(period="2020-01-01", value=4.0)],
            [_cpi("2020-01-01", None, missing_reason="synthetic_missing_value")],
            "y_missing",
            "Y value missing at 2020-01-01: synthetic_missing_value",
        ),
        (
            [_obs(period="2020-01-01", value=4.0)],
            [],
            "y_no_record",
            "no Y record at 2020-01-01",
        ),
    ],
)
def test_legacy_missing_legs_named_never_zero_filled(x_rows, y_rows, reason, detail):
    # country_order forces the selection so an entirely empty leg still names
    # its absent period (without it, countries = intersection = empty).
    sample = _build(x_rows, y_rows, country_order=["USA"])
    assert sample.points == ()  # missing is NEVER zero-filled into a pair
    assert len(sample.exclusions) == 1
    e = sample.exclusions[0]
    assert e.reason == reason
    assert e.detail == detail


@pytest.mark.parametrize(
    ("base", "reason"), [(0.0, "zero_base"), (-5.0, "non_positive_base")]
)
def test_legacy_yoy_zero_and_negative_base(base, reason):
    x = [_obs(period="2020-01-01", value=4.0)]
    y = [_cpi("2019-01-01", base), _cpi("2020-01-01", 10.0)]
    sample = _build(x, y, y_transform="yoy")
    assert sample.points == ()
    assert any(
        e.reason == "transform_missing" and reason in e.detail
        for e in sample.exclusions
    )


def test_legacy_pp_change_negative_values_defined():
    x = [_obs(period="2020-01-01", value=2.0)]
    y = [_obs(period="2019-01-01", value=-2.0), _obs(period="2020-01-01", value=1.5)]
    sample = _build(x, y, y_transform="pp_change")
    assert len(sample.points) == 1
    assert sample.points[0].y_value == 3.5  # 1.5 - (-2.0), any sign defined


def test_legacy_vintage_resolved_before_aggregation():
    x = _months(2020, 2.0, vintage="2026-01-01")
    x.append(_mrow("2020-01-01", 100.0, vintage="2025-01-01"))  # superseded
    y = [_cpi("2020-01-01", 3.0)]
    sample = _build(
        x,
        y,
        x_indicator="policy_rate",
        aggregation="annual_mean",
        country_order=["USA"],
    )
    assert len(sample.points) == 1
    assert sample.points[0].x_value == 2.0  # 100.0 never double-counts
    assert sample.points[0].x_aggregation_n == 12


def test_legacy_vintage_conflicting_tie_rejected_both_orders():
    a = _obs(period="2020-01-01", value=1.0)
    b = _obs(period="2020-01-01", value=3.0)
    message = (
        "conflicting_values: USA 2020-01-01 vintage 2026-09-10: "
        "2 differing records at the max vintage"
    )
    for rows in ([a, b], [b, a]):
        with pytest.raises(vintage_mod.VintageConflictError) as exc:
            _build(rows, [_cpi("2020-01-01", 2.0)])
        assert exc.value.reason == "conflicting_values"
        assert str(exc.value) == message


def test_legacy_exact_duplicate_collapse_no_duplicate_pairs():
    row = _obs(period="2020-01-01", value=4.0)
    sample = _build([row, dict(row)], [_cpi("2020-01-01", 2.0)])
    assert len(sample.points) == 1


def test_legacy_provenance_travels_untouched():
    x = [
        _obs(
            period="2020-01-01",
            value=4.0,
            vintage="2026-01-01",
            evidence="real",
            grade="revised",
        )
    ]
    y = [
        _cpi(
            "2020-01-01",
            2.0,
            vintage="2026-02-01",
            evidence="synthetic",
            grade="ungraded",
        )
    ]
    p = _build(x, y).points[0]
    assert (p.x_unit, p.y_unit) == ("percent", "percent_per_year")
    assert (p.x_vintage, p.y_vintage) == ("2026-01-01", "2026-02-01")
    assert (p.x_evidence_label, p.y_evidence_label) == ("real", "synthetic")
    assert (p.x_quality_grade, p.y_quality_grade) == ("revised", "ungraded")
    assert (p.x_period, p.y_period) == ("2020-01-01", "2020-01-01")


def test_legacy_date_range_inclusive_and_out_of_range_named():
    years = (2019, 2020, 2021, 2022)
    x = [_obs(period=f"{y}-01-01", value=4.0) for y in years]
    y = [_cpi(f"{y}-01-01", 2.0) for y in years]
    sample = _build(x, y, date_range=("2020-01-01", "2021-01-01"))
    assert [p.y_period for p in sample.points] == ["2020-01-01", "2021-01-01"]
    out = [e for e in sample.exclusions if e.reason == "out_of_range"]
    assert {e.y_period for e in out} == {"2019-01-01", "2022-01-01"}
    assert out[0].detail == (
        "Y period 2019-01-01 is outside the selected window 2020-01-01..2021-01-01"
    )


def test_legacy_country_order_dedup_and_default_intersection():
    x = [_obs(period="2020-01-01", value=4.0, country=c) for c in ("USA", "BRA")]
    y = [_cpi("2020-01-01", 2.0, country=c) for c in ("USA", "BRA", "CHN")]
    ordered = _build(x, y, country_order=["USA", "USA", "BRA"])
    assert ordered.countries == ("USA", "BRA")
    default = _build(x, y)
    assert default.countries == ("BRA", "USA")  # sorted intersection


def test_legacy_shuffled_rows_identical_sample_and_csv():
    x = [
        _obs(period=f"{y}-01-01", value=float(y - 2000), vintage=f"2026-0{y - 2000}-01")
        for y in (2001, 2002, 2003)
    ]
    y = [
        _cpi(f"{y}-01-01", 2.0 * (y - 2000), vintage=f"2026-0{y - 2000}-02")
        for y in (2001, 2002, 2003)
    ]
    baseline = _build(x, y)
    xs, ys = list(x), list(y)
    random.Random(99).shuffle(xs)
    random.Random(100).shuffle(ys)
    shuffled = _build(xs, ys)
    assert shuffled == baseline
    assert pairing.pair_export_csv(shuffled) == pairing.pair_export_csv(baseline)
    assert _build(x, y) == baseline  # reproducible


def test_legacy_aggregation_n_partial_disclosed():
    x = [_mrow(f"2020-{m:02d}-01", float(m)) for m in (1, 2, 3)]
    x += [_mrow(f"2020-{m:02d}-01", None) for m in range(4, 13)]
    y = [_cpi("2020-01-01", 3.0)]
    sample = _build(
        x,
        y,
        x_indicator="policy_rate",
        aggregation="annual_mean",
        country_order=["USA"],
    )
    p = sample.points[0]
    assert p.x_value == 2.0  # (1+2+3)/3 observed members only
    assert p.x_aggregation_n == 3
    assert p.x_quality_grade == "ungraded"
    assert p.x_evidence_label == "excluded"


def test_legacy_all_null_year_aggregate_x_missing():
    x = _months(2020, None)
    y = [_cpi("2020-01-01", 3.0)]
    sample = _build(
        x,
        y,
        x_indicator="policy_rate",
        aggregation="annual_mean",
        country_order=["USA"],
    )
    assert sample.points == ()
    assert sample.exclusions[0].reason == "x_missing"
    assert sample.exclusions[0].detail == (
        "X value missing at 2020-01-01: no_observed_members"
    )


def test_legacy_incompatible_frequencies_guard():
    monthly = [_mrow("2020-01-01", 2.0)]
    annual = [_cpi("2020-01-01", 3.0)]
    with pytest.raises(ValueError) as exc:
        _build(monthly, annual, x_indicator="policy_rate")
    assert str(exc.value) == (
        "incompatible frequencies: policy_rate is 'monthly', cpi_inflation is "
        "'annual'; pairing requires compatible frequencies or the documented "
        "annual_mean aggregation (monthly/quarterly -> annual)"
    )
    quarterly = [
        _obs(
            "gdp_real_level_usa",
            "2020-01-01",
            1.0,
            unit="billions_chained_2017_usd_saar",
            frequency="quarterly",
        )
    ]
    with pytest.raises(ValueError):
        _build(
            quarterly,
            annual,
            x_indicator="gdp_real_level_usa",
        )  # quarterly vs annual, NO aggregation -> incompatible guard


def test_legacy_compatible_frequencies_ignore_aggregation():
    x = [_obs(period="2020-01-01", value=4.0)]
    y = [_cpi("2020-01-01", 2.0)]
    sample = _build(x, y, aggregation="annual_mean")
    assert sample.aggregation is None  # compatible -> no aggregation applied
    assert sample.points[0].x_aggregation_n is None
    assert sample.points[0].y_aggregation_n is None


def test_legacy_validation_closed_keys():
    x = [_obs(period="2020-01-01", value=4.0)]
    y = [_cpi("2020-01-01", 2.0)]
    cases = [
        ({"mode": "panel"}, "unknown sample mode 'panel'"),
        ({"x_transform": "log"}, "unknown pair transform 'log'"),
        ({"y_transform": "diff"}, "unknown pair transform 'diff'"),
        ({"lag_steps": -1}, "lag_steps must be an integer >= 0; got -1"),
        ({"lag_steps": True}, "lag_steps must be an integer >= 0; got True"),
        ({"lag_steps": 1.5}, "lag_steps must be an integer >= 0; got 1.5"),
        ({"aggregation": "median"}, "unknown aggregation 'median'"),
        (
            {"date_range": ("2021-01-01", "2020-01-01")},
            "date_range start '2021-01-01' is after end '2020-01-01'",
        ),
    ]
    for kw, message in cases:
        with pytest.raises(ValueError) as exc:
            _build(x, y, **kw)
        assert str(exc.value) == message


def test_legacy_build_pair_sample_signature_frozen():
    sig = inspect.signature(pairing.build_pair_sample)
    params = sig.parameters
    assert list(params) == [
        "x_obs",
        "y_obs",
        "x_indicator",
        "y_indicator",
        "mode",
        "lag_steps",
        "x_transform",
        "y_transform",
        "date_range",
        "aggregation",
        "country_order",
    ]
    assert params["x_obs"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert params["y_obs"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    for name in (
        "x_indicator",
        "y_indicator",
        "mode",
        "lag_steps",
        "x_transform",
        "y_transform",
    ):
        assert params[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert params[name].default is inspect.Parameter.empty
    for name in ("date_range", "aggregation", "country_order"):
        assert params[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert params[name].default is None
    assert list(inspect.signature(pairing.aggregate_annual_mean).parameters) == [
        "observations"
    ]


def test_legacy_dataclass_field_orders_frozen():
    expected = {
        pairing.PairedPoint: [
            "country_iso3",
            "x_period",
            "y_period",
            "x_value",
            "y_value",
            "x_unit",
            "y_unit",
            "x_vintage",
            "y_vintage",
            "x_evidence_label",
            "y_evidence_label",
            "x_quality_grade",
            "y_quality_grade",
            "x_transform",
            "y_transform",
            "lag_steps",
            "frequency",
            "mode",
            "aggregation",
            "x_aggregation_n",
            "y_aggregation_n",
        ],
        pairing.PairExclusion: [
            "country_iso3",
            "y_period",
            "x_period",
            "leg",
            "reason",
            "detail",
        ],
        pairing.PairSample: [
            "mode",
            "x_indicator",
            "y_indicator",
            "x_transform",
            "y_transform",
            "lag_steps",
            "frequency",
            "vintage_policy",
            "aggregation",
            "x_unit",
            "y_unit",
            "date_range",
            "countries",
            "points",
            "exclusions",
            "matched_y_periods",
        ],
        regression.RegressionFit: [
            "n",
            "status",
            "slope",
            "intercept",
            "pearson_r",
            "r_squared",
            "slope_std_err",
            "slope_ci_low",
            "slope_ci_high",
            "df",
            "ci_level",
            "x_mean",
            "y_mean",
            "sxx",
            "syy",
            "sse",
            "note",
        ],
        regression.Window: ["label", "start_year", "end_year"],
        regression.WindowFit: [
            "window",
            "nominal_start_year",
            "nominal_end_year",
            "resolved_end_year",
            "actual_start_year",
            "actual_end_year",
            "fit",
        ],
    }
    for cls, names in expected.items():
        assert [f.name for f in dataclasses.fields(cls)] == names
        instance = _tiny_sample().points[0] if cls is pairing.PairedPoint else None
        if instance is not None:
            with pytest.raises(dataclasses.FrozenInstanceError):
                instance.x_value = 0.0


def test_legacy_no_mutation_of_inputs():
    x = [_obs(period="2020-01-01", value=4.0)]
    y = [_cpi("2020-01-01", 2.0)]
    before = copy.deepcopy((x, y))
    _build(x, y)
    assert (x, y) == before


# ================================================================================
# LEGACY: fit_ols golden numbers (hand literals + Fraction reference)
# ================================================================================


def test_legacy_fit_ols_perfect_fit_golden_literals():
    fit = regression.fit_ols([1.0, 2.0, 3.0], [2.0, 4.0, 6.0])
    assert fit.n == 3
    assert fit.status == "ok"
    assert fit.slope == 2.0
    assert fit.intercept == 0.0
    assert fit.pearson_r == 1.0
    assert fit.r_squared == 1.0
    assert fit.slope_std_err == 0.0
    assert fit.slope_ci_low == 2.0
    assert fit.slope_ci_high == 2.0
    assert fit.df == 1
    assert fit.ci_level == 0.95
    assert fit.x_mean == 2.0
    assert fit.y_mean == 4.0
    assert fit.sxx == 2.0
    assert fit.syy == 8.0
    assert fit.sse == 0.0
    assert fit.note == NOTE_PERFECT_FIT


@pytest.mark.parametrize(
    ("xs", "ys"),
    [
        ([1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 5.0, 6.0]),
        ([4.0, 5.0, 6.0, 7.0, 8.0], [2.0, 3.5, 3.0, 4.5, 5.0]),
        (
            [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0],
            [3.0, 1.0, 4.0, 1.0, 5.0, 9.0, 2.0],
        ),
    ],
)
def test_legacy_fit_ols_fraction_reference_ok(xs, ys):
    fit = regression.fit_ols(xs, ys)
    ref = _ref_ols(xs, ys)
    assert fit.status == "ok"
    assert fit.n == len(xs)
    assert fit.df == len(xs) - 2
    for key in (
        "slope",
        "intercept",
        "pearson_r",
        "r_squared",
        "slope_std_err",
        "x_mean",
        "y_mean",
        "sxx",
        "syy",
        "sse",
    ):
        assert getattr(fit, key) == pytest.approx(ref[key], abs=1e-12), key
    # CI uses the PUBLISHED t constant (engine's own inversion agrees ~1e-6).
    assert fit.slope_ci_low == pytest.approx(ref["slope_ci_low"], abs=1e-5)
    assert fit.slope_ci_high == pytest.approx(ref["slope_ci_high"], abs=1e-5)
    assert fit.slope_ci_low < fit.slope < fit.slope_ci_high


def test_legacy_fit_ols_empty_golden():
    fit = regression.fit_ols([], [])
    assert fit.n == 0
    assert fit.status == "empty"
    assert fit.df == 0
    for name in (
        "slope",
        "intercept",
        "pearson_r",
        "r_squared",
        "slope_std_err",
        "slope_ci_low",
        "slope_ci_high",
        "x_mean",
        "y_mean",
        "sxx",
        "syy",
        "sse",
    ):
        assert getattr(fit, name) is None, name
    assert fit.note == NOTE_EMPTY


def test_legacy_fit_ols_insufficient_n_golden():
    fit = regression.fit_ols([5.0], [7.0])
    assert fit.n == 1
    assert fit.status == "insufficient_n"
    assert fit.df == 0
    assert fit.x_mean == 5.0
    assert fit.y_mean == 7.0
    for name in (
        "slope",
        "intercept",
        "pearson_r",
        "r_squared",
        "slope_std_err",
        "slope_ci_low",
        "slope_ci_high",
        "sxx",
        "syy",
        "sse",
    ):
        assert getattr(fit, name) is None, name
    assert fit.note == NOTE_INSUFFICIENT_N


def test_legacy_fit_ols_constant_x_golden():
    fit = regression.fit_ols([5.0, 5.0, 5.0], [1.0, 2.0, 3.0])
    assert fit.status == "constant_x"
    assert fit.n == 3
    assert fit.df == 1
    assert fit.x_mean == 5.0
    assert fit.y_mean == 2.0
    assert fit.sxx == 0.0
    assert fit.syy == 2.0
    for name in (
        "slope",
        "intercept",
        "pearson_r",
        "r_squared",
        "slope_std_err",
        "slope_ci_low",
        "slope_ci_high",
        "sse",
    ):
        assert getattr(fit, name) is None, name
    assert fit.note == NOTE_CONSTANT_X


def test_legacy_fit_ols_constant_y_golden():
    fit = regression.fit_ols([1.0, 2.0, 3.0], [7.0, 7.0, 7.0])
    assert fit.status == "constant_y"
    assert fit.slope == 0.0
    assert fit.intercept == 7.0
    assert fit.sse == 0.0
    assert fit.sxx == 2.0
    assert fit.syy == 0.0
    for name in (
        "pearson_r",
        "r_squared",
        "slope_std_err",
        "slope_ci_low",
        "slope_ci_high",
    ):
        assert getattr(fit, name) is None, name
    assert fit.note == NOTE_CONSTANT_Y


@pytest.mark.parametrize(("slope_sign", "r"), [(1.0, 1.0), (-1.0, -1.0)])
def test_legacy_fit_ols_insufficient_df_golden(slope_sign, r):
    xs = [1.0, 2.0]
    ys = [2.0, 4.0] if slope_sign > 0 else [4.0, 2.0]
    fit = regression.fit_ols(xs, ys)
    assert fit.status == "insufficient_df"
    assert fit.n == 2
    assert fit.df == 0
    assert fit.slope == 2.0 * slope_sign
    # intercept = my - slope*mx = 3 - (+/-2)*1.5 -> 0.0 (rising) / 6.0 (falling)
    assert fit.intercept == (0.0 if slope_sign > 0 else 6.0)
    assert fit.pearson_r == r  # copysign(1, slope), never fabricated magnitude
    assert fit.r_squared == 1.0
    assert fit.sse == 0.0
    assert fit.slope_std_err is None
    assert fit.slope_ci_low is None
    assert fit.slope_ci_high is None
    assert fit.note == NOTE_INSUFFICIENT_DF


def test_legacy_fit_ols_status_precedence():
    # constant_x outranks constant_y; n==1 outranks both.
    assert regression.fit_ols([5.0, 5.0], [7.0, 7.0]).status == "constant_x"
    assert regression.fit_ols([5.0], [7.0]).status == "insufficient_n"
    assert regression.fit_ols([], []).status == "empty"


@pytest.mark.parametrize(
    ("xs", "ys"), [([1.0], [1.0, 2.0]), ([], [1.0]), ([1.0, 2.0], [1.0])]
)
def test_legacy_fit_ols_mismatched_lengths_raise(xs, ys):
    with pytest.raises(ValueError) as exc:
        regression.fit_ols(xs, ys)
    assert str(exc.value) == (
        f"xs and ys must have equal lengths; got {len(xs)} and {len(ys)}"
    )


def test_legacy_fit_ols_centered_sums_large_offset():
    # Raw-moment formulas catastrophically cancel here; two-pass centered
    # sums stay exact (hand-computed literals).
    fit = regression.fit_ols([1e9 + 1, 1e9 + 2, 1e9 + 3], [2.0, 4.0, 6.0])
    assert fit.status == "ok"
    assert fit.slope == 2.0
    assert fit.intercept == -2e9
    assert fit.sse == 0.0
    assert fit.pearson_r == 1.0
    assert fit.r_squared == 1.0
    assert fit.slope_std_err == 0.0
    assert fit.x_mean == 1e9 + 2


def test_legacy_fit_sample_matches_fit_ols():
    sample = _tiny_sample()
    xs = [p.x_value for p in sample.points]
    ys = [p.y_value for p in sample.points]
    assert regression.fit_sample(sample) == regression.fit_ols(xs, ys)


def test_legacy_student_t_published_values():
    for df, published in T_PUBLISHED.items():
        assert regression.student_t_ppf_975(df) == pytest.approx(published, abs=1e-6)
    # df=1 is Cauchy: closed form tan(pi*(0.975-0.5)).
    assert regression.student_t_ppf_975(1) == pytest.approx(
        math.tan(math.pi * 0.475), abs=1e-9
    )


def test_legacy_student_t_invalid_df_raises():
    for df in (0, -1, True, 1.5, "2"):
        with pytest.raises(ValueError) as exc:
            regression.student_t_ppf_975(df)
        assert str(exc.value) == f"df must be an integer >= 1; got {df!r}"


def test_legacy_fitted_line_endpoints_and_none():
    fit = regression.fit_ols([1.0, 2.0, 3.0], [2.0, 4.0, 6.0])
    assert regression.fitted_line(fit, [3.0, 1.0, 2.0]) == ((1.0, 2.0), (3.0, 6.0))
    assert regression.fitted_line(fit, []) is None
    empty = regression.fit_ols([], [])
    assert regression.fitted_line(empty, [1.0]) is None
    constant_x = regression.fit_ols([5.0, 5.0], [1.0, 2.0])
    assert regression.fitted_line(constant_x, [5.0]) is None


def test_legacy_fit_statuses_and_methodology_verbatim():
    assert regression.FIT_STATUSES == (
        "ok",
        "insufficient_df",
        "constant_x",
        "constant_y",
        "insufficient_n",
        "empty",
    )
    assert regression.CI_LEVEL == 0.95
    assert regression.COVARIANCE_ESTIMATOR == COVARIANCE_ESTIMATOR
    assert regression.OLS_ASSUMPTIONS == OLS_ASSUMPTIONS
    assert regression.SAMPLE_POLICY == SAMPLE_POLICY


@pytest.mark.parametrize(
    ("xs", "ys", "note"),
    [
        ([1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 5.0, 6.0], NOTE_OK),
        ([1.0, 2.0], [2.0, 4.0], NOTE_INSUFFICIENT_DF),
        ([5.0, 5.0, 5.0], [1.0, 2.0, 3.0], NOTE_CONSTANT_X),
        ([1.0, 2.0, 3.0], [7.0, 7.0, 7.0], NOTE_CONSTANT_Y),
        ([5.0], [7.0], NOTE_INSUFFICIENT_N),
        ([], [], NOTE_EMPTY),
        ([1.0, 2.0, 3.0], [2.0, 4.0, 6.0], NOTE_PERFECT_FIT),
    ],
)
def test_legacy_status_notes_byte_identical(xs, ys, note):
    assert regression.fit_ols(xs, ys).note == note


def test_legacy_default_windows_exact():
    assert regression.default_windows() == (
        regression.Window("1990-2007", 1990, 2007),
        regression.Window("2008-2019", 2008, 2019),
        regression.Window("2020-latest", 2020, None),
    )


def test_legacy_compare_windows_inclusive_y_year_membership():
    years = (2001, 2002, 2003, 2004, 2005)
    x = [_obs(period=f"{y}-01-01", value=float(y - 2000)) for y in years]
    y = [_cpi(f"{y}-01-01", 2.0 * (y - 2000)) for y in years]
    sample = _build(x, y)
    windows = (
        regression.Window("2002-2004", 2002, 2004),
        regression.Window("2003-latest", 2003, None),
        regression.Window("1990-1999", 1990, 1999),
    )
    wfs = regression.compare_windows(sample, windows)
    assert len(wfs) == 3
    closed, latest, empty = wfs
    assert closed.fit.n == 3  # inclusive membership by Y year
    assert closed.actual_start_year == 2002
    assert closed.actual_end_year == 2004
    assert closed.fit.slope == 2.0
    assert latest.nominal_end_year is None
    assert latest.resolved_end_year == 2005  # latest -> max Y year
    assert latest.fit.n == 3
    assert latest.actual_start_year == 2003
    assert latest.actual_end_year == 2005
    assert empty.fit.status == "empty"
    assert empty.actual_start_year is None
    assert empty.actual_end_year is None
    assert empty.resolved_end_year == 1999


def test_legacy_compare_windows_guard_and_validation():
    sample = _tiny_sample()
    monthly = _build(
        [_mrow("2020-01-01", 2.0, indicator="policy_rate")],
        [_mrow("2020-01-01", 3.0, indicator="policy_rate_international")],
        x_indicator="policy_rate",
        y_indicator="policy_rate_international",
    )
    with pytest.raises(ValueError) as exc:
        regression.compare_windows(monthly, regression.default_windows())
    assert str(exc.value) == (
        "window comparison requires frequency 'annual' and mode 'time_series'; "
        "got frequency='monthly', mode='time_series'"
    )
    cross = dataclasses.replace(sample, mode="cross_section")
    with pytest.raises(ValueError):
        regression.compare_windows(cross, regression.default_windows())
    with pytest.raises(ValueError):
        regression.compare_windows(sample, (regression.Window("bad", True, 2005),))
    with pytest.raises(ValueError):
        regression.compare_windows(sample, (regression.Window("bad", 2005, 2001),))
    with pytest.raises(ValueError):
        regression.compare_windows(sample, (regression.Window("bad", 2001, "2005"),))


def test_legacy_compare_windows_empty_sample_latest_none():
    sample = _build([], [])
    (wf,) = regression.compare_windows(
        sample, (regression.Window("2020-latest", 2020, None),)
    )
    assert wf.resolved_end_year is None
    assert wf.actual_start_year is None
    assert wf.actual_end_year is None
    assert wf.fit.status == "empty"


# ================================================================================
# LEGACY: presets, labels, catalog metadata, selector delegation, display rows
# ================================================================================


def test_legacy_preset_registry_exact():
    assert pairing.PAIR_PRESETS == PRESETS_LITERAL


def test_legacy_preset_for_key_roundtrip_and_unknown():
    for preset in PRESETS_LITERAL:
        assert pairing.preset_for_key(preset["key"]) == preset
    with pytest.raises(ValueError) as exc:
        pairing.preset_for_key("nonexistent")
    assert str(exc.value) == "unknown pair preset key 'nonexistent'"


def test_legacy_label_roundtrips_and_unknown():
    assert pairing.PAIR_TRANSFORMS == ("level", "yoy", "pp_change")
    assert pairing.SAMPLE_MODES == ("time_series", "cross_section")
    assert pairing.PAIR_TRANSFORM_LABELS == {
        "level": "Level (raw)",
        "yoy": "Year-over-year % change",
        "pp_change": "Percentage-point change (1 step)",
    }
    assert pairing.SAMPLE_MODE_LABELS == {
        "time_series": "Within-country time series",
        "cross_section": "Cross-sectional (one period)",
    }
    for key, label in pairing.PAIR_TRANSFORM_LABELS.items():
        assert pairing.pair_transform_for_label(label) == key
    for key, label in pairing.SAMPLE_MODE_LABELS.items():
        assert pairing.sample_mode_for_label(label) == key
    with pytest.raises(ValueError):
        pairing.pair_transform_for_label("nope")
    with pytest.raises(ValueError):
        pairing.sample_mode_for_label("nope")


def test_legacy_closed_vocabularies_and_policy():
    assert pairing.VINTAGE_POLICY == "latest"
    assert pairing.AGGREGATION_ANNUAL_MEAN == "annual_mean"
    assert pairing.frequencies_compatible("annual", "annual") is True
    assert pairing.frequencies_compatible("monthly", "annual") is False


def test_legacy_catalog_metadata_facts():
    facts = {
        "unemployment_rate": ("annual", "percent"),
        "cpi_inflation": ("annual", "percent_per_year"),
        "policy_rate": ("monthly", "percent_per_annum"),
        "gdp_real_growth": ("annual", "percent_per_year"),
        "internet_users_pct": ("annual", "percent"),
        "account_ownership_pct": ("annual", "percent_of_adults"),
        "gdp_real_level_usa": ("quarterly", "billions_chained_2017_usd_saar"),
    }
    for indicator, (freq, unit) in facts.items():
        assert pairing.indicator_frequency(indicator) == freq
        assert pairing.indicator_unit(indicator) == unit
    with pytest.raises(ValueError):
        pairing.indicator_frequency("not_an_indicator")
    with pytest.raises(ValueError):
        pairing.indicator_unit("not_an_indicator")


def test_legacy_resolve_latest_delegates_shared_selector():
    rows = [
        _obs(period="2020-01-01", value=1.0, vintage="2026-01-01"),
        _obs(period="2020-01-01", value=3.0, vintage="2026-02-01"),
        _obs(period="2020-02-01", value=5.0),
    ]
    assert pairing._resolve_latest(list(rows)) == vintage_mod.resolve_latest(list(rows))
    conflict = [
        _obs(period="2020-01-01", value=1.0),
        _obs(period="2020-01-01", value=3.0),
    ]
    with pytest.raises(vintage_mod.VintageConflictError) as own:
        pairing._resolve_latest(list(conflict))
    with pytest.raises(vintage_mod.VintageConflictError) as shared:
        vintage_mod.resolve_latest(list(conflict))
    assert str(own.value) == str(shared.value)


def test_legacy_pair_matrix_rows_repr_cells():
    sample = _tiny_sample()
    rows = pairing.pair_matrix_rows(sample)
    assert len(rows) == 3
    assert rows[0]["x_value"] == "1.0"
    assert rows[0]["y_value"] == "2.0"
    assert rows[0]["country_iso3"] == "USA"
    assert set(rows[0]) == {
        "country_iso3",
        "x_period",
        "y_period",
        "x_value",
        "y_value",
        "x_unit",
        "y_unit",
        "x_vintage",
        "y_vintage",
        "x_evidence_label",
        "y_evidence_label",
        "x_quality_grade",
        "y_quality_grade",
    }
    assert pairing.exclusion_rows(_build([], [])) == []


# ================================================================================
# UNIFIED (pending A + main integration; NEW API imported inside the test)
# ================================================================================


def _preset_fixture(key):
    """Synthetic (x_rows, y_rows, country_order) per preset."""
    if key == "phillips":
        x = [
            _obs(period=f"{y}-01-01", value=v)
            for y, v in {2018: 4.0, 2019: 5.0, 2020: 6.0, 2021: 7.0, 2022: 8.0}.items()
        ]
        y = [
            _cpi(f"{yr}-01-01", v)
            for yr, v in {2018: 2.0, 2019: 3.5, 2020: 3.0, 2021: 4.5, 2022: 5.0}.items()
        ]
        return x, y, ["USA"]
    if key == "okun":
        x = [
            _obs("gdp_real_growth", f"{y}-01-01", v, unit="percent_per_year")
            for y, v in {2018: 2.0, 2019: 3.0, 2020: -1.0, 2021: 4.0}.items()
        ]
        y = [
            _obs(period=f"{y}-01-01", value=v)
            for y, v in {2018: 5.0, 2019: 4.5, 2020: 6.0, 2021: 5.0}.items()
        ]
        return x, y, ["USA"]
    if key == "policy_rate":
        return _months(2020, 2.0), [_cpi("2020-01-01", 3.0)], ["USA"]
    x, y = [], []
    for country, xv, yv in (("USA", 70.0, 90.0), ("BRA", 60.0, 80.0)):
        x.append(_obs("internet_users_pct", "2021-01-01", xv, country=country))
        y.append(
            _obs(
                "account_ownership_pct",
                "2021-01-01",
                yv,
                country=country,
                unit="percent_of_adults",
            )
        )
    return x, y, ["USA", "BRA"]


@pytest.mark.parametrize(
    "key", ["phillips", "okun", "policy_rate", "financial_inclusion"]
)
def test_unified_compute_pair_research_matches_legacy(key):
    research = _research()
    x, y, countries = _preset_fixture(key)
    preset = pairing.preset_for_key(key)
    legacy = pairing.build_pair_sample(
        x,
        y,
        x_indicator=preset["x_indicator"],
        y_indicator=preset["y_indicator"],
        mode=preset["mode"],
        lag_steps=preset["lag_steps"],
        x_transform=preset["x_transform"],
        y_transform=preset["y_transform"],
        aggregation=preset["aggregation"],
        country_order=countries,
    )
    request = research.request_from_preset(key, country_order=countries)
    comp = research.compute_pair_research(request, x, y)
    assert comp.sample == legacy  # every field byte-equal
    assert comp.fit == regression.fit_sample(legacy)
    assert pairing.pair_export_csv(comp.sample) == pairing.pair_export_csv(legacy)
    assert comp.request == request


def test_unified_compute_pair_research_overrides_match_legacy():
    research = _research()
    x, y, _ = _preset_fixture("phillips")
    kw = {
        "lag_steps": 1,
        "date_range": ("2019-01-01", "2022-01-01"),
        "country_order": ["USA"],
    }
    legacy = pairing.build_pair_sample(
        x,
        y,
        x_indicator="unemployment_rate",
        y_indicator="cpi_inflation",
        mode="time_series",
        x_transform="level",
        y_transform="level",
        **kw,
    )
    request = research.request_from_preset("phillips", **kw)
    comp = research.compute_pair_research(request, x, y)
    assert comp.sample == legacy
    assert comp.fit == regression.fit_sample(legacy)


def _counting_fit(monkeypatch, research):
    calls = []
    original = research.fit_ols

    def wrapper(xs, ys):
        calls.append((list(xs), list(ys)))
        return original(xs, ys)

    monkeypatch.setattr(research, "fit_ols", wrapper)
    monkeypatch.setattr(regression, "fit_ols", wrapper, raising=False)
    return calls


_CASE_META = {
    "unemployment_rate": {"name": "Unemployment, total (% of total labor force)"},
    "cpi_inflation": {"name": "Inflation, consumer prices (annual %)"},
    "policy_rate": {"name": "Short-term policy rate"},
    "gdp_real_level": {"name": "Real GDP level (constant local currency)"},
    "gdp_real_level_usa": {"name": "Real GDP level (quarterly, chained 2017 dollars)"},
}


def _rates_rows():
    """2021-2024 complete flat means 2/3/4/5; 2025 PARTIAL (11 months 5.5)."""
    x = []
    for year, mean in {2021: 2.0, 2022: 3.0, 2023: 4.0, 2024: 5.0}.items():
        x += _months(year, mean)
    x += [_mrow(f"2025-{m:02d}-01", 5.5) for m in range(1, 12)]
    y = [
        _cpi(f"{yr}-01-01", v)
        for yr, v in {2021: 1.5, 2022: 2.5, 2023: 2.8, 2024: 3.6, 2025: 3.9}.items()
    ]
    return x + y


def _split_rates(rows):
    x = [r for r in rows if r["indicator_id"] == "policy_rate"]
    y = [r for r in rows if r["indicator_id"] == "cpi_inflation"]
    return x, y


def test_unified_one_fit_per_phillips_case(monkeypatch):
    research = _research()
    from macropulse.features import research_cases

    calls = _counting_fit(monkeypatch, research)
    x, y, _ = _preset_fixture("phillips")
    result = research_cases.build_phillips_result(x + y, _CASE_META)
    assert len(calls) == 1  # ONE fit, never a duplicate OLS
    comp = result.computation
    assert comp is not None
    assert comp.fit == regression.fit_sample(comp.sample)
    xs = [p.x_value for p in comp.sample.points]
    ys = [p.y_value for p in comp.sample.points]
    assert calls[0] == (xs, ys)


def test_unified_one_fit_per_rates_case(monkeypatch):
    research = _research()
    from macropulse.features import research_cases

    calls = _counting_fit(monkeypatch, research)
    result = research_cases.build_rates_result(_rates_rows(), _CASE_META)
    assert len(calls) == 1
    comp = result.computation
    assert comp is not None
    assert comp.fit.n == 4  # complete_12 basis, lag 1
    assert comp.fit == regression.fit_sample(comp.sample)


def test_unified_gdp_and_vintage_cases_do_not_fit(monkeypatch):
    research = _research()
    import test_u16_5_research_cases as cases

    from macropulse.features import research_cases

    calls = _counting_fit(monkeypatch, research)
    gdp_rows = [
        _obs(
            "gdp_real_level",
            f"{yr}-01-01",
            v,
            country=c,
            unit="constant_local_currency",
        )
        for c, vals in (
            ("USA", {2020: 100.0, 2021: 110.0}),
            ("CHN", {2020: 200.0, 2021: 220.0}),
        )
        for yr, v in vals.items()
    ]
    gdp = research_cases.build_gdp_result(gdp_rows, _CASE_META)
    vintage = research_cases.build_vintage_result([cases.FIRST], cases.META)
    assert calls == []  # indexing / vintage replay never run an OLS
    assert gdp.computation is None
    assert vintage.computation is None


def test_unified_phillips_case_lab_reconciliation():
    research = _research()
    from macropulse.features import research_cases

    x, y, countries = _preset_fixture("phillips")
    result = research_cases.build_phillips_result(x + y, _CASE_META)
    comp = result.computation
    request = research.request_from_preset(
        "phillips", lag_steps=0, date_range=None, country_order=countries
    )
    lab = research.compute_pair_research(request, x, y)
    assert comp.sample == lab.sample  # identical points
    assert comp.fit == lab.fit  # identical fit
    assert research.sample_identity(comp.sample) == research.sample_identity(lab.sample)
    assert pairing.pair_export_csv(comp.sample) == pairing.pair_export_csv(lab.sample)
    ref = _ref_ols([4.0, 5.0, 6.0, 7.0, 8.0], [2.0, 3.5, 3.0, 4.5, 5.0])
    assert comp.fit.slope == pytest.approx(ref["slope"], abs=1e-12)
    assert comp.fit.slope == pytest.approx(0.7, abs=1e-12)  # hand slope


def test_unified_rates_case_complete_12_reconciliation():
    """C#2: the engine prefilter row-set == the legacy rates-builder filter."""
    research = _research()
    from macropulse.features import research_cases

    rows = _rates_rows()
    x, y = _split_rates(rows)
    result = research_cases.build_rates_result(rows, _CASE_META)
    comp = result.computation
    assert comp is not None
    assert comp.request.annual_policy == research.ANNUAL_POLICY_COMPLETE
    # The legacy rates-builder filter: keep rows whose country-year is complete.
    means = annual_comparison.complete_year_means(x, ["USA"])
    keep = {(c, yr) for c, ys in means.items() for yr in ys}
    filtered = [r for r in x if (r["country_iso3"], int(r["period"][:4])) in keep]
    legacy = pairing.build_pair_sample(
        filtered,
        y,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        mode="time_series",
        lag_steps=1,
        x_transform="level",
        y_transform="level",
        aggregation="annual_mean",
        country_order=["USA"],
    )
    assert comp.sample == legacy  # identical prefiltered sample
    assert comp.fit == regression.fit_sample(legacy)
    assert comp.fit.n == 4
    assert comp.fit.slope == pytest.approx(0.5, abs=1e-12)  # hand slope
    assert {f.year for f in comp.aggregation_facts} == set(means["USA"])
    head = result.values[0]
    assert head["complete_years"] == [2021, 2022, 2023, 2024]
    assert head["lag"] == 1
    # The builder still warns from the VIEWS coverage projection (no fork).
    coverage = annual_comparison.annual_incompatible_coverage(x, ["USA"])
    assert annual_comparison.annual_coverage_note(coverage) in result.warnings


def test_unified_rates_engine_facts_match_views_coverage():
    """C#2: annual_policy_facts.incomplete_years == views coverage entries."""
    research = _research()
    x, y = _split_rates(_rates_rows())
    request = research.request_from_preset(
        "policy_rate",
        lag_steps=1,
        country_order=["USA"],
        annual_policy=research.ANNUAL_POLICY_COMPLETE,
    )
    comp = research.compute_pair_research(request, x, y)
    facts = comp.annual_policy_facts
    assert facts is not None and facts.policy == "complete_12"
    coverage = annual_comparison.annual_incompatible_coverage(x, ["USA"])
    assert [
        (i.country_iso3, i.year, i.observed_months, i.missing_months)
        for i in facts.incomplete_years
    ] == [
        (c["country"], c["year"], c["observed_months"], c["missing_months"])
        for c in coverage
    ]
    assert facts.incomplete_years[0].year == 2025
    assert facts.incomplete_years[0].observed_months == 11
    assert facts.incomplete_years[0].missing_months == (12,)
    means = annual_comparison.complete_year_means(x, ["USA"])
    assert dict(facts.complete_years) == {
        c: tuple(sorted(ys)) for c, ys in means.items()
    }
    # A zero-observed year is named by NEITHER projection (0 < observed < 12).
    x2 = x + _months(2026, None)
    comp2 = research.compute_pair_research(request, x2, y)
    assert [i.year for i in comp2.annual_policy_facts.incomplete_years] == [2025]
    assert [
        c["year"] for c in annual_comparison.annual_incompatible_coverage(x2, ["USA"])
    ] == [2025]


def test_unified_rates_lab_partial_vs_case_complete_differ():
    """At lag 0 the lab partial bridge and the case complete_12 basis DIFFER."""
    research = _research()
    x, y = _split_rates(_rates_rows())
    lab_req = research.request_from_preset(
        "policy_rate", lag_steps=0, country_order=["USA"]
    )
    case_req = research.request_from_preset(
        "policy_rate",
        lag_steps=0,
        country_order=["USA"],
        annual_policy=research.ANNUAL_POLICY_COMPLETE,
    )
    lab = research.compute_pair_research(lab_req, x, y)
    case = research.compute_pair_research(case_req, x, y)
    assert lab.annual_policy_facts is None  # lab = partial-observed bridge
    assert case.annual_policy_facts is not None
    assert lab.fit.n == 5 and case.fit.n == 4
    assert lab.sample != case.sample  # explicitly different samples
    assert {p.x_value for p in lab.sample.points} - {
        p.x_value for p in case.sample.points
    } == {5.5}
    p2025 = next(p for p in lab.sample.points if p.y_period == "2025-01-01")
    assert p2025.x_aggregation_n == 11  # partial year averaged in the lab
    assert case.sample.points[-1].y_period == "2024-01-01"


def test_unified_request_from_preset_defaults_and_overrides():
    """C#4: aggregation=None means USE PRESET DEFAULT, not override-to-None."""
    research = _research()
    pr = research.request_from_preset("policy_rate")
    assert pr.aggregation == "annual_mean"  # preset default
    assert pr.lag_steps == 0
    assert pr.annual_policy is None  # lab partial bridge by default
    assert pr.country_order == ()
    assert research.request_from_preset(
        "policy_rate", aggregation=None
    ).aggregation == ("annual_mean")
    assert research.request_from_preset("phillips").aggregation is None
    assert (
        research.request_from_preset("phillips", aggregation="annual_mean").aggregation
        == "annual_mean"
    )  # explicit override wins
    assert research.request_from_preset("policy_rate", lag_steps=None).lag_steps == 0
    assert research.request_from_preset("policy_rate", lag_steps=2).lag_steps == 2
    assert (
        research.request_from_preset(
            "policy_rate", annual_policy="complete_12"
        ).annual_policy
        == "complete_12"
    )
    dedup = research.request_from_preset(
        "phillips", country_order=["USA", "USA", "BRA"]
    )
    assert dedup.country_order == ("USA", "BRA")
    ranged = research.request_from_preset(
        "phillips", date_range=["2019-01-01", "2022-01-01"]
    )
    assert ranged.date_range == ("2019-01-01", "2022-01-01")


def test_unified_request_validation_closed():
    research = _research()
    base = research.request_from_preset("phillips", country_order=["USA"])
    x, y, _ = _preset_fixture("phillips")
    bad = [
        ({"mode": "panel"}, "unknown sample mode 'panel'"),
        ({"x_transform": "log"}, "unknown pair transform 'log'"),
        ({"y_transform": "diff"}, "unknown pair transform 'diff'"),
        ({"lag_steps": -1}, "lag_steps must be an integer >= 0; got -1"),
        ({"lag_steps": True}, "lag_steps must be an integer >= 0; got True"),
        ({"lag_steps": 1.5}, "lag_steps must be an integer >= 0; got 1.5"),
        ({"aggregation": "median"}, "unknown aggregation 'median'"),
        (
            {"date_range": ("2021-01-01", "2020-01-01")},
            "date_range start '2021-01-01' is after end '2020-01-01'",
        ),
        ({"annual_policy": "nonsense"}, "unknown annual policy 'nonsense'"),
    ]
    for overrides, message in bad:
        request = dataclasses.replace(base, **overrides)
        with pytest.raises(ValueError) as exc:
            research.compute_pair_research(request, x, y)
        assert str(exc.value) == message
    # annual_policy is closed at the mapping site too (partial_observed is a
    # KERNEL policy token, NOT a request annual_policy).
    for policy in ("partial_observed", "nonsense"):
        with pytest.raises(ValueError) as exc:
            research.request_from_preset("policy_rate", annual_policy=policy)
        assert str(exc.value) == f"unknown annual policy {policy!r}"


_PAIRING_REEXPORTS = (
    "PairedPoint",
    "PairExclusion",
    "PairSample",
    "PAIR_TRANSFORMS",
    "PAIR_TRANSFORM_LABELS",
    "SAMPLE_MODES",
    "SAMPLE_MODE_LABELS",
    "VINTAGE_POLICY",
    "EXCLUSION_REASONS",
    "AGGREGATION_ANNUAL_MEAN",
    "PAIR_PRESETS",
    "preset_for_key",
    "pair_transform_for_label",
    "sample_mode_for_label",
    "indicator_frequency",
    "indicator_unit",
    "frequencies_compatible",
    "build_pair_sample",
    "aggregate_annual_mean",
    "_resolve_latest",
    "_CATALOG_BY_ID",
)
_REGRESSION_REEXPORTS = (
    "RegressionFit",
    "Window",
    "WindowFit",
    "FIT_STATUSES",
    "CI_LEVEL",
    "COVARIANCE_ESTIMATOR",
    "OLS_ASSUMPTIONS",
    "SAMPLE_POLICY",
    "fit_ols",
    "fit_sample",
    "student_t_ppf_975",
    "fitted_line",
    "default_windows",
    "compare_windows",
    "research_manifest",
    "manifest_json",
    "AggregationFact",
    "AnnualPolicyFacts",
    "_STATUS_NOTES",
    "_PERFECT_FIT_NOTE",
)


def test_unified_reexport_object_identity():
    research = _research()
    for name in _PAIRING_REEXPORTS:
        assert getattr(pairing, name) is getattr(research, name), name
    for name in _REGRESSION_REEXPORTS:
        assert getattr(regression, name) is getattr(research, name), name


def test_unified_build_pair_sample_signature_unchanged():
    research = _research()
    assert pairing.build_pair_sample is research.build_pair_sample
    sig = inspect.signature(research.build_pair_sample)
    assert list(sig.parameters) == [
        "x_obs",
        "y_obs",
        "x_indicator",
        "y_indicator",
        "mode",
        "lag_steps",
        "x_transform",
        "y_transform",
        "date_range",
        "aggregation",
        "country_order",
    ]
    assert sig == inspect.signature(pairing.build_pair_sample)


def test_unified_resolve_latest_delegation_message():
    research = _research()
    assert pairing._resolve_latest is research._resolve_latest
    conflict = [
        _obs(period="2020-01-01", value=1.0),
        _obs(period="2020-01-01", value=3.0),
    ]
    with pytest.raises(vintage_mod.VintageConflictError) as engine:
        research._resolve_latest(list(conflict))
    with pytest.raises(vintage_mod.VintageConflictError) as shared:
        vintage_mod.resolve_latest(list(conflict))
    assert str(engine.value) == str(shared.value)


def test_unified_missing_text_and_status_notes():
    research = _research()
    assert research.MISSING_TEXT == MISSING == "missing"
    cases = [
        ([1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 5.0, 6.0], NOTE_OK),
        ([1.0, 2.0], [2.0, 4.0], NOTE_INSUFFICIENT_DF),
        ([5.0, 5.0, 5.0], [1.0, 2.0, 3.0], NOTE_CONSTANT_X),
        ([1.0, 2.0, 3.0], [7.0, 7.0, 7.0], NOTE_CONSTANT_Y),
        ([5.0], [7.0], NOTE_INSUFFICIENT_N),
        ([], [], NOTE_EMPTY),
        ([1.0, 2.0, 3.0], [2.0, 4.0, 6.0], NOTE_PERFECT_FIT),
    ]
    for xs, ys, note in cases:
        assert research.fit_ols(xs, ys).note == note


def test_unified_shuffled_rows_identical_sample_and_identity():
    research = _research()
    x = [_obs(period=f"{y}-01-01", value=float(y - 2000)) for y in (2001, 2002, 2003)]
    y = [_cpi(f"{y}-01-01", 2.0 * (y - 2000)) for y in (2001, 2002, 2003)]
    baseline = _build(x, y)
    xs, ys = list(x), list(y)
    random.Random(2026).shuffle(xs)
    random.Random(1217).shuffle(ys)
    shuffled = _build(xs, ys)
    assert shuffled == baseline
    assert research.sample_identity(shuffled) == research.sample_identity(baseline)


def test_unified_feature_result_defensive_copy():
    from macropulse.features.result import FeatureResult

    values = [{"a": 1, "nested": [1, 2]}]
    units = ["percent"]
    provenance = [{"p": 1}]
    dates = ["2020-01-01"]
    warnings = ["w"]
    exclusions = ["e"]
    parameters = {"k": ["v"]}
    result = FeatureResult(
        "f",
        values,
        "text",
        units=units,
        provenance=provenance,
        dates=dates,
        warnings=warnings,
        exclusions=exclusions,
        parameters=parameters,
    )
    # caller -> envelope: a later caller mutation never rewrites the result.
    values[0]["a"] = 999
    values[0]["nested"].append(3)
    units.append("x")
    provenance[0]["p"] = 999
    dates.append("x")
    warnings.append("x")
    exclusions.append("x")
    parameters["k"].append("x")
    assert result.values == [{"a": 1, "nested": [1, 2]}]
    assert result.units == ["percent"]
    assert result.provenance == [{"p": 1}]
    assert result.dates == ["2020-01-01"]
    assert result.warnings == ["w"]
    assert result.exclusions == ["e"]
    assert result.parameters == {"k": ["v"]}
    # envelope -> caller: mutating the envelope never aliases caller containers.
    result.values[0]["a"] = 42
    result.parameters["k"].append("y")
    assert values[0]["a"] == 999  # caller's own (already-mutated) copy untouched
    assert parameters["k"] == ["v", "x"]
    assert isinstance(result.values, list)
    assert isinstance(result.parameters, dict)
    assert result.values is not values


def test_unified_feature_result_computation_semantics():
    from macropulse.features.result import FeatureResult

    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    request = research.request_from_preset("phillips", country_order=["USA"])
    comp = research.PairResearch(
        request=request,
        sample=sample,
        fit=fit,
        x_sources=(),
        y_sources=(),
        aggregation_facts=(),
        annual_policy_facts=None,
    )
    a = FeatureResult("f", [{"v": 1}], "t")
    b = FeatureResult("f", [{"v": 1}], "t", computation=comp)
    assert a.computation is None  # default None
    assert b.computation is comp
    assert a == b  # compare=False: equality unchanged by the computation
    assert "computation" not in repr(b)
    field = next(
        f for f in dataclasses.fields(FeatureResult) if f.name == "computation"
    )
    assert field.compare is False and field.repr is False and field.default is None
    assert isinstance(a.values, list)


def test_unified_registry_protocols_satisfied():
    import typing

    import test_u16_3_market_adapter as market

    from macropulse.features import registry
    from macropulse.features.overview_feature import load_overview, overview_fallback

    assert isinstance(load_overview, registry.FeatureLoader)
    assert isinstance(overview_fallback, registry.FeatureFallback)
    assert isinstance(market.load_market_test, registry.FeatureLoader)
    assert isinstance(market.market_fallback, registry.FeatureFallback)
    hints = typing.get_type_hints(registry.FeatureDescriptor)
    assert hints["loader"] is registry.FeatureLoader
    assert hints["fallback"] is registry.FeatureFallback


def test_unified_registry_descriptor_identity_and_guards():
    import test_u16_3_market_adapter as market

    from macropulse.features import registry
    from macropulse.features.overview_feature import (
        OVERVIEW_DESCRIPTOR,
        load_overview,
        overview_fallback,
    )

    assert OVERVIEW_DESCRIPTOR.loader is load_overview
    assert OVERVIEW_DESCRIPTOR.fallback is overview_fallback
    assert market.MARKET_TEST_DESCRIPTOR.loader is market.load_market_test
    reg = registry.FeatureRegistry()
    reg.register(OVERVIEW_DESCRIPTOR)
    with pytest.raises(ValueError):
        reg.register(OVERVIEW_DESCRIPTOR)  # duplicate id
    with pytest.raises(ValueError):
        reg.register(dataclasses.replace(OVERVIEW_DESCRIPTOR, id=""))
    with pytest.raises(ValueError):
        reg.register(
            dataclasses.replace(
                OVERVIEW_DESCRIPTOR,
                id="other",
                capabilities=OVERVIEW_DESCRIPTOR.capabilities | {"forecast"},
            )
        )


def _run_purity(module: str) -> None:
    probe = (
        "import sys\n"
        f"import {module}\n"
        f"assert '{module}' in sys.modules\n"
        "bad = sorted(m for m in sys.modules\n"
        "    if m.split('.')[0] in {'streamlit', 'plotly', 'sqlalchemy'}\n"
        "    or m.startswith('macropulse.views')\n"
        "    or m.startswith('macropulse.features'))\n"
        "assert not bad, f'impure import: {bad}'\n"
        "print('PURE')\n"
    )
    repo_src = str(Path(__file__).resolve().parents[1] / "src")
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "PYTHONPATH": repo_src},
    )
    assert proc.returncode == 0, proc.stderr
    assert "PURE" in proc.stdout


def test_unified_purity_analysis_research():
    _run_purity("macropulse.analysis.research")


def test_unified_purity_analysis_aggregation():
    _run_purity("macropulse.analysis.aggregation")


def test_unified_aggregate_annual_mean_delegates_kernel():
    research = _research()
    aggregation = _aggregation()
    assert pairing.aggregate_annual_mean is research.aggregate_annual_mean
    rows = _varied_year_rows()
    expected = {
        "indicator_id": "policy_rate",
        "country_iso3": "USA",
        "period": "2020-01-01",
        "value": 4.4,
        "unit": "percent_per_annum",
        "vintage": "2026-03-01",
        "evidence_label": "excluded",
        "quality_grade": "ungraded",
        "missing_reason": None,
        "release_time": "2026-01-01T09:00:00Z",
        "retrieval_time": "2026-12-16T10:00:00Z",
        "frequency": "monthly",
        "source": {"system": "bis", "code": "SYNTHETIC", "role": "primary"},
    }
    assert research.aggregate_annual_mean(rows) == [expected]
    assert aggregation.aggregate_annual_rows(rows) == [expected]


def test_unified_kernel_views_complete_year_parity():
    """C#1: complete_year_means == annual_means(complete_12) projection, always."""
    aggregation = _aggregation()
    null_supersedes = _months(2024, 2.0)
    null_supersedes[2] = _mrow("2024-03-01", 1.0, vintage="2026-01-15")
    null_supersedes.append(_mrow("2024-03-01", None, vintage="2026-06-15"))
    shuffled = _months(2024, lambda m: 0.5 * m)
    random.Random(5).shuffle(shuffled)
    fixtures = {
        "eleven_of_twelve": _months(2024, 2.0)[:11],
        "null_supersedes": null_supersedes,
        "shuffled": shuffled,
        "ramp": _months(2024, lambda m: 0.5 * m),
    }
    for name, rows in fixtures.items():
        views = annual_comparison.complete_year_means(rows, ["USA", "BRA"])
        kernel = aggregation.annual_means(
            rows, ["USA", "BRA"], policy=aggregation.POLICY_COMPLETE_12
        )
        assert set(views) == set(kernel), name
        for country in views:
            assert set(views[country]) == set(kernel[country]), (name, country)
            for year, entry in views[country].items():
                fact = kernel[country][year]
                assert entry["mean"] == fact.mean, (name, year)
                assert entry["months"] == fact.observed_months == 12
                assert entry["periods"] == fact.periods
                assert entry["unit"] == fact.unit
                assert entry["vintage"] == fact.vintage
                assert entry["evidence_label"] == fact.evidence_label
                assert entry["quality_grade"] == fact.quality_grade
                assert fact.missing_months == ()
                assert fact.policy == "complete_12"


def test_unified_research_export_manifest_hashes():
    _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    wfs = regression.compare_windows(
        sample, (regression.Window("2001-2002", 2001, 2002),)
    )
    pairs = pairing.pair_export_csv(sample)
    reg_csv = regression.regression_export_csv(sample, fit, wfs)
    text = regression.research_export_manifest(
        sample,
        fit,
        wfs,
        snapshot="snap-1",
        code_sha="c" * 40,
        pairs_csv=pairs,
        regression_csv=reg_csv,
    )
    m = json.loads(text)
    assert m["csv_sha256"]["pairs"] == hashlib.sha256(pairs.encode("utf-8")).hexdigest()
    assert (
        m["csv_sha256"]["regression"]
        == hashlib.sha256(reg_csv.encode("utf-8")).hexdigest()
    )
    assert m["snapshot"] == "snap-1" and m["code_sha"] == "c" * 40
    assert text == _ref_canonical(m)
    assert text == regression.research_export_manifest(
        sample,
        fit,
        wfs,
        snapshot="snap-1",
        code_sha="c" * 40,
        pairs_csv=pairs,
        regression_csv=reg_csv,
    )  # deterministic
    none_m = json.loads(regression.research_export_manifest(sample, fit, ()))
    assert none_m["csv_sha256"] == {"pairs": None, "regression": None}
    assert none_m["snapshot"] is None and none_m["code_sha"] is None


def test_unified_case_envelope_keys():
    from macropulse.features import research_cases

    x, y, _ = _preset_fixture("phillips")
    result = research_cases.build_phillips_result(x + y, _CASE_META)
    assert result.feature_id == "phillips_curve"
    head = result.values[0]
    assert head["case_id"] == "phillips_curve"
    assert head["kind"] == "ols_fit"
    for key in (
        "sample_size",
        "sample_period",
        "countries",
        "variables",
        "lag",
        "source",
        "finding",
        "limitation",
        "evidence_ref",
    ):
        assert key in head, key
    for key in (
        "country_order",
        "lag_steps",
        "date_range",
        "sample_period",
        "countries",
        "variables",
        "lag",
        "source",
        "sample_size",
    ):
        assert key in result.parameters, key
    assert result.computation is not None


def _gdpc1_row(cases, period, value, vintage, *, release=None):
    return cases._row(
        cases.GDPC1_ID,
        period,
        value,
        unit=cases.GDPC1_UNIT,
        frequency="quarterly",
        code="GDPC1",
        system="fred",
        vintage=vintage,
        release=release if release is not None else f"{vintage}T00:00:00Z",
        sa="seasonally_adjusted",
    )


def test_unified_vintage_builder_period_resolution():
    """C#6: default period resolves revised -> confirmed -> marks pool."""
    import test_u16_5_research_cases as cases

    from macropulse.features import research_cases

    # Single vintage -> marks pool -> that period; cutoff absent -> None.
    result = research_cases.build_vintage_result([cases.FIRST], cases.META)
    head = result.values[0]
    assert head["period"] == cases.GDPC1_PERIOD
    assert head["cutoff"] is None
    assert head["delta"] is None and head["verified"] is False
    # A revised+confirmed OLDER period outranks a confirmed-only NEWER period.
    revised_old = [
        _gdpc1_row(cases, "2023-10-01", 21000.0, "2023-11-15"),
        _gdpc1_row(cases, "2023-10-01", 21050.0, "2023-12-20"),
    ]
    confirmed_new = [_gdpc1_row(cases, "2024-01-01", 22000.0, "2024-02-15")]
    result = research_cases.build_vintage_result(
        revised_old + confirmed_new, cases.META
    )
    assert result.values[0]["period"] == "2023-10-01"  # revised pool wins
    # No revised -> confirmed pool max.
    result = research_cases.build_vintage_result(
        [_gdpc1_row(cases, "2023-10-01", 21000.0, "2023-11-15")] + confirmed_new,
        cases.META,
    )
    assert result.values[0]["period"] == "2024-01-01"
    # No confirmed release (proxy) -> marks pool max.
    proxy = [
        _gdpc1_row(cases, "2023-10-01", 21000.0, "2023-11-15", release=cases.RETRIEVAL),
        _gdpc1_row(cases, "2024-01-01", 22000.0, "2024-02-15", release=cases.RETRIEVAL),
    ]
    result = research_cases.build_vintage_result(proxy, cases.META)
    assert result.values[0]["period"] == "2024-01-01"
    # An explicit period override always wins.
    result = research_cases.build_vintage_result(
        revised_old + confirmed_new, cases.META, params={"period": "2024-01-01"}
    )
    assert result.values[0]["period"] == "2024-01-01"


def test_unified_vintage_builder_cutoff_none():
    """C#6: head cutoff is None when absent/unparseable; valid ISO passthrough."""
    import test_u16_5_research_cases as cases

    from macropulse.features import research_cases

    absent = research_cases.build_vintage_result([cases.FIRST], cases.META)
    assert absent.values[0]["cutoff"] is None
    bad = research_cases.build_vintage_result(
        [cases.FIRST], cases.META, params={"cutoff": "not-a-date"}
    )
    assert bad.values[0]["cutoff"] is None
    assert any("not an ISO date" in w for w in bad.warnings)
    ok = research_cases.build_vintage_result(
        [cases.FIRST], cases.META, params={"cutoff": "2024-04-24"}
    )
    assert ok.values[0]["cutoff"] == "2024-04-24"
    # Before the first confirmed release nothing is public (never look-ahead).
    assert ok.values[0]["first_release_value"] is None


@pytest.fixture
def r05_dash_env(monkeypatch):
    """Reuse the U07 synthetic-panel dash_env verbatim (import inside, no drift)."""
    import test_research_lab as lab

    gen = lab.dash_env.__wrapped__(monkeypatch)
    install = next(gen)
    yield install
    try:
        next(gen)
    except StopIteration:
        pass


def test_unified_vintage_dashboard_single_vintage_no_period_widget(r05_dash_env):
    """C#6: the three-point region renders with NO period widget (single vintage)."""
    import test_research_lab as lab
    import test_u16_5_research_cases as cases
    from streamlit.testing.v1 import AppTest

    from macropulse.views.labels import THREE_POINT_NOTE

    rows, countries, indicators = lab._panel_fixture()
    counts = {}
    r05_dash_env(
        lab._panel_handler(rows + [cases.FIRST], countries, indicators, counts)
    )
    at = AppTest.from_file(lab.DASHBOARD, default_timeout=60).run()
    assert not at.exception
    at.button(key="research-case-open-policymakers_knew").click().run()
    assert not at.exception
    # No "Revised quarter" period selectbox for a single-vintage chain.
    assert not [
        s for s in at.selectbox if s.key == "research-case-policymakers_knew-period"
    ]
    assert THREE_POINT_NOTE in lab._caption_text(at)
    info = lab._info_text(at)
    assert cases.GDPC1_PERIOD in info  # builder-resolved period drives the region
    assert "only the first confirmed release" in info


# ================================================================================
# POLICY (pending A): the shared named annual-aggregation kernel
# ================================================================================


def test_policy_constants_exact():
    aggregation = _aggregation()
    research = _research()
    assert aggregation.POLICY_PARTIAL_OBSERVED == "partial_observed"
    assert aggregation.POLICY_COMPLETE_12 == "complete_12"
    assert aggregation.ANNUAL_POLICIES == ("partial_observed", "complete_12")
    assert aggregation.EXPECTED_MONTHS == 12
    assert research.ANNUAL_POLICY_COMPLETE == "complete_12"


def test_policy_partial_facts_varied_year():
    aggregation = _aggregation()
    facts = aggregation.annual_means(
        _varied_year_rows(), ["USA"], policy=aggregation.POLICY_PARTIAL_OBSERVED
    )
    assert facts["USA"][2020] == aggregation.AnnualMean(
        country_iso3="USA",
        year=2020,
        policy="partial_observed",
        mean=4.4,
        expected_months=12,
        observed_months=10,
        periods=(
            "2020-01-01",
            "2020-03-01",
            "2020-05-01",
            "2020-06-01",
            "2020-07-01",
            "2020-08-01",
            "2020-09-01",
            "2020-10-01",
            "2020-11-01",
            "2020-12-01",
        ),
        missing_months=(2, 4),
        unit="percent_per_annum",
        vintage="2026-03-01",
        evidence_label="excluded",
        quality_grade="ungraded",
        latest_verified_availability="2026-03-01T09:00:00+00:00",
        availability_unknown_reason=None,
    )


def test_policy_partial_zero_observed_facts():
    aggregation = _aggregation()
    rows = [_mrow(f"2020-{m:02d}-01", None, vintage="2026-01-01") for m in range(1, 12)]
    rows.append(_mrow("2020-12-01", None, vintage="2026-12-01"))
    mean = aggregation.annual_means(
        rows, ["USA"], policy=aggregation.POLICY_PARTIAL_OBSERVED
    )["USA"][2020]
    assert mean.mean is None
    assert mean.observed_months == 0
    assert mean.periods == ()
    assert mean.missing_months == tuple(range(1, 13))
    assert mean.vintage == "2026-12-01"  # max MEMBER vintage (year was served)
    assert mean.evidence_label == "excluded"
    assert mean.latest_verified_availability is None
    assert mean.availability_unknown_reason == "no_observed_members"


def test_policy_partial_quarterly_facts():
    aggregation = _aggregation()
    rows = [
        _obs(period=f"2020-{m:02d}-01", value=float(i + 1), frequency="quarterly")
        for i, m in enumerate((1, 4, 7, 10))
    ]
    mean = aggregation.annual_means(
        rows, ["USA"], policy=aggregation.POLICY_PARTIAL_OBSERVED
    )["USA"][2020]
    assert mean.mean == 2.5
    assert mean.observed_months == 4
    assert mean.expected_months == 12
    assert mean.periods == ("2020-01-01", "2020-04-01", "2020-07-01", "2020-10-01")
    assert mean.missing_months == (2, 3, 5, 6, 8, 9, 11, 12)
    # _obs rows carry no release_time -> availability UNKNOWN (never fabricated).
    assert mean.latest_verified_availability is None
    assert mean.availability_unknown_reason == "unknown_release_time"


def test_policy_complete_12_only_complete_and_facts():
    aggregation = _aggregation()
    rows = _months(2023, 1.0) + _months(2024, lambda m: 0.5 * m)[:11]
    facts = aggregation.annual_means(
        rows, ["USA"], policy=aggregation.POLICY_COMPLETE_12
    )
    assert set(facts["USA"]) == {2023}  # incomplete 2024 excluded
    mean = aggregation.annual_means(
        _months(2024, lambda m: 0.5 * m),
        ["USA"],
        policy=aggregation.POLICY_COMPLETE_12,
    )["USA"][2024]
    assert mean.mean == 3.25
    assert mean.policy == "complete_12"
    assert mean.observed_months == 12 and mean.expected_months == 12
    assert mean.missing_months == ()
    assert mean.periods == tuple(f"2024-{m:02d}-01" for m in range(1, 13))
    assert mean.vintage == "2026-12-16"
    assert mean.evidence_label == "synthetic"
    assert mean.quality_grade == "ungraded"
    assert mean.latest_verified_availability == "2026-12-16T09:00:00+00:00"
    assert mean.availability_unknown_reason is None


def test_policy_complete_12_evidence_grade_common_or_mixed():
    aggregation = _aggregation()
    rows = _months(2024, 1.0, evidence="real", grade="revised")
    mean = aggregation.annual_means(
        rows, ["USA"], policy=aggregation.POLICY_COMPLETE_12
    )["USA"][2024]
    assert mean.evidence_label == "real" and mean.quality_grade == "revised"
    rows[3] = _mrow("2024-04-01", 1.0, evidence="synthetic", grade="revised")
    mean = aggregation.annual_means(
        rows, ["USA"], policy=aggregation.POLICY_COMPLETE_12
    )["USA"][2024]
    assert mean.evidence_label == "mixed" and mean.quality_grade == "revised"
    rows[3] = _mrow("2024-04-01", 1.0, evidence="real", grade="ungraded")
    mean = aggregation.annual_means(
        rows, ["USA"], policy=aggregation.POLICY_COMPLETE_12
    )["USA"][2024]
    assert mean.evidence_label == "real" and mean.quality_grade == "ungraded"


def test_policy_availability_max_all_known_not_first_month():
    aggregation = _aggregation()
    rows = [
        _mrow(f"2024-{m:02d}-01", 1.0, release=f"2026-{m:02d}-15T09:00:00Z")
        for m in range(1, 13)
    ]
    for policy in (aggregation.POLICY_COMPLETE_12, aggregation.POLICY_PARTIAL_OBSERVED):
        mean = aggregation.annual_means(rows, ["USA"], policy=policy)["USA"][2024]
        # MAX over observed constituents, NOT the first month's release.
        assert mean.latest_verified_availability == "2026-12-15T09:00:00+00:00"
        assert mean.availability_unknown_reason is None


def test_policy_availability_unknown_release_never_retrieval():
    aggregation = _aggregation()
    for mutate in (
        lambda r: r.__setitem__("release_time", None),
        lambda r: r.__setitem__("release_time", "not-a-date"),
        lambda r: r.pop("release_time"),
    ):
        rows = _months(2024, 1.0)
        mutate(rows[5])
        assert rows[5].get("retrieval_time")  # a known retrieval exists...
        mean = aggregation.annual_means(
            rows, ["USA"], policy=aggregation.POLICY_COMPLETE_12
        )["USA"][2024]
        # ...but retrieval_time is NEVER substituted for an unknown release.
        assert mean.latest_verified_availability is None
        assert mean.availability_unknown_reason == "unknown_release_time"


def test_policy_resolve_monthly_matches_legacy_resolution():
    aggregation = _aggregation()
    shuffled = _months(2024, lambda m: 0.5 * m)
    random.Random(11).shuffle(shuffled)
    for rows in (_varied_year_rows(), _months(2024, lambda m: 0.5 * m), shuffled):
        assert aggregation.resolve_monthly(rows, ["USA"]) == (
            annual_comparison._resolved_monthly(rows, ["USA"])
        )


def test_policy_conflicting_duplicate_month_rejected():
    """C#5: same country/period/vintage, DISTINCT values -> ValueError."""
    aggregation = _aggregation()
    a = _mrow("2024-03-01", 1.0)
    b = _mrow("2024-03-01", 3.0)
    message = (
        "conflicting duplicate month: USA 2024-03-01 vintage 2026-12-16 "
        "has differing values 1.0 and 3.0"
    )
    for rows in ([a, b], [b, a]):
        with pytest.raises(ValueError) as exc:
            aggregation.resolve_monthly(rows, ["USA"])
        assert str(exc.value) == message
        with pytest.raises(ValueError, match="conflicting duplicate month"):
            annual_comparison.complete_year_means(rows, ["USA"])


def test_policy_exact_duplicates_collapse():
    aggregation = _aggregation()
    rows = _months(2024, 1.0)
    rows.append(dict(rows[2]))  # exact duplicate of March
    resolved = aggregation.resolve_monthly(rows, ["USA"])
    assert len(resolved["USA"]) == 12
    assert (
        annual_comparison.complete_year_means(rows, ["USA"])["USA"][2024]["mean"] == 1.0
    )


def test_policy_newer_null_supersedes_observed():
    aggregation = _aggregation()
    rows = _months(2024, 2.0)
    rows[2] = _mrow("2024-03-01", 1.0, vintage="2026-01-15")
    rows.append(_mrow("2024-03-01", None, vintage="2026-06-15"))
    resolved = aggregation.resolve_monthly(rows, ["USA"])
    assert resolved["USA"][(2024, 3)]["value"] is None
    assert (
        aggregation.annual_means(rows, ["USA"], policy=aggregation.POLICY_COMPLETE_12)[
            "USA"
        ]
        == {}
    )


def test_policy_monthly_only_and_selection():
    aggregation = _aggregation()
    annual = [
        _obs(period=f"2024-{m:02d}-01", value=1.0, frequency="annual")
        for m in range(1, 13)
    ]
    quarterly = [
        _mrow(f"2024-{m:02d}-01", 1.0, frequency="quarterly") for m in (1, 4, 7, 10)
    ]
    assert aggregation.resolve_monthly(annual + quarterly, ["USA"]) == {"USA": {}}
    rows = _months(2024, 1.0, country="USA") + _months(2024, 2.0, country="CHN")
    resolved = aggregation.resolve_monthly(rows, ["USA"])
    assert set(resolved) == {"USA"}
    assert all(o["value"] == 1.0 for o in resolved["USA"].values())


def test_policy_aggregate_annual_rows_keeps_legacy_duplicates():
    """C#5: the legacy projection keeps CURRENT duplicate handling verbatim."""
    aggregation = _aggregation()
    a = _obs(period="2020-01-01", value=1.0)
    b = _obs(period="2020-01-01", value=3.0)  # same period AND vintage
    out = aggregation.aggregate_annual_rows([a, b])  # no raise (guard is scoped)
    assert out[0]["value"] == 2.0  # both members counted, byte parity
    assert out == pairing.aggregate_annual_mean([a, b])
    # The SAME identity DOES raise under resolve_monthly (guard applies there).
    mrows = [_mrow("2020-01-01", 1.0), _mrow("2020-01-01", 3.0)]
    with pytest.raises(ValueError, match="conflicting duplicate month"):
        aggregation.resolve_monthly(mrows, ["USA"])


def test_policy_11_of_12_rejected_by_complete_averaged_by_partial():
    aggregation = _aggregation()
    rows = [_mrow(f"2025-{m:02d}-01", 5.5) for m in range(1, 12)]
    assert (
        aggregation.annual_means(rows, ["USA"], policy=aggregation.POLICY_COMPLETE_12)[
            "USA"
        ]
        == {}
    )
    mean = aggregation.annual_means(
        rows, ["USA"], policy=aggregation.POLICY_PARTIAL_OBSERVED
    )["USA"][2025]
    assert mean.mean == 5.5
    assert mean.observed_months == 11
    assert mean.missing_months == (12,)


def test_policy_country_selection_dedup_and_empty():
    aggregation = _aggregation()
    rows = _months(2024, 1.0, country="USA") + _months(2024, 2.0, country="CHN")
    facts = aggregation.annual_means(
        rows, ["USA", "USA"], policy=aggregation.POLICY_PARTIAL_OBSERVED
    )
    assert list(facts) == ["USA"]
    assert (
        aggregation.annual_means(rows, [], policy=aggregation.POLICY_PARTIAL_OBSERVED)
        == {}
    )
    facts2 = aggregation.annual_means(
        rows, ["CHN", "USA"], policy=aggregation.POLICY_COMPLETE_12
    )
    assert list(facts2) == ["CHN", "USA"]  # selection order kept


def test_policy_partial_real_evidence_iff_all_observed_real():
    aggregation = _aggregation()

    def rows(labels):
        return [
            _obs(period=f"2020-{m:02d}-01", value=1.0, evidence=lab)
            for m, lab in enumerate(labels, start=1)
        ]

    def evidence(rs):
        return aggregation.annual_means(
            rs, ["USA"], policy=aggregation.POLICY_PARTIAL_OBSERVED
        )["USA"][2020].evidence_label

    assert evidence(rows(["real", "real"])) == "real"
    assert evidence(rows(["real", "synthetic"])) == "excluded"
    mixed = rows(["real", "real"]) + [
        _obs(period="2020-03-01", value=None, evidence="synthetic")
    ]
    assert evidence(mixed) == "real"  # NULL members do not vote


def test_policy_unknown_policy_raises():
    aggregation = _aggregation()
    with pytest.raises(ValueError) as exc:
        aggregation.annual_means([], ["USA"], policy="nonsense")
    assert str(exc.value) == "unknown annual policy 'nonsense'"


# ================================================================================
# MANIFEST (pending A): canonical JSON, sample identity, deterministic manifest
# ================================================================================


def _rebuild_sample(manifest):
    research = _research()
    params = {k: v for k, v in manifest["parameters"].items() if k != "annual_policy"}
    params["date_range"] = (
        tuple(params["date_range"]) if params["date_range"] is not None else None
    )
    params["countries"] = tuple(params["countries"])
    return research.PairSample(
        **params,
        points=tuple(research.PairedPoint(**r) for r in manifest["rows"]),
        exclusions=tuple(research.PairExclusion(**e) for e in manifest["exclusions"]),
        matched_y_periods=tuple(manifest["matched_y_periods"]),
    )


def _rebuild_fit(manifest):
    return _research().RegressionFit(**manifest["fit"])


def _rebuild_windows(manifest):
    research = _research()
    out = []
    for w in manifest["windows"]:
        out.append(
            research.WindowFit(
                window=research.Window(**w["window"]),
                nominal_start_year=w["nominal_start_year"],
                nominal_end_year=w["nominal_end_year"],
                resolved_end_year=w["resolved_end_year"],
                actual_start_year=w["actual_start_year"],
                actual_end_year=w["actual_end_year"],
                fit=research.RegressionFit(**w["fit"]),
            )
        )
    return tuple(out)


def test_manifest_canonical_json_sorted_compact_utf8():
    research = _research()
    assert research.canonical_json({"b": 1, "a": {"d": 2, "c": 3}}) == (
        '{"a":{"c":3,"d":2},"b":1}'
    )
    assert research.canonical_json({"k": "café"}) == '{"k":"café"}'
    assert research.canonical_json([1, 2]) == "[1,2]"
    assert research.canonical_json({"z": None}) == '{"z":null}'


def test_manifest_canonical_json_rejects_non_finite():
    research = _research()
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            research.canonical_json({"v": bad})


@pytest.mark.parametrize(
    "value",
    [
        0.1 + 0.2,
        1 / 3,
        2.94952520485207,
        0.17600000000000016,
        5.1433333333333335,
        1e308,
        5e-324,
        -0.0,
        1.7976931348623157e308,
    ],
)
def test_manifest_float_roundtrip_exact(value):
    research = _research()
    loaded = json.loads(research.canonical_json({"v": value}))["v"]
    assert loaded == value
    assert repr(loaded) == repr(value)  # shortest round-trip repr preserved


def test_manifest_sample_identity_matches_reference():
    research = _research()
    for sample in (_tiny_sample(), _policy_sample(), _cross_section_sample()):
        assert research.sample_identity(sample) == _ref_sample_identity(sample)


def test_manifest_sample_identity_deterministic_tamper_evident():
    research = _research()
    sample = _tiny_sample()
    base = research.sample_identity(sample)
    assert base == research.sample_identity(sample)
    assert len(base) == 64 and all(c in "0123456789abcdef" for c in base)
    p0 = sample.points[0]
    rest = sample.points[1:]
    tampered = [
        dataclasses.replace(
            sample, points=(dataclasses.replace(p0, x_value=p0.x_value + 1.0),) + rest
        ),
        dataclasses.replace(
            sample, points=(dataclasses.replace(p0, y_value=p0.y_value + 1.0),) + rest
        ),
        dataclasses.replace(
            sample, points=(dataclasses.replace(p0, y_period="2009-01-01"),) + rest
        ),
        dataclasses.replace(sample, lag_steps=1),
        dataclasses.replace(sample, mode="cross_section"),
        dataclasses.replace(sample, x_transform="yoy"),
        dataclasses.replace(sample, date_range=("2001-01-01", "2003-01-01")),
        dataclasses.replace(sample, aggregation="annual_mean"),
        dataclasses.replace(sample, countries=("USA", "BRA")),
        dataclasses.replace(sample, x_unit="percent_other"),
    ]
    for t in tampered:
        assert research.sample_identity(t) != base


def test_manifest_key_set_and_unknowns_null():
    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    m = research.research_manifest(sample, fit)
    assert set(m) == {
        "manifest_version",
        "research_run_id",
        "algorithm_version",
        "sample_id",
        "indicators",
        "parameters",
        "rows",
        "exclusions",
        "matched_y_periods",
        "fit",
        "windows",
        "aggregation",
        "annual_policy",
        "snapshot",
        "code_sha",
        "csv_sha256",
    }
    assert m["manifest_version"] == 1
    assert m["algorithm_version"] == "r05-research-v1"
    assert m["snapshot"] is None and m["code_sha"] is None
    assert m["csv_sha256"] == {"pairs": None, "regression": None}
    assert m["annual_policy"] is None
    assert m["aggregation"] == [] and m["windows"] == []
    assert not any("timestamp" in k or "clock" in k for k in m)  # NO clock key


def test_manifest_fit_and_indicators():
    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    m = research.research_manifest(sample, fit, x_sources=('{"a":1}',))
    assert m["fit"] == dataclasses.asdict(fit)
    assert m["indicators"]["x"]["indicator_id"] == "unemployment_rate"
    assert m["indicators"]["x"]["unit"] == "percent"
    assert list(m["indicators"]["x"]["sources"]) == ['{"a":1}']
    assert m["indicators"]["y"]["unit"] == "percent_per_year"
    empty = research.research_manifest(_build([], []), regression.fit_ols([], []))
    assert empty["fit"]["slope"] is None  # undefined -> JSON null, never fabricated
    assert json.loads(research.manifest_json(empty))["fit"]["slope"] is None


def test_manifest_parameters_and_annual_policy():
    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    m = research.research_manifest(sample, fit)
    assert set(m["parameters"]) == set(_IDENTITY_KEYS) | {"annual_policy"}
    expected = {k: getattr(sample, k) for k in _IDENTITY_KEYS}
    expected["date_range"] = None
    expected["countries"] = ["USA"]
    assert {
        k: v for k, v in m["parameters"].items() if k != "annual_policy"
    } == expected
    assert m["parameters"]["annual_policy"] is None
    facts = research.AnnualPolicyFacts(
        policy="complete_12", complete_years=(("USA", (2020,)),), incomplete_years=()
    )
    m2 = research.research_manifest(sample, fit, annual_policy_facts=facts)
    assert m2["parameters"]["annual_policy"] == "complete_12"
    assert m2["annual_policy"] == dataclasses.asdict(facts)
    assert m2["sample_id"] == m["sample_id"]
    assert m2["research_run_id"] != m["research_run_id"]


def test_manifest_identity_recipe_parameters_minus_policy():
    """C#3: parameters minus annual_policy, re-hashed, == sample_identity."""
    research = _research()
    facts = research.AnnualPolicyFacts(
        policy="complete_12", complete_years=(("USA", (2020,)),), incomplete_years=()
    )
    for sample in (_tiny_sample(), _policy_sample()):
        fit = regression.fit_sample(sample)
        for kwargs in ({}, {"annual_policy_facts": facts}):
            m = research.research_manifest(sample, fit, **kwargs)
            params = {k: v for k, v in m["parameters"].items() if k != "annual_policy"}
            payload = _ref_canonical({"parameters": params, "rows": m["rows"]})
            digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
            assert digest == m["sample_id"]
            assert m["sample_id"] == research.sample_identity(sample)


def test_manifest_empty_sample_records_units_frequency():
    """C#3: an empty-sample manifest stays reconstructible (units/frequency)."""
    research = _research()
    sample = _build([], [])
    fit = regression.fit_sample(sample)
    m = research.research_manifest(sample, fit)
    assert m["rows"] == []
    assert m["parameters"]["x_unit"] == "percent"
    assert m["parameters"]["y_unit"] == "percent_per_year"
    assert m["parameters"]["frequency"] == "annual"
    assert m["parameters"]["mode"] == "time_series"
    rebuilt = _rebuild_sample(json.loads(research.manifest_json(m)))
    assert rebuilt == sample
    assert pairing.pair_export_csv(rebuilt) == pairing.pair_export_csv(sample)


def test_manifest_reconstruct_pairs_csv():
    research = _research()
    for sample in (_tiny_sample(), _policy_sample()):
        fit = regression.fit_sample(sample)
        m = research.research_manifest(sample, fit)
        loaded = json.loads(research.manifest_json(m))
        rebuilt = _rebuild_sample(loaded)
        assert rebuilt == sample
        assert pairing.pair_export_csv(rebuilt) == pairing.pair_export_csv(sample)


def test_manifest_reconstruct_regression_csv():
    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    wfs = regression.compare_windows(sample, regression.default_windows())
    m = research.research_manifest(sample, fit, window_fits=wfs)
    loaded = json.loads(research.manifest_json(m))
    rebuilt_sample = _rebuild_sample(loaded)
    rebuilt_fit = _rebuild_fit(loaded)
    rebuilt_wfs = _rebuild_windows(loaded)
    assert regression.regression_export_csv(
        rebuilt_sample, rebuilt_fit, rebuilt_wfs
    ) == regression.regression_export_csv(sample, fit, wfs)


def test_manifest_recomputed_identity_equals_sample_id():
    research = _research()
    sample = _policy_sample()
    fit = regression.fit_sample(sample)
    m = research.research_manifest(sample, fit)
    rebuilt = _rebuild_sample(json.loads(research.manifest_json(m)))
    assert research.sample_identity(rebuilt) == m["sample_id"]


def test_manifest_tampered_row_changes_identity():
    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    m = research.research_manifest(sample, fit)
    loaded = json.loads(research.manifest_json(m))
    loaded["rows"][0]["x_value"] += 1.0
    rebuilt = _rebuild_sample(loaded)
    assert research.sample_identity(rebuilt) != m["sample_id"]


def test_manifest_json_canonical_deterministic():
    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    m = research.research_manifest(sample, fit)
    text = research.manifest_json(m)
    assert text == _ref_canonical(m)
    assert text == research.manifest_json(research.research_manifest(sample, fit))
    assert json.loads(text) == m


def test_manifest_precision_sensitive_roundtrip():
    research = _research()
    xs = [
        0.30000000000000004,
        2.94952520485207,
        0.17600000000000016,
        5.1433333333333335,
    ]
    ys = [0.1, 0.2, 0.3, 0.4]
    x = [_obs(period=f"{2001 + i}-01-01", value=v) for i, v in enumerate(xs)]
    y = [_cpi(f"{2001 + i}-01-01", v) for i, v in enumerate(ys)]
    sample = _build(x, y)
    fit = regression.fit_sample(sample)
    m = research.research_manifest(sample, fit)
    loaded = json.loads(research.manifest_json(m))
    rebuilt = _rebuild_sample(loaded)
    assert pairing.pair_export_csv(rebuilt) == pairing.pair_export_csv(sample)
    for p, orig in zip(rebuilt.points, sample.points):
        assert repr(p.x_value) == repr(orig.x_value)
        assert repr(p.y_value) == repr(orig.y_value)
    assert research.sample_identity(rebuilt) == m["sample_id"]
    assert repr(_rebuild_fit(loaded).slope) == repr(fit.slope)


def test_manifest_windows_shape_and_order():
    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    wfs = regression.compare_windows(sample, regression.default_windows())
    m = research.research_manifest(sample, fit, window_fits=wfs)
    assert m["windows"] == [dataclasses.asdict(w) for w in wfs]
    assert [w["window"]["label"] for w in m["windows"]] == [
        "1990-2007",
        "2008-2019",
        "2020-latest",
    ]
    assert set(m["windows"][0]) == {
        "window",
        "nominal_start_year",
        "nominal_end_year",
        "resolved_end_year",
        "actual_start_year",
        "actual_end_year",
        "fit",
    }


def test_manifest_csv_sha_separate_from_code_sha():
    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    m = research.research_manifest(
        sample,
        fit,
        code_sha="a" * 40,
        pairs_csv_sha256="b" * 64,
        regression_csv_sha256="c" * 64,
    )
    assert m["code_sha"] == "a" * 40
    assert m["csv_sha256"] == {"pairs": "b" * 64, "regression": "c" * 64}


def test_manifest_shuffled_input_same_identity():
    research = _research()
    x = [_obs(period=f"{y}-01-01", value=float(y - 2000)) for y in (2001, 2002, 2003)]
    y = [_cpi(f"{y}-01-01", 2.0 * (y - 2000)) for y in (2001, 2002, 2003)]
    baseline = _build(x, y)
    xs, ys = list(x), list(y)
    random.Random(3).shuffle(xs)
    random.Random(4).shuffle(ys)
    shuffled = _build(xs, ys)
    m1 = research.research_manifest(baseline, regression.fit_sample(baseline))
    m2 = research.research_manifest(shuffled, regression.fit_sample(shuffled))
    assert m1["sample_id"] == m2["sample_id"]
    assert research.manifest_json(m1) == research.manifest_json(m2)


# ================================================================================
# BOUNDARY (pending A + main): display shaping stays in views; dependency direction
# ================================================================================


def test_boundary_views_keep_display_shaping():
    research = _research()
    for fn in (
        pairing.pair_export_csv,
        pairing.pair_matrix_rows,
        pairing.exclusion_rows,
    ):
        assert fn.__module__ == "macropulse.views.pairing"
    for fn in (
        regression.regression_export_csv,
        regression._csv_cell,
        regression.research_export_manifest,
    ):
        assert fn.__module__ == "macropulse.views.regression"
    # The engine never owns display/export shaping.
    assert not hasattr(research, "pair_export_csv")
    assert not hasattr(research, "regression_export_csv")
    assert not hasattr(research, "pair_matrix_rows")
    assert not hasattr(research, "exclusion_rows")


def test_boundary_result_no_runtime_analysis_import():
    from macropulse.features import result as result_mod

    tree = ast.parse(inspect.getsource(result_mod))

    def analysis_imports(node):
        return [
            n
            for n in ast.walk(node)
            if isinstance(n, ast.ImportFrom)
            and (n.module or "").startswith("macropulse.analysis")
        ]

    tc_blocks = [
        n
        for n in tree.body
        if isinstance(n, ast.If)
        and isinstance(n.test, ast.Name)
        and n.test.id == "TYPE_CHECKING"
    ]
    # The PairResearch import exists ONLY under TYPE_CHECKING (typing-only).
    assert tc_blocks and any(analysis_imports(b) for b in tc_blocks)
    for node in tree.body:
        if node in tc_blocks:
            continue
        assert not analysis_imports(node), "runtime analysis import in result.py"


def test_boundary_views_no_function_level_analysis_imports():
    for mod in (pairing, regression, annual_comparison):
        tree = ast.parse(inspect.getsource(mod))
        functions = [
            n
            for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        for fn in functions:
            for n in ast.walk(fn):
                if isinstance(n, ast.ImportFrom):
                    assert not (n.module or "").startswith("macropulse.analysis"), (
                        mod.__name__,
                        fn.name,
                    )
                if isinstance(n, ast.Import):
                    assert not any(
                        a.name.startswith("macropulse.analysis") for a in n.names
                    ), (mod.__name__, fn.name)


@pytest.mark.parametrize(
    ("retrieval", "reason"),
    [
        ("2026-12-16T09:00:00Z", "retrieval_proxy"),
        ("2026-12-16T17:00:00+08:00", "retrieval_proxy"),
        (None, "unknown_retrieval_time"),
        ("invalid", "unknown_retrieval_time"),
    ],
)
def test_annual_availability_matches_replay_without_distorting_mean(retrieval, reason):
    from macropulse.views.replay import confirmed_release_index

    rows = _months(2024, lambda month: float(month))
    rows[2]["retrieval_time"] = retrieval
    assert confirmed_release_index([rows[2]]) == {}
    for policy in ("partial_observed", "complete_12"):
        fact = _aggregation().annual_means(rows, ["USA"], policy=policy)["USA"][2024]
        assert fact.mean == 6.5 and fact.observed_months == 12
        assert fact.latest_verified_availability is None
        assert fact.availability_unknown_reason == reason


def test_run_identity_binds_provenance_without_changing_sample_or_csv():
    research = _research()
    sample = _tiny_sample()
    fit = regression.fit_sample(sample)
    sources = ('{"code":"B"}', '{"code":"A"}')

    def build(**changes):
        kw = {"x_sources": sources, "snapshot": "test:1", "code_sha": "a" * 40}
        return research.research_manifest(sample, fit, **(kw | changes))

    base = build()
    assert len(base["research_run_id"]) == 64
    assert build(x_sources=sources[::-1]) == base
    assert (
        build(pairs_csv_sha256="f" * 64)["research_run_id"] == base["research_run_id"]
    )
    for changed in (
        build(snapshot="test:2"),
        build(x_sources=sources[:1]),
        build(code_sha=None),
    ):
        assert changed["sample_id"] == base["sample_id"]
        assert changed["research_run_id"] != base["research_run_id"]
    assert build(code_sha=None)["code_sha"] is None
