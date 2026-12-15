# U07 — Research Lab and Alignment: test results and acceptance

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · strategy main + 2
subagents (B pairing-engine, A frontend; a 3rd only when independently assignable —
the work splits cleanly into two, so main + 2). Objective: "Build an auditable paired
sample and scatter plot." Acceptance: "Every scatter point maps to a unique auditable
pair. The visible count matches exported rows." U07 is paired sample + scatter ONLY —
NO regression / fit line / causal claim (U08 owns those).

## Baseline (before any edit)

`pytest-baseline.txt`: **1219 passed, 1 warning** (the pre-existing third-party
StarletteDeprecationWarning), 36.45s — the accepted U06 baseline, no regression
carried in. Previous good SHA / U07 rollback target
`2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` (U06); remote branch + peeled U06 tag
re-verified at gate 1 (design-notes.md). Pinned S03 `api/schemas.py` and the whole API
layer 0 diff; no data change.

## Implementation (contract-first parallelism)

`contract.md` pinned BEFORE dispatch with non-overlapping file ownership:
- Subagent B ("u07-pairing"): NEW pure `src/macropulse/views/pairing.py` (810 lines;
  calendar-exact lag pairing reusing the S08 `transforms._shift_months` primitive +
  the S08 transform functions; max-vintage resolution BEFORE aggregation/pairing;
  transform BEFORE pairing on exact period keys; frequency compatibility + the
  documented annual-mean aggregation bridge; closed 7-reason exclusion vocabulary;
  4 presets; 21-column pairs CSV; matrix/exclusion rows) + NEW `tests/test_pairing.py`
  (119 tests). NO Git.
- Subagent A ("u07-scatter"): APPEND `views/charts.py` `scatter_chart` (markers-only
  EXCLUDED type — no display modes, no episode bands, no fit line); APPEND
  `views/labels.py` (PAIRING_NOTE/LAG_NOTE/CROSS_SECTION_NOTE/pair_caption/
  frequency_incompatibility_message/aggregation_note/empty_pair_message) +
  `views/summary.py` (`pair_text_summary`, component-free, EMBEDS SUMMARY_PREAMBLE as
  its first line) + NEW `tests/test_pairing_views.py` (29 tests). NO Git.
- Main: `app/dashboard.py` Research lab tab wiring (6th tab; the original five keep
  exact labels/keys/state/order), NEW `tests/test_research_lab.py` (14 AppTest wiring
  tests over an isolated synthetic panel + request-counter cache neutrality +
  visible-count==exported-rows acceptance), `scripts/smoke_browser.js` u07 session +
  6-tab refactor, the five existing-test adaptations, integration gates, state docs,
  Git checkpoint (main only).

Main reviewed BOTH subagents' FULL diffs against the contract before integration
(`contract-review.md`): both REVIEW PASS; cross-checks (label consistency, aggregation
summation = CPython compensated builtin sum == math.fsum, verified bit-for-bit by the
independent JS fsum mirror across all 73 policy years) PASS. Combined pre-wiring
baseline **1367 passed** (1219 + 29 A + 119 B). Two integration bugs found by the
wiring tests and FIXED (not by weakening any assertion): `can_pair` stayed False when
aggregation bridged incompatible frequencies → `compatible or aggregation is not
None`; `st.dataframe([])` rendered a column-less frame → empty tables pass
`{k: [] for k in columns}`.

## Test results (actual output)

- Focused NEW (`pytest-focused.txt`): `test_pairing.py` **119 passed** (0.13s),
  `test_pairing_views.py` **29 passed** (0.19s), `test_research_lab.py` **14 passed**
  (6.37s); combined **162 passed** (6.59s).
- Existing focused regressions: A's nine charts/labels/summary importers +
  test_pairing_views = **503 passed**; B's existing importers re-run; the five
  page-global assertions adapted for the 6th tab keep their exact intent
  (contract-review.md), none weakened.
- Full suite (`pytest-full.txt`): **1381 passed, 1 warning in 47.97s** (1219 U06 +
  162 new; the same pre-existing StarletteDeprecationWarning), ZERO regressions.
- Smoke module (`smoke-module.txt`): `python -m macropulse.smoke` exit 0
  `{'status':'ok','data_mode':'database'}` (the gate is the MODULE, not a pytest
  marker).
- Scoped ruff: check + format --check clean on 11 files.
- Pinned `api/schemas.py` 0 diff; whole `src/macropulse/api/` 0 diff.
- Secret scan clean (diff + new files); `.env.local` git-ignored, never staged;
  "Generate briefing" NEVER clicked.

## Acceptance on REAL data (reproducible pair pins)

Independently queried via full-pagination API (limit=500 + X-Total-Count + offset),
reproduced EXACTLY in B's tests AND the browser session's independent JS expectation
(`real-data-pins.txt`, `browser-expectation-notes.md`):
- Phillips (unemployment_rate X / cpi_inflation Y, USA, time_series, lag 0, level/level):
  **34 pairs**, matched Y 1991-01-01…2024-01-01; hand @2024 X=4.022 Y=2.94952520485207,
  vintages 2026-09-10, evidence real, quality ungraded. ACCEPTANCE: visible scatter 34
  == pairs-table aria-rowcount 35 (34 data + 1 header) == CSV data rows 34; exact
  21-column header; filename macropulse-pairs-unemployment_rate-cpi_inflation.csv.
- Lag 1 (calendar-exact): **33 pairs**, first pair Y=1992-01-01 / X=1991-01-01
  (X=6.8, Y=3.02881967814969); CSV 33; cache-neutral.
- Okun (gdp_real_growth X / unemployment_rate Y pp_change, USA): **34 pairs**; hand
  @2025 X=2.16138195623856 Y=0.17600000000000016 (x_vintage 2026-09-01); CSV 34.
- Policy rate (policy_rate X monthly / cpi_inflation Y annual, USA): incompatible-
  frequency guard (no chart/export, names both indicators + frequencies + the rule);
  documented annual-mean bridge → **65 pairs** 1960–2024; hand @2024
  X=5.1433333333333335 (n=12, all_real=True, quality ungraded) Y=2.94952520485207;
  @1960 X=3.2158333333333338 (n=12); CSV 65 carries "annual_mean".
- Financial inclusion (internet_users_pct X / account_ownership_pct Y, cross_section,
  10 economies): **10 pairs @2024-01-01**, no exclusions; multi-country legend; USA
  X=94.69380188 Y=97.0230983290589; CSV 10.
- Reversed Y window (start 2024 / end 1991): honest warning "The Y window start is
  after its end - no pairs are drawn…", NO chart; reset to (full range) restores 34.

## Isolated synthetic fixtures (documented)

`tests/test_research_lab.py` wires an ISOLATED SYNTHETIC panel (every row
`evidence_label="synthetic"`, real catalog indicator ids; the module does NOT import
`build_pair_sample`). Every expectation is a HAND-DERIVED constant confirmed offline
against the engine (/tmp/u07_panel_check.py), never read back from the wiring: default
Phillips 6 pairs + summary-first + acceptance (visible==table==CSV==6); lag-1 5 pairs
exact calendar; cache neutrality (request-counter); incompatible guard; annual-mean 2
pairs (4.065/5.065, n=12 disclosed); cross-section 5 pairs @2024; zero-pair window
honest state (header-only CSV, 7 exclusions); Okun pp_change hand pin; policy preset
auto-aggregation; Phillips restore; synthetic evidence travels never laundered. B's
119 tests likewise use only `evidence_label="synthetic"` fixtures (no live API calls);
the all-real→"real" aggregation branch is exercised on LIVE data (policy preset), the
synthetic→"excluded" complement offline (never laundered into real).

## Browser-harness fixes (this Streamlit 1.68 build) — NO assertion weakened

Three diagnosed attempts (design-notes.md §"Browser-harness fixes"; attempt-2 log
preserved as browser-smoke-attempt2.txt): (1) the summary preamble filter matched the
case-insensitive tab HEADER → double filter (preamble AND "Paired sample"), strength
preserved; (2) `setPairWindow` timed out clicking "2024-01-01" because the react-aria
listbox VIRTUALIZES the 67-option Y-window list (~11 render) → type-to-filter into the
searchable combobox then click the exact option (selected-value + warning + reset
assertions unchanged); (3) PASS. Removed the dead `setPairMode` helper and repurposed
its `PAIR_MODE_LABELS` into a real step-1 mode-vocabulary assertion (a strengthening).
Cache neutrality is authoritatively proven by the AppTest request-counter test (the
dashboard fetches server-side, so the browser `/observations` counter is 0 —
documented honestly, not overclaimed).

## Browser smoke (gates 14–16) — PASS

`browser-smoke.txt` / `browser-smoke-exit.txt`: **exit 0**, ELEVEN sessions (the ten
U06 sessions unchanged as regression + NEW u07-research-lab 10 steps:
phillips-default-34-summary-first-acceptance, calendar-exact-lag1-33-cache-neutral,
okun-pp-change-34-hand-pin, policy-incompatible-guard+annual-mean-65-fsum-pins,
financial-inclusion-cross-section-10-at-2024, reversed-window-honest-state+reset,
mobile-research-lab-no-overflow, briefing-button-visible, all-tabs-revisited-briefing-
inspected-only). `browser/smoke-report.json`: passed=True, u07ResearchLabFlow=True,
u03/u04/u041/u05/u06 flows True, briefingGenerationTriggered=False; u07 session 0
console/page errors, 0 failed requests. (asset-block's 23 console errors + 1 failed
request are the EXPECTED plotly-asset-block fault.) In-browser API identity
(assertScatterIdentity: x/y/customdata 9-col/hovertext full repr/showlegend/no shapes)
vs the independent full-pagination JS expectation; acceptance visible==CSV==table.
Main's CAPTURE REVIEW (gate 15): summary-first (preamble embedded, full-precision
bullets, USA @2024 hand pin, association-not-causation + serial-correlation caveat),
PAIRING_NOTE/LAG_NOTE verbatim, pair_caption, markers-only scatter (no fit/bands),
full-precision pairs table, reversed-window warning + no chart, policy incompatible
info + aggregation checkbox + no chart, FI cross-section multi-legend, mobile 390x844
no overflow — no visual defect (supplementary summary-first capture added).

## Gate receipt (U07)

1 prior-state/remote verified · 2 state+prompt+skills read · 3 design contract pinned
before parallel work · 4 baseline preserved (1219) · 5 owned-paths-only implementation ·
6 focused new tests (162: 119 B + 29 A + 14 main) · 7 existing focused regressions
(503 A importers; five adaptations intent-preserved) · 8 full suite 1381 · 9 smoke
module · 10 scoped ruff (11 files) · 11 schemas pin 0-diff · 12 API layer 0-diff ·
13 secret scan · 14 browser smoke PASS (exit 0, 11 sessions, u07ResearchLabFlow) ·
15 capture review PASS · 16 in-browser API identity PASS · 17 acceptance on real data
(34/33/34/65/10 hand pins) + isolated synthetic fixtures · 18 evidence complete PASS ·
19 state docs updated PASS · 20 staged review · 21 commit+push+remote branch verify ·
22 annotated tag+push+peeled verify · 23 post-push receipt. (Gates 20–23 are the Git
checkpoint; the post-push receipt is reported OUTSIDE the tested commit and carried
into U08 gate-1.) Rollback target `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` (U06);
tag `macropulse/r20261215a/U07`.