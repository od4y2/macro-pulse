"""U13 minimal read-only source probes (audit-unit tooling).

Reuses the EXISTING ingestion paths: the ``.env.local`` loader from
``scripts/audit_sources.py`` (setdefault semantics, keys never printed), the
S04 ``FredConnector`` (ALFRED realtime windows are live-only) and the S05
``WorldBankConnector``. The FRED key is sent ONLY to api.stlouisfed.org (the
existing approved FRED host) - never to a new host. World Bank and BIS probes
are keyless. Every request is a read-only GET; nothing is written anywhere.

Output is sanitized: boolean status, HTTP status, valid-record counts,
exception categories and PUBLIC metadata (series titles, units, vintage
dates, observation values). Never keys, never key-bearing URLs, never raw
provider archives. Failure categories follow the plan's separate reporting:
missing config / auth / network / no-vintage / missing-release-evidence,
plus rate-limit / http / parse / empty-history.

Run:
    PYTHONPATH=src ~/venvs/mp-dev/bin/python scripts/u13_source_probe.py

Exit code 0 = the audit COMPLETED (a blocked dependency is a valid audit
result, reported by category); 1 = an unexpected tooling error.
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import UTC, date, datetime, timedelta

import httpx

# Reuse the existing ingestion-path config loader (scripts/ on sys.path when
# this file is run as a script). Keys never appear in output.
from audit_sources import _load_local_env

from macropulse.connectors.base import ConnectorError
from macropulse.connectors.fred import FredConnector
from macropulse.connectors.worldbank import WorldBankConnector

FRED_HOST = "https://api.stlouisfed.org"
FRED_SERIES_URL = f"{FRED_HOST}/fred/series"
FRED_VINTAGEDATES_URL = f"{FRED_HOST}/fred/series/vintagedates"
WB_BASE = "https://api.worldbank.org/v2"
BIS_BASE = "https://stats.bis.org/api/v2"

PROBE_CATEGORIES = (
    "ok",
    "missing_config",
    "auth_refused",
    "rate_limited",
    "network",
    "http_error",
    "parse_error",
    "empty_history",
    "no_vintage_evidence",
    "missing_release_evidence",
    "unknown_error",
)

TIMEOUT = 60.0  # same as the connectors (S17 SSL-handshake fix)


def classify_http_status(status: int) -> str:
    """Closed HTTP-status -> category mapping (pure, testable)."""
    if status == 200:
        return "ok"
    if status in (401, 403):
        return "auth_refused"
    if status == 429:
        return "rate_limited"
    return "http_error"


def classify_connector_error(exc: Exception) -> str:
    """Classify one connector/transport exception (pure, testable).

    The connectors raise ``ConnectorError`` with an ``HTTP <status>`` message
    for non-200 responses (``RetryableFetchError`` for 429/5xx), a FRED
    ``error_message`` payload error for API-level refusals (a bad key arrives
    as HTTP 400 with an 'API key' message), and parse errors otherwise.
    ``httpx.TransportError`` is a network failure.
    """
    if isinstance(exc, httpx.TransportError):
        return "network"
    if isinstance(exc, json.JSONDecodeError):
        return "parse_error"
    msg = str(exc)
    m = re.search(r"HTTP (\d{3})", msg)
    if m:
        return classify_http_status(int(m.group(1)))
    low = msg.lower()
    if "api key" in low or "api_key" in low:
        return "auth_refused"
    if isinstance(exc, ConnectorError):
        return "parse_error"
    return "unknown_error"


def parse_vintage_dates(payload: str) -> list[date]:
    """Parse a FRED series/vintagedates payload into sorted dates."""
    doc = json.loads(payload)
    if "error_message" in doc:
        raise ConnectorError(f"FRED error: {doc['error_message']}")
    raw = doc.get("vintage_dates")
    if not isinstance(raw, list):
        raise ConnectorError("vintagedates response has no vintage_dates list")
    return sorted(date.fromisoformat(str(v)) for v in raw)


def parse_wb_pagination(payload: str) -> dict:
    """Extract the WB page metadata block (page/pages/per_page/total)."""
    doc = json.loads(payload)
    if not isinstance(doc, list) or not doc or not isinstance(doc[0], dict):
        raise ConnectorError("WB response has no metadata block")
    meta = doc[0]
    if "message" in meta:
        raise ConnectorError(f"World Bank error: {meta['message']}")
    return {
        k: meta.get(k) for k in ("page", "pages", "per_page", "total", "lastupdated")
    }


def parse_bis_sample(doc: dict) -> dict:
    """Reduce an SDMX-JSON 2.0 data response to series keys + observations.

    Returns {"n_series", "series": {key: {"dims": {...}, "obs": {time: value},
    "attributes": {...}}}} using the response's own dimension/attribute value
    lists (no invented labels).
    """
    data = doc["data"]
    st = data["structure"]
    ds = data["dataSets"][0]
    series_dims = st["dimensions"]["series"]
    obs_dims = st["dimensions"]["observation"]
    series_attrs = st.get("attributes", {}).get("series", [])
    out: dict = {"n_series": len(ds.get("series", {})), "series": {}}
    for key, ser in ds.get("series", {}).items():
        parts = key.split(":")
        dims = {
            d["id"]: d["values"][int(parts[i])]["id"] for i, d in enumerate(series_dims)
        }
        obs = {}
        for ok, ov in ser.get("observations", {}).items():
            t = obs_dims[0]["values"][int(ok)]["id"]
            obs[t] = ov[0]
        attrs = {}
        for i, a in enumerate(series_attrs):
            vals = a.get("values", [])
            idx = (
                ser.get("attributes", [])[i]
                if i < len(ser.get("attributes", []))
                else None
            )
            if idx is not None and vals:
                v = vals[idx]
                attrs[a["id"]] = v.get("id") or v.get("name")
        out["series"][key] = {"dims": dims, "obs": obs, "attributes": attrs}
    return out


def _get_json(
    client: httpx.Client, url: str, params: dict | None = None
) -> tuple[int, str]:
    """One read-only GET. Returns (status, body). Never logs params/URL."""
    resp = client.get(url, params=params)
    return resp.status_code, resp.text


def probe_fred() -> None:
    print("== FRED / ALFRED (GDPC1) ==")
    key_present = bool(os.environ.get("FRED_API_KEY"))
    print(f"fred_api_key_present: {key_present}")
    if not key_present:
        print("category: missing_config (no FRED_API_KEY; no network call made)")
        print(
            "next_action: user sets a valid FRED_API_KEY in .env.local (see setup steps)"
        )
        return
    conn = FredConnector()  # reads FRED_API_KEY from env; live mode
    print(f"fred_connector_live: {conn.live}")
    key = os.environ["FRED_API_KEY"]
    with httpx.Client(timeout=TIMEOUT) as client:
        # 1. Series metadata (public fields only).
        try:
            status, body = _get_json(
                client,
                FRED_SERIES_URL,
                {"series_id": "GDPC1", "api_key": key, "file_type": "json"},
            )
            print(f"metadata_http_status: {status}")
            print(f"metadata_category: {classify_http_status(status)}")
            if status == 200:
                doc = json.loads(body)
                s = doc["seriess"][0]
                for field in (
                    "id",
                    "title",
                    "frequency",
                    "units",
                    "seasonal_adjustment",
                    "observation_start",
                    "observation_end",
                ):
                    print(f"metadata_{field}: {s.get(field)}")
            else:
                print("metadata_error_body_present: true (body not printed)")
        except Exception as exc:  # noqa: BLE001 - audit tool reports categories
            print(f"metadata_category: {classify_connector_error(exc)}")

        # 2. Vintage dates (ALFRED).
        vintages: list[date] = []
        try:
            status, body = _get_json(
                client,
                FRED_VINTAGEDATES_URL,
                {"series_id": "GDPC1", "api_key": key, "file_type": "json"},
            )
            print(f"vintagedates_http_status: {status}")
            print(f"vintagedates_category: {classify_http_status(status)}")
            if status == 200:
                vintages = parse_vintage_dates(body)
                print(f"vintage_count: {len(vintages)}")
                if not vintages:
                    print("vintage_evidence_category: no_vintage_evidence")
                else:
                    print(f"vintage_first: {vintages[0].isoformat()}")
                    print(f"vintage_last: {vintages[-1].isoformat()}")
                    print(
                        f"vintage_sample_head: {[v.isoformat() for v in vintages[:3]]}"
                    )
                    print(
                        f"vintage_sample_tail: {[v.isoformat() for v in vintages[-3:]]}"
                    )
        except Exception as exc:  # noqa: BLE001
            print(f"vintagedates_category: {classify_connector_error(exc)}")

    # 3. Two snapshots of the SAME quarters under two distinct vintages,
    #    through the existing connector (realtime window = one vintage day).
    if len(vintages) >= 2:
        newest = vintages[-1]
        target = newest - timedelta(days=365)
        older = min(vintages[:-1], key=lambda v: abs((v - target).days))
        print(f"snapshot_vintage_new: {newest.isoformat()}")
        print(f"snapshot_vintage_old: {older.isoformat()}")
        snaps: dict[str, dict] = {}
        for label, v in (("old", older), ("new", newest)):
            try:
                series = conn.fetch_series(
                    "GDPC1",
                    observation_start=date(2024, 1, 1),
                    observation_end=date(2024, 12, 31),
                    realtime_start=v,
                    realtime_end=v,
                )
                header = json.loads(series.raw_payload)
                vals = {p.period.isoformat(): p.value for p in series.points}
                snaps[label] = vals
                print(f"snapshot_{label}_ok: true")
                print(f"snapshot_{label}_evidence_label: {series.evidence_label}")
                print(f"snapshot_{label}_points: {len(series.points)}")
                print(
                    f"snapshot_{label}_non_null: {sum(1 for p in series.points if p.value is not None)}"
                )
                print(
                    f"snapshot_{label}_realtime_start: {header.get('realtime_start')}"
                )
                print(f"snapshot_{label}_realtime_end: {header.get('realtime_end')}")
                print(f"snapshot_{label}_values: {vals}")
            except Exception as exc:  # noqa: BLE001
                print(f"snapshot_{label}_ok: false")
                print(f"snapshot_{label}_category: {classify_connector_error(exc)}")
        if "old" in snaps and "new" in snaps:
            common = sorted(set(snaps["old"]) & set(snaps["new"]))
            diffs = {
                p: (snaps["new"][p] - snaps["old"][p])
                for p in common
                if snaps["old"][p] is not None and snaps["new"][p] is not None
            }
            print(f"same_quarters_compared: {len(common)}")
            print(f"revision_observed: {any(d != 0 for d in diffs.values())}")
            print(f"revision_deltas_new_minus_old: {diffs}")
    else:
        print("snapshot_category: no_vintage_evidence (fewer than 2 vintages)")

    # 4. Release-date basis: the observations endpoint (plain or ALFRED window)
    #    exposes vintages, NOT first-release timestamps. release_time stays a
    #    retrieval proxy (documented S04/S07 limitation).
    print("release_evidence_category: missing_release_evidence")
    print(
        "release_basis_note: vintage=provider realtime_start; release_time=retrieval_time proxy; no confirmed first-release timestamps from this endpoint"
    )


def probe_worldbank() -> None:
    print("== World Bank (NY.GDP.MKTP.KN, keyless) ==")
    conn = WorldBankConnector()
    try:
        series = conn.fetch_indicator("NY.GDP.MKTP.KN", "USA")
        meta = parse_wb_pagination(series.raw_payload)
        non_null = [p for p in series.points if p.value is not None]
        years = sorted(p.period.year for p in series.points)
        print("connector_fetch_ok: true")
        print(f"connector_evidence_label: {series.evidence_label}")
        print(f"points: {len(series.points)}")
        print(f"non_null: {len(non_null)}")
        print(
            f"null_missing_reason: wb_missing_value count={len(series.points) - len(non_null)}"
        )
        print(f"year_min: {years[0] if years else None}")
        print(f"year_max: {years[-1] if years else None}")
        print(
            f"vintage_basis: retrieval date ({series.retrieval_time.date().isoformat()}); WB serves the current snapshot only"
        )
        print(f"pagination_meta: {meta}")
        print(
            f"single_page_covers_total: {meta.get('pages') == 1 and meta.get('total') == len(series.points)}"
        )
    except Exception as exc:  # noqa: BLE001
        print("connector_fetch_ok: false")
        print(f"connector_category: {classify_connector_error(exc)}")

    with httpx.Client(timeout=TIMEOUT) as client:
        # Indicator metadata (units/definition - public).
        try:
            status, body = _get_json(
                client, f"{WB_BASE}/indicator/NY.GDP.MKTP.KN", {"format": "json"}
            )
            print(f"indicator_meta_http_status: {status}")
            print(f"indicator_meta_category: {classify_http_status(status)}")
            if status == 200:
                doc = json.loads(body)
                ind = doc[1][0]
                print(f"indicator_name: {ind.get('name')}")
                note = (ind.get("sourceNote") or "").strip()
                print(f"indicator_source_note_excerpt: {note[:300]}")
        except Exception as exc:  # noqa: BLE001
            print(f"indicator_meta_category: {classify_connector_error(exc)}")

        # Small-page pagination semantics: pages 1 and 2 at per_page=10.
        pages: dict[int, dict] = {}
        for page in (1, 2):
            try:
                status, body = _get_json(
                    client,
                    f"{WB_BASE}/country/USA/indicator/NY.GDP.MKTP.KN",
                    {"format": "json", "per_page": "10", "page": str(page)},
                )
                print(f"page{page}_http_status: {status}")
                print(f"page{page}_category: {classify_http_status(status)}")
                if status == 200:
                    meta = parse_wb_pagination(body)
                    doc = json.loads(body)
                    rows = doc[1] or []
                    years = [int(r["date"]) for r in rows]
                    pages[page] = {"meta": meta, "years": years}
                    print(f"page{page}_meta: {meta}")
                    print(f"page{page}_years: {years}")
            except Exception as exc:  # noqa: BLE001
                print(f"page{page}_category: {classify_connector_error(exc)}")
        if 1 in pages and 2 in pages:
            y1, y2 = set(pages[1]["years"]), set(pages[2]["years"])
            m1 = pages[1]["meta"]
            print(f"pages_disjoint: {not (y1 & y2)}")
            print(f"page2_continues_after_page1: {bool(y2) and min(y2) < min(y1)}")
            total = m1.get("total")
            per_page = m1.get("per_page")
            expected_pages = -(-total // per_page) if total and per_page else None
            print(f"pages_identity_ok: {m1.get('pages') == expected_pages}")


def probe_bis() -> None:
    print("== BIS (WS_CBPOL, keyless, no key sent) ==")
    bulk_fallback = "https://data.bis.org/bulkdownload"
    terms_url = (
        "https://data.bis.org/help/legal#terms-of-permitted-use-of-bis-statistics"
    )
    with httpx.Client(timeout=TIMEOUT) as client:
        # 1. Dataflow structure.
        try:
            status, body = _get_json(
                client,
                f"{BIS_BASE}/structure/dataflow/BIS/WS_CBPOL/latest",
                {"format": "sdmx-json"},
            )
            print(f"dataflow_http_status: {status}")
            print(f"dataflow_category: {classify_http_status(status)}")
            if status == 200:
                df = json.loads(body)["data"]["dataflows"][0]
                print(f"dataflow_id: {df['id']}")
                print(f"dataflow_version: {df['version']}")
                print(f"dataflow_name: {df.get('name')}")
                print(f"dataflow_description: {df.get('description')}")
                print(f"dataflow_structure: {df.get('structure')}")
        except Exception as exc:  # noqa: BLE001
            print(f"dataflow_category: {classify_connector_error(exc)}")
            print(f"network_fallback_bulkdownload: {bulk_fallback}")
            print(f"terms_url: {terms_url}")
            return

        # 2. DSD dimensions + attributes.
        try:
            status, body = _get_json(
                client,
                f"{BIS_BASE}/structure/datastructure/BIS/BIS_CBPOL/1.0",
                {"format": "sdmx-json"},
            )
            print(f"dsd_http_status: {status}")
            print(f"dsd_category: {classify_http_status(status)}")
            if status == 200:
                dsd = json.loads(body)["data"]["dataStructures"][0]
                comps = dsd["dataStructureComponents"]
                for dim in comps["dimensionList"]["dimensions"]:
                    cl = dim.get("localRepresentation", {}).get("enumeration")
                    print(f"dsd_dimension: {dim['id']} codelist={cl}")
                attrs = [
                    a["id"]
                    for a in comps.get("attributeList", {}).get("attributes", [])
                ]
                print(f"dsd_attributes: {attrs}")
        except Exception as exc:  # noqa: BLE001
            print(f"dsd_category: {classify_connector_error(exc)}")

        # 3. REF_AREA codelist (SDMX-JSON 2.0 uses "codes", not "items").
        #    This is the FULL global codelist - a superset of the economies
        #    the dataflow actually carries; step 3b measures real coverage.
        names: dict[str, str] = {}
        try:
            status, body = _get_json(
                client,
                f"{BIS_BASE}/structure/codelist/BIS/CL_BIS_GL_REF_AREA/1.0",
                {"format": "sdmx-json"},
            )
            print(f"codelist_http_status: {status}")
            print(f"codelist_category: {classify_http_status(status)}")
            if status == 200:
                cl = json.loads(body)["data"]["codelists"][0]
                codes = [v["id"] for v in cl["codes"]]
                names = {v["id"]: v.get("name", "") for v in cl["codes"]}
                print(f"ref_area_codelist_count: {len(codes)}")
                print(f"ref_area_codelist_codes: {codes}")
        except Exception as exc:  # noqa: BLE001
            print(f"codelist_category: {classify_connector_error(exc)}")

        # 3b. Dataflow coverage: series keys only (no observations) - which
        #     economies WS_CBPOL actually carries, joined to codelist names.
        try:
            status, body = _get_json(
                client,
                f"{BIS_BASE}/data/dataflow/BIS/WS_CBPOL/1.0",
                {"detail": "serieskeysonly", "format": "sdmx-json"},
            )
            print(f"coverage_http_status: {status}")
            print(f"coverage_category: {classify_http_status(status)}")
            if status == 200:
                doc = json.loads(body)
                st = doc["data"]["structure"]
                ds = doc["data"]["dataSets"][0]
                area_dim = next(
                    d for d in st["dimensions"]["series"] if d["id"] == "REF_AREA"
                )
                freq_dim = next(
                    d for d in st["dimensions"]["series"] if d["id"] == "FREQ"
                )
                area_pos = st["dimensions"]["series"].index(area_dim)
                freq_vals = sorted(
                    {
                        freq_dim["values"][
                            int(
                                k.split(":")[st["dimensions"]["series"].index(freq_dim)]
                            )
                        ]["id"]
                        for k in ds.get("series", {})
                    }
                )
                areas = sorted(
                    {
                        area_dim["values"][int(k.split(":")[area_pos])]["id"]
                        for k in ds.get("series", {})
                    }
                )
                print(f"dataflow_series_count: {len(ds.get('series', {}))}")
                print(f"dataflow_freq_values: {freq_vals}")
                print(f"covered_economies_count: {len(areas)}")
                print(f"covered_economies: {[(a, names.get(a, '?')) for a in areas]}")
        except Exception as exc:  # noqa: BLE001
            print(f"coverage_category: {classify_connector_error(exc)}")

        # 4. Small sample: US monthly, three months (httpx percent-encodes the
        #    c[...] brackets; literal brackets are rejected by the server).
        try:
            status, body = _get_json(
                client,
                f"{BIS_BASE}/data/dataflow/BIS/WS_CBPOL/1.0",
                {
                    "c[REF_AREA]": "US",
                    "c[FREQ]": "M",
                    "startPeriod": "2024-01",
                    "endPeriod": "2024-03",
                    "format": "sdmx-json",
                },
            )
            print(f"sample_http_status: {status}")
            print(f"sample_category: {classify_http_status(status)}")
            if status == 200:
                parsed = parse_bis_sample(json.loads(body))
                print(f"sample_n_series: {parsed['n_series']}")
                for ser in parsed["series"].values():
                    print(f"sample_series_dims: {ser['dims']}")
                    print(f"sample_obs: {ser['obs']}")
                    for a in (
                        "TITLE",
                        "COMPILATION",
                        "SOURCE_REF",
                        "DECIMALS",
                        "TIME_FORMAT",
                    ):
                        if a in ser["attributes"]:
                            print(f"sample_attr_{a}: {ser['attributes'][a]}")
                print(
                    "comparability_note: BIS US policy rate = mid-point of the Federal Reserve target range (from 19 Dec 1985); MacroPulse policy_rate = FEDFUNDS effective rate - DIFFERENT measures, never interchangeable"
                )
        except Exception as exc:  # noqa: BLE001
            print(f"sample_category: {classify_connector_error(exc)}")
    print(f"bulkdownload_url: {bulk_fallback}")
    print(f"terms_url: {terms_url}")


def main() -> int:
    _load_local_env()
    print(f"# U13 source probe {datetime.now(UTC).isoformat()}")
    print(
        "# read-only GETs only; FRED key sent only to api.stlouisfed.org; WB/BIS keyless"
    )
    print(
        "# output sanitized: booleans / HTTP statuses / counts / categories / public metadata"
    )
    try:
        probe_fred()
        probe_worldbank()
        probe_bis()
    except Exception as exc:  # noqa: BLE001 - unexpected tooling error
        print(f"TOOLING_ERROR category={classify_connector_error(exc)}")
        return 1
    print(
        "# audit completed (blocked dependencies, if any, are reported by category above)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
