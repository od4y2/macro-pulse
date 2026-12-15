# U09 — Revision Explorer: design notes and gate log

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · starting HEAD
f3ba79c112633eee1d115b3a73cd560494da18e4 (U08, accepted). Strategy: main + 2
subagents (B revision engine, A frontend views), genuine parallelism, pinned
contract (evidence/U09/contract.md). ONLY main performs Git operations.

## Gate 1 — prior state (2026-12-16)

- branch innovationlab-upgrade; HEAD == remote refs/heads/innovationlab-upgrade ==
  U08 peeled remote tag == f3ba79c112633eee1d115b3a73cd560494da18e4. U08 ACCEPTED.
- Clean tree at start (only untracked evidence/U09/ scaffolding).
- Services: API :8000 /health 200; Streamlit :8130 200 (RESTART after view edits).
- U09 is the only active upgrade. U10/U11/U12 NOT started. No deployment triggers.

## Read-first completed (gate 2)

State docs carried from U08 (TASKS/STATUS/SESSION_STATE/decisions/CoBuildLog);
U09 prompt (prompts/MacroPulse_Upgrade/U09_Revision_Explorer.md); skills
checkpoint/data/statistics/interface/smoke. Data skill: never overwrite source
rows; preserve units/dates/metadata/quality/missingness; missing never imputed;
isolate synthetic fixtures. Statistics skill: revision is DESCRIPTIVE (latest
minus earliest comparable), never causal; unavailable != zero.

## REAL-DATA REALITY (independently verified)

evidence/U09/real-vintage-coverage.txt: full-pagination sweep 8126 rows, 8126
(indicator,country,unit,period) groups, ZERO multi-vintage groups. NO real
revision chain. gdp_real_growth two DISJOINT vintages (USA 2026-09-01 2015-2025
n11; 2026-09-10 1960-2014 n55); policy_rate only 2026-09-01; all else single
vintage 2026-09-10. => revision MATH pinned on ISOLATED SYNTHETIC fixtures; real
data shows the honest UNAVAILABLE state + the gdp disjoint-vintage VERIFIED
ALTERNATIVE (separate stored coverage spans, never a fabricated chain).

## Design decisions (to carry into docs/decisions.md at acceptance)

1. U09 is a Provenance-tab EXTENSION consuming the SAME already-fetched
   all-vintage obs (vintage_mode="all"); the revision explorer is pure
   client-side -> ZERO extra API requests. NEW pure module views/revisions.py;
   no change to pairing.py (U07) / regression.py (U08) / indexing.py (U06) /
   api/ (S03 schemas 0-diff) / catalog / metrics. Never overwrite source rows.
2. RevisionChain per (country, indicator, unit, period); points ordered by the
   VERIFIED vintage date (release_time/retrieval_time tiebreak); first_stored =
   earliest vintage, latest_stored = latest vintage. FIRST STORED is labeled
   separately from CONFIRMED FIRST RELEASE (release_calendar unpopulated,
   release_time is a retrieval proxy per S06/S07 -> no confirmed first-release
   date claimed).
3. Closed status vocabulary (ok/single_vintage/no_comparable/empty). delta =
   exact Decimal(repr) latest-minus-earliest comparable (pp for PERCENT_UNITS,
   reusing overview.change_display). SINGLE vintage -> unavailable, NOT zero;
   identical repeated values (>=2 vintages) -> a GENUINE 0 revision; missing/
   non-finite endpoint -> no_comparable (None). Conflicting release timestamps
   are FLAGGED, never used to silently reorder (chain always by vintage).
4. revision_bar is a NEW EXCLUDED chart type (U04.1 policy already excludes
   "revision" charts): NO display modes, NO episode bands, NO shapes; only OK
   deltas plotted, unavailable periods named not zero; chart matches the history
   table; source links retained via overview.source_url. Synthetic fixtures
   isolated (evidence_label="synthetic"); missing never filled; no causal claim.

## Execution strategy — main + 2 (genuine parallelism, pinned contract)

- B "u09-revisions": views/revisions.py + tests/test_revisions.py (pure engine,
  dataclasses, status precedence, ordering/conflict, history/bar rows, export,
  vintage coverage, no-multivintage message; synthetic hand pins).
- A "u09-revision-views": charts.py revision_bar + labels.py + summary.py appends
  + tests/test_revision_views.py (frontend, exact-string pins, preamble-first,
  chart==table).
- main: dashboard.py Provenance revision-explorer panel, tests/test_revision_lab.py,
  smoke_browser.js u09 session, integration gates, state docs, Git checkpoint.
- Non-overlapping ownership; shared interface pinned in evidence/U09/contract.md
  BEFORE dispatch. Main reviews BOTH full diffs before integration.

## Gate log

- Gate 1 (prior state + remote): PASS — HEAD==remote==U08 peeled tag f3ba79c.
- Gate 2 (state + prompt + skills read): PASS — standing directive U04.1->U12;
  U09 prompt + checkpoint/data/statistics/interface/smoke skills read.
- Gate 3 (contract pinned before parallel work): PASS — evidence/U09/contract.md.
- Gate 4 (baseline preserved): PASS — 1485 passed, 1 warning, 50.37s before edits
  (evidence/U09/pytest-baseline.txt, exit 0).
- Gate 5 (B engine + independent offline pins): PASS — revisions.py 436 lines,
  pure (no streamlit/plotly/numpy/scipy; AST + source pinned); RevisionChain /
  VintagePoint fields + closed status precedence + REVISION_STATUSES +
  REVISION_CSV_HEADER (15 cols) match the contract; test_revisions.py 70 passed.
  Main independently re-ran the suite (70 passed) AND a fresh-interpreter offline
  cross-check of every acceptance pin (evidence/U09/synthetic-engine-pins.txt):
  +0.7 pp out-of-order, single-vintage unavailable (None, not 0), identical 0 pp,
  downward -0.7 pp, conflict flagged + vintage-ordered, bar==history, source_url
  retained, CSV header + 3 per-point rows. Reuses overview._diff/change_display/
  source_label/source_url + assembly._fmt_value/MISSING (never re-derived).
- Gate 5 (owned paths only): PASS — B revisions.py/test_revisions.py; A
  charts.py/labels.py/summary.py/test_revision_views.py; main dashboard.py/
  test_revision_lab.py/smoke_browser.js. Non-overlapping; main reviewed BOTH diffs.
- Gate 6 (focused new tests B+A): PASS — test_revisions.py 70 + test_revision_views.py
  35 = 105 new pure/view tests, all hand pins (synthetic, evidence_label="synthetic").
- Gate 7 (existing focused regressions + wiring): PASS — test_revision_lab.py 11
  AppTest wiring tests (multi-vintage +0.7 pp history==chart==CSV identity, single-
  vintage unavailable NOT zero, downward -0.7 / identical 0 bars, source links,
  preamble-first summary + no causal claim, cache neutrality request-counter, real
  no-multivintage honest state, gdp disjoint alternative, conflict flagged, empty
  guard, synthetic evidence travels). U07 guard test scoped to research-lab export
  keys (U09 adds a legitimate Provenance export rendered app-wide by AppTest; the
  research-lab "no export" invariant is preserved, NOT weakened — see decisions).
  Main fixed one wiring bug: display_name(prov_indicator) -> display_name(id, name)
  via indicator_by_id (the established dashboard pattern); no assertion touched.
- Gate 8 (full suite): PASS — 1601 passed, 1 warning, 63.17s, exit 0
  (evidence/U09/pytest-full.txt). 1485 baseline + 116 new U09 = 1601.
- Gate 9 (smoke module): PASS — python -m macropulse.smoke exit 0,
  {'status':'ok','data_mode':'database'} (evidence/U09/smoke-module.txt).
- Gate 10 (scoped ruff check+format): PASS — all 9 U09-changed files lint+format
  clean. Pre-existing RUF100 (tests/test_case_study.py:167-168) + 3 scripts/*.py
  findings are UNCHANGED since U08 (out of U09 scope; not touched).
- Gate 11 (S03 schemas 0-diff): PASS — git diff f3ba79c -- api/schemas.py empty.
- Gate 12 (api/ + frozen views 0-diff): PASS — api/ empty; pairing.py (U07) /
  regression.py (U08) / indexing.py (U06) empty. charts.py insertions-only except
  the 2 permitted import-line extensions (CALLOUT_Y / TITLE_LINE_CHARS / wrap_lines);
  DISPLAY_MODES / COMPARISON_VIEWS / scatter_chart / add_fit_line / __all__ literal
  byte-unchanged; revision_bar appended via __all__ +=. labels.py / summary.py pure
  appends + new import lines (no deletions).
- Gate 13 (secret scan): PASS — no secret patterns in U09 changes; .env.local
  git-ignored, never staged; no .env in git status.
- Gate 14 (browser smoke, real exit code): PASS — attempt 3 SMOKE_EXIT=0, SMOKE
  RESULT: PASS, 13 sessions all passed=true, u09RevisionFlow:true,
  briefingGenerationTriggered:false (Generate briefing NEVER clicked), u09-revision
  8 steps 56199ms 0 console/page errors 0 failed requests (evidence/U09/browser/
  smoke-run.log + smoke-report.json; receipt browser-smoke.txt). THREE attempts:
  (1) FAIL exit 1 "cpi history rows 12 != independent groups 66" — glide-data-grid
  VIRTUALIZES ROWS vertically (a 66-row grid paints ~12 at rest; findGridByHeaders
  scrolls HORIZONTALLY only). Confirmed via API (USA cpi 66 rows/66 periods/single
  vintage 2026-09-10) + /tmp/u09_grid_probe.js (ariaRowCount=67, atRest=13, vertical
  scroll collects only 46->60/66). FIX (STRENGTHENING, not weakening): row COUNT via
  the authoritative aria-rowcount (data rows + 1 header) + visible-row spot-check +
  comprehensive CSV per-period tie-out (every exported period == the independent API
  period set). Preserved smoke-run-attempt1.log + smoke-report-attempt1.json.
  (2) PASS exit 0 on the ariaRowCount+CSV harness; preserved smoke-run-attempt2.log +
  smoke-report-attempt2.json. (3) PASS exit 0 on the FINAL tree after the gate-15
  cosmetic fix below.
- Gate 15 (capture review): PASS — reviewed the u09 captures (the U04/U05 "passing
  assertion != passing screen" lesson). Attempt-2 review caught a COSMETIC DEFECT the
  assertions did not pin: on the real single-vintage / disjoint-vintage EMPTY revision
  bar, the multi-line unavailable note at CALLOUT_Y (yanchor=bottom, extending upward)
  COLLIDED with the chart title "Revisions — Consumer price inflation (USA)" (text on
  text). FIX: in charts.py revision_bar, when the figure is EMPTY (no OK bars) center
  the honest note in the plot area (x=0.5,y=0.5,center/middle) so it can never cross
  the title; the MIXED figure (OK bars present) keeps the CALLOUT_Y callout placement
  (pinned by test_revision_bar_unavailable_annotation_exact_text ann.y==CALLOUT_Y; not
  a reviewed browser screen). Insertions-only within revision_bar; frozen
  DISPLAY_MODES/COMPARISON_VIEWS/scatter_chart/add_fit_line/__all__ literal byte-
  unchanged; the only charts.py deletions remain the 2 permitted import-line
  extensions. NO assertion weakened (empty-figure tests pin text+count only; the
  mixed-figure CALLOUT_Y pin unchanged). Pre-fix colliding captures preserved
  (*-attempt2.png). Re-ran focused 46 (35 views + 11 wiring) + full 1601 + smoke +
  ruff + browser attempt 3 ALL GREEN on the final tree; re-reviewed the empty-bar
  capture — title clean, note centered, no collision; cpi unavailable honest
  (history "unavailable (single vintage)", Plotted 0 / Unavailable 66 named, info box,
  coverage explanation); gdp disjoint summary-first (Periods with >1 vintage: 0) +
  missing named; mobile 390x844 summary readable, no overflow.
- Gate 16 (in-browser API identity / cache neutrality): PASS — u09CacheNeutrality
  extraApiRequests=0 on a cpi re-select; u09TotalApiRequests=0 (the dashboard fetches
  SERVER-SIDE so the browser /observations counter is 0 — documented honestly, not
  overclaimed; the authoritative cache-neutrality proof is the AppTest request-counter
  test, U07/U08 pattern). CSV per-period identity ties every exported row to the
  independent full-pagination API (limit=500 + X-Total-Count + offset).
- Gate 17 (acceptance real + synthetic): PASS — REAL: cpi USA 66 groups / single
  vintage 2026-09-10 / nMulti=0 / historyAriaRowCount=67 / barTraces=0 (a single
  vintage shows UNAVAILABLE revision, NOT zero); gdp_real_growth two DISJOINT vintages
  (2026-09-01 2015-2025 n11; 2026-09-10 1960-2014 n55) shown as separate verified
  coverage spans, barTraces=0 (never a fabricated chain); CSV 66 rows / 66 distinct
  periods / exact 15-col header. SYNTHETIC (+0.7 pp out-of-order, single-vintage
  unavailable, identical 0, downward -0.7, conflict flagged) pinned by the isolated
  AppTest panel (evidence_label="synthetic") + the pure engine tests; full suite 1601.
- Gate 18 (evidence complete): PASS — evidence/U09/ (contract.md, design-notes.md,
  test-results.md 23-gate receipt, pytest-baseline.txt 1485, pytest-full.txt 1601,
  smoke-module.txt, ruff.txt, synthetic-engine-pins.txt, real-vintage-coverage.txt,
  previous-good-sha.txt f3ba79c, browser-smoke.txt, streamlit-8130.log, browser/
  captures + smoke-report.json + attempt1/attempt2 logs/reports/captures).
- Gate 19 (state docs): PASS — U09 acceptance entries appended to TASKS.md, STATUS.md,
  SESSION_STATE.md, docs/decisions.md, docs/CoBuildLog.md.
- Gate 20 (staged review): PASS — 171 files staged (15 source/test/docs + 156
  evidence/U09); 3242 insertions / 4 deletions in source. git diff --cached --check
  CLEAN on all source/test/docs; the only --check finding is one trailing-whitespace
  BLANK line in the verbatim Streamlit startup banner (streamlit-8130.log:16), the
  identical artifact in the committed U06/U07/U08 logs — preserved verbatim, not altered.
  The 4 source deletions reviewed line-by-line: charts.py 2 permitted import-line
  extensions (CALLOUT_Y / TITLE_LINE_CHARS+wrap_lines + the new OBSERVED_PERIODS_LIST_MAX
  import; frozen __all__ literal byte-unchanged; revision_bar via __all__ +=);
  test_research_lab.py 2 = the U07 guard scoped to research-lab keys (intent preserved,
  NOT weakened). 0-diff pins re-verified staged (schemas/api/pairing/regression/indexing
  all 0); no __pycache__/.pyc/.env staged; secret scan clean.
- Gates 21-23 (main-only commit/push/remote-verify + annotated tag/peeled-verify +
  post-push receipt): performed at the checkpoint (see test-results.md receipt).
  Streamlit :8130 RESTARTED with the final U09 dashboard before attempt 3. Incidental
  churn restored: a killed Streamlit appended "Stopping..." to the U08-committed
  evidence/U08/streamlit-8130.log; restored to its committed state so the U09 change set
  carries only U09-owned paths.
