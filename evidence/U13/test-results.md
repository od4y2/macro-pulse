# U13 — Source and Coverage Audit: acceptance gate receipt

RUN r20261215a · branch `innovationlab-upgrade` · REMOTE origin · measured 2026-12-16
Base / previous verified checkpoint: U12 = `4ddeab4b1c255620d06f8490f8f58fdca1cc965a`
U13 is a READ-ONLY AUDIT unit: NO src/app change, NO database writes, NO paid calls,
NO credential changes. New change set = audit tooling (scripts + tests), the audit
document, sanitized evidence, append-only state docs, and the reviewed Phase-2 prompts.
Environment: venv ~/venvs/mp-dev (Python 3.13), local docker PostgreSQL 16.15
(postgres:16-alpine, container macro-pulse-db-1), Streamlit 1.68, uvicorn :8000 +
Streamlit :8130 (both unchanged, no view change → no restart needed), system Chrome
159.0.8154.59 headless, playwright-core harness (/tmp/node_modules).
Local results below are PENDING REMOTE VERIFICATION at the checkpoint (gates 20–23);
the tested commit SHA is recorded OUTSIDE the commit in `evidence/U13/post-push-receipt.txt`.

## Gate 1 — Prior state + remote verification: PASS
- Starting HEAD = 4ddeab4b1c255620d06f8490f8f58fdca1cc965a (U12) == remote
  `refs/heads/innovationlab-upgrade` (evidence/U13/prior-state.txt).
- ALL THIRTEEN prior remote tags U01–U12 (incl. U04.1) peeled (`refs/tags/…^{}`) ==
  their recorded commit SHAs, UNMOVED. U12 tag object 9a76439c87afa61c447b633b70f9c11017c3d173.
- Remote main 0d2fbbe9ec3394231bb990376dfd5d8136d10adb is NOT a destination (no merge/deploy).
- Pre-existing untracked work preserved: evidence/U12/post-push-receipt.txt (NEVER staged);
  prompts/MacroPulse_Phase2/ reviewed + secret-scanned, included as reviewed docs.
- U01–U12 NOT rerun. Baseline full suite re-measured at the unchanged U12 HEAD:
  1852 passed, 1 warning, 131.27s, exit 0 (prior-state.txt).

## Gate 2 — Contracts, prompt, skills, state docs read: PASS
- prompts/MacroPulse_Phase2/00_START.md (common contract), MacroPulse_Plan.md (U13 scope,
  three denominators, price-puzzle erratum, credential/setup boundaries),
  U13_Source_and_Coverage_Audit.md, and the required local skills read.
- TASKS.md / STATUS.md / SESSION_STATE.md / docs/decisions.md / docs/CoBuildLog.md read.
- Extended Autonomous Execution Directive (U13→U16) received mid-unit and recorded
  (docs/decisions.md receipt entry; design-notes.md §13; OpsRunbook Phase-2 section).
  It SUPERSEDES the original stop-after-U13 instruction; U13 work was NOT interrupted
  or restarted; all completed progress preserved. U13 stays strictly read-only —
  local DB imports are authorized only from U14 with the directive §4 safeguards.

## Gate 3 — Single-agent execution (U13 contract): PASS
- "Keep U13 single-agent" honored: no subagents dispatched for U13. Main performed
  every probe, measurement, test, gate, doc append and (at checkpoint) Git operation.

## Gate 4 — Intended paths listed FIRST: PASS
- evidence/U13/design-notes.md §2 lists the intended change set before implementation;
  the actual change set matches (no src/app path, no .env.local, no logs/, no raw
  provider archives, no database dumps).

## Gate 5 — Credentials audited without exposure: PASS
- Boolean/name-only reporting: FRED_API_KEY present=True in .env.local (git-ignored,
  .gitignore line 2; `git ls-files` count 0); audit shell NEON_DATABASE_URL /
  DATABASE_URL / FRED_API_KEY unset (scripts self-load via setdefault, keys never
  printed). Existing valid credentials used unchanged; NO rotation, NO new host ever
  receives a key (FRED key only to api.stlouisfed.org; WB/BIS keyless).
- Config source resolved: db/base.py database_url() = NEON_DATABASE_URL → DATABASE_URL
  → DEFAULT_DATABASE_URL (committed local docker default); no auto .env.local loading
  in src/app; cloud_runtime.py bridges secrets only in the cloud path. The running API
  proven reading the LOCAL docker DB behaviorally (X-Total-Count 8126 == DB count;
  shared pin USA gdp 2025 = 2.16138195623856 SQL == API; pg_stat_activity Docker gateway).
  No connection string reproduced in evidence.

## Gate 6 — Database readiness + isolation: PASS
- Local docker PostgreSQL 16.15 (musl/aarch64), database/user macropulse; 8126 rows ==
  API X-Total-Count 8126; Neon cloud untouched (no production write).
- Test fixtures bind the DISPOSABLE macropulse_test database (auto-skip if PG
  unreachable); U13 tests use MockTransport only — no network, no DB writes.
- Panel-store fingerprint measured BEFORE and AFTER all U13 activity, IDENTICAL:
  rows=8126 valid=4506 wb_nulls=3620 value_sum=92653.923200
  md5=3dfa76d23b54c559f3c30236b47c7472 (coverage-measurements.sql §F).
  Data recovery point = the UNCHANGED panel store (previous-good-sha.txt).

## Gate 7 — Ingestion infrastructure + provenance inventory: PASS
- Connectors audited: fred.py (ALFRED realtime windows LIVE-ONLY; no-key → deterministic
  NO_KEY_FIXTURE "mocked"; vintage=provider realtime_start; release_time=retrieval
  proxy), worldbank.py (keyless v2, WB_PER_PAGE=20000, null → wb_missing_value),
  ilostat.py (SDMX 3.0 keyless fallback-only). NO BIS connector exists (U15 builds it).
- ops/retry.py bounded retries (max_attempts=3, sleeps [1.0, 2.0]; 429/500/502/503/504
  retryable; permanent errors raise at attempt 1); ops/refresh.py no_api_key fails
  BEFORE writes. U13 NEVER invokes refresh (no writes).
- refresh_runs provenance: run1 manual partial (WB done; FEDFUNDS fetch_failed SSL
  handshake timeout ×3), runs2–3 recovery failed identically, run4 recovery OK
  (FEDFUNDS attempts=1 new_periods=866). FEDFUNDS vintage 2026-09-01 = provider-reported
  realtime_start, DISTINCT from retrieval 2026-09-10 — four date kinds kept separate.

## Gate 8 — Minimal read-only provider probes: PASS
- FRED GDPC1: metadata 200 (Real Gross Domestic Product, Quarterly, Billions of Chained
  2017 Dollars, SAAR, 1947-01-01→2026-07-01); **421 vintages** 1991-12-04→2026-11-25;
  two real snapshots (old 2025-12-23, new 2026-11-25, window 2024):
  old {23082.119, 23286.508, 23478.57, 23586.542} → new {23115.975, 23320.074,
  23501.76, 23641.759}; deltas +33.856/+33.566/+23.19/+55.217;
  revision_observed=True; release_evidence_category=missing_release_evidence.
- World Bank NY.GDP.MKTP.KN USA: 66/66 non-null 1960–2025, meta {page:1, pages:1,
  per_page:20000, total:66, lastupdated:'2026-11-11'}; name "GDP (constant LCU)" —
  cross-country LEVELS not comparable (U15 caveat); pagination identity verified
  (per_page=10 → pages=7; page1 2025–2016, page2 2015–2006; disjoint/continuing/ceil).
- BIS WS_CBPOL 1.0 "Central bank policy rates": DSD BIS_CBPOL(1.0), dims FREQ(CL_FREQ)
  + REF_AREA(CL_BIS_GL_REF_AREA), 11 attributes, codelist 239 codes (`codes` key);
  detail=serieskeysonly → 98 series = 49 economies × {D,M}; US monthly sample 5.375
  for 2024-01/02/03; COMPILATION "From 19 Dec 1985 onwards: mid-point of the Federal
  Reserve target rate; from 1 Jul 1954 to 18 Dec 1985: US Fed Funds effective rate."
  → BIS US ≠ FEDFUNDS effective, NEVER interchangeable; SOURCE_REF "US Federal Reserve
  System"; DECIMALS 4. Brackets MUST be percent-encoded (literal → Tomcat 400).
- scripts/audit_sources.py 18/18 OK (FRED full history: CLVMNACSCAB1GQDE 143,
  CPIAUCSL 959/958, UNRATE 947/946, FEDFUNDS 869/869).
- Probe budget ≈62 read-only GETs + 13 post-lint re-run (design-notes §13 vs §9 ~30
  estimate; BIS discovery needed more endpoints). Re-run byte-identical except timestamp.
- FEDFUNDS live tail 2026-11-01 vs stored 866 ending 2026-08 → 3 months
  upstream-not-ingested STALENESS (not a DB change; U14/U15 population scope).

## Gate 9 — Coverage matrix + three denominators + frozen-report validation: PASS
- 8126 rows / 4506 valid / **3620 wb_missing_value nulls (44.55%) — EXACT frozen-report
  match**; no live change to stored data (fingerprint identical).
- Per-indicator rows/valid/null/first–last-valid measured for all 12 indicators
  (coverage-measurements.txt §B); 1235 of 3620 nulls = expected sparse-survey waves
  (account_ownership 610 + digital_payments 625); gdp 2 DISJOINT vintages
  (2026-09-01 → 2015–2025 n11/country; 2026-09-10 → 1960–2014 n55/country).
- d1 (valid ÷ all selected grid periods) and d2 (valid ÷ first–last valid span)
  computed per indicator×country on frequency-aware grids (111 grids);
  **d3 = UNKNOWN for ALL 111** (no publication calendar — never fabricated).
- release_calendar = 0 rows; release_time::date == retrieval_time::date on ALL rows;
  revised_series_periods = 0; no_record = 0 across all grids. Missing-reason vocabulary
  distinguished: not-yet-published / source-null (wb_missing_value) / no-record /
  request-failure. Confirmed-release replay remains GATED (U10 proxy/UNVERIFIABLE
  semantics preserved; U14 must not invent release dates).

## Gate 10 — Licenses + safe setup steps + per-source readiness: PASS
- WB datasets CC BY 4.0 VERIFIED (+ mediation/arbitration clause, attribution);
  BIS terms: unrestricted WITH BIS citation, translation disclaimer, no misleading
  endorsement, commercial no added charges, no warranty (bulk fallback exists);
  FRED Property Rights: third-party © possible — measured flags GDPC1=False (BEA),
  FEDFUNDS=False, CLVMNACSCAB1GQDE=True ("Copyright, European Union", Eurostat);
  ILOSTAT terms NOT reviewed → UNKNOWN (open question, next action recorded).
- Every dependency has an evidenced GO/BLOCKED/UNKNOWN state + next action
  (docs/SourceCoverageAudit.md). The two BLOCKED items are EVIDENCE gaps (confirmed
  release timestamps; publication calendar) gating specific downstream claims, not
  sources. Missing data that U14/U15 is designed to populate is NOT a blocker
  (extended directive §1). Safe Mac setup steps documented (user-only key rotation;
  .env.local edit in VS Code; git check-ignore verification; boolean-only reporting;
  no key to browser).

## Gate 11 — Price-puzzle erratum: PASS
- Product grep (src/app/docs/evidence/scripts/README): NO price-puzzle causal wording.
  Matches only in 4 EXTERNAL Phase-2 review files (/tmp/mp_u12_review/…). Erratum
  recorded in docs/SourceCoverageAudit.md §11 + docs/decisions.md: the US rate–inflation
  r≈+0.724 may contain policy response; correlation alone cannot identify a policy
  shock or the Price Puzzle; NO causal claim added. Frozen U12 review ZIP untouched.
  Frozen research pins carried verbatim (Monetary USA lag0 n65 slope +0.5557 r +0.7238;
  Phillips USA lag0 n34 slope −0.3104 r −0.3592 R² 0.1291 CI [−0.6007,−0.0200];
  Okun n34 slope −0.5944 r −0.8001 R² 0.6401).

## Gate 12 — Cold/warm timing baselines (U20 re-runs same conditions): PASS
- evidence/U13/timing-baselines.txt: cold 601/637/567 → median 601ms, range 567–637;
  warm BRA→CHN 359 (api=1), CHN→BRA 62 (api=0), BRA→CHN 560 (api=1) → median 359ms,
  range 62–560; all_pass=true, TIMING_EXIT=0; zero errors/exceptions/failed requests.
- Chrome 159.0.8154.59 headless 1440×900, 2026-12-16T05:33Z; content-available protocol
  (warm server cache → busy widget may never render; freshness proven by CONTENT
  CHANGE). Warm-cache caveat documented (first-ever uncached switch ≈600ms).
  Attempts 1–6 preserved under evidence/U13/timing/attempt-N/. Fingerprint identical
  pre/post timing.

## Gate 13 — Focused new tests (six required failure categories): PASS
- tests/test_u13_source_audit.py: **41 passed** (deterministic, MockTransport only).
  Categories pinned: missing key (no network, NO_KEY_FIXTURE), access refusal
  (401/403 permanent → attempt 1, no retry), rate limit (429 bounded retries, sleeps
  [1.0, 2.0], exhaustion re-raises), empty history, sparse survey (Findex waves),
  WB pagination (multi-page identity, never conclude from page 1); plus vintage
  parsers, bad-key payload/status paths, BIS sample parser.

## Gate 14 — Full pytest: PASS
- `env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-dev/bin/python
  -m pytest --ignore-glob='tests/* 2.py' -q -p no:cacheprovider`
- **1893 passed, 1 warning in 121.40s** (1852 baseline + 41 new; the 1 warning is the
  pre-existing third-party StarletteDeprecationWarning), PYTEST_EXIT=0 (gate-log.txt).

## Gate 15 — Lint + format (scoped to changed Python files): PASS
- ruff check: "All checks passed!" RUFF_CHECK_EXIT=0; ruff format --check:
  "2 files already formatted" RUFF_FORMAT_EXIT=0 (after I001/F841/PERF102/RUF100 fixes;
  probe re-run byte-identical except timestamp + focused 41 re-run green after the
  code change, per the re-run-final-gates contract).

## Gate 16 — CLI smoke: PASS
- `PYTHONPATH=src ~/venvs/mp-dev/bin/python -m macropulse.smoke` →
  "MacroPulse query service smoke test passed: {'status': 'ok', 'data_mode': 'database'}"
  SMOKE_EXIT=0.

## Gate 17 — Browser smoke (desktop 1440×900 + mobile 390×844): PASS
- 16/16 sessions passed (the sixteen U12 sessions unchanged as regression — U13 has
  no view change); briefingGenerationTriggered=**false** ("Generate briefing" visible,
  NEVER clicked); non-asset-block totals consoleErrors=0 pageErrors=0 failedRequests=0;
  asset-block 27/1 = INTENTIONAL Plotly-bundle block (plotlyMentioned=true, passed).
- SMOKE RESULT: PASS, BROWSER_SMOKE_EXIT=0; report generatedAt 2026-12-16T06:08:22.554Z.
- Attempt 1 (05:44:55Z) killed by the execution tool's 10-minute cap at 13/16 sessions
  — a TOOLING timeout, NOT a harness failure; partial preserved /tmp/u13_browser_attempt1/
  (NOT committed); full background re-run (05:56:07Z→06:08:22Z) green. Recorded honestly
  in gate-log.txt; NO assertion weakened.

## Gate 18 — No DB writes / no src-app change (audit boundary): PASS
- Panel-store fingerprint IDENTICAL before/after ALL U13 activity (gate 6).
- `git diff 4ddeab4b -- src app` = EMPTY (0 lines): the entire application source tree
  byte-unchanged vs U12; pinned S03 schemas + whole API layer + briefing engine 0 diff.
- No refresh invoked; no paid call; no credential change; no production touch.

## Gate 19 — Evidence + state docs (append-only): PASS
- evidence/U13/: prior-state.txt, design-notes.md (§1–§13), coverage-measurements.sql
  + .txt, source-probe.txt (+ post-lint re-run NOTE), audit-sources.txt (18/18),
  fedfunds-live-tail.txt, fred-copyright-flags.txt, bis-discovery-notes.md,
  timing-baselines.txt + timing/ (final json + 6 pngs + attempts 1–6), gate-log.txt,
  previous-good-sha.txt, test-results.md (this receipt), browser/ (177 files:
  smoke-report.json + run log + sanitized captures).
- docs/SourceCoverageAudit.md (14 sections) NEW; docs/OpsRunbook.md Phase-2 operator
  section APPENDED; docs/decisions.md 3 U13 entries APPENDED (audit decision;
  price-puzzle erratum + prompts inclusion + U12-receipt preservation; extended
  directive receipt); TASKS.md / STATUS.md / SESSION_STATE.md / docs/CoBuildLog.md
  U13 acceptance entries APPENDED. prompts/MacroPulse_Phase2/ included as reviewed
  docs (credential-pattern + 32-hex scans clean; precedent prompts/MacroPulse_Upgrade/).

## Gates 20–23 — Checkpoint (executed at the checkpoint; PENDING at receipt write time)
- Gate 20: staged-diff review + secret scan (reviewed paths ONLY; never .env.local,
  evidence/U12/post-push-receipt.txt, logs/, /tmp archives; known false positives:
  public SHAs match [a-f0-9]{32}).
- Gate 21: commit "U13: Source and Coverage Audit" + push origin/innovationlab-upgrade.
- Gate 22: annotated tag macropulse/r20261215a/U13 pushed; remote branch + peeled tag
  both == HEAD; all prior tags U01–U12 verified UNMOVED.
- Gate 23: post-push receipt OUTSIDE the tested commit (evidence/U13/post-push-receipt.txt);
  U12 + the unchanged panel store retained as recovery points; DB fingerprint re-verified.
Results recorded in evidence/U13/post-push-receipt.txt (written after the push).

## Recovery
- Previous good / rollback target: U12 4ddeab4b1c255620d06f8490f8f58fdca1cc965a.
- Rollback ONLY via a separately authorized `git revert <U13 commit SHA>` on a recovery
  branch; never auto-revert, never force-push, never move existing tags.
- Data recovery point: the panel store is UNCHANGED by U13 (fingerprint above); no
  database dump in evidence (contract: never publish database dumps).

## Next
Per the Extended Autonomous Execution Directive: U13 accepted → automatically proceed
to U14 (Revision History and Replay), then U15, U16, then STOP (no U17). U14+ local
imports authorized with the directive §4 safeguards (local target verified, recovery
snapshot, preserve existing observations/vintages, idempotency, provenance; main-only
imports/Git; ≤2 subagents with non-overlapping ownership).