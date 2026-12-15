# U06 — Indexed Comparison: test results and acceptance

RUN r20261215a · branch innovationlab-upgrade · strategy main + 1 subagent
(B "u06-indexing"). Objective: "Compare growth paths using a transparent base
period." Acceptance: "All countries share the displayed base. Index values are
reproducible and original observations remain unchanged."

## Baseline (before any edit)

`evidence/U06/pytest-baseline.txt`: **1077 passed, 1 warning** (pre-existing
StarletteDeprecationWarning), 31.48s. Previous good SHA / rollback target:
`03fc920d40b8c4d39256c2b284988183c15b4bac` (U05). Gate-1 remote branch + peeled
U05 tag re-verified == starting HEAD (design-notes.md Gate 1).

## Implementation (contract-first parallelism)

Contract pinned BEFORE dispatch: `evidence/U06/contract.md`. Non-overlapping
ownership; ONLY main performs Git operations; B performed NO Git operations.

- Subagent B (NEW `views/indexing.py` 387 lines; APPEND `views/labels.py`
  +56/−0, `views/summary.py` +55/−0; NEW `tests/test_indexing.py` 121 cases).
- Main (`views/charts.py` line_chart `indexed_base` extension; `app/dashboard.py`
  wiring; NEW `tests/test_indexed_views.py` 21 cases; `scripts/smoke_browser.js`
  u06-indexed session + helpers + runner registration).

Main reviewed B's FULL diff before integration (U05 capture-review lesson):
indexing.py read line-by-line; labels/summary appends match contract strings
verbatim; B's real-data constants match main's independent API pins exactly.
One ambiguity resolved (INDEX_ELIGIBLE order — explicit enumeration accepted;
referenced only at its definition, functionally irrelevant). See design-notes.md.

## Test results (actual output)

- Focused new: `tests/test_indexing.py` **121 passed** (B); `tests/test_indexed_views.py`
  **21 passed** (main: 8 figure pins + 13 AppTest wiring). Combined
  `pytest-indexed.txt`: **142 passed**.
- B existing focused regressions (8 files importing labels/summary/assembly):
  **380 passed**; no assertion weakened, existing pins untouched.
- Full suite: `pytest-full.txt` **1219 passed, 1 warning** (1077 baseline + 142
  new), 35.23s. COMPARISON_VIEWS stays the pinned EXACT 3-tuple
  ("line","common_period_bar","heatmap") — Indexed is a VALUE MODE within the
  Line view, NOT a fourth comparison view.
- Smoke module: `smoke.txt` `MacroPulse query service smoke test passed:
  {'status': 'ok', 'data_mode': 'database'}` exit 0. (The smoke gate is
  `python -m macropulse.smoke`, not a pytest marker; `pytest-smoke.txt` records
  that the marker form deselects everything.)
- Scoped ruff: `ruff check` + `ruff format --check` clean on all seven changed
  Python files.
- S03 schemas pin: `git diff -- api/schemas.py` **0 lines**. API layer:
  `git diff -- api/` **0 lines** (U06 is view-layer/dashboard only).
- Secret scan: **0 matches** across all changed files; `.env.local` git-ignored
  (`git check-ignore` OK), never staged. "Generate briefing" NEVER clicked.

## Acceptance on REAL data (reproducible index values)

One common base = the earliest period where EVERY selected country is observed
AND strictly positive. I(t) = 100.0 × X(t) / X(base); I(base) = 100.0 EXACTLY by
definition (special-cased — 100.0*x/x drifts in IEEE754, e.g. x=0.464). Full
precision, no rounding in any data path; missing stays None (never zero-filled
or interpolated); raw values + provenance travel untouched.

Real-data pins (independently queried via full-pagination API, reproduced
EXACTLY in B's tests and the browser session):
- account_ownership_pct, BRA/CHN/DEU, base 2011-01-01:
  base values BRA 55.860384771673 · CHN 63.8173128563221 · DEU 98.1336173269525;
  indexed 2024 BRA **154.63763556988297** · CHN **140.0607891101009** ·
  DEU **100.16783875353197**; base-period y == 100.0 for every country.
- internet_users_pct, BRA/CHN: 1990 common but ZERO (ineligible); the default
  base moves to the first strictly-positive common base **1993-01-01**
  (BRA 0.0255 · CHN 0.000169). 32 eligible bases; 1990 never offered.
- Alternative base (account 2014) recomputes from the new common base; switching
  back to Raw reproduces the EXACT original raw figure (to_plotly_json identity).
- Ineligible guard: gdp_real_growth (growth series) / unemployment_rate (rate) /
  policy_rate → named reason, NO curve, Raw one click away.

## No-eligible-base guard — isolated synthetic fixture (documented)

An EXHAUSTIVE pair scan across all six eligible indicators over the ten
registered countries found **NO real selection with an empty eligible-base set**
(every country pair shares at least one common strictly-positive period; no
zero-positive countries). Therefore the no-common-base guard cannot be exercised
on real registered-country data. Per the standing directive ("isolated synthetic
fixtures if no real coverage"), it is pinned by the ISOLATED SYNTHETIC AppTest
panel in `tests/test_indexed_views.py` (mobile_subscriptions_per100 with BRA
all-NULL → BRA+CHN shares no observed period → explicit "No common base period"
state, no base selectbox, no chart; evidence_label="synthetic"). The browser
session covers the real ineligible-indicator guard and the real zero-base
alternative instead. Missing values are never zero-filled/interpolated.

## Main phase-2 AppTest harness fixes (this Streamlit version)

Three wiring-test bugs fixed; the implementation was correct and NO assertion
was weakened (two vacuous assertions STRENGTHENED):
1. AppTest dataframes expose no `.key` (all None) → indexed vs raw matrix
   identified by render position (`_matrix_dfs`: indexed first, raw last); the
   two former key-set assertions are now meaningful matrix-COUNT assertions.
2. download_button proto carries a media `url`, not `.data`, and AppTest tears
   down its mock Runtime after each run → `_download_spy` captures exactly what
   the wiring passes to st.download_button (data/mimetype/file_name) DURING the
   run via MediaFileManager.add — faithful payload assertion (header, base row
   100.0, missing naming, filename, mime text/csv).
3. Zero-base test wrongly assumed y[0] was the base; the served internet grid
   starts at the 2011 ZERO observation (indexed 0.0), base 2014 is index 1 →
   corrected to y[0]==0.0, y[1]==100.0, y[2]==200.0 with an xs pin.

## Browser smoke (gate 14–16) — PASS

Full 10-session run (cold-1/2/3, warm-switch, asset-block, u03, u04, u041, u05,
u06-indexed) at desktop 1440×900 + mobile 390×844,
`EVID_DIR=evidence/U06/browser`, :8130 RESTARTED to load the new view modules.
`browser-smoke.txt`: **SMOKE RESULT: PASS**, **BROWSER_SMOKE_EXIT=0** (real node
exit code, not tee-masked). Report `browser/smoke-report.json`: `passed=true`,
`u06IndexedFlow=true`, `briefingGenerationTriggered=false`, 10 sessions all
`passed=true`. The u06-indexed session ran all 10 steps:
initial-load · raw-default-3-covered · indexed-base-2011-handpins-raw-hover-export
· alternative-base-2014-recompute · switch-back-to-raw-figure-identity ·
internet-zero-base-1990-excluded-default-1993 · ineligible-growth-series-guard+raw-recovery
· mobile-indexed-no-overflow · briefing-button-visible:true ·
all-tabs-revisited-briefing-inspected-only. consoleErrors=0 pageErrors=0
failedRequests=0 for u06-indexed. "Generate briefing" visible but NEVER clicked.

Harness fix (this Streamlit version): dataframes carry NO `st-key` class, so the
indexed matrix is identified by its accessibility grid headers (leading "Period"
+ ISO3 country columns) via a new `comparisonMatrixCount(page)` helper — indexed
mode renders TWO period+countries matrices, Raw mode exactly ONE. The former
`.st-key-comparison-indexed-matrix` visibility/persistence assertions matched
nothing (vacuous/failing); they are now meaningful matrix-COUNT assertions plus
the indexed-matrix caption check. The export button DOES carry its `st-key`
(download_button), so those selectors were already correct. NO assertion
weakened; cell values remain pinned exactly by the AppTest fixture.

Capture review (gate 15, main): `u06-indexed-step2-indexed.png` shows the
component-free indexed summary FIRST (BRA indexed 154.63763556988297 · CHN
140.0607891101009 · DEU 100.16783875353197, period 2024-01-01, vintage
2026-09-10, evidence real, quality ungraded), the base-value caption (BRA
55.860384771673 · CHN 63.8173128563221 · DEU 98.1336173269525), the formula note,
the indexed line at base 2011 = 100, and the indexed matrix naming missing as
`missing (wb_missing_value)` (never zero-filled). `step2-indexed-line.png`
(chart-level) confirms y-axis "Index (2011-01-01 = 100)" and the pinned curves.
`step7-mobile-indexed.png` (390×844) fits the viewport with no horizontal
overflow. `step6-ineligible-guard.png` (post Raw-recovery) confirms the Value-mode
radio, the pinned 3-view Chart-view tuple (no fourth view), and summary-first.
Gate 16 (in-browser API identity): step 2 checked every indexed y against an
independent full-pagination API calculation (100.0*X/Xbase, base=100 exact) and
the BRA 2024 hand pin 154.63763556988297; raw hover column + base caption verified.

## Gate receipt (U06)

1 prior-state/remote verified · 2 state+prompt+skills read · 3 design contract
pinned before parallel work · 4 baseline preserved (1077) · 5 owned-paths-only
implementation · 6 focused new tests (142: 121 B + 21 main) · 7 existing focused
regressions (380) · 8 full suite 1219 · 9 smoke module · 10 scoped ruff ·
11 schemas pin 0-diff · 12 API layer 0-diff · 13 secret scan · 14 browser smoke
PASS (exit 0, 10 sessions, u06IndexedFlow) · 15 capture review PASS · 16 in-browser
API identity PASS · 17 acceptance on real data + isolated synthetic no-base
fixture · 18 evidence complete PASS · 19 state docs updated PASS · 20 staged review ·
21 commit+push+remote branch verify · 22 annotated tag+push+peeled verify ·
23 post-push receipt. (Gates 20–23 are the Git checkpoint; the post-push receipt
is reported OUTSIDE the tested commit and carried into U07 gate-1.)
