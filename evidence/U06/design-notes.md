# U06 — Indexed Comparison: design notes and gate log

RUN r20261215a · branch innovationlab-upgrade · strategy main + 1 subagent
(per the standing directive: "U06 main or +1").

## Gate 1 — prior state (2026-12-16)

Carried U05 post-push receipt (reported outside the U05 commit per the U05
prompt and the U04.1 precedent; re-verified here against the starting HEAD):

- Previous good SHA / U06 rollback target: `03fc920d40b8c4d39256c2b284988183c15b4bac`
  (U05 "U05: Comparison Controls and Charts").
- `git rev-parse HEAD` == `03fc920d40b8c4d39256c2b284988183c15b4bac`.
- `git ls-remote origin refs/heads/innovationlab-upgrade` ==
  `03fc920d40b8c4d39256c2b284988183c15b4bac` — BRANCH VERIFY OK.
- Tag `macropulse/r20261215a/U05`: tag object
  `09803d533c72ed7346f79f286dbcc35feaf9a67e`; peeled
  `refs/tags/macropulse/r20261215a/U05^{}` ==
  `03fc920d40b8c4d39256c2b284988183c15b4bac` — PEELED TAG VERIFY OK.
- Working tree clean except the new untracked `evidence/U06/` (this unit's
  evidence directory, created before any source edit).
- Baseline full suite BEFORE any edit: `evidence/U06/pytest-baseline.txt` —
  **1077 passed, 1 warning** (the pre-existing StarletteDeprecationWarning),
  31.48s. Matches the U05 accepted baseline; no regression carried in.
- Services: API :8000 `{"status":"ok","data_mode":"database"}`; Streamlit
  :8130 HTTP 200 (running U05 code; MUST be restarted after view-module
  changes — Streamlit caches imported modules, U05 reuse note).

## Read-first completed

U06 prompt; skills checkpoint/statistics/data/interface/smoke;
GlobalEngineeringContract; README; AuthoritativePlan; Architecture;
DataGovernance; catalog.py; views/charts.py; views/assembly.py;
app/dashboard.py (all fully read this session).

## Real-data pins (local dev DB via API, full pagination limit=500 + X-Total-Count)

- `account_ownership_pct` (default comparison indicator): 660 rows,
  66-period grid 1960–2025, Findex waves. BRA/CHN/DEU common observed:
  2011/2014/2017/2021/2024-01-01, ALL strictly positive → earliest eligible
  common base **2011-01-01**. Base values: BRA 55.860384771673,
  CHN 63.8173128563221, DEU 98.1336173269525. Hand-computed indexed 2024
  (base 2011): BRA **154.63763556988297**, CHN **140.0607891101009**,
  DEU **100.16783875353197**. All-10 common: 2011/2014/2017/2024
  (MEX has 2022 instead of 2021) — all positive, so "All covered" + indexed
  works with base 2011.
- `internet_users_pct`: 660 rows. BRA/CHN/DEU common count 33, first
  1990-01-01 — but BRA=0.0 and CHN=0.0 there → **1990 is an ineligible
  (zero) base on real data**. First strictly-positive common base:
  **1993-01-01** (BRA 0.0255, CHN 0.000169, DEU 0.464). This exercises the
  "valid alternative base when the default is unavailable" requirement on
  real data: the default base moves to 1993 and the selector offers only
  eligible bases. All-10: 33 common, 32 eligible, first eligible 1993.
- `mobile_subscriptions_per100`: 119 zero values among observed (page 1) —
  zero-base exclusion is a live case, not just a fixture.
- Non-positive observed values: account 0, digital_payments 0,
  tertiary_enrollment 0, health_expenditure 0 (page-1 counts).

## Design decisions (to be carried into docs/decisions.md at acceptance)

1. **Indexed is a VALUE MODE within the Line view, not a fourth comparison
   view.** The U06 prompt says "Indexed mode" / "Switch back to raw mode".
   U05 tests pin `COMPARISON_VIEWS == ("line","common_period_bar","heatmap")`
   exactly; extending that tuple would break pinned assertions (never
   weaken assertions). A `Value mode` radio (Raw values / Indexed
   (base = 100)) renders in every view (stable widget identity, mirrors the
   full-history checkbox pattern) and is effective in the Line view only
   (help text discloses this). Bar/heatmap stay raw.
2. **Closed, catalog-anchored eligibility registry.** Eligible iff the
   indicator is in CATALOG and not in INDEX_EXCLUSIONS. Excluded (6):
   gdp_real_growth, cpi_inflation (already-transformed growth series —
   indexing a growth rate compounds percentages); unemployment_rate,
   youth_unemployment_rate, neet_rate (labor-market rates — relative change
   of a rate misleads; percentage-point change is the platform's honest
   measure per S10/S11); policy_rate (policy interest rate, can sit at/near
   zero; relative growth of a policy instrument is not meaningful).
   Eligible (6): internet_users_pct, mobile_subscriptions_per100,
   account_ownership_pct, digital_payments_made_pct (adoption/ownership
   levels — stock-like shares whose relative growth is exactly RQ2's
   growth-path question); tertiary_enrollment (participation level, gross %
   can exceed 100 — still a level); health_expenditure_pct_gdp (effort
   level — share of GDP devoted to health; relative change meaningful).
   Unknown indicator → excluded ("eligibility cannot be established").
   A test pins the partition covers CATALOG in BOTH directions.
3. **One common base for every selected country.** Base candidates =
   common observed periods where EVERY selected country's latest-vintage
   value is strictly positive (> 0). Default = EARLIEST eligible common
   base (longest growth window; documented convention). A selectbox offers
   every eligible common base as the valid alternative; when the earliest
   common observed period is ineligible (real case: internet 1990 zeros),
   the default moves to the next eligible base and only eligible bases are
   offered. No eligible base → explicit unavailable state (st.info), no
   chart, tables still render, Raw switch always available.
4. **I(t) = 100 × X(t) / X(base), full precision.** I(base) = 100.0 EXACTLY
   by definition (special-cased, not float division — 100.0*x/x is not
   always exactly 100.0 in IEEE754). Other periods: 100.0 * raw / base_value
   as full-precision float; deterministic/reproducible. Missing raw → None
   indexed (never zero-filled, never interpolated); observed structure
   (gaps, isolated points, bridge pairs) is invariant under indexing, so
   U04.1 display modes work unchanged on indexed ys. No rounding in any
   data path; rounding only at display time.
5. **Near-zero positive bases are eligible** (strictly > 0). Real case:
   internet CHN 1993 = 0.000169 → huge but mathematically correct multiples.
   Disclose, don't suppress: the base-value caption shows every country's
   base value at full precision so a tiny base is visible to the reader.
6. **Original observations remain unchanged.** The raw comparison matrix +
   freshness tables render byte-identically under every value mode.
   Indexed mode ADDS an indexed matrix table (missing named, full
   precision) and a labeled CSV export (st.download_button — first in the
   app; long format, every row carries indicator_id, country, period,
   raw_value, indexed_value, base_period, base_value, unit, missing_reason,
   vintage, evidence_label, quality_grade — self-describing, gaps named).
   Tooltips carry the raw value alongside the indexed value (line_chart
   optional `indexed_base` parameter; default figure stays byte-identical
   to the U04.1/U05 pin).
7. **Cache neutrality.** Value mode and base period are NOT fetch cache-key
   dimensions; toggling them issues ZERO additional API requests
   (request-counter AppTest, U05 pattern).
8. **Text summary first** (U02): indexed_text_summary is component-free and
   renders before the chart; controls the summary depends on (value radio,
   base selectbox) render with the control block first (U05
   latest-available precedent).

## Execution strategy — main + 1 (genuine parallelism, pinned contract)

Contract: `evidence/U06/contract.md` (pinned BEFORE dispatch).

- Subagent B ("u06-indexing"): NEW `src/macropulse/views/indexing.py` (pure
  math/registry/shaping/export), appends to `views/labels.py` +
  `views/summary.py`, NEW `tests/test_indexing.py` (hand-computed fixtures
  incl. 80→100=125, base=100 exact, zero/negative/missing/different-base
  guards, eligibility partition, gaps, export). NO Git operations.
- Main: `views/charts.py` line_chart `indexed_base` extension (default
  figure identity preserved), `app/dashboard.py` wiring,
  NEW `tests/test_indexed_views.py` (figure pins + AppTest wiring +
  request-counter cache neutrality), `scripts/smoke_browser.js` u06-indexed
  session, integration gates, state docs, Git checkpoint (main only).
- Non-overlapping file ownership; main reviews B's full diff before
  integration (U05 capture-review lesson).

## Gate log

- Gate 1 (prior state + baseline): PASS — see above.
- Gate 2 (state + prompt + skills read): PASS — standing directive (U04.1→U12
  sequential, main-only Git, adaptive multi-agent), U06 prompt objective
  ("Compare growth paths using a transparent base period") and acceptance
  ("All countries share the displayed base. Index values are reproducible and
  original observations remain unchanged.") read; SESSION_STATE/TASKS/STATUS
  carried forward.
- Gate 3 (design contract pinned before parallel work): PASS —
  `evidence/U06/contract.md` pinned BEFORE dispatch; non-overlapping file
  ownership (B: indexing.py/labels.py/summary.py/test_indexing.py; main:
  charts.py/dashboard.py/test_indexed_views.py/smoke_browser.js/evidence/Git).
- Gate 4 (baseline preserved): PASS — 1077 passed before any edit
  (`pytest-baseline.txt`); previous good SHA `03fc920…` recorded.
- Gate 5 (owned-paths-only implementation): PASS — B touched only its four
  owned files (labels/summary append-only +56/−0, +55/−0; indexing.py +
  test_indexing.py NEW); main touched only its owned files. `git diff
  --numstat` confirms no cross-ownership edits.
- Gate 6 (focused new tests): PASS — B `tests/test_indexing.py` 121 passed
  (84 test fns, parametrized); main `tests/test_indexed_views.py` 21 passed
  (8 figure pins + 13 AppTest wiring). Combined `pytest-indexed.txt` 142.
- Gate 7 (existing focused regressions): PASS — B re-ran the eight existing
  files importing labels/summary/assembly: 380 passed; no assertion weakened.
- Gate 8 (full suite): PASS — **1219 passed, 1 warning** (1077 baseline + 142
  new), 35.23s (`pytest-full.txt`); the 1 warning is the pre-existing
  StarletteDeprecationWarning. COMPARISON_VIEWS stays the pinned 3-tuple
  (Indexed is a VALUE MODE, not a fourth view).
- Gate 9 (smoke module): PASS — `python -m macropulse.smoke` →
  `{'status':'ok','data_mode':'database'}` exit 0 (`smoke.txt`). (The smoke
  gate is the module, not a pytest marker; `pytest-smoke.txt` records that.)
- Gate 10 (scoped ruff): PASS — `ruff check` + `ruff format --check` clean on
  all seven changed Python files (indexing/labels/summary/charts/dashboard/
  test_indexing/test_indexed_views).
- Gate 11 (schemas pin 0-diff): PASS — `git diff -- api/schemas.py` 0 lines.
- Gate 12 (API layer 0-diff): PASS — `git diff -- api/` 0 lines (U06 is a
  view-layer/dashboard change; the query service is untouched).
- Gate 13 (secret scan): PASS — 0 matches across all changed files;
  `.env.local` still git-ignored (`git check-ignore` OK), never staged.
- Gate 14 (browser smoke): PASS — full 10-session run, `SMOKE RESULT: PASS`,
  `BROWSER_SMOKE_EXIT=0` (real node exit code), `EVID_DIR=evidence/U06/browser`,
  :8130 restarted to load the new view modules. Report `passed=true`,
  `u06IndexedFlow=true`, `briefingGenerationTriggered=false`; u06-indexed ran all
  10 steps with consoleErrors=0 pageErrors=0 failedRequests=0. Harness fix:
  dataframes carry NO st-key class → indexed matrix identified by grid headers
  ("Period" + ISO3) via `comparisonMatrixCount`; indexed mode = TWO matrices,
  Raw = ONE (former vacuous st-key assertions strengthened to count assertions
  + caption check; export st-key selectors already correct). No assertion weakened.
- Gate 15 (capture review): PASS — main reviewed step2-indexed (summary-first
  exact pins + base caption + formula note + indexed matrix naming missing),
  step2-indexed-line (chart-level y-axis "Index (2011-01-01 = 100)", pinned
  curves), step7-mobile-indexed (390×844 no horizontal overflow),
  step6-ineligible-guard (Value-mode radio + pinned 3-view tuple + summary-first).
- Gate 16 (in-browser API identity): PASS — u06 step 2 checked every indexed y
  against an independent full-pagination API calculation (100.0*X/Xbase,
  base=100 exact) + the BRA 2024 hand pin 154.63763556988297; raw hover column
  (4-col customdata) + base-value caption verified.
- Gate 17 (acceptance on real data + isolated synthetic fixtures): PASS —
  real-data pins (account base 2011 BRA 2024 == 154.63763556988297, CHN ==
  140.0607891101009, DEU == 100.16783875353197; internet zero-base 1990→1993)
  reproduced exactly in B's tests AND the browser session. The no-eligible-
  base guard has NO real registered-country selection (exhaustive pair scan
  across all six eligible indicators finds none — every pair shares a common
  positive period), so it is pinned by the ISOLATED SYNTHETIC AppTest fixture
  (mobile BRA all-NULL, evidence_label="synthetic"); documented in
  test-results.md. Missing never zero-filled/interpolated.
- Gate 18 (evidence complete): PASS — contract.md, design-notes.md (gate log +
  contract-review + harness fixes), previous-good-sha.txt, pytest-baseline.txt
  (1077), pytest-indexed.txt (142), pytest-full.txt (1219), pytest-smoke.txt
  (module-not-marker note), smoke.txt (exit 0 database), test-results.md
  (browser PASS + capture review), browser-smoke.txt (exit 0), browser/ (report
  + 13 u06 captures + all other sessions), streamlit-8130.log.
- Gate 19 (state docs updated): PASS — TASKS.md (U06 accepted entry + U07
  identified + evidence/issues append), STATUS.md (U06 acceptance paragraph),
  SESSION_STATE.md (U06 paragraph + 8 reuse notes), docs/decisions.md (U06
  entry), docs/CoBuildLog.md (U06 section: Student decisions / AI assistance /
  Manual verification / Learning evidence) — all append-only.
- Gates 20–23 (Git checkpoint): PENDING at commit time — staged review, commit
  "U06: Indexed Comparison", push + remote branch verify, annotated tag
  macropulse/r20261215a/U06 + push + peeled verify, post-push receipt reported
  OUTSIDE the tested commit and carried into U07 gate-1 (a commit cannot record
  its own SHA).

### Gate 20 — staged-review note (main)

Staged EXACTLY the reviewed owned paths: NEW views/indexing.py (387),
tests/test_indexing.py (1500), tests/test_indexed_views.py (902); EDITED
views/charts.py (+53/−23), views/labels.py (+56/−0 append), views/summary.py
(+55/−0 append), app/dashboard.py (+191/−38), scripts/smoke_browser.js (+374/−1);
state docs TASKS/STATUS/SESSION_STATE/decisions/CoBuildLog (append-only);
evidence/U06/ (104 files: contract/design-notes/test-results + pytest/smoke/ruff
receipts + 90 browser captures + report). `git diff --cached --check` on ALL CODE
paths (src/app/tests/scripts/state docs) is CLEAN. The ONLY --check flag is one
trailing-whitespace line (12 spaces, line 16) in the VERBATIM captured
`evidence/U06/streamlit-8130.log` (Streamlit's indented startup-banner blank
line) — a benign capture artifact, preserved as captured, NOT mutated to silence
the check (evidence integrity). `git diff -- api/` 0 lines; `.env.local`
git-ignored, never staged; secret-pattern scan of all new files 0 matches; no
.env/key/secret/credential files under evidence. 117 files changed, 6563
insertions(+), 63 deletions(-).

### Contract-review note (main, before integration)

B's full diff reviewed: indexing.py read line-by-line (pure module; verbatim
exclusion reasons; max-vintage duplicate resolution mirroring
latest_observed_by_country; `100.0 * raw / base` left-to-right with the
EXACT-100.0 base special case; None preserved; union-grid matrix; exact CSV
header). labels/summary appends match the contract strings verbatim (×, middle
dots, recovery messages; component-free summary). B's real-data constants
match main's independent API pins exactly. ONE ambiguity resolved: the contract
calls INDEX_ELIGIBLE "6 ids in CATALOG order" but its explicit enumeration
places tertiary_enrollment fifth (CATALOG has it sixth-before-internet). B
implemented the explicit verbatim enumeration; INDEX_ELIGIBLE is referenced
ONLY at its definition (nothing iterates it), so order is functionally
irrelevant — main ACCEPTS the explicit enumeration as the exact-content pin.

### Main test-harness fixes (phase-2 AppTest, this Streamlit version)

Three wiring-test bugs fixed (implementation was correct; no assertion
weakened — two vacuous assertions STRENGTHENED):
1. AppTest dataframes expose NO `.key` (every df.key is None) → the indexed vs
   raw matrix is identified by render POSITION (indexed first, raw last) via
   `_matrix_dfs`; the two former `"comparison-indexed-matrix" not in {df.key}`
   assertions were vacuous and are now meaningful matrix-COUNT assertions.
2. download_button proto carries a media `url`, not `.data`; AppTest tears down
   its mock Runtime after each run → a `_download_spy` context manager captures
   exactly what the wiring passes to `st.download_button` (data/mimetype/
   file_name) DURING the run via `MediaFileManager.add` — a faithful payload
   assertion (header + base row + missing naming + filename + mime).
3. The zero-base test wrongly assumed `y[0]` was the base; the served internet
   grid starts at the 2011 ZERO observation (indexed 0.0), base 2014 is index 1
   → corrected to y[0]==0.0, y[1]==100.0, y[2]==200.0 with an xs pin.
