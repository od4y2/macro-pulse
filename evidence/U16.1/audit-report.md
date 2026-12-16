# U16.1 — Cloud Data Parity Audit · REPORT (read-only; nothing executed beyond reads)

Date: 2026-12-16 · Branch `innovationlab-upgrade` · HEAD `9f9482a3ecc3758478b49225e9d66be560d1833e`
(== `origin/innovationlab-upgrade`; all 17 tags U01–U16 unmoved; `origin/main`
`0d2fbbe9…` untouched). Cloud site inspected: https://macro-pulse-hl-test.streamlit.app/
Companion artifacts: `parity.md` / `parity.json` (measured side-by-side),
`sync-plan.md` (PROPOSED, not executed), `cloud/` (public-site captures).

## 0. Executive summary

1. Every reported cloud symptom reproduces **exactly** against the configured
   Neon store. The cause is **database content divergence**, bidirectional:
   LOCAL-only 7645 observation identities (the U14/U15 deliberate imports),
   NEON-only 294 (the 2026-10-11 S20 production refresh), and **0 value
   conflicts** on the 8126 shared identities. Neither store is a superset.
2. **API filtering ruled out. Caching ruled out. Application code on `-test`
   ruled out** (it renders U16-era features). Deployment configuration is the
   transport (secrets → `NEON_DATABASE_URL`), not the content cause.
3. Neon's schema is exactly **two additive migrations behind** on the same
   linear alembic chain; it lacks `vintage_import_batches`, the `bis` enum
   value, all 15 confirmed release-calendar rows and every GDPC1 row.
   **GDPC1 revision/replay: LOCAL READY, NEON NOT READY** (data-provenance gap,
   not a code defect).
4. **Cloud ↔ configured-Neon correspondence: NOT VERIFIED** (Streamlit Cloud
   secrets are not readable from the repo). Consistency is very high: six
   rendered discriminators match Neon, two of which the local store cannot
   produce. See §5.
5. Remediation is a **bidirectional, insert-only, identity-keyed merge**
   rehearsed on an isolated Neon branch / staging DB (`sync-plan.md`).
   Publishing local data to Neon is a *publish* action requiring separate
   explicit authorization. **Not executed. Awaiting authorization.**

## 1. Method and constraint compliance

- Tool: `scripts/u16_1_parity_audit.py` (main-agent owned). Both DB sessions
  opened with `default_transaction_read_only=on` and asserted
  `transaction_read_only = on` before any query; statement timeout 120 s.
  Neon reached via `NEON_DATABASE_URL_UNPOOLED` (the pooler rejects startup
  GUCs); booleans asserted that unpooled and pooled URLs name the **same
  database and endpoint**. Local session asserted loopback + db `macropulse`.
  No credential, connection string, host or env value printed anywhere
  (failure paths print exception class only).
- Subagent A (read-only): repo code/docs/git analysis at HEAD, `origin/main`,
  `origin/deploy`; prompts U13–U16 + skills; unit receipts; no DB, no network.
- Subagent B (read-only): public-site browser inspection; captures in
  `cloud/`, facts in `/tmp/u16_facts3.json`, `/tmp/u16_cmp_text.txt`.
  "Generate briefing" never clicked; no paid generation anywhere.
- No database writes/imports/migrations/deletes/truncations; no application
  code modification; no deployment or configuration change; **no Git commit,
  push, merge, reset or tag operation**; U17–U20 not started. Tracked tree
  clean at `9f9482a`; pre-existing untracked receipts preserved unstaged.
  Local services (API :8000 pid 10402, Streamlit :8130 pid 26762) untouched
  and still local-only.

## 2. Measured side-by-side (full detail in parity.md / parity.json)

### 2.1 Schema and migrations

| Item | LOCAL | NEON |
|---|---|---|
| alembic head | `b7e3f1a9c2d4` (U15) | `c9af6b543047` (S17) |
| chain | bcc78be651f0 → c9af6b543047 → f2a9c4e71b38 → b7e3f1a9c2d4 | same chain, stops at c9af6b543047 |
| tables | 14 | 13 (no `vintage_import_batches`) |
| `source_system` enum | fred, world_bank, ilostat, **bis** | fred, world_bank, ilostat |
| server | PostgreSQL 16.15 (docker) | PostgreSQL 18.7 (Neon) |

Neon is exactly 2 migrations behind; both missing migrations are additive
(new table; new enum value). No destructive migration exists in the chain.

### 2.2 Table row counts

| table | LOCAL | NEON |
|---|---|---|
| normalized_observations | 15771 | 8420 |
| raw_observations | 23446 | 16517 |
| indicators / source_catalog | 15 / 15 | 12 / 12 |
| countries | 10 | 10 |
| release_calendar | 15 (15 confirmed) | 0 |
| vintage_import_batches | 42 | ABSENT |
| refresh_runs | 4 | 6 |
| derived_metrics / metric_versions | 9 / 9 | 3534 / 3534 |
| briefing_runs / briefing_claims | 20 / 7058 | 16 / 5532 |
| data_quality_flags | 0 | 0 |
| alembic_version | 1 | 1 |

### 2.3 Coverage, observations, vintages, missing, ranges

- Countries identical: BRA CHN DEU GBR IND JPN KOR MEX USA ZAF (10).
- Indicators LOCAL 15 = NEON 12 + `gdp_real_level_usa`, `gdp_real_level`,
  `policy_rate_international`.
- Panel (11 WB indicators): 660 rows / 10 economies / 1960-01-01..2025-01-01
  in BOTH stores; named NULLs identical (e.g. neet 449, cpi 49,
  gdp_real_growth 10, account_ownership 61/66 missing per economy).
  `gdp_real_growth` carries 2 vintage DATES (2026-09-01, 2026-09-10) in both
  stores but ONE vintage per period (660 rows = 660 keys) → 0 revision chains.
- `policy_rate`: LOCAL 866 rows, 1 vintage (2026-09-01), 1954-07..2026-08;
  NEON 867 rows, 2 vintages (2026-09-01, 2026-10-01), 1954-07..**2026-09**.
- `cpi_inflation`: LOCAL 660 / 1 vintage (2026-09-10); NEON 941 / 2 vintages
  (2026-09-10, **2026-10-11**) → 281 periods with a revision chain.
- `neet_rate`: LOCAL 660 / 1; NEON 672 / 2 (2026-09-10, **2026-10-11**) →
  12 new-vintage rows = 7 value revisions + 5 previously-missing periods now
  observed (older NULL rows preserved; NULL count still 449).
- Retrieval freshness: LOCAL max retrieval 2026-09-10; NEON 2026-10-11.
- `gdp_real_level_usa` (GDPC1): LOCAL 638 rows / 319 periods / 43 vintages
  (2023-04-27..2026-11-25); NEON absent.
- `gdp_real_level` (WB NY.GDP.MKTP.KN): LOCAL 660 = 10 × 66, 1960..2025,
  **0 missing**, USA+CHN common positive years = 66 (indexed base eligible);
  NEON absent (indicator unregistered).
- `policy_rate_international` (BIS WS_CBPOL): LOCAL 6347 rows / 10 economies
  (USA 869, GBR 971, IND 969, JPN 855, DEU 606 ends 1998-12, ZAF 552, BRA 486,
  CHN 371, MEX 337, KOR 331; ranges 1946-01..2026-11, IND ends 2026-09);
  NEON absent.

### 2.4 Identity-key diff (indicator, country, period, vintage, source-role)

| bucket | count | composition |
|---|---|---|
| NEON-only | **294** | cpi_inflation 281 + neet_rate 12 + policy_rate 1 |
| LOCAL-only | **7645** | gdp_real_level 660 + gdp_real_level_usa 638 + policy_rate_international 6347 |
| shared, different value | **0** | — |

The 294 match the S20 receipt exactly: `new_periods 1` (FEDFUNDS 2026-09) +
`revised_periods 293` (cpi 281 = JPN36+MEX33+USA31+ZAF31+GBR30+IND29+KOR29+
CHN23+DEU21+BRA18; neet 12 = GBR11+DEU1) — `evidence/S20/production-refresh.txt:22-30`.
The 7645 match the U14/U15 import receipts exactly (42 immutable batches:
2 U14 + 20 U15 data + 20 no-op reruns; reruns inserted 0 → idempotent).

### 2.5 USA policy rate 2026 (max vintage per period)

LOCAL: 8 months Jan–Aug (3.64 ×4, 3.63 ×4), all vintage 2026-09-01 →
U16 acceptance "2026: 8/12 observed, missing (9,10,11,12)" is CORRECT locally.
NEON: 9 months Jan–Sep; Sep = **3.75 @ vintage 2026-10-01** → cloud "9/12".
Same boundary seen from two sides; neither is wrong for its own store.

### 2.6 GDPC1 chains, confirmed releases, replay readiness

| readiness condition | LOCAL | NEON |
|---|---|---|
| GDPC1 rows / periods / vintages | 638 / 319 / 43 | 0 / 0 / 0 |
| periods with >1 vintage | 15 (2023Q1 has 43) | 0 |
| release_calendar rows / confirmed | 15 / 15 | 0 / 0 |
| rows with release_time ≠ retrieval_time | present (GDPC1) | 0 |
| vintage_import_batches | 42 | absent |
| Revision explorer | READY (319 revised points: 56 value-changed, 263 same-value republications) | refresh chains only: cpi 281, neet 12 |
| Historical replay (confirmed) | READY (U14 acceptance 18/18; boundaries 2024-04-24/25, 2026-09-29/30) | NOT READY — `no_confirmed_release` / archive unavailable for every series |

Engines (`views/revisions.py`, `views/replay.py`, `views/vintage_archive.py`)
are unchanged since U09/U10; confirmed releases require genuine publication
instants (`ops/alfred_history.py` sets release_time = official FRED vintage
date). Refresh-only pipelines keep the retrieval proxy → zero confirmed
releases. **The cloud gap is data provenance, not code.**

### 2.7 Records newer in Neon than locally

- `refresh_runs` ids 5 (manual, partial 111/4 failed, 2026-10-11 15:42–16:58)
  and 6 (recovery, succeeded 8/8, 2026-10-11 17:00) — absent locally.
- 294 observation identities at vintages 2026-10-01 / 2026-10-11 (§2.4).
- Raw archives of the Oct refresh (Neon raw 16517 includes second archives
  per series; local raw lacks them).
- `derived_metrics`/`metric_versions`: 3525 `*.robust_z5` rows (9 keys) absent
  locally; the 9 `gdp_real_growth.robust_z` rows exist in BOTH.
- 4 later fallback briefing runs (last 2026-11-29) — cloud ops still active.
- Conversely LOCAL-only: 4 extra completed briefing runs (last 2026-11-01
  15:27 vs Neon 10:09), the U14/U15 raw archives, batches, calendar.
- **Common ancestor proof:** `refresh_runs` ids 1–4 are identical to the
  microsecond in both stores → both descend from the same 2026-09-10 state;
  divergence is purely post-seed activity in each direction.

## 3. Cloud testing-site measured facts (read-only browser inspection)

Artifacts: `cloud/01…17*.png`, `cloud/U16.1_cloud_audit_notes.md`,
`/tmp/u16_facts3.json`, `/tmp/u16_cmp_text.txt` (captures personally
re-verified on disk; subagent B's final consolidation received 2026-12-16
and incorporated below).

- Tabs = exactly the HEAD six: Overview, Country view, Comparison view,
  Research lab, Provenance view, AI briefing. Sidebar "Service: ok · data:
  database"; "Chart Display Mode / Continuous Segments"; in-page "Chart
  display mode" expander; "Card details" expander; unicode sparklines;
  as-of date 2026-12-16. → **U16-era code** (these features exist only in the
  innovationlab-upgrade lineage; `origin/main` has 4 tabs / 12-catalog,
  `origin/deploy` 3 tabs / 12-catalog).
- Overview USA cards: Real GDP growth 2.16 % (2025-01-01, vintage 2026-09-01);
  CPI 2.95 % (2024-01-01, vintage 2026-09-10); Unemployment 4.2 % (2025-01-01,
  vintage 2026-09-10); **Short-term policy rate 3.75 % per annum (2026-09-01),
  +0.12 pp vs 2026-08-01, vintage 2026-10-01**.
- "Latest releases": CPI **stored vintage 2026-10-11** (period 2023-01-01);
  **Confirmed 0 indicators / Unavailable 4** (no confirmed release date).
- Comparison indicator listbox: 12 options in `indicator_id` order; "Current
  health expenditure" immediately follows "Real GDP growth" → no
  `gdp_real_level*` entries. Policy rate: "All 1 covered economy: USA";
  BRA/CHN/DEU selection yields the U02/U05 empty-state message naming USA as
  the covered economy. Presets "Default (3 covered) / US–China / All covered".
- Country view: missing values named (`missing (wb_missing_value)`), vintage
  2026-09-10, freshness "lagging", days-since-retrieval 97 (2026-09-10 →
  2026-12-16) — consistent with Neon retrieval dates, not local U14/U15 ones.
- **USA policy rate, verbatim from the Country table sr-only grid**
  (aria-rowcount 868, scrolled to bottom): served range 1954-07-01 →
  2026-09-01, **867 monthly values, 0 gaps**; 2026 = **9 of 12 (Jan–Sep)**:
  Jan–Apr 3.64, May–Aug 3.63 (all vintage 2026-09-01), **Sep 3.75 @ vintage
  2026-10-01** — identical to the Neon max-vintage rows (§2.5). Freshness:
  last observed 2026-09-01, age 3 months, **66 days since retrieval**
  (2026-10-11 → 2026-12-16), "lagging". Local would render 866 values ending
  2026-08-01 and 97 days.
- **Provenance (USA):** account ownership 66 rows / 66 periods / **0 periods
  >1 vintage**; policy rate 867 / 867 / **0**; Revision explorer "0 with a
  comparable revision", every chain `single vintage`; Historical replay
  "**Replayed 0 of 867** … Excluded all — `no_confirmed_release`; Archive
  unavailable · 0 confirmed release dates; release_time is an ingestion
  proxy (it equals retrieval_time)" — exactly the Neon provenance state
  (§2.6). GDP-level indicator not selectable in Provenance.
- **Indexed mode:** radio present; 6 eligible stock/level-like series with
  base periods, 6 ineligible (growth/rate/policy) with explanatory alerts —
  matches HEAD `views/indexing.py` exclusions; no GDP-level series to index.
- **Developer diagnostics (opened read-only):** API base `http://127.0.0.1:8000`
  (in-process cloud runtime), `data version: s03-v1`, `read-cache TTL: 60s`,
  `health: ok / database`; **no git commit / app build version rendered**.
- **Load/health:** 303 auth chain then 200; app was cold-booting (no
  sleep-page button ever appeared); first fully-rendered load 16.4 s;
  `stException` 0 on every tab; mobile 390×844 capture clean. Exact
  cold-wake seconds NOT OBSERVED.
- **Export surface matches HEAD:** cloud shows pairs/regression/revisions/
  replay CSVs and no Country-view export; HEAD's five `st.download_button`s
  are exactly comparison-indexed (conditional on eligible indexed mode,
  `dashboard.py:1614`), pairs, regression, revisions, replay — HEAD has no
  Country-view export either. No fingerprint contradiction.

### Discriminator matrix (which store can produce the rendered value?)

| rendered cloud fact | NEON | LOCAL |
|---|---|---|
| 12 indicator options, no GDP-level/international entries | YES (12 registered) | NO (15) |
| policy rate covered USA only | YES | NO (BIS 10 economies) |
| USA policy 2026-09 = 3.75 @ vintage 2026-10-01 (9/12) | YES | NO (ends 2026-08 @ 2026-09-01, 8/12) |
| CPI stored vintage 2026-10-11 | YES | NO (max 2026-09-10) |
| Confirmed releases = 0 | YES (calendar 0) | NO (15 confirmed GDPC1) |
| WB panel vintages 2026-09-01/2026-09-10, retrieval age 97 d | YES | YES (shared ancestor) |
| policy served 867 values ending 2026-09-01; retrieval age 66 d | YES | NO (866 ending 2026-08-01; 97 d) |
| replay excludes 100% of periods, 0 confirmed releases, 0 revision chains for USA policy | YES | NO (GDPC1 chains + 15 confirmed) |

## 4. Root cause — symptom → layer

| symptom | layer | confidence | basis |
|---|---|---|---|
| only 12 indicators | **DB content** (Neon `indicators`=12; U14/U15 never published) | high | options are DB-driven: `app/dashboard.py:389,406-412,1244-1249`; `/indicators` = plain `db.query(Indicator)` with NO observation join or coverage filter (`api/routes.py:156`); parity §2.3; cloud listbox |
| policy rate USA-only | **DB content** (`policy_rate` USA-only; `policy_rate_international` unregistered in Neon) | high | parity §2.3; cloud "All 1 covered economy: USA" |
| real GDP level absent | **DB content** (both level indicators unregistered in Neon; imports local-only by authorization) | high | parity §2.4; `docs/decisions.md:63,65,69`; U15 receipt "production Neon was never read or written" |
| USA 2026 9/12 cloud vs 8/12 local | **DB content / freshness boundary** (Neon S20 refresh 2026-10-11 added FEDFUNDS 2026-09; local last refreshed 2026-09-10) | high | parity §2.5; S20 receipt:22; cloud card vintage 2026-10-01 |
| revision/replay not ready on cloud | **DB provenance gap** (0 confirmed releases, 0 calendar rows, 0 GDPC1) | high | parity §2.6; engine contracts unchanged since U09/U10 |
| gaps persist across reloads | **caching RULED OUT** | high | only `st.cache_data` ttl=60 s per process (`views/fetch.py:36-85`); retry buttons clear; no server-side cache, no Cache-Control, no lru_cache |
| gaps from query defaults | **API filtering RULED OUT** | high | no coverage filter; client paginates to `X-Total-Count` (`views/client.py:146-160`); `latest_vintage` collapses vintages only, never indicators/periods |
| missing U16 features | **NOT a cause on `-test`** (U16-era fingerprint). Would be code-version on any app tracking main/deploy (12-catalog, 4/3 tabs) | high for `-test`; medium for production app today | §3 fingerprint; `git show origin/main:app/dashboard.py:486`, `origin/deploy:292` |
| which DB/code the site uses | **deployment config = transport** (SCC secrets → env → `NEON_DATABASE_URL` precedence in `db/base.py:22-30`; `cloud_runtime.py:109-139,273-276` boots in-process API) | high | code path; not the content cause |

**Root cause (one sentence):** the testing site runs current U16-era code
against the Neon production store whose content stops at the 2026-10-11 S20
refresh of the 12-indicator S02 catalog, while the U14/U15 datasets (7645
identities, 42 batches, 15 confirmed calendar entries) exist only in the
isolated local docker DB because publishing to Neon was never authorized;
the 9-vs-8 month difference is the same refresh boundary seen from the other
side (Neon gained FEDFUNDS 2026-09 on 2026-10-11; local never refreshed after
2026-09-10).

## 5. Does the configured Neon DB correspond to the testing site's DB?

**VERDICT: NOT VERIFIED** (per directive: mark NOT VERIFIED if uncertain).

Verified links in the chain:
1. The audit's Neon session used `.env.local`'s unpooled URL, asserted same
   database + endpoint as the pooled `NEON_DATABASE_URL` (booleans only).
2. Measured Neon content == the S20 post-refresh state: 294 new identities
   equal the receipt's 1 + 293; `refresh_runs` 5/6 timestamps equal the
   receipt's run window; the receipt states its connection string was read
   from `.env.local` and names Neon branch `production`, db `neondb`.
3. Cloud-rendered values match that content on all six discriminators (§3),
   including two the local store cannot produce (Sep-2026 @ vintage
   2026-10-01; CPI stored vintage 2026-10-11; confirmed releases 0).

Unverified links (why NOT VERIFIED):
- The `-test` app's Streamlit Cloud console settings (branch, main file,
  secrets) are not in the repo and were not read; repo-wide there is **zero**
  mention of `macro-pulse-hl-test` (the only recorded SCC app is production
  `macro-pulse-hl`, S20 audit dated 2026-10-29). The checkpoint skill forbids
  inferring a destination from a public URL.
- Whether `.env.local`'s Neon URL is unchanged since the S20 invocation was
  not re-proven (values never printed); content equality makes drift
  unlikely but not impossible.
- An alternative Neon branch with byte-identical content cannot be excluded
  by reads alone.

What would close it (user action, no writes): read the `-test` app's SCC
secrets/branch in the console and compare host/database/branch against the
configured endpoint (booleans only), or confirm the console points at the
same Neon branch `production`. Code-version identity is already established
by rendered fingerprint; exact commit remains console-side.

## 6. Recommended remediation (PROPOSED — see sync-plan.md; NOT executed)

1. **Isolated staging first**: Neon branch from current head (preferred) or
   isolated local staging DB restored from a read-only Neon dump. Dev DB and
   production Neon untouched until separately authorized cutover.
2. **Backup/rollback**: read-only pg_dumps + sha256 of both stores; retain
   U15 snapshot; per-table md5 anchors; immutable batch manifests; rollback
   rehearsed on a disposable copy (branch drop / restore-from-dump).
3. **Schema**: `alembic upgrade head` on staging (f2a9c4e71b38 then
   b7e3f1a9c2d4; both additive); verify Neon rows/`robust_z5` metrics survive
   byte-identical; **after any cutover, restart both services** so the `bis`
   enum value is loaded (U15 enum-restart lesson, DatabaseContract.md:87-90).
4. **Merge**: insert-only, identity-keyed, skip-on-conflict, idempotent
   (second run inserts 0). Pass A local→staging: 7645 identities + raw
   archives + 42 manifests + 15 calendar rows. Pass B Neon→local (later
   authorized step): 294 identities + Oct raw archives + runs 5/6 + 3525
   `robust_z5` metric rows + later fallback briefing runs. Source ids remapped
   via (system, code, role); briefing claim evidence_refs remapped via
   identity key and recorded in manifests. Union target: 16065 normalized
   rows; new md5 anchor pinned (old f1690d11… is local-pre-merge only).
5. **Conflicts**: same identity+value → skip; same identity different value →
   quarantine for human decision (0 today); different vintage → keep both;
   NULL history never edited; no release-time inference from retrieval.
6. **Preserve newer cloud data verbatim**: Sep-2026 policy, 281 cpi revisions,
   12 neet rows keep Neon vintages/values; older vintages retained.
7. **Post-sync gates**: counts/anchors, idempotency, rollback rehearsal, CLI
   smoke, FULL pytest, ruff, focused suites, read-only acceptance (its 8/12
   pin becomes 9/12 — update pins in the SAME authorized commit), browser
   smoke 19 sessions at 1440×900 + 390×844 against staging.
8. **Authorization boundaries**: publishing to Neon = separate explicit
   authorization (00_START.md:25 "Separate permission to write local data
   from permission to publish data"); code revert would NOT undo a data
   publish (checkpoint SKILL.md:10). Cloud redeploy only after merge +
   authorization; `-test` needs no code change for the missing features —
   only data. Git checkpoints per phase on innovationlab-upgrade; no merge
   into main, no deploy without approval.
9. **Prevent re-divergence**: decide a single writer for scheduled refreshes
   (recommend cloud ops owns Neon; local becomes a dump-refreshed replica;
   deliberate imports proposed as manifests through the same staging
   rehearsal). Neon's fallback briefings through 2026-11-29 show cloud ops
   is still active, so the gap widens until decided.

## 7. Remaining uncertainties

1. `-test` SCC secrets/branch → correspondence NOT VERIFIED (§5).
2. Exact cloud commit (U16-era fingerprint only; console not readable).
3. Production app `macro-pulse-hl` state today (S20 confirmation 2026-10-29;
   main advanced 2026-11-29 with the editable-install fix).
4. `.env.local` Neon URL unchanged since S20 (content match strongly
   suggests yes; not re-proven without printing values).
5. Policy for divergent briefing history (local +4 completed runs; Neon +4
   later fallback runs) and `robust_z5` metrics — union proposed, user decide.
6. Refresh-schedule ownership / single-writer policy (§6.9).
7. Raw-archive union semantics: Neon raw carries second per-series archives
   (and recovery re-fetch archives) local lacks; dedupe by payload hash in
   the merge manifests (plan §4).
8. Exact cloud cold-wake duration NOT OBSERVED (boot spanned probes; first
   measured full render 16.4 s; no sleep-page button appeared).
9. App build/commit not rendered anywhere (diagnostics shows only
   `data version: s03-v1`); code identity rests on the rendered fingerprint.
10. Historical-cutoff replay with a chosen date not exercised on cloud
    (default latest mode recorded; with 0 confirmed releases any cutoff
    excludes all, so the outcome is determined by the data either way).

## 8. Compliance ledger and artifact inventory

- Reads only: two read-only DB sessions (asserted), public HTTPS GETs of the
  testing site, repo reads, `git log/show/diff/ls-tree/grep/merge-base` only.
- Writes only: `scripts/u16_1_parity_audit.py` (read-only tooling) and
  `evidence/U16.1/{parity.md,parity.json,sync-plan.md,audit-report.md,cloud/}`
  (cloud/ includes 17 screenshots + `U16.1_cloud_audit_notes.md`).
- No DB write/import/migration/delete; no app-code change; no deploy/config
  change; no Git commit/push/merge/reset/tag; no secrets printed or stored;
  no paid briefing; U17–U20 not started; untracked receipts preserved.
- **STOPPED after the audit. Awaiting authorization.**