# U15 design notes (architecture study + integration plan)

## Reuse map (what already exists — minimize new code)

- **U06 indexing engine (`views/indexing.py`) ALREADY implements the plan's
  per-country fixed-base index**: ONE common `base_period` for all selected
  countries; each country rebased to its OWN value at that year == 100.0 EXACTLY
  (IEEE754 special-case at base); `I(t)=100×X(t)/X(base)` full precision; missing
  raw stays None (never zero-filled); max-vintage duplicate resolution; raw +
  provenance untouched. `gdp_real_level` is a positive level series → eligible by
  default; the engine needs NO math change. Only the registry constants extend:
  `INDEX_EXCLUSIONS` += `policy_rate_international` (policy reason),
  `INDEX_ELIGIBLE` += `gdp_real_level` (appended). Engine math 0-diff.
- **`WorldBankConnector.fetch_indicator(code, iso3, start_year, end_year)`** is
  reusable verbatim for `NY.GDP.MKTP.KN` (keyless, `per_page=20000`, client-side
  year filter, `value:null` → `missing_reason="wb_missing_value"`). U13 verified
  USA KN 66/66 non-null 1960–2025, name "GDP (constant LCU)", lastupdated 2026-11-11.
- **Frozen pipeline**: `persist_raw_series` (raw archive + source resolve) →
  `normalize_series(series, indicator_id, frequency=explicit)` → `persist_normalized`.
  `normalize` sets `release_time = retrieval_time.date()` (documented S06 snapshot
  proxy — same as existing WB indicators; NOT a claimed official release).
- **U14 `VintageImportBatch` + `rollback_import_batch`** are generic over a manifest
  (`inserted_rows`/`raw_row_ids`/`calendar_entry_ids`); reused for snapshot-import
  provenance + manifest-verified rollback on an isolated copy. A snapshot is a
  single-vintage batch (vintage_start == vintage_end == retrieval date).
- **Dashboard auto-serves new catalog indicators**: `option_labels` is built from
  the API `/indicators` list (CATALOG-derived); the Comparison selectbox + indexed
  mode + `indexed_export_csv` (same-base CSV) work for `gdp_real_level` with NO
  new comparison code. `policy_rate_international` is excluded → existing
  `index_exclusion_message`. U15 dashboard wiring is PRESENTATION only (notes,
  convention labels, coverage table), not new query/transform logic.

## BIS WS_CBPOL (U13 discovery + main U15 coverage probe, keyless)

- Base `https://stats.bis.org/api/v2` (SDMX 3.0 REST, SDMX-JSON 2.0).
- Dataflow `/structure/dataflow/BIS/WS_CBPOL/latest?format=sdmx-json` → WS_CBPOL 1.0,
  DSD `BIS:BIS_CBPOL(1.0)`. Dims FREQ(pos1,CL_FREQ), REF_AREA(pos2,CL_BIS_GL_REF_AREA).
- Codelist `/structure/codelist/BIS/CL_BIS_GL_REF_AREA/1.0?format=sdmx-json` → items
  under **`codes`** (NOT `items`), 239 codes.
- Coverage `/data/dataflow/BIS/WS_CBPOL/1.0?detail=serieskeysonly&format=sdmx-json`
  → **98 series = 49 economies × {D,M}**. Main U15 probe: ALL 10 panel economies
  present (US CN JP DE GB IN BR KR ZA MX), each D+M; euro-area **XM** also present.
- Filtered data `/data/dataflow/BIS/WS_CBPOL/1.0?c[REF_AREA]=US&c[FREQ]=M&startPeriod=…&endPeriod=…`
  — **brackets MUST be percent-encoded** (literal → Tomcat 400; httpx encodes query
  params automatically). Data endpoint needs explicit version `1.0`.
- SDMX-JSON 2.0 data layout: `data.dataSets[0].series` keyed `"freqIdx:areaIdx"`,
  observations `{timeIdx:[value,attrIdx…]}`; **`data.structure` (SINGULAR)**
  `.dimensions.series/.observation`, `.attributes.series/.observation` (plural
  `structures` fails). Series attributes carry COMPILATION/TITLE/SOURCE_REF/
  UNIT_MEASURE/DECIMALS/OBS_STATUS/breaks. US COMPILATION = "From 19 Dec 1985:
  mid-point of the Federal Reserve target rate; from 1 Jul 1954 to 18 Dec 1985:
  US Fed Funds effective rate." TITLE = "…Monthly … End of period".
  **BIS US target-midpoint ≠ FEDFUNDS effective — never interchangeable.**
- **Accept header**: structure endpoints reject `application/vnd.sdmx.data+json`
  (406); use `Accept: application/json` + `format=sdmx-json` (main probe confirmed).
- License (data.bis.org/help/legal): unrestricted WITH citation, translation
  disclaimer, no misleading endorsement. Bulk fallback data.bis.org/bulkdownload.
- One transient truncated transfer possible (curl 18) → bounded retry; classifier
  maps JSON-decode → parse_error, transport → network.

## DEU jurisdiction (B must resolve from COMPILATION)

Germany (DE) and euro area (XM) both exist. Since 1999 the German policy rate is
the ECB main refinancing rate (euro-area jurisdiction). B reads DE/XM COMPILATION
to label DEU's applicable jurisdiction honestly (never splice a national
Bundesbank definition with the ECB rate silently). The registry records the
jurisdiction + any break (e.g. 1999 euro adoption).

## Month-end vs monthly-average (plan: never mix)

BIS M series TITLE/COMPILATION states the convention per economy (US "End of
period"; others may be monthly average). `views/international_rates.py` records
`convention ∈ {end_of_period, monthly_average, …}` per country. The dashboard
labels each country's convention and never silently treats them as identical;
the test pins that the registry distinguishes them and the UI surfaces it.

## Count-pin updates (main owns)

- `test_indexing`: exclusions 7→8 (+policy_rate_international), eligible 6→7
  (+gdp_real_level appended), catalog 13→15; exact-set + exact-tuple + partition.
- `test_ops` plan: 13 panel-wide ×10 + policy_rate USA + gdp_real_level_usa USA
  = **132** (was 112). `test_ensure_reference_data` indicators_added == len(CATALOG)=15.
- `test_briefing_view` / `test_db_models` / naming / labels pins: update only if
  they enumerate catalog size / themes / enum values / SHORT_NAMES / UNIT_DISPLAY.
- `db/models.py` source_system enum derives from SOURCE_SYSTEMS → "bis" added;
  alembic ALTER TYPE ADD VALUE (non-destructive). 13 tables unchanged.

## Dashboard U15 wiring (main owns; presentation only)

- `gdp_real_level`: a relative-growth legend + explicit "raw levels are in
  different national currencies (constant LCU); do NOT compare economy size across
  countries" note; guide to Indexed mode for cross-country paths (the index is the
  honest comparison). Coverage table + gap reasons. Same-base CSV via existing export.
- `policy_rate_international`: per-country definition notes from the registry
  (instrument/target-effective/convention/central-bank/breaks/source/jurisdiction),
  convention labels, euro-area jurisdiction for DEU; coverage table + gap reasons.
- A U15 coverage table (10-economy GDP-level coverage + rate pilot) with gap reasons,
  reachable in the Comparison/Provenance view; long detail collapsible.
- Preserve ALL existing functionality incl. the three U04.1 display modes; native
  summary survives asset failure; Latest Available vs Common Period stay separate.

## Import + acceptance scripts (main only)

- `scripts/u15_import.py`: loopback assert → pg_dump snapshot → ensure_reference_data
  → per (indicator,country) fetch (WB existing / BIS new) → raw → normalize(explicit
  freq) → skip-existing identity → persist_normalized → VintageImportBatch manifest.
  Sanitized counts only. Idempotent same-day re-run inserts 0. Existing panel anchor
  byte-identical. Rollback rehearsed on isolated copy via rollback_import_batch.
- `scripts/u15_acceptance.py`: real-data checks — USA+CHN ≥10 common years & both
  100.0 at base; ≥2 non-US rates source-verified with definitions; coverage table +
  gap reasons; same-base CSV identity; monthly-mean vs end-period distinct; export
  identity; idempotency; recovery. PASS/FAIL per check, all_pass boolean.
