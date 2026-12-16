"""Tests for the BIS WS_CBPOL connector (unit U15). Deterministic: MockTransport only.

Fixtures are ISOLATED SYNTHETIC SDMX-JSON 2.0 documents shaped exactly like the
live responses verified by scripts/u15_bis_probe.py (data.structure SINGULAR,
series keyed freqIdx:areaIdx, observations timeIdx:[value, attrIdx...],
codelist items under 'codes'). Expectations are independent literals, never
derived from the module under test. No network, no DB.
"""

from __future__ import annotations

import copy
import json
from datetime import date

import httpx
import pytest

from macropulse.connectors.base import ConnectorError, RetryableFetchError
from macropulse.connectors.bis import (
    BIS_DATAFLOW,
    BIS_MISSING_REASON,
    ISO3_TO_REF_AREA,
    BisConnector,
    bis_period_to_date,
    parse_bis_codelist,
    parse_bis_data,
    select_bis_series,
)
from macropulse.ops.retry import RetryPolicy, fetch_with_retries, retryable

# --- synthetic SDMX-JSON 2.0 fixture builder ---------------------------------

AREAS = ["US", "CN", "DE", "XM"]
FREQS = ["M", "D"]
PERIODS = ["2024-01", "2024-02", "2024-03"]

US_COMPILATION = (
    "From 19 Dec 1985 onwards: mid-point of the Federal Reserve target rate; "
    "from 1 Jul 1954 to 18 Dec 1985: US Fed Funds effective rate."
)
US_TITLE = " Central bank policy rates - United States - Monthly - End of period"


def _payload(
    series: list[dict],
    periods: list[str] | None = None,
    areas: list[str] | None = None,
    freqs: list[str] | None = None,
) -> str:
    """Build a spec-shaped 2.0 data document.

    Each series spec: {"freq", "area", "observations": {period: value},
    "attributes": {attr_id: text}}. Attribute values are deduplicated into
    the structure lists; observations carry one OBS_STATUS index ("Normal
    value"), exactly like the live responses.
    """
    periods = periods if periods is not None else PERIODS
    areas = areas if areas is not None else AREAS
    freqs = freqs if freqs is not None else FREQS
    attr_ids = ["TITLE", "COMPILATION", "SOURCE_REF", "DECIMALS"]
    attr_values: dict[str, list] = {a: [] for a in attr_ids}

    def attr_idx(attr: str, text: str) -> int:
        vals = attr_values[attr]
        for i, v in enumerate(vals):
            if v["name"] == text:
                return i
        vals.append({"id": text, "name": text})
        return len(vals) - 1

    ds_series: dict[str, dict] = {}
    for s in series:
        key = f"{freqs.index(s['freq'])}:{areas.index(s['area'])}"
        attrs = [attr_idx(a, s.get("attributes", {}).get(a, "")) for a in attr_ids]
        obs = {}
        for p, v in s.get("observations", {}).items():
            obs[str(periods.index(p))] = [v, 0]
        ds_series[key] = {"attributes": attrs, "observations": obs}
    doc = {
        "data": {
            "dataSets": [{"series": ds_series}],
            "structure": {
                "dimensions": {
                    "series": [
                        {"id": "FREQ", "values": [{"id": f} for f in freqs]},
                        {
                            "id": "REF_AREA",
                            "values": [{"id": a, "name": a} for a in areas],
                        },
                    ],
                    "observation": [
                        {"id": "TIME_PERIOD", "values": [{"id": p} for p in periods]}
                    ],
                },
                "attributes": {
                    "series": [{"id": a, "values": attr_values[a]} for a in attr_ids],
                    "observation": [
                        {
                            "id": "OBS_STATUS",
                            "values": [{"id": "A", "name": "Normal value"}],
                        }
                    ],
                },
            },
        }
    }
    return json.dumps(doc)


def _us_series(observations: dict | None = None, area: str = "US") -> dict:
    return {
        "freq": "M",
        "area": area,
        "observations": observations
        if observations is not None
        else {"2024-01": 5.375, "2024-02": 5.375, "2024-03": 5.375},
        "attributes": {
            "TITLE": US_TITLE,
            "COMPILATION": US_COMPILATION,
            "SOURCE_REF": "US Federal Reserve System",
            "DECIMALS": "4",
        },
    }


def _connector(handler) -> BisConnector:
    return BisConnector(transport=httpx.MockTransport(handler))


def _ok_handler(payload: str):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=payload)

    return handler


# --- parsing: normal cases ----------------------------------------------------


def test_parse_monthly_points_and_identity() -> None:
    payload = _payload([_us_series()])
    series = _connector(_ok_handler(payload)).fetch_policy_rate("USA")
    assert series.system == "bis"
    assert series.series_id == "WS_CBPOL"
    assert series.country_iso3 == "USA"
    assert series.evidence_label == "real"
    assert [p.period for p in series.points] == [
        date(2024, 1, 1),
        date(2024, 2, 1),
        date(2024, 3, 1),
    ]
    assert [p.value for p in series.points] == [5.375, 5.375, 5.375]
    assert all(p.missing_reason is None for p in series.points)
    # Snapshot semantics: every vintage is the retrieval date, never the period.
    assert all(p.vintage == series.retrieval_time.date() for p in series.points)
    assert series.raw_payload == payload  # exact provider response preserved


def test_points_sorted_by_period() -> None:
    payload = _payload([_us_series({"2024-03": 4.0, "2024-01": 2.0, "2024-02": 3.0})])
    series = _connector(_ok_handler(payload)).fetch_policy_rate("USA")
    assert [p.period for p in series.points] == [
        date(2024, 1, 1),
        date(2024, 2, 1),
        date(2024, 3, 1),
    ]
    assert [p.value for p in series.points] == [2.0, 3.0, 4.0]


def test_null_observation_is_explicit_missing_never_zero() -> None:
    payload = _payload([_us_series({"2024-01": 5.0, "2024-02": None, "2024-03": 4.5})])
    series = _connector(_ok_handler(payload)).fetch_policy_rate("USA")
    assert series.points[1].value is None
    assert series.points[1].missing_reason == BIS_MISSING_REASON == "bis_missing_value"
    # Missingness never drops or zeroes the neighbours.
    assert series.points[0].value == 5.0
    assert series.points[2].value == 4.5
    assert len(series.points) == 3


def test_empty_observations_yield_empty_points() -> None:
    payload = _payload([_us_series({})])
    series = _connector(_ok_handler(payload)).fetch_policy_rate("USA")
    assert series.points == ()


def test_daily_frequency_periods_are_days() -> None:
    payload = _payload(
        [
            {
                "freq": "D",
                "area": "US",
                "observations": {"2024-01-02": 5.0, "2024-01-03": 5.1},
                "attributes": {},
            }
        ],
        periods=["2024-01-02", "2024-01-03"],
    )
    series = _connector(_ok_handler(payload)).fetch_policy_rate("USA", frequency="D")
    assert [p.period for p in series.points] == [date(2024, 1, 2), date(2024, 1, 3)]


def test_period_to_date_rules() -> None:
    assert bis_period_to_date("2024-01", "M") == date(2024, 1, 1)
    assert bis_period_to_date("2024-01-15", "D") == date(2024, 1, 15)
    with pytest.raises(ConnectorError, match="malformed period"):
        bis_period_to_date("2024-13", "M")
    with pytest.raises(ConnectorError, match="malformed period"):
        bis_period_to_date("202401", "M")
    with pytest.raises(ConnectorError, match="must be YYYY-MM"):
        bis_period_to_date("2024-01-15", "M")
    with pytest.raises(ConnectorError, match="must be YYYY-MM-DD"):
        bis_period_to_date("2024-01", "D")


def test_observation_attributes_parsed() -> None:
    entries = parse_bis_data(_payload([_us_series()]))
    assert (
        entries[0]["observation_attributes"]["OBS_STATUS"]["2024-01"] == "Normal value"
    )
    assert entries[0]["dimensions"] == {"FREQ": "M", "REF_AREA": "US"}


# --- request shape: brackets, params, headers ---------------------------------


def test_brackets_percent_encoded_and_headers() -> None:
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["accept"] = request.headers["Accept"]
        return httpx.Response(200, text=_payload([_us_series()]))

    _connector(handler).fetch_policy_rate("USA")
    assert "/data/dataflow/BIS/WS_CBPOL/1.0" in captured["url"]
    assert "c%5BREF_AREA%5D=US" in captured["url"]
    assert "c%5BFREQ%5D=M" in captured["url"]
    assert "c[REF_AREA]" not in captured["url"]  # literal brackets -> Tomcat 400
    assert "format=sdmx-json" in captured["url"]
    assert captured["accept"] == "application/json"


def test_period_window_passed_through() -> None:
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        return httpx.Response(200, text=_payload([_us_series()]))

    _connector(handler).fetch_policy_rate(
        "USA", start_period="2024-01", end_period="2024-03"
    )
    assert "startPeriod=2024-01" in captured["url"]
    assert "endPeriod=2024-03" in captured["url"]


@pytest.mark.parametrize(
    ("iso3", "area"),
    [
        ("USA", "US"),
        ("CHN", "CN"),
        ("JPN", "JP"),
        ("DEU", "DE"),
        ("GBR", "GB"),
        ("IND", "IN"),
        ("BRA", "BR"),
        ("KOR", "KR"),
        ("ZAF", "ZA"),
        ("MEX", "MX"),
    ],
)
def test_iso3_to_ref_area_mapping(iso3: str, area: str) -> None:
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        return httpx.Response(200, text=_payload([_us_series(area=area)], areas=[area]))

    series = _connector(handler).fetch_policy_rate(iso3)
    assert series.country_iso3 == iso3
    assert f"c%5BREF_AREA%5D={area}" in captured["url"]


def test_mapping_table_is_the_verified_panel() -> None:
    # Independent expectation: the probe-verified panel map (KR = "Korea").
    assert ISO3_TO_REF_AREA == {
        "USA": "US",
        "CHN": "CN",
        "JPN": "JP",
        "DEU": "DE",
        "GBR": "GB",
        "IND": "IN",
        "BRA": "BR",
        "KOR": "KR",
        "ZAF": "ZA",
        "MEX": "MX",
    }


def test_deu_fetches_de_only_never_splices_xm() -> None:
    de = {
        "freq": "M",
        "area": "DE",
        "observations": {"1998-12": 3.0},
        "attributes": {"COMPILATION": "discontinued as Germany joined the euro area"},
    }
    xm = {
        "freq": "M",
        "area": "XM",
        "observations": {"2024-01": 4.5},
        "attributes": {"SOURCE_REF": "European Central Bank"},
    }
    payload = _payload([de, xm], periods=["1998-12", "2024-01"])
    series = _connector(_ok_handler(payload)).fetch_policy_rate("DEU")
    assert [(p.period, p.value) for p in series.points] == [(date(1998, 12, 1), 3.0)]
    assert series.country_iso3 == "DEU"


# --- metadata-first -----------------------------------------------------------

DATAFLOW_DOC = {
    "data": {
        "dataflows": [
            {
                "id": "WS_CBPOL",
                "version": "1.0",
                "name": "Central bank policy rates",
                "description": (
                    "The interest rate which best captures the monetary "
                    "authorities' policy intentions."
                ),
                "structure": (
                    "urn:sdmx:org.sdmx.infomodel.datastructure.DataStructure="
                    "BIS:BIS_CBPOL(1.0)"
                ),
            }
        ]
    }
}
DSD_DOC = {
    "data": {
        "dataStructures": [
            {
                "dataStructureComponents": {
                    "dimensionList": {
                        "dimensions": [
                            {
                                "id": "FREQ",
                                "position": 1,
                                "localRepresentation": {
                                    "enumeration": (
                                        "urn:sdmx:org.sdmx.infomodel.codelist."
                                        "Codelist=BIS:CL_FREQ(1.0)"
                                    )
                                },
                            },
                            {
                                "id": "REF_AREA",
                                "position": 2,
                                "localRepresentation": {
                                    "enumeration": (
                                        "urn:sdmx:org.sdmx.infomodel.codelist."
                                        "Codelist=BIS:CL_BIS_GL_REF_AREA(1.0)"
                                    )
                                },
                            },
                        ]
                    },
                    "attributeList": {
                        "attributes": [
                            {"id": "COMPILATION"},
                            {"id": "TITLE"},
                            {"id": "SOURCE_REF"},
                        ]
                    },
                }
            }
        ]
    }
}
CODELIST_DOC = {
    "data": {
        "codelists": [
            {
                "id": "CL_BIS_GL_REF_AREA",
                "codes": [
                    {"id": "US", "name": "United States"},
                    {"id": "CN", "name": "China"},
                    {"id": "DE", "name": "Germany"},
                    {"id": "XM", "name": "Euro area"},
                ],
            }
        ]
    }
}


def test_metadata_first_ordering_and_urn_resolution() -> None:
    paths: list[str] = []
    coverage_payload = _payload(
        [
            {"freq": f, "area": a, "observations": {}, "attributes": {}}
            for a in AREAS
            for f in FREQS
        ]
    )

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        paths.append(path)
        if path.endswith("/structure/dataflow/BIS/WS_CBPOL/latest"):
            return httpx.Response(200, text=json.dumps(DATAFLOW_DOC))
        if "/structure/datastructure/" in path:
            # version resolved from the dataflow urn, not hardcoded
            assert path.endswith("/structure/datastructure/BIS/BIS_CBPOL/1.0")
            return httpx.Response(200, text=json.dumps(DSD_DOC))
        if "/structure/codelist/" in path:
            assert path.endswith("/structure/codelist/BIS/CL_BIS_GL_REF_AREA/1.0")
            return httpx.Response(200, text=json.dumps(CODELIST_DOC))
        assert "/data/dataflow/BIS/WS_CBPOL/1.0" in path
        assert request.url.params["detail"] == "serieskeysonly"
        return httpx.Response(200, text=coverage_payload)

    meta = _connector(handler).fetch_metadata()
    assert paths == [
        "/api/v2/structure/dataflow/BIS/WS_CBPOL/latest",
        "/api/v2/structure/datastructure/BIS/BIS_CBPOL/1.0",
        "/api/v2/structure/codelist/BIS/CL_BIS_GL_REF_AREA/1.0",
        "/api/v2/data/dataflow/BIS/WS_CBPOL/1.0",
    ]
    assert meta["dataflow"]["id"] == "WS_CBPOL"
    assert meta["dataflow"]["dsd_id"] == "BIS_CBPOL"
    assert meta["dataflow"]["dsd_version"] == "1.0"
    dims = {d["id"]: d["position"] for d in meta["dsd"]["dimensions"]}
    assert dims == {"FREQ": 1, "REF_AREA": 2}
    assert meta["codelist"]["US"] == "United States"
    cov = meta["coverage"]
    assert cov["series_count"] == 8
    assert cov["panel"]["USA"] == {
        "ref_area": "US",
        "present": True,
        "frequencies": ["D", "M"],
    }
    assert cov["panel"]["JPN"]["present"] is False  # absent from fixture, honest


def test_codelist_uses_codes_key_not_items() -> None:
    assert parse_bis_codelist(json.dumps(CODELIST_DOC))["XM"] == "Euro area"
    items_doc = copy.deepcopy(CODELIST_DOC)
    cl = items_doc["data"]["codelists"][0]
    cl["items"] = cl.pop("codes")
    with pytest.raises(ConnectorError, match="no 'codes' key"):
        parse_bis_codelist(json.dumps(items_doc))


def test_singular_structure_required_plural_fails() -> None:
    doc = json.loads(_payload([_us_series()]))
    doc["data"]["structures"] = doc["data"].pop("structure")
    with pytest.raises(ConnectorError, match="missing data.structure"):
        parse_bis_data(json.dumps(doc))


def test_multiple_datasets_rejected() -> None:
    doc = json.loads(_payload([_us_series()]))
    doc["data"]["dataSets"].append({"series": {}})
    with pytest.raises(ConnectorError, match="exactly one dataSet"):
        parse_bis_data(json.dumps(doc))


# --- definitions accessors ------------------------------------------------------


def test_fetch_definitions_exposes_bis_attributes() -> None:
    payload = _payload([_us_series()])
    defs = _connector(_ok_handler(payload)).fetch_definitions("USA")
    assert defs["series_id"] == "WS_CBPOL"
    assert defs["ref_area"] == "US"
    assert defs["frequency"] == "M"
    assert defs["attributes"]["COMPILATION"]["name"] == US_COMPILATION
    assert defs["attributes"]["TITLE"]["name"] == US_TITLE
    assert defs["attributes"]["SOURCE_REF"]["name"] == "US Federal Reserve System"
    assert defs["attributes"]["DECIMALS"]["id"] == "4"
    assert defs["first_period"] == "2024-01"
    assert defs["last_period"] == "2024-03"
    assert defs["n_observations"] == 3
    assert defs["n_missing"] == 0


def test_fetch_definitions_counts_missing() -> None:
    payload = _payload([_us_series({"2024-01": 5.0, "2024-02": None})])
    defs = _connector(_ok_handler(payload)).fetch_definitions("USA")
    assert defs["n_observations"] == 2
    assert defs["n_non_null"] == 1
    assert defs["n_missing"] == 1


def test_fetch_euro_area_definitions_is_metadata_only() -> None:
    xm = {
        "freq": "M",
        "area": "XM",
        "observations": {"2024-01": 4.0},
        "attributes": {
            "TITLE": " Central bank policy rates - Euro area - Monthly - End of period",
            "COMPILATION": (
                "From 18 Sep 2024 onwards: official central bank steering rate "
                "is the deposit facility rate, fixed rate"
            ),
            "SOURCE_REF": "European Central Bank",
        },
    }
    defs = _connector(_ok_handler(_payload([xm]))).fetch_euro_area_definitions()
    assert isinstance(defs, dict)  # never a FetchedSeries: no import path for XM
    assert defs["ref_area"] == "XM"
    assert defs["attributes"]["SOURCE_REF"]["name"] == "European Central Bank"
    assert "deposit facility rate" in defs["attributes"]["COMPILATION"]["name"]


# --- invalid inputs -------------------------------------------------------------


def test_invalid_iso3_rejected_without_network() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no network call allowed for invalid input")

    conn = _connector(handler)
    for bad in ("us", "USA1", "", "uSA"):
        with pytest.raises(ConnectorError, match="invalid ISO3"):
            conn.fetch_policy_rate(bad)
    with pytest.raises(ConnectorError, match="no verified BIS REF_AREA mapping"):
        conn.fetch_policy_rate("FRA")  # valid ISO3, outside the verified panel
    with pytest.raises(ConnectorError, match="no verified BIS REF_AREA mapping"):
        conn.fetch_definitions("FRA")


def test_invalid_frequency_and_period_args() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no network call allowed for invalid input")

    conn = _connector(handler)
    with pytest.raises(ConnectorError, match="frequency must be one of"):
        conn.fetch_policy_rate("USA", frequency="A")
    for bad in ("2024-13", "202401", "2024-00", "2024-1-01", "2024-01-32"):
        with pytest.raises(ConnectorError, match="start_period must be"):
            conn.fetch_policy_rate("USA", start_period=bad)
    with pytest.raises(ConnectorError, match="end_period must be"):
        conn.fetch_policy_rate("USA", end_period="2024/01")


def test_no_matching_series_raises() -> None:
    payload = _payload([_us_series(area="CN")])
    with pytest.raises(ConnectorError, match="no M series for REF_AREA US"):
        _connector(_ok_handler(payload)).fetch_policy_rate("USA")


def test_ambiguous_series_raises() -> None:
    entries = parse_bis_data(_payload([_us_series()]))
    with pytest.raises(ConnectorError, match="ambiguous"):
        select_bis_series(entries + entries, "US", "M")


def test_non_numeric_value_raises() -> None:
    payload = _payload([_us_series({"2024-01": "abc"})])
    with pytest.raises(ConnectorError, match="non-numeric"):
        _connector(_ok_handler(payload)).fetch_policy_rate("USA")


def test_non_finite_value_raises() -> None:
    doc = json.loads(_payload([_us_series()]))
    doc["data"]["dataSets"][0]["series"]["0:0"]["observations"]["0"] = [float("nan"), 0]
    with pytest.raises(ConnectorError, match="non-finite"):
        _connector(_ok_handler(json.dumps(doc))).fetch_policy_rate("USA")


def test_malformed_json_raises_parse_error() -> None:
    with pytest.raises(ConnectorError, match="not valid JSON"):
        parse_bis_data("<html>truncated transfer</html>")
    with pytest.raises(ConnectorError, match="not valid JSON"):
        _connector(_ok_handler("nope")).fetch_policy_rate("USA")


def test_malformed_series_key_raises() -> None:
    doc = json.loads(_payload([_us_series()]))
    series = doc["data"]["dataSets"][0]["series"]
    series["0:0:0"] = series.pop("0:0")
    with pytest.raises(ConnectorError, match="does not match dimensions"):
        parse_bis_data(json.dumps(doc))


# --- error classification + bounded retry (ops.retry boundary) ------------------


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_retryable_http_statuses(status: int) -> None:
    conn = _connector(lambda request: httpx.Response(status, text="boom"))
    with pytest.raises(RetryableFetchError, match=f"HTTP {status} from BIS"):
        conn.fetch_policy_rate("USA")


@pytest.mark.parametrize("status", [400, 404, 406])
def test_permanent_http_statuses(status: int) -> None:
    conn = _connector(lambda request: httpx.Response(status, text="boom"))
    with pytest.raises(ConnectorError, match=f"HTTP {status} from BIS") as exc_info:
        conn.fetch_policy_rate("USA")
    assert not isinstance(exc_info.value, RetryableFetchError)
    assert retryable(exc_info.value) is False


def test_transport_error_is_network_retryable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection reset")

    with pytest.raises(httpx.TransportError) as exc_info:
        _connector(handler).fetch_policy_rate("USA")
    assert retryable(exc_info.value) is True


def test_json_decode_error_is_permanent_parse_error() -> None:
    conn = _connector(_ok_handler("<html>truncated</html>"))
    with pytest.raises(ConnectorError) as exc_info:
        conn.fetch_policy_rate("USA")
    assert not isinstance(exc_info.value, RetryableFetchError)
    assert retryable(exc_info.value) is False


def test_bounded_retry_recovers_with_exact_backoff() -> None:
    calls = {"n": 0}
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, text="blip")
        return httpx.Response(200, text=_payload([_us_series()]))

    outcome = fetch_with_retries(
        lambda: _connector(handler).fetch_policy_rate("USA"),
        policy=RetryPolicy(max_attempts=3, base_delay=1.0, backoff_factor=2.0),
        sleep=sleeps.append,
    )
    assert outcome.attempts == 3
    assert sleeps == [1.0, 2.0]  # exact documented backoff, no real waiting
    assert [p.value for p in outcome.series.points] == [5.375, 5.375, 5.375]
    assert len(outcome.retried_errors) == 2


def test_non_retryable_fails_immediately_without_sleep() -> None:
    sleeps: list[float] = []
    conn = _connector(lambda request: httpx.Response(400, text="bad request"))
    with pytest.raises(ConnectorError, match="HTTP 400"):
        fetch_with_retries(
            lambda: conn.fetch_policy_rate("USA"),
            policy=RetryPolicy(max_attempts=3),
            sleep=sleeps.append,
        )
    assert sleeps == []


def test_retry_exhaustion_raises_last_error() -> None:
    sleeps: list[float] = []
    conn = _connector(lambda request: httpx.Response(503, text="outage"))
    with pytest.raises(RetryableFetchError, match="HTTP 503"):
        fetch_with_retries(
            lambda: conn.fetch_policy_rate("USA"),
            policy=RetryPolicy(max_attempts=3, base_delay=1.0, backoff_factor=2.0),
            sleep=sleeps.append,
        )
    assert sleeps == [1.0, 2.0]


def test_dataflow_constant_matches_catalog_code() -> None:
    # persist_raw_series resolves the source by series_id; the catalog pins
    # WS_CBPOL as the bis source code for policy_rate_international.
    assert BIS_DATAFLOW == "WS_CBPOL"
    from macropulse.catalog import CATALOG

    ind = next(i for i in CATALOG if i.indicator_id == "policy_rate_international")
    assert ind.primary_source.system == "bis"
    assert ind.primary_source.code == "WS_CBPOL"
