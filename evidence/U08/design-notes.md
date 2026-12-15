# U08 — Regression and Period Comparison: design notes and gate log

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · starting HEAD
fc751504f103faa9650eaf21abd3d822b2d60c75 (U07). Strategy: main + 2 subagents
(B statistics engine, A frontend views), genuine parallelism, pinned contract.
ONLY main performs Git operations.

## Gate 1 — prior state (2026-12-16)

- branch innovationlab-upgrade; HEAD == remote refs/heads/innovationlab-upgrade ==
  U07 peeled remote tag == fc751504f103faa9650eaf21abd3d822b2d60c75. U07 ACCEPTED.
- U06 peeled 2a62f5c5, U05 peeled 03fc920d unmoved. Clean tree at start.
- Services: API :8000 /health 200; Streamlit :8130 200 (RESTART after view edits).
- U08 is the only active upgrade. U09 (revisions) / U10 (replay) / U11 (briefing)
  are NOT started. No deployment triggers touched.

## Read-first completed (gate 2)

README/TASKS/STATUS/SESSION_STATE/AuthoritativePlan/Architecture/DataGovernance/
GlobalEngineeringContract/decisions/CoBuildLog (state docs carried from U07);
U08 prompt; skills checkpoint/statistics/data/interface/smoke. Statistics skill:
define estimand/units/transform order/sample/uncertainty before implementation;
validate against hand fixtures; report exclusions + uncertainty limits (trends,
serial correlation); suppress undefined estimates; NEVER correlation as causality.

## Design decisions (to carry into docs/decisions.md at acceptance)

1. U08 consumes the U07 PairSample UNCHANGED (pairing.py frozen). Regression is a
   NEW pure view module `views/regression.py`; no change to the pairing engine,
   the catalog, the metrics layer, or the API (S03 schemas 0-diff).
2. Estimator: OLS with intercept, slope=Sxy/Sxx, intercept=ybar-slope*xbar;
   Pearson product-moment r with the (n-1) sample covariance/SD; R²=1-SSE/SST.
   95% slope interval = slope ± t_{0.975,n-2} * SE, SE=sqrt(SSE/(n-2))/sqrt(Sxx).
   The t quantile is computed via the regularized incomplete beta (Lentz) +
   bisection — NO scipy (absent in the venv). Assumptions + covariance estimator +
   sample policy are pinned constants, disclosed verbatim.
3. Closed status vocabulary handles degenerate samples explicitly: empty,
   insufficient_n (n=1), constant_x (Sxx=0), constant_y (Syy=0 -> slope 0, r/R²
   undefined), insufficient_df (n=2 -> R²=1, no interval), ok. Undefined estimates
   are None and LABELED, never fabricated; no interval when df<1.
4. Independent interval reference (tests): numpy.polyfit(cov=True) for the slope
   SE + published Student-t constants, cross-checked against a numerically
   integrated t quantile (matches published to ~1e-9). B's manual formula +
   incomplete-beta t is a DIFFERENT code path -> genuine independence. Tolerances:
   slope/intercept/r/R²/SE 1e-9, t 1e-6, CI 1e-6, hand fixture 1e-12.
5. Fitted line is a go.Scatter(mode="lines") TRACE added by add_fit_line, NOT a
   layout.shape and NOT a display mode. scatter_chart stays markers-only with zero
   shapes (U07 pins preserved). U07's assertScatterIdentity / _scatter_markers
   FILTER to markers traces, so the fit line is additive-safe — NO U07 assertion
   weakened, NO adaptation needed (verified by reading the harness + AppTest).
6. Window comparison: editable 1990-2007 / 2008-2019 / 2020-latest, membership by
   Y observation year, actual coverage reported (may be narrower than nominal).
   ONLY compatible annual within-country data; non-annual/cross-section -> honest
   unavailable state. NO formal slope-equality test; significance is NEVER inferred
   from slope differences alone. The real Phillips slope sign flips across windows
   (+0.156 / -0.077 / -0.901) — the structural-change caution is mandatory.
7. NO causal claim anywhere; association is descriptive; serial correlation +
   trends disclosed. Regression/windows are pure client-side -> zero extra API
   requests (request-counter AppTest). Synthetic fixtures isolated
   (evidence_label="synthetic"); missing never filled.

## Execution strategy — main + 2 (genuine parallelism, pinned contract)

- B "u08-regression": views/regression.py + tests/test_regression.py (pure engine,
  t quantile, dataclasses, windows, export, independent-reference tests).
- A "u08-regression-views": charts.py add_fit_line + labels.py + summary.py appends
  + tests/test_regression_views.py (frontend, exact-string pins, preamble-first).
- main: dashboard.py regression panel + window UI, tests/test_regression_lab.py,
  smoke_browser.js u08 session, integration gates, state docs, Git checkpoint.
- Non-overlapping ownership; shared interface pinned in evidence/U08/contract.md
  BEFORE dispatch. Main reviews BOTH full diffs before integration.

## Gate log

- Gate 1 (prior state + remote): PASS — HEAD==remote==U07 peeled tag fc751504.
- Gate 2 (state + prompt + skills read): PASS — standing directive U04.1->U12;
  U08 prompt + checkpoint/statistics/data/interface/smoke skills read.
- Gate 3 (contract pinned before parallel work): PASS — evidence/U08/contract.md.
- Gate 4 (baseline preserved): PASS — 1381 passed, 1 warning, 45.22s before edits.
- Gate 5 (B engine + independent-reference tests): PASS — regression.py pure
  (no streamlit/plotly/numpy), 17 RegressionFit fields + closed status precedence
  match the contract; test_regression.py 64 passed (numpy.polyfit cov + published
  t + numeric-t cross-check; hand fixture slope 1.4 / intercept 0.5 / R² 0.98).
- Gate 6 (A frontend views): PASS — charts.py add_fit_line append-only (a TRACE,
  no shapes); labels.py + summary.py appends; test_regression_views.py 31 passed;
  scatter_chart / DISPLAY_MODES / COMPARISON_VIEWS byte-unchanged.
- Gate 7 (main wiring + AppTest): PASS — dashboard.py regression panel + window
  UI; test_regression_lab.py 9 passed; focused 266 passed (B64+A31+main9+U07
  pairing119+pairing_views29+research_lab14). CI tolerance aligned to the
  contract's documented 1e-6 (TOL_CI); zero-pair annual else-branch split;
  fit_unavailable_message guard status!="ok". dash_env reused via a local
  delegating fixture (getfixturevalue) — ruff F811 clean, no assertion weakened.
  +2 reversed-window regression tests (honest caller-side guard, below).
- Gate 8 (full suite): PASS — 1485 passed, 1 warning, 49.80s (1381 + 104 new,
  incl. the 2 reversed-window regression tests). evidence/U08/pytest-full.txt.
  (First post-wiring run was 1483; +2 after the reversed-window guard tests.)
- Gate 9 (smoke module): PASS — `python -m macropulse.smoke` exit 0,
  {'status':'ok','data_mode':'database'}. evidence/U08/smoke-module.txt.
- Gate 10 (scoped ruff check + format): PASS — 8 files, All checks passed /
  8 files already formatted (dashboard.py reformatted after the reversed-window
  guard added two indented lines past 88 cols). evidence/U08/ruff.txt.
- Gate 11 (S03 schemas 0-diff): PASS — api/schemas.py 0-diff vs U07 HEAD fc751504.
- Gate 12 (API layer + pairing engine 0-diff): PASS — api/ 0-diff, pairing.py
  0-diff vs fc751504 (re-verified after the dashboard/harness edits).
- Gate 13 (secret scan): PASS — no credential material in the 8 files or
  evidence/U08; .env.local git-ignored; evidence/U08/__pycache__ git-ignored.
- Gate 14 (browser smoke, 12 sessions incl. u08-regression): PASS — SMOKE RESULT
  PASS, exit 0, 12/12 sessions passed, briefingGenerationTriggered=false,
  u08RegressionFlow=true. evidence/U08/browser/smoke-report.json + browser-run.txt.
  Three render/robustness issues found and fixed WITHOUT weakening any assertion:
  (a) U07 window-reset stException — reversing the Y window skips the regression
      panel, Streamlit cleans up the window number-input state, and the sticky
      re-defaulted "latest" end year then made window 3 reversed (2020>2019) ->
      compare_windows ValueError. Fixed with an honest caller-side reversed_wins
      guard in dashboard.py (st.warning + window_fits=(), mirrors U07's reversed
      Y-window warning); compare_windows' own guard UNCHANGED. Locked by 2 new
      AppTest regression tests.
  (b) u04-overview tab-bar race — the full 6-tab order was asserted immediately
      after waitApp (which only waits for the Country tab); Streamlit paints tabs
      progressively so a partial bar (3 tabs) was read. Fixed by waiting for the
      complete tab bar (waitForFunction count>=6) before the UNCHANGED order assert.
  (c) u08-fit-table grid not found — glide-data-grid VIRTUALIZES columns: the
      10-column fit table hides "status" at rest and "n" when scrolled right (no
      single position shows all 10). Fixed findGridByHeaders to scroll the
      .dvn-scroller through its horizontal range and ACCUMULATE headers/cells by
      aria-colindex, reconstructing the full ordered row; readGridByHeaders polls
      until readable. The exact ordered-header match + value assertions UNCHANGED.
      (A vertical scrollIntoViewIfNeeded on the hidden accessibility grid hung and
      was removed; the accessibility tree is readable via evaluate without it.)
- Gate 15 (capture review): PASS — fit-line chart (markers + dashed "OLS fit"
  trace, shapes=0), regression panel (summary FIRST + preamble + full-precision
  stats + verbatim covariance/assumptions/sample-policy/no-causal disclosures),
  window region (3 editable windows, actual coverage 1991-2007 narrower than
  nominal, sparse n=5 labeled, sign-flip +0.156/-0.077/-0.901, WINDOW_NOTE "do NOT
  infer significance from slope differences alone"). Scrolled captures:
  u08-regression-panel-scrolled.png, u08-window-table-scrolled.png (full-page
  shots only show the viewport because Streamlit scrolls an internal container).
- Gate 16 (in-browser API identity): PASS — the u08 session re-derives OLS from
  the LIVE full-pagination API (jsOls raw-sums + published t) and cross-checks
  BOTH the documented numpy pin and the JS reference for the full fit and every
  window; window-year edit extraApiRequests=0 (cache-neutral).
- Gate 17 (acceptance real + isolated synthetic): PASS — real Phillips n34/df32
  slope -0.3103672548567011 CI [-0.6006961722619517,-0.020038337451450505] and
  per-window pins reproduced within tolerance (slope/intercept/r/R²/SE 1e-9,
  CI 1e-6); hand fixture slope 1.4/intercept 0.5/R² 0.98 (1e-12); synthetic
  boundary fixtures isolated (evidence_label="synthetic"); no causal claim.
- Gate 18 (evidence complete): PASS — test-results.md (23-gate receipt) +
  contract.md + design-notes.md + pytest-{baseline,focused,full}.txt +
  smoke-module.txt + ruff.txt + real-data-pins.txt + synthetic-app-test-pins.txt +
  make_regression_pins.py + previous-good-sha.txt + streamlit-8130.log +
  browser-run.txt + browser/ (123 screenshots + smoke-report.json + console.log).
- Gate 19 (state docs updated): PASS — TASKS.md (U08 [x] entry + evidence line),
  STATUS.md (U08 acceptance paragraph), SESSION_STATE.md (U08 acceptance + 10 reuse
  notes), docs/decisions.md (3 U08 decision bullets), docs/CoBuildLog.md
  (append-only U08 section). Rollback target fc751504 (U07) + tag
  macropulse/r20261215a/U08 recorded; S-series unchanged; next U09.
- Gate 20 (staged review): PASS — 161 files staged (14 source/test/docs + 147
  evidence/U08), 3523 insertions / 13 deletions in source. Every deletion reviewed:
  charts.py import line modified (bridge_pairs/isolated_point_indices still imported
  + _fmt_value + regression.fitted_line); dashboard scatter_chart call wrapped with
  EXACT args (fig = add_fit_line(fig, fit, [p.x_value ...])); the harness
  shapes.length!==0 assertion is PRESERVED verbatim (message clarified only),
  assertFitLine ADDED (shapes=0 + exactly-1 "OLS fit" trace + exact geometry) and the
  session guard raised 11->12 — both STRENGTHENINGS, no assertion weakened.
  .env.local NOT staged, no __pycache__, api/schemas.py + api/ + pairing.py 0-diff,
  secret scan clean.
- Gates 21-23 (Git checkpoint): main-only commit "U08: Regression and Period
  Comparison" + push origin + remote-branch verify (21); annotated tag
  macropulse/r20261215a/U08 "U08 verified smoke checkpoint" + push + peeled-tag ==
  tested commit == remote HEAD, U01-U07 tags unmoved (22); post-push receipt with the
  verified SHA reported OUTSIDE the tested commit and carried into U09 gate-1 (23).
  The actual SHA cannot live inside its own commit, so the receipt is reported in the
  transcript (mirroring U07) and the committed tree stays clean. Rollback target
  fc751504 (U07) recorded in previous-good-sha.txt.
