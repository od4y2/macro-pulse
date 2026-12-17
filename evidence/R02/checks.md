# R02 · Data Integrity and Pagination — gate checks

RUN refactor-20261217 · BRANCH codex/macropulse-refactor-20261217 ·
PREV(R02) b5917c924d25926ffff517636b37da73d9936065 (verified R01 tag peeled).

## Lint / format gate (owned-files scope, documented exclusions)

R02 allowed/changed source files (4):
`src/macropulse/views/client.py` (Agent A), `src/macropulse/api/routes.py` (main),
`src/macropulse/views/fetch.py` (main), `tests/test_r02_pagination.py` (Agent B).
(`docs/QueryService.md` is markdown, not ruff-linted.)

- `ruff check <4 files>` → **All checks passed!**
- `ruff format --check <4 files>` → **4 files already formatted**

Repo-wide baseline at BASE (PRE-EXISTING, all OUTSIDE R02 allowed paths — NOT
introduced or touched by R02; gate scope = owned/changed files clean, matching
the accepted U-series + R01 evidence convention; exclusions documented, never
silent, unrelated files never "fixed"):

- `ruff check .` → 18 pre-existing findings (alembic/env.py I001;
  alembic/versions/bcc78be651f0 UP035/I001/UP007×3; evidence/S11,S12,S14,S20 demo
  scripts; scripts/validate_structure.py I001/F401×2; tests/test_case_study.py
  RUF100×2).
- `ruff format --check .` → 55 pre-existing unformatted files (historical drift).

R02 adds ZERO new lint/format findings. client.py catches specific exceptions
(json.JSONDecodeError / TypeError / ValueError) for malformed-body/count parsing
— no BLE001 blind excepts.

## CLI smoke (read-only)

`python -m macropulse.smoke` (private run_cli_smoke.py; cloud + guard vars cleared
→ default dev URL; PYTHONPATH pinned; import identity verified worktree/src):
`MacroPulse query service smoke test passed: {'status': 'ok', 'data_mode':
'database'}` (exit 0). Health is SELECT 1 only — ZERO writes, no startup DDL, no
production/Neon contact.

## Browser smoke services (R02-specific: worktree-based, NOT the original staging)

The pre-existing staging services (:8001 API pid 88335 / :8131 dash pid 11260)
run with cwd=ORIGINAL repo (~/Developer/macro-pulse) and PYTHONPATH=src relative
to it, so they serve the ORIGINAL src — INVALID for R02's changed journey
(client.py/routes.py/fetch.py changed in the worktree). R02 therefore starts NEW
owned worktree-based services (private start_r02_services.py):
- API :8002 (pid 57616), dash :8132 (pid 57617), cwd=WORKTREE,
  PYTHONPATH=WORKTREE/src; import identity verified BEFORE start
  (`macropulse.views.client.__file__` under worktree; `_get_all` has
  `identity_keys`; `list_metrics` source contains `versions.any`).
- Data source: the SAME benign local staging cluster 127.0.0.1:5435/staging
  (read-only; the public local dev credential pair already in
  scripts/u16_2_staging_union.py). No Neon, no paid generation, no writes.
- API /health → {"status":"ok","data_mode":"database"}; dash /_stcore/health 200.
- Fresh ports 8002/8132 verified free before bind (no collision with
  :8000/:8001/:8130/:8131). Pre-existing services left running, untouched.

## Browser smoke result

`scripts/smoke_browser.js`, NO_CAPTURE=1, ONLY=cold-1,warm-switch,u03-coverage,
u05-comparison,u12-integration,u167-releases-timeline against the NEW worktree
services (dash :8132 / api :8002). **SMOKE RESULT: PASS, exit 0**, wall 319.42s.
`sessions_reported: 6 == requested: 6`, report `passed: true`; all six executed
with full step lists (55 steps), **0 console / 0 page / 0 failed requests**,
`stExceptionWidgets=0`, `briefingGenerationTriggered=false` (u12 briefingRequests=0,
u12/u167 totalApiRequests=0) → **zero paid AI**. **Zero captures** (find for
png/webm/zip/jpeg → empty; report `shots` are nominal repo-relative paths, the
NO_CAPTURE flag skips the write). Desktop 1440×900 + mobile 390×844 (scrollWidth==
innerWidth==390, no overflow). Changed journey + U16.7 preservation verified on
real staging data via the NEW client (u12 shared GDP matchesApi=true; u167
653/638/15, −19.020 exact history==chart==CSV, no look-ahead, archive-only proxy).
Detail: browser-summary.md + smoke-report.json + sanitized run log.

## Secret scan (staged diff)

_(appended after staging; private secret_scan.py parses the real cluster
passwords from db.env (0600, never printed) and counts occurrences in
`git diff --cached`; the BINDING gate is REAL_SECRET_HARD_FAIL=0.)_

## Deployment safety (non-deploying branch/tag)

- No `.github/workflows` or CI config in repo; no active git hooks.
- Streamlit cloud test app bound to `innovationlab-upgrade` (project pack);
  `codex/macropulse-refactor-20261217` branch + `macropulse/refactor-20261217/*`
  tags are NOT a configured deploy source. Remote `deploy` branch never pushed.
- Never push to `main`/`innovationlab-upgrade`; no auto-merge, no deploy.
- The NEW smoke services bind 127.0.0.1 only (loopback), read-only staging data.

## Data-integrity / authorization

- Only COMPLETE VERIFIED lists reach the cache/export (client raises on any
  incomplete read; st.cache_data stores no exceptions). Missing values never
  zero-filled; filtered source identities + nulls survive every page (B economic
  test, deep equality). Synthetic fixtures labeled evidence_label="synthetic",
  isolated via MockTransport, never written to any governed store.
- /metrics count now equals served (versioned) rows; S13 skip-version-less
  semantics + MetricOut shape preserved.
- No production data modification, no existing Neon modification, no deleting
  pre-existing databases, no modifying user-owned clusters, no credential
  changes, no secret exposure, no paid AI generation, no live provider imports,
  no production config changes, no original iCloud repo modification, no
  automatic DB restore, no destructive ops against unverified targets.
- Disposable cluster (127.0.0.1:5439) only for DB-touching tests; pre-existing
  :5432 dev / :5433/:5434 restore / :5435 staging clusters + Neon UNTOUCHED
  (staging read-only for smoke). Post-suite ownership = anchor only (zero leaks).
- No schema migration in R02; migration head unchanged. X-Dataset-Revision route
  emission + per-request snapshot pinning DEFERRED to R04 (documented limitation).
