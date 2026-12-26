"""U16.3 feature-registration boundary tests (Overview through the boundary).

All inputs are ISOLATED SYNTHETIC fixtures (evidence_label="synthetic",
never presented as observed). Expectations are independently calculated
from the fixture shapes, not read back from the code under test.

Layers covered:

1. PURITY: ``import macropulse.features`` in a FRESH subprocess leaves no
   streamlit / plotly module in sys.modules (the boundary is component-free
   at import, like views.overview).
2. IDENTITY: the stable id "overview", the default registry, the descriptor
   contract (order / default / widget_namespace / closed capabilities).
3. REGISTRATION GUARDS: duplicate id, empty / non-string id and unsupported
   capabilities/transforms ("forecast", "interpolate") are ValueError.
4. NO NEW DATA LOGIC: load_overview's values are BYTE-EQUAL to the pinned
   assembler (views.overview.overview_cards) and its text_summary equals
   overview_text_summary; units / provenance / dates / warnings / exclusions
   / parameters are projections of those cards. Unavailable series are named
   in warnings + exclusions, never imputed.
"""

from __future__ import annotations

import dataclasses
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from macropulse.catalog import CATALOG
from macropulse.features import (
    KNOWN_CAPABILITIES,
    OVERVIEW_DESCRIPTOR,
    OVERVIEW_FEATURE_ID,
    FeatureDescriptor,
    FeatureRegistry,
    FeatureResult,
    build_default_registry,
    load_overview,
    overview_fallback,
)
from macropulse.views.overview import (
    HEADLINE_INDICATORS,
    overview_cards,
    overview_text_summary,
)

# --- synthetic fixtures -------------------------------------------------------------

WB_GDP = {
    "system": "world_bank",
    "code": "NY.GDP.MKTP.KD.ZG",
    "role": "primary",
    "verified": "confirmed",
    "coverage": "synthetic fixture",
}
WB_CPI = {**WB_GDP, "code": "FP.CPI.TOTL.ZG"}
WB_UNEMP = {**WB_GDP, "code": "SL.UEM.TOTL.ZS"}
FRED_POLICY = {**WB_GDP, "system": "fred", "code": "FEDFUNDS"}


def obs(**overrides: object) -> dict:
    """One synthetic observation shaped like the service's ObservationOut."""
    base: dict[str, object] = {
        "indicator_id": "gdp_real_growth",
        "country_iso3": "USA",
        "period": "2025-01-01",
        "value": 4.1,
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": dict(WB_GDP),
        "release_time": "2026-01-25T13:30:00Z",
        "retrieval_time": "2026-01-25T14:00:00Z",
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


WIRE_INDICATORS = [
    {
        "indicator_id": "gdp_real_growth",
        "name": "GDP growth (annual %)",
        "unit": "percent_per_year",
        "frequency": "annual",
    },
    {
        "indicator_id": "cpi_inflation",
        "name": "Inflation, consumer prices (annual %)",
        "unit": "percent_per_year",
        "frequency": "annual",
    },
    {
        "indicator_id": "unemployment_rate",
        "name": "Unemployment, total (% of total labor force)",
        "unit": "percent",
        "frequency": "annual",
    },
    {
        "indicator_id": "policy_rate",
        "name": "Short-term policy rate",
        "unit": "percent_per_annum",
        "frequency": "monthly",
    },
]
INDICATOR_BY_ID = {i["indicator_id"]: i for i in WIRE_INDICATORS}
CATALOG_BY_ID = {i.indicator_id: i for i in CATALOG}


def usa_fixture() -> list[dict]:
    """USA-like synthetic rows: mixed annual/monthly dates, a NULL cpi tail,
    full-precision values (the boundary must not round or recompute them)."""
    return [
        obs(period="2024-01-01", value=3.9),
        obs(period="2025-01-01", value=2.16138195623856),
        obs(
            indicator_id="cpi_inflation",
            source=dict(WB_CPI),
            period="2023-01-01",
            value=2.0,
        ),
        obs(
            indicator_id="cpi_inflation",
            source=dict(WB_CPI),
            period="2024-01-01",
            value=2.5,
        ),
        obs(
            indicator_id="cpi_inflation",
            source=dict(WB_CPI),
            period="2025-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
        obs(
            indicator_id="unemployment_rate",
            unit="percent",
            source=dict(WB_UNEMP),
            period="2024-01-01",
            value=4.5,
        ),
        obs(
            indicator_id="unemployment_rate",
            unit="percent",
            source=dict(WB_UNEMP),
            period="2025-01-01",
            value=5.01675279604836,
        ),
        obs(
            indicator_id="policy_rate",
            unit="percent_per_annum",
            frequency="monthly",
            source=dict(FRED_POLICY),
            period="2026-07-01",
            value=3.63,
        ),
        obs(
            indicator_id="policy_rate",
            unit="percent_per_annum",
            frequency="monthly",
            source=dict(FRED_POLICY),
            period="2026-08-01",
            value=3.63,
        ),
    ]


def bra_fixture() -> list[dict]:
    """BRA-like synthetic rows: three series observed, NO policy_rate rows
    (the real catalog covers USA only) - the unavailable-card case."""
    rows: list[dict] = []
    for indicator_id, unit, source, values in [
        ("gdp_real_growth", "percent_per_year", WB_GDP, [(2024, 3.0), (2025, 2.0)]),
        ("cpi_inflation", "percent_per_year", WB_CPI, [(2024, 4.0), (2025, 5.0)]),
        ("unemployment_rate", "percent", WB_UNEMP, [(2024, 6.0), (2025, 5.5)]),
    ]:
        for year, value in values:
            rows.append(
                obs(
                    indicator_id=indicator_id,
                    country_iso3="BRA",
                    unit=unit,
                    source=dict(source),
                    period=f"{year}-01-01",
                    value=value,
                )
            )
    return rows


# --- 1. purity: a FRESH subprocess, no streamlit / plotly at import ------------------

_PURITY_PROBE = """
import sys
import macropulse.features
assert "macropulse.features" in sys.modules
bad = sorted(m for m in sys.modules if m.split(".")[0] in {"streamlit", "plotly"})
assert not bad, f"impure import: {bad}"
print("PURE")
"""


def test_features_import_is_pure_in_fresh_subprocess() -> None:
    src = str(Path(__file__).resolve().parents[1] / "src")
    proc = subprocess.run(
        [sys.executable, "-c", _PURITY_PROBE],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "PYTHONPATH": src},
    )
    assert proc.returncode == 0, proc.stderr
    assert "PURE" in proc.stdout


# --- 2. stable identity + descriptor contract ----------------------------------------


def test_overview_feature_id_is_stable() -> None:
    assert OVERVIEW_FEATURE_ID == "overview"
    assert OVERVIEW_DESCRIPTOR.id == "overview"


def test_default_registry_registers_overview_only() -> None:
    registry = build_default_registry()
    assert registry.ids() == ("overview",)
    assert len(registry) == 1
    assert registry.has("overview")
    assert not registry.has("market-test")
    assert registry.get("overview") is OVERVIEW_DESCRIPTOR
    assert registry.ordered() == (OVERVIEW_DESCRIPTOR,)
    with pytest.raises(KeyError):
        registry.get("not-registered")


def test_overview_descriptor_contract() -> None:
    d = OVERVIEW_DESCRIPTOR
    assert d.nav_label == "Overview"
    assert d.order == 0
    assert d.default is True
    assert d.widget_namespace == "overview"
    assert d.loader is load_overview
    assert d.fallback is overview_fallback
    assert d.capabilities <= KNOWN_CAPABILITIES
    assert {"headline_cards", "text_summary", "trend_charts"} <= d.capabilities


def test_descriptor_loader_returns_the_shared_envelope() -> None:
    result = OVERVIEW_DESCRIPTOR.loader(
        usa_fixture(),
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        vintage_mode="latest",
        data_version="test-v1",
    )
    assert isinstance(result, FeatureResult)
    assert result.feature_id == "overview"
    fallback = OVERVIEW_DESCRIPTOR.fallback(
        usa_fixture(), INDICATOR_BY_ID, CATALOG_BY_ID, economy="USA"
    )
    assert isinstance(fallback, str)
    assert fallback == result.text_summary


# --- 3. registration guards -----------------------------------------------------------


def test_register_rejects_duplicate_id() -> None:
    registry = build_default_registry()
    clone = dataclasses.replace(OVERVIEW_DESCRIPTOR, nav_label="Other")
    with pytest.raises(ValueError, match="duplicate feature id 'overview'"):
        registry.register(clone)
    assert registry.ids() == ("overview",)


def test_register_rejects_empty_or_non_string_id() -> None:
    for bad_id in ("", None, 123):
        registry = FeatureRegistry()
        descriptor = dataclasses.replace(OVERVIEW_DESCRIPTOR, id=bad_id)
        with pytest.raises(ValueError, match="non-empty string"):
            registry.register(descriptor)
        assert len(registry) == 0


def test_register_rejects_unsupported_capabilities() -> None:
    for transform in ("forecast", "interpolate"):
        registry = FeatureRegistry()
        descriptor = FeatureDescriptor(
            id="x-feature",
            nav_label="X",
            order=1,
            capabilities=frozenset({"headline_cards", transform}),
            loader=load_overview,
            fallback=overview_fallback,
        )
        with pytest.raises(ValueError, match=transform):
            registry.register(descriptor)
        assert not registry.has("x-feature")


def test_register_accepts_known_capability_subset() -> None:
    registry = FeatureRegistry()
    descriptor = FeatureDescriptor(
        id="subset-feature",
        nav_label="Subset",
        order=2,
        capabilities=frozenset({"headline_cards", "text_summary"}),
        loader=load_overview,
        fallback=overview_fallback,
        widget_namespace="subset",
    )
    assert registry.register(descriptor) is descriptor
    assert registry.ids() == ("subset-feature",)


# --- 4. the boundary adds NO data logic ------------------------------------------------


def test_load_overview_values_byte_equal_to_pinned_assembler() -> None:
    rows = usa_fixture()
    result = load_overview(
        rows, INDICATOR_BY_ID, CATALOG_BY_ID, economy="USA", data_version="test-v1"
    )
    cards = overview_cards(rows, INDICATOR_BY_ID, CATALOG_BY_ID)
    # BYTE-EQUAL: the envelope collects the assembler's decision, never a
    # recomputation (serialized comparison, not just dict equality).
    assert json.dumps(result.values, sort_keys=True) == json.dumps(
        cards, sort_keys=True
    )
    assert result.values == cards
    assert result.text_summary == overview_text_summary(cards)
    # Full precision survives the boundary (display rounding is the
    # assembler's, the raw value is untouched).
    assert result.values[0]["latest"]["value"] == 2.16138195623856
    assert result.values[0]["latest"]["value_display"] == "2.16"


def test_load_overview_envelope_projections() -> None:
    result = load_overview(
        usa_fixture(),
        INDICATOR_BY_ID,
        CATALOG_BY_ID,
        economy="USA",
        vintage_mode="latest",
        data_version="test-v1",
    )
    # Independently calculated from the fixture: latest observed periods are
    # gdp 2025, cpi 2024 (the 2025 NULL tail never wins), unemp 2025, policy
    # 2026-08; units are the sorted distinct display units of those cards.
    assert result.dates == ["2025-01-01", "2024-01-01", "2025-01-01", "2026-08-01"]
    assert result.units == ["%", "% per annum", "% per year"]
    assert result.warnings == []
    assert result.exclusions == []
    assert result.parameters == {
        "economy": "USA",
        "vintage_mode": "latest",
        "data_version": "test-v1",
    }
    assert [p["indicator_id"] for p in result.provenance] == list(HEADLINE_INDICATORS)
    for p in result.provenance:
        assert p["vintage"] == "2026-01-25"
        assert p["evidence_label"] == "synthetic"
        assert p["quality_grade"] == "ungraded"
    assert result.provenance[0]["source"] == "World Bank NY.GDP.MKTP.KD.ZG"
    assert result.provenance[3]["source"] == "FRED FEDFUNDS"


def test_load_overview_unavailable_series_named_never_imputed() -> None:
    result = load_overview(bra_fixture(), INDICATOR_BY_ID, CATALOG_BY_ID, economy="BRA")
    assert result.warnings == [
        (
            "Short-term policy rate: No observations served for this economy. "
            "The catalog covers USA only."
        )
    ]
    assert result.exclusions == ["policy_rate"]
    policy = result.values[3]
    assert policy["state"] == "unavailable"
    assert policy["latest"] is None  # never a placeholder figure
    assert policy["change"] is None
    # The three served series keep their own values; nothing is displaced.
    assert [c["indicator_id"] for c in result.values] == list(HEADLINE_INDICATORS)
    assert result.dates == ["2025-01-01", "2025-01-01", "2025-01-01"]
    assert result.units == ["%", "% per year"]
    assert [p["indicator_id"] for p in result.provenance] == [
        "gdp_real_growth",
        "cpi_inflation",
        "unemployment_rate",
    ]
    assert result.parameters["economy"] == "BRA"


def test_load_overview_all_missing_series_named_with_reason() -> None:
    # The other three headline series ARE served (one observed row each), so
    # policy_rate is the ONLY unavailable card: 8 served periods, all NULL.
    rows = [
        obs(period="2025-01-01", value=2.16),
        obs(
            indicator_id="cpi_inflation",
            source=dict(WB_CPI),
            period="2025-01-01",
            value=2.5,
        ),
        obs(
            indicator_id="unemployment_rate",
            unit="percent",
            source=dict(WB_UNEMP),
            period="2025-01-01",
            value=5.0,
        ),
    ] + [
        obs(
            indicator_id="policy_rate",
            unit="percent_per_annum",
            frequency="monthly",
            source=dict(FRED_POLICY),
            period=f"2026-{m:02d}-01",
            value=None,
            missing_reason="wb_missing_value",
        )
        for m in range(1, 9)
    ]
    result = load_overview(rows, INDICATOR_BY_ID, economy="USA")
    assert result.exclusions == ["policy_rate"]
    assert result.warnings == [
        (
            "Short-term policy rate: No observed value in the latest vintage: "
            "8 served periods, all missing (newest 2026-08-01: wb_missing_value)."
        )
    ]
    assert result.values[3]["latest"] is None
    assert "policy_rate" not in [p["indicator_id"] for p in result.provenance]


def test_load_overview_empty_selection_names_all_four() -> None:
    result = load_overview([], INDICATOR_BY_ID, economy="USA")
    assert len(result.values) == 4
    assert [c["indicator_id"] for c in result.values] == list(HEADLINE_INDICATORS)
    assert all(c["state"] == "unavailable" for c in result.values)
    assert result.exclusions == list(HEADLINE_INDICATORS)
    assert len(result.warnings) == 4
    assert result.units == []
    assert result.dates == []
    assert result.provenance == []
    assert result.text_summary.count("unavailable") == 4


def test_overview_fallback_is_component_free_and_matches_summary() -> None:
    rows = bra_fixture()
    text = overview_fallback(
        rows, INDICATOR_BY_ID, CATALOG_BY_ID, economy="BRA", vintage_mode="latest"
    )
    assert text == overview_text_summary(
        overview_cards(rows, INDICATOR_BY_ID, CATALOG_BY_ID)
    )
    assert "vintage" in text
    assert "**Short-term policy rate** — unavailable" in text
    assert "Nothing is imputed or zero-filled." in text
