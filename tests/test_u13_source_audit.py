"""Tests for the U13 source-audit tooling (unit U13).

Deterministic: httpx.MockTransport only, never the network, no paid calls,
no DB writes. Covers the plan's required failure categories - missing key,
access refusal (permanent, attempt 1), rate limit and network (bounded
retries), empty history, expected sparse survey shape, WB pagination
semantics - plus the probe's pure classifiers and parsers (vintage dates,
BIS SDMX-JSON 2.0 sample). The live measurements themselves are recorded in
evidence/U13/; these tests pin the TOOLING's classification contract.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import httpx
import pytest

from macropulse.connectors.base import ConnectorError, RetryableFetchError
from macropulse.connectors.fred import FredConnector, parse_fred_observations
from macropulse.connectors.worldbank import (
    WorldBankConnector,
    parse_worldbank_observations,
)
from macropulse.ops.retry import fetch_with_retries

# The probe script reuses scripts/audit_sources.py's env loader, so scripts/
# must be importable exactly as when the probe runs as a script.
_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import u13_source_probe as probe


def _transport(handler) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


def _status_transport(status: int, counter: list[int]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        counter.append(1)
        return httpx.Response(status, text="{}")

    return _transport(handler)


# --- Category classifiers (pure) ---------------------------------------------


@pytest.mark.parametrize(
    ("status", "category"),
    [
        (200, "ok"),
        (401, "auth_refused"),
        (403, "auth_refused"),
        (429, "rate_limited"),
        (400, "http_error"),
        (404, "http_error"),
        (500, "http_error"),
        (503, "http_error"),
    ],
)
def test_http_status_categories(status: int, category: str) -> None:
    assert probe.classify_http_status(status) == category


@pytest.mark.parametrize(
    ("exc", "category"),
    [
        (httpx.ConnectError("connection refused"), "network"),
        (httpx.ReadTimeout("timed out"), "network"),
        (json.JSONDecodeError("Expecting value", "<truncated>", 0), "parse_error"),
        (ConnectorError("GDPC1: HTTP 401 from FRED"), "auth_refused"),
        (ConnectorError("NY.GDP.MKTP.KN: HTTP 403 from World Bank"), "auth_refused"),
        (RetryableFetchError("GDPC1: HTTP 429 from FRED"), "rate_limited"),
        (RetryableFetchError("X: HTTP 503 from World Bank"), "http_error"),
        (ConnectorError("GDPC1: FRED error: Invalid API key value"), "auth_refused"),
        (ConnectorError("unexpected response shape"), "parse_error"),
        (ValueError("something else"), "unknown_error"),
    ],
)
def test_connector_error_categories(exc: Exception, category: str) -> None:
    assert probe.classify_connector_error(exc) == category


def test_probe_categories_cover_the_plans_separate_reporting() -> None:
    # Plan §02: missing config / auth / network / no-vintage /
    # missing-release-evidence must be reported SEPARATELY.
    required = {
        "missing_config",
        "auth_refused",
        "network",
        "no_vintage_evidence",
        "missing_release_evidence",
        "rate_limited",
        "empty_history",
    }
    assert required <= set(probe.PROBE_CATEGORIES)


# --- Access refusal: permanent, fails on attempt 1 ----------------------------


@pytest.mark.parametrize("status", [401, 403])
def test_fred_auth_refusal_is_permanent_attempt_one(status: int) -> None:
    calls: list[int] = []
    sleeps: list[float] = []
    conn = FredConnector(api_key="test-key", transport=_status_transport(status, calls))
    with pytest.raises(ConnectorError) as excinfo:
        fetch_with_retries(lambda: conn.fetch_series("GDPC1"), sleep=sleeps.append)
    assert not isinstance(excinfo.value, RetryableFetchError)
    assert len(calls) == 1  # no retry on an auth refusal
    assert sleeps == []
    assert probe.classify_connector_error(excinfo.value) == "auth_refused"


@pytest.mark.parametrize("status", [401, 403])
def test_worldbank_auth_refusal_is_permanent_attempt_one(status: int) -> None:
    calls: list[int] = []
    sleeps: list[float] = []
    conn = WorldBankConnector(transport=_status_transport(status, calls))
    with pytest.raises(ConnectorError) as excinfo:
        fetch_with_retries(
            lambda: conn.fetch_indicator("NY.GDP.MKTP.KN", "USA"), sleep=sleeps.append
        )
    assert not isinstance(excinfo.value, RetryableFetchError)
    assert len(calls) == 1
    assert sleeps == []
    assert probe.classify_connector_error(excinfo.value) == "auth_refused"


# --- Rate limit / network: retryable, bounded ---------------------------------


def test_fred_429_is_rate_limited_and_retries_are_bounded() -> None:
    calls: list[int] = []
    sleeps: list[float] = []
    conn = FredConnector(api_key="test-key", transport=_status_transport(429, calls))
    with pytest.raises(RetryableFetchError) as excinfo:
        fetch_with_retries(lambda: conn.fetch_series("GDPC1"), sleep=sleeps.append)
    assert len(calls) == 3  # max_attempts=3, then surface honestly
    assert sleeps == [1.0, 2.0]  # documented backoff, injectable sleep
    assert probe.classify_connector_error(excinfo.value) == "rate_limited"


def test_transport_failure_is_network_and_retries_are_bounded() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        raise httpx.ConnectError("connection refused")

    conn = FredConnector(api_key="test-key", transport=_transport(handler))
    with pytest.raises(httpx.ConnectError) as excinfo:
        fetch_with_retries(lambda: conn.fetch_series("GDPC1"), sleep=lambda _: None)
    assert len(calls) == 3
    assert probe.classify_connector_error(excinfo.value) == "network"


# --- Missing key / bad key -----------------------------------------------------


def test_missing_key_reports_missing_config_without_network(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("FRED_API_KEY", raising=False)

    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("network/connector constructed without a key")

    monkeypatch.setattr(probe, "FredConnector", forbidden)
    monkeypatch.setattr(httpx, "Client", forbidden)
    probe.probe_fred()
    out = capsys.readouterr().out
    assert "fred_api_key_present: False" in out
    assert "category: missing_config" in out


def test_fred_bad_key_error_message_is_auth_refused() -> None:
    # FRED signals a bad key in the error_message payload; the parser
    # surfaces it and the classifier reports auth_refused (not missing data).
    payload = json.dumps({"error_message": "Invalid API key value. Check your key."})
    with pytest.raises(ConnectorError) as excinfo:
        parse_fred_observations(payload, "GDPC1")
    assert probe.classify_connector_error(excinfo.value) == "auth_refused"


def test_fred_http_400_bad_key_status_path_is_permanent() -> None:
    # The live bad-key response is HTTP 400: the connector raises before
    # parsing, so the STATUS path classifies http_error (permanent, attempt
    # 1) while the payload path above classifies auth_refused. Both are
    # distinct from missing data; neither is retried.
    calls: list[int] = []
    body = json.dumps({"error_code": 400, "error_message": "Invalid API key value."})

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(400, text=body)

    conn = FredConnector(api_key="bad-key", transport=_transport(handler))
    with pytest.raises(ConnectorError) as excinfo:
        fetch_with_retries(lambda: conn.fetch_series("GDPC1"), sleep=lambda _: None)
    assert not isinstance(excinfo.value, RetryableFetchError)
    assert len(calls) == 1
    assert probe.classify_connector_error(excinfo.value) == "http_error"


# --- Vintage evidence ----------------------------------------------------------


def test_parse_vintage_dates_sorted() -> None:
    payload = json.dumps({"vintage_dates": ["2026-11-25", "1991-12-04", "2025-12-23"]})
    assert probe.parse_vintage_dates(payload) == [
        date(1991, 12, 4),
        date(2025, 12, 23),
        date(2026, 11, 25),
    ]


def test_empty_vintage_list_is_no_vintage_evidence_not_success() -> None:
    assert probe.parse_vintage_dates('{"vintage_dates": []}') == []
    assert "no_vintage_evidence" in probe.PROBE_CATEGORIES


def test_vintage_dates_error_message_raises() -> None:
    with pytest.raises(ConnectorError, match="FRED error"):
        probe.parse_vintage_dates('{"error_message": "series does not exist"}')


def test_vintage_dates_missing_list_raises() -> None:
    with pytest.raises(ConnectorError, match="vintage_dates"):
        probe.parse_vintage_dates("{}")


# --- Empty history and expected sparse survey ----------------------------------


def test_fred_empty_history_is_valid_empty_result() -> None:
    payload = json.dumps(
        {
            "realtime_start": "2026-01-01",
            "realtime_end": "9999-12-31",
            "observations": [],
        }
    )
    conn = FredConnector(
        api_key="test-key",
        transport=_transport(lambda request: httpx.Response(200, text=payload)),
    )
    series = conn.fetch_series("GDPC1")
    assert series.points == ()
    assert series.evidence_label == "real"  # empty history is not a failure


def test_worldbank_empty_rows_is_valid_empty_result() -> None:
    payload = json.dumps([{"page": 1, "pages": 1, "per_page": 5, "total": 0}, None])
    conn = WorldBankConnector(
        transport=_transport(lambda request: httpx.Response(200, text=payload))
    )
    series = conn.fetch_indicator("NY.GDP.MKTP.KN", "USA")
    assert series.points == ()


def test_sparse_findex_survey_shape_is_expected_not_failure() -> None:
    # account_ownership_pct: values only at Findex waves 2011/2014/2017/
    # 2021/2024; every other year is an explicit source-null, never dropped
    # and never zero-filled (plan: sparse survey is the EXPECTED shape).
    waves = {2011, 2014, 2017, 2021, 2024}
    rows = [
        {"date": str(y), "value": 50.0 + y % 7 if y in waves else None}
        for y in range(2011, 2025)
    ]
    payload = json.dumps(
        [{"page": 1, "pages": 1, "per_page": 50, "total": len(rows)}, rows]
    )
    points = parse_worldbank_observations(payload, "FX.OWN.TOTL.ZS")
    assert len(points) == 14
    valid = [p for p in points if p.value is not None]
    assert {p.period.year for p in valid} == waves
    missing = [p for p in points if p.value is None]
    assert len(missing) == 9
    assert all(p.missing_reason == "wb_missing_value" for p in missing)


# --- World Bank pagination semantics -------------------------------------------


def _wb_page_payload(page: int, years: list[int], total: int, per_page: int) -> str:
    pages = -(-total // per_page)
    rows = [{"date": str(y), "value": float(y)} for y in years]
    return json.dumps(
        [
            {
                "page": page,
                "pages": pages,
                "per_page": per_page,
                "total": total,
                "lastupdated": "2026-11-11",
            },
            rows,
        ]
    )


def test_wb_pagination_metadata_parsed() -> None:
    meta = probe.parse_wb_pagination(_wb_page_payload(1, [2025, 2024], 66, 10))
    assert meta == {
        "page": 1,
        "pages": 7,
        "per_page": 10,
        "total": 66,
        "lastupdated": "2026-11-11",
    }


def test_wb_small_page_pagination_semantics() -> None:
    # Mirrors the live probe: per_page=10 over total=66 -> pages=7; page 1
    # holds the NEWEST years, page 2 continues strictly older (U03 lesson:
    # never conclude coverage from page 1).
    p1 = _wb_page_payload(1, list(range(2025, 2015, -1)), 66, 10)
    p2 = _wb_page_payload(2, list(range(2015, 2005, -1)), 66, 10)
    m1, m2 = probe.parse_wb_pagination(p1), probe.parse_wb_pagination(p2)
    y1 = [int(r["date"]) for r in json.loads(p1)[1]]
    y2 = [int(r["date"]) for r in json.loads(p2)[1]]
    assert len(y1) == m1["per_page"]
    assert not (set(y1) & set(y2))  # disjoint
    assert min(y2) < min(y1)  # page 2 continues after page 1
    assert m1["pages"] == m2["pages"] == -(-m1["total"] // m1["per_page"]) == 7


def test_wb_message_block_raises() -> None:
    payload = json.dumps([{"message": [{"id": "120", "value": "Invalid value"}]}])
    with pytest.raises(ConnectorError, match="World Bank error"):
        probe.parse_wb_pagination(payload)


def test_wb_non_list_response_raises() -> None:
    with pytest.raises(ConnectorError, match="metadata"):
        probe.parse_wb_pagination("{}")


# --- BIS SDMX-JSON 2.0 sample parser --------------------------------------------


def _bis_sample_doc() -> dict:
    return {
        "data": {
            "structure": {
                "dimensions": {
                    "series": [
                        {"id": "FREQ", "values": [{"id": "M"}]},
                        {"id": "REF_AREA", "values": [{"id": "US"}, {"id": "XM"}]},
                    ],
                    "observation": [
                        {
                            "id": "TIME_PERIOD",
                            "values": [
                                {"id": "2024-01"},
                                {"id": "2024-02"},
                                {"id": "2024-03"},
                            ],
                        },
                    ],
                },
                "attributes": {
                    "series": [
                        {
                            "id": "COMPILATION",
                            "values": [
                                {"name": "mid-point of the Federal Reserve target rate"}
                            ],
                        },
                        {"id": "DECIMALS", "values": [{"id": "4"}]},
                    ],
                    "observation": [],
                },
            },
            "dataSets": [
                {
                    "series": {
                        "0:0": {
                            "attributes": [0, 0],
                            "observations": {"0": [5.375], "1": [5.375], "2": [5.375]},
                        },
                        "0:1": {"attributes": [None, 0], "observations": {"0": [4.5]}},
                    }
                },
            ],
        }
    }


def test_parse_bis_sample_resolves_dims_obs_attributes() -> None:
    parsed = probe.parse_bis_sample(_bis_sample_doc())
    assert parsed["n_series"] == 2
    us = parsed["series"]["0:0"]
    assert us["dims"] == {"FREQ": "M", "REF_AREA": "US"}
    assert us["obs"] == {"2024-01": 5.375, "2024-02": 5.375, "2024-03": 5.375}
    assert (
        us["attributes"]["COMPILATION"]
        == "mid-point of the Federal Reserve target rate"
    )
    assert us["attributes"]["DECIMALS"] == "4"
    # A None attribute index must not invent a value.
    assert "COMPILATION" not in parsed["series"]["0:1"]["attributes"]
    assert parsed["series"]["0:1"]["dims"]["REF_AREA"] == "XM"


def test_parse_bis_sample_empty_series() -> None:
    doc = _bis_sample_doc()
    doc["data"]["dataSets"][0]["series"] = {}
    parsed = probe.parse_bis_sample(doc)
    assert parsed == {"n_series": 0, "series": {}}
