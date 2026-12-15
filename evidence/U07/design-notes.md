# U07 — Research Lab and Alignment: design notes and gate log

RUN r20261215a · branch innovationlab-upgrade · strategy main + 2 subagents
(per the standing directive: "U07 main+2-3"; a 3rd only when independently
assignable — here the work splits cleanly into B pairing-engine + A frontend,
so main + 2).

## Gate 1 — prior state (2026-12-16)

Carried U06 post-push receipt (reported outside the U06 commit; re-verified here
against the starting HEAD):
- Previous good SHA / U07 rollback target: `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a`
  (U06 "U06: Indexed Comparison").
- `git rev-parse HEAD` == `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a`.
- `git ls-remote origin refs/heads/innovationlab-upgrade` ==
  `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` — BRANCH VERIFY OK.
- Tag `macropulse/r20261215a/U06`: tag object
  `e38465079dfc03240f1542a47fb6cdfaced16a6d`; peeled
  `refs/tags/macropulse/r20261215a/U06^{}` ==
  `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` — PEELED TAG VERIFY OK.
- U05 tag unmoved (peeled `03fc920d40b8c4d39256c2b284988183c15b4bac`).
- Working tree clean except the new untracked `evidence/U07/`.
- Baseline full suite BEFORE any edit: `evidence/U07/pytest-baseline.txt` —
  **1219 passed, 1 warning** (pre-existing StarletteDeprecationWarning), 36.45s.
  Matches the U06 accepted baseline; no regression carried in.
- Services: API :8000 HTTP 200; Streamlit :8130 HTTP 200 (running U06 code; MUST
  be restarted after view-module changes — Streamlit caches imported modules).

## Read-first completed

U07 prompt; skills checkpoint/statistics/data/interface/smoke (statistics:
define estimand/units/transform-order/sample-selection/uncertainty before
implementation; explicit time keys + documented minimum sample rules; hand-computed
fixtures; report exclusions + uncertainty incl. serial correlation; suppress
undefined estimates; never correlation as causality); GlobalEngineeringContract;
README; AuthoritativePlan; Architecture; DataGovernance; catalog.py;
metrics/transforms.py; views/charts.py; views/fetch.py; views/assembly.py
signatures; views/labels.py + summary.py structure; app/dashboard.py imports +
tab/fetch structure (all read this session).

## Design decisions (to be carried into docs/decisions.md at acceptance)

1. **U07 is the PAIRED SAMPLE + SCATTER only — no regression.** The objective is
   "an auditable paired sample and scatter plot"; the acceptance is "every scatter
   point maps to a unique auditable pair; the visible count matches exported rows."
   Regression coefficients / fit lines / causal claims belong to U08. The scatter
   shows association with an explicit association-not-causation + serial-correlation
   caveat (statistics skill); no estimate is presented as inference.
2. **Exact calendar keys, transform before pairing.** Positive k = X at t−k paired
   with Y at t. The X period is computed by the S08 tested calendar primitive
   `transforms._shift_months(t, -k*FREQUENCY_STEP_MONTHS[freq])` — NEVER a row-index
   shift across a gap. Transforms (level/yoy/pp_change) are applied to each series
   FIRST (reusing the S08 transform functions with their closed missing reasons +
   lineage), then pairing looks up the transformed X value at the EXACT calendar
   period. A missing month breaks the pair (the Feb-removed/March-lag-1 test).
3. **One common frequency or a documented aggregation.** Compatible frequencies
   pair directly. Incompatible frequencies render an explicit unavailable state
   naming both frequencies UNLESS a documented annual-mean aggregation is enabled
   (the real policy-rate monthly-vs-annual-cpi case): the higher-frequency series is
   aggregated to annual as the mean of its OBSERVED members (missing months never
   counted/filled), disclosed as aggregation="annual_mean" with the contributing
   member count on every pair/export row, evidence "real" only if all contributors
   real, quality "ungraded" (an aggregate is not individually graded — never
   fabricated). The aggregate is never presented as a raw observation.
4. **Unique auditable pairs + vintage policy.** One vintage per (country, period) =
   max vintage (deterministic), so duplicate vintages never create duplicate pairs;
   vintage_policy="latest" disclosed. A pair exists only when BOTH legs are observed;
   missing legs are EXCLUDED with a closed reason vocabulary (x_no_record/x_missing/
   y_no_record/y_missing/transform_missing/out_of_range/no_common_period), never
   zero-filled/interpolated. Every pair carries both legs' period/value/unit/vintage/
   evidence/quality + transforms + lag + frequency + mode + aggregation. The pairs
   CSV has exactly one row per point (visible count == exported rows).
5. **Within-country time series vs cross-sectional samples.** time_series pairs
   X(t−k)/Y(t) within one economy over a date range; cross_section pairs X(country,t)/
   Y(country,t) across economies at ONE common observed period (lag forced to 0,
   documented). The financial-inclusion preset is cross-sectional; Phillips/Okun/
   policy-rate are within-country time series.
6. **Presets explain unavailable series.** Phillips (unemployment vs cpi), Okun
   (gdp growth vs pp-change in unemployment), policy rate (monthly USA policy vs
   annual cpi — the documented-aggregation case), financial inclusion (internet vs
   account cross-section). Each preset names its estimand and the association-not-
   causation boundary; unavailable series (e.g. policy rate outside USA) are named.
7. **Scatter is an EXCLUDED chart type** (U04.1/U05 policy): no display modes, no
   episode bands. Raw paired values, entity colors, full-pair provenance on hover.
8. **Cache neutrality.** Transform/lag/mode/aggregation/date-range are pure
   client-side computations over already-fetched raw observations → NOT cache-key
   dimensions → zero extra API requests on their change (request-counter AppTest).
9. **Text summary first** (U02): pair_text_summary is component-free and renders
   before the scatter; controls render with the control block first.

## Execution strategy — main + 2 (genuine parallelism, pinned contract)

Contract: `evidence/U07/contract.md` (pinned BEFORE dispatch).
- Subagent B ("u07-pairing"): NEW pure views/pairing.py (calendar-lag pairing engine
  reusing the S08 calendar primitive + transforms; vintage policy; frequency
  compatibility + documented annual-mean aggregation; presets; pairs CSV export;
  exclusions) + NEW tests/test_pairing.py (hand-computed fixtures incl. Feb-removed
  monthly lag-1 March-loses-pair, k=0, duplicate vintages, invalid lag, incompatible
  frequency, empty intersection; eligibility/partition; export header). NO Git.
- Subagent A ("u07-scatter"): APPEND views/charts.py scatter_chart (excluded type),
  APPEND views/labels.py + views/summary.py (pairing notes/caption/summary),
  NEW tests/test_pairing_views.py (figure pins + exact-string pins). NO Git.
- Main: app/dashboard.py Research lab tab wiring, NEW tests/test_research_lab.py
  (AppTest + request-counter + visible-count==export-rows), scripts/smoke_browser.js
  u07 session, integration gates, state docs, Git checkpoint (main only).
- Non-overlapping file ownership; main reviews BOTH full diffs before integration.

## Gate log

- Gate 1 (prior state + baseline): PASS — see above.
- Gate 2 (state + prompt + skills read): PASS — standing directive (U04.1→U12
  sequential, main-only Git, adaptive multi-agent), U07 prompt objective + acceptance
  read; SESSION_STATE/TASKS/STATUS carried forward.
- Gate 3 (design contract pinned before parallel work): PASS —
  evidence/U07/contract.md pinned BEFORE dispatch; non-overlapping ownership.
- Gate 4 (baseline preserved): PASS — 1219 passed before any edit
  (pytest-baseline.txt); previous good SHA 2a62f5c5… recorded.
- Gate 5 (owned-paths-only): PASS — B owned pairing.py + test_pairing.py; A owned
  charts/labels/summary appends + test_pairing_views.py; main owned dashboard.py +
  test_research_lab.py + smoke_browser.js + the 3 adapted existing test files +
  evidence + Git. No overlap; neither subagent touched Git.
- Gate 6 (focused new tests): PASS — 162 new (B test_pairing.py 119, A
  test_pairing_views.py 29, main test_research_lab.py 14); pytest-focused.txt.
- Gate 7 (existing focused regressions): PASS — A's nine charts/labels/summary
  importers + test_pairing_views = 503 passed; B's existing importers re-run; the
  five page-global assertions adapted for the 6th tab keep their exact intent
  (contract-review.md §"Existing-test adaptations"), none weakened.
- Gate 8 (full suite): PASS — 1381 passed, 1 pre-existing warning, 47.97s
  (pytest-full.txt); 1219 U06 + 162 new; combined pre-wiring baseline 1367.
- Gate 9 (smoke module): PASS — `python -m macropulse.smoke` exit 0
  {'status':'ok','data_mode':'database'} (smoke-module.txt).
- Gate 10 (scoped ruff): PASS — check + format --check clean on 11 files.
- Gate 11 (schemas pin 0-diff): PASS — git diff src/macropulse/api/schemas.py empty.
- Gate 12 (API layer 0-diff): PASS — git diff src/macropulse/api/ empty.
- Gate 13 (secret scan): PASS — diff + new files clean; .env.local git-ignored,
  never staged; "Generate briefing" NEVER clicked.
- Gate 14 (browser smoke, real exit code): PASS — exit 0, ELEVEN sessions,
  u07-research-lab 10 steps, 0 console/page errors, 0 failed requests
  (browser-smoke.txt, browser-smoke-exit.txt, browser/smoke-report.json).
- Gate 15 (capture review): PASS — main reviewed summary-first (preamble embedded,
  full-precision bullets, USA @2024 hand pin, association-not-causation + serial-
  correlation caveat), PAIRING_NOTE/LAG_NOTE verbatim, pair_caption, markers-only
  scatter (no fit/bands), full-precision pairs table, reversed-window warning + no
  chart, policy incompatible info + aggregation checkbox + no chart, FI cross-
  section multi-legend, mobile 390x844 no overflow. No visual defect.
- Gate 16 (in-browser API identity): PASS — assertScatterIdentity per preset
  (x/y/customdata 9-col/hovertext full repr/showlegend/no shapes) vs the independent
  full-pagination JS expectation (fsum mirror); acceptance visible==CSV==table.
- Gate 17 (acceptance real + isolated synthetic): PASS — real Phillips 34 / lag1 33
  / Okun 34 / policy-agg 65 / FI 10@2024 hand pins; isolated synthetic AppTest panel
  (evidence_label="synthetic") for the wiring + guard + zero-pair states.
- Gate 18 (evidence complete): PASS — contract.md, contract-review.md,
  design-notes.md, test-results.md (23-gate receipt), previous-good-sha.txt,
  pytest-baseline/focused/full.txt, smoke-module.txt, real-data-pins.txt,
  browser-expectation-notes.md, browser-smoke.txt + attempt2 log + exit marker,
  streamlit-8130.log, browser/ captures + smoke-report.json.
- Gate 19 (state docs): PASS — TASKS.md, STATUS.md, SESSION_STATE.md,
  docs/decisions.md, docs/CoBuildLog.md (append-only) updated.
- Gate 20 (staged review): PASS — explicit paths staged; no .env.local; no secrets.
- Gates 21–22 (commit+push+branch verify; tag+push+peeled verify): recorded in the
  post-push receipt (test-results.md §Gate receipt) — main-only Git.
- Gate 23 (post-push receipt outside the commit): PASS — reported after push.

## Browser-harness fixes (this Streamlit 1.68 build) — NO assertion weakened

Three diagnosed attempts, preserved (attempt-2 log: browser-smoke-attempt2.txt):
1. Attempt 1 FAIL — "Research lab summary does not embed the preamble": Playwright
   `hasText` is CASE-INSENSITIVE, so `.filter({hasText:"Paired sample"})` matched the
   tab HEADER markdown "Research lab — paired sample and scatter" before the summary
   body. Fixed with a DOUBLE filter (preamble AND "Paired sample"); the assertion
   still requires the preamble + "34 pairs" in the summary body (strength preserved).
2. Attempt 2 FAIL — `setPairWindow` locator.click timeout on option "2024-01-01":
   the react-aria selectbox listbox VIRTUALIZES long option lists — the served Y grid
   spans 66 periods (1960–2025, 67 options with "(full range)") but only ~11 render
   at a time, so a far-down date is NOT in the DOM. Probed live (/tmp/u07_window_probe.js,
   /tmp/u07_step6_probe.js): typing the exact value into the searchable combobox
   filters the list to the target. Fixed setPairWindow to type-to-filter then click
   the exact option; the selected-value + reversed-window-warning + reset-to-34
   assertions are unchanged. (The u06 base helper only ever clicked early-list bases
   2011/2014, so it never hit virtualization.)
3. Attempt 3 PASS exit 0 — all eleven sessions.

Cleanup: removed the unused `setPairMode` helper (dead code — mode is exercised via
the FI cross-section preset + the default time-series + the AppTest wiring tests) and
REPURPOSED its pinned `PAIR_MODE_LABELS` constant into a real step-1 assertion (the
Sample-mode radio offers EXACTLY the two pinned labels, default time series) — a
STRENGTHENING, not a removal of coverage. `node --check` clean.

Cache-neutrality note (honest): the dashboard fetches the API SERVER-SIDE, so the
browser-side `/observations` request counter is 0 throughout the u07 session
(u07TotalApiRequests=0) — the browser counter cannot observe server-side fetches.
Cache neutrality (mode/economy/transform/lag/window/aggregation are NOT cache-key
dimensions; only an X/Y indicator change fetches) is authoritatively proven by the
AppTest request-counter test in tests/test_research_lab.py (part of the 1381), which
spies on the actual fetch calls. The browser step-2 `apiRequests===reqBeforeLag`
check is a secondary consistency check (0===0), not the proof.