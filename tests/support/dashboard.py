"""Offline Streamlit AppTest fixtures shared by dashboard suites."""

from __future__ import annotations

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import macropulse.views.client as client_mod
import macropulse.views.fetch as fetch_mod
from macropulse.views.client import QueryServiceClient


@pytest.fixture
def dash_env(monkeypatch):
    """Disable cloud bootstrap, isolate caches and inject the test HTTP handler."""
    import macropulse.cloud_runtime as cr

    monkeypatch.setenv("MACROPULSE_API_URL", "http://test")
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    monkeypatch.setattr(cr, "boot", lambda: True)
    st.cache_data.clear()

    def install(handler) -> None:
        def versioned(request):
            response = handler(request)
            response.headers.setdefault("X-Dataset-Revision", "synthetic-v1")
            return response

        class MockClient(QueryServiceClient):
            def __init__(self, base_url: str = "http://test", **kw: object) -> None:
                super().__init__(
                    base_url, transport=httpx.MockTransport(versioned), **kw
                )

            @classmethod
            def from_env(cls, **kw: object) -> MockClient:
                return cls("http://test", **kw)

        monkeypatch.setattr(client_mod, "QueryServiceClient", MockClient)
        monkeypatch.setattr(fetch_mod, "QueryServiceClient", MockClient)

    yield install
    st.cache_data.clear()


@pytest.fixture
def provenance_env(dash_env, monkeypatch):
    """Run page-local checks without rebuilding five unrelated tabs on each rerun."""
    from macropulse.dashboard import navigation

    (page,) = (entry for entry in navigation.PAGES if entry[0] == "Provenance view")
    monkeypatch.setattr(navigation, "PAGES", (page,))
    return dash_env


def open_provenance(path: str, country: str, indicator: str) -> AppTest:
    """Select both independent controls in one rerun, with fresh state per test."""
    at = AppTest.from_file(path, default_timeout=60).run()
    assert not at.exception
    at.selectbox(key="provenance-country").set_value(country)
    at.selectbox(key="provenance-indicator").set_value(indicator).run()
    assert not at.exception
    return at
