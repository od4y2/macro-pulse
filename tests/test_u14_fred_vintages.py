"""U14 FRED ALFRED/release metadata connector tests (subagent B).

All live-mode behavior is exercised through an httpx.MockTransport - never
the network, never a real key. Covers parsing/dedupe/sort of vintage and
release dates, release identity, the live-only no-key refusal BEFORE any
request, http_error categories (429/5xx retryable), error_message bodies,
empty lists, and that the api key never appears in an error message.
"""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from macropulse.connectors.base import ConnectorError, RetryableFetchError
from macropulse.connectors.fred import FredConnector

# A clearly synthetic key (never a real credential); used only to assert it
# travels in the request and NEVER leaks into an error message.
KEY = "synthetic-u14-test-key"


def _conn(handler) -> FredConnector:
    return FredConnector(api_key=KEY, transport=httpx.MockTransport(handler))


def _json_handler(body: dict, captured: dict | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if captured is not None:
            captured["url"] = str(request.url)
            captured["params"] = dict(request.url.params)
        return httpx.Response(200, text=json.dumps(body))

    return handler


# --- vintage dates: parse / dedupe / sort ----------------------------------


def test_vintage_dates_parse_dedupe_sort() -> None:
    captured: dict = {}
    body = {
        "vintage_dates": [
            "2024-05-30",
            "2024-04-25",
            "2024-04-25",
            "2023-01-26",
        ]
    }
    conn = _conn(_json_handler(body, captured))
    result = conn.fetch_vintage_dates("GDPC1")
    assert result == [date(2023, 1, 26), date(2024, 4, 25), date(2024, 5, 30)]
    assert captured["url"].startswith(
        "https://api.stlouisfed.org/fred/series/vintagedates"
    )
    assert captured["params"]["series_id"] == "GDPC1"
    assert captured["params"]["sort_order"] == "asc"
    assert captured["params"]["limit"] == "10000"
    assert captured["params"]["file_type"] == "json"
    assert captured["params"]["api_key"] == KEY


def test_vintage_dates_realtime_window_sent() -> None:
    captured: dict = {}
    conn = _conn(_json_handler({"vintage_dates": []}, captured))
    conn.fetch_vintage_dates(
        "GDPC1",
        realtime_start=date(2023, 1, 1),
        realtime_end=date(2026, 12, 16),
    )
    assert captured["params"]["realtime_start"] == "2023-01-01"
    assert captured["params"]["realtime_end"] == "2026-12-16"


def test_vintage_dates_empty_list_valid() -> None:
    conn = _conn(_json_handler({"vintage_dates": []}))
    assert conn.fetch_vintage_dates("GDPC1") == []


# --- release dates: parse / dedupe / sort ----------------------------------


def test_release_dates_parse_dedupe_sort() -> None:
    captured: dict = {}
    body = {
        "release_dates": [
            {"release_id": 53, "date": "2024-05-30"},
            {"release_id": 53, "date": "2024-04-25"},
            {"release_id": 53, "date": "2024-04-25"},
        ]
    }
    conn = _conn(_json_handler(body, captured))
    result = conn.fetch_release_dates(
        53, realtime_start=date(2023, 1, 1), realtime_end=date(2026, 12, 16)
    )
    assert result == [date(2024, 4, 25), date(2024, 5, 30)]
    assert captured["url"].startswith("https://api.stlouisfed.org/fred/release/dates")
    assert captured["params"]["release_id"] == "53"
    assert captured["params"]["sort_order"] == "asc"
    assert captured["params"]["limit"] == "10000"


def test_release_dates_empty_list_valid() -> None:
    conn = _conn(_json_handler({"release_dates": []}))
    assert conn.fetch_release_dates(53) == []


# --- release identity -------------------------------------------------------


def test_series_release_identity() -> None:
    captured: dict = {}
    body = {
        "releases": [
            {
                "id": 53,
                "name": "Gross Domestic Product",
                "press_release": True,
                "link": "https://www.bea.gov/data/gdp/gross-domestic-product",
            }
        ]
    }
    conn = _conn(_json_handler(body, captured))
    result = conn.fetch_series_release("GDPC1")
    assert result == {
        "release_id": 53,
        "name": "Gross Domestic Product",
        "press_release": True,
        "link": "https://www.bea.gov/data/gdp/gross-domestic-product",
    }
    assert captured["url"].startswith("https://api.stlouisfed.org/fred/series/release")
    assert captured["params"]["series_id"] == "GDPC1"


def test_series_release_first_of_multiple() -> None:
    body = {
        "releases": [
            {"id": 53, "name": "GDP", "press_release": True, "link": None},
            {"id": 999, "name": "Other", "press_release": False, "link": "x"},
        ]
    }
    conn = _conn(_json_handler(body))
    assert conn.fetch_series_release("GDPC1")["release_id"] == 53


def test_series_release_link_absent_is_none() -> None:
    body = {"releases": [{"id": 53, "name": "GDP", "press_release": True}]}
    conn = _conn(_json_handler(body))
    assert conn.fetch_series_release("GDPC1")["link"] is None


def test_series_release_no_releases_raises() -> None:
    conn = _conn(_json_handler({"releases": []}))
    with pytest.raises(ConnectorError, match="no_release_evidence"):
        conn.fetch_series_release("GDPC1")


# --- live-only: no-key refusal BEFORE any request --------------------------


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.fetch_vintage_dates("GDPC1"),
        lambda c: c.fetch_release_dates(53),
        lambda c: c.fetch_series_release("GDPC1"),
    ],
)
def test_no_key_refused_before_any_request(call) -> None:
    hits = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        hits["n"] += 1
        return httpx.Response(200, text="{}")

    conn = FredConnector(api_key=None, transport=httpx.MockTransport(handler))
    assert conn.live is False
    with pytest.raises(ConnectorError, match="no_api_key"):
        call(conn)
    assert hits["n"] == 0  # refused before any request


# --- http_error categories --------------------------------------------------


@pytest.mark.parametrize(
    "status,exc_type",
    [
        (400, ConnectorError),
        (404, ConnectorError),
        (429, RetryableFetchError),
        (500, RetryableFetchError),
        (502, RetryableFetchError),
        (503, RetryableFetchError),
        (504, RetryableFetchError),
    ],
)
def test_vintage_dates_http_error_categories(status, exc_type) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, text="error")

    conn = _conn(handler)
    with pytest.raises(exc_type, match=f"HTTP {status}"):
        conn.fetch_vintage_dates("GDPC1")


def test_retryable_is_connector_error_subclass() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="rate limited")

    conn = _conn(handler)
    with pytest.raises(ConnectorError, match="HTTP 429"):
        conn.fetch_release_dates(53)


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.fetch_release_dates(53),
        lambda c: c.fetch_series_release("GDPC1"),
    ],
)
def test_other_methods_http_503_retryable(call) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="unavailable")

    conn = _conn(handler)
    with pytest.raises(RetryableFetchError, match="HTTP 503"):
        call(conn)


# --- error_message in a 200 body -------------------------------------------


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.fetch_vintage_dates("GDPC1"),
        lambda c: c.fetch_release_dates(53),
        lambda c: c.fetch_series_release("GDPC1"),
    ],
)
def test_error_message_body_raises(call) -> None:
    conn = _conn(_json_handler({"error_message": "The series does not exist."}))
    with pytest.raises(ConnectorError, match="does not exist"):
        call(conn)


# --- structural problems ----------------------------------------------------


def test_malformed_json_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>oops</html>")

    conn = _conn(handler)
    with pytest.raises(ConnectorError, match="not valid JSON"):
        conn.fetch_vintage_dates("GDPC1")


def test_missing_vintage_dates_list_raises() -> None:
    conn = _conn(_json_handler({}))
    with pytest.raises(ConnectorError, match="no vintage_dates list"):
        conn.fetch_vintage_dates("GDPC1")


def test_missing_release_dates_list_raises() -> None:
    conn = _conn(_json_handler({}))
    with pytest.raises(ConnectorError, match="no release_dates list"):
        conn.fetch_release_dates(53)


def test_missing_releases_list_raises() -> None:
    conn = _conn(_json_handler({}))
    with pytest.raises(ConnectorError, match="no releases list"):
        conn.fetch_series_release("GDPC1")


def test_malformed_vintage_date_entry_raises() -> None:
    conn = _conn(_json_handler({"vintage_dates": ["not-a-date"]}))
    with pytest.raises(ConnectorError, match="malformed vintage_dates entry"):
        conn.fetch_vintage_dates("GDPC1")


def test_malformed_release_dates_entry_raises() -> None:
    conn = _conn(_json_handler({"release_dates": [{"release_id": 53}]}))
    with pytest.raises(ConnectorError, match="malformed release_dates entry"):
        conn.fetch_release_dates(53)


def test_malformed_release_entry_raises() -> None:
    conn = _conn(_json_handler({"releases": [{"name": "GDP"}]}))
    with pytest.raises(ConnectorError, match="malformed release entry"):
        conn.fetch_series_release("GDPC1")


# --- argument validation ----------------------------------------------------


def test_empty_series_id_rejected() -> None:
    conn = _conn(_json_handler({"vintage_dates": []}))
    with pytest.raises(ConnectorError, match="series_id must be non-empty"):
        conn.fetch_vintage_dates("  ")


@pytest.mark.parametrize("bad_id", [0, -1, True])
def test_release_id_must_be_positive_int(bad_id) -> None:
    conn = _conn(_json_handler({"release_dates": []}))
    with pytest.raises(ConnectorError, match="positive integer"):
        conn.fetch_release_dates(bad_id)


# --- the key never leaks into an error message -----------------------------


@pytest.mark.parametrize(
    "body,status",
    [
        ({"error_message": "bad request"}, 200),
        ({"vintage_dates": ["not-a-date"]}, 200),
        ({}, 200),
        (None, 503),
        (None, 400),
    ],
)
def test_key_never_in_error_text(body, status) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        # The key IS sent in the request, but must never appear in an error.
        assert dict(request.url.params)["api_key"] == KEY
        text = "error" if body is None else json.dumps(body)
        return httpx.Response(status, text=text)

    conn = _conn(handler)
    with pytest.raises(ConnectorError) as excinfo:
        conn.fetch_vintage_dates("GDPC1")
    assert KEY not in str(excinfo.value)


def test_non_object_json_body_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="[1, 2, 3]")

    conn = _conn(handler)
    with pytest.raises(ConnectorError, match="not a JSON object"):
        conn.fetch_vintage_dates("GDPC1")
