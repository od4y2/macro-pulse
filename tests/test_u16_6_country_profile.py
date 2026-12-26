"""U16.6 worker B — independent fixture tests for ``features.country_profile``.

ALL DATA HERE IS FICTIONAL / SYNTHETIC / TEST-ONLY (every row
evidence_label="synthetic"). The per-economy indicator series, the Findex
survey waves, the constant-LCU GDP levels and the monthly policy rates below
are invented fixtures shaped like served ``ObservationOut`` rows — never
presented as observed macro data. No network, no DB, no clock reads, no
AppTest / from_file: pure-builder tests only.

Three layers, per evidence/U16.6/contract.md:

1. ENGINE CROSS-CHECKS against the EXISTING pure engines (assembly /
   labels / briefing.claims). They verify every hand-derived expectation
   used by the builder tests and pass independently of Agent A.
2. ADAPTER + BUILDER tests against the FIXED module interface.
   ``macropulse.features.country_profile`` is Agent A's file, landing
   concurrently: it is imported guarded and an explicit fixture FAILS
   (never skips, never lowers an assertion) with a pending-A signal until it
   lands (the test_u16_5_research_cases.py pattern).
3. REGISTRY / SECOND-ENTITY-KIND / PURITY tests.

INDEPENDENT expected values (a DIFFERENT method than the engines):
- latest common period via an explicit set intersection written by hand
  (the engine sorts per-country observed sets);
- coverage counts via explicit observed / NULL / no-row tallies over the
  union grid (the engine uses set arithmetic);
- freshness via hand calendar-month arithmetic and the documented
  FRESHNESS_LAG_STEPS=2 boundary (the engine divides by FREQUENCY_STEP_MONTHS);
- the prior comparable change via plain subtraction (pp) for percent-family
  units and 100*(latest/prior - 1) (%) for other units — the two semantics
  are pinned to DIFFERENT numbers so a wrong-unit implementation fails;
- the survey-wave prior via the previous observed WAVE (triennial), never the
  previous calendar year (a NULL non-survey year sits between the waves).
Numeric tolerance 1e-9 throughout; raw latest values are asserted EXACT.

CONTRACT AMBIGUITIES (reported, mirroring U16.5 — followed literally here):
- ``change`` is read as a single comparable number: percentage points for the
  percent-family units (overview.PERCENT_UNITS) and relative % for any other
  unit ("unit-aware pp vs %"). The scanner accepts a plain number, a dict
  carrying the number under a closed key list, or a signed-number string, but
  the VALUE assertion is exact and unit-aware — never weakened.
- ``freshness`` may be the state string or a freshness_summary-shaped dict;
  the scanner reads the state from either and fails loudly when absent.
- ``section`` may be the ProfileSection id or its label; the test pins that it
  identifies the CORRECT economy-aware section for the indicator.
- USA-only indicators (policy_rate / gdp_real_level_usa) for a non-USA economy
  may surface as an ``unavailable`` snapshot row OR be named in
  warnings/exclusions with the adapter reason; both placements are accepted,
  but a fabricated figure is never allowed.
- no-common-period peer comparison returns EMPTY values (values == []) plus an
  explicit reason and a supported alternative indicator (the contract pins
  "empty values, never fabricated"); identity / mixed-unit / cross-currency
  refusals accept a ValueError raise OR an empty-values named refusal (the
  contract's "rejected/named" duality, the U16.5 incompatible-frequency pattern).
- CountryProfileAdapter() is constructed with no arguments (the contract pins
  economy-specific methods, not constructor parameters).

Run:
  PYTHONPATH=src ~/venvs/mp-dev/bin/python -m pytest \
    tests/test_u16_6_country_profile.py -q -p no:cacheprovider
"""

from __future__ import annotations

import copy
import dataclasses
import inspect
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from macropulse.briefing.claims import consecutive_periods
from macropulse.catalog import CATALOG
from macropulse.features.result import FeatureResult
from macropulse.scope import COUNTRIES
from macropulse.views import assembly, labels

try:
    from macropulse.features import country_profile as cp
except ModuleNotFoundError:  # Agent A's module is landing concurrently.
    cp = None


@pytest.fixture()
def country_profile():
    """Fail (not skip) with an explicit pending-A signal until A's module lands."""
    if cp is None:
        pytest.fail("pending-A: macropulse.features.country_profile has not landed yet")
    return cp


# --- catalog-anchored metadata (single source of truth) -------------------------

CATALOG_BY_ID = {i.indicator_id: i for i in CATALOG}
INDICATOR_BY_ID = {
    i.indicator_id: {
        "indicator_id": i.indicator_id,
        "name": i.name,
        "unit": i.unit,
        "frequency": i.frequency,
        "seasonal_adjustment": i.seasonal_adjustment,
    }
    for i in CATALOG
}
PANEL = [c.iso3 for c in COUNTRIES]

# The closed percent-family set (overview.PERCENT_UNITS): a difference between
# two such rates is percentage points; any other unit takes a relative % change.
PERCENT_UNITS = frozenset(
    {
        "percent",
        "percent_per_year",
        "percent_per_annum",
        "percent_gross",
        "percent_of_adults",
        "percent_of_gdp",
    }
)

AS_OF = date(2026, 12, 16)  # caller-supplied; no clock reads
DATA_VERSION = "s03-v1"
VINTAGE = "2026-12-16"
RETRIEVAL = "2026-12-16T12:00:00Z"
TOL = 1e-9


def _approx(a: float, b: float) -> bool:
    return abs(a - b) <= TOL


def _row(
    indicator_id: str,
    country: str,
    period: str,
    value: float | None,
    *,
    unit: str | None = None,
    frequency: str | None = None,
) -> dict:
    """One synthetic served observation row, catalog-consistent by default.

    ``unit`` / ``frequency`` default to the catalog entry so fixtures stay
    honest; the mixed-unit test overrides ``unit`` deliberately.
    """
    entry = CATALOG_BY_ID[indicator_id]
    return {
        "indicator_id": indicator_id,
        "country_iso3": country,
        "period": period,
        "value": value,
        "unit": unit if unit is not None else entry.unit,
        "frequency": frequency if frequency is not None else entry.frequency,
        "seasonal_adjustment": entry.seasonal_adjustment,
        "source": {
            "system": entry.primary_source.system,
            "code": entry.primary_source.code,
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": f"{VINTAGE}T13:30:00Z",
        "retrieval_time": RETRIEVAL,
        "vintage": VINTAGE,
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None if value is not None else "synthetic_missing_value",
    }


def _annual(country: str, indicator_id: str, values: dict[int, float | None]) -> list:
    return [
        _row(indicator_id, country, f"{y}-01-01", v) for y, v in sorted(values.items())
    ]


# --- envelope scanners (closed shapes; full precision; fail loudly) -------------


def _dicts(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _dicts(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _dicts(v)


def _leaves(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _leaves(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _leaves(v)
    else:
        yield value


def _numbers(obj) -> list[float]:
    return [
        v
        for v in _leaves(obj)
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    ]


def _named(result: FeatureResult) -> str:
    return " ".join(result.warnings + result.exclusions) + " " + result.text_summary


_CHANGE_KEYS = ("value", "change", "delta", "amount", "pp", "pct", "percent")


def _change_number(row: dict) -> float | None:
    """The single comparable change number from a snapshot row.

    Accepts a plain number, a dict carrying it under a closed key list, or a
    signed-number string. The VALUE is asserted exactly elsewhere — this only
    resolves the container shape the contract leaves open.
    """
    ch = row.get("change")
    if isinstance(ch, (int, float)) and not isinstance(ch, bool):
        return float(ch)
    if isinstance(ch, dict):
        for k in _CHANGE_KEYS:
            v = ch.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return float(v)
        return None
    if isinstance(ch, str):
        m = re.search(r"[-+]?\d+(?:\.\d+)?", ch)
        if m:
            return float(m.group(0))
    return None


def _freshness_state(row: dict) -> str | None:
    f = row.get("freshness")
    if isinstance(f, str):
        return f
    if isinstance(f, dict) and isinstance(f.get("state"), str):
        return f["state"]
    return None


def _snapshot_row(rows: list[dict], indicator_id: str) -> dict:
    matches = [r for r in rows if r.get("indicator_id") == indicator_id]
    assert len(matches) == 1, (
        f"expected exactly one snapshot row for {indicator_id}, found {len(matches)}"
    )
    return matches[0]


def _supported_ids(adapter, economy: str) -> list[str]:
    ids: list[str] = []
    for section in adapter.sections_for(economy):
        for ind in section.indicator_ids:
            if ind not in ids:
                ids.append(ind)
    return ids


# =================================================================================
# LAYER 1 — ENGINE CROSS-CHECKS (existing engines; verify the hand expectations)
# =================================================================================


def test_engine_latest_common_period_is_hand_intersection_max() -> None:
    # USA observed {2022,2023,2024}; CHN observed {2022,2023}. Hand intersection
    # {2022,2023}; max 2023 — NOT USA's own latest 2024.
    rows = _annual("USA", "cpi_inflation", {2022: 2.0, 2023: 3.0, 2024: 9.9})
    rows += _annual("CHN", "cpi_inflation", {2022: 1.0, 2023: 4.0})
    usa_obs = {o["period"] for o in rows if o["country_iso3"] == "USA"}
    chn_obs = {o["period"] for o in rows if o["country_iso3"] == "CHN"}
    hand_common = sorted(usa_obs & chn_obs)
    assert hand_common == ["2022-01-01", "2023-01-01"]
    assert assembly.latest_common_period(rows, ["USA", "CHN"]) == hand_common[-1]
    assert assembly.latest_common_period(rows, ["USA", "CHN"]) == "2023-01-01"
    # Disjoint observed periods -> NO common period (the no-overlap premise).
    disjoint = _annual("USA", "cpi_inflation", {2022: 2.0, 2023: 3.0})
    disjoint += _annual("CHN", "cpi_inflation", {2024: 4.0, 2025: 5.0})
    assert assembly.latest_common_period(disjoint, ["USA", "CHN"]) is None


def test_engine_coverage_counts_match_hand_tallies() -> None:
    # Union grid {2022,2023,2024}. USA: observed 2022/2023, NULL 2024.
    # CHN: observed 2022, NULL 2023, NO row 2024.
    rows = _annual("USA", "cpi_inflation", {2022: 2.0, 2023: 3.0, 2024: None})
    rows += _annual("CHN", "cpi_inflation", {2022: 1.0, 2023: None})
    counts = {c["country"]: c for c in assembly.coverage_counts(rows, ["USA", "CHN"])}
    # Hand: USA observed 2, missing 1 (source_no_data 1, no_record 0), total 3.
    assert counts["USA"]["observed"] == 2
    assert counts["USA"]["missing"] == 1
    assert counts["USA"]["source_no_data"] == 1
    assert counts["USA"]["no_record"] == 0
    assert counts["USA"]["total_periods"] == 3
    # Hand: CHN observed 1, missing 2 (source_no_data 1, no_record 1), total 3.
    assert counts["CHN"]["observed"] == 1
    assert counts["CHN"]["missing"] == 2
    assert counts["CHN"]["source_no_data"] == 1
    assert counts["CHN"]["no_record"] == 1
    assert counts["CHN"]["total_periods"] == 3
    for c in counts.values():
        assert c["missing"] == c["source_no_data"] + c["no_record"]


def test_engine_freshness_two_step_boundary() -> None:
    # Annual 2025 at as_of 2026-12-16: age 23 months -> 23/12 < 2 -> current.
    current = _annual("USA", "cpi_inflation", {2025: 3.0})
    row = labels.freshness_summary(current, AS_OF)[0]
    assert row["age_months"] == 23
    assert row["state"] == "current"
    # Annual 2023: age 47 months -> 47/12 >= 2 -> lagging.
    stale = _annual("USA", "cpi_inflation", {2023: 3.0})
    assert labels.freshness_summary(stale, AS_OF)[0]["state"] == "lagging"
    # Monthly boundary: 2026-10-01 is exactly 2 steps -> lagging; 2026-11-01 -> current.
    two = [_row("policy_rate_international", "USA", "2026-10-01", 3.0)]
    one = [_row("policy_rate_international", "USA", "2026-11-01", 3.0)]
    assert labels.freshness_summary(two, AS_OF)[0]["age_steps"] == 2
    assert labels.freshness_summary(two, AS_OF)[0]["state"] == "lagging"
    assert labels.freshness_summary(one, AS_OF)[0]["state"] == "current"
    # All-NULL -> no_data.
    none = _annual("USA", "cpi_inflation", {2024: None, 2025: None})
    assert labels.freshness_summary(none, AS_OF)[0]["state"] == "no_data"


def test_engine_survey_wave_prior_is_not_consecutive_calendar_year() -> None:
    # The prior WAVE (2021) is three years before 2024 — NOT a consecutive
    # annual step, so the survey prior must NOT use the consecutive-year rule.
    assert consecutive_periods("2023-01-01", "2024-01-01", "annual") is True
    assert consecutive_periods("2021-01-01", "2024-01-01", "annual") is False
    assert consecutive_periods("2022-01-01", "2024-01-01", "annual") is False


# =================================================================================
# LAYER 2 — ADAPTER (contract-pinned economy-aware facts)
# =================================================================================


def test_adapter_rate_indicator_usa_vs_non_usa(country_profile) -> None:
    adapter = country_profile.CountryProfileAdapter()
    assert adapter.rate_indicator_for("USA") == "policy_rate"
    for economy in PANEL:
        if economy != "USA":
            assert adapter.rate_indicator_for(economy) == "policy_rate_international"


def test_adapter_survey_wave_and_cross_currency_flags(country_profile) -> None:
    adapter = country_profile.CountryProfileAdapter()
    assert adapter.is_survey_wave("account_ownership_pct") is True
    assert adapter.is_survey_wave("digital_payments_made_pct") is True
    assert adapter.is_survey_wave("cpi_inflation") is False
    assert adapter.is_survey_wave("unemployment_rate") is False
    assert adapter.is_cross_currency_level("gdp_real_level") is True
    assert adapter.is_cross_currency_level("gdp_real_growth") is False
    assert adapter.is_cross_currency_level("gdp_real_level_usa") is False


def test_adapter_unavailable_reason_usa_only(country_profile) -> None:
    adapter = country_profile.CountryProfileAdapter()
    for ind in ("policy_rate", "gdp_real_level_usa"):
        reason = adapter.unavailable_reason(ind, "CHN")
        assert isinstance(reason, str) and reason.strip()
        assert "USA" in reason or "United States" in reason or "US" in reason
        # USA itself has no USA-only unavailable reason for these.
        assert not adapter.unavailable_reason(ind, "USA")


def test_adapter_sections_are_economy_aware(country_profile) -> None:
    adapter = country_profile.CountryProfileAdapter()
    usa_ids = _supported_ids(adapter, "USA")
    chn_ids = _supported_ids(adapter, "CHN")
    assert "policy_rate" in usa_ids
    assert "gdp_real_level_usa" in usa_ids
    assert "policy_rate_international" in chn_ids
    # USA-only indicators are NOT supported for a non-USA economy.
    assert "policy_rate" not in chn_ids
    assert "gdp_real_level_usa" not in chn_ids
    for section in adapter.sections_for("USA"):
        assert isinstance(section.id, str) and section.id
        assert isinstance(section.label, str) and section.label
        assert isinstance(section.indicator_ids, tuple)
        assert section.indicator_ids


# =================================================================================
# LAYER 3 — SNAPSHOT BUILDERS (reconcile / survey / stale / failure / USA-only)
# =================================================================================


@pytest.mark.parametrize(
    ("indicator_id", "values", "expected_change", "wrong_change"),
    [
        # percent unit -> pp difference 4.1 - 3.9 = 0.2 (NOT relative % 5.128).
        (
            "unemployment_rate",
            {2023: 3.6, 2024: 3.9, 2025: 4.1},
            0.2,
            100 * (4.1 / 3.9 - 1),
        ),
        # per_100_people -> relative % 100*(130/125 - 1) = 4.0 (NOT pp 5.0).
        (
            "mobile_subscriptions_per100",
            {2023: 120.0, 2024: 125.0, 2025: 130.0},
            4.0,
            5.0,
        ),
    ],
    ids=["percent_pp", "level_pct"],
)
def test_snapshot_reconciles_raw_latest_and_unit_aware_change(
    country_profile, indicator_id, values, expected_change, wrong_change
) -> None:
    rows = _annual("USA", indicator_id, values)
    snapshot = country_profile.build_profile_snapshot(
        rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    assert isinstance(snapshot, list)
    row = _snapshot_row(snapshot, indicator_id)
    latest_year = max(values)
    prior_year = latest_year - 1
    # Raw latest value preserved EXACTLY (no rounding / conversion).
    assert row["latest_period"] == f"{latest_year}-01-01"
    assert row["latest_value"] == values[latest_year]
    assert row["prior_period"] == f"{prior_year}-01-01"
    assert row["prior_value"] == values[prior_year]
    assert row["unit"] == CATALOG_BY_ID[indicator_id].unit
    assert row["frequency"] == CATALOG_BY_ID[indicator_id].frequency
    # Unit-aware comparable change: exact hand value, NOT the wrong-unit value.
    change = _change_number(row)
    assert change is not None, f"no comparable change number in row: {row!r}"
    assert _approx(change, expected_change)
    assert not _approx(change, wrong_change), "change used the wrong unit semantics"
    # The sparkline recent_values never fabricate: every number is a served raw.
    recent = _numbers(row.get("recent_values"))
    assert recent, "a served row carries recent_values for the sparkline"
    served = {v for v in values.values() if v is not None}
    for v in recent:
        assert any(_approx(v, s) for s in served), f"fabricated recent value {v!r}"
    assert any(_approx(v, values[latest_year]) for v in recent)
    # A current series is served (status ok), freshness current.
    assert row["status"] == "ok"
    assert _freshness_state(row) == "current"
    assert row["survey_wave"] is False


def test_snapshot_row_carries_contract_keys_and_correct_section(
    country_profile,
) -> None:
    adapter = country_profile.CountryProfileAdapter()
    rows = _annual("USA", "cpi_inflation", {2023: 2.0, 2024: 2.5, 2025: 3.0})
    snapshot = country_profile.build_profile_snapshot(
        rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    row = _snapshot_row(snapshot, "cpi_inflation")
    pinned = {
        "indicator_id",
        "name",
        "section",
        "unit",
        "frequency",
        "survey_wave",
        "source",
        "source_url",
        "latest_period",
        "latest_value",
        "prior_period",
        "prior_value",
        "change",
        "recent_values",
        "freshness",
        "status",
        "reason",
        "coverage",
    }
    missing = pinned - set(row)
    assert not missing, f"snapshot row missing contract keys: {sorted(missing)}"
    assert isinstance(row["name"], str) and row["name"]
    # section identifies the CORRECT economy-aware section for this indicator
    # (the contract leaves id-vs-label spelling open; the grouping is pinned).
    owning = [
        s for s in adapter.sections_for("USA") if "cpi_inflation" in s.indicator_ids
    ]
    assert len(owning) == 1
    assert row["section"] in (owning[0].id, owning[0].label)
    # source_url is a real provider link carrying the served code, never invented.
    assert isinstance(row["source_url"], str)
    if row["source_url"]:
        assert CATALOG_BY_ID["cpi_inflation"].primary_source.code in row["source_url"]


@pytest.mark.parametrize(
    ("indicator_id", "waves", "expected_prior", "expected_change"),
    [
        ("account_ownership_pct", {2017: 92.0, 2021: 94.0, 2024: 96.0}, 94.0, 2.0),
        ("digital_payments_made_pct", {2017: 60.0, 2021: 70.0, 2024: 78.0}, 70.0, 8.0),
    ],
    ids=["account", "digital_payments"],
)
def test_snapshot_survey_wave_prior_is_prior_wave_not_year(
    country_profile, indicator_id, waves, expected_prior, expected_change
) -> None:
    # NULL non-survey years 2022/2023 sit between the waves: a naive
    # prior-calendar-year lookup would hit a NULL (or fabricate); the prior
    # WAVE is 2021, three years back.
    rows = _annual("USA", indicator_id, waves)
    rows += _annual("USA", indicator_id, {2022: None, 2023: None})
    snapshot = country_profile.build_profile_snapshot(
        rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    row = _snapshot_row(snapshot, indicator_id)
    assert row["survey_wave"] is True
    assert row["latest_period"] == "2024-01-01"
    assert row["latest_value"] == waves[2024]
    assert row["prior_period"] == "2021-01-01"  # prior WAVE, not 2023/2022
    assert row["prior_value"] == expected_prior
    change = _change_number(row)
    assert change is not None
    assert _approx(change, expected_change)  # percent_of_adults -> pp
    # No fabricated value at the NULL non-survey years.
    assert row["latest_period"] not in ("2022-01-01", "2023-01-01")


def test_snapshot_annual_non_survey_prior_is_prior_year(country_profile) -> None:
    rows = _annual("USA", "cpi_inflation", {2023: 2.0, 2024: 2.5, 2025: 3.0})
    snapshot = country_profile.build_profile_snapshot(
        rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    row = _snapshot_row(snapshot, "cpi_inflation")
    assert row["survey_wave"] is False
    assert row["latest_period"] == "2025-01-01"
    assert row["latest_value"] == 3.0
    assert row["prior_period"] == "2024-01-01"  # prior calendar year
    assert row["prior_value"] == 2.5
    change = _change_number(row)
    assert change is not None
    assert _approx(change, 0.5)  # percent_per_year -> pp: 3.0 - 2.5


@pytest.mark.parametrize(
    ("indicator_id", "period", "expected_status", "expected_freshness"),
    [
        ("cpi_inflation", "2025-01-01", "ok", "current"),
        ("cpi_inflation", "2023-01-01", "stale", "lagging"),
        ("policy_rate_international", "2026-11-01", "ok", "current"),
        ("policy_rate_international", "2026-10-01", "stale", "lagging"),
    ],
    ids=["annual_current", "annual_stale", "monthly_current", "monthly_boundary_stale"],
)
def test_snapshot_stale_vs_current_freshness(
    country_profile, indicator_id, period, expected_status, expected_freshness
) -> None:
    rows = [_row(indicator_id, "USA", period, 3.0)]
    snapshot = country_profile.build_profile_snapshot(
        rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    row = _snapshot_row(snapshot, indicator_id)
    assert row["latest_value"] == 3.0
    assert row["status"] == expected_status
    assert _freshness_state(row) == expected_freshness


def test_snapshot_empty_and_all_none_never_fabricate(country_profile) -> None:
    # Empty rows: every supported indicator is named missing/unavailable, no figure.
    empty = country_profile.build_profile_snapshot(
        [],
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    assert isinstance(empty, list)
    for row in empty:
        assert row["status"] in ("missing", "unavailable")
        assert row["latest_value"] is None
        assert isinstance(row.get("reason"), str) and row["reason"].strip()
        assert _numbers(row.get("latest_value")) == []
    # All-NULL rows: explicit no_data, never a fabricated observation.
    null_rows = _annual("USA", "cpi_inflation", {2023: None, 2024: None, 2025: None})
    snapshot = country_profile.build_profile_snapshot(
        null_rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    row = _snapshot_row(snapshot, "cpi_inflation")
    assert row["status"] in ("missing", "unavailable")
    assert row["latest_value"] is None
    assert _freshness_state(row) == "no_data"
    assert isinstance(row.get("reason"), str) and row["reason"].strip()
    # The envelope path also never raises and never fabricates a figure.
    result = country_profile.build_country_profile(
        [],
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    assert isinstance(result, FeatureResult)
    assert result.warnings, "an empty query is named, never silent"
    assert result.text_summary.strip()
    for d in _dicts(result.values):
        if "latest_value" in d:
            assert d["latest_value"] is None


def test_snapshot_usa_only_unavailable_for_non_usa(country_profile) -> None:
    adapter = country_profile.CountryProfileAdapter()
    # CHN rows for a normal indicator; NO policy_rate / gdp_real_level_usa rows.
    rows = _annual("CHN", "cpi_inflation", {2024: 2.0, 2025: 2.5})
    result = country_profile.build_country_profile(
        rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="CHN",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    assert isinstance(result, FeatureResult)
    for ind in ("policy_rate", "gdp_real_level_usa"):
        reason = adapter.unavailable_reason(ind, "CHN")
        assert reason and reason.strip()
        # Surfaced as an unavailable row OR named in warnings/exclusions.
        row_matches = [
            d
            for d in _dicts(result.values)
            if d.get("indicator_id") == ind and "latest_value" in d
        ]
        if row_matches:
            for d in row_matches:
                assert d["status"] == "unavailable"
                assert d["latest_value"] is None
                assert isinstance(d.get("reason"), str) and d["reason"].strip()
        named = _named(result)
        assert ind in named or row_matches, f"{ind} unavailable state not surfaced"
        # Never a fabricated USA-only figure under CHN.
        for d in row_matches:
            assert _numbers(d.get("latest_value")) == []
    # The international rate IS the served convention for CHN.
    assert adapter.rate_indicator_for("CHN") == "policy_rate_international"


# =================================================================================
# LAYER 4 — PEER COMPARISON (identity / no-overlap / mixed units / common date / guard)
# =================================================================================


def _peer_call(module, economy, peer, indicator_id, rows):
    return module.build_peer_comparison(
        rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy=economy,
        peer=peer,
        indicator_id=indicator_id,
        as_of=AS_OF,
    )


@pytest.mark.parametrize(
    "peer", ["USA", "XYZ"], ids=["peer_equals_economy", "unregistered"]
)
def test_peer_identity_rejected(country_profile, peer) -> None:
    rows = _annual("USA", "cpi_inflation", {2022: 2.0, 2023: 3.0})
    rows += _annual("CHN", "cpi_inflation", {2022: 1.0, 2023: 4.0})
    try:
        result = _peer_call(country_profile, "USA", peer, "cpi_inflation", rows)
    except ValueError:
        return  # refused at the boundary
    assert isinstance(result, FeatureResult)
    assert result.values == [] or not _numbers(result.values)
    assert result.warnings
    named = _named(result).lower()
    assert "peer" in named or "registered" in named or "same" in named


def test_peer_no_common_period_empty_with_alternative(country_profile) -> None:
    # Disjoint observed periods -> no common period (engine premise cross-checked).
    rows = _annual("USA", "cpi_inflation", {2022: 2.0, 2023: 3.0})
    rows += _annual("CHN", "cpi_inflation", {2024: 4.0, 2025: 5.0})
    assert assembly.latest_common_period(rows, ["USA", "CHN"]) is None
    result = _peer_call(country_profile, "USA", "CHN", "cpi_inflation", rows)
    assert isinstance(result, FeatureResult)
    assert result.values == [], "no common period -> EMPTY values, never fabricated"
    assert not _numbers(result.values)
    assert result.warnings
    named = _named(result)
    low = named.lower()
    assert "common" in low or "overlap" in low or "no shared" in low
    assert "cpi_inflation" in named
    # A SUPPORTED alternative indicator is offered (a real catalog id, not cpi).
    alternatives = [
        ind for ind in CATALOG_BY_ID if ind != "cpi_inflation" and ind in named
    ]
    assert alternatives, f"no supported alternative indicator named in: {named!r}"


def test_peer_mixed_units_refused(country_profile) -> None:
    # Same indicator, DIFFERENT served units across the two economies.
    rows = _annual("USA", "cpi_inflation", {2022: 2.0, 2023: 3.0})
    rows += [
        _row("cpi_inflation", "CHN", "2022-01-01", 1.0, unit="percent"),
        _row("cpi_inflation", "CHN", "2023-01-01", 4.0, unit="percent"),
    ]
    assert {o["unit"] for o in rows} == {"percent_per_year", "percent"}
    try:
        result = _peer_call(country_profile, "USA", "CHN", "cpi_inflation", rows)
    except ValueError:
        return  # refused at the boundary
    assert isinstance(result, FeatureResult)
    assert result.values == [] or not _numbers(result.values)
    assert result.warnings
    low = _named(result).lower()
    assert "unit" in low
    assert "percent_per_year" in _named(result) or "percent" in low


def test_peer_common_date_not_own_latest(country_profile) -> None:
    # USA own latest 2024 (9.9) differs from the common latest 2023. The
    # comparison MUST use 2023 for BOTH economies (USA 3.0, CHN 4.0).
    rows = _annual("USA", "cpi_inflation", {2022: 2.0, 2023: 3.0, 2024: 9.9})
    rows += _annual("CHN", "cpi_inflation", {2022: 1.0, 2023: 4.0})
    assert assembly.latest_common_period(rows, ["USA", "CHN"]) == "2023-01-01"
    result = _peer_call(country_profile, "USA", "CHN", "cpi_inflation", rows)
    assert isinstance(result, FeatureResult)
    nums = _numbers(result.values)
    assert nums, "a supported common-date comparison is drawn"
    assert any(_approx(v, 3.0) for v in nums), "USA common-date value 3.0 missing"
    assert any(_approx(v, 4.0) for v in nums), "CHN common-date value 4.0 missing"
    # USA's OWN latest (9.9 at 2024) must NEVER be the compared figure.
    assert not any(_approx(v, 9.9) for v in nums), "compared on different dates"
    assert "2023-01-01" in (
        " ".join(result.dates)
        + " "
        + json.dumps(result.parameters)
        + " "
        + result.text_summary
    )


def test_peer_cross_currency_guard_offers_alternative(country_profile) -> None:
    # gdp_real_level is constant LCU (different currencies): level comparison
    # refused -> offer gdp_real_growth or an indexed path.
    rows = _annual("USA", "gdp_real_level", {2022: 19000.0, 2023: 20140.0})
    rows += _annual("CHN", "gdp_real_level", {2022: 95000.0, 2023: 102600.0})
    try:
        result = _peer_call(country_profile, "USA", "CHN", "gdp_real_level", rows)
    except ValueError as exc:
        msg = str(exc.value)
        assert "gdp_real_growth" in msg or "index" in msg.lower()
        return
    assert isinstance(result, FeatureResult)
    assert result.values == [] or not _numbers(result.values)
    assert result.warnings
    named = _named(result)
    assert "gdp_real_growth" in named or "index" in named.lower()
    # No cross-country SIZE ratio fabricated from the raw LCU levels.
    nums = _numbers(result.values)
    assert not any(_approx(v, 102600.0 / 19000.0 * 100) for v in nums)


# =================================================================================
# LAYER 5 — PROFILE ENVELOPE / ATOMICITY / ALL ECONOMIES / COVERAGE
# =================================================================================


def _usa_profile_rows() -> list:
    rows = _annual("USA", "cpi_inflation", {2023: 2.0, 2024: 2.5, 2025: 3.0})
    rows += _annual("USA", "unemployment_rate", {2023: 3.6, 2024: 3.9, 2025: 4.1})
    rows += _annual("USA", "gdp_real_growth", {2023: 2.0, 2024: 2.5, 2025: 2.8})
    return rows


def _chn_profile_rows() -> list:
    rows = _annual("CHN", "cpi_inflation", {2023: 1.0, 2024: 1.5, 2025: 2.0})
    rows += _annual("CHN", "unemployment_rate", {2023: 5.0, 2024: 5.2, 2025: 5.1})
    rows += _annual("CHN", "gdp_real_growth", {2023: 5.0, 2024: 5.2, 2025: 5.5})
    return rows


def test_profile_back_navigation_atomic_byte_identical(country_profile) -> None:
    usa_rows = _usa_profile_rows()
    chn_rows = _chn_profile_rows()
    first = country_profile.build_country_profile(
        usa_rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    country_profile.build_country_profile(
        chn_rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="CHN",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    again = country_profile.build_country_profile(
        usa_rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    # Byte-for-byte identical USA snapshot: no CHN value leaks under USA.
    assert json.dumps(again.values, sort_keys=True) == json.dumps(
        first.values, sort_keys=True
    )
    assert again.parameters == first.parameters
    assert again == first  # frozen FeatureResult equality (all fields)
    assert again.text_summary == first.text_summary
    # The USA snapshot carries USA figures, never the CHN ones.
    usa_nums = _numbers(first.values)
    assert any(_approx(v, 4.1) for v in usa_nums)  # USA unemployment 2025
    assert not any(_approx(v, 5.1) for v in usa_nums)  # CHN unemployment 2025


def test_profile_envelope_parameters_and_counts(country_profile) -> None:
    rows = _usa_profile_rows() + _chn_profile_rows()
    result = country_profile.build_country_profile(
        rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        as_of=AS_OF,
        data_version=DATA_VERSION,
        peer="CHN",
        compare_indicator="cpi_inflation",
    )
    assert isinstance(result, FeatureResult)
    params = result.parameters
    for key in (
        "economy",
        "as_of",
        "data_version",
        "entity_kind",
        "peer",
        "compare_indicator",
        "sections",
        "n_served",
        "n_unavailable",
    ):
        assert key in params, f"parameters missing contract key {key!r}"
    assert params["economy"] == "USA"
    assert params["peer"] == "CHN"
    assert params["compare_indicator"] == "cpi_inflation"
    assert params["entity_kind"] == "country"
    assert params["data_version"] == DATA_VERSION
    assert str(params["as_of"]) in (AS_OF.isoformat(), str(AS_OF))
    # n_served / n_unavailable reconcile with the snapshot row statuses.
    snapshot = [
        d
        for d in _dicts(result.values)
        if "indicator_id" in d and "latest_value" in d and "status" in d
    ]
    served = sum(1 for d in snapshot if d["status"] in ("ok", "stale"))
    unavailable = sum(1 for d in snapshot if d["status"] in ("missing", "unavailable"))
    assert params["n_served"] == served
    assert params["n_unavailable"] == unavailable
    assert result.text_summary.strip()
    assert "USA" in result.text_summary
    assert result.units


@pytest.mark.parametrize("economy", PANEL)
def test_profile_all_economies_served_or_named_missing(
    country_profile, economy
) -> None:
    adapter = country_profile.CountryProfileAdapter()
    supported = _supported_ids(adapter, economy)
    assert supported
    # INCOMPLETE panel: serve only the available indicators at even positions,
    # leaving the rest missing (nothing fabricated for the unserved ones).
    available = [i for i in supported if not adapter.unavailable_reason(i, economy)]
    served_ids = available[::2]
    rows: list = []
    for ind in served_ids:
        freq = CATALOG_BY_ID[ind].frequency
        period = {
            "annual": "2025-01-01",
            "quarterly": "2025-01-01",
            "monthly": "2025-12-01",
        }[freq]
        rows.append(_row(ind, economy, period, 3.0))
    snapshot = country_profile.build_profile_snapshot(
        rows,
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy=economy,
        as_of=AS_OF,
        data_version=DATA_VERSION,
    )
    by_id = {r["indicator_id"]: r for r in snapshot if "indicator_id" in r}
    for ind in supported:
        assert ind in by_id, f"{economy}: supported {ind} has no snapshot row"
        row = by_id[ind]
        if ind in served_ids:
            assert row["status"] in ("ok", "stale")
            assert row["latest_value"] == 3.0
        else:
            assert row["status"] in ("missing", "unavailable")
            assert row["latest_value"] is None
            assert isinstance(row.get("reason"), str) and row["reason"].strip()
    # At least one supported indicator is missing (the panel is incomplete).
    assert any(by_id[i]["status"] in ("missing", "unavailable") for i in supported), (
        "the fixture must leave an incomplete panel"
    )
    # Nothing fabricated: every numeric latest_value is a served raw (3.0).
    for row in snapshot:
        lv = row.get("latest_value")
        assert lv is None or _approx(lv, 3.0)


def test_profile_incomplete_panel_sparse_survey_named(country_profile) -> None:
    # Only cpi served for every economy; the sparse survey indicators are NOT
    # served -> each must be named missing/unavailable, never fabricated.
    for economy in PANEL:
        rows = _annual(economy, "cpi_inflation", {2024: 2.0, 2025: 2.5})
        result = country_profile.build_country_profile(
            rows,
            INDICATOR_BY_ID,
            CATALOG_BY_ID,
            economy=economy,
            as_of=AS_OF,
            data_version=DATA_VERSION,
        )
        assert isinstance(result, FeatureResult)
        snapshot = [
            d
            for d in _dicts(result.values)
            if "indicator_id" in d and "latest_value" in d and "status" in d
        ]
        by_id = {d["indicator_id"]: d for d in snapshot}
        for ind in ("account_ownership_pct", "digital_payments_made_pct", "neet_rate"):
            if ind in by_id:
                assert by_id[ind]["status"] in ("missing", "unavailable")
                assert by_id[ind]["latest_value"] is None
                assert isinstance(by_id[ind].get("reason"), str)
                assert by_id[ind]["reason"].strip()
        # No fabricated figure anywhere for the unserved survey indicators.
        for d in snapshot:
            if d["indicator_id"] != "cpi_inflation":
                assert d["latest_value"] is None


def test_profile_coverage_counts_match_hand(country_profile) -> None:
    rows = _annual("USA", "cpi_inflation", {2022: 2.0, 2023: 3.0, 2024: None})
    rows += _annual("CHN", "cpi_inflation", {2022: 1.0, 2023: None})
    coverage = country_profile.build_profile_coverage(
        {"cpi_inflation": rows}, ["USA", "CHN"]
    )
    assert isinstance(coverage, list)
    # Hand tuples (observed, missing, source_no_data, no_record, total_periods).
    expected = sorted([(2, 1, 1, 0, 3), (1, 2, 1, 1, 3)])
    found = []
    for d in coverage:
        assert {"observed", "missing", "source_no_data", "no_record"} <= set(d)
        assert d["missing"] == d["source_no_data"] + d["no_record"]
        found.append(
            (
                d["observed"],
                d["missing"],
                d["source_no_data"],
                d["no_record"],
                d.get("total_periods", d["observed"] + d["missing"]),
            )
        )
    assert sorted(found) == expected


def test_builders_never_mutate_the_served_rows(country_profile) -> None:
    fixtures = [
        (
            country_profile.build_profile_snapshot,
            _usa_profile_rows(),
            {"economy": "USA", "as_of": AS_OF, "data_version": DATA_VERSION},
        ),
        (
            country_profile.build_country_profile,
            _usa_profile_rows() + _chn_profile_rows(),
            {
                "economy": "USA",
                "as_of": AS_OF,
                "data_version": DATA_VERSION,
                "peer": "CHN",
                "compare_indicator": "cpi_inflation",
            },
        ),
    ]
    for builder, rows, kwargs in fixtures:
        before = copy.deepcopy(rows)
        builder(rows, INDICATOR_BY_ID, CATALOG_BY_ID, **kwargs)
        assert rows == before


# =================================================================================
# LAYER 6 — REGISTRY / SECOND ENTITY KIND / PURITY
# =================================================================================


def _peer_bloc_resolver(selection) -> dict:
    """TEST-ONLY resolver: a group of REAL economies (no fake ISO3)."""
    return {
        "economies": ["USA", "CHN"],
        "label": "TEST peer bloc (fictional grouping of real economies)",
    }


def _second_kind(module):
    return module.ProfileEntityKind(
        id="peer_bloc",
        label="TEST Peer Bloc (fictional)",
        order=1,
        capabilities=frozenset({"dated_snapshot", "peer_comparison"}),
        resolver=_peer_bloc_resolver,
        widget_namespace="country-profile-peer_bloc",
    )


def test_known_profile_capabilities_closed_vocabulary(country_profile) -> None:
    assert country_profile.KNOWN_PROFILE_CAPABILITIES == frozenset(
        {
            "dated_snapshot",
            "section_trends",
            "coverage_panel",
            "definitions",
            "evidence_link",
            "peer_comparison",
            "coverage_explanation",
        }
    )


def test_default_registry_exactly_country_kind(country_profile) -> None:
    registry = country_profile.build_default_profile_registry()
    assert registry.ids() == ("country",)
    assert len(registry) == 1
    kind = registry.get("country")
    assert kind.id == "country"
    assert kind.widget_namespace == "country-profile-country"
    assert kind.capabilities <= country_profile.KNOWN_PROFILE_CAPABILITIES
    assert callable(kind.resolver)
    assert registry.has("country")
    assert not registry.has("peer_bloc")
    # The real resolver maps a REAL COUNTRIES iso3 -> economies/label.
    resolved = kind.resolver("USA")
    assert isinstance(resolved, dict)
    assert "USA" in json.dumps(resolved)


def test_second_entity_kind_registers_by_register_alone(country_profile) -> None:
    registry = country_profile.build_default_profile_registry()
    descriptor = _second_kind(country_profile)
    returned = registry.register(descriptor)  # ONE call, no catalog/scope edit
    assert returned is descriptor
    assert len(registry) == 2
    assert registry.has("peer_bloc")
    assert registry.get("peer_bloc") is descriptor
    assert registry.ids() == ("country", "peer_bloc")
    # No fake ISO3: the second kind groups REAL economies only.
    resolved = descriptor.resolver("peer_bloc")
    panel = set(PANEL)
    for eco in resolved["economies"]:
        assert eco in panel


def test_second_kind_coexists_country_byte_unchanged(country_profile) -> None:
    registry = country_profile.build_default_profile_registry()
    country_before = dataclasses.asdict(registry.get("country"))
    resolved_before = registry.get("country").resolver("USA")
    registry.register(_second_kind(country_profile))
    country_after = dataclasses.asdict(registry.get("country"))
    assert country_before == country_after  # real kind byte-unchanged
    assert registry.get("country").resolver("USA") == resolved_before
    assert json.dumps(
        registry.get("country").resolver("USA"), sort_keys=True
    ) == json.dumps(resolved_before, sort_keys=True)
    # ordered() sorts by declared order; both kinds coexist.
    ordered_ids = [k.id for k in registry.ordered()]
    assert set(ordered_ids) == {"country", "peer_bloc"}
    assert len(registry) == 2


@pytest.mark.parametrize(
    ("bad_id", "match"),
    [("", "id"), (123, "id")],
    ids=["empty", "non_string"],
)
def test_second_kind_bad_id_rejected(country_profile, bad_id, match) -> None:
    registry = country_profile.build_default_profile_registry()
    descriptor = dataclasses.replace(_second_kind(country_profile), id=bad_id)
    with pytest.raises(ValueError, match=match):
        registry.register(descriptor)
    assert len(registry) == 1


def test_second_kind_duplicate_id_rejected(country_profile) -> None:
    registry = country_profile.build_default_profile_registry()
    descriptor = _second_kind(country_profile)
    registry.register(descriptor)
    with pytest.raises(ValueError, match="(?i)duplicate"):
        registry.register(dataclasses.replace(descriptor, order=9))
    assert len(registry) == 2
    # Re-registering the REAL country id is also a duplicate.
    with pytest.raises(ValueError, match="(?i)duplicate"):
        registry.register(country_profile.COUNTRY_PROFILE_KIND)
    assert len(registry) == 2


def test_second_kind_unsupported_capability_rejected(country_profile) -> None:
    registry = country_profile.ProfileEntityKindRegistry()
    descriptor = dataclasses.replace(
        _second_kind(country_profile),
        capabilities=frozenset({"dated_snapshot", "forecast"}),
    )
    with pytest.raises(ValueError, match="forecast"):
        registry.register(descriptor)
    assert len(registry) == 0


# --- purity: source-level pin + FRESH-subprocess probe (the U16.5 pattern) -------

_PURITY_PROBE = """
import sys
import macropulse.features.country_profile
assert "macropulse.features.country_profile" in sys.modules
bad = sorted(m for m in sys.modules if m.split(".")[0] in {"streamlit", "plotly"})
assert not bad, f"impure import: {bad}"
print("PURE")
"""


def test_country_profile_module_imports_no_streamlit_or_plotly(country_profile) -> None:
    # Source-level pin: the module itself never imports the component / DB layer.
    src = inspect.getsource(country_profile)
    assert "import streamlit" not in src
    assert "import plotly" not in src
    assert "from macropulse.db" not in src
    assert "import sqlalchemy" not in src
    assert "create_engine(" not in src
    # ... and a FRESH subprocess: the import chain stays component-free.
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
