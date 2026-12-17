# Operations Runbook (S17, 2026-09-10)

The scheduled-refresh layer is `src/macropulse/ops/`. Everything here is in
code and tests (`tests/test_ops.py`, 46 tests); this page is the operator's
map, not a second source of truth.

## Run modes

All commands from the repo root need `PYTHONPATH=src` (`.venv` hidden-flag
defect, E01).

| Mode | Command | What it does |
|---|---|---|
| One cycle | `PYTHONPATH=src python -m macropulse.ops.refresh [--indicator ID ...] [--country ISO3 ...] [--trigger manual\|scheduled\|recovery]` | Plan → fetch with retries → raw archive → normalize → revision-diff persist → one `refresh_runs` row |
| Cron-able one-shot | same, via cron/systemd (no state between runs) | One cycle; cron owns the schedule |
| Daemon | `PYTHONPATH=src python -m macropulse.ops.refresh --daemon` | Stdlib scheduler loop: one cycle at startup, then daily at 06:00 UTC |
| Dry run | `--dry-run` | Prints the planned series; touches no data, writes no run row |

Exit codes: `0` succeeded, `1` partial (some series failed), `2` failed
(all series failed, or the plan was empty). Cron/systemd should alert on
non-zero; a partial run is still a run that mostly worked — read
`refresh_runs.error` and the per-series outcomes before retrying.

Example cron entry (daily 06:10 UTC, key sourced from a root-only file;
log captured by cron to the same JSONL file the CLI writes):

```cron
10 6 * * * cd /path/to/macro-pulse && FRED_API_KEY=$(grep '^FRED_API_KEY=' /path/to/.env.local | cut -d= -f2) PYTHONPATH=src .venv/bin/python -m macropulse.ops.refresh --trigger scheduled >> logs/refresh.jsonl 2>&1
```

Do NOT run the daemon and the cron entry together — one scheduler per
database (the layer is single-host, in-process; nothing arbitrates two
concurrent refreshes beyond the audit rows they both write).

**Schedule disclaimer**: 06:00 UTC is a POLLING convention — a time we
chose to check providers — not a claim about when providers release
data. The release calendar is unpopulated by S07 decision, so no expected
release times exist to schedule against.

## What one cycle does

1. Marks any stale `running` run rows as `interrupted` (the process died
   mid-run; the audit trail never says "running" forever).
2. Seeds reference data if missing (locked S01 countries + S02 catalog
   indicators; insert-only, never updates).
3. Plans series: every catalog indicator's PRIMARY source × the
   countries that source covers (`SourceRef.countries`; `None` = whole
   panel). Default plan = 111 series (11 World Bank panel-wide indicators
   × 10 economies + policy_rate USA). Fallback sources are NOT fetched
   automatically — fallback application is a human decision (and the
   account_ownership "fallback" is a different measure, the female
   variant, not a country alternative).
4. Per series: retry-bounded fetch → raw archive commit (the fetch DID
   happen) → normalize under S06 rules → revision-diff persist → commit.
   One failing series never aborts the others; progress commits per
   series.

**Revision-diff persistence**: a normalized row is born only when a
period is first observed or its (value, missing_reason) changed versus
the latest stored vintage. Unchanged re-observations land in the RAW
store only — raw is the complete retrieval archive, normalized is the
revision chain. Consequences: re-runs are idempotent (live-proved: an
immediate re-run wrote 0 new rows over 10 series × 66 periods), and
RQ4 revision chains stay readable (every normalized row is a change,
not a daily no-op).

**No silent mocks**: FRED series without `FRED_API_KEY` fail with reason
`no_api_key` BEFORE any DB write. The S04 no-key fixture mode is a
test/dev convenience; the scheduled layer never fills the governed
store with fixture data. Recovery = fix the cause (e.g. source the key)
and re-run; `--trigger recovery` records why the re-run happened.

## Failure vocabulary (closed)

Run statuses: `running | succeeded | partial | failed | interrupted`.
Series statuses: `ok | failed`. Failure reasons:
`no_api_key | fetch_failed | normalization_error | persist_error | unknown`.

- `fetch_failed` — connector error or transport error; 4xx/parse errors
  fail on attempt 1, retryable errors only after retries are exhausted.
- `normalization_error` — the series violated S06 rules (e.g. duplicate
  (period, vintage)); raw archive is still committed (provenance).
- `persist_error` — database write failed; the series is rolled back.
- `unknown` — anything unexpected; detail carries the original message.

## Retry policy

`RetryPolicy(max_attempts=3, base_delay=1.0s, backoff_factor=2.0)` — on
a retryable failure (HTTP 429/500/502/503/504 or a transport error) the
layer sleeps 1s, retries, sleeps 2s, retries, then lets the last error
escape as `fetch_failed`. Worst-case added latency ≈ 3s per failing
series, bounded. Constants are class attributes on `RetryPolicy` — the
policy is injectable everywhere so tests assert delays without
sleeping. 4xx and parse errors are permanent: no retry, attempt 1.

## Logs

JSONL, one object per line: `ts` (UTC ISO-8601), `level`, `event`, plus
event fields (`default=str` so an unserializable field degrades, never
crashes the run). Default file `logs/refresh.jsonl` under the CWD
(gitignored); override with `--log-file`. A human-readable stream also
goes to stderr (cron capture). Events: `run_started`,
`run_interrupted_marked`, `run_finished`, `series_started`,
`series_finished` (carries the full per-series outcome),
`series_retry`, `daemon_started`, `daemon_sleep`, `dry_run_plan`.

The log answers "what happened, in order"; the run row answers "what is
the final state". They are written by the same events — no divergence
between what the log says and what the DB records.

## The run record (`refresh_runs`, migration `c9af6b543047`)

One row per cycle: `trigger`, `status`, `series_total`, `series_failed`,
`outcomes` (JSON list — one record per series with counts and, for
failures, the closed reason + detail), `error` (run-level note),
`started_at`/`finished_at`. Append-only lifecycle: inserted `running`,
updated until finished; a `running` row at run time means the process
died and the next run marks it `interrupted`. Query it directly:

```sql
SELECT id, trigger, status, series_total, series_failed, error
FROM refresh_runs ORDER BY id DESC LIMIT 10;
```

## Secrets

`FRED_API_KEY` is read from the environment (or `.env.local` via the
cron/grep pattern above). It is never logged, never written to evidence
outputs, and `.env.local` is gitignored. A run without the key is a
recorded `no_api_key` failure — never mocked data.

## What is NOT here (honest boundaries)

- No alerting/monitoring beyond the run row + log stream; the run row is
  the machine-readable signal for any future watchdog.
- No cron entry is pre-installed anywhere — the one-shot and the daemon
  exist and are documented here; wiring one up is a deployment decision.
- The scheduler is single-host and in-process, not distributed-safe.
- `cached` evidence label remains RESERVED/unemitted: the refresh layer
  stores live `real` rows or records failure; it never re-labels
  existing data.

## InnovationLab upgrade (U01–U12) — operator guide

Appended by U12 (Integration and Rollback Rehearsal, RUN `r20261215a`,
branch `innovationlab-upgrade`, remote `origin`). The S17 content above
is unchanged. This section is the operator's map for the upgraded
dashboard stack; the measured per-unit results live in `evidence/U01/`
… `evidence/U12/` and the capability summary in `docs/ReleaseNotes.md`.

**Where the stack runs.** The PERMANENT development directory is
`~/Developer/macro-pulse` (resident, outside iCloud — the U03 checkpoint
migration decision in `docs/decisions.md`; the original iCloud repo
`~/Desktop/y11/macro-pulse` is PRESERVED, not deleted). The verified
upgrade-track venv is `~/venvs/mp-dev` (editable install bound to this
clone; U03–U11 evidence). The older `.venv` commands in
`docs/Dashboard.md` predate that migration; the project `.venv` suffered
recurring iCloud dataless-eviction stalls (U01/U02 environment records —
an ENVIRONMENT fault, not an application fault). All commands below run
from the repo root with `PYTHONPATH=src` (the S01/E01 hidden-flag
convention).

### Final local stack launch

`.env.local` is git-IGNORED (`.gitignore`) and holds `DATABASE_URL`,
`NEON_DATABASE_URL` and `FRED_API_KEY` (variable NAMES only here — never
print or commit secret VALUES; the file is never staged). Test and smoke
runs explicitly unset `NEON_DATABASE_URL` and `FRED_API_KEY` so the local
docker Postgres backs the service and no live FRED or paid LLM call is
made (the recorded test env of every unit, U01–U11).

```bash
# 0) local backing database: docker Postgres 16 (container macro-pulse-db-1)
docker compose up -d db

# terminal 1 — the query service (FastAPI) on :8000
PYTHONPATH=src ~/venvs/mp-dev/bin/python -m uvicorn macropulse.api.main:app --port 8000

# health check — the endpoint is /health (NOT /healthz)
curl http://127.0.0.1:8000/health
# expect: {"status":"ok","data_mode":"database"}

# terminal 2 — the Streamlit dashboard on :8130
PYTHONPATH=src MACROPULSE_API_URL=http://127.0.0.1:8000 \
  ~/venvs/mp-dev/bin/streamlit run app/dashboard.py --server.port 8130 --server.headless true
```

- The client default is already `http://127.0.0.1:8000`
  (`views/client.py` `DEFAULT_BASE_URL`); `MACROPULSE_API_URL` overrides
  it (`QueryServiceClient.from_env`). The explicit export above is the
  recorded convention.
- `macropulse.cloud_runtime.boot()` (imported by `app/dashboard.py`) is
  dev-safe: it identity-probes `GET /health` and REUSES an already
  listening standalone service; the in-process service thread is for
  single-process cloud hosts only (S19 decision).
- RESTART the :8130 Streamlit process after any dashboard/view-module
  change — Streamlit caches imported modules (U09/U10/U11 reuse notes).
  The uvicorn :8000 process needs no restart for view-layer changes.

Verification commands (the recorded gate forms, U03–U11):

```bash
# CLI smoke: assembles the app and answers GET /health
env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
  ~/venvs/mp-dev/bin/python -m macropulse.smoke
# → MacroPulse query service smoke test passed: {'status': 'ok', 'data_mode': 'database'}

# full suite (--ignore-glob excludes gitignored Finder duplicates
# 'tests/test_* 2.py' — 20 were present at U01, none remain in tests/ at
# U12; the flag is kept as the recorded convention)
env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
  ~/venvs/mp-dev/bin/python -m pytest --ignore-glob='tests/* 2.py' -q -p no:cacheprovider

# running-app browser smoke (the harness never starts services; it probes
# API /health and the dashboard URL first; npm install provides
# playwright-core, which drives the installed system Chrome — no download)
DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000 \
  EVID_DIR=evidence/U12/browser NODE_PATH=/tmp/node_modules node scripts/smoke_browser.js
```

Browser-smoke exit codes: `0` pass, `1` smoke failure, `2` environment
unreachable (start the services first). "Generate briefing" is asserted
visible and NEVER clicked in every session
(`briefingGenerationTriggered:false` in each `smoke-report.json`).

### First-visit journey

Tab bar order (`app/dashboard.py`): **Overview · Country view ·
Comparison view · Research lab · Provenance view · AI briefing**. The
healthy journey walks them in that order; Replay lives INSIDE the
Provenance tab, not as a separate tab.

1. **Overview** (entry point — Streamlit selects the first tab): four
   headline cards for one economy (real GDP growth, consumer price
   inflation, unemployment rate, short-term policy rate; USA default —
   `policy_rate` is USA-only in the catalog), latest OBSERVED value,
   previous change only across exactly one frequency step (percentage
   points for rates), ten-year trend small multiples, component-free
   text summary FIRST. The U10 **Latest releases** panel distinguishes
   the latest stored snapshot from confirmed public availability
   (unavailable on the dev DB — no confirmed release dates); the U11
   **Briefing preview** appears only as a read-only match of an EXISTING
   matching verified briefing; the collapsed U05 heatmap expander reuses
   already-fetched rows. No API key needed, no AI request.
2. **Country view**: latest-vintage observations with every provenance
   field; single-indicator line chart; survey-wave markers + missingness
   note; observed-span default window with the stable-key "Show full
   history" toggle (U03); the global Chart Display Mode selector applies
   (U04.1).
3. **Comparison view**: one indicator across selected countries in three
   chart views — Line / Common-period bar / Country-by-time heatmap
   (U05) — with presets and a stable multiselect; the U06 Raw/Indexed
   value mode is effective in the Line view; the matrix + coverage
   counts render under every view, byte-identical across views.
4. **Research lab** (U07/U08): auditable paired sample + markers-only
   scatter (exact calendar-key pairing; visible point count == pairs
   table rows == exported CSV rows), then the regression panel (OLS,
   Pearson r, R², labeled 95% Student-t slope interval, explicit
   degenerate-sample statuses) and editable window comparison.
   Descriptive association only — no causal claim, no fit on the U07
   scatter itself.
5. **Provenance view**: every stored vintage (RQ4), plus the U09
   **Revision explorer** (first stored vs latest stored; a single
   vintage is UNAVAILABLE, never zero) and the U10 **Historical replay**
   (UTC-day inclusive cutoff; selection by confirmed public release
   only; unverifiable rows excluded AND reported).
6. **AI briefing** (U11): inspect-only during smoke. Thematic evidence,
   conflicting signals and the methodology audit present ONLY
   real-evidence observations cited by validated claims, over the
   UNCHANGED S16 engine. On the dev DB the honest empty state shows
   ("No briefing generated yet … nothing here is cached or replayed").

**Paid boundary.** "Generate briefing" is PAID: one explicit click
triggers AT MOST ONE `POST /briefing` (never retried, never cache-
wrapped — U02 pins). It is NEVER clicked during smoke. Navigation and
the Overview preview issue ZERO paid calls; the deterministic template
generator is the no-key default (S16), recorded honestly as
`deterministic-template`.

### Non-destructive rollback rehearsal (U12)

Performed by MAIN only (subagents do NO Git operations). The rehearsal
proves the previous verified checkpoint still runs green in ISOLATION;
it never touches the main working tree or any data. U12's rehearsal
target is U11 `c2fb62844b48c121e81870e9a6b7ffe837b5b787`
(`evidence/U12/contract.md`, `evidence/U12/remote-tags.txt`).

```bash
# 1) snapshot the MAIN tree BEFORE (record both outputs verbatim)
git rev-parse HEAD
git status --short

# 2) disposable DETACHED worktree at the previous verified checkpoint
git worktree add --detach /tmp/mp-u12-rehearsal c2fb62844b48c121e81870e9a6b7ffe837b5b787

# 3) run the checkpoint's smoke suite FROM THE WORKTREE, importing ITS src/
cd /tmp/mp-u12-rehearsal
env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=/tmp/mp-u12-rehearsal/src \
  ~/venvs/mp-dev/bin/python -m macropulse.smoke
env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=/tmp/mp-u12-rehearsal/src \
  ~/venvs/mp-dev/bin/python -m pytest --ignore-glob='tests/* 2.py' -q -p no:cacheprovider

# 4) record the result under evidence/U12/ (main-owned), then CONFIRM the
#    main working tree is UNTOUCHED — both outputs must equal step 1
cd ~/Developer/macro-pulse
git rev-parse HEAD
git status --short

# 5) remove the disposable worktree
git worktree remove /tmp/mp-u12-rehearsal
```

`PYTHONPATH=<worktree>/src` is load-bearing: the venv's editable install
is bound to the main clone, so the worktree's own `src/` must lead the
import path (the pinned U12 contract form). Emphases: the MAIN TREE STAYS
UNTOUCHED (HEAD + `git status` identical before/after); NO destructive
migration runs; and REVERTING CODE DOES NOT RESTORE EXTERNAL DATA —
dev-DB rows, Neon content and provider-side state live outside git, and
the refresh layer's stores are append-only audit (S17). A code rollback
undoes code, not ingested observations.

**Recorded U12 result (measured).** The rehearsal is DONE:
`evidence/U12/rollback-rehearsal.txt` (measured 2026-12-16T02:53:13Z) —
a disposable DETACHED worktree `/tmp/u12-rollback-rehearsal` at U11
`c2fb62844b48c121e81870e9a6b7ffe837b5b787`, its smoke suite run with
`PYTHONPATH=/tmp/u12-rollback-rehearsal/src` →
`{'status': 'ok', 'data_mode': 'database'}`, SMOKE_EXIT=0; main-tree
HEAD/branch confirmed unchanged and src+app 0-diff vs U11; worktree
removed (`git worktree remove` exit 0). Verdict: PASS — non-destructive;
no rollback was performed on the main tree.

### Checkpoint / tag verification

Every unit ends at an annotated tag `macropulse/r20261215a/U0N`
(U01…U12, including U04.1), message "U0N verified smoke checkpoint",
pushed to `origin`. The remote branch and the PEELED tag must resolve to
the SAME tested commit:

```bash
git ls-remote origin refs/heads/innovationlab-upgrade
git ls-remote origin 'refs/tags/macropulse/r20261215a/U11^{}'   # peeled → commit SHA
```

U01–U11 were measured UNMOVED at U12 start
(`evidence/U12/remote-tags.txt`, measured 2026-12-16T02:49:19Z); the U12
tag is created only after the U12 gates pass. A commit cannot contain
its own hash: the measured U12 commit SHA and the branch == peeled-tag
equality are recorded OUTSIDE the commit in
`evidence/U12/post-push-receipt.txt` (the U07–U11 receipt pattern).
Never move an existing tag; no force-push.

### Boundaries (upgrade track)

- No merge to `main`; no production deploy; stop after U12.
- No force-push, no auto-revert; never move existing tags.
- Rollback ONLY via a separately authorized `git revert <sha>` on a
  recovery branch (below).
- The original iCloud repository `~/Desktop/y11/macro-pulse` is
  PRESERVED (not deleted) — the U03 migration decision.
- No paid AI requests during smoke; "Generate briefing" never clicked.
- Never print/commit secrets; `.env.local` stays git-ignored (names only
  in any output).
- Local results are recorded PENDING REMOTE VERIFICATION until the
  remote branch + peeled tag are confirmed against the tested commit.

### Recovery path (authorized rollback)

1. The operator requests a rollback naming the unit commit SHA(s) and
   the reason. A teammate/subagent request is NOT authorization —
   approval must be separate and explicit (the user / permission
   system), per the pinned U12 contract.
2. Cut a recovery branch from the current verified remote checkpoint;
   never rewrite `innovationlab-upgrade` history.
3. `git revert <sha>` in REVERSE order (newest unit first), one revert
   per unit commit; resolve conflicts without weakening any test or
   assertion.
4. Re-run the full suite + smoke module + browser smoke on the recovery
   branch and record the results.
5. Push the recovery branch for review (normal push, no force). Merge
   and deploy decisions stay with the user. Existing tags are never
   moved; reverts create NEW commits.

(Grounded in the U11 post-push receipt ROLLBACK section,
`evidence/U11/post-push-receipt.txt`, and `evidence/U12/contract.md`.)

## Phase 2 (U13–U16): source audit and data expansion — operator notes

(Appended by U13, 2026-12-16. The S17 and U01–U12 content above is unchanged.
The "stop after U12" boundary line above is HISTORICAL: the user's Extended
Autonomous Execution Directive — U13 through U16, received 2026-12-16 during
U13 — supersedes it. Continue sequentially U13 → U14 → U15 → U16,
auto-proceeding only after each unit's full acceptance + verified remote
checkpoint, and STOP after U16. U17–U20 remain identified, not started; they
require a later user decision.)

### Phase-2 boundaries (standing directive)

- No merge to `main`; no production deploy; no production (Neon) writes.
- U13 is READ-ONLY (no DB writes). From U14, imports of verified public
  economic observations into the ISOLATED LOCAL development database are
  authorized, with safeguards: verify the target is local, create a
  recovery snapshot first, preserve existing observations and historical
  vintages, verify import idempotency, maintain complete provenance.
- Never delete existing observations; no destructive migrations; no paid
  services/subscriptions; no paid AI briefing generation; no credential or
  auth-configuration changes; never fabricate unavailable historical data.
- Only the main agent performs Git operations and database imports;
  U14/U15/U16 may use up to two subagents with non-overlapping file
  ownership; never run different units concurrently.
- Existing tags are never moved; no force-push; rollback only via a
  separately authorized `git revert <unit's OWN commit SHA>` on a recovery
  branch (the U12 recovery path above applies unchanged).
- The original iCloud repository `~/Desktop/y11/macro-pulse` stays
  PRESERVED. `.env.local` stays git-ignored; no credential values in any
  output, log, URL, trace or screenshot.

### U13 audit deliverable and reproduction

The U13 deliverable is `docs/SourceCoverageAudit.md` (dependency readiness
matrix with GO/BLOCKED/UNKNOWN + next action per dependency; per-source
coverage matrix; the three plan denominators; license questions; safe setup
steps; price-puzzle erratum; cold/warm baselines). Evidence: `evidence/U13/`.
U13 changed NO src/ or app/ code and made NO DB writes; the panel store is
unchanged (fingerprint below).

Reproduce the read-only audit (venv `~/venvs/mp-dev`, local docker DB):

```bash
# 1. Provider probes (FRED key self-loaded from git-ignored .env.local via
#    the existing scripts/audit_sources.py loader; sent ONLY to
#    api.stlouisfed.org; WB/BIS keyless; output sanitized - booleans,
#    HTTP statuses, counts, categories, public metadata; never keys).
env -u NEON_DATABASE_URL PYTHONPATH=src \
  ~/venvs/mp-dev/bin/python scripts/u13_source_probe.py

# 2. Existing S05 live source audit (per-source readiness, 18/18 OK).
env -u NEON_DATABASE_URL PYTHONPATH=src \
  ~/venvs/mp-dev/bin/python scripts/audit_sources.py

# 3. Coverage measurements + denominators + fingerprint (READ-ONLY SQL).
docker exec -i macro-pulse-db-1 psql -U macropulse -d macropulse \
  -v ON_ERROR_STOP=1 < evidence/U13/coverage-measurements.sql

# 4. Cold/warm timing baselines (3 cold + 3 warm, content-available waits;
#    U20 re-runs the SAME protocol under the same conditions).
DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000 \
  NODE_PATH=/tmp/node_modules EVID_DIR=evidence/U13/timing \
  UVICORN_LOG=logs/u04-uvicorn.log node scripts/u13_timing.js
```

Data recovery anchor (no-write verification; re-verified before/after all
U13 activity and at the checkpoint): `normalized_observations` rows=8126,
valid=4506, wb_missing_value nulls=3620, value_sum=92653.923200,
md5(string_agg(id||':'||coalesce(value,'NULL'),',' ORDER BY id)) =
`3dfa76d23b54c559f3c30236b47c7472` (section F of the SQL above). Code
recovery point: U12 tag `macropulse/r20261215a/U12` → `4ddeab4b…`.

### Which config source the project actually reads (plan setup step 4)

- Query service / dashboard: `db/base.py::database_url()` resolves
  `NEON_DATABASE_URL` → `DATABASE_URL` → the committed local docker default
  (dev-only credential, public in the repo). There is NO automatic
  `.env.local` loading in `src/` or `app/`; `cloud_runtime.py` bridges
  secrets only in the cloud path. Locally, processes read `os.environ` at
  boot/call time — export the variables in the launching shell, or use the
  scripts' self-loader.
- FRED connector: `FRED_API_KEY` from `os.environ` at construction.
  Briefing: `LLM_*` read at CALL time via `LLMSettings.from_env()`.
- Scripts (`audit_sources.py`, `u13_source_probe.py`): self-load
  `.env.local` with setdefault semantics (explicit env wins).
- The running API was verified BEHAVIORALLY to read the local docker DB
  (X-Total-Count 8126 == DB count; shared pin USA gdp 2025 =
  2.16138195623856 identical via SQL and API; pg_stat_activity shows the
  Docker gateway). Process env VALUES are never materialized (`ps eww` is
  denied on macOS; command lines only).

### Credential hygiene (USER actions — the agent never rotates keys)

The existing valid credentials are in use; U13 required NO replacement and
changed NO authentication configuration. Rotating the screenshot-exposed
old values is optional user-side hygiene, performed by the USER in the
provider consoles (FRED key page; Neon; the LLM provider), then editing
`.env.local` in an editor (never in chat), verifying
`git check-ignore .env.local` still ignores it, and confirming which config
source the running processes read (above). Report boolean presence only.
Never send a key to a new host or to the browser; never print key values.

### Downstream activation gates (measured by U13)

- U14 (Revision History and Replay): GO for ALFRED vintage-delta work —
  GDPC1 has 421 vintages (1991-12-04 → 2026-11-25) and a measured 2024
  revision between the 2025-12-23 and 2026-11-25 snapshots. Confirmed-
  release replay stays GATED: FRED first-release timestamps are not
  available on the plain endpoint (`missing_release_evidence`); the U10
  proxy/UNVERIFIABLE semantics must be preserved — never invent release
  dates.
- U15 (GDP Levels and International Rates): GO — WB NY.GDP.MKTP.KN is
  keyless and complete for USA (66/66, 1960–2025; constant LCU, so levels
  are NOT comparable across countries — carry the caveat); BIS WS_CBPOL
  is reachable keyless (49 economies × {D,M}; US monthly sample verified)
  but NO BIS connector exists yet — U15 builds it. The BIS US policy rate
  is the Fed target mid-point (COMPILATION attribute), NOT the FEDFUNDS
  effective rate — never interchangeable.
- U19 (live AI briefing test): UNKNOWN — no LLM request was issued in U13;
  the one authorized live test stays U19's scope.
- A BLOCKED live dependency prevents downstream activation; a completed
  audit may document a blocked service (common contract).

## Refactor R08 (2026-12-17 UTC): test execution and browser-smoke semantics

(Appended by R08, RUN `refactor-20261217`, branch
`codex/macropulse-refactor-20261217`. All content above is unchanged. R08
changed NO `src/` code and NO schema; measured results and the full
equivalence matrix live in `evidence/R08/timings.md`.)

### Test database reuse (T1)

`tests/conftest.py` now shares ONE guarded disposable database per pytest
worker for purely transactional tests: each test joins it through the R01
guard's `isolated_session` (outer transaction + SQLAlchemy savepoints).
`session.commit()` inside a test releases a savepoint — nothing ever commits
to the database, and teardown always rolls back. Operator consequences:

- The skip/fail-closed contract is UNCHANGED: all three guard vars absent →
  DB tests skip; partial/invalid config or an identity mismatch RAISES.
- Modules needing real commits, DDL/migrations, extra engines on the bind or
  transaction-control statements keep a fresh database per test
  (`DEDICATED_DB_MODULES`: `test_r03_paid_boundary`, `test_r04_snapshot`,
  `test_api_service` — the real API opens a REPEATABLE READ snapshot via raw
  `SET TRANSACTION`, which cannot run inside an already-open transaction).
  `real_session` exposes that dedicated path explicitly for new tests.
- PostgreSQL sequences are NONtransactional: ids advance across rolled-back
  tests. Never assert absolute id values; assert distinctness/relationships.
- Isolation regressions live in `tests/test_r08_isolation.py` (row-leakage,
  savepoint recovery, cross-connection visibility, connection-count bound,
  deliberate-failure recovery).

### Import-boundary checks (T2)

Component-import restrictions for `macropulse.views.{charts,summary,labels,
regression}` are centralized in `tests/test_import_boundaries.py` using AST
`Import`/`ImportFrom` analysis (aliases, from-imports, nested imports caught;
comments/strings ignored). Charts bans streamlit only (plotly is legitimate);
summary/labels/regression ban both. The `FIT_STATUSES`/`CI_LEVEL` contract
pins stay in `tests/test_regression_views.py`.

### Browser smoke readiness (T3) — ATTEMPTED, then REJECTED (no gain)

A sleep→bounded-readiness conversion of `scripts/smoke_browser.js` was
implemented and correctness-validated (a private stale-DOM/delayed-render
probe passed 7/7; real stale-chart races were fixed), but matched BEFORE/AFTER
trials on the same services/data showed a large, repeatable WALL-CLOCK
REGRESSION (≈293s → ≈672s summed, +130%) that nine repairs did not remove.
Root cause: the Streamlit `stStatusWidget` intermittently lingers on "Running"
≈30s after content is ready; the R07 fixed sleeps implicitly settled each rerun
before the next interaction, and removing them exposes the linger across many
selector/data-anchor call sites. Per the R08 acceptance rule "if no gain, reject
risky optimization and document result", the conversion was REJECTED and
`scripts/smoke_browser.js` restored VERBATIM to the verified R07 state (111
fixed sleeps; `git diff PREV HEAD -- scripts/smoke_browser.js` is EMPTY).

Operator consequences: the browser harness is UNCHANGED from R07 — the 111
static sleeps remain as documented debt. `MACROPULSE_SMOKE_NO_CAPTURE=1` still
forbids screenshots/video/trace; "Generate briefing" is still never clicked
(zero paid calls); the daily `MACROPULSE_SMOKE_ONLY` set runs ONE cold load
(cold-2/cold-3 cold-stability trials are comprehensive-tier). The full matched
evidence, the attempt history (repairs #4–#9) and a handoff for a future safe
T3 (needs a reliable rerun-settled signal independent of the lingering status
widget) live in `evidence/R08/timings.md` §4.
