# R08 — Test Optimization: timings, equivalence and risk ledger

UNIT R08 · RUN refactor-20261217 · UTC execution day 2026-12-17 ·
PREV = 4bc238637f9321b98da700cdf65600e077772a90 (verified R07 remote peeled tag).
Findings addressed: **T1** (per-test DB churn), **T2** (substring import checks),
**T3** (fixed browser sleeps). NO schema changes (alembic head c3d4e5f6a7b8
unchanged); NO src/ changes; assertion strength and required journeys preserved.

## 1. Method

- BEFORE measurements taken on the ORIGINAL candidate BEFORE any edit:
  representative safe subset (21 files = all 18 `session`/`seeded` users + the
  3 T2 view-test files) and the 7-scenario daily browser set on the disposable
  clone `mp_refactor_20261217_r08smoke` (read-only clone of staging :5435,
  13 tables / 56831 rows, namespace `mp_refactor_20261217_r08smoke.1001327`,
  generation 49809; head c3d4e5f6a7b8 unchanged).
- Private measurement plugin (`r08_measure.py`, NOT committed) counts guarded
  `create_database`/`drop_database` calls, per-test setup/call/teardown
  durations and session-fixture usage; `R08_REVERSE=1` reverses item order;
  `R08_SABOTAGE=<substr>` injects ONE deliberate fixture-finalizer exception.
- AFTER = SAME 21 files + the 2 new test files (23 total), SAME 7 browser
  scenarios, SAME owned services (API :8002 pid 73754 / dash :8132 pid 73755,
  import identity verified). Runs sequential for timing comparability.
- All DB work on the verified isolated cluster :5439 (R01 guard, 13 identity
  checks, fail-closed). Zero real providers / paid calls / secrets; browser
  NO_CAPTURE=1 (no screenshots/video/trace).

## 2. T1 — per-worker database reuse (tests/conftest.py)

Eligible tests (purely transactional ORM work) share ONE guarded database per
pytest worker (`_worker_db`, session-scoped, schema installed once) and join it
through the R01 guard's `isolated_session`: outer transaction + SQLAlchemy
savepoints (`join_transaction_mode="create_savepoint"`); `session.commit()`
releases a savepoint, NOTHING commits to the database, teardown always rolls
back. Every create/drop still goes through the guard (identity + ownership
revalidated; no IF EXISTS, no FORCE).

### Eligibility classification (DEDICATED_DB_MODULES keep fresh-DB-per-test)

| Module | Path | Evidence |
|---|---|---|
| test_r03_paid_boundary | dedicated | extra sessions/engines opened on the session's bind (paid-boundary races) |
| test_r04_snapshot | dedicated | DDL `_install_ddl`, migrations, second writer engine; `second_session` fixture invokes `session.__wrapped__()` directly |
| test_api_service | dedicated (repair #1) | drives the real API; `src/macropulse/api/snapshot.py:51 begin_snapshot()` issues raw `SET TRANSACTION ISOLATION LEVEL REPEATABLE READ` as the request's FIRST statement — illegal inside the reuse path's already-open outer transaction (`psycopg.errors.ActiveSqlTransaction`, 14 failures in first AFTER run) |
| all other 15 session/seeded users | eligible | no threads/begin/close/isolation-level/advisory edges in test code; empirically green under savepoints |

Notes: `test_api_briefing` stays eligible — its endpoints do not call
`begin_snapshot` (green under savepoints in both AFTER runs).
`test_u16_2_union_reconcile` (`SET TRANSACTION READ ONLY` in
`ops/union_reconcile.py`) uses its OWN session-scoped engine fixture, not the
shared `session` fixture → unaffected. PostgreSQL sequences are
NONtransactional: ids advance across rolled-back tests; no test asserts
absolute id values (verified; regression test_g pins distinctness only).

### Repair #1 (first AFTER run red → green)

First AFTER run: exit 1, 14 failed + 625 passed + 1 error (48.54s). Two
failure fingerprints, each repaired once with new log evidence:

1. `test_r04_snapshot.py:1678` `second_session` calls
   `shared_conftest.session.__wrapped__()` with NO arguments (protected file,
   pre-existing surface) → `TypeError: missing 'request'`. Fix:
   `def session(request=None)`; `request is None` → dedicated legacy path.
2. All 14 failures in `test_api_service.py` (countries×2, indicators×2,
   observations×8, metrics×2): `ActiveSqlTransaction` from `begin_snapshot`
   (see table). Fix: module reclassified dedicated. The original eligibility
   scan checked TEST files for isolation-level usage but not the SRC paths
   they exercise — recorded as a process lesson.

Cascade updates: `test_r08_isolation.py::test_f` pins exactly the three stems;
private committed-state smoke checks the three-stem set + the direct-call
surface. No assertion was weakened; the dedicated path IS the R01 behavior.

### Repair #2 (second AFTER run: reuse silently disabled)

Run #2: 2 failed + 638 passed (89.69s), creates=263 — per-test churn again.
The two repair-#1 fingerprints were green; the NEW failures were the gap-fill
regressions test_b/test_g (two different worker DBs; sequence restarted at 1).
Root cause (proven offline): pytest's `getfuncargnames` EXCLUDES parameters
with defaults, so repair #1's `def session(request=None)` stopped `request`
injection — `request` was always None and EVERY test took the dedicated path
(263 = 260 session tests + 1 second_session + 2 real_session). Fix:
`def session(request)` required again; the historical zero-argument
direct-call surface (PREV `session()` WAS zero-arg; used by r04
`second_session` and the R01 safety probes) is preserved by assigning a
zero-arg dedicated-path generator `_direct_call_session` to
`session.__wrapped__` after decoration. Verified: pytest 9.2 executes
fixtures via `FixtureFunctionDefinition._fixture_function` (never
`__wrapped__`); its wrapped-fixture resolver stops AT the
FixtureFunctionDefinition. All protected R01 conftest pins audited and
satisfied (env-absent skip, invalid/partial fail-closed, run-scoped fresh
names + guarded teardown per invocation, source contract, import purity).
The gap-fill regressions caught this silent routing bug — exactly their
purpose. Evidence: private after_subset_noreuse.json + run logs.

### Repair #3 (full-suite-only worker/private-copy name collision)

The first FULL-suite run on the repaired candidate was red: **1 failed,
3336 passed** (203.52s). The single failure was the PROTECTED R01 probe
`test_r01_database_safety.py::test_f_conftest_run_scoped_names_and_guarded_teardown`:
`refactor_db_guard.OwnershipError: database already exists; refusing to
recreate` for `mp_refactor_20261217_suite_<pid>_1`.

Root cause (proven from the log + conftest source): `_worker_db`
(session-scoped) named its database with the SAME
`suite_{pid}_{next(_DB_COUNTER)}` stem and counter as `_fresh_db_session`.
In a full suite the first eligible test creates the worker DB
`suite_<pid>_1` and keeps it alive for the whole session; the R01 probe
execs a PRIVATE copy of conftest (`_load_conftest_copy`) whose own
`_DB_COUNTER` restarts at 1 under the SAME pid, so its first fresh DB
`suite_<pid>_1` collides with the live worker DB. The targeted R01 run
(162 passed) never triggered `_worker_db` (R01 tests use `live_cluster`,
not `session`), so it could not surface this; PREV had no `_worker_db`.

Fix (R08-owned files only; NO protected file touched; NO weakening):
`_worker_db` now uses a DISTINCT `worker_{pid}` stem (no shared counter),
so the session-lived worker DB can never collide with the transient
`suite_{pid}_N` namespace — whether a real dedicated DB or the probe's
private copy. `_fresh_db_session` keeps `suite_{pid}_{n}` unchanged, so the
protected R01 pin (`suite_{pid}_\d+`, line 2263) still holds. The R08-owned
gap-fill `test_r08_isolation.py::test_b` stem pin was corrected
`"suite_" in db` → `"worker_" in db` (identical strength, updated contract).
Verified: ruff clean; targeted reproduction (eligible `test_db_integration`
to create the live worker DB, then the full R01 safety file + the gap-fill)
**176 passed, exit 0**. The committed-state smoke now pins the distinct
`worker_{pid}` stem and test_b's `worker_` assertion. ONE full pytest on the
final candidate: **3337 passed, exit 0** (199.61s; == 3326 R07 − 6 + 8 + 9,
0 skipped/xfail). The only new warning is a benign `SAWarning` from
`test_r08_isolation.py::test_c` — the deliberate duplicate-identity
`IntegrityError` proof (expected; the test passes and proves savepoint
recovery). Full-suite wall 201.24s vs R07 258.31s (−22.1%).

### Measured setup cost (same 21-file core; BEFORE vs AFTER)

BEFORE = original candidate, 21 files, 629 passed. AFTER = FINAL candidate
(repair #3, distinct `worker_` stem), SAME 21 files + test_import_boundaries.py
+ test_r08_isolation.py (23 files), 640 passed (629 − 6 consolidated + 8
central + 9 gap-fill). Private r08_measure plugin; sequential runs, same
guarded cluster :5439. Two AFTER trials were measured (repair-#2 intermediate
and the final candidate); both show the same structural gain.

| Metric | BEFORE | AFTER (final) | Δ |
|---|---|---|---|
| runner wall (pytest + provisioning) | 119.50s | 50.28s | **−57.9%** |
| pytest-internal wall | ≈118.33s | 48.67s | −58.9% |
| guarded DB creates / drops | 255 / 255 | 139 / 139 | −45.5% |
| summed fixture setup | 77.59s | 28.67s | −63.0% |
| summed fixture teardown | 33.04s | 13.04s | −60.5% |
| setup+teardown share of summed phases | 110.63s / 118.33s (93.5%) | 41.71s / 47.64s (87.5%) | −68.92s |
| summed test CALL time | 7.70s | 5.93s | load-sensitive (see note) |
| slowest single setup | 2.977s (r03 api_marker_echo) | 0.420s (r04 old_client_no_pin) | −85.9% |

AFTER create breakdown: 135 dedicated session tests (r03 30 + r04 83 +
api_service 22) + 1 r04 `second_session` direct invocation + 1 shared worker
DB (`worker_<pid>`) + 2 `real_session` (test_d/test_e) = 139; dropped set ==
created set (no leaked databases). 125 eligible tests shared the ONE worker
DB. NO test work was removed or weakened: the collected count is identical
(640 = 629 − 6 + 8 + 9) and every assertion is preserved. CALL time is
machine-load-sensitive: the repair-#2 intermediate trial measured 7.89s
(≈ BEFORE 7.70s, parity) while the final trial measured 5.93s under lighter
load — the spread is timing variance, not removed work (the structural
setup/teardown collapse is the real, repeatable gain: −53.0% wall in the
intermediate trial, −57.9% in the final). Raw JSON: private
R08/before_subset.json, R08/after_subset_final.json (final candidate);
R08/after_subset.json (repair-#2 intermediate) and red intermediates
after_subset_red.json / after_subset_noreuse.json preserved as repair
evidence.

### Order / leakage / failure-recovery proofs

- Protected R01 safety suite (`tests/test_r01_database_safety.py`, a conftest
  consumer OUTSIDE the measured subset) run targeted against the new
  conftest: **162 passed, 4.80s** — env-absent skip, invalid/partial
  fail-closed, run-scoped names + guarded teardown via the zero-arg
  direct-call surface, source contract and import purity all green.
- Reversed-order core run (`R08_REVERSE=1`, test_db_integration +
  test_normalize + test_vintage_control + test_ops + test_api_service):
  **114 passed, 8.23s, exit 0**; every setup/call/teardown phase passed;
  creates=drops=23 (22 dedicated api_service + ONE shared worker DB for the
  other four files) — ordering independence proven, no leakage.
- Deliberate fixture exception (`R08_SABOTAGE`, same first three files):
  **45 passed + ONE teardown error** on the sabotaged test
  (test_observation_roundtrip_preserves_provenance): its setup and call
  PASSED, the fixture rollback completed, THEN the injected RuntimeError
  surfaced at teardown; the immediately following test
  (test_missing_value_without_reason_rejected) ran fully green on the SAME
  worker DB (setup 0.0002s — no re-provisioning). creates=drops=1.
  Experiment-infrastructure note: pytest 9.2 forbids `item.addfinalizer`
  outside an active setup chain (first attempt errored at setup: 44 passed
  + 1 setup error, recovery still held); the plugin raises after the
  teardown hookwrapper yield instead — the exact intended order. Both
  attempts preserved privately (sabotage_attempt1.json / sabotage.json).
- Regression file `tests/test_r08_isolation.py` (9 tests, Agent B gap-fill,
  main-reviewed): writer→emptiness→savepoint/IntegrityError recovery→real
  cross-connection commits→fresh-per-test→classification→sequence
  distinctness→`pg_stat_activity` connection bound (≤2)→subprocess inner
  pytest proving one deliberate failure leaves the next test green.

## 3. T2 — central AST import-boundary checks (equivalence matrix)

New `tests/test_import_boundaries.py`: `ast.walk` over `Import` (alias root)
and `ImportFrom` (module root; relative imports resolved via `level` +
package). Comments/strings are invisible to the AST; aliases, from-imports and
nested (function-body) imports are all caught — strictly stronger than the old
substring checks, which missed `from streamlit import …` and false-positived
on comments. Every displaced assertion maps to a successor; nothing deleted
solely for speed:

| Displaced (PREV location) | Old assertions | Successor |
|---|---|---|
| test_pairing_views.py:333 `test_charts_module_does_not_import_streamlit` | `"import streamlit" not in inspect.getsource(charts_mod)` | test_import_boundaries.py::test_view_module_import_boundaries[charts] (bans streamlit root) |
| test_regression_views.py:353 same name | same charts assertion | same [charts] |
| test_revision_views.py:347 same name | same charts assertion | same [charts] |
| test_pairing_views.py:787 `test_summary_and_labels_modules_component_free` | for summary_mod, labels_mod: `"import streamlit" not in src` AND `"import plotly" not in src` | [summary] + [labels] (ban streamlit AND plotly roots) |
| test_regression_views.py:696 same name | same pair | same [summary] + [labels] |
| test_revision_views.py:580 same name | same pair | same [summary] + [labels] |
| test_regression_views.py:703 `test_regression_module_is_pure` | substring pair on views.regression + `FIT_STATUSES == ("ok","insufficient_df","constant_x","constant_y","insufficient_n","empty")` + `CI_LEVEL == 0.95` | substring part → [regression]; **function KEPT in place with both contract pins unchanged** |

Distinct accessibility preserved: charts legitimately imports plotly (only
streamlit banned) — pinned by `test_charts_plotly_positive_control`;
summary/labels/regression ban both. Self-checks prove the checker catches
aliases/nested/from-imports, ignores comments/strings, resolves relative
imports. Net: 6 duplicated functions removed, 8 central tests added
(4 parametrized boundaries + 3 self-checks + 1 positive control).

## 4. T3 — bounded browser readiness (scripts/smoke_browser.js) — ATTEMPTED, then REJECTED (no gain; matched wall regression)

**Outcome: REJECTED per the R08 acceptance rule "if no gain, reject risky
optimization and document result."** The sleep→readiness conversion was
implemented and correctness-validated (manual stale-DOM/delayed-render probe
7/7; real stale-chart races #4–#7 fixed), but matched BEFORE/AFTER trials on the
SAME services/data showed a large, repeatable WALL-CLOCK REGRESSION
(≈293s → ≈672s summed, +129%) that nine repairs — including a targeted bound on
the over-waiting idle helper (#8) — did not remove. `scripts/smoke_browser.js`
is therefore RESTORED VERBATIM to the verified R07 state (PREV, 111 sleeps, all
assertions/journeys/want-selectors/NO_CAPTURE intact; `git diff PREV HEAD --
scripts/smoke_browser.js` is EMPTY). The final-candidate browser gate re-ran on
the restored harness: 7/7 green (see the matched table + §6). T1 and T2 — the
measured, regression-free gains — are RETAINED. The attempt history below is
preserved as the evidence for the rejection and as a handoff for future work.

### 4a. The attempt (what was built and correctness-proven)

111 → 74 `waitForTimeout` sites: 37 fixed daily-tier/shared-helper sleeps
replaced by bounded state checks. Remaining 74 audited site-by-site: 72 are
inside comprehensive-tier sessions/helpers (runU03…runU166, runSentinel,
research-lab/provenance/profile helpers — none called by the daily
SMOKE_ONLY set); the only 2 reachable from daily scenarios are POLL
INTERVALS inside deadline-bounded retry loops with explicit failure
diagnostics, not fixed waits: `readGridByHeaders` grid-search loop (250ms
poll, `STEP_TIMEOUT` deadline, throws with headers+scope) and the u167
timeline-reset restore loop (400ms poll, `STEP_TIMEOUT` deadline, throws
with expected/actual row counts). Five new helpers:

- `waitRerunIdle` — two-phase: grace poll for the Running indicator (a rerun
  finishing between polls already produced new DOM), then bounded
  not-Running poll; failure diagnostics dump status text/running state/
  visible charts/exceptions.
- `waitChartsDrawn` — every VISIBLE `.js-plotly-plot` has `.main-svg` and a
  signature (trace modes, point counts, clientWidth) stable across two polls;
  NO data>0 requirement (u167 empty replay chart legitimately has 0 traces;
  asset-block renders 0 plots).
- `waitViewport` — `innerWidth === expected` poll + charts drawn.
- `waitSidebarState` — expand-button visibility invariant (visible exactly
  when collapsed) + width check.
- `waitAnalyticalLines` (repair #4) — every visible scatter-bearing plot
  carries ≥1 analytical lines trace (`mode==="lines"`, `hoverinfo!=="skip"`);
  the positive redraw anchor for the **Continuous** display mode (a stale
  markers chart has no analytical line; a stale Connect-All chart is excluded
  by the branch's no-bridges condition).
- `waitConnectAllBridges` (repair #5) — the **Connect-All** redraw anchor: for
  every visible scatter-bearing plot, derive the expected bridge COUNT from the
  plot's OWN analytical null-gap pattern (consecutive observed grid positions
  separated by ≥1 missing period — same semantics as `expectedBridges`) and wait
  until the actual 2-point hover-skipped line traces match it. Dense plots imply
  0 bridges (pass immediately, correct); sparse plots imply >0 and block until
  the redraw lands. Requires an analytical line per plot, so a stale markers
  chart cannot pass either. Strictly stronger than `waitAnalyticalLines` for
  Connect-All; the exact per-chart bridge x/y identity is still asserted by
  `assertChartMatchesApi` (no weakening).
- `briefingUntouched` readiness (repair #6) — the chart-less AI briefing tab
  anchors on the Generate button becoming visible (bounded role wait + timeout
  diagnostics), since `waitChartsDrawn` passes vacuously (minVisible=0) for a
  tab with no plots. Never clicked; downstream assertions unchanged.

### Manual proof: stale DOM + delayed render + recovery (private probe)

Private `r08_delayed_render.js` (NOT committed) extracts the REAL
waitApp/waitRerunIdle/waitChartsDrawn source verbatim from the harness and
drives the owned services (dash :8132 / api :8002, clone data), NO capture:

| Check | Result |
|---|---|
| baseline cold load | app ready + charts stably drawn (8 visible plots) |
| stale state prepared | 24 `.main-svg` nodes removed from 8 visible plots |
| **no false ready on stale DOM** | waitChartsDrawn REJECTED after 5017ms (5000ms bound) with diagnostics `{visibleCharts:8, drawn:0, exceptions:0}` + scope |
| stale recovery | reload → stably drawn again |
| **delayed render** | plotly bundle delayed 2500ms (fresh context, browser-side route like asset-block; Streamlit fetches API data server-side so /observations routes cannot delay it): time-to-stably-drawn 4074ms, REAL points=2130 — readiness tracked the actual draw, never the skeleton |
| delay recovery | unroute + reload → 1304ms vs 4074ms |
| console/page errors | 0 / 0 |

Probe iterations (private evidence): attempt 1 raced the app shell
(minVisible=0 passes vacuously with zero charts — by design for chart-less
tabs; fixed with minVisible=1 content anchor); attempt 2's /observations
route delay was ineffective (server-side fetch) — replaced with the
plotly-bundle delay. The vacuous-pass property is intentional: callers that
require charts pass minVisible=expectedCount (assertTrendCharts) or have
prior content waits.

Converted (37): clickTab; changeCountry (+ ISO trace-name wait);
assertFullHistoryToggle ×2; selectIndicator; assertTrendCharts (minVisible);
selectEconomy; setDisplayMode expand/redraw; selectCountry;
waitComparisonLine; pressPreset; setComparisonView; addCountry;
clearSelection; chartShot; ensureExpanderOpen; selectProvenance
(type-to-filter `waitFor visible` replaces 700ms); u041 inline toggle ×2 +
viewport/sidebar ×5; u11 ×2; u12 ×2; u167 ×2; runSession mobile;
setTimelineCutoff; setTimelineEventTypes clear/per-tag/Escape
(listbox-closed poll). All existing content waits, want() selectors,
assertions and NO_CAPTURE gating preserved; tab switches are client-side
(all tabs stay mounted) → waitChartsDrawn only, no rerun wait.

### Repair #4 (u041 display-mode stale-chart false ready)

The first AFTER browser run aborted at the 4th scenario:
`runU041Session` threw `Overview connect_all: chart 0 analytical trace count`
13ms after switching the Overview to Connect All (3/7 sessions reported,
exit 1). Root cause: `setDisplayMode`'s Connect-All branch waited only for
the note caption (which the dashboard renders BEFORE plotly redraws the
traces), and the Continuous branch waited on a negative condition
(no bridges / no note) that is also true of a stale markers-only chart.
`waitChartsDrawn` then latched onto the PREVIOUS call's
`window.__mpChartSig` (the Observed-Points markers signature) on its first
poll and passed vacuously, so `extractCharts` read the old markers traces
and `isAnalytical` (`mode==="lines"`, `hoverinfo!=="skip"`) counted 0.

Fix (harness only; NO assertion weakened, NO new fixed sleep): a positive
redraw anchor `waitAnalyticalLines` — every visible scatter-bearing plot must
carry ≥1 analytical lines trace — wired into BOTH line-mode branches,
mirroring the existing Observed-Points markers anchor; and `waitChartsDrawn`
now resets `window.__mpChartSig=null` first so stability is always measured
across two fresh polls of the current call (never a prior signature).
`waitForTimeout` count unchanged at 74. The manual stale-DOM/delayed-render
probe was re-run against the hardened helper (7/7 PASS). The second AFTER run
confirmed u041 now passes all 17 steps, but surfaced a distinct stale-chart
regression in u12 (repair #5 below).

### Repair #5 (u12 Connect-All stale-chart false ready — bridge anchor)

The second AFTER browser run aborted at the 6th scenario: `runU12Session` threw
`u12-country/BRA/connect_all: bridges [] != expected [4 bridges]` at
`assertChartMatchesApi` (5/7 sessions reported, exit 1). The BRA survey series
(`account_ownership_pct`) is SPARSE: Connect All must draw 4 dashed bridges
across its gaps. After `selectCountry(BRA)` settled the chart in the DEFAULT
Continuous mode, `setDisplayMode(Connect All)` passed its readiness gates on the
STALE Continuous chart: the note caption renders before plotly redraws;
`waitAnalyticalLines` was already satisfied (Continuous Segments ALSO draws
analytical lines); and `waitChartsDrawn`'s two-poll stability latched the stale
chart because the Connect-All redraw took longer than ~2×200ms. `extractCharts`
then read the bridge-less Continuous traces → `bridges []`.

Root cause class: the Connect-All readiness anchor waited for analytical lines,
which do NOT distinguish Connect-All from Continuous. The mode-distinguishing
feature is the BRIDGE set, which the anchor never waited for. (The Continuous
branch was already robust: its no-bridges condition excludes a stale Connect-All
chart and `waitAnalyticalLines` excludes a stale markers chart.)

Fix (harness only; NO assertion weakened, NO new fixed sleep): a new
`waitConnectAllBridges` anchor wired into the Connect-All branch (replacing
`waitAnalyticalLines` there). For every visible scatter-bearing plot it derives
the expected bridge COUNT from the plot's OWN analytical null-gap pattern (the
same consecutive-observed-index semantics as `expectedBridges`) and waits until
the actual 2-point hover-skipped line traces match. Dense plots imply 0 bridges
→ pass immediately (u041's `overview-connect-all-dense-zero-bridges` still
passes); sparse plots imply >0 → block until the redraw lands; a stale markers
chart has no analytical line → cannot pass. `waitAnalyticalLines` is retained for
the Continuous branch. `waitForTimeout` count unchanged at 74. The manual probe
was re-run against the final helpers (7/7 PASS, table above). Re-run: see the
final browser table below.

### Repair #6 (u11 chart-less briefing tab — one-shot button visibility race)

The third AFTER browser run aborted at the 5th scenario: `runU11Session` threw
`Generate briefing button not visible` (4/7 sessions reported, exit 1). u041 now
passed ALL 17 steps — including `country-BRA-survey-connect-all` (the sparse BRA
Connect-All that failed in repair #5) and `comparison-dense-gdp-zero-bridges` —
confirming the bridge anchor handles both sparse and dense plots. The new failure
is distinct: the AI briefing tab is CHART-LESS, so `clickTab`'s `waitChartsDrawn`
(minVisible=0) passes vacuously before the briefing panel renders; the subsequent
one-shot `gen.isVisible()` (and the same idiom in u12) raced the render. In the
BEFORE harness a fixed sleep after the tab click implicitly settled the panel;
the T3 conversion removed that sleep without adding a content anchor for the
chart-less tab.

Fix (harness only; NO assertion weakened, NO new fixed sleep): `briefingUntouched`
— the briefing-panel readiness helper called after EVERY briefing tab visit —
now waits for the Generate button to become visible via a bounded role-based
`gen.waitFor({ state: "visible", timeout: STEP_TIMEOUT })` with explicit timeout
diagnostics (exception count + visible alerts), before logging/asserting. This
anchors readiness on the panel's own role-based content (T3 Req 3) and fixes all
callers uniformly, including the two hard visibility assertions (u11, u12). The
button is NEVER clicked (zero paid); the downstream assertions are unchanged.
`waitForTimeout` count unchanged at 74. Re-run: see the final browser table below.

### Repair #7 (u041 selectCountry false dropdown open — stale listbox option)

The fourth AFTER browser run aborted at u041: `selectCountry(CHN)` threw
`locator.click: Timeout 30000ms exceeded` waiting for
`[role="option"].filter({ hasText: 'CHN' })` (3/7 sessions reported, exit 1),
immediately after `display mode -> Connect All Observations (country-pre-change)`.
Root cause: `selectCountry`'s opened-check used a GLOBAL `options.first().waitFor
visible`, which a stale option from the just-used display-mode listbox can
satisfy — reporting a FALSE open while the Country listbox never actually showed
CHN, so the target-option click then timed out. The T3 conversion returns from
`setDisplayMode` faster than the BEFORE fixed sleep, exposing the race.

Fix (harness only; NO assertion weakened, NO new fixed sleep), two complementary
bounded-readiness anchors:
1. `selectCountry` now waits for the TARGET country option
   (`options.filter({ hasText: iso3 })`) to be visible in the retry open-check,
   not a global `options.first()` — a stale/other dropdown option can no longer
   report a false open; the target must be visible to be clicked, and the
   trace-name wait + stable redraw are unchanged.
2. `setDisplayMode` now ensures its mode listbox is fully CLOSED (no visible
   `[role="option"]`) before returning, with timeout diagnostics — so NO
   downstream selector's global open-check can match a stale display-mode
   option (root-cause complement covering the other daily selectors).
`waitForTimeout` count unchanged at 74. Re-run: see the final browser table below.

### Repair #8 (browser wall regression — waitRerunIdle over-wait on lingering status widget)

The first full green AFTER run (7/7, repair #7) nonetheless REGRESSED the matched
browser wall: 675.66s summed vs the BEFORE 294.11s. Per-scenario the daily
cold/asset sessions improved (cold-1 −78%, asset-block −80%) but every
rerun-heavy session regressed (u12 +191%, u167 +284%). Gap analysis of the
harness log showed uniform ~30.5s waits (and ~62s = 2×30) on the SAME transitions
that took ~5s BEFORE — timeout-driven, not organic.

Matched control: re-ran the R07 BEFORE harness (111 sleeps, extracted from
`git show HEAD:scripts/smoke_browser.js`) against the SAME current services
(:8132/:8002, clone data) — **301.37s wall, 292.78s summed, 7/7**, identical to
the original 18:14 BEFORE baseline. The API was fast throughout (health 2ms,
/observations 11–75ms), so the server did NOT slow; the regression is in the
harness. A private per-step timing probe (`r08_timing_probe.js`) pinpointed
`waitRerunIdle` = 30061ms while every click was 38–345ms and `waitChartsDrawn`
208ms. A status-poll probe showed the Streamlit `stStatusWidget` intermittently
lingers on "Running" ~30s AFTER the content is ready (charts drawn in ~200ms);
the R07 sleep harness never blocked on full rerun-idle, so it never paid this.

Root cause: the R08-added `waitRerunIdle` blocked on the status widget clearing
(up to STEP_TIMEOUT), over-waiting beyond content readiness on the lingering
widget — a risky optimization with NO gain (the acceptance "reject risky
optimization" case).

Fix (harness only; NO assertion weakened, NO new fixed sleep): bound the
not-Running idle poll to `idleBound=5000ms` and, if the widget still lingers,
fall through to `waitChartsDrawn` (content readiness) — the authoritative T3
signal that EVERY caller already invokes after `waitRerunIdle`, alongside its
data anchors (trace-name / tags / bridges). A genuinely stuck app still fails
`waitChartsDrawn` (60s bound + diagnostics). The rerun-START grace (1500ms) is
unchanged. `waitForTimeout` count unchanged at 74. Re-run: see the final browser
table below (matched BEFORE-now control recorded alongside).

### Repair #9 (cold-1 text-summary one-shot count race — async caption render)

The sixth AFTER browser run (repairs #5–#8) crashed at the FIRST scenario:
`cold-1` threw `text-summary preamble missing in tab "Country view"` at
`assertTextSummary` (0/7 sessions reported, exit 1, 3.88s). Root cause:
`assertTextSummary` counted the summary preamble (and the vintage value bullet)
with a ONE-SHOT `getByText(...).count()` immediately after the tab switch, but
Streamlit renders the native `st.caption`/`st.markdown` summary content
asynchronously after the tab becomes active. The BEFORE fixed sleep after the
tab click implicitly settled the caption; the T3 conversion removed that sleep
and `waitChartsDrawn` (charts only) does not anchor the chart-independent summary
text, so the count raced the render and read 0.

Fix (harness only; NO assertion weakened, NO new fixed sleep): `assertTextSummary`
now bound-waits for the preamble (`.first().waitFor({ state: "attached", timeout:
STEP_TIMEOUT })`) and, when `requireValue`, for the vintage value bullet, BEFORE
counting — with explicit timeout diagnostics naming the tab. The downstream
presence/count assertions are UNCHANGED (same preamble count, same markdown
blocks / value bullets checks); only the readiness anchor is added, per T3 Req 3
(bounded state check, not a fixed sleep). This anchors readiness on the summary
text's own content for every tab visit uniformly. `waitForTimeout` count
unchanged at 74. Re-run: see the final browser table below.

### 4b. Matched browser trials (SAME 7 scenarios, NO_CAPTURE=1, same services :8132/:8002, same clone data)

Per-scenario `elapsedMs` (summed session wall; the harness runs sessions
sequentially). BEFORE = original R07 harness at the 18:14 baseline; BEFORE-now =
the SAME R07 harness re-run against the CURRENT services as a matched control
(proves the server did not slow); AFTER#5 = first full-green converted harness
(repairs #5–#7); AFTER#7 = converted harness with the idle-bound repair #8 + the
text-summary readiness repair #9. All trials 7/7 green, zero paid, zero captures.

| Scenario | BEFORE (orig) | BEFORE-now (control) | AFTER#5 | AFTER#7 | AFTER#7 vs control |
|---|---|---|---|---|---|
| cold-1 | 19255 | 18434 | 4151 | 4413 | **−76%** |
| warm-switch | 22635 | 23077 | 34601 | 34821 | +51% |
| asset-block | 13960 | 13813 | 2853 | 3038 | **−78%** |
| u041-display-modes | 72462 | 71751 | 119128 | 120183 | +68% |
| u11-briefing | 35392 | 35110 | 66768 | 66667 | +90% |
| u12-integration | 56448 | 56575 | 164476 | 164491 | **+191%** |
| u167-releases-timeline | 73959 | 74019 | 283686 | 278922 | **+277%** |
| **summed** | **294111** | **292779** | **675663** | **672535** | **+130%** |
| harness wall | 303.75s | 301.37s | 675.66s | 680.51s | +126% |

The two cold/asset sessions (no mid-session rerun) improved ≈77%; EVERY
rerun-heavy session regressed. AFTER#5 ≈ AFTER#7 (u12 164476≈164491, u167
283686≈278922): the idle-bound repair #8 did NOT recover the wall.

### 4c. Root cause of the regression (proven) and why it is not safely fixable here

- Matched control: the R07 BEFORE harness re-run on the CURRENT services gave
  301.37s / 7/7 (== the 18:14 baseline). API fast throughout (health 2ms,
  /observations 11–75ms) → the server did NOT slow; the regression is in the
  converted harness.
- Private per-step probe (`r08_timing_probe.js`) on a slow provenance transition
  pinpointed `waitRerunIdle` = 30061ms while clicks were 38–345ms and
  `waitChartsDrawn` 208ms. A status-poll probe (`r08_status_probe.js`) showed the
  Streamlit `stStatusWidget` INTERMITTENTLY lingers on "Running" ≈30s AFTER the
  content is ready (charts draw in ≈200ms). The R07 sleep harness never blocked
  on full rerun-idle, so it never paid this.
- Repair #8 bounded the not-Running idle poll (`idleBound=5000ms`) and fell
  through to content readiness. The full-run wall did NOT recover (AFTER#7 ≈
  AFTER#5): the ≈30s cost also lands in the selector open/target waits and the
  data-anchor `waitForFunction`s (trace-name / tags / options) when a rerun's
  content settles late — the BEFORE fixed sleeps implicitly settled the rerun
  BEFORE the next interaction, and removing them exposes the intermittent
  linger across many call sites. A re-run of the timing probe caught a FAST
  transition (widget already cleared, ≈3s total), confirming the linger is
  intermittent and not reliably reproducible per-call — so a single bounded
  anchor cannot be validated to remove it without many matched trials.
- This is the acceptance "risky optimization with NO gain" case: the conversion
  removes 37 fixed sleeps and fixes real stale-DOM races, but at a ≈2.3× wall
  regression and nine repairs of fragility. Per R08 ("if no gain, reject risky
  optimization and document result"; Failure policy "restore equivalent
  coverage before further timing changes"), the T3 harness conversion is
  REJECTED and `scripts/smoke_browser.js` restored VERBATIM to PREV (R07). No
  assertion, journey, want-selector or NO_CAPTURE gate was weakened — the
  restored harness is the exact verified R07 candidate.

### 4d. Final-candidate browser gate (restored R07 harness, committed candidate)

The single stage-specified browser set was re-run on the FINAL unchanged
candidate (T1+T2 retained, T3 restored) with the VERBATIM R07 harness
(`scripts/smoke_browser.js`, 111 sleeps, `git diff PREV HEAD` EMPTY), same
services (:8002 API pid 73754 / :8132 dash pid 73755, identity-verified,
paid-stripped), same disposable read-only clone `mp_refactor_20261217_r08smoke`
(generation 49809), `MACROPULSE_SMOKE_ONLY=cold-1,warm-switch,u041-display-modes,
u12-integration,asset-block,u11-briefing,u167-releases-timeline`,
`MACROPULSE_SMOKE_NO_CAPTURE=1`, desktop 1440×900 + mobile 390×844, one harness
run. **Result: `passed: true`, 7/7 sessions reported == 7 requested, SMOKE RESULT
PASS, exit 0.** Harness wall **303.30s**; summed per-session elapsedMs
**294907ms (294.91s)** — reproduces the matched BEFORE-now control (301.37s wall
/ 292779ms summed) within run-to-run variance, confirming the restored harness
is timing-identical to the verified R07 candidate (NOT the rejected ≈672s
conversion).

| session | mode | elapsedMs | console | page | failedReq | steps |
|---|---|---:|---:|---:|---:|---:|
| cold-1 | cold | 18455 | 0 | 0 | 0 | 8 |
| warm-switch | warm-switch | 22836 | 0 | 0 | 0 | 8 |
| asset-block | asset-block | 14090 | 27* | 0 | 1* | 6 |
| u041-display-modes | u041 | 73556 | 0 | 0 | 0 | 17 |
| u11-briefing | u11 | 35832 | 0 | 0 | 0 | 9 |
| u12-integration | u12 | 56532 | 0 | 0 | 0 | 11 |
| u167-releases-timeline | u167 | 73606 | 0 | 0 | 0 | 11 |
| **summed** | | **294907** | | | | |

\* asset-block's 27 consoleErrors + 1 failedRequest are the INTENTIONAL plotly
bundle abort (`net::ERR_FAILED` on `PlotlyChart.*.js`); `chartAssetIsolation:
true` confirms the chart-asset block was enforced and the page stayed healthy
without it. All other sessions: 0 console / 0 page / 0 request errors.

Zero paid / zero captures verified: `briefingGenerationTriggered: false`
(briefing generate button visible but NEVER clicked across u11/u12/u167;
empty-state inspected only), `coldLoads: 1` (ONE cold load — daily-tier gate),
`warmCountrySwitch: true`, `chartAssetIsolation: true`; **ZERO capture files
written** (the report's `shots` arrays are planned paths only; `NO_CAPTURE=1`
skips every `page.screenshot`; `ls evidence/R08/*.png|jpg|webm|zip` → 0). Every
session executed its FULL want-selector step list (no journey skipped):
u041 17 steps incl. overview/country/comparison Connect-All dense zero-bridges +
mode-persistence + mobile-sidebar; u12 11 steps incl. cross-page numeric
reconciliation (overview card == comparison bar == API ground truth) +
three-display-mode API identity + honest provenance replay-unavailable; u167 11
steps incl. four-date-kinds distinct + three-cutoff look-ahead protection +
exact-delta history/CSV identity + event-filter cache-neutral reset. DOM /
functional / geometry / numerical / API-identity assertions only; no
screenshots/video/trace. The harness byproducts (`smoke-report.json`,
`run-*.log`) are moved to private `R08/final/` before staging — ONLY
`timings.md` is committed.

### 4e. Handoff for future T3 work (not in R08 scope)

The latent stale-DOM races the conversion exposed (#4 stale markers chart,
#5 stale Continuous chart on Connect-All, #6 chart-less briefing one-shot
visibility, #7 stale display-mode option false-open) are REAL but masked by the
R07 settling sleeps (which never failed 7/7). A future safe T3 needs a RELIABLE
"rerun fully settled" signal independent of the lingering `stStatusWidget`
(e.g. a server-side rerun-complete marker or a stable content+input-interactivity
anchor), validated with repeated matched trials before any sleep is removed.
The correctness-validated helpers (`waitAnalyticalLines`, `waitConnectAllBridges`,
the sig-reset, the briefing/target-option/listbox-closed readiness anchors) and
the manual stale-DOM/delayed-render probe are preserved privately
(R08/after_harness.js, R08/delayed_render.json) as a starting point.

## 5. Limitations / risks

- **T3 REJECTED (§4):** `scripts/smoke_browser.js` is UNCHANGED from PREV (R07,
  111 fixed sleeps). The 111 static sleeps (audit T3·P2) therefore REMAIN as
  documented debt; the sleep→readiness conversion was attempted, correctness-
  proven, but rejected for a matched ≈2.3× wall regression. Residual risk: the
  latent stale-DOM races the attempt exposed (#4–#7) stay masked by the R07
  settling sleeps (which never failed 7/7); a future safe T3 needs a reliable
  rerun-settled signal (§4e). No browser assertion/journey was weakened.
- Comprehensive-tier sessions were NOT re-run end-to-end (U20 precedent: the
  daily 7-scenario set is the committed-state gate); repeated cold-stability
  trials (cold-2/cold-3) remain comprehensive-tier (the daily set runs ONE cold
  load). This is unchanged from R07 (the harness is the R07 harness).
- Sequences advance across reused tests (nontransactional by design); any
  future test assuming absolute ids would break — test_g guards the pattern.
- `test_api_service` keeps per-test DB churn (22 creates) because the API's
  per-request `SET TRANSACTION` is a product contract (R04 snapshot
  semantics) — NOT weakened to gain speed.
- Browser wall-clock includes machine load variance; matched BEFORE/AFTER
  trials on the same services/data are the comparison basis, single trial
  each (daily tier), so per-scenario deltas are indicative, not statistical.
  The T3 regression was confirmed across TWO independent green AFTER trials
  (#5 and #7) plus a matched BEFORE-now control, so it is structural, not noise.

## 6. Acceptance summary

- **T1 (per-worker DB reuse): RETAINED — measured, regression-free gain.**
  Same 21-file core: runner wall 119.50s → 50.28s (**−57.9%**); guarded DB
  creates/drops 255 → 139 (**−45.5%**); summed setup 77.59s → 28.67s, teardown
  33.04s → 13.04s (setup+teardown 110.63s → 41.71s). Full-suite wall
  258.31s (R07) → 201.24s (**−22.1%**), **3337 passed, exit 0**, 0 skipped/xfail
  (== 3326 R07 − 6 consolidated + 8 central + 9 gap-fill). Order-independence
  (reversed 114 passed), deliberate-fixture-exception recovery (45 passed + 1
  intentional teardown error, next test green on the same worker DB), no row
  leakage / no leaked databases (dropped == created), R01 safety 162 passed,
  connection bound ≤2 (test_h). Eligibility classification + the three dedicated
  modules (r03/r04/api_service) documented with evidence; sequences
  nontransactional (test_g guards).
- **T2 (central AST import boundaries): RETAINED — equivalence matrix complete.**
  Every displaced assertion mapped to a successor (§3, 7 rows); 6 duplicated
  substring functions removed, 8 central tests added (4 parametrized boundaries
  + 3 self-checks + 1 plotly positive control); AST Import/ImportFrom checks
  catch aliases/nested/from-imports and ignore comments/strings (strictly
  stronger); regression contract pins (FIT_STATUSES/CI_LEVEL) kept in place.
- **T3 (browser bounded readiness): REJECTED — no gain; matched wall regression
  (§4).** Attempted (37 sleeps converted), correctness-proven (manual probe 7/7,
  real stale-DOM races #4–#7 fixed), but matched trials showed ≈293s → ≈672s
  (+130%) that nine repairs did not remove. Per the acceptance rule "if no gain,
  reject risky optimization and document result", `scripts/smoke_browser.js`
  restored VERBATIM to PREV (R07); `git diff PREV HEAD -- scripts/smoke_browser.js`
  EMPTY. The 111 sleeps remain as documented debt (§4e handoff). NO assertion,
  journey, want-selector or NO_CAPTURE gate weakened.
- **Gates on the FINAL candidate (T1+T2 retained, T3 restored to R07):** ruff
  check+format clean (6 changed/new Python files); ONE full pytest **3337 passed
  exit 0** (201.24s); CLI smoke ok/database; R01 isolation+identity 162 passed;
  reversed 114 passed; sabotage recovery proven; disposable clone
  mp_refactor_20261217_r08smoke ALL_TRUE (13 tables/56831 rows READ-ONLY, head
  c3d4e5f6a7b8 UNCHANGED, staging :5435 never written); own services :8002/:8132
  identity OK paid-stripped; browser **7/7 green NO_CAPTURE=1 zero paid zero
  captures** on the restored harness (§4d; final gate wall **303.30s** / summed
  294.91s, reproducing the matched BEFORE-now control 301.37s / 292.78s — NOT the
  rejected ≈672s conversion). NO schema change; NO src/ change; alembic head
  c3d4e5f6a7b8 UNCHANGED.
- **Checkpoint:** annotated tag macropulse/refactor-20261217/R08; parent == PREV
  4bc23863 (R07); remote branch + peeled tag verified; sanitized receipt outside
  the commit. **R08 is the authorization terminus — STOP after this summary; no
  R09/R10; await Codex independent re-verification.**