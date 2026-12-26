"""U16.6 Country Profile — headless dashboard wiring (AppTest, main-owned).

Runs ``app/dashboard.py`` headlessly via ``streamlit.testing.v1.AppTest`` over an
ISOLATED SYNTHETIC panel (every served row ``evidence_label="synthetic"``). This
pins the UI WIRING of the structured Country Profile — the pure assembler's
contract is pinned independently by tests/test_u16_6_country_profile.py (Agent B,
50 fixture cases). Here every expectation is HAND-DERIVED from the served panel
rows and the pinned presentation helpers (``display_value`` / ``unit_display``),
never read back from the wiring under test.

The harness (MockTransport / dash_env / _panel_fixture / _panel_handler / _obs /
_fig / _caption_text) mirrors tests/test_research_lab.py. The Country tab is
``at.tabs[1]``; ``_flat`` (page-order depth-first walk, after test_overview.py)
scopes metric / caption / markdown assertions to that tab so the Overview and
Comparison tabs never leak into a profile assertion.

Acceptance pins (prompt U16_6): switch three countries atomically (no stale value
under a new name); a USA-only rate is named unavailable for a non-US economy with
its supported alternative; a survey-wave prior is the prior WAVE; the peer action
opens a same-indicator / same-economies / common-period comparison; no common
period and cross-currency levels are EXPLAINED (empty values, named alternative),
never fabricated; every registered economy boots with a coverage panel; a sparse
survey is named Missing when absent.
"""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest
from test_overview import _flat
from test_research_lab import (
    ACCOUNT,
    COUNTRY_NAMES,
    DASHBOARD,
    GDP,
    PANEL_COUNTRIES,
    PANEL_INDICATORS,
    _caption_text,
    _chart_keys,
    _fig,
    _info_text,
    _obs,
    _panel_fixture,
    _panel_handler,
    _panel_rows,
)
from test_research_lab import dash_env as _u07_dash_env  # noqa: F401  (pytest fixture)

from macropulse.briefing.prose import display_value
from macropulse.views.naming import unit_display
from macropulse.views.summary import SUMMARY_PREAMBLE


@pytest.fixture
def dash_env(request):
    """Reuse the U07 synthetic-panel environment verbatim (no drift)."""
    return request.getfixturevalue("_u07_dash_env")


# --- page-order helpers scoped to the Country tab (at.tabs[1]) -----------------


def _country_elements(at: AppTest, kind: str) -> list:
    return [e for e in _flat(at.tabs[1]) if getattr(e, "type", None) == kind]


def _country_metrics(at: AppTest) -> dict[str, str]:
    return {e.label: e.value for e in _country_elements(at, "metric")}


def _country_text(at: AppTest, kind: str) -> str:
    return "\n".join(e.value or "" for e in _country_elements(at, kind))


def _boot(dash_env, rows=None, indicators=None, countries=None):
    """Boot the dashboard over a (default or custom) synthetic panel."""
    default_rows, default_countries, default_indicators = _panel_fixture()
    rows = default_rows if rows is None else rows
    countries = default_countries if countries is None else countries
    indicators = default_indicators if indicators is None else indicators
    counts: dict = {}
    dash_env(_panel_handler(rows, countries, indicators, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    return at


def _set_country(at: AppTest, iso3: str) -> AppTest:
    return at.selectbox(key="country-view-economy").set_value(iso3).run()


# --- the dated snapshot: sections, native fallback first, raw latest value -----


def test_profile_snapshot_sections_fallback_first_and_raw_value(dash_env) -> None:
    at = _boot(dash_env)
    at = _set_country(at, "USA")
    assert not at.exception
    md = _country_text(at, "markdown")
    # The five profile sections render in order (output / prices / labour /
    # monetary / structural), each a markdown header.
    for label in ("Output", "Prices", "Labour", "Monetary", "Structural"):
        assert f"##### {label}" in md
    # The component-free native fallback (the profile text summary) precedes the
    # rich snapshot cards. The Country tab keeps exactly ONE standalone
    # SUMMARY_PREAMBLE caption — rendered by the preserved detailed view (the
    # app-wide count-of-4 invariant); the profile reuses it, never adds a second.
    seq = list(_flat(at.tabs[1]))
    summary_idx = next(
        i
        for i, e in enumerate(seq)
        if getattr(e, "type", None) == "markdown" and "profile as of" in (e.value or "")
    )
    first_metric_idx = next(
        i for i, e in enumerate(seq) if getattr(e, "type", None) == "metric"
    )
    assert summary_idx < first_metric_idx
    assert (
        len(
            [e for e in _country_elements(at, "caption") if e.value == SUMMARY_PREAMBLE]
        )
        == 1
    )
    # The dated-snapshot finding names the economy and reconciles with the panel.
    assert "United States (USA) profile as of" in md
    assert "Sections share no single reference date" in _country_text(at, "caption")
    # THE raw reconciliation: USA real GDP growth 2024 = 2.8 (hand-known panel
    # value), rendered through the pinned display helpers — not a rounded guess.
    metrics = _country_metrics(at)
    assert (
        metrics["Real GDP growth"]
        == f"{display_value(2.8)} {unit_display('percent_per_year')}"
    )
    assert (
        metrics["Unemployment rate"]
        == f"{display_value(4.0)} {unit_display('percent')}"
    )
    # Annual 2024 data is stale against the 2026 as-of: named, never hidden.
    assert "Stale —" in _country_text(at, "caption")


# --- atomic country switch: no previous value under a new name -----------------


def test_profile_atomic_country_switch_no_value_leak(dash_env) -> None:
    at = _boot(dash_env)
    gdp_label = "Real GDP growth"
    usa = f"{display_value(GDP['USA'][2024])} {unit_display('percent_per_year')}"
    chn = f"{display_value(GDP['CHN'][2024])} {unit_display('percent_per_year')}"
    bra = f"{display_value(GDP['BRA'][2024])} {unit_display('percent_per_year')}"
    # Three distinct economies carry three distinct latest values (2.8 / 5 / 3).
    assert len({usa, chn, bra}) == 3
    at = _set_country(at, "USA")
    assert _country_metrics(at)[gdp_label] == usa
    at = _set_country(at, "CHN")
    assert not at.exception
    assert _country_metrics(at)[gdp_label] == chn
    assert "China (CHN) profile as of" in _country_text(at, "markdown")
    at = _set_country(at, "BRA")
    assert not at.exception
    assert _country_metrics(at)[gdp_label] == bra
    # Returning to USA restores USA's value exactly (no CHN/BRA residue).
    at = _set_country(at, "USA")
    assert not at.exception
    assert _country_metrics(at)[gdp_label] == usa


# --- a USA-only rate is named unavailable for a non-US economy -----------------


def test_profile_usa_only_rate_unavailable_named_for_non_us(dash_env) -> None:
    at = _boot(dash_env)
    at = _set_country(at, "CHN")
    assert not at.exception
    metrics = _country_metrics(at)
    # policy_rate (FRED FEDFUNDS) is USA-only: an explicit Unavailable card, not
    # a fabricated figure and not silently dropped.
    assert metrics["Short-term policy rate"] == "Unavailable"
    captions = _country_text(at, "caption")
    assert "covers the USA only" in captions
    assert "policy_rate_international" in captions


# --- a survey-wave prior is the prior WAVE, not the prior calendar year --------


def test_profile_survey_wave_prior_is_prior_wave(dash_env) -> None:
    at = _boot(dash_env)
    at = _set_country(at, "USA")
    assert not at.exception
    label = "Account ownership (financial or mobile-money)"
    # USA account waves: 2021 = 95.0, 2024 = 97.0 (hand-known panel values).
    assert _country_metrics(at)[label] == (
        f"{display_value(ACCOUNT['USA'][2024])} {unit_display('percent_of_adults')}"
    )
    captions = _country_text(at, "caption")
    # The comparable change is against the prior WAVE (2021), labelled as such.
    assert "prior wave" in captions
    assert "2021-01-01" in captions
    assert "2024-01-01" in captions


# --- the peer action opens a same-basis comparison at the common period --------


def test_profile_peer_handoff_common_period_comparison(dash_env) -> None:
    at = _boot(dash_env)
    at = _set_country(at, "USA")
    at = at.selectbox(key="country-profile-peer").set_value("CHN").run()
    at = (
        at.selectbox(key="country-profile-compare-indicator")
        .set_value("gdp_real_growth")
        .run()
    )
    at = at.button(key="country-profile-compare").click().run()
    assert not at.exception
    # The handoff pre-seeds the full Comparison tab (same indicator + economies).
    assert at.session_state["comparison-countries"] == ["USA", "CHN"]
    assert at.session_state["comparison-indicator"] == "gdp_real_growth"
    # The inline same-basis comparison draws BOTH economies at the common 2024
    # date: USA = 2.8, CHN = 5.0 (raw panel values, never zero-filled).
    assert "country-profile-comparison-chart" in _chart_keys(at)
    fig = _fig(at, "country-profile-comparison-chart")
    bar = fig["data"][0]
    assert list(bar["x"]) == ["USA", "CHN"]
    assert list(bar["y"]) == [GDP["USA"][2024], GDP["CHN"][2024]]
    assert "Same basis for both economies at 2024-01-01" in _caption_text(at)


# --- no common period is EXPLAINED with a supported alternative (no chart) -----


def test_profile_no_common_period_explained_not_fabricated(dash_env) -> None:
    # Disjoint cpi_inflation: USA 2022/2023 vs CHN 2024/2025 (no shared year).
    # gdp_real_growth shares 2024 so the guard can name a concrete alternative.
    rows = [
        _obs("cpi_inflation", "USA", "2022-01-01", 8.0),
        _obs("cpi_inflation", "USA", "2023-01-01", 4.1),
        _obs("cpi_inflation", "CHN", "2024-01-01", 0.5),
        _obs("cpi_inflation", "CHN", "2025-01-01", 0.8),
        _obs("gdp_real_growth", "USA", "2024-01-01", 2.8),
        _obs("gdp_real_growth", "CHN", "2024-01-01", 5.0),
    ]
    indicators = [
        ind
        for ind in PANEL_INDICATORS
        if ind["indicator_id"] in ("cpi_inflation", "gdp_real_growth")
    ]
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in ("USA", "CHN")]
    at = _boot(dash_env, rows=rows, indicators=indicators, countries=countries)
    at = _set_country(at, "USA")
    at = at.selectbox(key="country-profile-peer").set_value("CHN").run()
    at = (
        at.selectbox(key="country-profile-compare-indicator")
        .set_value("cpi_inflation")
        .run()
    )
    at = at.button(key="country-profile-compare").click().run()
    assert not at.exception
    info = _info_text(at)
    assert "no common observed period for USA and CHN" in info
    assert "Supported alternative: gdp_real_growth" in info
    # No comparison figure is drawn for a refused (no-common-period) comparison.
    assert "country-profile-comparison-chart" not in _chart_keys(at)


# --- cross-currency GDP levels are refused as size, with a named alternative ---


def _lcu_row(country: str, period: str, value: float) -> dict:
    row = _obs("gdp_real_growth", country, period, value)
    row["indicator_id"] = "gdp_real_level"
    row["unit"] = "constant_local_currency"
    return row


def test_profile_cross_currency_level_refused_with_alternative(dash_env) -> None:
    rows = [
        _lcu_row("USA", "2024-01-01", 2.0e13),
        _lcu_row("CHN", "2024-01-01", 1.0e14),
        _obs("gdp_real_growth", "USA", "2024-01-01", 2.8),
        _obs("gdp_real_growth", "CHN", "2024-01-01", 5.0),
    ]
    lcu_ind = {
        "indicator_id": "gdp_real_level",
        "name": "Real GDP level (constant LCU)",
        "unit": "constant_local_currency",
        "module": "synthetic",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "fallback_status": "primary-and-fallback",
    }
    indicators = [
        ind for ind in PANEL_INDICATORS if ind["indicator_id"] == "gdp_real_growth"
    ] + [lcu_ind]
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in ("USA", "CHN")]
    at = _boot(dash_env, rows=rows, indicators=indicators, countries=countries)
    at = _set_country(at, "USA")
    at = at.selectbox(key="country-profile-peer").set_value("CHN").run()
    at = (
        at.selectbox(key="country-profile-compare-indicator")
        .set_value("gdp_real_level")
        .run()
    )
    at = at.button(key="country-profile-compare").click().run()
    assert not at.exception
    info = _info_text(at)
    assert "constant-LCU level" in info
    assert "gdp_real_growth" in info
    assert "INDEXED" in info
    # A raw cross-currency size comparison is never drawn.
    assert "country-profile-comparison-chart" not in _chart_keys(at)


# --- every registered economy boots with a coverage panel ----------------------


@pytest.mark.parametrize("iso3", PANEL_COUNTRIES)
def test_profile_every_registered_economy_boots_with_coverage(dash_env, iso3) -> None:
    at = _boot(dash_env)
    at = _set_country(at, iso3)
    assert not at.exception
    assert f"#### {iso3} — {COUNTRY_NAMES[iso3]}" in _country_text(at, "markdown")
    expander_labels = {e.label for e in at.expander}
    assert "Coverage — observed vs named gaps" in expander_labels
    assert "Evidence — provenance per indicator" in expander_labels
    # The snapshot container renders at least one served indicator card.
    assert _country_metrics(at)


# --- a sparse survey is named Missing when absent (never imputed) --------------


def test_profile_sparse_survey_named_missing_when_absent(dash_env) -> None:
    # Remove every ZAF account-ownership wave: the indicator is registered but
    # unserved for ZAF, so its card must name Missing (not a fabricated figure).
    rows = [
        r
        for r in _panel_rows()
        if not (
            r["country_iso3"] == "ZAF" and r["indicator_id"] == "account_ownership_pct"
        )
    ]
    at = _boot(dash_env, rows=rows)
    at = _set_country(at, "ZAF")
    assert not at.exception
    label = "Account ownership (financial or mobile-money)"
    assert _country_metrics(at)[label] == "Missing"
    # A served economy still shows its real value (the gap is economy-specific).
    at = _set_country(at, "USA")
    assert _country_metrics(at)[label] == (
        f"{display_value(ACCOUNT['USA'][2024])} {unit_display('percent_of_adults')}"
    )
