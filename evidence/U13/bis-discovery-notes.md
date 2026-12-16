# U13 BIS WS_CBPOL discovery notes (sanitized; keyless throughout)

Date: 2026-12-16. All requests anonymous read-only GETs to stats.bis.org /
data.bis.org (public hosts from the plan's §05 links). No key was sent to BIS
or any new host. Raw provider responses were kept in /tmp/u13_probe/ ONLY
(not committed, per contract "Do not commit raw provider archives").

## Working endpoint shapes (reproduced by scripts/u13_source_probe.py)

Base: `https://stats.bis.org/api/v2` (SDMX 3.0 REST, SDMX-JSON 2.0 responses).

1. Dataflow structure:
   `GET /structure/dataflow/BIS/WS_CBPOL/latest?format=sdmx-json` → 200
   WS_CBPOL 1.0 "Central bank policy rates"; DSD urn `BIS:BIS_CBPOL(1.0)`.
2. DSD: `GET /structure/datastructure/BIS/BIS_CBPOL/1.0?format=sdmx-json` → 200
   Dimensions: FREQ (pos 1, CL_FREQ), REF_AREA (pos 2, CL_BIS_GL_REF_AREA).
   Attributes: TIME_FORMAT, OBS_STATUS, OBS_CONF, OBS_PRE_BREAK, COMPILATION,
   DECIMALS, SOURCE_REF, SUPP_INFO_BREAKS, TITLE, UNIT_MEASURE, UNIT_MULT.
3. Codelist: `GET /structure/codelist/BIS/CL_BIS_GL_REF_AREA/1.0?format=sdmx-json`
   → 200; SDMX-JSON 2.0 codelist items live under **`codes`** (not `items`);
   239 codes = FULL global codelist (superset of dataflow coverage).
4. Coverage (series keys only, no observations):
   `GET /data/dataflow/BIS/WS_CBPOL/1.0?detail=serieskeysonly&format=sdmx-json`
   → 200; **98 series = 49 economies × FREQ{D,M}**. (A single-month window
   2024-01 showed only 39 economies — coverage must be measured over the full
   time range, never from one period; same lesson as U03 pagination.)
5. Filtered sample:
   `GET /data/dataflow/BIS/WS_CBPOL/1.0?c%5BREF_AREA%5D=US&c%5BFREQ%5D=M&startPeriod=2024-01&endPeriod=2024-03&format=sdmx-json`
   → 200; US monthly 5.375 for 2024-01/02/03 (end of period).

## Pitfalls discovered (recorded for U15)

- **Brackets MUST be percent-encoded**: literal `c[REF_AREA]=US` → Tomcat
  HTTP 400. curl needs `-g/--globoff` plus manual encoding; httpx encodes
  query-param brackets automatically (the probe script relies on this).
- Data endpoint requires the explicit version `1.0` in the path used here;
  `latest` alias worked for structure but the data call was verified with 1.0.
- SDMX-JSON 2.0 data layout: `data.dataSets[0].series` keyed `"freqIdx:areaIdx"`,
  observations `{timeIdx: [value, attrIdx...]}`, `data.structure` (SINGULAR)
  `.dimensions.series/.observation`, `.attributes.series/.observation`.
  (A parser expecting `structures` plural fails — observed during discovery.)
- One transient truncated transfer on the codelist endpoint (curl error 18,
  HTTP 200 with incomplete body); a retry succeeded (77,331 bytes). The probe
  classifier maps JSON decode failures to `parse_error` and transport
  failures to `network` — transient network instability is a real category.
- WebFetch tool refused stats.bis.org (domain verification) → anonymous curl
  used instead. No authenticated access anywhere.

## Sample attributes (public metadata, US monthly)

- TITLE: "Central bank policy rates - United States - Monthly - End of period"
- COMPILATION: "From 19 Dec 1985 onwards: mid-point of the Federal Reserve
  target rate; from 1 Jul 1954 to 18 Dec 1985: US Fed Funds effective rate."
- SOURCE_REF: "US Federal Reserve System"; DECIMALS: 4.
- **Comparability finding**: BIS US policy rate (target-range mid-point since
  1985) is NOT the same measure as MacroPulse `policy_rate` = FEDFUNDS
  effective rate. U15 must never treat them as interchangeable; cross-country
  BIS rates are "the rate that best captures policy intentions" per dataflow
  description, with per-country COMPILATION attributes documenting definitions.

## License (fetched read-only from https://data.bis.org/help/legal, HTTP 200)

"Terms of permitted use of BIS statistics": use is **unrestricted provided**:
1. BIS cited as source when statistics are reproduced;
2. translations carry a "not an official BIS translation" statement;
3. use must not be misleading (no implied BIS endorsement/affiliation);
4. commercial inclusion must not add charges to subscribers/users;
5. no warranty; no liability; nothing is investment advice.
API use additionally agrees to "as-is" terms (api-doc/v2).
Bulk download fallback: https://data.bis.org/bulkdownload (public, no key).
For a student research product with attribution: permitted. Public deployment
still requires the attribution + no-endorsement conditions in the UI/docs.

## Request budget (discovery segment, before the reproducible script)

~8 anonymous GETs (dataflow, DSD, minimal month sample, filtered US sample,
api-doc page, 2 rejected 400 shapes, 1 HTML error page) + 1 legal page +
2 codelist attempts (1 truncated, 1 retry OK). The reproducible script adds
5 BIS GETs per run. All read-only; no writes; no keys.
