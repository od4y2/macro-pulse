# R02 · Data Integrity and Pagination — test results

RUN refactor-20261217 · BRANCH codex/macropulse-refactor-20261217 ·
PREV(R02) b5917c924d25926ffff517636b37da73d9936065 (verified R01 tag peeled).
Interpreter ~/venvs/mp-dev/bin/python 3.13.14; import identity pinned to
<worktree>/src on EVERY run (run_pytest preflight); guarded env sourced
privately; NEON/DATABASE/FRED unset. Raw logs stay private outside the repo.

## Tier 1 — focused (during development)

| run | scope | result | seconds |
|---|---|---|---|
| r02_baseline.log | test_views + test_reliability + test_api_service (at PREV, before edits) | **103 passed**, 1 warning | 9.17 |
| r02_main_routes.log | test_api_service (after main /metrics count fix) | **23 passed**, 1 warning | 7.1 |
| r02_integrated_protected.log | test_views + test_reliability + test_api_service (A client + main routes) | **103 passed**, 1 warning | 9.04 |
| r02_integrated_focused.log | test_views + test_reliability + test_api_service + **test_r02_pagination** | **147 passed**, 1 warning | 10.08 |

147 = 103 protected (immutable) + 44 new Agent B adversarial. The 1 warning is
the pre-existing third-party StarletteDeprecationWarning (httpx/starlette
testclient), unchanged from R01.

Agent A self-check: 80/80 protected client tests (test_views + test_reliability)
green, ruff clean. Agent B: 44/44 black-box adversarial green, ruff clean. Main
independently verified both by reading the diffs and re-running ruff + tests.

## Negatives-first proof (private r02_negatives_first.py)

OLD client loaded from `git PREV` vs NEW worktree client, identical MockTransport:

| scenario | OLD (PREV) | NEW (R02) |
|---|---|---|
| 100 rows announced 101, next page empty | RETURNED 100 (silent partial / A1 BUG) | RAISED QueryServiceError |
| announce 5, serve 2, then empty | RETURNED 2 (silent partial / A1 BUG) | RAISED QueryServiceError |

`NEGATIVES_FIRST_PROOF: PASS` — B's truncation test genuinely catches A1; the fix
resolves it. (B ran green because A's rewrite had already landed when B executed;
the old-vs-new reproduction supplies the red proof.)

## Tier 2 — FULL pytest ONCE on the final candidate (MANDATORY: _get_all changed)

`run_pytest.py r02_full.log --durations=20` → **exit 0, 2886 passed, 1 warning,
319.09s (5:19)**, import identity worktree/src.

2886 = R01's 2842 + 44 new R02 tests. ZERO regressions; no failures, no errors,
no skips concealed. The single warning is the pre-existing StarletteDeprecationWarning.
Run ONCE on the unchanged final candidate (no duplicate full suites).

## Post-suite ownership leak check (read-only diag_leaks.py)

`verify_all_true: True` · `owned_count: 1` · `owned: ['mp_refactor_20261217_suite']`
· `prefix_dbs_in_pg_database: ['mp_refactor_20261217_suite']` ·
**`leaked_non_anchor: []`** (ZERO leaked scratch DBs). All destructive DDL confined
to positively-identified run-created scratch DBs via the ownership registry; the
anchor alone persists. Disposable cluster identity 16/16 ALL_TRUE (verify_cluster.py).

## CLI smoke (read-only)

`run_cli_smoke.py` → `python -m macropulse.smoke` →
`{'status': 'ok', 'data_mode': 'database'}`, **exit 0**, import identity
worktree/src. Health is SELECT 1 only — zero writes, no startup DDL, no
production/Neon contact.

## Real-data API integration (NEW client → NEW worktree API :8002, read-only staging)

Beyond mocks, the changed journey was verified end-to-end against the worktree
API serving the real local staging union data (127.0.0.1:5435/staging, read-only;
import identity worktree/src asserted). Genuine MULTI-PAGE reads complete exactly:

| endpoint | X-Total-Count | served (limit 500 page) | NEW client full read | complete |
|---|---|---|---|---|
| /countries | 10 | 10 | `countries()` len 10 | True |
| /indicators | 15 | 15 | `indicators()` len 15 | True |
| /metrics | **3534** | 500 | `metrics()` len **3534** (8 pages) | **True** |
| /observations | 16065 | 5 | `observations(USA, latest)` len 2847 (6 pages) | True |

`/metrics` count 3534 == served 3534 on real data confirms the count-consistency
fix (all staging derived metrics carry versions); the strict client paginates
3534 rows across 8 pages to the EXACT announced total (the legacy break-on-empty
loop would also have completed here, but the A1 early-empty/drift/collision
guards are now enforced). `API_INTEGRATION_OK`. Zero writes, zero paid, no Neon.

## Browser smoke (6 scenarios on NEW worktree-based services :8132/:8002)

`run_smoke.py r02_browser.log … 8132 8002 R02` → **SMOKE RESULT: PASS, exit 0**,
wall 319.42s (09:59:57Z→10:05:16Z). `sessions_reported: 6 == requested: 6`,
report `passed: true`. All six ACTUALLY EXECUTED (full step lists, none aborted):

| session | steps | elapsedMs | console/page/failedReq |
|---|---|---|---|
| cold-1 | 8 | 19755 | 0/0/0 |
| warm-switch | 8 | 26669 | 0/0/0 |
| u03-coverage | 6 | 30236 | 0/0/0 |
| u05-comparison | 11 | 103765 | 0/0/0 |
| u12-integration | 11 | 56910 | 0/0/0 |
| u167-releases-timeline | 11 | 74102 | 0/0/0 |

55 steps; **0 errors everywhere**; `stExceptionWidgets=0`; `briefingGenerationTriggered=false`,
u12 briefingRequests=0 / totalApiRequests=0, u167 totalApiRequests=0 → **zero paid**.
**Zero captures** (find for png/webm/zip → empty; report `shots` are nominal paths,
NO_CAPTURE=1). Changed journey verified on real staging data via the NEW client:
u12 USA cards 2.16/2.95/4.2/**3.75**, shared GDP 2.16138195623856 matchesApi=true;
u167 653 events/638 confirmed/15 revisions, three-cutoff **−19.020 exact**
history==chart==CSV, before-release after_cutoff (no look-ahead), proxy archive-only.
Full detail: browser-summary.md.

## Preservation

Full suite 2886 passed confirms ALL U16.7 features/tests preserved:
releases_timeline 89 domain + 14 AppTest = 103 regression tests (never weakened),
stable cutoff radio labels, four date kinds, no look-ahead, archive-only proxies,
history==chart==CSV, TSTX 16:00Z close semantics, market extension points, widget
identities/navigation/defaults/mobile/a11y. No schema migration; migration head
unchanged; S03 schemas + S13 response shapes + legacy import paths intact.
