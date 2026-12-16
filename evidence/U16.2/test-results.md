# U16.2 test results — gate receipt (final tree)

RUN r20261215a · BRANCH innovationlab-upgrade · PREV 9f9482a3ecc3758478b49225e9d66be560d1833e (U16)
Interpreter: project venv ~/venvs/mp-dev (py 3.13.14, fastapi 0.168.1, pytest 9.2.0, ruff 0.17.7). All gates run on the final working tree that becomes the U16.2 commit. U16.2 produced ZERO screenshots/video/traces (repo-wide capture count 2053 unchanged before/after both browser runs; evidence/U16.2 has 0 capture files). U16.1 cloud/*.png (17) are accepted prior audit evidence predating the no-capture directive, cited by audit-report.md, and preserved.

## Focused unit tests — PASS (19 NEW, included in full suite)
- tests/test_u16_2_union_reconcile.py: 10 passed (worker B; disposable loopback fixture DBs u162_fix_<pid>_{src_a,src_b,target} on :5432). Invariants: duplicate/surrogate remap, conflict quarantine (differing non-None never inserted), missing-release verbatim, NULL missingness distinct, non-UTC offsets, fail_after=2 full rollback + clean rerun, zero-loss union (5 not 6), vintage chains, sequence/orphan checks. Re-run green after main's chunked-multi-row transport fix (worker A public API unchanged).
- tests/test_u16_2_db_sentinel.py: 9 passed (worker D; sanitization, host-tail-only ≤12, no URLs/passwords/full hosts, optional-field degradation on SQLAlchemyError via rollback, alias/branch env defaults).

## Full pytest suite — PASS (final tree)
- 2335 passed, 1 warning (pre-existing third-party StarletteDeprecationWarning), 153.66s, exit 0.
- 2316 (U16 baseline) + 19 (U16.2) = 2335. Re-run on the FINAL tree with the project venv after worker E added evidence/U16.2/make_staging_pins.py. That script is NOT collected by pytest (does not match test_*.py) and is imported nowhere in src/tests/app (verified by grep), so it is not executable input to the suite; the only other post-suite-start change was a cosmetic lint fix to scripts/u16_1_parity_audit.py (RUF100 unused-noqa removal + ruff format line-wrapping, zero logic change, no test imports it). Suite valid for the committed tree.
- Note: an initial re-run with the wrong interpreter (anaconda base py3.14, no fastapi) errored at collection; corrected by using the project venv that both live services use.

## Lint / format — PASS
- Scoped ruff check: All checks passed (13 owned/changed files). Scoped ruff format --check: 13 files already formatted.
- Fixed during acceptance: scripts/u16_1_parity_audit.py RUF100 (unused `# noqa: E731`, E731 not enabled) removed via --fix; long lines wrapped via ruff format. Behavior-preserving (ast.parse OK; recheck re-run green). evidence/U16.2/make_staging_pins.py ruff check clean.
- Repo-wide ruff still fails on pre-existing alembic legacy; scope = owned files per pack.
- scripts/smoke_browser.js: `node --check` syntax OK.

## CLI smoke — PASS (both stacks, venv)
- Local: `python -m macropulse.smoke` → {'status':'ok','data_mode':'database'}, exit 0 (:8000).
- Staging: DATABASE_URL=postgresql+psycopg://macropulse:macropulse@127.0.0.1:5435/staging → ok/database, exit 0 (:8001).

## Data integrity / originals untouched — PASS (re-confirmed on final tree)
- scripts/u16_2_recheck.py re-run read-only: local PostgreSQL 16.15 + Neon production PostgreSQL 18.7 read-only sessions confirmed; drift_free=True; neon_only=294 local_only=7645 conflicts=0. This re-confirms both originals match the U16.1 anchors (alembic/total_n/preserved_md5/tables) AFTER all activity and worker E's SELECT-only runs.
- originals-untouched.json all_untouched true: local :5432 normalized 15771, preserved md5 f1690d1101d2ca5321f290d0af022137, alembic b7e3f1a9c2d4; Neon production br-green-leaf-b5prdn7n normalized 8420, md5 e0598b21333af5062a36ecbf6aaf8af6, alembic c9af6b543047. Production NEVER written.
- parity-recheck.json/md refreshed (drift_free True): 7645 local-only / 294 Neon-only / 0 shared conflicts / exactly 2 additive migrations behind local head — matches U16.1, no drift.
- backup-restore.md + restore-verify.json: backups integrity-proved, restored to disposable pg16 (:5434) / pg18 (:5433), keys_equal, cross_store_ref_mismatch=0.

## Local staging union + drills — PASS
- staging-union.json: union 16065 = 8126 shared (0 conflicts) + 7645 local-only + 294 Neon-only; USA Sep-2026 policy 3.75 preserved; verify_union 6/6; payload sha256 c2d0ca1cca93fce14c9e86642115acc6f51d740fc2199c45f4695ea372b4cd9e.
- mechanics-union.json (disposable :5436 rehearsal, container removed): all_passed true, IDENTICAL payload sha256 — proves chunked transport equivalence before the real child run.

## Neon child integration — PASS
- neon-child-verify.json: child snapshot == parent anchors (8420 / e0598b21… / c9af6b543047); role neondb_owner, db neondb, host tail -2.aws.neon.tech.
- neon-child-union.json all_passed true: conflicts 0; guards shared 8126 / cross-store ref mismatch 0 / none-vs-value 0; drill fail_after=100 rolled back 8420→8420 manifest-absent; apply inserted 7645 skipped 0 sha c2d0ca1c… (byte-identical to local staging); rerun NEW key inserted 0 skipped 7645; verify_union all 6 true BOTH directions; total 16065; aux raw +10060 / batches +42 / calendar +15, containment local⊆child & Neon⊆child all true, aux rerun all 0; sequences is_called true; GDPC1 chains 638 local==child, Neon⊆child; DDL 5/5 == local head b7e3f1a9c2d4 after exactly 2 additive migrations; USA Sep-2026 (2026-09-01, vintage 2026-10-01, 3.75) preserved.
- Honest transport incident recorded (neon-child-integration.md): per-row ~150ms RTT misdiagnosed as desync, client killed exit 143, atomic rollback verified; chunked fix + B 10 tests green + identical-sha mechanics rehearsal.
- Disclosed not-unioned: briefing_runs/briefing_claims/refresh_runs/data_quality_flags (observation-id remap design needed; Neon briefing base retained verbatim; AI generation disabled in smoke).

## Live cases (independent recompute, never fixtures) — PASS
- live-case-actuals.json all 7 true, all_passed true (scripts/u16_2_live_actuals.py vs staging API :8001, Decimal-string exact / rel_tol 1e-9): GDPC1 revision two values; USA/CHN base-100 66 common years base 1960; CHN+BRA policy series + definitions; USA Sep-2026 3.75; 2025 full-year mean 4.2125 n=12; missingness counts; CHN regression slope 157.982… r2 0.752….
- live-case-definitions-browser.json all_passed true: full comparability/limitations text from rendered Country-view methodology expander (API /indicators serves name/unit only, S03-pinned).

## Test-site pre-switch identity probe — PASS (value-level; branch identity not exposed)
- test-site-pre-switch.md: iframe-aware (~/+/), no captures. Site renders USA policy 3.75 @ 2026-09-01 = Neon-only S20 value ⇒ value-level consistent with Neon production (upgrades U16.1 NOT VERIFIED). Database sentinel absent (deployed code predates U16.2). Owner-only DATABASE_URL switch PAUSED (owner-handoff.md; precedence cloud_runtime.py:36; fresh process required; sentinel alias defaults local-dev unless MACROPULSE_DB_ALIAS set).

## Browser smoke (no captures) — PASS
- Dataset-aware harness (worker E): scripts/smoke_browser.js centralizes every dataset-specific expected value in PINS (DEFAULT_PINS = frozen-local constants; loadPins deep-merges MACROPULSE_SMOKE_PINS). Unset → identical logic/constants. Pin routing replaces hard-coded expected VALUES only; every assertion keeps strict `!==` + throw — NO tolerance loosening, NO removed/skipped assertions (diff reviewed). MACROPULSE_SMOKE_SENTINEL=1 gates an additive db-sentinel session (default OFF).
- Independent pins: evidence/U16.2/make_staging_pins.py (ruff clean, SELECT-only, no secrets printed) paginates staging API :8001 /observations + /countries to exhaustion (limit≤500 + X-Total-Count) and cross-checks read-only SQL on :5435/staging → evidence/U16.2/staging-pins.json. Sentinel pin {alias staging-local, normalizedObservations 16065, alembicHead b7e3f1a9c2d4}; survey.gridPeriods 66; registered 10; policy latest 2026-09-01 / 3.75; cpi multi-vintage deltas are last-ULP (~1e-14) genuine revisions, pins reflect data, assertions unchanged.
- STAGING run (:8131→:8001, MACROPULSE_SMOKE_PINS=staging-pins.json, SENTINEL=1, NO_CAPTURE=1): browser-staging/smoke-report.json generatedAt 2026-12-16T20:00:59Z, passed=True, 20 sessions / 181 steps, sentinelPanel=True, all 14 unit flow flags True (u03…u16 incl. u14Gdpc1Flow/u15GdpRatesFlow/u16DashboardUxFlow). db-sentinel session asserts alias/count/head + sanitization (no URL/password leak, host_tail≤12) and collapses again. asset-block session intentionally blocks Plotly: sessionPassed requires the native summary fallback + no stException (expected console/failed-request noise recorded as observation, not failure). All other sessions: zero pageErrors/consoleErrors/failedRequests.
- LOCAL default regression (:8130→:8000, no pins/sentinel, NO_CAPTURE=1): browser-local-regression/smoke-report.json generatedAt 2026-12-16T20:17:27Z, passed=True, 19 sessions / 178 steps; session names + step counts IDENTICAL to evidence/U16/browser/smoke-report.json (proves default pins == frozen constants, no behavioral drift).
- Captures: repo-wide 2053 before → 2053 after both runs; zero new png/trace/video; evidence/U16.2 has 0 capture files.
- Failed first staging attempt preserved: browser-staging/run-2026-12-16T18-30-38-761Z.log (old harness crash at runU04Session:660 on local-data pin mismatch). Superseded by E's dataset-aware fix, never by weakened assertions. (The old failed smoke-report.json at that path was overwritten by E's passing run; the run log preserves the failed attempt.)
- Worker D no-capture local run (worker-d-nocapture/smoke-report.json): passed True, 19 sessions, all flow flags True, zero PNG files written — no-capture mechanism confirmed.

## Secret scan + Git evidence hygiene — PASS
- Scan over exact staged content (git show :path, 48 text files; 17 PNGs skipped): no real credential-bearing Neon URIs, no real ep-*.aws.neon.tech endpoint hosts, no napi_/sk-/gsk_/AIza/xox/ghp_ key shapes, no generic password assignments beyond known local-dev macropulse:macropulse. The ONLY non-loopback user:pass@ URI is the SYNTHETIC sanitization fixture in tests/test_u16_2_db_sentinel.py (fake host ep-super-long-branch-host-123456…, placeholder password SUPERSECRET-pw, user admin) — it exists precisely to assert the sentinel redacts it (lines 212–218 assert SUPERSECRET-pw / admin / full host / "postgresql" / "://" all ABSENT from the dump, host_tail only). Accepted synthetic test data, not a real secret; db_sentinel.py itself contains no host/credential.
- Raw logs EXCLUDED from commit (pack: no raw logs in Git), preserved untracked: browser-staging/run-2026-12-16T18-30-38-761Z.log, browser-staging/run-2026-12-16T19-45-31-040Z.log, browser-local-regression/run-2026-12-16T20-02-18-171Z.log, worker-d-nocapture/console.log, worker-d-nocapture/run-2026-12-16T17-38-01-405Z.log (5 total). None cited as required evidence by md/json; sanitized smoke-report.json files are the committed evidence.
- Private-path sanitization: worker-d-nocapture/smoke-report.json had 217 NOMINAL shot paths under an absolute EVID_DIR (user-home repo path); stripped to repo-relative. No PNGs ever written; passed=True, all 19 sessions and every assertion unchanged (verified structurally). E's new reports/pins/script use relative paths. Draft doc/evidence references to the project venv and the absolute EVID_DIR were normalized to ~/venvs/mp-dev / generic descriptions before commit (matching the prior-unit ~ convention), so the final staged scan has ZERO user-specific absolute home paths. No DB dumps / .sql / .csv / .parquet / licensed data staged.

## Execution / cost
- Genuine parallel: main orchestrator + workers A (module), B (invariant tests), D (sentinel + dashboard + no-capture local run), E (dataset-aware harness + staging/local smoke). Main alone handled all data writes, Neon child procedure, live-case recompute, gates, Git. Bounded main+2 (max 3) per batch directive.
- Paid services: zero. AI generation disabled in smoke. Neon free allowance only (one owner-authorized child branch). Credits: 未测量 (no measurable paid usage).
- Retries: one honest transport incident (kill + atomic-rollback verify + chunked fix + identical-sha rehearsal); one failed staging harness attempt preserved + dataset-aware fix; one wrong-interpreter pytest collection error corrected to the project venv. No duplicate imports, no duplicate tags/commits.

## Checkpoint
- UNIT=U16.2 TITLE="Isolated Data Integration"; annotated tag macropulse/r20261215a/U16.2; PREV/rollback 9f9482a3ecc3758478b49225e9d66be560d1833e (U16).
- Guarded two-block procedure (GIT.md): explicit-path staging + secret scan + diff --cached --check; write-tree == HEAD^{tree}; HEAD^ == PREV; committed-state smoke (CLI + changed browser journey on the exact commit) before push; push branch + annotated tag; verify remote tip == SHA, remote tag object == local annotated object, peeled == SHA; external receipt ~/.local/state/macropulse/r20261215a/U16.2/receipt.txt (post-push, outside the tested commit). Remote verification recorded in the receipt.
