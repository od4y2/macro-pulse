"""U14 headless dashboard wiring (AppTest.from_file, mocked synthetic service).

Verifies the provenance-tab U14 integration over a GDPC1-shaped synthetic
fixture: the confirmed-release marks table, the three-point before-release /
first-release / revision comparison (verified exact delta), the explicitly
labeled ARCHIVE VIEW (stored-vintage visibility, NOT public release) and the
release-evidence expander. A no-confirmed control selection proves the honest
archive-only state (CONFIRMED_RELEASE_NOTE absent, marks "unavailable").

All data is SYNTHETIC (evidence_label="synthetic"); no live API, no DB, no
credentials. The real-data acceptance is scripts/u14_acceptance.py (main runs
it post-import). The engine math itself is pinned in test_u14_vintage_archive.py.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import macropulse.views.client as client_mod
import macropulse.views.fetch as fetch_mod
from macropulse.views.client import QueryServiceClient
from macropulse.views.labels import (
    ARCHIVE_VIEW_NOTE,
    CONFIRMED_RELEASE_NOTE,
    FIRST_RELEASE_MARKS_NOTE,
    SAME_VALUE_NOTE,
    THREE_POINT_NOTE,
)

DASHBOARD = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")

INDICATOR = "gdp_real_level_usa"
UNIT = "billions_chained_2017_usd_saar"
# One fixed import instant; confirmed releases carry the vintage DATE at
# midnight UTC (release_time != retrieval_time -> the U10 engine treats them
# as confirmed). Never a real retrieval stamp.
IMPORT_INSTANT = "2026-12-16T10:00:00Z"


def _gdpc1_obs(**overrides: object) -> dict:
    base: dict[str, object] = {
        "indicator_id": INDICATOR,
        "country_iso3": "USA",
        "period": "2024-01-01",
        "value": 22768.866,
        "unit": UNIT,
        "frequency": "quarterly",
        "seasonal_adjustment": "seasonally_adjusted",
        "source": {
            "system": "fred",
            "code": "GDPC1",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": "2024-04-25T00:00:00Z",
        "retrieval_time": IMPORT_INSTANT,
        "vintage": "2024-04-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def _confirmed(vintage: str, period: str, value: float) -> dict:
    return _gdpc1_obs(
        period=period,
        vintage=vintage,
        value=value,
        release_time=f"{vintage}T00:00:00Z",
        retrieval_time=IMPORT_INSTANT,
    )


def gdpc1_chain() -> list[dict]:
    """Two quarters with genuine revisions; 2024Q1 mirrors the probed real
    chain (advance 22768.866 -> second 22749.846, a same-value republication,
    then a later revision) so the three-point delta is exactly -19.020."""
    return [
        # 2023Q1: a genuine upward revision (the default three-point period).
        _confirmed("2023-04-27", "2023-01-01", 22000.0),
        _confirmed("2023-05-25", "2023-01-01", 22100.0),
        # 2024Q1: advance -> second (DOWNWARD) -> same-value -> later revision.
        _confirmed("2024-04-25", "2024-01-01", 22768.866),
        _confirmed("2024-05-30", "2024-01-01", 22749.846),
        _confirmed("2024-06-27", "2024-01-01", 22749.846),
        _confirmed("2026-11-25", "2024-01-01", 23115.975),
    ]


def no_confirmed_rows() -> list[dict]:
    """A single-vintage selection whose release_time IS the retrieval proxy
    (equal stamps -> no confirmed public release -> archive-only)."""
    return [
        _gdpc1_obs(
            period="2024-01-01",
            vintage="2026-12-16",
            value=23115.975,
            release_time=IMPORT_INSTANT,
            retrieval_time=IMPORT_INSTANT,
        )
    ]


def _handler(rows: list[dict], indicator_id: str = INDICATOR):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/health":
            return httpx.Response(200, json={"status": "ok", "data_mode": "database"})
        if path == "/countries":
            r = httpx.Response(200, json=[{"iso3": "USA", "name": "United States"}])
            r.headers["X-Total-Count"] = "1"
            return r
        if path == "/indicators":
            r = httpx.Response(
                200,
                json=[
                    {
                        "indicator_id": indicator_id,
                        "name": "Real GDP level (quarterly, chained 2017 dollars)",
                        "unit": UNIT,
                        "module": "traditional-indicators",
                        "frequency": "quarterly",
                        "seasonal_adjustment": "seasonally_adjusted",
                        "fallback_status": "primary-only",
                    }
                ],
            )
            r.headers["X-Total-Count"] = "1"
            return r
        if path == "/observations":
            r = httpx.Response(200, json=rows)
            r.headers["X-Total-Count"] = str(len(rows))
            return r
        return httpx.Response(404, text="not found")

    return handler


@pytest.fixture
def dash_env(monkeypatch):
    """No-op the cloud bootstrap and install a mocked service (U02 pattern)."""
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


def _caption_text(at: AppTest) -> str:
    return "\n".join(c.value or "" for c in at.caption)


def _info_text(at: AppTest) -> str:
    return "\n".join(i.value or "" for i in at.info)


def _metric_value(at: AppTest, label: str) -> str | None:
    for m in at.metric:
        if m.label == label:
            return m.value
    return None


def _run_provenance(dash_env, rows: list[dict]) -> AppTest:
    dash_env(_handler(rows))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    # The provenance tab is rendered in the element tree regardless of the
    # active tab; select its indicator explicitly so the U14 section is driven.
    at.selectbox(key="provenance-country").select("USA").run()
    assert not at.exception
    return at


def test_u14_confirmed_release_section_renders(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    text = _caption_text(at)
    # The confirmed-release disclosure renders (this selection HAS confirmed
    # releases) alongside the always-on marks + archive-view notes.
    assert CONFIRMED_RELEASE_NOTE in text
    assert FIRST_RELEASE_MARKS_NOTE in text
    assert ARCHIVE_VIEW_NOTE in text
    assert THREE_POINT_NOTE in text
    # A same-value republication exists -> the separate annotation renders.
    assert SAME_VALUE_NOTE in text
    # The three-point period selectbox offers the multi-vintage periods and
    # defaults to the earliest genuine-revision period (2023Q1).
    tp = at.selectbox(key="provenance-threepoint-period")
    assert tp is not None
    assert list(tp.options) == ["2023-01-01", "2024-01-01"]
    assert tp.value == "2023-01-01"
    # The archive view has its OWN cutoff control (separate from replay).
    assert at.date_input(key="provenance-archive-cutoff") is not None
    # Default period 2023Q1: 22000.0 -> 22100.0, verified delta +100.000.
    assert (
        _metric_value(at, "Verified revision (first release → revision)") == "+100.000"
    )


def test_u14_three_point_2024q1_verified_exact_delta(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    at.selectbox(key="provenance-threepoint-period").select("2024-01-01").run()
    assert not at.exception
    # 2024Q1 advance 22768.866 -> second estimate 22749.846 = -19.020 exact.
    assert (
        _metric_value(at, "Verified revision (first release → revision)") == "-19.020"
    )
    assert THREE_POINT_NOTE in _caption_text(at)


def test_u14_archive_cutoff_before_first_vintage_excludes(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    # An archive cutoff before the earliest stored vintage (2023-04-27) makes
    # every period not_yet_visible -> the archive caption names excluded periods.
    at.date_input(key="provenance-archive-cutoff").set_value(date(2023, 4, 26)).run()
    assert not at.exception
    text = _caption_text(at)
    assert ARCHIVE_VIEW_NOTE in text
    assert "**Excluded**" in text
    # The archive view is explicitly NOT a public-availability claim.
    assert "not confirmed public availability" in text


def test_u14_no_confirmed_selection_is_archive_only(dash_env) -> None:
    at = _run_provenance(dash_env, no_confirmed_rows())
    text = _caption_text(at)
    # No confirmed release -> the confirmed-release disclosure is ABSENT.
    assert CONFIRMED_RELEASE_NOTE not in text
    # The marks + archive notes still render (honest archive-only state).
    assert FIRST_RELEASE_MARKS_NOTE in text
    assert ARCHIVE_VIEW_NOTE in text
    # Single vintage per period -> no three-point comparison selectbox.
    selectbox_keys = [getattr(s, "key", None) for s in at.selectbox]
    assert "provenance-threepoint-period" not in selectbox_keys
    # The release-evidence expander names the archive-only state.
    assert "No confirmed public release dates" in _info_text(at)
    # No verified-revision metric (nothing to verify).
    assert _metric_value(at, "Verified revision (first release → revision)") is None


def test_u14_same_value_note_absent_without_repetition(dash_env) -> None:
    # Only genuine value changes (no same-value republication) -> the
    # SAME_VALUE_NOTE annotation must NOT render.
    rows = [
        _confirmed("2024-04-25", "2024-01-01", 22768.866),
        _confirmed("2024-05-30", "2024-01-01", 22749.846),
    ]
    at = _run_provenance(dash_env, rows)
    text = _caption_text(at)
    assert SAME_VALUE_NOTE not in text
    assert CONFIRMED_RELEASE_NOTE in text
