# U08 — Regression and Period Comparison: test results / 23-gate receipt

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · strategy main + 2
subagents (B statistics engine, A frontend views), genuine parallelism, pinned
contract (evidence/U08/contract.md). ONLY main performs Git operations.

- Starting HEAD (U07, accepted): fc751504f103faa9650eaf21abd3d822b2d60c75
- U08 rollback target: fc751504f103faa9650eaf21abd3d822b2d60c75 (U07)
- U08 checkpoint commit: "U08: Regression and Period Comparison" (the tested commit;
  its SHA is reported in the post-push receipt OUTSIDE this commit, carried into U09
  gate-1 — a commit cannot contain its own hash)
- U08 annotated tag: macropulse/r20261215a/U08 — "U08 verified smoke checkpoint"
- Test venv: ~/venvs/mp-dev (numpy/pandas present; scipy/statsmodels ABSENT)
- Services: API :8000 /health 200 (data_mode database); Streamlit :8130 200
  (RESTARTED after the dashboard guard edit; log evidence/U08/streamlit-8130.log)

## Objective / acceptance (U08 prompt)

"Quantify relationships and compare historical windows descriptively." Consume
the U07 paired sample UNCHANGED; add Pearson r, OLS-with-intercept, fitted line,
R², n, a labeled 95% Student-t slope interval where valid; state the covariance
estimator / assumptions / sample policy; handle constant inputs and insufficient
df explicitly; offer editable 1990-2007 / 2008-2019 / 2020-latest windows for
compatible annual data and report ACTUAL coverage; caution about trends /
autocorrelation / structural change; NEVER infer significance from slope
differences alone; NO causal claim; preserve units/dates/metadata/quality/
missingness; isolate synthetic fixtures.

Acceptance: fits and intervals agree with an INDEPENDENT reference within the
documented tolerance; unsupported estimates are labeled, no causal claim; remote
branch + annotated tag resolve to the same tested commit.

## Independent reference (genuine independence, no scipy)

- Tests: numpy.polyfit(x,y,1,cov=True) slope SE = sqrt(cov[0,0]) + published
  Student-t 97.5th-percentile constants, cross-checked against a numerically
  integrated t quantile (agrees with published to ~1e-9). B's IMPLEMENTATION is a
  DIFFERENT path: centered math.fsum Sxy/Sxx + regularized-incomplete-beta
  (Lentz) + bisection inverse t. pearson_r vs numpy.corrcoef (1e-12).
- Browser: raw-sums computational OLS (n*Σxy-Σx*Σy)/(n*Σx²-(Σx)²) + published t
  table — a third numerical route — re-derived from the LIVE full-pagination API.
- Tolerances: slope/intercept/r/R²/SE abs 1e-9; t abs 1e-6; CI + fit-line geometry
  abs 1e-6; hand fixture slope/intercept/R² abs 1e-12.

## Acceptance pins reproduced

- HAND (synthetic) X=[1,2,3,4], Y=[2,3,5,6]: n4, slope 1.4, intercept 0.5,
  r 0.9899494936611666, R² 0.98, SE 0.14142135623730956, df2,
  CI [0.7915130153555666, 2.008486984644433], ok.
- REAL Phillips USA (unemployment_rate level X, cpi_inflation level Y, k=0,
  annual time_series): n34, Y span 1991-2024, slope -0.3103672548567011,
  intercept 4.39468610116999, r -0.35923892743972885, R² 0.1290526069880472,
  SE 0.14253236013932521, df32, CI [-0.6006961722619517, -0.020038337451450505], ok.
- WINDOWS (membership by Y year): 1990-2007 actual 1991-2007 n17 slope
  +0.15556213555913678; 2008-2019 n12 slope -0.07676421705812175; 2020-latest(2024)
  n5 SPARSE slope -0.9014399572642919. SIGN FLIPS (+, ~0, -) -> structural-change /
  no-significance-from-slope-differences caution mandatory and descriptive.
- Browser-rendered values match the pins within tolerance (e.g. full slope
  -0.31036725485670075 vs pin -0.3103672548567011, diff ~3.5e-16; CI bounds differ
  ~5e-10 from the numpy pin via the incomplete-beta t, well within 1e-6).

## 23-gate receipt

1. Prior state + remote: PASS — HEAD == remote innovationlab-upgrade == U07 peeled
   tag fc751504; U06 2a62f5c5 / U05 03fc920d unmoved; clean tree at start.
2. State + prompt + skills read: PASS — standing directive U04.1->U12; U08 prompt +
   checkpoint/statistics/data/interface/smoke skills read.
3. Contract pinned before parallel work: PASS — evidence/U08/contract.md.
4. Baseline preserved: PASS — 1381 passed before edits (pytest-baseline.txt).
5. Owned paths only: PASS — B regression.py+test_regression.py; A charts/labels/
   summary appends + test_regression_views.py; main dashboard.py +
   test_regression_lab.py + smoke_browser.js + evidence + state docs. api/,
   catalog, metrics, pairing.py untouched.
6. Focused new tests: PASS — B test_regression.py 64; A test_regression_views.py 31.
7. Existing focused regressions + wiring: PASS — focused 266 (B64+A31+main9+U07
   pairing119+pairing_views29+research_lab14); test_regression_lab.py 9.
8. Full suite: PASS — 1485 passed, 1 warning, 49.80s (pytest-full.txt).
9. Smoke module: PASS — python -m macropulse.smoke exit 0, status ok / database
   (smoke-module.txt).
10. Scoped ruff check + format: PASS — 8 files clean (ruff.txt); dashboard.py
    reformatted after the guard edit.
11. S03 schemas pin 0-diff: PASS — api/schemas.py 0-diff vs fc751504.
12. API layer + pairing 0-diff: PASS — api/ 0-diff, pairing.py 0-diff vs fc751504.
13. Secret scan: PASS — no credential material; .env.local git-ignored;
    evidence/U08/__pycache__ git-ignored.
14. Browser smoke (real exit code): PASS — SMOKE RESULT PASS, exit 0, 12/12
    sessions, briefingGenerationTriggered=false, u08RegressionFlow=true
    (browser/smoke-report.json, browser-run.txt). Three render/robustness fixes,
    NO assertion weakened (see design-notes gate 14): reversed-window caller
    guard (+2 AppTest tests); full-tab-bar wait; grid column-virtualization
    accumulation by aria-colindex + polling read.
15. Capture review: PASS — fit-line chart (markers + dashed OLS-fit trace,
    shapes=0); regression panel (summary FIRST + preamble + full-precision stats +
    verbatim disclosures); window region (3 editable windows, actual coverage
    1991-2007, sparse n=5 labeled, sign-flip, WINDOW_NOTE). Scrolled captures:
    u08-regression-panel-scrolled.png, u08-window-table-scrolled.png.
16. In-browser API identity: PASS — jsOls raw-sums + published t re-derived from
    the LIVE full-pagination API cross-checks the numpy pin AND the JS reference
    for the full fit + every window; window-year edit extraApiRequests=0.
17. Acceptance real + isolated synthetic: PASS — real pins within tolerance; hand
    fixture 1e-12; synthetic boundary fixtures isolated (evidence_label=synthetic);
    constant_x/constant_y/insufficient_df/insufficient_n/empty labeled; no causal
    claim; no significance from slope differences.
18. Evidence complete: PASS — this receipt + contract.md + design-notes.md +
    pytest-{baseline,focused,full}.txt + smoke-module.txt + ruff.txt +
    real-data-pins.txt + synthetic-app-test-pins.txt + make_regression_pins.py +
    previous-good-sha.txt + streamlit-8130.log + browser/ (123 screenshots +
    smoke-report.json + console.log) + browser-run.txt.
19. State docs updated: PASS — TASKS.md (U08 [x] entry + Evidence-and-issues line),
    STATUS.md (U08 acceptance paragraph), SESSION_STATE.md (U08 acceptance + 10
    reuse notes), docs/decisions.md (3 U08 decision bullets), docs/CoBuildLog.md
    (append-only U08 section). All record rollback target fc751504 (U07) + tag
    macropulse/r20261215a/U08; S-series state unchanged; next U09.
20. Staged review: PASS — 161 files staged (14 source/test/docs + 147 evidence/U08);
    3523 insertions / 13 deletions in source. Deletions reviewed line-by-line:
    charts.py import line MODIFIED (bridge_pairs/isolated_point_indices STILL
    imported, + _fmt_value + regression.fitted_line); dashboard scatter_chart call
    wrapped (args EXACT: sample.points/chart_title/x_name/y_name/unit_display, now
    fig = add_fit_line(fig, fit, [p.x_value ...])); harness shapes.length!==0
    assertion PRESERVED verbatim (error message clarified only), assertFitLine
    ADDED (shapes=0 + exactly-1 "OLS fit" trace + exact x/y geometry = strengthening),
    session guard 11->12 (strengthening). NO assertion weakened. .env.local NOT
    staged; no __pycache__ staged; api/schemas.py + api/ + pairing.py 0-diff vs
    fc751504; secret scan clean (no credential material).
21. Commit + push + remote branch verify: main-only commit "U08: Regression and
    Period Comparison" on innovationlab-upgrade; push origin; remote
    refs/heads/innovationlab-upgrade == local HEAD == the tested commit.
22. Annotated tag + push + peeled verify: annotated tag macropulse/r20261215a/U08
    message "U08 verified smoke checkpoint"; push origin; peeled tag == the tested
    commit == remote branch HEAD; U01-U07 tags unmoved.
23. Post-push receipt (outside the commit): the verified commit SHA + remote-branch
    + peeled-tag equality is reported OUTSIDE this tested commit (transcript) and
    carried into U09 gate-1; previous good SHA / rollback target fc751504 (U07) is
    recorded in previous-good-sha.txt. (Gates 21-23 are the Git checkpoint; the
    post-push receipt is reported OUTSIDE the tested commit and carried into U09
    gate-1, mirroring U07 — so the committed tree stays clean.)

## Files changed (vs U07 HEAD fc751504)

- M app/dashboard.py (regression panel + window UI + reversed-window guard)
- M scripts/smoke_browser.js (u08 session + tab-bar wait + grid accumulation;
  assertions UNCHANGED)
- M src/macropulse/views/charts.py (add_fit_line append-only)
- M src/macropulse/views/labels.py (notes append)
- M src/macropulse/views/summary.py (regression/window summaries append)
- A src/macropulse/views/regression.py (pure engine)
- A tests/test_regression.py (B, 64)
- A tests/test_regression_views.py (A, 31)
- A tests/test_regression_lab.py (main, 9)
- A evidence/U08/* (this receipt + artifacts)

No change to api/ (S03 schemas 0-diff), catalog, metrics, views/pairing.py (U07
frozen), or any prior unit's evidence (U07 streamlit log restored to committed
state after an incidental shutdown line).