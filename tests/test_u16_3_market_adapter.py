"""U16.3 second-feature proof: a TEST-ONLY fictional market adapter.

ALL DATA HERE IS FICTIONAL / SYNTHETIC / TEST-ONLY. The instrument
"TEST Equity Index" (symbol TSTX) does not exist; its sessions, the
non-trading date, the after-close release and the later revision below are
invented fixtures (evidence_label="synthetic"), never presented as observed
market data. NO network access happens anywhere in this module.

The proof: a second feature registers through the SAME boundary
(``FeatureRegistry.register``) with its own stable id, a capability subset,
its own loader and fallback - by ONLY calling register. No edit to the
Overview feature, the macro calculation, the navigation core or the database
schema is involved. Both features coexist; ``ordered()`` sorts by declared
order; a duplicate "overview" and an unsupported transform are still refused.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import datetime

import pytest

from macropulse.features import (
    KNOWN_CAPABILITIES,
    OVERVIEW_DESCRIPTOR,
    FeatureDescriptor,
    FeatureRegistry,
    FeatureResult,
    build_default_registry,
    load_overview,
)
from macropulse.views.overview import overview_cards

MARKET_FEATURE_ID = "market-test"

# --- the fictional instrument + its synthetic sessions ------------------------------

INSTRUMENT_NAME = "TEST Equity Index"
INSTRUMENT_SYMBOL = "TSTX"
CLOSE_HOUR_UTC = 16  # the fictional exchange closes at 16:00 UTC


def _session(date: str, close: float, vintage: str, released: str) -> dict:
    return {
        "symbol": INSTRUMENT_SYMBOL,
        "date": date,
        "close": close,
        "unit": "index_points",
        "vintage": vintage,
        "release_time": released,
        "retrieval_time": released,
        "evidence_label": "synthetic",
    }


# Two trading sessions; 2026-12-14 carries TWO vintages (a later revision).
# 2026-12-12/13 are a weekend - non-trading, never imputed.
SYNTHETIC_SESSIONS = [
    _session("2026-12-14", 100.0, "2026-12-14", "2026-12-14T21:05:00Z"),
    _session("2026-12-15", 101.5, "2026-12-15", "2026-12-15T21:03:00Z"),
    _session("2026-12-14", 100.25, "2026-12-16", "2026-12-16T21:10:00Z"),
]
NON_TRADING_DATES = ["2026-12-12", "2026-12-13"]


def fetch_test_market_sessions() -> list[dict]:
    """The minimal fictional adapter: pure, local, NO network. Returns copies
    of the synthetic session rows (the caller cannot mutate the fixture)."""
    return [dict(s) for s in SYNTHETIC_SESSIONS]


def load_market_test(
    sessions: list[dict],
    *,
    economy: str = "TEST",
    vintage_mode: str = "latest",
    data_version: str | None = None,
) -> FeatureResult:
    """Shape the fictional sessions into the SHARED result envelope.

    Latest vintage per date wins (the revision is explicit, never silent);
    non-trading dates are named in warnings + exclusions, never imputed.
    """
    best: dict[str, dict] = {}
    for s in sessions:
        current = best.get(s["date"])
        if current is None or s["vintage"] > current["vintage"]:
            best[s["date"]] = s
    ordered = [best[d] for d in sorted(best)]
    values: list[dict] = []
    provenance: list[dict] = []
    warnings: list[str] = []
    for i, s in enumerate(ordered):
        prior = ordered[i - 1] if i > 0 else None
        change = None if prior is None else round(s["close"] - prior["close"], 2)
        values.append(
            {
                "instrument": f"{INSTRUMENT_NAME} ({INSTRUMENT_SYMBOL})",
                "date": s["date"],
                "close": s["close"],
                "close_display": f"{s['close']:.2f}",
                "change": change,
                "prior_date": None if prior is None else prior["date"],
                "vintage": s["vintage"],
                "evidence_label": s["evidence_label"],
            }
        )
        provenance.append(
            {
                "symbol": s["symbol"],
                "date": s["date"],
                "vintage": s["vintage"],
                "release_time": s["release_time"],
                "evidence_label": s["evidence_label"],
            }
        )
    for date in NON_TRADING_DATES:
        warnings.append(f"{date}: no session (non-trading day) - never imputed.")
    for s in sessions:
        if best[s["date"]] is not s and s["vintage"] < best[s["date"]]["vintage"]:
            warnings.append(
                f"{s['date']} close {s['close']} revised to "
                f"{best[s['date']]['close']} in vintage {best[s['date']]['vintage']}."
            )
    latest = ordered[-1]
    text = (
        f"{INSTRUMENT_NAME} ({INSTRUMENT_SYMBOL}) - SYNTHETIC TEST DATA: "
        f"{latest['date']} close {latest['close']:.2f} index points, "
        f"vintage {latest['vintage']}, evidence {latest['evidence_label']}. "
        "Non-trading dates are named, never imputed."
    )
    return FeatureResult(
        feature_id=MARKET_FEATURE_ID,
        values=values,
        text_summary=text,
        units=["index points"],
        provenance=provenance,
        dates=[s["date"] for s in ordered],
        warnings=warnings,
        exclusions=list(NON_TRADING_DATES),
        parameters={
            "economy": economy,
            "vintage_mode": vintage_mode,
            "data_version": data_version,
            "instrument": INSTRUMENT_SYMBOL,
        },
    )


def market_fallback(sessions: list[dict], **_: object) -> str:
    """Component-free fallback: the same text summary, no rich components."""
    return load_market_test(sessions).text_summary


MARKET_TEST_DESCRIPTOR = FeatureDescriptor(
    id=MARKET_FEATURE_ID,
    nav_label="Market (test)",
    order=5,
    capabilities=frozenset({"headline_cards", "text_summary", "trend_charts"}),
    loader=load_market_test,
    fallback=market_fallback,
    default=False,
    widget_namespace="market-test",
)


# --- registration through the SAME boundary, by ONLY calling register ----------------


def test_second_feature_registers_by_only_calling_register() -> None:
    registry = build_default_registry()
    # ONE call - no edit to overview / macro / nav / schema is involved.
    returned = registry.register(MARKET_TEST_DESCRIPTOR)
    assert returned is MARKET_TEST_DESCRIPTOR
    assert registry.has("market-test")
    assert registry.get("market-test") is MARKET_TEST_DESCRIPTOR
    assert len(registry) == 2


def test_stable_id_and_capability_subset() -> None:
    assert MARKET_TEST_DESCRIPTOR.id == "market-test"
    assert MARKET_TEST_DESCRIPTOR.capabilities <= KNOWN_CAPABILITIES
    assert MARKET_TEST_DESCRIPTOR.capabilities == frozenset(
        {"headline_cards", "text_summary", "trend_charts"}
    )
    assert MARKET_TEST_DESCRIPTOR.default is False
    assert MARKET_TEST_DESCRIPTOR.widget_namespace == "market-test"
    assert (
        MARKET_TEST_DESCRIPTOR.widget_namespace != OVERVIEW_DESCRIPTOR.widget_namespace
    )
    result = MARKET_TEST_DESCRIPTOR.loader(fetch_test_market_sessions())
    assert result.feature_id == "market-test"


def test_both_features_coexist_and_ordered_sorts_by_order() -> None:
    registry = build_default_registry()
    registry.register(MARKET_TEST_DESCRIPTOR)
    assert registry.ids() == ("overview", "market-test")
    assert [d.id for d in registry.ordered()] == ["overview", "market-test"]
    # A FRESH registry with the REVERSED registration order proves ordered()
    # sorts by declared order, not by registration order.
    fresh = FeatureRegistry()
    fresh.register(MARKET_TEST_DESCRIPTOR)  # order 5, registered FIRST
    fresh.register(OVERVIEW_DESCRIPTOR)  # order 0, registered SECOND
    assert fresh.ids() == ("market-test", "overview")
    assert [d.id for d in fresh.ordered()] == ["overview", "market-test"]


def test_duplicate_overview_still_rejected_after_market_registration() -> None:
    registry = build_default_registry()
    registry.register(MARKET_TEST_DESCRIPTOR)
    with pytest.raises(ValueError, match="duplicate feature id 'overview'"):
        registry.register(OVERVIEW_DESCRIPTOR)
    with pytest.raises(ValueError, match="duplicate feature id 'market-test'"):
        registry.register(dataclasses.replace(MARKET_TEST_DESCRIPTOR, order=9))
    assert registry.ids() == ("overview", "market-test")


def test_unsupported_transform_rejected_for_market_feature() -> None:
    for transform in ("forecast", "interpolate"):
        registry = build_default_registry()
        descriptor = dataclasses.replace(
            MARKET_TEST_DESCRIPTOR,
            capabilities=MARKET_TEST_DESCRIPTOR.capabilities | {transform},
        )
        with pytest.raises(ValueError, match=transform):
            registry.register(descriptor)
        assert not registry.has("market-test")


def test_market_registration_leaves_overview_behavior_unchanged() -> None:
    registry = build_default_registry()
    registry.register(MARKET_TEST_DESCRIPTOR)
    # The Overview loader is still the pinned assembler envelope: a small
    # synthetic macro fixture stays byte-equal to overview_cards.
    rows = [
        {
            "indicator_id": "gdp_real_growth",
            "country_iso3": "USA",
            "period": "2025-01-01",
            "value": 4.1,
            "unit": "percent_per_year",
            "frequency": "annual",
            "seasonal_adjustment": "not_seasonally_adjusted",
            "source": {"system": "world_bank", "code": "NY.GDP.MKTP.KD.ZG"},
            "release_time": "2026-01-25T13:30:00Z",
            "retrieval_time": "2026-01-25T14:00:00Z",
            "vintage": "2026-01-25",
            "evidence_label": "synthetic",
            "quality_grade": "ungraded",
            "missing_reason": None,
        }
    ]
    meta = {"gdp_real_growth": {"name": "GDP growth (annual %)"}}
    result = registry.get("overview").loader(rows, meta, economy="USA")
    assert json.dumps(result.values, sort_keys=True) == json.dumps(
        overview_cards(rows, meta), sort_keys=True
    )
    assert registry.get("overview").loader is load_overview


# --- the fictional adapter's envelope: sessions, revision, non-trading ---------------


def test_loader_returns_shared_envelope_with_two_sessions() -> None:
    result = load_market_test(fetch_test_market_sessions(), data_version="test-v1")
    assert isinstance(result, FeatureResult)
    assert result.dates == ["2026-12-14", "2026-12-15"]
    assert len(result.values) == 2
    assert result.units == ["index points"]
    assert result.parameters == {
        "economy": "TEST",
        "vintage_mode": "latest",
        "data_version": "test-v1",
        "instrument": "TSTX",
    }
    assert "SYNTHETIC TEST DATA" in result.text_summary
    assert "TEST Equity Index (TSTX)" in result.text_summary
    # The adapter is pure: the fixture itself is never mutated.
    assert SYNTHETIC_SESSIONS[0]["close"] == 100.0


def test_later_revision_wins_and_is_named_not_silent() -> None:
    result = load_market_test(fetch_test_market_sessions())
    first = result.values[0]
    assert first["date"] == "2026-12-14"
    assert first["close"] == 100.25  # the 2026-12-16 revision, not 100.0
    assert first["vintage"] == "2026-12-16"
    assert any(
        "100.0 revised to 100.25 in vintage 2026-12-16" in w for w in result.warnings
    )
    second = result.values[1]
    assert second["change"] == 1.25  # 101.5 - 100.25, independently calculated
    assert second["prior_date"] == "2026-12-14"


def test_non_trading_date_named_never_imputed() -> None:
    result = load_market_test(fetch_test_market_sessions())
    assert result.exclusions == NON_TRADING_DATES
    for date in NON_TRADING_DATES:
        assert any(
            f"{date}: no session (non-trading day)" in w for w in result.warnings
        )
    assert all(v["date"] not in NON_TRADING_DATES for v in result.values)
    assert all(v["close"] is not None for v in result.values)


def test_after_close_release_travels_in_provenance() -> None:
    result = load_market_test(fetch_test_market_sessions())
    for p in result.provenance:
        released = datetime.fromisoformat(p["release_time"])
        assert released.hour >= CLOSE_HOUR_UTC  # released AFTER the 16:00 close
        assert p["evidence_label"] == "synthetic"
    assert result.provenance[-1]["release_time"] == "2026-12-15T21:03:00Z"


def test_market_fallback_is_component_free_text() -> None:
    sessions = fetch_test_market_sessions()
    text = MARKET_TEST_DESCRIPTOR.fallback(sessions, economy="TEST")
    assert isinstance(text, str)
    assert text == load_market_test(sessions).text_summary
    assert "101.50" in text
    assert "vintage" in text
