"""U15 read-only BIS WS_CBPOL probe: metadata FIRST, then per-economy definitions.

Subagent B's source-verification tool for the international policy-rate pilot.
Every request is an anonymous read-only GET to stats.bis.org (keyless - no key
is ever sent, no .env.local is read). Nothing is written to any database.

Order (metadata before data, per the U15 contract):
  1. dataflow structure  -> WS_CBPOL id/version/name/description + DSD urn
  2. DSD                 -> dimensions (FREQ, REF_AREA) + attribute ids
  3. codelist            -> CL_BIS_GL_REF_AREA items under ``codes`` (2.0 shape)
  4. coverage            -> serieskeysonly: which economies x frequencies exist
  5. per-economy MONTHLY -> full-history data + series-level attributes
     (COMPILATION / TITLE / SOURCE_REF / UNIT_MEASURE / DECIMALS / OBS_STATUS /
     breaks) for the 10 panel economies PLUS euro-area XM (DEU jurisdiction).

Raw provider responses are cached in /tmp/u15_probe/ ONLY (never committed,
same practice as U13). ``--offline`` replays the cache without any network
call; ``--refresh`` forces live GETs. Bounded retry (3 attempts, 1s/2s) covers
transport errors, HTTP 429/5xx AND JSON-decode failures (U13 observed one
transient truncated transfer on a 200 response).

Output is SANITIZED: booleans, HTTP statuses, counts, categories and PUBLIC
metadata/definitions only. Never keys, never key-bearing URLs, never raw
provider archives in the repo.

Writes (sanitized evidence, owned by subagent B):
  evidence/U15/rates-coverage.csv     per-economy coverage + convention
  evidence/U15/rates-definitions.md   source-verified definitions table with
                                      verbatim BIS attribute provenance

The curated interpretation table (INTERPRETATIONS below) is TRANSCRIBED from
the live attributes this probe fetched - never guessed. On a first pass it is
empty and the markdown marks interpretations "pending"; after reading the live
output the transcription is filled in and the evidence regenerated offline.

Run:
    env -u NEON_DATABASE_URL -u DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
        ~/venvs/mp-dev/bin/python scripts/u15_bis_probe.py [--offline|--refresh]

Exit 0 = probe COMPLETED (gaps are valid results, reported honestly);
1 = unexpected tooling error.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

BIS_BASE = "https://stats.bis.org/api/v2"
DATAFLOW = "WS_CBPOL"
DATAFLOW_VERSION = "1.0"  # data endpoint needs the explicit version (U13)
CACHE_DIR = Path("/tmp/u15_probe")
EVIDENCE_DIR = Path(__file__).resolve().parent.parent / "evidence" / "U15"
TIMEOUT = 60.0
MAX_ATTEMPTS = 3
BASE_DELAY = 1.0

# The locked S01 panel (scope.COUNTRIES) -> BIS REF_AREA (ISO2). Verified
# against the codelist names AND the serieskeysonly coverage below.
PANEL_REF_AREA = {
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
PANEL_NAMES = {
    "USA": "United States",
    "CHN": "China",
    "JPN": "Japan",
    "DEU": "Germany",
    "GBR": "United Kingdom",
    "IND": "India",
    "BRA": "Brazil",
    "KOR": "South Korea",
    "ZAF": "South Africa",
    "MEX": "Mexico",
}
EURO_AREA = "XM"  # non-panel reference series for the DEU jurisdiction check

# Expected BIS codelist names (verified live 2026-12-16). KR is named "Korea"
# in CL_BIS_GL_REF_AREA (ISO2 KR = Republic of Korea); scope.py's display name
# is "South Korea" - a naming difference, NOT a mapping failure.
CODELIST_NAMES = {
    "USA": "United States",
    "CHN": "China",
    "JPN": "Japan",
    "DEU": "Germany",
    "GBR": "United Kingdom",
    "IND": "India",
    "BRA": "Brazil",
    "KOR": "Korea",
    "ZAF": "South Africa",
    "MEX": "Mexico",
}

# Curated interpretations TRANSCRIBED from the live BIS attributes fetched by
# this probe on 2026-12-16 (pass 2). Every value is traceable to the verbatim
# COMPILATION/TITLE/SOURCE_REF/SUPP_INFO_BREAKS printed in section 3 of the
# markdown. Dates are ISO conversions of the COMPILATION boundaries; the
# "oank rate" typo in the India COMPILATION is preserved verbatim [sic].
INTERPRETATIONS: dict[str, dict[str, str]] = {
    "USA": {
        "instrument": (
            "Mid-point of the Federal Reserve target rate (from 1985-12-19); "
            "US Fed Funds effective rate (1954-07-01 to 1985-12-18)"
        ),
        "target_or_effective": "mixed (target since 1985-12-19; effective before)",
        "central_bank": "US Federal Reserve System",
        "breaks": (
            "1985-12-19 definition change: effective Fed Funds rate -> target "
            "range mid-point (COMPILATION). NOT the FRED FEDFUNDS effective rate"
        ),
        "source": "BIS WS_CBPOL M; SOURCE_REF: US Federal Reserve System",
        "jurisdiction": "United States",
        "gap_reason": "",
    },
    "CHN": {
        "instrument": (
            "Loan Prime Rate (1 year) (from 2019-08-20); official lending rate "
            "(1 year) (1996-01-01 to 2019-08-19)"
        ),
        "target_or_effective": (
            "not stated by BIS (official lending rate, then LPR loan benchmark; "
            "COMPILATION uses neither 'target' nor 'effective')"
        ),
        "central_bank": "People's Bank of China",
        "breaks": (
            "2019-08-20 instrument change: official 1-year lending rate -> "
            "1-year Loan Prime Rate (COMPILATION)"
        ),
        "source": "BIS WS_CBPOL M; SOURCE_REF: People's Bank of China",
        "jurisdiction": "China",
        "gap_reason": "",
    },
    "JPN": {
        "instrument": (
            "BOJ operating guideline for the uncollateralized overnight call "
            "rate (current: around 1.25% from 2026-09-24); 2016-09-21 to "
            "2024-03-20 short-term policy rate -0.1% plus 10-year JGB yield "
            "target around 0%; 2013-04-04 to 2016-09-20 'no policy rate' per "
            "COMPILATION; earlier segments verbatim in COMPILATION"
        ),
        "target_or_effective": (
            "target (BOJ 'encourages' the overnight call rate to remain around "
            "the guideline level)"
        ),
        "central_bank": "Bank of Japan",
        "breaks": (
            "Multiple guideline changes in COMPILATION (2008, 2010, 2013 'no "
            "policy rate', 2016 negative rate + YCC, 2024 exit, 2025-2026 "
            "hikes); SUPP_INFO_BREAKS links BOJ decision documents. The "
            "2024-03-21 segment end '31 July' has no year in the BIS text"
        ),
        "source": "BIS WS_CBPOL M; SOURCE_REF: Bank of Japan",
        "jurisdiction": "Japan",
        "gap_reason": "",
    },
    "DEU": {
        "instrument": (
            "Bundesbank discount rate (prior to 1979); Lombard rate "
            "(1979-01-01 to 1984-12-31); repo rate (1985-01-01 to 1998-12-31); "
            "series DISCONTINUED from 1999-01-01 (euro adoption). Post-1999 "
            "applicable rate: ECB euro-area series (BIS XM) - MRO fixed rate "
            "(1999-01-05 to 2000-06-27), MRO minimum bid rate (2000-06-28 to "
            "2008-10-14), MRO fixed rate (2008-10-15 to 2024-09-17), deposit "
            "facility rate fixed rate (from 2024-09-18)"
        ),
        "target_or_effective": "official (Bundesbank discount/Lombard/repo rates)",
        "central_bank": (
            "Deutsche Bundesbank (to 1998-12); European Central Bank "
            "(euro area, from 1999-01)"
        ),
        "breaks": (
            "1999-01-01 euro adoption: DE series discontinued (verbatim "
            "COMPILATION); 1979 discount -> Lombard; 1985 Lombard -> repo; "
            "SUPP_INFO_BREAKS: shifting relevance of discount/Lombard/repo "
            "operations. Bundesbank and ECB definitions are NEVER spliced"
        ),
        "source": (
            "BIS WS_CBPOL M DE; SOURCE_REF: Deutsche Bundesbank, Bank for "
            "International Settlements; XM SOURCE_REF: European Central Bank"
        ),
        "jurisdiction": (
            "Germany (Bundesbank) to 1998-12; euro area (ECB) from 1999-01"
        ),
        "gap_reason": (
            "DE national series ends 1998-12 (discontinued at euro adoption); "
            "no DE observations 1999-01+. Post-1999 jurisdiction is the ECB "
            "euro-area series (XM) - documented, never spliced into DE"
        ),
    },
    "GBR": {
        "instrument": (
            "Official bank rate (from 2006-08-03); repo rate (1997-05-06 to "
            "2006-08-02); minimum Bank of England Band 1 dealing rate "
            "(1981-08-20 to 1997-05-05); minimum lending rate (1972-10-16 to "
            "1981-08-19); bank rate (1946-01-01 to 1972-10-15)"
        ),
        "target_or_effective": "official (official bank rate since 2006-08-03)",
        "central_bank": "Bank of England",
        "breaks": (
            "Instrument changes per COMPILATION: 1972-10-16, 1981-08-20, "
            "1997-05-06, 2006-08-03"
        ),
        "source": "BIS WS_CBPOL M; SOURCE_REF: Bank of England",
        "jurisdiction": "United Kingdom",
        "gap_reason": "",
    },
    "IND": {
        "instrument": (
            "Official repo overnight rate (from 2001-04-03); 'oank rate' [sic "
            "- verbatim BIS text] (1946-01-01 to 2001-04-02)"
        ),
        "target_or_effective": "official (official repo overnight rate since 2001-04-03)",
        "central_bank": "Reserve Bank of India",
        "breaks": (
            "SUPP_INFO_BREAKS: RBI had no single policy rate prior to 2001; "
            "official policy rate only from 2001-04-03 (COMPILATION)"
        ),
        "source": "BIS WS_CBPOL M; SOURCE_REF: Reserve Bank of India",
        "jurisdiction": "India",
        "gap_reason": (
            "Series ends 2026-09 at probe time (2026-10/11 not yet published); "
            "pre-2001 segment is not a single official policy rate (BIS breaks note)"
        ),
    },
    "BRA": {
        "instrument": (
            "Central Bank target for the SELIC overnight money-market rate "
            "(from 1999-03-05); official rediscount rate (1996-07-01 to "
            "1999-03-04); official market intervention rate, representative "
            "rate (1986-06-04 to 1996-06-30)"
        ),
        "target_or_effective": "target (SELIC target since 1999-03-05)",
        "central_bank": "Central Bank of Brazil",
        "breaks": (
            "SUPP_INFO_BREAKS: TBC (basic interest rate) 1996-07 to 1999-03-04; "
            "SELIC TARGET from 1999-03-05; earlier intervention-rate segment. "
            "COMPILATION boundaries 1996-07-01 and 1999-03-05"
        ),
        "source": "BIS WS_CBPOL M; SOURCE_REF: Central Bank of Brazil",
        "jurisdiction": "Brazil",
        "gap_reason": "",
    },
    "KOR": {
        "instrument": (
            "Bank of Korea base rate (from 2008-03-07); target overnight call "
            "rate (base rate) (1999-05-06 to 2008-03-06)"
        ),
        "target_or_effective": "target (base rate; overnight call target to 2008-03-06)",
        "central_bank": "Bank of Korea",
        "breaks": (
            "SUPP_INFO_BREAKS: base rate instrument changed from overnight "
            "call rate to 7-day repurchase agreements rate since Feb 2008; "
            "COMPILATION boundary 2008-03-07"
        ),
        "source": "BIS WS_CBPOL M; SOURCE_REF: Bank of Korea",
        "jurisdiction": "South Korea (BIS codelist name: Korea)",
        "gap_reason": "",
    },
    "ZAF": {
        "instrument": "Official repo rate",
        "target_or_effective": "official (official repo rate)",
        "central_bank": "South African Reserve Bank",
        "breaks": "None stated in COMPILATION/SUPP_INFO_BREAKS",
        "source": "BIS WS_CBPOL M; SOURCE_REF: South African Reserve Bank",
        "jurisdiction": "South Africa",
        "gap_reason": "",
    },
    "MEX": {
        "instrument": (
            "Central Bank target, money-market overnight rate (from "
            "2008-01-21); bank funding rate (1998-11-03 to 2008-01-20)"
        ),
        "target_or_effective": "target (overnight money-market target since 2008-01-21)",
        "central_bank": "Bank of Mexico",
        "breaks": (
            "SUPP_INFO_BREAKS: bank funding rate to 2008-01-20; central bank "
            "target rate (official policy rate) from 2008-01-21"
        ),
        "source": "BIS WS_CBPOL M; SOURCE_REF: Bank of Mexico",
        "jurisdiction": "Mexico",
        "gap_reason": "",
    },
}

# Euro-area XM (non-panel reference; the applicable jurisdiction for DEU
# from 1999-01). Transcribed from the live XM COMPILATION/SOURCE_REF.
EURO_AREA_INTERPRETATION = {
    "instrument": (
        "ECB official central bank steering rate: deposit facility rate, "
        "fixed rate (from 2024-09-18); main refinancing operations fixed rate "
        "(2008-10-15 to 2024-09-17); MRO minimum bid rate (2000-06-28 to "
        "2008-10-14); MRO fixed rate (1999-01-05 to 2000-06-27)"
    ),
    "target_or_effective": "official (fixed-rate tender / steering rate)",
    "central_bank": "European Central Bank",
    "breaks": (
        "Steering-rate changes per COMPILATION: 2000-06-28 (fixed -> minimum "
        "bid), 2008-10-15 (minimum bid -> fixed), 2024-09-18 (MRO -> deposit "
        "facility)"
    ),
    "source": "BIS WS_CBPOL M XM; SOURCE_REF: European Central Bank",
    "jurisdiction": "Euro area (applicable to Germany from 1999-01)",
}


def classify_error(exc: Exception) -> str:
    """Closed failure categories (same vocabulary as the U13 probe)."""
    if isinstance(exc, httpx.TransportError):
        return "network"
    if isinstance(exc, json.JSONDecodeError):
        return "parse_error"
    m = re.search(r"HTTP (\d{3})", str(exc))
    if m:
        status = int(m.group(1))
        if status == 429:
            return "rate_limited"
        if status in (401, 403):
            return "auth_refused"
        return "http_error"
    return "parse_error"


def get_json(
    client: httpx.Client, path: str, params: dict, cache_key: str, mode: str
) -> tuple[int, dict]:
    """One read-only GET with bounded retry; returns (status, parsed doc).

    ``mode``: "live" (fetch + write cache), "offline" (cache only), "refresh"
    (fetch, overwrite cache). Retries transport errors, 429/5xx and truncated
    bodies (JSON decode) - all observed-transient BIS conditions.
    """
    cache_file = CACHE_DIR / f"{cache_key}.json"
    if mode == "offline":
        if not cache_file.exists():
            raise FileNotFoundError(f"no cached response for {cache_key}")
        print(f"{cache_key}_cache_hit: true")
        return 200, json.loads(cache_file.read_text())
    last_exc: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = client.get(f"{BIS_BASE}{path}", params=params)
            if resp.status_code != 200:
                raise RuntimeError(f"HTTP {resp.status_code} for {cache_key}")
            doc = json.loads(resp.text)  # truncated transfer -> JSONDecodeError
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(resp.text)
            return resp.status_code, doc
        except Exception as exc:  # probe reports categories, then re-raises
            last_exc = exc
            category = classify_error(exc)
            transient = category in ("network", "parse_error", "rate_limited") or (
                category == "http_error"
                and re.search(r"HTTP (5\d\d)", str(exc)) is not None
            )
            print(f"{cache_key}_attempt{attempt}_category: {category}")
            if attempt == MAX_ATTEMPTS or not transient:
                raise
            time.sleep(BASE_DELAY * (2 ** (attempt - 1)))
    raise AssertionError(f"unreachable: {last_exc}")


def parse_urn(urn: str) -> tuple[str, str]:
    """``...=BIS:BIS_CBPOL(1.0)`` -> ("BIS_CBPOL", "1.0")."""
    tail = urn.rsplit("=", 1)[-1]
    m = re.match(r"([A-Za-z0-9_]+):([A-Za-z0-9_]+)\(([^)]+)\)", tail)
    if not m:
        raise ValueError(f"unparseable SDMX urn: {urn!r}")
    return m.group(2), m.group(3)


def series_entries(doc: dict) -> list[dict]:
    """Reduce an SDMX-JSON 2.0 data response to per-series dicts.

    Layout (U13-verified): data.structure (SINGULAR) .dimensions.series /
    .observation and .attributes.series / .observation; data.dataSets[0]
    .series keyed "freqIdx:areaIdx"; observations {timeIdx: [value, attr...]}.
    Attribute values keep BOTH id and name (free-text definitions live in
    one of them; no invented labels).
    """
    data = doc["data"]
    st = data["structure"]
    ds = data["dataSets"][0]
    series_dims = st["dimensions"]["series"]
    obs_dims = st["dimensions"]["observation"]
    ser_attrs = st.get("attributes", {}).get("series", [])
    obs_attrs = st.get("attributes", {}).get("observation", [])
    out = []
    for key, ser in ds.get("series", {}).items():
        parts = key.split(":")
        dims = {
            d["id"]: d["values"][int(parts[i])]["id"] for i, d in enumerate(series_dims)
        }
        attrs: dict[str, dict] = {}
        ser_idx = ser.get("attributes", []) or []
        for i, a in enumerate(ser_attrs):
            vals = a.get("values") or []
            idx = ser_idx[i] if i < len(ser_idx) else None
            if idx is not None and idx < len(vals):
                attrs[a["id"]] = {
                    "id": vals[idx].get("id"),
                    "name": vals[idx].get("name"),
                }
        obs: dict[str, object] = {}
        obs_attr_values: dict[str, dict[str, int]] = {}
        for ok, ov in ser.get("observations", {}).items():
            t = obs_dims[0]["values"][int(ok)]["id"]
            obs[t] = ov[0] if ov else None
            for j, a in enumerate(obs_attrs):
                idx = ov[j + 1] if ov and j + 1 < len(ov) else None
                vals = a.get("values") or []
                if idx is not None and idx < len(vals):
                    v = vals[idx]
                    text = v.get("name") or v.get("id") or ""
                    counts = obs_attr_values.setdefault(a["id"], {})
                    counts[text] = counts.get(text, 0) + 1
        out.append(
            {
                "key": key,
                "dims": dims,
                "attributes": attrs,
                "observations": obs,
                "obs_attr_counts": obs_attr_values,
            }
        )
    return out


def attr_text(entry: dict, attr_id: str) -> str:
    """Public text of one series attribute (name preferred, id fallback)."""
    v = entry["attributes"].get(attr_id) or {}
    return str(v.get("name") or v.get("id") or "")


def classify_convention(title: str, compilation: str) -> str:
    """Time convention from the BIS TITLE (COMPILATION fallback) - pure.

    Closed vocabulary: end_of_period / monthly_average / unclassified.
    Never guessed: anything the attributes do not state stays unclassified.
    """
    for text in (title.lower(), compilation.lower()):
        if "end of period" in text or "end-of-period" in text:
            return "end_of_period"
        if any(
            k in text
            for k in (
                "monthly average",
                "average of daily",
                "daily average",
                "period average",
                "average of the month",
            )
        ):
            return "monthly_average"
    return "unclassified"


def classify_target_effective(compilation: str) -> str:
    """Target-vs-effective hint from COMPILATION keywords - pure, honest."""
    low = compilation.lower()
    has_target = "target" in low
    has_effective = "effective" in low
    if has_target and has_effective:
        return "mixed (definition changed over time; see COMPILATION)"
    if has_target:
        return "target"
    if has_effective:
        return "effective"
    return "unclassified"


def coverage_stats(entry: dict) -> dict:
    obs = entry["observations"]
    periods = sorted(obs)
    non_null = [p for p in periods if obs[p] is not None]
    return {
        "n_obs": len(periods),
        "n_non_null": len(non_null),
        "n_missing": len(periods) - len(non_null),
        "first_period": periods[0] if periods else None,
        "last_period": periods[-1] if periods else None,
    }


def probe(mode: str) -> int:
    print(f"# U15 BIS probe {datetime.now(UTC).isoformat()} mode={mode}")
    print("# read-only GETs; keyless; no DB writes; output sanitized")
    results: dict[str, dict] = {}
    with httpx.Client(
        timeout=TIMEOUT, headers={"Accept": "application/json"}
    ) as client:
        # --- 1. dataflow structure (metadata first) -------------------------
        status, doc = get_json(
            client,
            f"/structure/dataflow/BIS/{DATAFLOW}/latest",
            {"format": "sdmx-json"},
            "dataflow",
            mode,
        )
        df = doc["data"]["dataflows"][0]
        dsd_id, dsd_version = parse_urn(df["structure"])
        meta = {
            "dataflow_name": df.get("name"),
            "dataflow_description": df.get("description"),
        }
        print(f"dataflow_http_status: {status}")
        print(f"dataflow_id: {df['id']} version: {df['version']}")
        print(f"dataflow_name: {df.get('name')}")
        print(f"dataflow_description: {df.get('description')}")
        print(f"dsd_urn_resolved: {dsd_id}({dsd_version})")

        # --- 2. DSD ----------------------------------------------------------
        status, doc = get_json(
            client,
            f"/structure/datastructure/BIS/{dsd_id}/{dsd_version}",
            {"format": "sdmx-json"},
            "dsd",
            mode,
        )
        dsd = doc["data"]["dataStructures"][0]
        comps = dsd["dataStructureComponents"]
        dims = comps["dimensionList"]["dimensions"]
        cl_urn = None
        for d in dims:
            enum = d.get("localRepresentation", {}).get("enumeration")
            print(
                f"dsd_dimension: {d['id']} position={d.get('position')} codelist={enum}"
            )
            if d["id"] == "REF_AREA" and enum:
                cl_urn = enum
        attr_ids = [
            a["id"] for a in comps.get("attributeList", {}).get("attributes", [])
        ]
        meta["dsd_attributes"] = attr_ids
        print(f"dsd_attributes: {attr_ids}")
        if cl_urn is None:
            raise ValueError("DSD has no REF_AREA codelist enumeration")
        cl_id, cl_version = parse_urn(cl_urn)

        # --- 3. codelist (2.0: items under 'codes', NOT 'items') -------------
        status, doc = get_json(
            client,
            f"/structure/codelist/BIS/{cl_id}/{cl_version}",
            {"format": "sdmx-json"},
            "codelist",
            mode,
        )
        cl = doc["data"]["codelists"][0]
        if "codes" not in cl:
            raise ValueError("codelist response has no 'codes' key (2.0 shape)")
        names = {v["id"]: v.get("name", "") for v in cl["codes"]}
        meta["codelist_count"] = len(names)
        print(f"codelist_http_status: {status} count: {len(names)}")

        # --- 4. coverage: series keys only, FULL time range ------------------
        status, doc = get_json(
            client,
            f"/data/dataflow/BIS/{DATAFLOW}/{DATAFLOW_VERSION}",
            {"detail": "serieskeysonly", "format": "sdmx-json"},
            "coverage",
            mode,
        )
        cov_entries = series_entries(doc)
        economies: dict[str, set] = {}
        for e in cov_entries:
            economies.setdefault(e["dims"]["REF_AREA"], set()).add(e["dims"]["FREQ"])
        print(f"coverage_http_status: {status}")
        print(f"coverage_series_count: {len(cov_entries)}")
        print(f"coverage_economies_count: {len(economies)}")
        print(
            f"coverage_freq_values: {sorted({f for fs in economies.values() for f in fs})}"
        )
        panel_ok = True
        for iso3, area in PANEL_REF_AREA.items():
            freqs = sorted(economies.get(area, set()))
            present = "M" in freqs and "D" in freqs
            name_match = names.get(area, "") == CODELIST_NAMES[iso3]
            panel_ok = panel_ok and present and name_match
            print(
                f"panel_{iso3}: ref_area={area} codelist_name={names.get(area)!r} "
                f"name_match={name_match} freqs={freqs} present={present}"
            )
        print(f"all_10_panel_mappings_verified: {panel_ok}")
        print(f"euro_area_XM_present: {sorted(economies.get(EURO_AREA, set()))}")

        # --- 5. per-economy MONTHLY full history + definitions ---------------
        targets = list(PANEL_REF_AREA.items()) + [("XM", EURO_AREA)]
        for iso3, area in targets:
            key = f"data_{area}_M"
            try:
                status, doc = get_json(
                    client,
                    f"/data/dataflow/BIS/{DATAFLOW}/{DATAFLOW_VERSION}",
                    {"c[REF_AREA]": area, "c[FREQ]": "M", "format": "sdmx-json"},
                    key,
                    mode,
                )
            except Exception as exc:  # noqa: BLE001 - gaps reported honestly
                print(f"{key}_http_status: failed category={classify_error(exc)}")
                results[iso3] = {"error": classify_error(exc), "ref_area": area}
                continue
            entries = [
                e
                for e in series_entries(doc)
                if e["dims"].get("REF_AREA") == area and e["dims"].get("FREQ") == "M"
            ]
            if len(entries) != 1:
                print(f"{key}_series_count_unexpected: {len(entries)}")
                results[iso3] = {"error": "unexpected_series_count", "ref_area": area}
                continue
            e = entries[0]
            stats = coverage_stats(e)
            title = attr_text(e, "TITLE")
            compilation = attr_text(e, "COMPILATION")
            source_ref = attr_text(e, "SOURCE_REF")
            convention = classify_convention(title, compilation)
            results[iso3] = {
                "ref_area": area,
                "http_status": status,
                "stats": stats,
                "title": title,
                "compilation": compilation,
                "source_ref": source_ref,
                "unit_measure": attr_text(e, "UNIT_MEASURE"),
                "decimals": attr_text(e, "DECIMALS"),
                "time_format": attr_text(e, "TIME_FORMAT"),
                "obs_status_series": attr_text(e, "OBS_STATUS"),
                "supp_info_breaks": attr_text(e, "SUPP_INFO_BREAKS"),
                "obs_attr_counts": e["obs_attr_counts"],
                "attributes": e["attributes"],
                "convention": convention,
                "target_effective": classify_target_effective(compilation),
            }
            r = results[iso3]
            print(f"{key}_http_status: {status}")
            print(f"{key}_dims: {e['dims']}")
            print(
                f"{key}_coverage: n_obs={stats['n_obs']} non_null={stats['n_non_null']} "
                f"missing={stats['n_missing']} first={stats['first_period']} "
                f"last={stats['last_period']}"
            )
            print(f"{key}_TITLE: {title}")
            print(f"{key}_COMPILATION: {compilation}")
            print(f"{key}_SOURCE_REF: {source_ref}")
            print(
                f"{key}_UNIT_MEASURE: {r['unit_measure']} DECIMALS: {r['decimals']} "
                f"TIME_FORMAT: {r['time_format']}"
            )
            print(f"{key}_OBS_STATUS_series: {r['obs_status_series']!r}")
            print(f"{key}_SUPP_INFO_BREAKS: {r['supp_info_breaks']!r}")
            print(f"{key}_obs_attr_counts: {e['obs_attr_counts']}")
            print(f"{key}_convention: {convention}")
            print(f"{key}_target_effective: {r['target_effective']}")
            # Full attribute id/name pairs (public metadata) for provenance.
            for aid, v in e["attributes"].items():
                print(f"{key}_attr_{aid}: id={v['id']!r} name={v['name']!r}")
    write_evidence(results, panel_ok, economies, names, meta)
    print("# probe completed (gaps, if any, are reported above and in the evidence)")
    return 0


def write_evidence(
    results: dict[str, dict],
    panel_ok: bool,
    economies: dict,
    names: dict,
    meta: dict,
) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for iso3, area in list(PANEL_REF_AREA.items()) + [("XM", EURO_AREA)]:
        r = results.get(iso3, {})
        stats = r.get("stats", {})
        rows.append(
            {
                "iso3": iso3 if iso3 in PANEL_REF_AREA else "n/a",
                "country_name": PANEL_NAMES.get(
                    iso3, "Euro area (non-panel reference)"
                ),
                "ref_area": area,
                "panel": iso3 in PANEL_REF_AREA,
                "freq": "M",
                "series_present": "error" not in r,
                "n_obs": stats.get("n_obs", 0),
                "n_non_null": stats.get("n_non_null", 0),
                "n_missing": stats.get("n_missing", 0),
                "first_period": stats.get("first_period") or "",
                "last_period": stats.get("last_period") or "",
                "convention": r.get("convention", "unavailable"),
                "target_or_effective": r.get("target_effective", "unavailable"),
                "unit_measure": r.get("unit_measure", ""),
                "decimals": r.get("decimals", ""),
                "source_ref": r.get("source_ref", ""),
                "title": r.get("title", ""),
                "gap_reason": r.get("error")
                or INTERPRETATIONS.get(iso3, {}).get("gap_reason", ""),
            }
        )
    csv_path = EVIDENCE_DIR / "rates-coverage.csv"
    with csv_path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(
        f"evidence_written: {csv_path.relative_to(EVIDENCE_DIR.parent.parent)} rows={len(rows)}"
    )

    md = [
        "# U15 BIS WS_CBPOL - source-verified rate definitions (sanitized)",
        "",
        f"Probe date: {datetime.now(UTC).date().isoformat()}. All requests anonymous",
        "read-only GETs to stats.bis.org (keyless; no key sent, no DB writes).",
        "Raw provider responses cached in /tmp/u15_probe/ ONLY (never committed).",
        "License (data.bis.org/help/legal): unrestricted WITH citation; no",
        "implied BIS endorsement. Source: BIS WS_CBPOL 'Central bank policy rates'.",
        "",
        "## 1. Metadata verification (fetched BEFORE any data)",
        "",
        f"- Dataflow: WS_CBPOL 1.0 '{meta.get('dataflow_name')}' -",
        f"  description: {meta.get('dataflow_description')}",
        f"- DSD BIS_CBPOL(1.0) attributes: {meta.get('dsd_attributes')}",
        f"- Codelist CL_BIS_GL_REF_AREA(1.0): {meta.get('codelist_count')} codes",
        "  (items under `codes`, NOT `items` - SDMX-JSON 2.0)",
        "- All 10 panel ISO3->REF_AREA mappings verified against codelist names",
        f"  AND serieskeysonly coverage (D+M each): {panel_ok}",
        "  (KR is named 'Korea' in the BIS codelist = Republic of Korea; the",
        "  scope display name 'South Korea' is a naming difference, not a gap)",
        f"- Coverage: {sum(len(v) for v in economies.values())} series over",
        (
            f"  {len(economies)} economies; euro-area XM present: "
            f"{sorted(economies.get(EURO_AREA, set()))}"
        ),
        "",
        "| ISO3 | REF_AREA | codelist name | frequencies |",
        "| --- | --- | --- | --- |",
    ]
    for iso3, area in PANEL_REF_AREA.items():
        md.append(
            f"| {iso3} | {area} | {names.get(area, '?')} | "
            f"{','.join(sorted(economies.get(area, set())))} |"
        )
    md += [
        "",
        "## 2. Curated definitions table (transcribed from the attributes below)",
        "",
        "| ISO3 | instrument | target/effective | convention | central bank | breaks | source | jurisdiction | native freq | REF_AREA |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for iso3, area in PANEL_REF_AREA.items():
        it = INTERPRETATIONS.get(iso3)
        r = results.get(iso3, {})
        if it:
            md.append(
                f"| {iso3} | {it['instrument']} | {it['target_or_effective']} | "
                f"{r.get('convention', '?')} | {it['central_bank']} | {it['breaks']} | "
                f"{it['source']} | {it['jurisdiction']} | M (D also published) | {area} |"
            )
        else:
            md.append(
                f"| {iso3} | pending | pending | {r.get('convention', '?')} | "
                f"pending | pending | pending | pending | M | {area} |"
            )
    md += [
        "",
        "## 3. Per-economy BIS attribute provenance (verbatim public metadata)",
        "",
    ]
    for iso3, area in list(PANEL_REF_AREA.items()) + [("XM", EURO_AREA)]:
        r = results.get(iso3, {})
        label = PANEL_NAMES.get(iso3, "Euro area (non-panel reference)")
        md.append(
            f"### {iso3 if iso3 in PANEL_REF_AREA else 'XM'} - {label} (REF_AREA {area}, FREQ M)"
        )
        md.append("")
        if "error" in r:
            md.append(
                f"GAP: fetch failed, category `{r['error']}` (recorded honestly)."
            )
            md.append("")
            continue
        s = r["stats"]
        md += [
            f"- Coverage: {s['n_obs']} monthly observations, {s['n_non_null']} non-null,",
            f"  {s['n_missing']} missing; {s['first_period']} .. {s['last_period']}",
            f"- TITLE: {r['title']}",
            f"- COMPILATION: {r['compilation']}",
            f"- SOURCE_REF: {r['source_ref']}",
            f"- UNIT_MEASURE: {r['unit_measure']}; DECIMALS: {r['decimals']};",
            f"  TIME_FORMAT: {r['time_format']}",
            f"- OBS_STATUS (series level): {r['obs_status_series'] or '(none)'}",
            f"- SUPP_INFO_BREAKS: {r['supp_info_breaks'] or '(none)'}",
            f"- Observation-level attribute value counts: {r['obs_attr_counts']}",
            f"- Derived convention (TITLE/COMPILATION keywords): {r['convention']}",
            f"- Derived target/effective hint (COMPILATION keywords): {r['target_effective']}",
            "",
        ]
    md += [
        "## 4. DEU jurisdiction resolution (DE vs XM)",
        "",
        "**Finding (live attributes, 2026-12-16): the BIS DE national series is",
        "DISCONTINUED at 1998-12.** DE COMPILATION (verbatim): 'From 1 Jan 1999",
        "onwards: the series is discontinued as Germany joined the euro area;",
        "from 1 Jan 1985 to 31 Dec 1998: repo rate; from 1 Jan 1979 to 31 Dec",
        "1984: Lombard rate; prior to 31 Dec 1978: discount rate.' DE coverage:",
        "1948-07 .. 1998-12 (606 monthly observations, 0 missing).",
        "",
        "The applicable jurisdiction for Germany from 1999-01 is the EURO AREA",
        "(XM, SOURCE_REF: European Central Bank). XM COMPILATION (verbatim;",
        "middle segments abridged with '...' - full text in section 3):",
        "'From 18 Sep 2024 onwards: official central bank steering rate is the",
        "deposit facility rate, fixed rate; from 15 Oct 2008 to 17 Sep 2024:",
        "official central bank liquidity providing, main refinancing operations,",
        "fixed rate; from 28 Jun 2000 to 14 Oct 2008: ... minimum bid rate; from",
        "5 Jan 1999 to 27 Jun 2000: ... fixed rate.' XM coverage: 1999-01 ..",
        "2026-11 (335 monthly observations). Note: since 2024-09-18 the ECB",
        "steering rate is the DEPOSIT FACILITY rate, not the MRO rate.",
        "",
        "Resolution: the DEU data line fetches the national DE series ONLY",
        "(1948-07..1998-12) and records the 1999+ gap honestly; the registry",
        "labels the post-1999 jurisdiction euro area (ECB) and documents the XM",
        "definition. A Bundesbank definition is NEVER spliced with the ECB rate.",
        "",
        "Curated XM (euro-area reference) definition:",
        "",
        "| field | value |",
        "| --- | --- |",
    ]
    for k, v in EURO_AREA_INTERPRETATION.items():
        md.append(f"| {k} | {v} |")
    md += [
        "",
        "## 5. Convention distinction (never mixed)",
        "",
    ]
    by_conv: dict[str, list[str]] = {}
    for iso3 in PANEL_REF_AREA:
        conv = results.get(iso3, {}).get("convention", "unavailable")
        by_conv.setdefault(conv, []).append(iso3)
    for conv, iso3s in sorted(by_conv.items()):
        md.append(f"- {conv}: {', '.join(iso3s)}")
    md += [
        "",
        "Month-end (end_of_period) and monthly_average are DIFFERENT conventions;",
        "the dashboard labels each economy's convention and never treats them as",
        "one measure. Unclassified/unavailable stays explicit, never guessed.",
        "",
        "## 6. Gaps and limitations",
        "",
        "- BIS US = mid-point of the Fed TARGET range (since 19 Dec 1985); it is",
        "  NOT the FRED FEDFUNDS effective rate (MacroPulse policy_rate). Never",
        "  interchangeable.",
        "- Snapshot semantics: vintage = retrieval date; release_time = the",
        "  documented S06 retrieval proxy, NOT a claimed official release date.",
        "- Missing observations stay None with a reason; never zero-filled.",
        "- Cross-country comparability is limited: national instruments differ",
        "  (target vs effective, corridor vs floor); comparisons are descriptive.",
        "- UNIT_MEASURE and TIME_FORMAT attributes are EMPTY in every WS_CBPOL",
        "  series response (verified live); DECIMALS id=4 ('Four'). Values are",
        "  percent per annum (catalog unit; corroborated by COMPILATION wording",
        "  such as Japan's 'around 1.25 percent'). Recorded honestly, not guessed.",
        "- Series-level OBS_STATUS is empty; observation-level OBS_STATUS is",
        "  'Normal value' and OBS_CONF 'Free' for every fetched observation;",
        "  no OBS_PRE_BREAK values were present. Definition breaks are carried",
        "  by COMPILATION and SUPP_INFO_BREAKS instead.",
        "- Coverage gaps at probe time (2026-12-16): DEU national series ends",
        "  1998-12 (discontinued, euro adoption); India ends 2026-09 (2026-10/11",
        "  not yet published). All other panel series run through 2026-11.",
        "- No panel economy uses a monthly-average convention: every TITLE says",
        "  'End of period'. The monthly_average vocabulary stays supported so a",
        "  future definition change can never be silently mixed with month-end.",
        "",
    ]
    md_path = EVIDENCE_DIR / "rates-definitions.md"
    md_path.write_text("\n".join(md))
    print(f"evidence_written: {md_path.relative_to(EVIDENCE_DIR.parent.parent)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--offline", action="store_true", help="replay /tmp cache only")
    group.add_argument("--refresh", action="store_true", help="force live GETs")
    args = parser.parse_args()
    mode = "offline" if args.offline else ("refresh" if args.refresh else "live")
    try:
        return probe(mode)
    except Exception as exc:  # noqa: BLE001 - unexpected tooling error
        print(f"TOOLING_ERROR category={classify_error(exc)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
