# R04 browser smoke — 7 mandated scenarios (NO_CAPTURE)

Runner: run_smoke.py r04_browser.log
cold-1,warm-switch,u09-revision,u10-replay,u14-gdpc1,u12-integration,u167-releases-timeline
8132 8002 R04 · MACROPULSE_SMOKE_NO_CAPTURE=1 · pins evidence/U16.2/staging-pins.json ·
harness scripts/smoke_browser.js UNCHANGED (no harness edits — R08's job).

## Result

- **exit 0, 373.4s wall** (start 12:24:01.534Z → report generatedAt 12:30:14.262Z).
- **sessions_reported 7 == requested 7** — every scenario actually executed
  (empty selection ≠ success; verified per-session step lists).
- Top-level **passed: true**; coldLoads 1; warmCountrySwitch true;
  u09RevisionFlow / u10ReplayFlow / u12IntegrationFlow / u14Gdpc1Flow true;
  sentinelPanel false (default OFF; not requested);
  **briefingGenerationTriggered false** (inspect-only; ZERO paid).
- Per session: **0 consoleErrors, 0 pageErrors, 0 failedRequests** (all 7).
- Desktop + mobile viewports exercised by the harness sessions.
- No screenshots/videos/traces (NO_CAPTURE).

| Session | Steps executed | Errors |
|---|---|---|
| cold-1 | 8 | 0/0/0 |
| warm-switch | 8 | 0/0/0 |
| u09-revision | 8 | 0/0/0 |
| u10-replay | 9 | 0/0/0 |
| u12-integration | 11 | 0/0/0 |
| u14-gdpc1 | 7 | 0/0/0 |
| u167-releases-timeline | 11 | 0/0/0 |

Flow flags for non-requested scenarios are false by design (only the 7
mandated ran). Cache-neutrality deltas count only /observations URLs;
/dataset-revision is a separate URL (not counted) — neutrality preserved.

## Services + data source (R04-specific, disclosed)

- Worktree services restarted for R04 (no --reload): API :8002 pid 57110,
  dash :8132 pid 57111; only the OWN R03 pids (12130/12131) were terminated
  after cmdline+cwd identity verification. Pre-existing :8000/:8001/:8130/:8131
  (original repo) untouched.
- The R04 service reads dataset_generation on every list request, but staging
  (:5435, head b7e3f1a9c2d4) must NEVER be migrated. Resolution: a DISPOSABLE
  migrated clone mp_refactor_20261217_r04smoke on the guarded :5439 cluster
  (r04_clone_staging.py): alembic upgrade head (c3d4e5f6a7b8) + FK-ordered
  read-only copy of 13 staging tables / **56831 rows**, per-table counts
  verified equal, sequences reset; clone namespace
  mp_refactor_20261217_r04smoke.480520, generation 49809 at smoke time.
  Staging never written, never migrated. Clone dropped after the smokes
  (positively-identified run-created resource; leak scan re-verified).
- Service env: DATABASE_URL=clone only; NEON/DATABASE/FRED/LLM_*/
  MACROPULSE_PAID_*/MACROPULSE_REFACTOR* stripped → paid generation DISABLED.
- R04 import identity verified under the exact service env BEFORE start
  (snapshot headers, routes guard, client conflict/revision/diagnostics,
  fetch revision, vintage selector, dashboard DATASET_REVISION/_clear_read_cache/
  no make_engine or db.base imports, "Load service diagnostic").

Raw report: evidence/R04/smoke-report.json · harness log:
evidence/R04/run-2026-12-17T12-24-01-534Z.log · private wrapper log:
PRIV/r04_browser.log · service logs: PRIV/r04_api_8002.log, PRIV/r04_dash_8132.log.