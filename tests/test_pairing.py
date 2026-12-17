"""U07 paired-sample tests: pure engine, calendar exactness, export parity.

All inputs are ISOLATED SYNTHETIC fixtures (evidence_label="synthetic",
never presented as observed). The real-data acceptance constants
(evidence/U07/real-data-pins.txt, queried by main via the full-pagination
API) are hardcoded here as OFFLINE expectations - no live API calls; the
fixtures carry the pinned values at the pinned periods with plausible
synthetic fillers elsewhere, mirroring the U06 test discipline.

Layers covered:
- the closed vocabularies/registries: exact constants, label roundtrips
  (unknown raises), the preset registry verbatim, dataclass field
  names/order, frozen instances, exact public signatures;
- build_pair_sample guards: invalid mode/transform/lag/aggregation/
  date_range, unknown indicators, the incompatible-frequency guard;
- the auditable core: transform BEFORE pairing on exact calendar keys
  (February removed -> March at lag 1 LOSES its pair, x_no_record), k=0
  same-period pairing, max-vintage duplicate resolution (one pair,
  deterministic), both legs required, missing never zero-filled, the
  closed exclusion vocabulary (all seven reasons reachable);
- aggregate_annual_mean: mean of OBSERVED members only, missing months
  neither counted nor filled, contributor count disclosed, vintage/
  evidence/quality rules, no_observed_members, output shape/sort;
- cross_section: latest common observed Y period, lag forced to 0,
  no_common_period, named missing legs;
- the real-data pins: Phillips USA 34 pairs + hand pair @2024, Okun USA
  34 pairs + pp_change hand pair @2025, policy USA incompatible guard +
  annual_mean 65 pairs + aggregated hand values @2024/@1960, financial
  inclusion cross-section @2024 with all ten per-country pairs;
- pair_export_csv: EXACT header, one row per point (visible count ==
  exported rows), full-precision repr, \\r\\n, QUOTE_MINIMAL, None ->
  empty cells, no exclusion rows; pair_matrix_rows / exclusion_rows;
- purity: no input mutation, no streamlit/plotly import, reproducibility.
"""

from __future__ import annotations

import copy
import csv
import inspect
import io
from dataclasses import FrozenInstanceError, fields

import pytest

import macropulse.views.pairing as pairing_mod
from macropulse.analysis.vintage import VintageConflictError
from macropulse.catalog import CATALOG
from macropulse.views.assembly import MISSING
from macropulse.views.pairing import (
    AGGREGATION_ANNUAL_MEAN,
    EXCLUSION_REASONS,
    PAIR_PRESETS,
    PAIR_TRANSFORM_LABELS,
    PAIR_TRANSFORMS,
    SAMPLE_MODE_LABELS,
    SAMPLE_MODES,
    VINTAGE_POLICY,
    PairedPoint,
    PairExclusion,
    PairSample,
    aggregate_annual_mean,
    build_pair_sample,
    exclusion_rows,
    frequencies_compatible,
    indicator_frequency,
    indicator_unit,
    pair_export_csv,
    pair_matrix_rows,
    pair_transform_for_label,
    preset_for_key,
    sample_mode_for_label,
)

# Registration order (alphabetical), mirroring the served /countries panel.
PANEL = ["BRA", "CHN", "DEU", "GBR", "IND", "JPN", "KOR", "MEX", "USA", "ZAF"]

# --- real-data acceptance constants (evidence/U07/real-data-pins.txt, verbatim) -

PHILLIPS_PAIR_COUNT = 34
PHILLIPS_HAND_X = 4.022
PHILLIPS_HAND_Y = 2.94952520485207
PHILLIPS_HAND_VINTAGE = "2026-09-10"
PHILLIPS_MATCHED = (
    "1991-01-01",
    "1992-01-01",
    "1993-01-01",
    "1994-01-01",
    "1995-01-01",
    "1996-01-01",
    "1997-01-01",
    "1998-01-01",
    "1999-01-01",
    "2000-01-01",
    "2001-01-01",
    "2002-01-01",
    "2003-01-01",
    "2004-01-01",
    "2005-01-01",
    "2006-01-01",
    "2007-01-01",
    "2008-01-01",
    "2009-01-01",
    "2010-01-01",
    "2011-01-01",
    "2012-01-01",
    "2013-01-01",
    "2014-01-01",
    "2015-01-01",
    "2016-01-01",
    "2017-01-01",
    "2018-01-01",
    "2019-01-01",
    "2020-01-01",
    "2021-01-01",
    "2022-01-01",
    "2023-01-01",
    "2024-01-01",
)

OKUN_PAIR_COUNT = 34
OKUN_HAND_X = 2.16138195623856
OKUN_HAND_Y_PP = 0.17600000000000016
OKUN_HAND_X_VINTAGE = "2026-09-01"
OKUN_MATCHED = (
    "1992-01-01",
    "1993-01-01",
    "1994-01-01",
    "1995-01-01",
    "1996-01-01",
    "1997-01-01",
    "1998-01-01",
    "1999-01-01",
    "2000-01-01",
    "2001-01-01",
    "2002-01-01",
    "2003-01-01",
    "2004-01-01",
    "2005-01-01",
    "2006-01-01",
    "2007-01-01",
    "2008-01-01",
    "2009-01-01",
    "2010-01-01",
    "2011-01-01",
    "2012-01-01",
    "2013-01-01",
    "2014-01-01",
    "2015-01-01",
    "2016-01-01",
    "2017-01-01",
    "2018-01-01",
    "2019-01-01",
    "2020-01-01",
    "2021-01-01",
    "2022-01-01",
    "2023-01-01",
    "2024-01-01",
    "2025-01-01",
)

POLICY_AGG_PAIR_COUNT = 65
POLICY_HAND_X_2024 = 5.1433333333333335
POLICY_HAND_X_1960 = 3.2158333333333338
POLICY_HAND_Y_1960 = 1.45797598627791
POLICY_HAND_X_VINTAGE = "2026-09-01"
POLICY_MATCHED = (
    "1960-01-01",
    "1961-01-01",
    "1962-01-01",
    "1963-01-01",
    "1964-01-01",
    "1965-01-01",
    "1966-01-01",
    "1967-01-01",
    "1968-01-01",
    "1969-01-01",
    "1970-01-01",
    "1971-01-01",
    "1972-01-01",
    "1973-01-01",
    "1974-01-01",
    "1975-01-01",
    "1976-01-01",
    "1977-01-01",
    "1978-01-01",
    "1979-01-01",
    "1980-01-01",
    "1981-01-01",
    "1982-01-01",
    "1983-01-01",
    "1984-01-01",
    "1985-01-01",
    "1986-01-01",
    "1987-01-01",
    "1988-01-01",
    "1989-01-01",
    "1990-01-01",
    "1991-01-01",
    "1992-01-01",
    "1993-01-01",
    "1994-01-01",
    "1995-01-01",
    "1996-01-01",
    "1997-01-01",
    "1998-01-01",
    "1999-01-01",
    "2000-01-01",
    "2001-01-01",
    "2002-01-01",
    "2003-01-01",
    "2004-01-01",
    "2005-01-01",
    "2006-01-01",
    "2007-01-01",
    "2008-01-01",
    "2009-01-01",
    "2010-01-01",
    "2011-01-01",
    "2012-01-01",
    "2013-01-01",
    "2014-01-01",
    "2015-01-01",
    "2016-01-01",
    "2017-01-01",
    "2018-01-01",
    "2019-01-01",
    "2020-01-01",
    "2021-01-01",
    "2022-01-01",
    "2023-01-01",
    "2024-01-01",
)

# Financial inclusion: the latest common period and every per-country pair.
FI_COMMON_PERIOD = "2024-01-01"
FI_PAIR_COUNT = 10
FI_PAIRS = {
    "BRA": (84.46347227, 86.3811782311541),
    "CHN": (92.0, 89.3830319754266),
    "DEU": (93.49999579, 98.2983235670699),
    "GBR": (95.4720993, 99.2843092777584),
    "IND": (64.9434967, 89.0248224502547),
    "JPN": (85.54153081, 98.5235592091779),
    "KOR": (97.89563777, 96.8949448884961),
    "MEX": (83.12233799, 53.0320833316729),
    "USA": (94.69380188, 97.0230983290589),
    "ZAF": (78.35759735, 81.1259662052011),
}

CSV_HEADER = (
    "country_iso3,x_period,y_period,x_value,y_value,x_unit,y_unit,x_vintage,"
    "y_vintage,x_evidence_label,y_evidence_label,x_quality_grade,y_quality_grade,"
    "x_transform,y_transform,lag_steps,frequency,mode,aggregation,x_aggregation_n,"
    "y_aggregation_n"
)


# --- synthetic fixture helpers (every row evidence_label="synthetic") -----------


def obs(**overrides: object) -> dict:
    """One synthetic observation shaped like the service's ObservationOut."""
    base: dict[str, object] = {
        "indicator_id": "unemployment_rate",
        "country_iso3": "USA",
        "period": "2020-01-01",
        "value": 5.0,
        "unit": "percent",
        "vintage": "2026-09-10",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
        "source": {
            "system": "world_bank",
            "code": "SYNTHETIC",
            "role": "primary",
        },
    }
    base.update(overrides)
    return base


def filler_value(year: int) -> float:
    """Independently calculated default synthetic filler (never a pin)."""
    return 1.0 + (year - 1960) * 0.1


def annual_rows(
    indicator_id: str,
    country: str,
    years: range,
    *,
    unit: str,
    values: dict[int, float] | None = None,
    vintage: str = "2026-09-10",
) -> list[dict]:
    """One observed row per year; ``values`` overrides the filler per year."""
    return [
        obs(
            indicator_id=indicator_id,
            country_iso3=country,
            period=f"{year}-01-01",
            value=(values or {}).get(year, filler_value(year)),
            unit=unit,
            vintage=vintage,
        )
        for year in years
    ]


def monthly_rows(
    periods: dict[str, float | None],
    *,
    country: str = "USA",
    indicator_id: str = "policy_rate",
    unit: str = "percent_per_annum",
    vintage: str = "2026-09-01",
) -> list[dict]:
    """Rows for EXACTLY the given periods (an absent key = NO record)."""
    return [
        obs(
            indicator_id=indicator_id,
            country_iso3=country,
            period=period,
            value=value,
            unit=unit,
            vintage=vintage,
            missing_reason=None if value is not None else "wb_missing_value",
        )
        for period, value in periods.items()
    ]


def build(x: list[dict], y: list[dict], **overrides: object) -> PairSample:
    """build_pair_sample with annual USA level/level k=0 defaults."""
    kwargs: dict[str, object] = {
        "x_indicator": "unemployment_rate",
        "y_indicator": "cpi_inflation",
        "mode": "time_series",
        "lag_steps": 0,
        "x_transform": "level",
        "y_transform": "level",
    }
    kwargs.update(overrides)
    return build_pair_sample(x, y, **kwargs)


def calendar_rows() -> tuple[list[dict], list[dict]]:
    """MONTHLY fixture with February REMOVED (no row at all in either leg).

    Jan/Mar/Apr/May 2024 observed; a row-index shift would wrongly pair
    March with January - the exact calendar key must break the pair.
    """
    x = monthly_rows(
        {"2024-01-01": 1.0, "2024-03-01": 3.0, "2024-04-01": 4.0, "2024-05-01": 5.0}
    )
    y = monthly_rows(
        {"2024-01-01": 10.0, "2024-03-01": 30.0, "2024-04-01": 40.0, "2024-05-01": 50.0}
    )
    return x, y


def phillips_rows() -> tuple[list[dict], list[dict]]:
    """USA annual shape behind the Phillips pin: unemployment 1991-2024,
    CPI 1960-2024; the pinned 2024 values, synthetic fillers elsewhere."""
    x = annual_rows(
        "unemployment_rate",
        "USA",
        range(1991, 2025),
        unit="percent",
        values={2024: PHILLIPS_HAND_X},
    )
    y = annual_rows(
        "cpi_inflation",
        "USA",
        range(1960, 2025),
        unit="percent_per_year",
        values={2024: PHILLIPS_HAND_Y},
    )
    return x, y


def okun_rows() -> tuple[list[dict], list[dict]]:
    """USA annual shape behind the Okun pin: GDP growth 1961-2025,
    unemployment 1991-2025 (2024 = 4.022, 2025 = 4.198 so the pp_change
    at 2025 is exactly the pinned 0.17600000000000016)."""
    x = annual_rows(
        "gdp_real_growth",
        "USA",
        range(1961, 2026),
        unit="percent_per_year",
        values={2025: OKUN_HAND_X},
        vintage=OKUN_HAND_X_VINTAGE,
    )
    y = annual_rows(
        "unemployment_rate",
        "USA",
        range(1991, 2026),
        unit="percent",
        values={2024: 4.022, 2025: 4.198},
        vintage=OKUN_HAND_X_VINTAGE,
    )
    return x, y


def policy_rows() -> tuple[list[dict], list[dict]]:
    """USA monthly policy 1960-2024 vs annual CPI 1960-2024.

    The pinned years are constant-rate synthetic years whose 12-month
    mean reproduces the pinned aggregate EXACTLY (IEEE754 checked:
    sum([v]*12)/12 == v for both pinned values); other years are 4.0.
    """
    months: dict[str, float | None] = {}
    for year in range(1960, 2025):
        if year == 2024:
            value = POLICY_HAND_X_2024
        elif year == 1960:
            value = POLICY_HAND_X_1960
        else:
            value = 4.0
        for month in range(1, 13):
            months[f"{year}-{month:02d}-01"] = value
    x = monthly_rows(months)
    y = annual_rows(
        "cpi_inflation",
        "USA",
        range(1960, 2025),
        unit="percent_per_year",
        values={1960: POLICY_HAND_Y_1960, 2024: PHILLIPS_HAND_Y},
    )
    return x, y


def inclusion_rows(
    x_values: dict[str, dict[int, float | None]],
    y_values: dict[str, dict[int, float | None]],
) -> tuple[list[dict], list[dict]]:
    """Internet (X) / account (Y) rows for the given country-year values."""
    internet = [
        obs(
            indicator_id="internet_users_pct",
            country_iso3=c,
            period=f"{year}-01-01",
            value=value,
            unit="percent",
            missing_reason=None if value is not None else "wb_missing_value",
        )
        for c, years in x_values.items()
        for year, value in years.items()
    ]
    account = [
        obs(
            indicator_id="account_ownership_pct",
            country_iso3=c,
            period=f"{year}-01-01",
            value=value,
            unit="percent_of_adults",
            missing_reason=None if value is not None else "wb_missing_value",
        )
        for c, years in y_values.items()
        for year, value in years.items()
    ]
    return internet, account


def fi_pin_rows() -> tuple[list[dict], list[dict]]:
    """The financial-inclusion pin shape: ten economies, two common
    periods (2021 filler, 2024 pinned) - the latest common period wins."""
    x = {c: {2021: xv - 5.0, 2024: xv} for c, (xv, _yv) in FI_PAIRS.items()}
    y = {c: {2021: yv - 3.0, 2024: yv} for c, (_xv, yv) in FI_PAIRS.items()}
    return inclusion_rows(x, y)


def varied_year_rows() -> list[dict]:
    """2020 monthly: 10 observed (1.0, 3.0, 5.0 x8 -> mean 4.4), two NULLs.

    The NULL rows carry the HIGHEST vintage (2026-12-01) - they must not
    set the aggregate vintage (contributors only).
    """
    rows = [
        obs(
            indicator_id="policy_rate",
            period="2020-01-01",
            value=1.0,
            unit="percent_per_annum",
            vintage="2026-01-01",
        ),
        obs(
            indicator_id="policy_rate",
            period="2020-02-01",
            value=None,
            missing_reason="wb_missing_value",
            unit="percent_per_annum",
            vintage="2026-12-01",
        ),
        obs(
            indicator_id="policy_rate",
            period="2020-03-01",
            value=3.0,
            unit="percent_per_annum",
            vintage="2026-03-01",
        ),
        obs(
            indicator_id="policy_rate",
            period="2020-04-01",
            value=None,
            missing_reason="wb_missing_value",
            unit="percent_per_annum",
            vintage="2026-12-01",
        ),
    ]
    rows += [
        obs(
            indicator_id="policy_rate",
            period=f"2020-{month:02d}-01",
            value=5.0,
            unit="percent_per_annum",
            vintage="2026-02-01",
        )
        for month in range(5, 13)
    ]
    return rows


def parse_csv(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


# --- closed vocabularies and registries ------------------------------------------


def test_constants_exact() -> None:
    assert PAIR_TRANSFORMS == ("level", "yoy", "pp_change")
    assert PAIR_TRANSFORM_LABELS == {
        "level": "Level (raw)",
        "yoy": "Year-over-year % change",
        "pp_change": "Percentage-point change (1 step)",
    }
    assert list(PAIR_TRANSFORM_LABELS) == ["level", "yoy", "pp_change"]
    assert SAMPLE_MODES == ("time_series", "cross_section")
    assert SAMPLE_MODE_LABELS == {
        "time_series": "Within-country time series",
        "cross_section": "Cross-sectional (one period)",
    }
    assert list(SAMPLE_MODE_LABELS) == ["time_series", "cross_section"]
    assert VINTAGE_POLICY == "latest"
    assert EXCLUSION_REASONS == (
        "x_no_record",
        "x_missing",
        "y_no_record",
        "y_missing",
        "transform_missing",
        "out_of_range",
        "no_common_period",
    )
    assert AGGREGATION_ANNUAL_MEAN == "annual_mean"
    assert set(PAIR_TRANSFORM_LABELS) == set(PAIR_TRANSFORMS)
    assert set(SAMPLE_MODE_LABELS) == set(SAMPLE_MODES)


def test_label_roundtrips() -> None:
    for key, label in PAIR_TRANSFORM_LABELS.items():
        assert pair_transform_for_label(label) == key
    for key, label in SAMPLE_MODE_LABELS.items():
        assert sample_mode_for_label(label) == key


@pytest.mark.parametrize("bad", ["Level", "level", "yoy %", "", "Indexed (base = 100)"])
def test_pair_transform_for_label_unknown_raises(bad) -> None:
    with pytest.raises(ValueError, match="unknown pair-transform label"):
        pair_transform_for_label(bad)


@pytest.mark.parametrize("bad", ["Time series", "time_series", "", "Cross-sectional"])
def test_sample_mode_for_label_unknown_raises(bad) -> None:
    with pytest.raises(ValueError, match="unknown sample-mode label"):
        sample_mode_for_label(bad)


def test_catalog_metadata_lookups() -> None:
    for ind in CATALOG:
        assert indicator_frequency(ind.indicator_id) == ind.frequency
        assert indicator_unit(ind.indicator_id) == ind.unit
    assert indicator_frequency("policy_rate") == "monthly"
    assert indicator_frequency("cpi_inflation") == "annual"
    assert indicator_unit("unemployment_rate") == "percent"
    assert indicator_unit("account_ownership_pct") == "percent_of_adults"


@pytest.mark.parametrize("fn", [indicator_frequency, indicator_unit])
def test_catalog_lookup_unknown_raises(fn) -> None:
    for unknown in ("mystery_code", "", "gdp_real_growth_extra"):
        with pytest.raises(ValueError, match="unknown indicator"):
            fn(unknown)


def test_frequencies_compatible_equal_only() -> None:
    for freq in ("monthly", "quarterly", "annual"):
        assert frequencies_compatible(freq, freq) is True
    assert frequencies_compatible("monthly", "annual") is False
    assert frequencies_compatible("annual", "monthly") is False
    assert frequencies_compatible("monthly", "quarterly") is False
    assert frequencies_compatible("quarterly", "annual") is False


def test_dataclass_field_names_and_order_exact() -> None:
    assert [f.name for f in fields(PairedPoint)] == [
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
    ]
    assert [f.name for f in fields(PairExclusion)] == [
        "country_iso3",
        "y_period",
        "x_period",
        "leg",
        "reason",
        "detail",
    ]
    assert [f.name for f in fields(PairSample)] == [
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
    ]


def test_dataclasses_frozen() -> None:
    x, y = phillips_rows()
    sample = build(x, y)
    with pytest.raises(FrozenInstanceError):
        sample.points[0].x_value = 0.0
    with pytest.raises(FrozenInstanceError):
        sample.exclusions[0].reason = "x_missing"
    with pytest.raises(FrozenInstanceError):
        sample.mode = "cross_section"


def test_public_signatures_exact() -> None:
    sig = inspect.signature(build_pair_sample)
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
    for name in ("x_obs", "y_obs"):
        assert sig.parameters[name].kind == inspect.Parameter.POSITIONAL_OR_KEYWORD
    for name in list(sig.parameters)[2:]:
        assert sig.parameters[name].kind == inspect.Parameter.KEYWORD_ONLY
    assert sig.parameters["date_range"].default is None
    assert sig.parameters["aggregation"].default is None
    assert sig.parameters["country_order"].default is None
    assert list(inspect.signature(aggregate_annual_mean).parameters) == ["observations"]
    assert list(inspect.signature(indicator_frequency).parameters) == ["indicator_id"]
    assert list(inspect.signature(indicator_unit).parameters) == ["indicator_id"]
    assert list(inspect.signature(frequencies_compatible).parameters) == [
        "x_freq",
        "y_freq",
    ]
    assert list(inspect.signature(pair_export_csv).parameters) == ["sample"]
    assert list(inspect.signature(pair_matrix_rows).parameters) == ["sample"]
    assert list(inspect.signature(exclusion_rows).parameters) == ["sample"]
    assert list(inspect.signature(preset_for_key).parameters) == ["key"]
    assert list(inspect.signature(pair_transform_for_label).parameters) == ["label"]
    assert list(inspect.signature(sample_mode_for_label).parameters) == ["label"]


# --- validation guards ------------------------------------------------------------


@pytest.mark.parametrize("lag", [-1, -100, 0.5, 1.0, 2.0, "1", None, True, False])
def test_invalid_lag_raises(lag) -> None:
    x, y = phillips_rows()
    with pytest.raises(ValueError, match="lag_steps"):
        build(x, y, lag_steps=lag)


@pytest.mark.parametrize("mode", ["panel", "", None, "Time_series"])
def test_invalid_mode_raises(mode) -> None:
    x, y = phillips_rows()
    with pytest.raises(ValueError, match="unknown sample mode"):
        build(x, y, mode=mode)


@pytest.mark.parametrize("transform", ["mom", "pct_change", "", None, "Level"])
def test_invalid_transform_raises(transform) -> None:
    x, y = phillips_rows()
    with pytest.raises(ValueError, match="unknown pair transform"):
        build(x, y, x_transform=transform)
    with pytest.raises(ValueError, match="unknown pair transform"):
        build(x, y, y_transform=transform)


@pytest.mark.parametrize("aggregation", ["monthly_mean", "fill", "", "latest"])
def test_invalid_aggregation_raises(aggregation) -> None:
    x, y = phillips_rows()
    with pytest.raises(ValueError, match="unknown aggregation"):
        build(x, y, aggregation=aggregation)


def test_unknown_indicator_raises() -> None:
    x, y = phillips_rows()
    with pytest.raises(ValueError, match="unknown indicator"):
        build(x, y, x_indicator="mystery_code")
    with pytest.raises(ValueError, match="unknown indicator"):
        build(x, y, y_indicator="mystery_code")


def test_date_range_reversed_raises() -> None:
    x, y = phillips_rows()
    with pytest.raises(ValueError, match="is after end"):
        build(x, y, date_range=("2024-01-01", "2020-01-01"))


def test_date_range_invalid_iso_raises() -> None:
    x, y = phillips_rows()
    with pytest.raises(ValueError):
        build(x, y, date_range=("not-a-date", "2024-01-01"))


def test_incompatible_frequency_guard_names_both_frequencies() -> None:
    # policy_rate is monthly, cpi_inflation annual: without the documented
    # aggregation the guard fires (the caller renders the unavailable
    # state BEFORE calling; this raise is the backstop).
    x, y = policy_rows()
    with pytest.raises(ValueError) as excinfo:
        build(
            x,
            y,
            x_indicator="policy_rate",
            y_indicator="cpi_inflation",
            aggregation=None,
        )
    message = str(excinfo.value)
    assert "incompatible frequencies" in message
    assert "monthly" in message
    assert "annual" in message
    # Symmetric: the annual-X/monthly-Y direction guards the same way.
    with pytest.raises(ValueError, match="incompatible frequencies"):
        build(
            y,
            x,
            x_indicator="cpi_inflation",
            y_indicator="policy_rate",
            aggregation=None,
        )


def test_compatible_frequencies_apply_no_aggregation() -> None:
    # annual_mean is the documented bridge for INCOMPATIBLE frequencies;
    # with compatible frequencies it is not applied (disclosed as None).
    x, y = phillips_rows()
    sample = build(x, y, aggregation=AGGREGATION_ANNUAL_MEAN)
    assert sample.frequency == "annual"
    assert sample.aggregation is None
    assert len(sample.points) == PHILLIPS_PAIR_COUNT
    assert all(p.aggregation is None for p in sample.points)
    assert all(p.x_aggregation_n is None for p in sample.points)
    assert all(p.y_aggregation_n is None for p in sample.points)


# --- calendar exactness: the February-removed monthly fixture ---------------------


def test_february_removed_march_loses_pair_at_lag_one() -> None:
    x, y = calendar_rows()
    sample = build(
        x,
        y,
        x_indicator="policy_rate",
        y_indicator="policy_rate",
        lag_steps=1,
    )
    # April->March and May->April pair; January (needs Dec 2023) and
    # March (needs the REMOVED February) lose their pairs. A row-index
    # shift would have paired March with January - never.
    assert [(p.x_period, p.y_period) for p in sample.points] == [
        ("2024-03-01", "2024-04-01"),
        ("2024-04-01", "2024-05-01"),
    ]
    march = next(e for e in sample.exclusions if e.y_period == "2024-03-01")
    assert march.reason == "x_no_record"
    assert march.leg == "x"
    assert march.x_period == "2024-02-01"
    assert "2024-02-01" in march.detail
    january = next(e for e in sample.exclusions if e.y_period == "2024-01-01")
    assert january.reason == "x_no_record"
    assert january.x_period == "2023-12-01"
    assert len(sample.exclusions) == 2
    assert sample.matched_y_periods == ("2024-04-01", "2024-05-01")
    assert sample.frequency == "monthly"
    assert all(p.lag_steps == 1 for p in sample.points)


def test_lag_zero_pairs_same_period_monthly() -> None:
    x, y = calendar_rows()
    sample = build(
        x, y, x_indicator="policy_rate", y_indicator="policy_rate", lag_steps=0
    )
    assert len(sample.points) == 4
    assert all(p.x_period == p.y_period for p in sample.points)
    assert [(p.x_value, p.y_value) for p in sample.points] == [
        (1.0, 10.0),
        (3.0, 30.0),
        (4.0, 40.0),
        (5.0, 50.0),
    ]
    assert sample.exclusions == ()


def test_lag_two_skips_exact_calendar_months() -> None:
    x, y = calendar_rows()
    sample = build(
        x, y, x_indicator="policy_rate", y_indicator="policy_rate", lag_steps=2
    )
    # March->January and May->March pair; April needs February (absent).
    assert [(p.x_period, p.y_period) for p in sample.points] == [
        ("2024-01-01", "2024-03-01"),
        ("2024-03-01", "2024-05-01"),
    ]
    april = next(e for e in sample.exclusions if e.y_period == "2024-04-01")
    assert april.reason == "x_no_record"
    assert april.x_period == "2024-02-01"


def test_null_february_is_x_missing_not_x_no_record() -> None:
    # A NULL row EXISTS: present-but-NULL is x_missing, absent is
    # x_no_record - two different facts, never conflated.
    x, y = calendar_rows()
    x = x + monthly_rows({"2024-02-01": None})
    sample = build(
        x, y, x_indicator="policy_rate", y_indicator="policy_rate", lag_steps=1
    )
    march = next(e for e in sample.exclusions if e.y_period == "2024-03-01")
    assert march.reason == "x_missing"
    assert march.x_period == "2024-02-01"
    assert "wb_missing_value" in march.detail
    assert len(sample.points) == 2  # April/May still pair; nothing filled


def test_lag_one_annual_pairs_previous_year() -> None:
    x = annual_rows("unemployment_rate", "USA", range(2019, 2022), unit="percent")
    y = annual_rows("cpi_inflation", "USA", range(2019, 2022), unit="percent_per_year")
    sample = build(x, y, lag_steps=1)
    assert [(p.x_period, p.y_period) for p in sample.points] == [
        ("2019-01-01", "2020-01-01"),
        ("2020-01-01", "2021-01-01"),
    ]
    first = next(e for e in sample.exclusions if e.y_period == "2019-01-01")
    assert first.reason == "x_no_record"
    assert first.x_period == "2018-01-01"


# --- vintage policy ----------------------------------------------------------------


def test_duplicate_vintages_resolve_to_max_exactly_one_pair() -> None:
    older = obs(period="2020-01-01", value=5.0, vintage="2026-01-01")
    newer = obs(period="2020-01-01", value=7.0, vintage="2026-02-01")
    y = [obs(indicator_id="cpi_inflation", unit="percent_per_year", value=2.0)]
    for rows in ([older, newer], [newer, older]):
        sample = build(rows, y)
        assert len(sample.points) == 1  # never a duplicate pair
        assert sample.points[0].x_value == 7.0
        assert sample.points[0].x_vintage == "2026-02-01"
        assert sample.vintage_policy == "latest"


def test_duplicate_equal_vintage_conflict_rejected() -> None:
    # R04/E4 amendment (declared integration duty): conflicting same-source
    # equal-vintage duplicates are no longer order-dependent first-wins. The
    # shared selector rejects them with a named conflict under BOTH input
    # orders (shuffle-invariant: same error). Such duplicates cannot exist in
    # the governed store (uq_observation_identity); this is the defensive path.
    first = obs(period="2020-01-01", value=5.0, vintage="2026-01-01")
    second = obs(period="2020-01-01", value=9.0, vintage="2026-01-01")
    y = [obs(indicator_id="cpi_inflation", unit="percent_per_year", value=2.0)]
    for rows in ([first, second], [second, first]):
        with pytest.raises(VintageConflictError) as excinfo:
            build(rows, y)
        assert excinfo.value.reason == "conflicting_values"


def test_duplicate_vintages_never_double_count_in_annual_mean() -> None:
    # Resolution happens BEFORE aggregation: a superseded vintage must
    # not pull the mean toward its stale value.
    older = obs(
        indicator_id="policy_rate",
        period="2020-01-01",
        value=100.0,
        unit="percent_per_annum",
        vintage="2026-01-01",
    )
    newer = obs(
        indicator_id="policy_rate",
        period="2020-01-01",
        value=2.0,
        unit="percent_per_annum",
        vintage="2026-02-01",
    )
    y = annual_rows("cpi_inflation", "USA", range(2020, 2021), unit="percent_per_year")
    sample = build(
        [older, newer],
        y,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        aggregation=AGGREGATION_ANNUAL_MEAN,
    )
    assert len(sample.points) == 1
    assert sample.points[0].x_value == 2.0
    assert sample.points[0].x_aggregation_n == 1


# --- transform BEFORE pairing --------------------------------------------------------


def test_transform_before_pair_exact_calendar_gap() -> None:
    # Y yoy on a gapped series: 2003's base (2002) is ABSENT, so the
    # transform fails BEFORE pairing - a transform applied after pairing
    # (or a row-index shift) would wrongly compute 2003 from 2001.
    x = annual_rows(
        "unemployment_rate",
        "USA",
        [2000, 2001, 2003],
        unit="percent",
        values={2000: 10.0, 2001: 20.0, 2003: 40.0},
    )
    y = annual_rows(
        "cpi_inflation",
        "USA",
        [2000, 2001, 2003],
        unit="percent_per_year",
        values={2000: 100.0, 2001: 110.0, 2003: 130.0},
    )
    sample = build(x, y, y_transform="yoy")
    assert len(sample.points) == 1
    point = sample.points[0]
    assert point.y_period == "2001-01-01"
    assert point.x_value == 20.0
    # Independently calculated: 100 * (110/100 - 1), full precision.
    assert point.y_value == 100.0 * (110.0 / 100.0 - 1.0)
    assert point.y_transform == "yoy"
    assert len(sample.exclusions) == 2
    for e in sample.exclusions:
        assert e.reason == "transform_missing"
        assert e.leg == "y"
        assert "insufficient_history" in e.detail
        assert "yoy" in e.detail
    assert {e.y_period for e in sample.exclusions} == {"2000-01-01", "2003-01-01"}


def test_yoy_null_base_propagates_input_missing() -> None:
    x = annual_rows("unemployment_rate", "USA", [2000, 2001], unit="percent")
    y = [
        obs(
            indicator_id="cpi_inflation",
            period="2000-01-01",
            value=None,
            missing_reason="wb_missing_value",
            unit="percent_per_year",
        ),
        obs(
            indicator_id="cpi_inflation",
            period="2001-01-01",
            value=110.0,
            unit="percent_per_year",
        ),
    ]
    sample = build(x, y, y_transform="yoy")
    assert sample.points == ()
    e = next(e for e in sample.exclusions if e.y_period == "2001-01-01")
    assert e.reason == "transform_missing"
    assert "input_missing" in e.detail


@pytest.mark.parametrize(
    ("base_value", "reason"),
    [(0.0, "zero_base"), (-2.0, "non_positive_base")],
)
def test_yoy_zero_or_negative_base_excluded(base_value, reason) -> None:
    x = annual_rows("unemployment_rate", "USA", [2000, 2001], unit="percent")
    y = annual_rows(
        "cpi_inflation",
        "USA",
        [2000, 2001],
        unit="percent_per_year",
        values={2000: base_value, 2001: 5.0},
    )
    sample = build(x, y, y_transform="yoy")
    assert sample.points == ()
    e = next(e for e in sample.exclusions if e.y_period == "2001-01-01")
    assert e.reason == "transform_missing"
    assert reason in e.detail


def test_pp_change_defined_for_negative_values() -> None:
    x = annual_rows("unemployment_rate", "USA", [2000, 2001], unit="percent")
    y = annual_rows(
        "cpi_inflation",
        "USA",
        [2000, 2001],
        unit="percent_per_year",
        values={2000: -2.0, 2001: 1.5},
    )
    sample = build(x, y, y_transform="pp_change")
    assert len(sample.points) == 1
    assert sample.points[0].y_value == 3.5  # 1.5 - (-2.0), exact
    assert sample.points[0].y_period == "2001-01-01"


def test_pp_change_insufficient_history_excluded() -> None:
    x = annual_rows("unemployment_rate", "USA", [2001], unit="percent")
    y = annual_rows("cpi_inflation", "USA", [2001], unit="percent_per_year")
    sample = build(x, y, y_transform="pp_change")
    assert sample.points == ()
    assert sample.exclusions[0].reason == "transform_missing"
    assert "insufficient_history" in sample.exclusions[0].detail


def test_null_y_row_is_y_missing_not_transform_missing() -> None:
    # A raw NULL row is the leg's own missingness (y_missing, the row's
    # reason named) - distinct from a transform failing on observed input.
    x = annual_rows("unemployment_rate", "USA", [2000, 2001], unit="percent")
    y = [
        obs(
            indicator_id="cpi_inflation",
            period="2000-01-01",
            value=100.0,
            unit="percent_per_year",
        ),
        obs(
            indicator_id="cpi_inflation",
            period="2001-01-01",
            value=None,
            missing_reason="wb_missing_value",
            unit="percent_per_year",
        ),
    ]
    sample = build(x, y, y_transform="yoy")
    assert sample.points == ()
    e = next(e for e in sample.exclusions if e.y_period == "2001-01-01")
    assert e.reason == "y_missing"
    assert e.leg == "y"
    assert "wb_missing_value" in e.detail
    assert e.x_period is None  # X never sought for a failed Y leg


def test_null_x_row_at_sought_period_is_x_missing() -> None:
    x = [
        obs(period="2019-01-01", value=None, missing_reason="wb_missing_value"),
        obs(period="2020-01-01", value=5.0),
    ]
    y = annual_rows("cpi_inflation", "USA", range(2019, 2022), unit="percent_per_year")
    sample = build(x, y, lag_steps=1)
    assert len(sample.points) == 1  # 2020->2019 fails, 2021->2020 pairs
    assert sample.points[0].y_period == "2021-01-01"
    e = next(e for e in sample.exclusions if e.y_period == "2020-01-01")
    assert e.reason == "x_missing"
    assert e.x_period == "2019-01-01"
    assert "wb_missing_value" in e.detail


def test_pair_requires_both_legs_never_zero_filled() -> None:
    x = [obs(period="2020-01-01", value=None, missing_reason="wb_missing_value")]
    y = [obs(indicator_id="cpi_inflation", unit="percent_per_year", value=2.0)]
    sample = build(x, y)
    assert sample.points == ()
    assert sample.exclusions[0].reason == "x_missing"
    # The NULL X is never zero-filled into a fabricated (0.0, 2.0) pair.
    assert sample.matched_y_periods == ()


# --- selection, window, ordering ------------------------------------------------------


def test_countries_default_sorted_intersection_of_both_inputs() -> None:
    x = annual_rows("unemployment_rate", "USA", [2020], unit="percent") + annual_rows(
        "unemployment_rate", "BRA", [2020], unit="percent"
    )
    y = annual_rows(
        "cpi_inflation", "USA", [2020], unit="percent_per_year"
    ) + annual_rows("cpi_inflation", "CHN", [2020], unit="percent_per_year")
    sample = build(x, y)
    assert sample.countries == ("USA",)  # BRA has no Y, CHN has no X
    assert len(sample.points) == 1


def test_country_order_restricts_and_keeps_order() -> None:
    x = annual_rows("unemployment_rate", "USA", [2020], unit="percent") + annual_rows(
        "unemployment_rate", "BRA", [2020], unit="percent"
    )
    y = annual_rows(
        "cpi_inflation", "USA", [2020], unit="percent_per_year"
    ) + annual_rows("cpi_inflation", "BRA", [2020], unit="percent_per_year")
    sample = build(x, y, country_order=["USA", "BRA"])
    assert sample.countries == ("USA", "BRA")
    # Points stay sorted by country_iso3 regardless of the order given.
    assert [p.country_iso3 for p in sample.points] == ["BRA", "USA"]


def test_empty_intersection_zero_pairs() -> None:
    # Disjoint countries: no shared selection, no points, no exclusions.
    x = annual_rows("unemployment_rate", "USA", [2020], unit="percent")
    y = annual_rows("cpi_inflation", "BRA", [2020], unit="percent_per_year")
    sample = build(x, y)
    assert sample.countries == ()
    assert sample.points == ()
    assert sample.exclusions == ()
    assert sample.matched_y_periods == ()


def test_disjoint_periods_zero_pairs_named_exclusions() -> None:
    x = annual_rows("unemployment_rate", "USA", [2020], unit="percent")
    y = annual_rows("cpi_inflation", "USA", [2021], unit="percent_per_year")
    sample = build(x, y)
    assert sample.points == ()
    assert {e.reason for e in sample.exclusions} == {"x_no_record", "y_no_record"}
    assert len(sample.exclusions) == 2


def test_empty_inputs_zero_pairs() -> None:
    sample = build([], [])
    assert sample.points == ()
    assert sample.exclusions == ()
    assert sample.countries == ()
    assert sample.date_range is None


def test_date_range_inclusive_window_and_out_of_range() -> None:
    x, y = phillips_rows()
    sample = build(x, y, date_range=("2022-01-01", "2024-01-01"))
    assert sample.date_range == ("2022-01-01", "2024-01-01")
    assert sample.matched_y_periods == ("2022-01-01", "2023-01-01", "2024-01-01")
    assert len(sample.points) == 3
    out = [e for e in sample.exclusions if e.reason == "out_of_range"]
    # Every served grid period outside the window is named (1960..2021).
    assert len(out) == 62
    assert all(e.leg == "y" and e.x_period is None for e in out)
    assert all("2022-01-01..2024-01-01" in e.detail for e in out)


def test_date_range_excluding_everything_zero_pairs() -> None:
    x, y = phillips_rows()
    sample = build(x, y, date_range=("2030-01-01", "2031-01-01"))
    assert sample.points == ()
    assert sample.matched_y_periods == ()
    assert all(e.reason == "out_of_range" for e in sample.exclusions)
    assert len(sample.exclusions) == 65  # the full 1960..2024 grid


def test_points_and_exclusions_sorted_deterministically() -> None:
    x = annual_rows(
        "unemployment_rate", "USA", range(2019, 2022), unit="percent"
    ) + annual_rows("unemployment_rate", "BRA", range(2019, 2022), unit="percent")
    y = annual_rows(
        "cpi_inflation", "USA", range(2019, 2022), unit="percent_per_year"
    ) + annual_rows("cpi_inflation", "BRA", range(2019, 2022), unit="percent_per_year")
    sample = build(list(reversed(x)), list(reversed(y)), lag_steps=1)
    keys = [(p.country_iso3, p.y_period, p.x_period) for p in sample.points]
    assert keys == sorted(keys)
    assert keys == [
        ("BRA", "2020-01-01", "2019-01-01"),
        ("BRA", "2021-01-01", "2020-01-01"),
        ("USA", "2020-01-01", "2019-01-01"),
        ("USA", "2021-01-01", "2020-01-01"),
    ]
    ekeys = [(e.country_iso3, e.y_period, e.x_period or "") for e in sample.exclusions]
    assert ekeys == sorted(ekeys)
    assert sample.matched_y_periods == ("2020-01-01", "2021-01-01")


def test_sample_metadata_echoes_settings() -> None:
    x, y = phillips_rows()
    sample = build(x, y, lag_steps=2, date_range=("2000-01-01", "2024-01-01"))
    assert sample.mode == "time_series"
    assert sample.x_indicator == "unemployment_rate"
    assert sample.y_indicator == "cpi_inflation"
    assert sample.x_transform == "level"
    assert sample.y_transform == "level"
    assert sample.lag_steps == 2
    assert sample.frequency == "annual"
    assert sample.vintage_policy == VINTAGE_POLICY
    assert sample.aggregation is None
    assert sample.x_unit == "percent"
    assert sample.y_unit == "percent_per_year"
    assert sample.date_range == ("2000-01-01", "2024-01-01")
    assert all(p.lag_steps == 2 for p in sample.points)
    assert all(p.frequency == "annual" for p in sample.points)
    assert all(p.mode == "time_series" for p in sample.points)


def test_provenance_travels_untouched_on_every_pair() -> None:
    x = [
        obs(
            period="2020-01-01",
            value=5.5,
            vintage="2026-01-01",
            evidence_label="synthetic",
            quality_grade="revised",
        )
    ]
    y = [
        obs(
            indicator_id="cpi_inflation",
            period="2020-01-01",
            value=2.5,
            unit="percent_per_year",
            vintage="2026-02-01",
            evidence_label="synthetic",
            quality_grade="flagged",
        )
    ]
    point = build(x, y).points[0]
    assert point.x_value == 5.5
    assert point.y_value == 2.5
    assert point.x_unit == "percent"
    assert point.y_unit == "percent_per_year"
    assert point.x_vintage == "2026-01-01"
    assert point.y_vintage == "2026-02-01"
    assert point.x_evidence_label == "synthetic"
    assert point.y_evidence_label == "synthetic"
    assert point.x_quality_grade == "revised"
    assert point.y_quality_grade == "flagged"
    assert point.x_aggregation_n is None
    assert point.y_aggregation_n is None


# --- aggregate_annual_mean -------------------------------------------------------------


def test_aggregate_mean_of_observed_months_missing_not_counted() -> None:
    rows = varied_year_rows()
    out = aggregate_annual_mean(rows)
    assert len(out) == 1
    row = out[0]
    assert row["period"] == "2020-01-01"
    # 10 observed members: 1.0 + 3.0 + 5.0*8 = 44.0 -> 4.4 (NOT 44/12).
    assert row["value"] == 44.0 / 10
    assert row["value"] == 4.4
    assert row["value"] != 44.0 / 12
    assert row["missing_reason"] is None
    assert row["unit"] == "percent_per_annum"  # unchanged
    assert row["quality_grade"] == "ungraded"  # never fabricated
    # Synthetic members are never laundered into "real".
    assert row["evidence_label"] == "excluded"
    # Max CONTRIBUTOR vintage: the NULL rows' 2026-12-01 must not win.
    assert row["vintage"] == "2026-03-01"
    assert row["country_iso3"] == "USA"
    assert row["indicator_id"] == "policy_rate"


def test_aggregate_same_keys_as_input() -> None:
    rows = varied_year_rows()
    out = aggregate_annual_mean(rows)
    assert set(out[0]) == set(rows[0])


def test_aggregate_no_observed_members() -> None:
    rows = [
        obs(
            indicator_id="policy_rate",
            period=f"2020-{month:02d}-01",
            value=None,
            missing_reason="wb_missing_value",
            unit="percent_per_annum",
            vintage=f"2026-{month:02d}-01",
        )
        for month in range(1, 13)
    ]
    out = aggregate_annual_mean(rows)
    assert len(out) == 1
    row = out[0]
    assert row["value"] is None  # never zero-filled
    assert row["missing_reason"] == "no_observed_members"
    assert row["quality_grade"] == "ungraded"
    assert row["evidence_label"] == "excluded"
    assert row["vintage"] == "2026-12-01"  # max member vintage (year served)


def test_aggregate_groups_by_country_and_year_sorted() -> None:
    rows = [
        obs(
            indicator_id="policy_rate",
            country_iso3="USA",
            period="2020-06-01",
            value=2.0,
            unit="percent_per_annum",
        ),
        obs(
            indicator_id="policy_rate",
            country_iso3="BRA",
            period="2021-06-01",
            value=4.0,
            unit="percent_per_annum",
        ),
        obs(
            indicator_id="policy_rate",
            country_iso3="BRA",
            period="2020-06-01",
            value=1.0,
            unit="percent_per_annum",
        ),
        obs(
            indicator_id="policy_rate",
            country_iso3="BRA",
            period="2020-12-01",
            value=3.0,
            unit="percent_per_annum",
        ),
    ]
    out = aggregate_annual_mean(rows)
    assert [(r["country_iso3"], r["period"]) for r in out] == [
        ("BRA", "2020-01-01"),
        ("BRA", "2021-01-01"),
        ("USA", "2020-01-01"),
    ]
    assert out[0]["value"] == 2.0  # (1.0 + 3.0) / 2
    assert out[1]["value"] == 4.0
    assert out[2]["value"] == 2.0


def test_aggregate_quarterly_members() -> None:
    rows = [
        obs(
            indicator_id="policy_rate",
            period=period,
            value=value,
            unit="percent_per_annum",
        )
        for period, value in (
            ("2020-01-01", 1.0),
            ("2020-04-01", 2.0),
            ("2020-07-01", 3.0),
            ("2020-10-01", 4.0),
        )
    ]
    out = aggregate_annual_mean(rows)
    assert len(out) == 1
    assert out[0]["period"] == "2020-01-01"
    assert out[0]["value"] == 2.5


def test_aggregate_empty_input() -> None:
    assert aggregate_annual_mean([]) == []


def test_aggregate_does_not_mutate_inputs() -> None:
    rows = varied_year_rows()
    before = copy.deepcopy(rows)
    aggregate_annual_mean(rows)
    assert rows == before


def test_build_discloses_observed_member_count() -> None:
    x = varied_year_rows()
    y = annual_rows(
        "cpi_inflation",
        "USA",
        range(2020, 2021),
        unit="percent_per_year",
        values={2020: 2.5},
    )
    sample = build(
        x,
        y,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        aggregation=AGGREGATION_ANNUAL_MEAN,
    )
    assert len(sample.points) == 1
    point = sample.points[0]
    assert point.x_value == 4.4
    assert point.x_aggregation_n == 10  # observed months, NULLs not counted
    assert point.y_aggregation_n is None
    assert point.aggregation == AGGREGATION_ANNUAL_MEAN
    assert point.frequency == "annual"
    assert point.x_quality_grade == "ungraded"
    assert point.x_evidence_label == "excluded"
    assert point.x_vintage == "2026-03-01"
    assert sample.aggregation == AGGREGATION_ANNUAL_MEAN
    assert sample.frequency == "annual"


def test_build_aggregates_the_higher_frequency_side_whichever_it_is() -> None:
    # Y monthly vs X annual: the Y leg aggregates, y_aggregation_n set.
    x = annual_rows(
        "cpi_inflation",
        "USA",
        range(2020, 2021),
        unit="percent_per_year",
        values={2020: 2.5},
    )
    y = monthly_rows({f"2020-{month:02d}-01": 2.0 for month in range(1, 13)})
    sample = build(
        x,
        y,
        x_indicator="cpi_inflation",
        y_indicator="policy_rate",
        aggregation=AGGREGATION_ANNUAL_MEAN,
    )
    assert len(sample.points) == 1
    point = sample.points[0]
    assert point.y_value == 2.0
    assert point.y_aggregation_n == 12
    assert point.x_aggregation_n is None
    assert point.x_value == 2.5


def test_build_all_null_year_excluded_no_observed_members() -> None:
    x = [
        obs(
            indicator_id="policy_rate",
            period=f"2020-{month:02d}-01",
            value=None,
            missing_reason="wb_missing_value",
            unit="percent_per_annum",
        )
        for month in range(1, 13)
    ]
    y = annual_rows("cpi_inflation", "USA", range(2020, 2021), unit="percent_per_year")
    sample = build(
        x,
        y,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        aggregation=AGGREGATION_ANNUAL_MEAN,
    )
    assert sample.points == ()
    assert sample.exclusions[0].reason == "x_missing"
    assert "no_observed_members" in sample.exclusions[0].detail


def test_build_partial_year_discloses_partial_count() -> None:
    x = monthly_rows({"2020-01-01": 1.0, "2020-02-01": 2.0, "2020-03-01": 3.0})
    y = annual_rows("cpi_inflation", "USA", range(2020, 2021), unit="percent_per_year")
    sample = build(
        x,
        y,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        aggregation=AGGREGATION_ANNUAL_MEAN,
    )
    assert len(sample.points) == 1
    assert sample.points[0].x_value == 2.0
    assert sample.points[0].x_aggregation_n == 3  # partial year disclosed


# --- cross_section ----------------------------------------------------------------------


def test_cross_section_latest_common_period_lag_forced_zero() -> None:
    x, y = fi_pin_rows()
    sample = build(
        x,
        y,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
        lag_steps=3,  # forced to 0: a cross-section has no time lag
    )
    assert sample.lag_steps == 0
    assert all(p.lag_steps == 0 for p in sample.points)
    assert sample.matched_y_periods == (FI_COMMON_PERIOD,)
    assert len(sample.points) == FI_PAIR_COUNT
    assert sample.exclusions == ()
    assert all(p.x_period == p.y_period == FI_COMMON_PERIOD for p in sample.points)
    assert all(p.mode == "cross_section" for p in sample.points)


def test_cross_section_null_y_drops_common_to_earlier_period() -> None:
    x = {c: {2021: 70.0, 2024: 80.0} for c in ("BRA", "USA")}
    y = {
        "BRA": {2021: 60.0, 2024: 65.0},
        "USA": {2021: 90.0, 2024: None},  # NULL at 2024
    }
    internet, account = inclusion_rows(x, y)
    sample = build(
        internet,
        account,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
    )
    assert sample.matched_y_periods == ("2021-01-01",)
    assert len(sample.points) == 2
    assert all(p.y_period == "2021-01-01" for p in sample.points)


def test_cross_section_no_common_period_named_per_country() -> None:
    x = {c: {2024: 80.0} for c in ("BRA", "USA")}
    y = {"BRA": {2024: 65.0}, "USA": {2021: 90.0}}  # never common
    internet, account = inclusion_rows(x, y)
    sample = build(
        internet,
        account,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
    )
    assert sample.points == ()
    assert sample.matched_y_periods == ()
    assert len(sample.exclusions) == 2
    assert {e.country_iso3 for e in sample.exclusions} == {"BRA", "USA"}
    for e in sample.exclusions:
        assert e.reason == "no_common_period"
        assert e.leg == "y"
        assert e.x_period is None
        assert "no common observed Y period" in e.detail


def test_cross_section_rowless_country_makes_intersection_empty() -> None:
    x, y = fi_pin_rows()
    # ZAF selected but has NO account rows: never silently dropped.
    sample = build(
        x,
        y,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
        country_order=PANEL + ["FRA"],
    )
    assert sample.points == ()
    assert len(sample.exclusions) == 11
    assert all(e.reason == "no_common_period" for e in sample.exclusions)


def test_cross_section_missing_x_leg_named_others_still_pair() -> None:
    x = {"BRA": {2024: 80.0}, "USA": {2024: None}}  # USA X NULL at t
    y = {c: {2024: 65.0} for c in ("BRA", "USA")}
    internet, account = inclusion_rows(x, y)
    sample = build(
        internet,
        account,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
    )
    assert len(sample.points) == 1
    assert sample.points[0].country_iso3 == "BRA"
    assert sample.matched_y_periods == ("2024-01-01",)
    assert len(sample.exclusions) == 1
    e = sample.exclusions[0]
    assert e.country_iso3 == "USA"
    assert e.reason == "x_missing"
    assert e.x_period == "2024-01-01"


def test_cross_section_absent_x_record_named() -> None:
    x = {"BRA": {2024: 80.0}}  # USA has NO internet row at all
    y = {c: {2024: 65.0} for c in ("BRA", "USA")}
    internet, account = inclusion_rows(x, y)
    sample = build(
        internet,
        account,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
        country_order=["BRA", "USA"],
    )
    assert len(sample.points) == 1
    e = sample.exclusions[0]
    assert e.country_iso3 == "USA"
    assert e.reason == "x_no_record"


def test_cross_section_window_applies_to_common_period_search() -> None:
    x, y = fi_pin_rows()
    sample = build(
        x,
        y,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
        date_range=("2021-01-01", "2021-12-31"),
    )
    assert sample.matched_y_periods == ("2021-01-01",)
    assert len(sample.points) == FI_PAIR_COUNT
    # A window excluding every observed Y period -> no_common_period.
    sample = build(
        x,
        y,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
        date_range=("2030-01-01", "2031-01-01"),
    )
    assert sample.points == ()
    assert all(e.reason == "no_common_period" for e in sample.exclusions)
    assert all("2030-01-01..2031-01-01" in e.detail for e in sample.exclusions)


def test_cross_section_empty_country_order() -> None:
    x, y = fi_pin_rows()
    sample = build(
        x,
        y,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
        country_order=[],
    )
    assert sample.countries == ()
    assert sample.points == ()
    assert sample.exclusions == ()


# --- real-data acceptance pins (offline, synthetic fixtures carry the pins) -----------


def test_phillips_usa_pin_34_pairs_and_hand_pair() -> None:
    x, y = phillips_rows()
    preset = preset_for_key("phillips")
    sample = build_pair_sample(
        x,
        y,
        x_indicator=preset["x_indicator"],
        y_indicator=preset["y_indicator"],
        mode=preset["mode"],
        lag_steps=preset["lag_steps"],
        x_transform=preset["x_transform"],
        y_transform=preset["y_transform"],
        aggregation=preset["aggregation"],
    )
    assert len(sample.points) == PHILLIPS_PAIR_COUNT
    assert sample.matched_y_periods == PHILLIPS_MATCHED
    hand = next(p for p in sample.points if p.y_period == "2024-01-01")
    assert hand.x_period == "2024-01-01"
    assert hand.x_value == PHILLIPS_HAND_X
    assert hand.y_value == PHILLIPS_HAND_Y
    assert repr(hand.x_value) == "4.022"
    assert repr(hand.y_value) == "2.94952520485207"
    assert hand.x_unit == "percent"
    assert hand.y_unit == "percent_per_year"
    assert hand.x_vintage == PHILLIPS_HAND_VINTAGE
    assert hand.y_vintage == PHILLIPS_HAND_VINTAGE
    # CPI-only years 1960..1990 have no unemployment record: named, not filled.
    assert len(sample.exclusions) == 31
    assert all(e.reason == "x_no_record" for e in sample.exclusions)
    assert [e.y_period for e in sample.exclusions] == [
        f"{year}-01-01" for year in range(1960, 1991)
    ]
    assert len(parse_csv(pair_export_csv(sample))) == 1 + PHILLIPS_PAIR_COUNT


def test_okun_usa_pin_34_pairs_and_pp_change_hand_pair() -> None:
    x, y = okun_rows()
    sample = build(
        x,
        y,
        x_indicator="gdp_real_growth",
        y_indicator="unemployment_rate",
        y_transform="pp_change",
    )
    assert len(sample.points) == OKUN_PAIR_COUNT
    assert sample.matched_y_periods == OKUN_MATCHED
    hand = next(p for p in sample.points if p.y_period == "2025-01-01")
    assert hand.x_value == OKUN_HAND_X
    assert repr(hand.x_value) == "2.16138195623856"
    # 4.198 - 4.022 in IEEE754 - the exact pinned repr.
    assert hand.y_value == OKUN_HAND_Y_PP
    assert repr(hand.y_value) == "0.17600000000000016"
    assert hand.x_vintage == OKUN_HAND_X_VINTAGE
    assert hand.y_transform == "pp_change"
    # 1991's pp_change base (1990) is absent; GDP-only years have no Y.
    assert len(sample.exclusions) == 31
    e1991 = next(e for e in sample.exclusions if e.y_period == "1991-01-01")
    assert e1991.reason == "transform_missing"
    assert "insufficient_history" in e1991.detail
    no_record = [e for e in sample.exclusions if e.reason == "y_no_record"]
    assert [e.y_period for e in no_record] == [
        f"{year}-01-01" for year in range(1961, 1991)
    ]
    assert len(parse_csv(pair_export_csv(sample))) == 1 + OKUN_PAIR_COUNT


def test_policy_usa_pin_guard_then_annual_mean_65_pairs() -> None:
    x, y = policy_rows()
    # Without the documented aggregation the incompatible guard fires.
    with pytest.raises(ValueError, match="incompatible frequencies"):
        build(x, y, x_indicator="policy_rate", y_indicator="cpi_inflation")
    sample = build(
        x,
        y,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        aggregation=AGGREGATION_ANNUAL_MEAN,
    )
    assert sample.frequency == "annual"
    assert sample.aggregation == AGGREGATION_ANNUAL_MEAN
    assert len(sample.points) == POLICY_AGG_PAIR_COUNT
    assert sample.matched_y_periods == POLICY_MATCHED
    assert sample.exclusions == ()
    hand = next(p for p in sample.points if p.y_period == "2024-01-01")
    assert hand.x_value == POLICY_HAND_X_2024
    assert repr(hand.x_value) == "5.1433333333333335"
    assert hand.x_aggregation_n == 12
    assert hand.y_aggregation_n is None
    assert hand.x_vintage == POLICY_HAND_X_VINTAGE
    assert hand.x_quality_grade == "ungraded"
    assert hand.y_value == PHILLIPS_HAND_Y
    first = next(p for p in sample.points if p.y_period == "1960-01-01")
    assert first.x_value == POLICY_HAND_X_1960
    assert repr(first.x_value) == "3.2158333333333338"
    assert first.x_aggregation_n == 12
    assert first.y_value == POLICY_HAND_Y_1960
    # Filler years aggregate to their constant synthetic rate.
    mid = next(p for p in sample.points if p.y_period == "2000-01-01")
    assert mid.x_value == 4.0
    assert mid.x_aggregation_n == 12
    assert len(parse_csv(pair_export_csv(sample))) == 1 + POLICY_AGG_PAIR_COUNT


def test_financial_inclusion_pin_cross_section_ten_pairs_no_exclusions() -> None:
    x, y = fi_pin_rows()
    sample = build(
        x,
        y,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
    )
    assert sample.matched_y_periods == (FI_COMMON_PERIOD,)
    assert len(sample.points) == FI_PAIR_COUNT
    assert sample.exclusions == ()
    assert sample.countries == tuple(PANEL)
    assert [p.country_iso3 for p in sample.points] == PANEL
    for p in sample.points:
        xv, yv = FI_PAIRS[p.country_iso3]
        assert p.x_value == xv
        assert p.y_value == yv
        assert repr(p.x_value) == repr(xv)
        assert repr(p.y_value) == repr(yv)
        assert p.x_period == p.y_period == FI_COMMON_PERIOD
        assert p.x_unit == "percent"
        assert p.y_unit == "percent_of_adults"
    assert len(parse_csv(pair_export_csv(sample))) == 1 + FI_PAIR_COUNT


# --- export / table shaping -------------------------------------------------------------


def test_export_header_exact_and_crlf() -> None:
    x, y = phillips_rows()
    text = pair_export_csv(build(x, y))
    assert text.split("\r\n")[0] == CSV_HEADER
    assert parse_csv(text)[0] == CSV_HEADER.split(",")
    assert text.endswith("\r\n")
    assert "\n" not in text.replace("\r\n", "")  # every line ends \r\n


def test_export_one_row_per_point_visible_count_equals_exported() -> None:
    x, y = phillips_rows()
    sample = build(x, y)
    assert len(sample.exclusions) > 0  # exclusions exist but are NOT exported
    parsed = parse_csv(pair_export_csv(sample))
    assert len(parsed) == 1 + len(sample.points)
    assert len(parsed) == 1 + PHILLIPS_PAIR_COUNT
    assert [(r[0], r[2]) for r in parsed[1:]] == [
        (p.country_iso3, p.y_period) for p in sample.points
    ]


def test_export_full_precision_repr_values() -> None:
    x, y = okun_rows()
    sample = build(
        x,
        y,
        x_indicator="gdp_real_growth",
        y_indicator="unemployment_rate",
        y_transform="pp_change",
    )
    parsed = parse_csv(pair_export_csv(sample))
    hand = next(r for r in parsed[1:] if r[2] == "2025-01-01")
    assert hand[3] == repr(OKUN_HAND_X)
    assert hand[4] == "0.17600000000000016"


def test_export_none_aggregation_cells_empty() -> None:
    x, y = phillips_rows()
    parsed = parse_csv(pair_export_csv(build(x, y)))
    for row in parsed[1:]:
        assert row[18] == ""  # aggregation
        assert row[19] == ""  # x_aggregation_n
        assert row[20] == ""  # y_aggregation_n
        assert row[15] == "0"  # lag_steps
        assert row[16] == "annual"
        assert row[17] == "time_series"


def test_export_aggregated_cells_disclosed() -> None:
    x, y = policy_rows()
    sample = build(
        x,
        y,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        aggregation=AGGREGATION_ANNUAL_MEAN,
    )
    parsed = parse_csv(pair_export_csv(sample))
    hand = next(r for r in parsed[1:] if r[2] == "2024-01-01")
    assert hand[3] == "5.1433333333333335"
    assert hand[18] == "annual_mean"
    assert hand[19] == "12"
    assert hand[20] == ""


def test_export_quote_minimal_comma_field() -> None:
    x = [obs(period="2020-01-01", value=5.0, unit="percent, annual")]
    y = [obs(indicator_id="cpi_inflation", unit="percent_per_year", value=2.0)]
    text = pair_export_csv(build(x, y))
    assert '"percent, annual"' in text
    assert parse_csv(text)[1][5] == "percent, annual"


def test_export_empty_sample_header_only() -> None:
    text = pair_export_csv(build([], []))
    assert text == CSV_HEADER + "\r\n"


def test_export_deterministic() -> None:
    x, y = phillips_rows()
    sample = build(x, y)
    assert pair_export_csv(sample) == pair_export_csv(sample)


def test_matrix_rows_one_per_point_repr_cells() -> None:
    x, y = phillips_rows()
    sample = build(x, y)
    rows = pair_matrix_rows(sample)
    assert len(rows) == len(sample.points)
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
    for row, point in zip(rows, sample.points, strict=True):
        assert row["country_iso3"] == point.country_iso3
        assert row["x_period"] == point.x_period
        assert row["y_period"] == point.y_period
        assert row["x_value"] == repr(point.x_value)
        assert row["y_value"] == repr(point.y_value)
        assert row["x_vintage"] == point.x_vintage
        assert row["y_vintage"] == point.y_vintage
    hand = next(r for r in rows if r["y_period"] == "2024-01-01")
    assert hand["x_value"] == "4.022"
    assert hand["y_value"] == "2.94952520485207"


def test_exclusion_rows_shape_and_missing_fallbacks() -> None:
    x, y = calendar_rows()
    sample = build(
        x, y, x_indicator="policy_rate", y_indicator="policy_rate", lag_steps=1
    )
    rows = exclusion_rows(sample)
    assert len(rows) == len(sample.exclusions)
    assert set(rows[0]) == {
        "country_iso3",
        "y_period",
        "x_period",
        "leg",
        "reason",
        "detail",
    }
    for row, e in zip(rows, sample.exclusions, strict=True):
        assert row["reason"] == e.reason
        assert row["reason"] in EXCLUSION_REASONS
        assert row["leg"] == e.leg
        assert row["detail"] == e.detail
        assert row["x_period"] == (e.x_period if e.x_period is not None else MISSING)
    # no_common_period has no applicable y_period -> MISSING, never blank.
    # BRA's only Y row is NULL: no observed Y period exists at all.
    internet, account = inclusion_rows({"BRA": {2024: 80.0}}, {"BRA": {2024: None}})
    cs = build(
        internet,
        account,
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        mode="cross_section",
    )
    cs_rows = exclusion_rows(cs)
    assert cs_rows[0]["reason"] == "no_common_period"
    assert cs_rows[0]["y_period"] == MISSING
    assert cs_rows[0]["x_period"] == MISSING


def test_exclusion_vocabulary_closed_and_all_reasons_reachable() -> None:
    reasons: set[str] = set()

    def collect(sample: PairSample) -> None:
        reasons.update(e.reason for e in sample.exclusions)

    x, y = calendar_rows()
    collect(
        build(x, y, x_indicator="policy_rate", y_indicator="policy_rate", lag_steps=1)
    )  # x_no_record
    collect(
        build(
            x + monthly_rows({"2024-02-01": None}),
            y,
            x_indicator="policy_rate",
            y_indicator="policy_rate",
            lag_steps=1,
        )
    )  # x_missing
    collect(
        build(
            annual_rows("unemployment_rate", "USA", [2020], unit="percent"),
            annual_rows("cpi_inflation", "USA", [2021], unit="percent_per_year"),
        )
    )  # y_no_record + x_no_record
    collect(
        build(
            [obs(period="2020-01-01", value=5.0)],
            [
                obs(
                    indicator_id="cpi_inflation",
                    period="2020-01-01",
                    value=None,
                    missing_reason="wb_missing_value",
                    unit="percent_per_year",
                )
            ],
        )
    )  # y_missing
    gap_x = annual_rows("unemployment_rate", "USA", [2000, 2001], unit="percent")
    gap_y = annual_rows("cpi_inflation", "USA", [2001], unit="percent_per_year")
    collect(build(gap_x, gap_y, y_transform="yoy"))  # transform_missing
    px, py = phillips_rows()
    collect(build(px, py, date_range=("2030-01-01", "2031-01-01")))  # out_of_range
    internet, account = inclusion_rows({"BRA": {2024: 80.0}}, {"BRA": {2024: None}})
    collect(
        build(
            internet,
            account,
            x_indicator="internet_users_pct",
            y_indicator="account_ownership_pct",
            mode="cross_section",
        )
    )  # no_common_period
    assert reasons == set(EXCLUSION_REASONS)


# --- presets ----------------------------------------------------------------------------


def test_preset_registry_exact() -> None:
    assert PAIR_PRESETS == (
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
                "country, annual. A negative association is the classic "
                "Phillips curve; association is not causation."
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


def test_preset_for_key_roundtrip() -> None:
    for preset in PAIR_PRESETS:
        assert preset_for_key(preset["key"]) == preset


@pytest.mark.parametrize("key", ["", "nope", "Phillips", "phillips_curve", "okun_law"])
def test_preset_for_key_unknown_raises(key) -> None:
    with pytest.raises(ValueError, match="unknown pair preset key"):
        preset_for_key(key)


def test_preset_fields_valid_against_closed_vocabularies() -> None:
    catalog_ids = {ind.indicator_id for ind in CATALOG}
    keys = [p["key"] for p in PAIR_PRESETS]
    assert len(keys) == len(set(keys))
    expected_fields = {
        "key",
        "label",
        "x_indicator",
        "y_indicator",
        "x_transform",
        "y_transform",
        "lag_steps",
        "mode",
        "aggregation",
        "description",
    }
    for preset in PAIR_PRESETS:
        assert set(preset) == expected_fields
        assert preset["x_indicator"] in catalog_ids
        assert preset["y_indicator"] in catalog_ids
        assert preset["x_transform"] in PAIR_TRANSFORMS
        assert preset["y_transform"] in PAIR_TRANSFORMS
        assert preset["mode"] in SAMPLE_MODES
        assert isinstance(preset["lag_steps"], int)
        assert preset["lag_steps"] >= 0
        assert preset["aggregation"] in (None, AGGREGATION_ANNUAL_MEAN)
        assert isinstance(preset["label"], str) and preset["label"]
        assert isinstance(preset["description"], str) and preset["description"]


def test_every_preset_drives_build_pair_sample() -> None:
    def rows_for(indicator_id: str) -> list[dict]:
        if indicator_frequency(indicator_id) == "monthly":
            return monthly_rows(
                {f"2020-{month:02d}-01": 2.0 for month in range(1, 13)},
                indicator_id=indicator_id,
            )
        return annual_rows(
            indicator_id,
            "USA",
            range(2019, 2022),
            unit=indicator_unit(indicator_id),
        )

    settings = (
        "x_indicator",
        "y_indicator",
        "x_transform",
        "y_transform",
        "lag_steps",
        "mode",
        "aggregation",
    )
    for preset in PAIR_PRESETS:
        sample = build(
            rows_for(preset["x_indicator"]),
            rows_for(preset["y_indicator"]),
            **{key: preset[key] for key in settings},
        )
        for key in settings:
            assert getattr(sample, key) == preset[key]
        assert len(sample.points) >= 1
        assert sample.exclusions == () or all(
            e.reason in EXCLUSION_REASONS for e in sample.exclusions
        )


# --- purity: no UI imports, no mutation, reproducibility --------------------------


def test_module_source_has_no_streamlit_or_plotly_import() -> None:
    source = inspect.getsource(pairing_mod)
    for forbidden in (
        "import streamlit",
        "import plotly",
        "from streamlit",
        "from plotly",
    ):
        assert forbidden not in source


def test_public_api_does_not_mutate_inputs() -> None:
    x, y = policy_rows()
    # a stale duplicate X row and a newer NULL Y row exercise resolution
    x.append(
        obs(
            indicator_id="policy_rate",
            period="2024-01-01",
            value=99.0,
            unit="percent_per_annum",
            vintage="2020-01-01",
        )
    )
    y.append(
        obs(
            indicator_id="cpi_inflation",
            period="2024-01-01",
            value=None,
            missing_reason="wb_missing_value",
            unit="percent_per_year",
            vintage="2030-01-01",
        )
    )
    x_before, y_before = copy.deepcopy(x), copy.deepcopy(y)
    sample = build(
        x,
        y,
        x_indicator="policy_rate",
        y_indicator="cpi_inflation",
        aggregation="annual_mean",
    )
    aggregate_annual_mean(x)
    pair_export_csv(sample)
    pair_matrix_rows(sample)
    exclusion_rows(sample)
    assert x == x_before
    assert y == y_before


def test_build_reproducible_identical_inputs() -> None:
    x, y = phillips_rows()
    s1 = build(x, y)
    s2 = build(x, y)
    assert s1 == s2
    assert pair_export_csv(s1) == pair_export_csv(s2)
    assert pair_matrix_rows(s1) == pair_matrix_rows(s2)
    assert exclusion_rows(s1) == exclusion_rows(s2)


def test_build_input_order_independent_with_distinct_vintages() -> None:
    x = annual_rows("unemployment_rate", "USA", range(2019, 2022), unit="percent")
    y = annual_rows("cpi_inflation", "USA", range(2019, 2022), unit="percent_per_year")
    # a superseded duplicate: max vintage must win regardless of row order
    x.append(obs(period="2020-01-01", value=99.0, vintage="2020-01-01"))
    for i, row in enumerate(x):
        if row["vintage"] == "2026-09-10":
            row["vintage"] = f"2026-09-{i + 1:02d}"
    for i, row in enumerate(y):
        row["vintage"] = f"2026-08-{i + 1:02d}"
    s1 = build(x, y, lag_steps=1)
    s2 = build(list(reversed(x)), list(reversed(y)), lag_steps=1)
    assert s1 == s2
    assert pair_export_csv(s1) == pair_export_csv(s2)
    assert all(p.x_value != 99.0 for p in s1.points)
