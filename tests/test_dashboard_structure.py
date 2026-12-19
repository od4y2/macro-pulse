"""Exercise the UI boundaries independently of the six-page app or a live service."""

from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from macropulse.analysis import research
from macropulse.dashboard import cases, navigation
from macropulse.dashboard.state import open_comparison, select_profile
from macropulse.features.research_cases import CaseQuery
from macropulse.views.client import QueryServiceError

APP = """
from datetime import date
from macropulse.dashboard.context import DashboardContext
from macropulse.views.client import QueryServiceClient
ctx = DashboardContext(QueryServiceClient("http://test"), date(2025, 1, 1),
                       "continuous_segments", {}, {}, {}, {}, "")
"""


def test_handoff_does_not_overwrite_unrelated_state():
    state = {"country-profile-peer": "CHN", "overview-economy": "BRA"}
    select_profile(state, "USA")
    open_comparison(state, "USA", "CHN", "unemployment_rate")
    select_profile(state, "USA")
    assert state["country-profile-compare-active"]
    select_profile(state, "CHN")
    assert state == {
        "comparison-countries": ["USA", "CHN"],
        "comparison-indicator": "unemployment_rate",
        "country-profile-last-economy": "CHN",
        "overview-economy": "BRA",
    }


def test_failed_tab_does_not_hide_following_tabs(monkeypatch):
    def failed(ctx):
        raise QueryServiceError("synthetic failure")

    following = Mock()
    monkeypatch.setattr(navigation, "PAGES", (("A", failed), ("B", following)))
    at = AppTest.from_string(
        APP
        + """
from macropulse.dashboard.navigation import render_pages
render_pages(ctx)
"""
    ).run()
    assert not at.exception
    assert len(at.error) == 1
    following.assert_called_once()


def test_database_diagnostics_are_explicit(monkeypatch):
    probe = Mock(return_value={"alias": "synthetic"})
    monkeypatch.setattr("macropulse.ops.db_sentinel.configured_sentinel", probe)
    at = AppTest.from_string("""
from macropulse.dashboard.provenance import _database_diagnostics
_database_diagnostics()
""").run()
    assert not at.exception
    probe.assert_not_called()
    at.button(key="database-sentinel-check").click().run()
    assert not at.exception
    probe.assert_called_once_with()


@pytest.mark.parametrize(
    "case_id",
    ["phillips_curve", "rates_inflation", "us_china_gdp", "policymakers_knew"],
)
def test_case_uses_declared_queries_and_one_calculation(monkeypatch, case_id):
    """Use synthetic series. Two fits for a single case would break this check."""
    descriptor = cases.CASE_REGISTRY.get(case_id)
    calls = []
    fit = Mock(wraps=research.fit_sample)
    monkeypatch.setattr(research, "fit_sample", fit)

    def served(url, indicator_id, country, *, vintage_mode):
        calls.append(CaseQuery(indicator_id, country, vintage_mode))
        rates = indicator_id == "policy_rate"
        vintage = indicator_id == "gdp_real_level_usa"
        return [
            {
                "indicator_id": indicator_id,
                "country_iso3": iso3,
                "period": f"{year}-{month:02d}-01",
                "value": float(year - 2000 + month),
                "unit": "percent",
                "frequency": "monthly"
                if rates
                else "quarterly"
                if vintage
                else "annual",
                "source": {"system": "fred", "code": "TEST", "role": "primary"},
                "vintage": day,
                "release_time": day + "T00:00:00Z",
                "retrieval_time": "2025-01-01T00:00:00Z",
                "evidence_label": "synthetic",
                "quality_grade": "ungraded",
                "missing_reason": None,
            }
            for iso3 in (["USA", "CHN"] if case_id == "us_china_gdp" else ["USA"])
            for year in range(2019, 2024)
            for month in (range(1, 13) if rates else [1])
            for day in (["2024-03-01", "2024-04-01"] if vintage else ["2024-04-01"])
        ]

    monkeypatch.setattr(cases, "fetch_observations", served)
    at = AppTest.from_string(
        APP
        + f"""
from macropulse.dashboard.cases import _render_research_case
_render_research_case(ctx, {case_id!r})
""",
        default_timeout=15,
    ).run()
    assert not at.exception
    assert tuple(calls) == descriptor.queries
    if "scatter_fit" in descriptor.capabilities:
        fit.assert_called_once()
        assert len(at.get("plotly_chart")) == 1
    else:
        fit.assert_not_called()


def test_case_with_cleared_cutoff_waits_for_reset(monkeypatch):
    monkeypatch.setattr(cases, "fetch_observations", lambda *a, **k: [])
    at = AppTest.from_string(
        APP
        + """
from macropulse.dashboard.cases import _render_research_case
_render_research_case(ctx, "policymakers_knew")
"""
    ).run()
    assert not at.exception
    ns = "research-case-policymakers_knew"
    at.date_input(key=f"{ns}-cutoff").set_value(None).run()
    assert not at.exception
    assert any("Select a knowledge cutoff" in info.value for info in at.info)
    assert not any("Knowledge cutoff:" in item.value for item in at.caption)
    at.button(key=f"{ns}-reset").click().run()
    assert not at.exception
    assert at.date_input(key=f"{ns}-cutoff").value is not None
    assert any("Knowledge cutoff:" in item.value for item in at.caption)
