"""U15 read-only World Bank constant-LCU GDP coverage probe (subagent A).

Fetches ``NY.GDP.MKTP.KN`` ("GDP (constant LCU)") for ALL TEN panel
economies (scope.COUNTRIES) through the EXISTING keyless
``WorldBankConnector`` (reused verbatim) and verifies, per economy:

- the ISO3 -> WB country mapping resolves (every served row's
  ``countryiso3code`` equals the requested ISO3; the WB economy id/name
  and the indicator id/name are recorded from the public payload);
- the year span (min/max observed year AND min/max served year), the
  non-null vs null year counts, and every missing year with its reason
  (``value: null`` -> ``wb_missing_value`` - a source-confirmed gap,
  never zero-filled);
- the pagination metadata (page/pages/per_page/total/lastupdated):
  coverage is concluded ONLY when ``pages == 1`` and ``total`` equals the
  parsed row count - never from page 1 alone.

It then computes the USA+CHN common-base analysis from the REAL fetched
values: the earliest COMMON base year (both observed and strictly
positive), the number of common annual years (>= 10 required), the base
values at full precision, and hand-computed indexed values
I(t) = 100 * GDP(t) / GDP(base) for a few common years. The arithmetic is
plain float math on the fetched raw values (the U06 indexing engine is
NOT imported - expectations are never read back from the code under
test) and is cross-checked against EXACT rational arithmetic
(fractions.Fraction). I(base) = 100.0 EXACTLY by definition (the engine
special-cases the base because 100.0*x/x is not always exactly 100.0 in
IEEE754).

Every request is a read-only GET to api.worldbank.org (keyless - no key
exists, none is loaded, .env.local is never read). Bounded retries reuse
``ops.retry.fetch_with_retries`` (3 attempts, sleeps 1 s then 2 s; only
429/5xx/transport errors retry). NOTHING is written to any database; the
only files written are the sanitized evidence artifacts
``evidence/U15/gdp-coverage.csv`` and ``evidence/U15/gdp-coverage.md``.
Output is sanitized: booleans, HTTP statuses, counts, year spans and
public metadata only - no keys, no key-bearing URLs, no raw archives.
``vintage`` is the retrieval date (WB serves the current snapshot only;
no per-observation release timestamp exists - never a claimed release).

Run:
    env -u NEON_DATABASE_URL -u DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
        ~/venvs/mp-dev/bin/python scripts/u15_gdp_probe.py

Exit 0 = the probe COMPLETED (a genuinely missing economy/year is a valid
result, recorded honestly by category); 1 = an unexpected tooling error.
"""

from __future__ import annotations

import csv
import json
import re
import sys
import time
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

import httpx

from macropulse.connectors.base import ConnectorError
from macropulse.connectors.worldbank import WorldBankConnector
from macropulse.ops.retry import fetch_with_retries
from macropulse.scope import COUNTRIES

CODE = "NY.GDP.MKTP.KN"
INDICATOR_ID = "gdp_real_level"
UNIT = "constant_local_currency"  # catalog unit token; WB row 'unit' is empty
WB_BASE = "https://api.worldbank.org/v2"
EVIDENCE_DIR = Path(__file__).resolve().parent.parent / "evidence" / "U15"
TIMEOUT = 60.0  # same as the connectors
MIN_COMMON_YEARS = 10  # contract acceptance gate 1
FOCUS = ("USA", "CHN")  # the two GDP paths pinned by the contract

CSV_COLUMNS = [
    "country_iso3",
    "wb_country_id",
    "wb_country_name",
    "mapping_ok",
    "fetch_ok",
    "category",
    "http_status",
    "attempts",
    "indicator_code",
    "indicator_name_wb",
    "unit_catalog",
    "evidence_label",
    "served_year_min",
    "served_year_max",
    "observed_year_min",
    "observed_year_max",
    "non_null_years",
    "null_years",
    "missing_years_with_reasons",
    "page",
    "pages",
    "per_page",
    "total",
    "single_page_covers_total",
    "lastupdated",
    "vintage_retrieval_proxy",
]


def classify_error(exc: Exception) -> str:
    """Closed failure categories (mirrors the U13 probe's reporting)."""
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
    if isinstance(exc, ConnectorError):
        return "parse_error"
    return "unknown_error"


def parse_pagination(payload: str) -> dict:
    """The WB metadata block (page/pages/per_page/total/lastupdated)."""
    doc = json.loads(payload)
    if not isinstance(doc, list) or not doc or not isinstance(doc[0], dict):
        raise ConnectorError("WB response has no metadata block")
    meta = doc[0]
    if "message" in meta:
        raise ConnectorError(f"World Bank error: {meta['message']}")
    return {
        k: meta.get(k) for k in ("page", "pages", "per_page", "total", "lastupdated")
    }


def parse_mapping(payload: str, iso3: str) -> dict:
    """Verify the ISO3 -> WB mapping from the served rows themselves.

    Every row must carry ``countryiso3code == iso3`` and the requested
    indicator id; the WB economy id (ISO2) and name are public metadata.
    """
    doc = json.loads(payload)
    rows = doc[1] if isinstance(doc, list) and len(doc) > 1 else None
    rows = rows or []
    iso3_codes = {r.get("countryiso3code") for r in rows}
    wb_ids = {r.get("country", {}).get("id") for r in rows}
    wb_names = {r.get("country", {}).get("value") for r in rows}
    ind_ids = {r.get("indicator", {}).get("id") for r in rows}
    ind_names = {r.get("indicator", {}).get("value") for r in rows}
    return {
        "rows": len(rows),
        "mapping_ok": bool(rows) and iso3_codes == {iso3} and ind_ids == {CODE},
        "wb_country_id": next(iter(wb_ids)) if len(wb_ids) == 1 else None,
        "wb_country_name": next(iter(wb_names)) if len(wb_names) == 1 else None,
        "indicator_name_wb": next(iter(ind_names)) if len(ind_names) == 1 else None,
        "distinct_years": len({str(r.get("date")) for r in rows}) == len(rows),
    }


def fetch_economy(conn: WorldBankConnector, iso3: str) -> dict:
    """One economy's sanitized coverage record (read-only, bounded retry)."""
    record: dict = {
        "country_iso3": iso3,
        "fetch_ok": False,
        "category": "unknown_error",
        "http_status": None,
        "attempts": 0,
        "mapping_ok": False,
        "wb_country_id": None,
        "wb_country_name": None,
        "indicator_name_wb": None,
        "evidence_label": None,
        "served_year_min": None,
        "served_year_max": None,
        "observed_year_min": None,
        "observed_year_max": None,
        "non_null_years": 0,
        "null_years": 0,
        "missing_years_with_reasons": "",
        "page": None,
        "pages": None,
        "per_page": None,
        "total": None,
        "single_page_covers_total": False,
        "lastupdated": None,
        "vintage_retrieval_proxy": None,
        "observed": {},
        "nulls": [],
    }
    retries_seen = 0

    def _on_retry(attempt: int, delay: float, exc: Exception) -> None:
        nonlocal retries_seen
        retries_seen = attempt
        print(
            f"  retry {iso3}: attempt={attempt} delay_s={delay} "
            f"category={classify_error(exc)}"
        )

    try:
        outcome = fetch_with_retries(
            lambda: conn.fetch_indicator(CODE, iso3), on_retry=_on_retry
        )
    except Exception as exc:  # noqa: BLE001 - probe reports categories
        record["category"] = classify_error(exc)
        record["attempts"] = retries_seen + 1
        m = re.search(r"HTTP (\d{3})", str(exc))
        record["http_status"] = int(m.group(1)) if m else None
        return record
    series = outcome.series
    record["fetch_ok"] = True
    record["category"] = "ok"
    record["http_status"] = 200  # the connector raises on any non-200
    record["attempts"] = outcome.attempts
    record["evidence_label"] = series.evidence_label
    record["vintage_retrieval_proxy"] = series.retrieval_time.date().isoformat()

    mapping = parse_mapping(series.raw_payload, iso3)
    record["mapping_ok"] = mapping["mapping_ok"]
    record["wb_country_id"] = mapping["wb_country_id"]
    record["wb_country_name"] = mapping["wb_country_name"]
    record["indicator_name_wb"] = mapping["indicator_name_wb"]

    meta = parse_pagination(series.raw_payload)
    for k in ("page", "pages", "per_page", "total", "lastupdated"):
        record[k] = meta[k]
    # Coverage is concluded ONLY when one page provably carries the total.
    record["single_page_covers_total"] = meta.get("pages") == 1 and meta.get(
        "total"
    ) == len(series.points)

    served_years = sorted(p.period.year for p in series.points)
    observed = {p.period.year: p.value for p in series.points if p.value is not None}
    nulls = [
        (p.period.year, p.missing_reason or "no reason recorded")
        for p in series.points
        if p.value is None
    ]
    record["observed"] = observed
    record["nulls"] = nulls
    record["non_null_years"] = len(observed)
    record["null_years"] = len(nulls)
    record["missing_years_with_reasons"] = ";".join(f"{y}:{r}" for y, r in nulls)
    if served_years:
        record["served_year_min"] = served_years[0]
        record["served_year_max"] = served_years[-1]
    if observed:
        record["observed_year_min"] = min(observed)
        record["observed_year_max"] = max(observed)
    return record


def fetch_indicator_metadata() -> dict:
    """Public indicator metadata (name / definition / source organization)."""
    out: dict = {"http_status": None, "category": "unknown_error"}
    with httpx.Client(timeout=TIMEOUT) as client:
        for attempt in range(3):
            try:
                resp = client.get(
                    f"{WB_BASE}/indicator/{CODE}", params={"format": "json"}
                )
            except httpx.TransportError as exc:
                out["category"] = classify_error(exc)
                if attempt == 2:
                    return out
                time.sleep(1.0 * (2**attempt))
                continue
            out["http_status"] = resp.status_code
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                out["category"] = (
                    "rate_limited" if resp.status_code == 429 else "http_error"
                )
                time.sleep(1.0 * (2**attempt))
                continue
            if resp.status_code != 200:
                out["category"] = "http_error"
                return out
            try:
                doc = resp.json()
                ind = doc[1][0]
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                out["category"] = classify_error(exc)
                return out
            out["category"] = "ok"
            out["name"] = ind.get("name")
            note = (ind.get("sourceNote") or "").strip()
            out["source_note_excerpt"] = note[:300]
            org = ind.get("sourceOrganization") or ""
            out["source_organization_excerpt"] = org[:200]
            return out
    return out


def analyze_common_base(records: dict[str, dict]) -> dict | None:
    """USA+CHN earliest eligible COMMON base + hand-computed indexed values.

    Pure arithmetic on the fetched raw values (the indexing engine is NOT
    imported). Every float expectation is cross-checked against exact
    rational arithmetic (Fraction); I(base) = 100.0 EXACTLY by definition.
    """
    usa, chn = records.get("USA"), records.get("CHN")
    if not (usa and chn and usa["fetch_ok"] and chn["fetch_ok"]):
        return None
    obs = {"USA": usa["observed"], "CHN": chn["observed"]}
    common = sorted(
        y
        for y in set(obs["USA"]) & set(obs["CHN"])
        if obs["USA"][y] > 0 and obs["CHN"][y] > 0
    )
    if not common:
        return {"n_common_years": 0, "earliest_common_base": None}
    base_year = common[0]
    bases = {c: obs[c][base_year] for c in FOCUS}
    # A few common sample years: the base, base+10, 2000, the latest common.
    samples = sorted({base_year, base_year + 10, 2000, common[-1]} & set(common))
    indexed: dict[str, dict[int, float]] = {c: {} for c in FOCUS}
    exact_max_rel_diff = 0.0
    for c in FOCUS:
        for y in samples:
            if y == base_year:
                indexed[c][y] = 100.0  # by definition (engine special case)
                continue
            value = 100.0 * obs[c][y] / bases[c]
            indexed[c][y] = value
            exact = float(Fraction(100) * Fraction(obs[c][y]) / Fraction(bases[c]))
            rel = abs(value - exact) / abs(exact) if exact else 0.0
            exact_max_rel_diff = max(exact_max_rel_diff, rel)
    return {
        "base_year": base_year,
        "base_values": bases,
        "n_common_years": len(common),
        "common_year_min": common[0],
        "common_year_max": common[-1],
        "common_years_enough": len(common) >= MIN_COMMON_YEARS,
        "sample_years": samples,
        "raw": {c: {y: obs[c][y] for y in samples} for c in FOCUS},
        "indexed": indexed,
        "base_exact_100": all(indexed[c][base_year] == 100.0 for c in FOCUS),
        "exact_rational_max_rel_diff": exact_max_rel_diff,
    }


def write_csv(records: list[dict], path: Path) -> None:
    with path.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_COLUMNS)
        for r in records:
            writer.writerow(
                [
                    r["country_iso3"],
                    r["wb_country_id"] or "",
                    r["wb_country_name"] or "",
                    r["mapping_ok"],
                    r["fetch_ok"],
                    r["category"],
                    r["http_status"] if r["http_status"] is not None else "",
                    r["attempts"],
                    CODE,
                    r["indicator_name_wb"] or "",
                    UNIT,
                    r["evidence_label"] or "",
                    r["served_year_min"] if r["served_year_min"] is not None else "",
                    r["served_year_max"] if r["served_year_max"] is not None else "",
                    r["observed_year_min"]
                    if r["observed_year_min"] is not None
                    else "",
                    r["observed_year_max"]
                    if r["observed_year_max"] is not None
                    else "",
                    r["non_null_years"],
                    r["null_years"],
                    r["missing_years_with_reasons"],
                    r["page"] if r["page"] is not None else "",
                    r["pages"] if r["pages"] is not None else "",
                    r["per_page"] if r["per_page"] is not None else "",
                    r["total"] if r["total"] is not None else "",
                    r["single_page_covers_total"],
                    r["lastupdated"] or "",
                    r["vintage_retrieval_proxy"] or "",
                ]
            )


def write_md(
    records: list[dict], meta: dict, analysis: dict | None, path: Path, run_ts: str
) -> None:
    lines = [
        "# U15 - World Bank constant-LCU GDP levels: 10-economy coverage",
        "",
        f"Probe run {run_ts} - `scripts/u15_gdp_probe.py` (read-only GETs only;",
        "keyless World Bank API v2; no database write; no key loaded; bounded",
        "retries: 3 attempts, sleeps 1 s / 2 s on 429/5xx/transport errors).",
        "",
        f"Indicator: `{CODE}` - catalog id `{INDICATOR_ID}`, unit token",
        f"`{UNIT}` (annual, not seasonally adjusted). WB metadata:",
        "",
        f"- name: {meta.get('name')!r}",
        f"- http_status: {meta.get('http_status')} - category: {meta.get('category')}",
        f"- sourceNote excerpt: {meta.get('source_note_excerpt', '')!r}",
        f"- sourceOrganization excerpt: {meta.get('source_organization_excerpt', '')!r}",
        "",
        "## Coverage table (all 10 panel economies)",
        "",
        "Mapping verified from the served rows themselves: every row's",
        "`countryiso3code` equals the requested ISO3 and the indicator id equals",
        f"`{CODE}`. Coverage is concluded ONLY when `pages == 1` AND `total`",
        "equals the parsed row count (never from page 1 alone).",
        "",
        "| ISO3 | WB economy | WB id | mapping ok | observed span | non-null | null | page/pages/per_page/total | single page covers total |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in records:
        span = (
            f"{r['observed_year_min']}-{r['observed_year_max']}"
            if r["observed_year_min"] is not None
            else "none"
        )
        pagination = (
            f"{r['page']}/{r['pages']}/{r['per_page']}/{r['total']}"
            if r["fetch_ok"]
            else "n/a"
        )
        lines.append(
            f"| {r['country_iso3']} | {r['wb_country_name'] or '?'} "
            f"| {r['wb_country_id'] or '?'} | {r['mapping_ok']} | {span} "
            f"| {r['non_null_years']} | {r['null_years']} | {pagination} "
            f"| {r['single_page_covers_total']} |"
        )
    lines += [
        "",
        "## Gap reasons",
        "",
        "Missing vocabulary: `wb_missing_value` = the provider itself returned",
        "`value: null` for that year (a source-confirmed gap, NOT a retrieval",
        "omission). A year with no row at all would be a `no_record` gap.",
        "Missing years stay missing - never zero-filled, never interpolated.",
        "This file reflects the LATEST probe run; a transient fetch failure",
        "(network / 5xx) is NOT a data gap - it is recorded per economy below",
        "and resolved by re-running the probe (bounded retries already ran).",
        "",
    ]
    any_gap = False
    for r in records:
        if not r["fetch_ok"]:
            any_gap = True
            lines.append(
                f"- {r['country_iso3']}: FETCH FAILED - category "
                f"`{r['category']}` (http_status {r['http_status']}, "
                f"attempts {r['attempts']}); no coverage concluded, nothing "
                "fabricated. A transient fetch failure is NOT evidence that "
                "the economy lacks KN data - re-run the probe."
            )
        elif r["nulls"]:
            any_gap = True
            detail = ", ".join(f"{y} ({reason})" for y, reason in r["nulls"])
            lines.append(f"- {r['country_iso3']}: null years - {detail}.")
        elif not r["single_page_covers_total"]:
            any_gap = True
            lines.append(
                f"- {r['country_iso3']}: pagination not proven complete "
                f"(pages={r['pages']}, total={r['total']}); coverage NOT concluded."
            )
    if not any_gap:
        lines.append(
            "- None: every economy resolved its mapping and every served year"
            " carries a non-null value; one page provably covers each total."
        )
    lines += [
        "",
        "## USA + CHN common-base analysis (REAL fetched values)",
        "",
    ]
    if analysis is None or analysis.get("base_year") is None:
        lines.append(
            "UNAVAILABLE: USA/CHN fetch failed or no common observed strictly"
            " positive year exists - recorded honestly, nothing fabricated."
        )
    else:
        base_year = analysis["base_year"]
        lines += [
            f"- Earliest eligible COMMON base year: **{base_year}** (both USA",
            "  and CHN observed and strictly positive there; one common base",
            "  period for both, each rebased to its OWN value = 100.0 EXACTLY).",
            (
                f"- Common annual years (both observed, strictly positive): "
                f"**{analysis['n_common_years']}** "
                f"({analysis['common_year_min']}-{analysis['common_year_max']}); "
                f">= {MIN_COMMON_YEARS} required: {analysis['common_years_enough']}."
            ),
            "- Base values (full precision repr):",
        ]
        for c in FOCUS:
            lines.append(f"  - {c}: {analysis['base_values'][c]!r}")
        lines += [
            "",
            "Hand-computed indexed values I(t) = 100 * GDP(t) / GDP(base) -",
            "plain arithmetic on the fetched raw values, computed INDEPENDENTLY",
            "of the U06 indexing engine (never read back from the code under",
            "test) and cross-checked against exact rational arithmetic",
            (
                "(fractions.Fraction; max relative difference "
                f"{analysis['exact_rational_max_rel_diff']!r}). At the base year the"
            ),
            "index is 100.0 EXACTLY by definition (the engine special-cases the",
            "base because 100.0*x/x is not always exactly 100.0 in IEEE754).",
            "",
            "| year | USA raw (constant LCU) | USA indexed | CHN raw (constant LCU) | CHN indexed |",
            "| --- | --- | --- | --- | --- |",
        ]
        for y in analysis["sample_years"]:
            lines.append(
                f"| {y} | {analysis['raw']['USA'][y]!r} "
                f"| {analysis['indexed']['USA'][y]!r} "
                f"| {analysis['raw']['CHN'][y]!r} "
                f"| {analysis['indexed']['CHN'][y]!r} |"
            )
        lines += [
            "",
            f"Both == 100.0 EXACTLY at base {base_year}: {analysis['base_exact_100']}.",
        ]
    lines += [
        "",
        "## Comparability caveats (legend requirements)",
        "",
        "- The common-base index measures each economy's OWN RELATIVE GROWTH",
        "  from the shared base year (= 100) - it is NOT a comparison of levels.",
        "- Raw constant-LCU GDP levels are in DIFFERENT national currencies and",
        "  MUST NOT be compared across countries as economy size.",
        "- The constant-price reference year may differ by economy (WB rebases",
        "  constant-price series periodically); the INDEX base year is COMMON",
        "  to every selected economy.",
        f"- Distinct ids: `{INDICATOR_ID}` (this level series) vs",
        "  `gdp_real_growth` (WB annual % change) vs `gdp_real_level_usa`",
        "  (U14 FRED GDPC1 quarterly SAAR chained-2017 USD).",
        "- Vintage = retrieval date (WB serves the current snapshot only; no",
        "  per-observation release timestamp exists - release_time is the",
        "  documented retrieval proxy, never a claimed official release).",
        "- Missing years stay missing (None with a reason) - never zero-filled.",
        "",
        "Sanitized evidence: booleans, HTTP statuses, counts, year spans and",
        "public metadata only. No keys (WB is keyless), no key-bearing URLs,",
        "no raw provider archives, no database content.",
        "",
        "Per-economy machine-readable rows: `evidence/U15/gdp-coverage.csv`.",
        "",
    ]
    path.write_text("\n".join(lines))


def main() -> int:
    run_ts = datetime.now(UTC).isoformat()
    print(f"# U15 GDP-levels coverage probe {run_ts}")
    print("# read-only GETs only; World Bank keyless; no DB write; no key loaded")
    print("# output sanitized: booleans / statuses / counts / spans / public metadata")
    try:
        meta = fetch_indicator_metadata()
        print(f"indicator_meta_http_status: {meta.get('http_status')}")
        print(f"indicator_meta_category: {meta.get('category')}")
        print(f"indicator_name: {meta.get('name')!r}")
        print(f"indicator_source_note_excerpt: {meta.get('source_note_excerpt', '')!r}")

        conn = WorldBankConnector()
        records: dict[str, dict] = {}
        for country in COUNTRIES:
            iso3 = country.iso3
            r = fetch_economy(conn, iso3)
            records[iso3] = r
            print(f"== {iso3} ({country.name}) ==")
            print(f"  fetch_ok: {r['fetch_ok']} - category: {r['category']}")
            print(f"  http_status: {r['http_status']}")
            print(f"  attempts: {r['attempts']}")
            if r["fetch_ok"]:
                print(f"  mapping_ok: {r['mapping_ok']}")
                print(f"  wb_country_id: {r['wb_country_id']!r}")
                print(f"  wb_country_name: {r['wb_country_name']!r}")
                print(f"  indicator_name_wb: {r['indicator_name_wb']!r}")
                print(f"  evidence_label: {r['evidence_label']}")
                print(
                    f"  served_span: {r['served_year_min']}-{r['served_year_max']}"
                    f" - observed_span: {r['observed_year_min']}-{r['observed_year_max']}"
                )
                print(f"  non_null: {r['non_null_years']} - null: {r['null_years']}")
                print(
                    "  missing_years_with_reasons: "
                    f"{r['missing_years_with_reasons'] or 'none'}"
                )
                print(
                    f"  pagination: page={r['page']} pages={r['pages']} "
                    f"per_page={r['per_page']} total={r['total']} "
                    f"lastupdated={r['lastupdated']!r}"
                )
                print(f"  single_page_covers_total: {r['single_page_covers_total']}")
                print(
                    "  vintage_basis: retrieval date "
                    f"{r['vintage_retrieval_proxy']} (WB current snapshot only)"
                )

        analysis = analyze_common_base(records)
        print("== USA + CHN common-base analysis ==")
        if analysis is None or analysis.get("base_year") is None:
            print("  available: false (fetch failed or no common positive year)")
        else:
            print(f"  earliest_common_base_year: {analysis['base_year']}")
            for c in FOCUS:
                print(f"  base_value_{c}: {analysis['base_values'][c]!r}")
            print(f"  n_common_years: {analysis['n_common_years']}")
            print(
                f"  common_years_enough (>= {MIN_COMMON_YEARS}): "
                f"{analysis['common_years_enough']}"
            )
            for y in analysis["sample_years"]:
                print(
                    f"  year {y}: USA raw={analysis['raw']['USA'][y]!r} "
                    f"indexed={analysis['indexed']['USA'][y]!r} - "
                    f"CHN raw={analysis['raw']['CHN'][y]!r} "
                    f"indexed={analysis['indexed']['CHN'][y]!r}"
                )
            print(f"  both_exactly_100_at_base: {analysis['base_exact_100']}")
            print(
                "  exact_rational_max_rel_diff: "
                f"{analysis['exact_rational_max_rel_diff']!r}"
            )

        ordered = [records[c.iso3] for c in COUNTRIES]
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        csv_path = EVIDENCE_DIR / "gdp-coverage.csv"
        md_path = EVIDENCE_DIR / "gdp-coverage.md"
        write_csv(ordered, csv_path)
        write_md(ordered, meta, analysis, md_path, run_ts)
        all_ok = all(r["fetch_ok"] and r["mapping_ok"] for r in ordered)
        print(f"all_10_fetched_and_mapped: {all_ok}")
        print(f"PROBE COMPLETE: evidence {csv_path} + {md_path}")
    except Exception as exc:  # noqa: BLE001 - unexpected tooling error
        print(f"TOOLING_ERROR category={classify_error(exc)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
