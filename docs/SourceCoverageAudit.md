# U13 · Source and Coverage Audit

Unit: **U13 — Source and Coverage Audit** (Phase 2, RUN r20261215a)
Date: **2026-12-16** · Base commit: `4ddeab4b1c255620d06f8490f8f58fdca1cc965a` (U12)
Mode: single main agent, **read-only audit**. No DB writes, no production
changes, no paid calls, no external writes. The FRED key was sent ONLY to
`api.stlouisfed.org` (the existing approved host); World Bank, BIS and
ILOSTAT probes are keyless. No credential value appears anywhere in this
document or in `evidence/U13/`.

Objective (U13 prompt): identify exactly which inputs are **usable, absent or
misconfigured** before expanding scope. Every dependency below has an
evidenced readiness state and a next action. A blocked live dependency
prevents downstream activation (§12).

Evidence: `evidence/U13/` (prior-state, design-notes, source-probe,
audit-sources, coverage-measurements.sql/.txt, fred-copyright-flags,
fedfunds-live-tail, bis-discovery-notes, timing-baselines + timing/).
Reproducible tools: `scripts/u13_source_probe.py`, `scripts/u13_timing.js`,
existing `scripts/audit_sources.py` (S05).

---

## 1. Dependency readiness matrix (GO / BLOCKED / UNKNOWN)

| Dependency | State | Evidence | Next action |
|---|---|---|---|
| FRED live API (key) | **GO** | key present (boolean), connector live, GDPC1 metadata/vintagedates/2 snapshots all HTTP 200, `evidence_label=real` (`source-probe.txt`) | none for U13; U14 may use ALFRED vintages |
| ALFRED vintage evidence (GDPC1) | **GO** | 421 vintages 1991-12-04 → 2026-11-25; same-quarter revisions observed between two snapshots (§8) | U14 revision history has real examples |
| FRED first-release timestamps | **BLOCKED** (evidence absent) | observations endpoint exposes vintages, not release timestamps; `release_calendar` = 0 rows; all 8126 stored rows have `release_time == retrieval_time` (proxy) | U14 replay keeps U10 UNVERIFIABLE/proxy semantics; confirmed-release replay stays gated until calendar evidence exists |
| World Bank API v2 (keyless) | **GO** | NY.GDP.MKTP.KN USA 66/66 non-null 1960–2025; pagination identity verified; all 10 catalog primary indicators OK (`audit-sources.txt` 18/18) | U15 GDP levels can proceed; document constant-LCU units (§8) |
| BIS SDMX API v2 (keyless) | **GO** (probe-verified; no connector yet) | WS_CBPOL 1.0 structure/DSD/codelist/sample HTTP 200; 49 economies × {D,M}; US monthly sample real (`source-probe.txt`, `bis-discovery-notes.md`) | U15 builds the connector; honor comparability + citation (§8, §9) |
| ILOSTAT SDMX (keyless, fallback-only) | **GO** as fallback | both catalog fallback dataflows OK live (18 and 6 points in 2020+ window); NOT in the scheduled refresh plan | none this round; license review before redistribution (§9) |
| Local PostgreSQL (docker) | **GO** | identity proven (§4); 8126 rows; disposable test DB isolation; fingerprint unchanged by U13 | U14+ local imports only after per-unit data contract |
| Neon production DB | **OUT OF SCOPE — untouched** | running API behaviorally reads the local docker DB (§4); no Neon connection used by U13 | no production writes authorized |
| AI/LLM briefing service | **UNKNOWN** (configured, not exercised) | `LLM_*` variable NAMES present in `.env.local`; provider default `openai-compatible`; no live call made (no paid calls in U13) | U19: offline tests first, then ONE authorized live test; check billing/quota/authorization; verify whether claude-macro reuses `LLM_API_KEY` |
| Survey/publication calendar | **BLOCKED** (absent) | `release_calendar` = 0 rows; no justified expected-publication schedule | third denominator shows UNKNOWN (§6); U14+ must not invent release dates |
| OECD / IMF expansion | **NOT THIS ROUND** | plan §02 excludes them | recorded as candidates only; gaps: no connector, no license review, no coverage measurement |

No live dependency needed for U14/U15 activation is blocked today; the two
BLOCKED items are **evidence gaps** (release timestamps, publication
calendar) that gate specific downstream claims, not the sources themselves.

## 2. Credentials availability (NAMES / booleans only)

`.env.local` present, **git-ignored** (`.gitignore:2`), never tracked
(`git ls-files` count 0). Variable NAMES present: `DATABASE_URL`,
`FRED_API_KEY`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_EXTRA_BODY`, `LLM_MODEL`,
`LLM_PROVIDER`, `NEON_BRANCH`, `NEON_DATABASE_URL`,
`NEON_DATABASE_URL_UNPOOLED`. No values were printed, logged, screenshotted
or committed. The audit shell starts with `NEON_DATABASE_URL`,
`DATABASE_URL`, `FRED_API_KEY` unset; keys are loaded explicitly only through
the existing ingestion path (`audit_sources._load_local_env`, setdefault
semantics) where a probe requires them.

**Credentials in use**: per the extended autonomous execution directive
(2026-12-16, U13–U16), the audit uses the EXISTING valid credentials — the
FRED key is verified working live (§1 GO); no replacement is required or
performed, and no credential or auth configuration was changed.

**User-only rotation actions (from the plan; NOT performed by U13):** the
FRED key value exposed in an earlier screenshot should be rotated; the Neon
password and model credentials exposed in earlier screenshots should be
rotated in their respective consoles. These remain optional user-side
hygiene, not blockers. See §10 safe setup steps.

## 3. Configuration source resolution (plan setup step 4)

Measured from code + behavior (no credential materialization):

- `src/macropulse/db/base.py::database_url()` resolves
  `NEON_DATABASE_URL` → `DATABASE_URL` → committed local docker default.
- The app/API does **not** auto-load `.env.local` (no dotenv in `src/`);
  it reads the process environment. `cloud_runtime.py` bridges secrets only
  in the cloud deploy path (explicit env wins).
- Scripts (`audit_sources.py`, `u13_source_probe.py`) self-load `.env.local`
  via `_load_local_env` (setdefault — explicit env wins).
- `FredConnector` reads `FRED_API_KEY` at construction (explicit arg wins);
  briefing `LLMSettings.from_env()` reads `LLM_*` at call time.
- **Behavioral identity proof**: running API `X-Total-Count` 8126 == local
  docker DB 8126; shared pin USA `gdp_real_growth` 2025 = 2.16138195623856
  identical via SQL and API; `pg_stat_activity` shows the API's connections
  arriving from the Docker gateway. The running stack reads the LOCAL DB.
- After a key rotation, restart any ingestion process holding the old
  config (the running uvicorn/Streamlit read env at startup/call time).

## 4. Database readiness (local, not production)

- Container `macro-pulse-db-1`, postgres:16-alpine, PostgreSQL 16.15
  aarch64-unknown-linux-musl (Alpine) — the local docker container, NOT Neon.
- `current_database=macropulse`, `current_user=macropulse`; 10 countries,
  12 indicators, 8126 normalized rows, 8126 raw rows, 0 release_calendar.
- Test isolation: `tests/conftest.py` binds a DISPOSABLE `macropulse_test`
  DB (DROP/CREATE per fixture, auto-skip when PG unreachable); the full
  suite never writes the panel DB.
- **No DB writes in U13.** Fingerprint before/after every measurement and
  the timing runs: rows 8126, valid 4506,
  md5 `3dfa76d23b54c559f3c30236b47c7472` — identical (value_sum
  92653.923200 is a fingerprint anchor only, mixed units, not an economic
  quantity). No data snapshot needed because nothing changed; the U12
  commit + this fingerprint are the recovery anchors.

## 5. Source and coverage matrix (stored panel + live verification)

Per-source record fields required by the plan: source, series, frequency,
units, covered economies, valid periods, missing reasons, vintage count,
auth status, license, last successful sync. Full per-country detail:
`evidence/U13/coverage-measurements.txt` §C/§D. All 12 indicators are
`evidence_label=real`, ungraded; panel = 10 economies (BRA CHN DEU GBR IND
JPN KOR MEX USA ZAF).

| Indicator | Source / series | Freq / unit | Economies | Valid periods (stored) | Source-nulls | Vintages (stored) | Auth | License (§9) | Last sync |
|---|---|---|---|---|---|---|---|---|---|
| gdp_real_growth | WB NY.GDP.MKTP.KD.ZG (primary); FRED CLVMNACSCAB1GQDE (DEU fallback) | annual / percent_per_year | 10 | 1961–2025 (650/660; 1960 null per country) | 10 | 2 (disjoint: 2015–2025 @2026-09-01, 1960–2014 @2026-09-10) | keyless OK / key OK | CC BY 4.0 / **EU copyright** | 2026-09-10 07:02:07Z |
| cpi_inflation | WB FP.CPI.TOTL.ZG; FRED CPIAUCSL (USA fallback) | annual / percent_per_year | 10 | 1960–2025 (611/660; BRA 45, CHN 39, others 66) | 49 | 1 | OK | CC BY 4.0 / no © flag | 2026-09-10 07:02:07Z |
| unemployment_rate | WB SL.UEM.TOTL.ZS; FRED UNRATE (USA) | annual / percent | 10 | 1991–2025 (350/660) | 310 | 1 | OK | CC BY 4.0 / no © flag | 2026-09-10 07:02:07Z |
| youth_unemployment_rate | WB SL.UEM.1524.ZS; ILOSTAT DF_SDG_0852_SEX_AGE_RT | annual / percent | 10 | 1991–2025 (350/660) | 310 | 1 | OK | CC BY 4.0 / ILOSTAT question | 2026-09-10 07:02:07Z |
| neet_rate | WB SL.UEM.NEET.ZS; ILOSTAT DF_EIP_NEET_SEX_RT | annual / percent | 10 | 1983–2025 (211/660; d1 0.0152–0.5909) | 449 | 1 | OK | CC BY 4.0 / ILOSTAT question | 2026-09-10 07:02:07Z |
| tertiary_enrollment | WB SE.TER.ENRR (primary-only) | annual / percent_gross | 10 | 1970–2025 (267/660) | 393 | 1 | OK | CC BY 4.0 | 2026-09-10 07:02:07Z |
| internet_users_pct | WB IT.NET.USER.ZS | annual / percent | 10 | 1990–2025 (349/660) | 311 | 1 | OK | CC BY 4.0 | 2026-09-10 07:02:07Z |
| mobile_subscriptions_per100 | WB IT.CEL.SETS.P2 | annual / per_100_people | 10 | 1960–2024 (524/660) | 136 | 1 | OK | CC BY 4.0 | 2026-09-10 07:02:07Z |
| account_ownership_pct | WB FX.OWN.TOTL.ZS (+ FE.ZS female variant) | annual / percent_of_adults | 10 | Findex waves 2011/2014/2017/2021/2024 (50/660) | 610 | 1 | OK | CC BY 4.0 | 2026-09-10 07:02:07Z |
| digital_payments_made_pct | WB g20.any (case-study reserve) | annual / percent_of_adults | 10 | 2014–2024 (35/660) | 625 | 1 | OK | CC BY 4.0 | 2026-09-10 07:02:07Z |
| health_expenditure_pct_gdp | WB SH.XPD.CHEX.GD.ZS | annual / percent_of_gdp | 10 | 2000–2024 (243/660) | 417 | 1 | OK | CC BY 4.0 | 2026-09-10 07:02:07Z |
| policy_rate | FRED FEDFUNDS (USA-only) | monthly / percent_per_annum | 1 (USA) | 1954-07–2026-08 (866/866) | 0 | 1 (@2026-09-01) | key OK | no © flag | 2026-09-10 07:05:08Z |

Notes:
- `retrieval_time` is stored at date granularity (2026-09-10); the precise
  sync timestamps come from `refresh_runs.finished_at` (WB run 1
  07:02:07Z; FRED run 4 07:05:08Z). ILOSTAT has **never been synced** by the
  scheduled layer (fallback-only; live probes OK).
- Stored vintages: 2026-09-01 → 976 rows (FEDFUNDS 866 + GDP 110);
  2026-09-10 → 7150 rows. GDP's two vintages cover DISJOINT year ranges —
  they are partial-window fetches, **not revisions**: revised periods = 0.
- FEDFUNDS vintage subtlety (resolved from the raw archive): FRED itself
  returned `realtime_start=realtime_end=2026-09-01` for the 2026-09-10
  query, so the stored vintage is the provider-reported realtime date,
  distinct from the retrieval date. Four dates stay distinct: observation
  period / publication (unknown) / ingestion retrieval / freshness.
- Refresh history: 4 runs, all 2026-09-10. Run 1 manual partial (111
  series, 1 failed: FEDFUNDS `fetch_failed`, SSL handshake timeout,
  attempts=3); runs 2–3 recovery failed identically; run 4 recovery
  succeeded (attempts=1, 866 new periods). No refresh since; U13 never
  invokes refresh (it writes).
- Live vs stored: FEDFUNDS live now returns **869** monthly observations
  through **2026-11-01** (`fedfunds-live-tail.txt`) — 3 months newer than
  the stored snapshot. Upstream freshness, not a DB change.

## 6. The three coverage denominators (plan §03 line 64)

Definitions (verbatim intent):
1. **d1** = valid values ÷ ALL selected grid periods.
2. **d2** = valid values ÷ periods between the first and last valid value.
3. **d3** = observed expected-publication periods ÷ justified
   expected-publication periods. **Without a survey/publication calendar
   d3 shows UNKNOWN.**

Audit grid choice (documented, reproducible): per indicator × country, the
full stored span min→max period at the series frequency (annual/monthly
arithmetic; `coverage-measurements.sql` §D). This reuses the product's
`views/assembly.py` semantics: `grid_span` (all served rows) vs
`observed_span` (first/last VALID); `source_no_data` (row exists, value
NULL) vs `no_record` (grid period without a row) are never conflated.

Results (111 indicator×country series; full matrix in evidence §D):

| Indicator | d1 range across countries | d2 range | d3 |
|---|---|---|---|
| account_ownership_pct | 0.0758 (5 Findex waves / 66 grid years) | 0.3571 (5 / 14-year span 2011–2024) | UNKNOWN |
| digital_payments_made_pct | 0.0455–0.0606 | 0.3636–0.3750 | UNKNOWN |
| neet_rate | 0.0152–0.5909 | 0.4375–1.0000 | UNKNOWN |
| tertiary_enrollment | 0.1667–0.7727 | 0.3889–1.0000 | UNKNOWN |
| health_expenditure_pct_gdp | 0.3636–0.3788 | 1.0000 | UNKNOWN |
| internet_users_pct | 0.5152–0.5303 | 0.9444–1.0000 | UNKNOWN |
| unemployment_rate / youth | 0.5303 | 1.0000 | UNKNOWN |
| cpi_inflation | 0.5909–1.0000 | 1.0000 | UNKNOWN |
| gdp_real_growth | 0.9848 | 1.0000 | UNKNOWN |
| mobile_subscriptions_per100 | 0.7879–0.9848 (1960–2024 grid) | 1.0000 | UNKNOWN |
| policy_rate (USA) | 1.0000 (866/866 months) | 1.0000 | UNKNOWN |

**d3 is UNKNOWN for every series**: `release_calendar` has 0 rows and no
justified expected-publication schedule exists. Findex wave years
(2011/2014/2017/2021/2024) are catalog metadata, not a publication calendar;
they explain sparse waves but do not justify expected-release periods.
The sparse-survey shape is EXPECTED (plan: 1235 of 3620 nulls come from the
two sparse survey indicators — measured 610 + 625 = 1235 ✓), not a failure.

## 7. Missingness: four distinct kinds (never conflated)

| Kind | Measured | Meaning |
|---|---|---|
| Source-null (`source_no_data`) | **3620** rows, all `wb_missing_value` | provider asked and itself returned no value (non-survey years, pre-start years) — confirmed source gap |
| No record (`no_record`) | **0** across all 111 grids | every grid period has a row; no retrieval/recording gap in the stored panel |
| Request failure | **3 historical** (FEDFUNDS runs 1–3, `fetch_failed`, SSL handshake timeout, attempts=3 each), recovered run 4; **0 outstanding** | transient network failure, honestly recorded in `refresh_runs.outcomes` |
| Not yet published / not yet ingested | FEDFUNDS: 3 months (2026-09/10/11) published upstream, absent from the stored grid (snapshot staleness). WB annual 2026: no rows; publication status UNKNOWN without a calendar | never counted as source-null; never zero-filled |

## 8. Frozen-report validation (3620 / 8126) and live changes

Re-measured 2026-12-16 against the local DB (`coverage-measurements.txt` §B):
**8126 rows, 4506 valid, 3620 nulls (44.55%), all `wb_missing_value`** —
IDENTICAL to the frozen Phase-2 DataCoverageAudit, including every
per-indicator null count (610/49/625/10/417/311/136/449/393/310/310/0).

**Explanation of live changes: there are none in the database.** No writes
since 2026-09-10 (4 refresh runs, all that day; U13 read-only; fingerprint
md5 `3dfa76d23b54c559f3c30236b47c7472` unchanged before/after all U13
activity). What DID move is upstream: FEDFUNDS live tail 2026-11-01 (+3
months vs stored), GDPC1 latest vintage 2026-11-25, WB KN `lastupdated`
2026-11-11. Stored snapshot ≠ live upstream is expected staleness, not drift.

### Live probe results (minimal read-only; `source-probe.txt`)

**FRED GDPC1** (key → api.stlouisfed.org only): metadata HTTP 200 — Real
Gross Domestic Product, Quarterly, Billions of Chained 2017 Dollars, SAAR,
1947-01-01 → 2026-07-01. Vintage dates HTTP 200 — **421 vintages**,
1991-12-04 → 2026-11-25. Two snapshots through the existing `FredConnector`
(realtime window = one vintage day, observation window 2024):

| Quarter | vintage 2025-12-23 | vintage 2026-11-25 | Δ (new − old) |
|---|---|---|---|
| 2024-Q1 | 23082.119 | 23115.975 | +33.856 |
| 2024-Q2 | 23286.508 | 23320.074 | +33.566 |
| 2024-Q3 | 23478.570 | 23501.760 | +23.190 |
| 2024-Q4 | 23586.542 | 23641.759 | +55.217 |

Both snapshots `evidence_label=real`, 4/4 non-null, provider-reported
`realtime_start=realtime_end` = the requested vintage. **Real revision
evidence exists for U14.** Date basis: vintage = provider realtime date;
`release_time` remains a retrieval proxy (`missing_release_evidence` —
the endpoint gives no first-release timestamps).

**World Bank NY.GDP.MKTP.KN** (keyless): connector fetch 66 points, 66
non-null, USA 1960–2025, `lastupdated` 2026-11-11; single page
(per_page=20000) covers total=66. Indicator metadata: **"GDP (constant
LCU)"** — constant LOCAL CURRENCY units: levels are NOT comparable across
countries without conversion; U15 must document this and keep the original
growth indicator. Pagination semantics verified at per_page=10: pages=7,
page 1 years 2025–2016, page 2 years 2015–2006, disjoint, contiguous,
`pages == ceil(total/per_page)` ✓. WB serves the current snapshot only —
vintage = retrieval date (overwrite semantics, documented S05).

**BIS WS_CBPOL** (keyless; `bis-discovery-notes.md`): dataflow 1.0
"Central bank policy rates" ("the interest rate which best captures the
monetary authorities' policy intentions"); DSD BIS_CBPOL(1.0) dims
FREQ/REF_AREA + 11 attributes; full codelist 239 codes; **dataflow coverage
98 series = 49 economies × {daily, monthly}** (measured via
`detail=serieskeysonly` over the full time range — a single-month window
showed only 39; never conclude coverage from one period). US monthly sample
2024-01/02/03 = 5.375 (end of period), DECIMALS 4, SOURCE_REF "US Federal
Reserve System". **Comparability finding**: BIS US = mid-point of the Fed
TARGET RANGE (from 1985-12-19; effective rate 1954-07-01–1985-12-18) ≠
MacroPulse `policy_rate` = FEDFUNDS EFFECTIVE rate. Never interchangeable;
U15 must carry per-country COMPILATION attributes. Endpoint pitfalls
(percent-encoded brackets, explicit version, SDMX-JSON 2.0 layout) recorded
for U15. Bulk fallback: https://data.bis.org/bulkdownload.

**Catalog sweep** (`audit-sources.txt`, existing S05 path, run once):
**18/18 OK, 0 failures** — every primary + fallback source live-probed
(WB/ILOSTAT window start_year=2020; FRED full history). Sparse counts in
the window are the expected survey shape (account_ownership 2/6 = Findex
2021+2024; digital_payments 1/6 = case-study reserve), not failures.

Probe budget: ~62 read-only GETs total across discovery, two reproducible
script runs, the catalog sweep and license pages; no writes, no paid calls.

## 9. License questions and verified terms

| Source | Verified finding | Question / next action |
|---|---|---|
| World Bank datasets | **CC BY 4.0** unless labeled otherwise (fetched terms page, HTTP 200) + mandatory mediation/arbitration clause for disputes; attribution required | carry attribution in UI/export before public deployment |
| FRED API | Property Rights clause: series may be **third-party copyrighted**; API use does not override owners' rights; non-personal use requires owner permission; copyrighted series carry "Copyright" in notes | per-series check done: GDPC1 **no** © flag (BEA), FEDFUNDS **no** © flag, **CLVMNACSCAB1GQDE © TRUE — "Copyright, European Union" (Eurostat)** → the DEU fallback needs Eurostat terms review before redistribution (`fred-copyright-flags.txt`) |
| FRED public deployment | plan: review bring-your-own-key requirements | personal key must NEVER go to the browser or unapproved shared access; public app needs per-user keys or a licensed redistribution path |
| BIS | Terms of permitted use (fetched, HTTP 200): unrestricted use WITH BIS citation; no misleading endorsement/affiliation; translations need a disclaimer; commercial inclusion must not add charges; no warranty | add BIS citation wherever WS_CBPOL data is shown (U15); keep the no-endorsement condition |
| ILOSTAT | not reviewed in U13 (fallback-only, not scheduled) | review ilostat.ilo.org terms before any redistribution of fallback data |
| OECD / IMF | not this round | candidates only; license + coverage review before any future activation |

## 10. Safe setup steps (plan Mac steps; USER actions marked)

1. **USER**: request a new independent FRED API key at
   https://fred.stlouisfed.org/docs/api/api_key.html (purpose text from the
   plan: "MacroPulse is a student research project comparing historical
   vintages of U.S. macroeconomic data with revised observations.") and
   **revoke the old screenshot-exposed value**.
2. **USER**: edit the existing `FRED_API_KEY` line in root `.env.local` in
   VS Code — one entry only. Never paste the real value into chat, terminal
   history, URL examples, screenshots, logs or Git. Check other authorized
   local consumers of the key.
3. Verify (outputs are paths, never keys):
   `git rev-parse --show-toplevel` ·
   `git check-ignore -v -- .env.local` ·
   `git ls-files -- .env.local` (must be empty; if tracked, STOP and handle
   the leak first). U13 measured: ignored at `.gitignore:2`, tracked 0.
4. Config source confirmed (§3): the app reads process env; scripts
   self-load `.env.local`. **Restart ingestion processes holding old
   config** after rotation. Report only boolean status, HTTP status, valid
   record counts and exception categories — never key values (this audit
   complies).
5. **USER**: rotate the Neon password and model credentials exposed in
   earlier screenshots, in their respective consoles. Before switching any
   model credential, check whether claude-macro reuses `LLM_API_KEY`.
6. No separate ALFRED key: FRED v1 series/vintage/observation endpoints use
   the same FRED key (verified live: vintagedates + realtime snapshots 200).
7. Before public deployment: FRED bring-your-own-key review + per-source
   redistribution license (§9). Never send the personal key to the browser
   or use it for unapproved shared access.

## 11. Erratum: "Price Puzzle" wording (plan §03 line 65)

**Finding**: the unsupported "price puzzle" wording does **NOT appear in the
product** — grep over `src/`, `app/`, `docs/`, `evidence/`, `scripts/`,
`README.md` found zero matches (before this erratum was written). It appears
only in the EXTERNAL Phase-2 audit package (frozen, delivered ZIP):
`README.md`, `02_economic_research/EconomicResearchVerification.md`,
`03_acceptance_audit/AcceptanceMatrix.md`,
`05_documentation/AcceptanceMatrix.md`.

**Correction**: the measured US rate–inflation contemporaneous correlation
is **r ≈ +0.724** (Monetary USA lag-0, n=65, slope +0.5557; frozen Phase-2
research on real stored data). A positive contemporaneous association may
contain the **policy response** (rates rise when inflation is high).
Correlation alone **cannot identify a policy shock or a Price Puzzle**;
that requires an identified shock and a positive price-level response.
The Phase-2 wording claiming/suggesting a Price Puzzle is unsupported and
is hereby corrected. The delivered ZIP is a frozen historical artifact and
is not modified; this erratum (and `docs/decisions.md`) is the authoritative
correction. All future research documents must use the corrected wording;
U08's no-causal-claims contract already forbids the stronger claim in the
product.

## 12. Cold/warm performance baselines (for U20 comparison)

Protocol (`scripts/u13_timing.js`, fixed and reproducible): 3 cold starts
(brand-new browser context each, default Overview tab) + 3 warm country
switches (one context, Country view, first option differing from the
current selection: BRA→CHN→BRA→CHN). Timed to **content-available**, never
fixed sleeps: cold = app shell + "Headline overview" rendered + status idle
+ 0 stException; warm = visible text summary CHANGED from its pre-switch
snapshot (freshness proof) + status idle + value bullet + combobox shows
the target + 0 stException.

Fixed conditions: viewport **1440×900**, system Chrome **159.0.8154.59**
headless, DASH_URL http://127.0.0.1:8130, API_URL http://127.0.0.1:8000,
data snapshot fingerprint `3dfa76d2…` unchanged before/after, run
2026-12-16T05:33Z, uvicorn uptime ~15h45m / Streamlit ~3h13m (server-side
cache warm from prior sessions).

| Measurement | values (ms) | median | range |
|---|---|---|---|
| Cold start (n=3) | 601 / 637 / 567 | **601** | 567–637 |
| Warm switch (n=3) | 359 / 62 / 560 | **359** | 62–560 |

Exceptions: **0** console errors, **0** page errors, **0** failed requests,
**0** stException widgets in all 6 sessions. Request counts per session
(browser HTTP / server-side API from the uvicorn access-log delta) are in
`timing/timing-baselines.json`. **Server-side-fetch caveat**: the dashboard
fetches the API server-side, so browser counters never see /observations
(U11 lesson); warm switches with a warm server cache made 0–1 API calls —
a first-ever switch to an uncached country includes the fetch (~600 ms
observed during debugging). U20 must re-run the SAME script and record
api_requests + server cache/uptime state alongside the timings.

Protocol debugging lessons (attempts 1–6 preserved in evidence): scope
locators to `:visible` (Streamlit keeps all tabs in the DOM); Streamlit
1.68's busy signal is the PRESENCE of `[data-testid="stStatusWidget"]`
(the old `img[alt="Running"]` selector never matches); headless raf
throttling → `polling: 100`; read the combobox value BEFORE opening the
listbox; **cached reruns can be near-instant and never render a busy
widget — freshness must be proven by content change, not busy observation.**

## 13. Downstream activation gates

- **U14 (revision history / replay)**: GO for vintage-based revision
  deltas — GDPC1 has 421 vintages and measured same-quarter revisions
  (§8). Confirmed-release replay stays **gated**: no first-release
  timestamps, `release_calendar` empty → keep U10 UNVERIFIABLE/proxy
  semantics; never invent release dates.
- **U15 (GDP levels)**: GO — WB KN verified; document constant-LCU units
  (no cross-country level comparison without conversion) and keep the
  original growth indicator.
- **U15 (international rates)**: GO — BIS verified; build the connector
  with percent-encoded brackets, explicit version, SDMX-JSON 2.0 parsing;
  carry COMPILATION attributes + the US target-mid-point ≠ FEDFUNDS
  effective-rate distinction; add BIS citation.
- **U19 (AI briefing)**: UNKNOWN until offline tests + one authorized live
  test; no auto-pay, no provider switch without authorization.
- A failed/blocked live dependency must never be treated as successfully
  connected; the two BLOCKED evidence gaps above gate specific claims, and
  no downstream unit may activate them without real evidence.

## 14. Evidence index

- `evidence/U13/prior-state.txt` — SHA/tag verification, baseline, DB identity, credential booleans
- `evidence/U13/design-notes.md` — unit boundary + intended paths (listed first)
- `evidence/U13/source-probe.txt` — reproducible FRED/WB/BIS probe output (sanitized)
- `evidence/U13/audit-sources.txt` — S05 catalog sweep 18/18 OK
- `evidence/U13/fedfunds-live-tail.txt` — live FEDFUNDS tail 2026-11-01
- `evidence/U13/fred-copyright-flags.txt` — per-series © flags (boolean + public note excerpt)
- `evidence/U13/coverage-measurements.sql/.txt` — read-only SQL + full matrix/denominators/fingerprint
- `evidence/U13/bis-discovery-notes.md` — endpoint shapes, pitfalls, terms summary
- `evidence/U13/timing-baselines.txt` + `timing/timing-baselines.json` + screenshots — cold/warm baselines; attempts 1–6 preserved
- `scripts/u13_source_probe.py`, `scripts/u13_timing.js` — reproducible tooling
- `tests/test_u13_source_audit.py` — mocked failure-category/pagination tests
