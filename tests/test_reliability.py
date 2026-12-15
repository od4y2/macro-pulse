"""U02 reliability tests: first-visit text fallback, bounded retry, cache
contract, and headless dashboard rendering.

Synthetic fixtures ONLY (MockTransport payloads / AppTest panels) - never
written to the governed dev store; Neon untouched; FRED/LLM env unset.

Layers:
- pure text-summary builders test as data (normal / boundary / missing /
  invalid / empty), and their independence from rich components is pinned;
- the client's bounded retry tests against an ``httpx.MockTransport``
  (transient recovery, hard cap, query timeout, no POST/non-200 retry);
- the cache contract (hit, invalidation by every key dimension, failures
  never cached, paid never cached) tests via ``streamlit.testing.v1.AppTest``
  which provides a headless ScriptRunContext;
- the dashboard itself renders headlessly via ``AppTest.from_file`` with the
  cloud bootstrap no-op'd and the service mocked - including the
  duplicate-chart-ID regression and the service-failure recovery path.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import macropulse.views.client as client_mod
import macropulse.views.fetch as fetch_mod
from macropulse.views import summary
from macropulse.views.assembly import country_view_rows
from macropulse.views.client import QueryServiceClient, QueryServiceError

DASHBOARD = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")


# --- fixtures -----------------------------------------------------------------


def obs(**overrides: object) -> dict:
    """One observation shaped like the service's ObservationOut (synthetic)."""
    base: dict[str, object] = {
        "indicator_id": "gdp_real_growth",
        "country_iso3": "USA",
        "period": "2023-01-01",
        "value": 2.5,
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "varies",
        "source": {
            "system": "world_bank",
            "code": "NY.GDP.MKTP.KD.ZG",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "test",
        },
        "release_time": "2024-01-25T13:30:00Z",
        "retrieval_time": "2024-01-25T14:00:00Z",
        "vintage": "2024-01-25",
        "evidence_label": "real",
        "quality_grade": "official",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


META = {
    "gdp_real_growth": {"name": "GDP growth (annual %)", "unit": "percent_per_year"}
}


def _page(rows: list, total: int) -> httpx.Response:
    response = httpx.Response(200, json=rows)
    response.headers["X-Total-Count"] = str(total)
    return response


# --- text summary: independence from rich components --------------------------


def test_summary_module_does_not_import_streamlit_or_plotly() -> None:
    # The fallback must render without the JS component bundles; pin that the
    # module never imports streamlit/plotly (source-level, robust to other
    # tests having imported them).
    src = inspect.getsource(summary)
    assert "import streamlit" not in src
    assert "import plotly" not in src


# --- text summary: country view -----------------------------------------------


def test_country_summary_normal_full_precision_and_provenance() -> None:
    value = 2.93436322440155
    text = summary.country_text_summary(
        [obs(period="2022-01-01", value=1.9), obs(period="2023-01-01", value=value)],
        META,
    )
    assert "Real GDP growth" in text  # curated display name
    assert repr(value) in text  # full precision, never rounded
    assert "2023-01-01" in text  # latest observed period is the headline
    assert "vintage 2024-01-25" in text
    assert "evidence real" in text
    assert "official" in text
    assert "% per year" in text  # unit preserved


def test_country_summary_value_matches_table_exactly() -> None:
    value = 2.93436322440155
    observations = [obs(period="2023-01-01", value=value)]
    text = summary.country_text_summary(observations, META)
    table_value = country_view_rows(observations)[0]["value"]
    assert table_value in text  # text == table formatting (single source)


def test_country_summary_boundary_single_observation() -> None:
    text = summary.country_text_summary([obs()], META)
    assert "2.5" in text and "2023-01-01" in text


def test_country_summary_boundary_latest_period_missing_uses_latest_observed() -> None:
    # Latest period is a recorded gap; the headline is the latest OBSERVED
    # value, never the gap and never an invented number.
    text = summary.country_text_summary(
        [
            obs(period="2022-01-01", value=1.9),
            obs(period="2023-01-01", value=None, missing_reason="wb_missing_value"),
        ],
        META,
    )
    assert "1.9" in text and "2022-01-01" in text


def test_country_summary_missing_all_named_with_reason() -> None:
    text = summary.country_text_summary(
        [obs(value=None, missing_reason="wb_missing_value")], META
    )
    assert "no observed value" in text
    assert "wb_missing_value" in text


def test_country_summary_missing_without_reason_is_named_not_blank() -> None:
    text = summary.country_text_summary([obs(value=None, missing_reason=None)], META)
    assert "no reason recorded" in text


def test_country_summary_empty_input() -> None:
    assert (
        summary.country_text_summary([], META) == "No observations for this selection."
    )


def test_country_summary_invalid_unknown_indicator_falls_back_to_code() -> None:
    text = summary.country_text_summary([obs(indicator_id="mystery_code")], {})
    assert "mystery_code" in text  # never a guessed name


def test_country_summary_multiple_indicators_sorted() -> None:
    text = summary.country_text_summary(
        [obs(indicator_id="z_last"), obs(indicator_id="a_first")], {}
    )
    assert text.index("a_first") < text.index("z_last")


# --- text summary: comparison view --------------------------------------------


def test_comparison_summary_normal_and_missing_and_no_record() -> None:
    text = summary.comparison_text_summary(
        [
            obs(country_iso3="USA", value=2.5),
            obs(country_iso3="ZAF", value=None, missing_reason="gap"),
        ],
        ["USA", "ZAF", "JPN"],
        META,
    )
    assert "USA" in text and "2.5" in text
    assert "ZAF" in text and "no observed value" in text and "gap" in text
    assert "JPN" in text and "no record" in text  # country with no row at all


def test_comparison_summary_empty_input() -> None:
    assert (
        summary.comparison_text_summary([], ["USA"], META)
        == "No observations for this selection."
    )


# --- text summary: provenance view --------------------------------------------


def test_provenance_summary_counts_revisions() -> None:
    text = summary.provenance_text_summary(
        [
            obs(period="2023-01-01", value=2.5, vintage="2024-01-25"),
            obs(period="2023-01-01", value=2.9, vintage="2024-06-15"),
            obs(period="2022-01-01", value=1.9, vintage="2023-01-26"),
        ]
    )
    assert "Rows (all vintages): 3" in text
    assert "Distinct periods: 2" in text
    assert "revisions): 1" in text
    assert "newest vintage for their period: 2" in text


def test_provenance_summary_empty_input() -> None:
    assert "No observations" in summary.provenance_text_summary([])


# --- failure recovery message --------------------------------------------------


def test_failure_recovery_message_is_readable_and_bounded() -> None:
    msg = summary.failure_recovery_message(
        "http://127.0.0.1:8000",
        QueryServiceError("query service unreachable: timed out"),
    )
    assert "http://127.0.0.1:8000" in msg
    assert "timed out" in msg  # verbatim error, never a guessed cause
    assert "reload" in msg.lower() and "Retry" in msg
    assert "no automatic retry loop" in msg


# --- client: bounded retry -----------------------------------------------------


def test_client_retry_recovers_from_transient_transport_error() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("blip")
        return _page([{"iso3": "USA"}], 1)

    client = QueryServiceClient("http://test", transport=httpx.MockTransport(handler))
    assert client.countries() == [{"iso3": "USA"}]
    assert calls["n"] == 2  # one bounded retry, then success


def test_client_retry_hard_cap_on_query_timeout() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ReadTimeout("slow")

    client = QueryServiceClient("http://test", transport=httpx.MockTransport(handler))
    with pytest.raises(QueryServiceError, match="unreachable"):
        client.countries()
    assert calls["n"] == 2  # default retries=1 -> exactly two attempts, no loop


def test_client_retry_cap_is_configurable_and_bounded() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ConnectError("down")

    client = QueryServiceClient(
        "http://test", transport=httpx.MockTransport(handler), retries=2
    )
    with pytest.raises(QueryServiceError):
        client.countries()
    assert calls["n"] == 3  # retries=2 -> three attempts, hard cap


def test_client_no_retry_when_retries_zero() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ConnectError("down")

    client = QueryServiceClient(
        "http://test", transport=httpx.MockTransport(handler), retries=0
    )
    with pytest.raises(QueryServiceError):
        client.countries()
    assert calls["n"] == 1


def test_client_never_retries_paid_post() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ConnectError("down")

    client = QueryServiceClient("http://test", transport=httpx.MockTransport(handler))
    with pytest.raises(QueryServiceError):
        client.generate_briefing("USA")
    assert calls["n"] == 1  # a paid generation is one real call, never retried


def test_client_does_not_retry_non_200() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(500, text="boom")

    client = QueryServiceClient("http://test", transport=httpx.MockTransport(handler))
    with pytest.raises(QueryServiceError, match="HTTP 500"):
        client.health()
    assert calls["n"] == 1  # status errors surface immediately


def test_client_rejects_negative_retries() -> None:
    with pytest.raises(ValueError, match="retries"):
        QueryServiceClient(retries=-1)


# --- cache contract (AppTest provides a headless ScriptRunContext) -------------
#
# Module-level script functions: AppTest.from_function reads their source, so
# they must live in a real file and import what they use inside their bodies.


def _script_latest_usa() -> None:
    from macropulse.views import fetch

    fetch.fetch_observations("http://test", "gdp", "USA", vintage_mode="latest")


def _script_latest_zaf() -> None:
    from macropulse.views import fetch

    fetch.fetch_observations("http://test", "gdp", "ZAF", vintage_mode="latest")


def _script_all_usa() -> None:
    from macropulse.views import fetch

    fetch.fetch_observations("http://test", "gdp", "USA", vintage_mode="all")


def _script_other_version() -> None:
    from macropulse.views import fetch

    fetch.fetch_observations(
        "http://test", "gdp", "USA", vintage_mode="latest", data_version="other"
    )


@pytest.fixture
def cache_calls(monkeypatch):
    """Patch the fetch module's client with a counting mock; yield the counter."""
    state = {"calls": 0, "fail": False}

    def handler(request: httpx.Request) -> httpx.Response:
        state["calls"] += 1
        if state["fail"]:
            raise httpx.ConnectError("down")
        return _page([obs()], 1)

    class MockClient(QueryServiceClient):
        def __init__(self, base_url: str = "http://test", **kw: object) -> None:
            super().__init__(base_url, transport=httpx.MockTransport(handler), **kw)

    monkeypatch.setattr(fetch_mod, "QueryServiceClient", MockClient)
    st.cache_data.clear()
    yield state
    st.cache_data.clear()


def test_cache_hit_on_identical_query(cache_calls) -> None:
    at = AppTest.from_function(_script_latest_usa).run(timeout=30)
    assert not at.exception
    assert cache_calls["calls"] == 1
    at.run(timeout=30)
    assert cache_calls["calls"] == 1  # second identical read is a cache hit


def test_cache_invalidates_on_country_dimension(cache_calls) -> None:
    AppTest.from_function(_script_latest_usa).run(timeout=30)
    AppTest.from_function(_script_latest_zaf).run(timeout=30)
    assert cache_calls["calls"] == 2  # different country -> different key


def test_cache_invalidates_on_vintage_mode_dimension(cache_calls) -> None:
    AppTest.from_function(_script_latest_usa).run(timeout=30)
    AppTest.from_function(_script_all_usa).run(timeout=30)
    assert cache_calls["calls"] == 2  # latest vs all -> different key


def test_cache_invalidates_on_data_version_dimension(cache_calls) -> None:
    AppTest.from_function(_script_latest_usa).run(timeout=30)
    AppTest.from_function(_script_other_version).run(timeout=30)
    assert cache_calls["calls"] == 2  # data_version is a key dimension


def test_cache_never_stores_failures(cache_calls) -> None:
    cache_calls["fail"] = True
    a1 = AppTest.from_function(_script_latest_usa).run(timeout=30)
    n1 = cache_calls["calls"]
    assert a1.exception  # the failure surfaced
    a2 = AppTest.from_function(_script_latest_usa).run(timeout=30)
    n2 = cache_calls["calls"]
    assert a2.exception
    assert n2 > n1  # re-executed, NOT served from a cached failure


def test_fetch_observations_rejects_invalid_vintage_mode() -> None:
    with pytest.raises(ValueError, match="vintage_mode"):
        fetch_mod.fetch_observations("http://test", "gdp", "USA", vintage_mode="bogus")


def test_paid_generation_is_never_cached() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        calls["n"] += 1
        return httpx.Response(200, json={"id": calls["n"], "status": "completed"})

    client = QueryServiceClient("http://test", transport=httpx.MockTransport(handler))
    first = client.generate_briefing("USA")
    second = client.generate_briefing("USA")
    assert calls["n"] == 2  # every call is one real generation
    assert first["id"] != second["id"]  # never replayed from a cache


# --- headless dashboard rendering (AppTest.from_file) --------------------------


@pytest.fixture
def dash_env(monkeypatch):
    """No-op the cloud bootstrap and install a mocked service for the dashboard."""
    import macropulse.cloud_runtime as cr

    monkeypatch.setenv("MACROPULSE_API_URL", "http://test")
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    monkeypatch.setattr(cr, "boot", lambda: True)
    st.cache_data.clear()

    def install(handler) -> None:
        class MockClient(QueryServiceClient):
            def __init__(self, base_url: str = "http://test", **kw: object) -> None:
                super().__init__(base_url, transport=httpx.MockTransport(handler), **kw)

            @classmethod
            def from_env(cls, **kw: object) -> MockClient:
                return cls("http://test", **kw)

        monkeypatch.setattr(client_mod, "QueryServiceClient", MockClient)
        monkeypatch.setattr(fetch_mod, "QueryServiceClient", MockClient)

    yield install
    st.cache_data.clear()


def _panel_handler(identical: bool = False):
    """A small synthetic panel. ``identical`` serves the same observations for
    every query so the country and comparison figures collide (regression)."""
    usa = [obs(country_iso3="USA", period="2023-01-01", value=2.5)]
    multi = [
        obs(country_iso3="USA", period="2023-01-01", value=2.5),
        obs(country_iso3="BRA", period="2023-01-01", value=1.1),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/health":
            return httpx.Response(200, json={"status": "ok", "data_mode": "database"})
        if path == "/countries":
            return _page(
                [
                    {"iso3": "USA", "name": "United States"},
                    {"iso3": "BRA", "name": "Brazil"},
                ],
                2,
            )
        if path == "/indicators":
            return _page(
                [
                    {
                        "indicator_id": "gdp_real_growth",
                        "name": "GDP growth (annual %)",
                        "unit": "percent_per_year",
                        "module": "macro",
                        "frequency": "annual",
                        "seasonal_adjustment": "varies",
                        "fallback_status": "none",
                    }
                ],
                1,
            )
        if path == "/observations":
            return _page(usa if identical else multi, len(usa if identical else multi))
        return httpx.Response(404, text="not found")

    return handler


def test_dashboard_renders_text_summary_without_exception(dash_env) -> None:
    dash_env(_panel_handler())
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    # The component-free preamble renders in all three data tabs AND the
    # U04 Overview (as captions) - four caption summaries. U07's Research lab
    # is a fifth data surface, but its pair_text_summary EMBEDS the preamble in
    # the markdown summary (no separate caption), so the caption count stays 4.
    preamble = [c for c in at.caption if "Plain-text summary" in (c.value or "")]
    assert len(preamble) == 4
    assert any(
        (m.value or "").startswith(summary.SUMMARY_PREAMBLE)
        and "**Paired sample**" in m.value
        for m in at.markdown
    )
    # The headline value renders as native markdown (survives a bundle failure).
    assert any("Real GDP growth" in (m.value or "") for m in at.markdown)
    # U04: Overview is the entry point (first tab); U07 inserted "Research lab"
    # after Comparison view. The original five tabs keep their exact labels and
    # relative order - old navigation is preserved.
    assert [t.label for t in at.tabs] == [
        "Overview",
        "Country view",
        "Comparison view",
        "Research lab",
        "Provenance view",
        "AI briefing",
    ]


def test_dashboard_identical_country_and_comparison_figures_do_not_crash(
    dash_env,
) -> None:
    # Regression: with identical figures the two auto-ID'd plotly_chart elements
    # used to raise StreamlitDuplicateElementId. Explicit keys prevent it.
    dash_env(_panel_handler(identical=True))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception


def test_dashboard_service_failure_shows_recovery_path(dash_env) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    dash_env(handler)
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert at.error  # readable error context
    recovery = [m.value for m in at.markdown if "Recover" in (m.value or "")]
    assert recovery and "no automatic retry loop" in recovery[0]
    assert any(b.label == "Retry once" for b in at.button)  # bounded recovery
    assert len(at.tabs) == 0  # st.stop: nothing rendered against absent data
