# U13 design notes — Source and Coverage Audit

Date: 2026-12-16 · Branch: innovationlab-upgrade · RUN r20261215a · REMOTE origin
Starting SHA / rollback target: U12 `4ddeab4b1c255620d06f8490f8f58fdca1cc965a` (remote branch + peeled tag verified equal; all 13 prior tags unmoved — see prior-state.txt).
Execution mode: **single main agent** (common contract: "Keep U13 single-agent"). No subagents.

## 1. Unit boundary

U13 is an AUDIT unit: identify exactly which inputs are usable, absent or misconfigured
before expanding scope. **No src/ or app/ change is intended** (pinned S03 schemas, API
layer, views, briefing engine stay 0-diff, mirroring the U12 integration-unit pattern).
**No DB writes** to the panel store; no imports/refresh runs; no paid calls; no key
changes; no production access. A blocked live dependency is documented as BLOCKED and
must prevent downstream activation (U14 ALFRED depends on FRED; U15 GDP levels depend on
WB KN; U15 international rates depend on BIS).

## 2. Intended paths (listed FIRST, per the U13 prompt "List intended paths first")

| Path | Kind | Purpose |
|---|---|---|
| `scripts/u13_source_probe.py` | NEW unit tooling | Reproducible minimal read-only probes: FRED GDPC1 metadata + vintage dates + two snapshots (existing FredConnector + same-host FRED endpoints); WB NY.GDP.MKTP.KN via existing WorldBankConnector + pagination metadata; BIS WS_CBPOL structure + small sample (keyless). Pure testable failure classifier. Sanitized output only (booleans, HTTP statuses, counts, categories, public metadata; never keys, never key-bearing URLs). Precedent: `scripts/audit_sources.py` (S05). |
| `tests/test_u13_source_audit.py` | NEW tests | Mocked-transport coverage of the six required cases where gaps exist (explicit 401/403 access refusal classification, probe failure categories incl. no-vintage / missing-release-evidence, WB multi-page pagination metadata, empty vintage-date history). No network, no paid calls, no panel-DB writes. |
| `scripts/u13_timing.js` | NEW unit tooling | Cold/warm timing harness: 3 cold starts + 3 warm switches, fixed snapshot/browser/viewport (1440×900, system Chrome via playwright-core), timed to content-available; records durations, request counts, exception counts. Reusable by U20 under identical conditions. |
| `docs/SourceCoverageAudit.md` | NEW documentation | The U13 deliverable: per-source matrix (source/series/frequency/units/economies/valid periods/missing reasons/vintage count/auth/license/last sync), three coverage denominators, GO/BLOCKED/UNKNOWN per dependency + next action, license questions, safe setup steps, price-puzzle erratum. |
| `docs/OpsRunbook.md` | APPEND-ONLY | Short U13 section pointing to the audit + safe setup steps (existing S17/U12 content untouched). |
| `evidence/U13/*` | NEW evidence | prior-state.txt (written), design-notes.md (this file), probe outputs, audit-sources rerun, coverage measurements + denominators, erratum grep record, timing results, gate receipts, remote-tags verification, previous-good-sha.txt, post-push receipt (OUTSIDE the tested commit). |
| `TASKS.md`, `STATUS.md`, `SESSION_STATE.md`, `docs/decisions.md`, `docs/CoBuildLog.md` | APPEND-ONLY | U13 acceptance entries per the common contract. |
| `prompts/MacroPulse_Phase2/` | PRE-EXISTING untracked | User-delivered Phase-2 prompt folder (00_START, plan, U13–U20, skills). Precedent: `prompts/MacroPulse_Upgrade/` IS tracked. Decision: include in the U13 commit as reviewed documentation after full content review + secret scan. Never delete. |
| `evidence/U12/post-push-receipt.txt` | PRE-EXISTING untracked | PRESERVED, never staged, never deleted (kept outside the tested commit by design). |

No other paths will be touched. If a probe or gate reveals a product defect, it is
recorded honestly; any fix stays inside the unit boundary and re-triggers all final gates.

## 3. Credentials availability (NAMES / booleans only — no values anywhere)

- `.env.local` present; git-ignored (`.gitignore:2`); `git ls-files` count 0 (never tracked).
- Variable NAMES present: `DATABASE_URL`, `FRED_API_KEY`, `LLM_API_KEY`, `LLM_BASE_URL`,
  `LLM_EXTRA_BODY`, `LLM_MODEL`, `LLM_PROVIDER`, `NEON_BRANCH`, `NEON_DATABASE_URL`,
  `NEON_DATABASE_URL_UNPOOLED`. (Presence = name listed in the file; values never read
  into evidence. Whether the FRED key actually authenticates is established by the live
  probe's HTTP status, not by printing anything.)
- Audit shell: `NEON_DATABASE_URL`/`DATABASE_URL`/`FRED_API_KEY` all UNSET (booleans
  measured). Probes load `.env.local` explicitly through the EXISTING ingestion-path
  loader (`scripts/audit_sources._load_local_env`, setdefault semantics: explicit env
  wins) and send the FRED key ONLY to `api.stlouisfed.org` (the existing approved FRED
  host). **Never to a new host.** WB and BIS probes are keyless.
- Plan-mandated user actions (NOT performed by U13 — no unauthorized key changes):
  rotate the screenshot-exposed old FRED key, Neon password and model credentials in
  their respective consoles; check other authorized local consumers of the old values
  (the `claude-macro` launcher reads `LLM_API_KEY` from `.env.local` at runtime —
  recorded in SESSION_STATE; untouched by U13). Safe setup steps are written into
  `docs/SourceCoverageAudit.md` per the plan's Mac setup section.

## 4. Which config source the project actually reads (plan setup step 4)

- **Query service / dashboard**: `src/macropulse/db/base.py::database_url()` resolves
  `NEON_DATABASE_URL` → `DATABASE_URL` → the committed local docker default (dev-only
  credential, public in the repo; not reproduced here). There is NO automatic
  `.env.local` loading in `src/` or `app/` (no dotenv import); `cloud_runtime.py`
  bridges secrets into `os.environ` only in the cloud deployment path, before module
  import, env-explicit always wins. Locally the processes read `os.environ` at
  boot/call time.
- **FRED connector**: `FRED_API_KEY` from `os.environ` at construction
  (`connectors/fred.py:133`); explicit `api_key` argument wins.
- **Briefing**: `LLM_*` read at CALL time via `LLMSettings.from_env()`
  (`briefing/llm.py`); provider default `openai-compatible`; OpenAI-compatible
  `POST {LLM_BASE_URL}/chat/completions`; timeout default 240 s (bounds 1–600 s).
  U13 issues NO LLM request (live AI verification is U19's authorized scope).
- **Scripts**: `scripts/audit_sources.py` self-loads `.env.local` (the existing
  ingestion-path config loader reused by the U13 probe).
- **Running stack identity (behavioral proof, read-only)**: API
  `X-Total-Count: 8126` == docker `normalized_observations` 8126; shared pin USA
  `gdp_real_growth` 2025-01-01 = `2.16138195623856` identical via SQL and API;
  `pg_stat_activity` shows exactly 2 idle host connections from the Docker gateway
  (192.168.65.1) + the audit psql socket. The running API therefore reads the LOCAL
  docker DB. Neon cloud untouched (no Neon connection attempted; `NEON_DATABASE_URL`
  unset in every U13 command environment). Process env VALUES cannot be inspected on
  macOS without materializing credentials (`ps eww` previously denied by the safety
  classifier) — behavioral identity is the honest evidence; command lines only were
  read (`ps -o command=`).

## 5. Database readiness (local, NOT production)

- Container `macro-pulse-db-1`, `postgres:16-alpine`, Up 24 h (healthy), port 5432.
  Server: PostgreSQL 16.15 aarch64-unknown-linux-musl (Alpine) → the local container.
- Panel DB `macropulse`: 10 countries, 12 indicators, 8126 normalized rows (all
  `evidence_label=real`, `quality_grade=ungraded`), 8126 raw rows, `release_calendar`
  0 rows, 4 refresh runs, 12 source_catalog entries (11 world_bank + 1 fred).
- **U13 makes NO writes.** No import, no refresh, no migration, no snapshot restore.
  Data recovery point: the store is unchanged since the 2026-09-10 ingestion; its
  fingerprint (row counts, per-system retrieval bounds, vintage totals 976/7150) is
  recorded in prior-state.txt and re-verified at the end of the unit. No database dump
  is placed in evidence (contract: never publish database dumps). Code recovery point:
  U12 tag `macropulse/r20261215a/U12` → `4ddeab4b…`.
- **Test isolation**: `tests/conftest.py` binds DB fixtures to a DISPOSABLE
  `macropulse_test` database (DROP/CREATE per fixture; auto-skip when PostgreSQL is
  unreachable). pytest never writes the panel DB. U13 keeps this convention.

## 6. Ingestion-path inventory (existing, reused — not modified)

- `connectors/fred.py`: live mode (key → `https://api.stlouisfed.org/fred/series/observations`,
  every point `real`) vs deterministic no-key fixture mode (`mocked`, never presented as
  observed). ALFRED realtime windows (`realtime_start/end`) are LIVE-ONLY: requesting a
  vintage without a key raises ConnectorError (no silent mock). `vintage` = provider
  `realtime_start`; plain endpoint has no first-release timestamps → `release_time =
  retrieval_time` proxy (documented limitation). FRED missing marker `"."` → explicit
  `fred_missing_value`, never dropped. 60 s timeout (S17 SSL-handshake fix).
- `connectors/worldbank.py`: keyless API v2, live-by-default, `WB_PER_PAGE=20000`
  single generous page (panel series ≤ ~70 rows; pagination metadata present in raw
  payloads: measured `page:1, pages:1, per_page:20000, total:66` for NY.GDP.MKTP.KD.ZG).
  `value:null` → explicit `wb_missing_value`. Vintage = retrieval date (current snapshot
  only; no per-observation release timestamp — documented limitation). Annual periods
  stored as ISO year start. Client-side year filtering (API open-ended ranges rejected).
- `connectors/ilostat.py`: SDMX 3.0, keyless; fallback-only (youth unemployment, NEET);
  NOT fetched by the scheduled layer (fallback application is a human decision).
- `connectors/base.py`: `RetryableFetchError` for HTTP {429,500,502,503,504}; plain
  `ConnectorError` for other 4xx/parse failures (permanent, attempt 1).
- `ops/retry.py`: RetryPolicy max_attempts=3, delays 1 s + 2 s (injectable sleep);
  retryable = RetryableFetchError + httpx.TransportError only; exhaustion re-raises last.
- `ops/refresh.py`: plan = catalog PRIMARY sources × covered countries (FEDFUNDS
  USA-only via `SourceRef.countries`); FRED without key fails `no_api_key` BEFORE any
  write; closed failure vocabulary `no_api_key / fetch_failed / normalization_error /
  persist_error / unknown`; raw archive commits first; revision-diff persistence
  (new/changed periods only → idempotent re-runs); per-series isolation; exit codes
  0/1/2. **U13 never invokes a refresh cycle** (it writes); only its read-only paths
  and vocabulary are audited.
- `scripts/audit_sources.py`: the S05 reproducible live audit (all catalog primary +
  fallback codes, USA probe country; FRED probed only when the key is set, else SKIP).
  U13 re-runs it ONCE as the per-source readiness evidence (no duplicated broad scans).

## 7. Measured provenance facts (read-only SQL + raw archive)

- Refresh history (all 2026-09-10): run 1 manual `partial` 111 series / 1 failed
  (FEDFUNDS `fetch_failed`, SSL handshake timeout, attempts recorded); runs 2–3
  recovery `failed` (same); run 4 recovery `succeeded` (FEDFUNDS ok, attempts=1,
  points_fetched=866, new_periods=866 — the 60 s-timeout fix). Last successful sync:
  world_bank 2026-09-10 07:02:07Z (run 1), fred 2026-09-10 07:05:08Z (run 4).
- Stored vintages: 2026-09-01 → 976 rows (WB gdp 2015–2025 ×10 = 110, retrieved
  2026-09-01, pre-refresh_runs initial load; FEDFUNDS 866 — see next bullet);
  2026-09-10 → 7150 rows. GDP vintages DISJOINT (no overlapping period) →
  revised_series = 0; every other indicator single-vintage.
- **FEDFUNDS vintage-vs-retrieval subtlety (resolved from the raw archive)**: all 866
  rows were created by run 4 on 2026-09-10 (`retrieved_at` 2026-09-10 07:05:01Z) but
  carry vintage **2026-09-01** because the FRED response itself reported
  `realtime_start=realtime_end=2026-09-01` (raw payload preserved verbatim). The stored
  vintage is the PROVIDER-REPORTED realtime date, distinct from the retrieval date —
  exactly the four-dates separation the data skill requires. `release_time ==
  retrieval_time` on all 8126 rows (ingestion proxy; 0 confirmed releases;
  `release_calendar` empty) — replay/revision features honestly UNAVAILABLE on real
  data (U09/U10 acceptance states).
- Missingness: 3620 nulls, ALL `wb_missing_value` (44.55% of 8126); 4506 non-null;
  fred 866/866 non-null. Per-indicator null counts measured (see coverage receipt).

## 8. Existing test coverage for the six required cases (map before adding)

| Required case | Existing coverage | U13 gap action |
|---|---|---|
| Missing key | `test_fred_connector.py` no-key deterministic/mocked + missingness; `test_vintage_control.py::test_fred_realtime_without_key_is_rejected`; `test_ops.py::test_refresh_series_no_api_key_fails_honestly` | covered — regression re-run; probe classifier adds `missing_config` category test |
| Access refusal | connector tests use 503/500 (retryable); `test_ops.py::test_worldbank_4xx_is_permanent` + `test_refresh_series_permanent_failure_fails_fast`; FRED `error_message` payload raises | ADD explicit 401/403 → permanent ConnectorError (attempt 1) for FRED + WB; FRED 400 bad-key `error_message` → auth category in classifier |
| Rate limit | `test_ops.py::test_fred_429_is_retryable`, backoff sequence, exhaustion, `test_refresh_series_retryable_failure_exhausts_and_records` | covered — regression re-run; classifier `rate_limited` test |
| Empty history | `test_fred_connector.py::test_empty_observations_list_is_valid`; WB `null_rows_list_is_empty_result`; `test_vintage_control.py::test_revision_deltas_empty_history`; summary empty-input tests | covered; ADD empty VINTAGE-DATES history → `no_vintage_evidence` category |
| Expected sparse survey | `test_coverage.py` (5 observed / 66 grid / 61 gaps fixture, survey-metadata gating, wave markers, source-gap vs no-record caption); `test_integration_journey.py` sparse waves | covered — regression re-run; coverage matrix documents the two sparse Findex surveys (1235 of 3620 nulls per plan §01) |
| Pagination | API: `test_api_service.py` observations/countries pagination + invalid-pagination rejection; WB connector asserts `per_page` param (single-page design) | ADD WB multi-page metadata semantics (mocked `per_page=10` pages 1/2, total/pages identity) + live KN pagination probe; never conclude from page 1 (U03 lesson) |

## 9. Probe plan (minimal, read-only, existing hosts)

Request budget (~30 GETs total, all read-only):
1. `scripts/audit_sources.py` ONCE (existing S05 path; ~18 catalog probes; FRED live
   only if the key authenticates; output captured verbatim, keys never printed).
2. FRED GDPC1 (key → api.stlouisfed.org ONLY): `series` metadata (1 GET),
   `series/vintagedates` (1 GET), two snapshots via existing
   `FredConnector.fetch_series("GDPC1", realtime_start=realtime_end=<vintage>,
   observation_start=2024-01-01, observation_end=2024-12-31)` (2 GETs, 4 quarterly
   points each) — same-quarter values across two releases + date basis.
3. WB NY.GDP.MKTP.KN (keyless): existing connector full fetch (1 GET), indicator
   metadata for units (1 GET), small-page pagination pages 1–2 at `per_page=10`
   (2 GETs) — total/pages/per_page identity + non-overlapping years.
4. BIS WS_CBPOL (keyless, NEW host but NO key sent): dataflow structure + codelist
   discovery + one small sample (≤ ~6 GETs, documented endpoint shapes from
   stats.bis.org/api-doc/v2). If unreachable → record `network` category, check the
   official bulk-download page + terms (data.bis.org/topics/CBPOL) via read-only fetch,
   mark BLOCKED with the fallback path; never fake a sample.

Failure categories reported SEPARATELY (plan §02): missing config / auth / network /
no-vintage / missing-release-evidence, plus rate-limit / http / parse / empty-history.
Every probe line: boolean status, HTTP status, valid-record counts, exception category.
Sanitized evidence only; raw provider archives are NOT committed (contract).

## 10. Cold/warm timing plan (plan §03 U13 line 63)

3 cold starts (fresh browser context, no cache) + 3 warm switches (same warm context,
country selection change), fixed data snapshot (fingerprint above; no writes during
timing), fixed browser (system Chrome via playwright-core) and viewport (1440×900),
timed to CONTENT-AVAILABLE (the same visible-content waits the validated smoke harness
uses — not fixed sleeps). Record per-run duration, request count, exception count;
report medians + ranges so U20 can re-run identical conditions. Methodology +
server-side-fetch caveat (browser /observations counters are 0 by design) documented.

## 11. Price-puzzle erratum plan (plan §03 U13 line 65)

The Phase-2 audit report (`/tmp/mp_u12_review/02_economic_research/EconomicResearchVerification.md`
§C) described the USA rate–inflation positive association (r ≈ +0.7238) with
"price puzzle" / policy-endogeneity wording. Per the plan: contemporaneous correlation
≈ 0.724 may contain policy response; correlation alone cannot identify a policy shock
or a Price Puzzle. U13 greps the PRODUCT (src/, app/, docs/, committed evidence) for
such wording: if it exists only in audit materials, record an erratum (the external
Phase-2 package is outside the repo; the erratum is recorded in docs/SourceCoverageAudit.md
+ decisions.md, and the product is confirmed clean). No causal claim is added anywhere.

## 12. Gate plan (common contract)

Focused U13 tests → full pytest (baseline 1852 + new; env -u NEON_DATABASE_URL
-u FRED_API_KEY; --ignore-glob='tests/* 2.py'; -p no:cacheprovider) → scoped ruff
check + format --check on changed files → `python -m macropulse.smoke` → browser smoke
16 sessions 1440×900 + 390×844 on the integrated final state (BROWSER_SMOKE_EXIT read
from the log, not the masked pipeline) → capture review → sanitized evidence + state
docs → staged-diff review + secret scan → commit "U13: Source and Coverage Audit"
(reviewed paths only) → push origin/innovationlab-upgrade → annotated tag
macropulse/r20261215a/U13 → verify remote branch + peeled tag == HEAD → post-push
receipt OUTSIDE the tested commit. Re-run affected final gates after ANY code change.
Known churn guard: the running Streamlit logs to committed `evidence/U11/streamlit-8130.log`;
if it is restarted/killed, restore that file via git checkout before staging (U09–U12 practice).
STOP after U13. Do not start U14.

## 13. Extended directive receipt (mid-unit, 2026-12-16)

The user's "Extended Autonomous Execution Directive — U13 through U16" arrived
during U13 and SUPERSEDES §12's "STOP after U13. Do not start U14." (the §12 text
is preserved as the original plan). U13 itself is NOT interrupted or restarted:
the audit, probes, measurements, tests and gates continue exactly as planned;
only the post-acceptance boundary changes. After U13's full acceptance + verified
remote checkpoint, auto-proceed sequentially U14 → U15 → U16 (never concurrent
units; U14/U15/U16 main + <=2 subagents, non-overlapping ownership, main-only Git
and DB imports), then final delivery and STOP after U16 (no U17). From U14,
local-DB imports of verified public observations are authorized with the
directive's safeguards (local target verified, recovery snapshot, preserve
existing observations/vintages, idempotency, provenance); U13 remains strictly
read-only. Missing data that U14/U15 is designed to populate (e.g. the 3-month
FEDFUNDS upstream tail, GDP levels, international rates, multi-vintage history)
is not itself a blocker. Full receipt recorded in docs/decisions.md.

Actual probe budget (measured, vs the §9 estimate of ~30 GETs): ~62 read-only
GETs for the initial probe pass (BIS structure discovery needed more endpoints
than estimated: dataflow + DSD + codelist + serieskeysonly coverage + sample)
+ 13 for the post-lint re-run; all read-only, all to the existing approved hosts
(FRED key only to api.stlouisfed.org; WB/BIS keyless). The re-run output was
byte-identical except the timestamp (evidence/U13/source-probe.txt NOTE).
