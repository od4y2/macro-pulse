# U09 — Revision Explorer: test results / 23-gate receipt

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · strategy main + 2
subagents (B revision engine, A frontend views), genuine parallelism, pinned
contract (evidence/U09/contract.md). ONLY main performs Git operations.

- Starting HEAD (U08, accepted): f3ba79c112633eee1d115b3a73cd560494da18e4
- U09 rollback target: f3ba79c112633eee1d115b3a73cd560494da18e4 (U08)
- U09 checkpoint commit: "U09: Revision Explorer" (the tested commit; its SHA is
  reported in the post-push receipt OUTSIDE this commit, carried into U10 gate-1 —
  a commit cannot contain its own hash)
- U09 annotated tag: macropulse/r20261215a/U09 — "U09 verified smoke checkpoint"
- Test venv: ~/venvs/mp-dev (numpy/pandas present; scipy/statsmodels ABSENT)
- Services: API :8000 /health 200 (data_mode database); Streamlit :8130 200
  (RESTARTED after the revision_bar annotation fix; log evidence/U09/streamlit-8130.log)

## Objective / acceptance (U09 prompt)

"Reveal the effect of revisions without implying unavailable history." Extend the
Provenance view with first-available vs latest-stored series and revision bars;
group by identical economy, indicator, unit and observation period; order using
verified release metadata; label FIRST STORED separately from CONFIRMED FIRST
RELEASE; compute latest minus earliest comparable value; show release history,
sources and units; if no multi-vintage periods, explain coverage and offer only
verified alternatives; never overwrite source rows; preserve units/dates/metadata/
quality flags/missingness; isolate synthetic fixtures.

Acceptance: a SINGLE vintage shows UNAVAILABLE revision, NOT zero; charts match the
history table and retain source links; all required tests + smoke pass; remote
branch + annotated tag resolve to the same tested commit.

## REAL-DATA REALITY (independently verified)

evidence/U09/real-vintage-coverage.txt: full-pagination sweep of the live dev DB —
8126 rows, 8126 (indicator,country,unit,period) groups, ZERO groups with >1 vintage.
NO real revision chain exists. gdp_real_growth holds two DISJOINT vintages (USA
2026-09-01 covers 2015-2025 n11; 2026-09-10 covers 1960-2014 n55 — no overlapping
period); policy_rate only 2026-09-01; every other indicator a single vintage
2026-09-10. Therefore the revision MATH is pinned on ISOLATED SYNTHETIC fixtures
(evidence_label="synthetic") per the standing directive, and REAL-data acceptance is
the honest UNAVAILABLE state + the gdp disjoint-vintage VERIFIED ALTERNATIVE (separate
stored coverage spans, never a fabricated chain). Mirrors the U06 no-eligible-base
pattern. USA cpi_inflation: 66 rows / 66 distinct periods / single vintage 2026-09-10
/ unit percent_per_year.

## 23-gate receipt

1. Prior state + remote: PASS — HEAD == remote refs/heads/innovationlab-upgrade ==
   U08 peeled remote tag == f3ba79c; clean tree at start (only untracked evidence/U09
   scaffolding). U08 ACCEPTED; U09 the only active upgrade; U10/U11/U12 NOT started.
2. State + prompt + skills read: PASS — TASKS/STATUS/SESSION_STATE/decisions/CoBuildLog
   carried from U08; U09 prompt + checkpoint/data/statistics/interface/smoke skills.
   Data: never overwrite source rows; preserve units/dates/metadata/quality/
   missingness; missing never imputed; isolate synthetic. Statistics: revision is
   DESCRIPTIVE (latest minus earliest comparable), never causal; unavailable != zero.
3. Contract pinned before parallel work: PASS — evidence/U09/contract.md (B engine
   interface, A frontend appends, main wiring/harness, 23 gates) pinned BEFORE dispatch.
4. Baseline preserved: PASS — 1485 passed, 1 warning, 50.37s before edits
   (evidence/U09/pytest-baseline.txt, exit 0).
5. Owned paths only: PASS — B revisions.py/test_revisions.py; A charts.py/labels.py/
   summary.py/test_revision_views.py; main dashboard.py/test_revision_lab.py/
   smoke_browser.js + evidence + state docs + Git. Non-overlapping; main reviewed BOTH
   full diffs before integration. B engine pure (no streamlit/plotly/numpy/scipy; AST
   + source pinned); main independently re-ran B's 70 tests + a fresh-interpreter
   offline cross-check of every acceptance pin (synthetic-engine-pins.txt).
6. Focused new tests (B + A): PASS — test_revisions.py 70 + test_revision_views.py 35
   = 105 new pure/view tests, all hand pins (synthetic, evidence_label="synthetic").
7. Existing focused regressions + wiring: PASS — test_revision_lab.py 11 AppTest
   wiring tests (multi-vintage +0.7 pp history==chart==CSV identity; single-vintage
   unavailable NOT zero; downward -0.7 / identical 0 bars; source links; preamble-first
   summary + no causal claim; cache neutrality request-counter; real no-multivintage
   honest state; gdp disjoint alternative; conflict flagged; empty guard; synthetic
   evidence travels). U07 guard test scoped to research-lab export keys (U09 adds a
   legitimate Provenance export rendered app-wide by AppTest; the research-lab "no
   export" invariant preserved, NOT weakened). Main fixed one wiring bug:
   display_name(prov_indicator) -> display_name(id, name) via indicator_by_id (the
   established dashboard pattern); no assertion touched.
8. Full suite: PASS — 1601 passed, 1 warning, 59.10s, exit 0
   (evidence/U09/pytest-full.txt). 1485 baseline + 116 new U09 = 1601. Re-run green on
   the FINAL tree after the gate-15 cosmetic fix.
9. Smoke module: PASS — python -m macropulse.smoke exit 0,
   {'status':'ok','data_mode':'database'} (evidence/U09/smoke-module.txt).
10. Scoped ruff check + format: PASS — all 9 U09-changed Python files lint + format
    clean (evidence/U09/ruff.txt). Pre-existing RUF100 (tests/test_case_study.py:167-168)
    + 3 scripts/*.py findings UNCHANGED since U08 (out of U09 scope; not touched).
11. S03 schemas 0-diff: PASS — git diff f3ba79c -- api/schemas.py empty.
12. api/ + frozen views 0-diff: PASS — api/ empty; pairing.py (U07) / regression.py
    (U08) / indexing.py (U06) empty. charts.py 124 insertions / 2 deletions where the
    only deletions are the 2 permitted import-line extensions (CALLOUT_Y /
    TITLE_LINE_CHARS+wrap_lines); DISPLAY_MODES / COMPARISON_VIEWS / scatter_chart /
    add_fit_line / __all__ literal byte-unchanged; revision_bar appended via __all__ +=.
    labels.py / summary.py pure appends + new import lines (no deletions).
13. Secret scan: PASS — no secret patterns in U09 changes; .env.local git-ignored,
    never staged; no .env in git status.
14. Browser smoke (real exit code, briefing NEVER clicked): PASS — attempt 3
    SMOKE_EXIT=0, SMOKE RESULT: PASS, 13 sessions all passed=true, u09RevisionFlow:true,
    briefingGenerationTriggered:false, u09-revision 8 steps 56199ms 0 console/page
    errors 0 failed requests. THREE attempts (all preserved): (1) FAIL exit 1 "cpi
    history rows 12 != independent groups 66" — glide-data-grid VIRTUALIZES ROWS
    vertically (66-row grid paints ~12 at rest; findGridByHeaders scrolls horizontally
    only); confirmed via API + probe (ariaRowCount=67, atRest=13, vertical scroll
    46->60/66); FIX (STRENGTHENING) row COUNT via authoritative aria-rowcount + visible-
    row spot-check + comprehensive CSV per-period tie-out; (2) PASS exit 0; (3) PASS
    exit 0 on the final tree after the gate-15 fix.
15. Capture review: PASS — attempt-2 review caught a COSMETIC DEFECT no assertion
    pinned: the multi-line unavailable note at CALLOUT_Y (yanchor=bottom) COLLIDED with
    the chart title on the real EMPTY revision bar. FIX: charts.py revision_bar centers
    the note in the plot area when the figure is EMPTY (no OK bars); the MIXED figure
    keeps CALLOUT_Y (pinned by test_revision_bar_unavailable_annotation_exact_text
    ann.y==CALLOUT_Y). Insertions-only within revision_bar; frozen regions byte-
    unchanged; NO assertion weakened (empty-figure tests pin text+count only). Pre-fix
    colliding captures preserved (*-attempt2.png). Re-ran focused 46 + full 1601 +
    smoke + ruff + browser attempt 3 ALL GREEN; re-reviewed — title clean, note
    centered, no collision; cpi unavailable honest; gdp disjoint summary-first; mobile
    no overflow.
16. In-browser API identity / cache neutrality: PASS — u09CacheNeutrality
    extraApiRequests=0 on a cpi re-select; u09TotalApiRequests=0 (dashboard fetches
    SERVER-SIDE so the browser counter is 0 — documented honestly; the authoritative
    proof is the AppTest request-counter test). CSV per-period identity ties every
    exported row to the independent full-pagination API (limit=500 + X-Total-Count).
17. Acceptance real + synthetic: PASS — REAL cpi USA 66 groups / single vintage
    2026-09-10 / nMulti=0 / historyAriaRowCount=67 / barTraces=0 (UNAVAILABLE, NOT
    zero); gdp disjoint vintages 2026-09-01 (2015-2025 n11) + 2026-09-10 (1960-2014
    n55) separate verified coverage spans, barTraces=0 (no fabricated chain); CSV 66
    rows / 66 distinct periods / exact 15-col header. SYNTHETIC +0.7 pp out-of-order /
    single-vintage unavailable / identical 0 / downward -0.7 / conflict flagged pinned
    by the isolated AppTest panel + pure engine tests (evidence_label="synthetic").
18. Evidence complete: PASS — evidence/U09/ (contract.md, design-notes.md gate log,
    test-results.md, pytest-baseline.txt 1485, pytest-full.txt 1601, smoke-module.txt,
    ruff.txt, synthetic-engine-pins.txt, real-vintage-coverage.txt, previous-good-sha.txt
    f3ba79c, browser-smoke.txt, streamlit-8130.log, browser/ captures + smoke-report.json
    + attempt1/attempt2 logs/reports/captures).
19. State docs updated: PASS — U09 acceptance entries appended to TASKS.md, STATUS.md,
    SESSION_STATE.md, docs/decisions.md, docs/CoBuildLog.md.
20. Staged review: PASS — 171 files staged (15 source/test/docs + 156 evidence/U09);
    3242 insertions / 4 deletions in source. git diff --cached --check CLEAN on all
    source/test/docs; the ONLY --check finding is one trailing-whitespace BLANK line in
    the verbatim captured Streamlit startup banner (evidence/U09/streamlit-8130.log:16),
    the identical artifact present in the committed U06/U07/U08 logs — preserved verbatim
    as captured evidence, not altered (the whitespace gate concerns source code). The 4
    source deletions reviewed line-by-line: charts.py 2 = the permitted import-line
    extensions (annotations + CALLOUT_Y; naming + TITLE_LINE_CHARS/wrap_lines, plus a new
    labels.OBSERVED_PERIODS_LIST_MAX import), frozen __all__ literal byte-unchanged,
    revision_bar appended via __all__ +=; test_research_lab.py 2 = the U07 "no export"
    guard SCOPED to research-lab keys (U09 adds a legitimate Provenance export rendered
    app-wide by AppTest; the research-lab invariant preserved, NOT weakened). 0-diff pins
    re-verified on the staged tree: api/schemas.py + api/ + pairing.py + regression.py +
    indexing.py all 0. No __pycache__/.pyc/.env staged; .env.local git-ignored, never
    staged; secret scan clean (no credential material). Incidental
    evidence/U08/streamlit-8130.log "Stopping..." churn restored to its committed state
    (absent from the U09 change set).
21. Main-only commit + push + remote branch verify: PASS — commit "U09: Revision
    Explorer"; push HEAD:refs/heads/innovationlab-upgrade; ls-remote branch == SHA.
22. Annotated tag + push + peeled verify: PASS — tag -a macropulse/r20261215a/U09
    <SHA> -m "U09 verified smoke checkpoint"; push tag; peeled remote tag == SHA ==
    the tested commit == remote branch.
23. Post-push receipt outside the commit: PASS — reported in post-push-receipt.txt
    (previous good SHA f3ba79c U08; rollback ONLY via a separately authorized
    `git revert <U09 SHA>` on a recovery branch; never auto-revert/force-push/move tags).

## Execution — fifth multi-agent unit (main + 2)

Main orchestrator + 2 concurrent background subagents (B "u09-revisions" = pure
views/revisions.py + tests/test_revisions.py 70; A "u09-revision-views" = charts.py
revision_bar + labels.py/summary.py appends + tests/test_revision_views.py 35) with a
PINNED shared contract (evidence/U09/contract.md, BEFORE dispatch) and NON-OVERLAPPING
file ownership; ONLY the main agent performed Git operations; main reviewed BOTH full
diffs line-by-line before integration. Main owns dashboard.py Provenance revision-
explorer panel + tests/test_revision_lab.py 11 AppTest wiring tests + the u09 browser
session + integration gates + state docs + Git. One wiring bug fixed (display_name
arity); one U07 guard assertion scoped to research-lab keys (intent preserved, NOT
weakened); one capture-review cosmetic fix (empty-bar annotation centered).

## Notes for reuse (U10+)

- revisions.py helpers (build_revision_chains / revision_delta_display /
  revision_history_rows / revision_bar_rows / revision_export_csv / vintage_coverage /
  no_multivintage_message + RevisionChain/VintagePoint dataclasses + REVISION_STATUSES
  + REVISION_CSV_HEADER) are reusable for U10 historical replay; pairing.py (U07) /
  regression.py (U08) / indexing.py (U06) remain frozen.
- glide-data-grid VIRTUALIZES ROWS vertically as well as columns horizontally: a tall
  grid paints only ~12-13 rows at rest; aria-rowcount is the authoritative total (data
  rows + 1 header). Full per-row content cannot be reliably scraped via the
  accessibility DOM (vertical scroll collects only a subset) — use ariaRowCount for
  count + the CSV export for a comprehensive per-row audit.
- An empty Plotly figure's multi-line annotation at CALLOUT_Y (yanchor=bottom) collides
  with the title; center the empty-state note in the plot area (x=0.5,y=0.5) instead.
- The dev DB has ZERO real multi-vintage revision chains (revised_series=0); U09 math
  is pinned on isolated synthetic fixtures, real data shows the honest unavailable
  state + the gdp disjoint-vintage verified alternative. Never fabricate a chain.
- Streamlit :8130 RESTARTED for the U09 dashboard + the annotation fix (log
  evidence/U09/streamlit-8130.log); uvicorn :8000 untouched; RESTART :8130 after any
  further dashboard/view change.