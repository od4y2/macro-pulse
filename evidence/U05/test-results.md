# U05 — Comparison Controls and Charts: test results (append-only)

Run r20261215a · branch innovationlab-upgrade · remote origin ·
starting SHA / rollback target `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2`
(U04.1, tag `macropulse/r20261215a/U04.1`).

## Gate 1 — prior-state verification (re-verified at resume, 2026-12-16)

- `git rev-parse HEAD` == `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2`.
- `git ls-remote origin refs/heads/innovationlab-upgrade` ==
  `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2`.
- `git ls-remote origin refs/tags/macropulse/r20261215a/U04.1^{}` (peeled) ==
  `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2` (tag object
  `4b9ead61c9c660e5e8af8c203b71940c21aba22a`).
- Tree clean except untracked `evidence/U05/` (the interrupted session had
  completed gate 1 + the pinned design contract only — no code changes).
- `GET http://127.0.0.1:8000/health` == `{"status":"ok","data_mode":"database"}`;
  `GET http://127.0.0.1:8130` == HTTP 200.

## Phase 1 — subagent B (data/economics), completed 2026-12-16

Real parallel execution per the standing directive (main + 2 subagents,
non-overlapping file ownership; only main performs Git operations).
B's completion report, relayed verbatim in substance:

Changed files (owned only): `src/macropulse/views/assembly.py` (+243),
`src/macropulse/views/labels.py` (+54), `src/macropulse/views/summary.py`
(+144), NEW `tests/test_comparison_assembly.py` (79 tests). Main's diff
review: purely additive (441 insertions, 0 deletions) — all pre-existing
functions unchanged; Contract 1 + Contract 2 semantics verified against
the pinned design contract (intersection honesty, max-period/max-vintage
tie-breaks, bar entry 7-key shape, heatmap cell states + provenance,
exact caption constants, recovery content).

Implemented: `covered_countries`, `comparison_presets`,
`common_observed_periods`, `latest_common_period`,
`latest_observed_by_country`, `common_period_bars`,
`latest_available_bars`, `heatmap_matrix` (assembly);
`LATEST_AVAILABLE_NOTE`, `HEATMAP_ENCODING_NOTE`, `common_period_caption`,
`mixed_units_message`, `empty_selection_message` (labels);
`bar_text_summary`, `heatmap_text_summary`, `empty_comparison_message`,
`no_common_period_message` (summary).

Contract deviations: NONE. Under-specified points concretized (documented
in docstrings, flagged for A):
1. `bar_text_summary` `meta` keys: `{"name": optional display name
   (fallback "Comparison"), "period": optional common period (fallback
   entries' own period)}` — A passes these per the docstring.
2. `bar_text_summary` raises ValueError on unknown mode (only
   "common"/"latest" defined; `display_mode_for_label` precedent).
3. `common_period_bars` duplicate rows for one country/period: max
   vintage wins (deterministic; cannot occur on latest-vintage input).
4. Private helper `_bar_entry` (internal only).

Focused tests (verbatim pytest summary lines, env
`env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-dev/bin/python -m pytest … -q -p no:cacheprovider`):
- NEW suite: `79 passed in 0.21s` (tests/test_comparison_assembly.py)
- Existing regression: `140 passed in 3.82s` (tests/test_coverage.py
  tests/test_display_modes.py tests/test_views.py)
- Additional importers: `61 passed in 1.46s` (tests/test_labels.py
  tests/test_reliability.py)

Contract 6 B coverage: 1/3/10 economies; zero-row missing country;
NULL-only country; unequal final dates; no shared period; empty input;
empty country_order; covered ordering; preset availability (US–China
absent when CHN or USA unregistered, present without coverage);
heatmap-vs-comparison_matrix cell-by-cell identity parametrized over 8
fixtures (observed/source_no_data/no_record, real 0.0 observed, negative
raw values, duplicate last-wins, out-of-order grid extension, empty);
latest max-vintage tie-break (both input orders) + period-beats-vintage;
bar exclusion/shape/raw precision; text helpers (exact constants,
recovery content, date disclosure, counts); no-mutation +
no-streamlit/plotly-import purity checks. All fixtures synthetic
(`evidence_label="synthetic"`), expectations independently calculated.
Pinned constants byte-compared against the contract text extracted from
design-notes.md: LATEST_AVAILABLE_NOTE (180 chars), HEATMAP_ENCODING_NOTE
(158 chars), common_period_caption — byte-identical; preset labels/keys/
order and en dashes exact.

Scoped ruff (both exit 0): `ruff check` 4 files `All checks passed!`;
`ruff format --check` `4 files already formatted`. (Initial ISC004 ×2 +
RUF010 ×1 fixed within owned files; test file reformatted.)

Real-data facts verified by B (read-only GETs, limit=500, full
X-Total-Count pagination via the repo client — never page 1 alone):
- `/countries` order BRA, CHN, DEU, GBR, IND, JPN, KOR, MEX, USA, ZAF;
  12 indicators; account_ownership_pct first, policy_rate ninth — as pinned.
- account_ownership_pct: 660 rows (10×66), grid 1960-01-01→2025-01-01,
  all 10 covered, unit percent_of_adults, 61 source gaps per country,
  MEX wave 2022 (not 2021); BRA/CHN/DEU common observed =
  2011/2014/2017/2021/2024, latest common 2024-01-01; all-10 common =
  2011/2014/2017/2024 (latest 2024-01-01). Default selection BRA/CHN/DEU
  confirmed.
- policy_rate: 866 rows, USA-only, monthly 1954-07-01→2026-08-01 (all
  observed), USA last observed 2026-08-01, BRA + all others 0 rows, unit
  percent_per_annum — the real missing-country + no-common-period case.
- gdp_real_growth / cpi_inflation / unemployment_rate: 660 rows each,
  all 10 covered (percent_per_year, percent_per_year, percent).

B limitations: no full-suite/browser/service/Git work (per directive).
`views/__init__.py` re-exports NOT extended (not owned) — import new
helpers directly from `macropulse.views.assembly` / `.labels` / `.summary`.
B's verification script kept outside the repo at /tmp/u05_b_verify.py
(tool input, not evidence).

Main review verdict on B: PASS (additive-only diff, contract-faithful,
focused + regression green, scoped lint clean). Phase 2 authorization for
A follows once A's Phase 1 report lands.

## Phase 1 — subagent A (frontend/visualization), completed 2026-12-16

Ran CONCURRENTLY with B (real parallel execution; completion reports are
the evidence). Changed files (owned only): `src/macropulse/views/charts.py`
(+189), `src/macropulse/views/theme.py` (+32), NEW
`tests/test_comparison_views.py` (39 Phase-1 builder tests),
`scripts/smoke_browser.js` (+801/−4: new u05-comparison session + helpers,
updated u03/u04/u041 comparison flows, per-run timestamped logs, EVID_DIR
default evidence/U05/browser).

Implemented (Contract 3): `COMPARISON_VIEWS`, `COMPARISON_VIEW_LABELS`
(Line / Common-period bar / Country-by-time heatmap, insertion order = UI
order), `comparison_view_for_label` (unknown raises), `bar_chart`
(ValueError on empty; raw y incl. negatives below zero; entry order;
entity colors via series_style(c, False); customdata [period, vintage,
evidence, quality] hover; show_periods text outside; no episode bands),
`heatmap_chart` (ValueError on empty periods/countries; z None preserved
blank vs real 0.0 colored; HEATMAP_COLORSCALE; colorbar unit title;
xgap=ygap=1; hoverongaps=True; no zmin/zmax; per-cell hovertext from
matrix cells — observed repr(value)+provenance, source_no_data
"missing (reason)", no_record "missing (no record)", unknown state raises;
categorical x; reversed y with ISO3 ticks). U04.1 display-mode vocabulary
UNCHANGED; bar/heatmap take no display_mode and draw no bridges. charts.py
keeps NO streamlit import; builders take plain dicts (no B-helper imports).

Deviations / choices flagged by A and REVIEWED BY MAIN:
1. `HEATMAP_COLORSCALE = [[0.0, SELECTED], [1/3, BORDER],
   [2/3, INK_SECONDARY], [1.0, ACCENT]]` — starts at SELECTED (#EAF0FA),
   NOT SURFACE (the contract's "e.g. SURFACE -> … -> ACCENT" was
   illustrative). Rationale ACCEPTED: the plot area is SURFACE white and a
   missing cell is blank; a white lowest observed cell would make a real
   0.0 visually indistinguishable from missing (missing≠zero). OKLab
   lightness strictly monotonic 0.9535→0.9105→0.4873→0.4678; the token
   set's pale→slate gap (L 0.91→0.49) documented in theme.py. No new hue
   families, no new hexes; tests/test_theme.py constraints respected.
2. bar: showlegend=False (single trace over categories; identity on x
   ticks + entity colors); yaxis.zeroline=True. Within contract (unpinned).
3. heatmap: layout_update(title, "") (unit on colorbar only);
   xaxis.type="category"; yaxis.autorange="reversed" + explicit ISO3
   tickvals/ticktext. Within contract (unpinned).

Focused tests (verbatim): `107 passed in 3.33s`
(tests/test_comparison_views.py 39 + tests/test_theme.py 16 +
tests/test_display_modes.py 52). Plain synthetic dicts, independently
calculated expectations; vocabulary/unknown-raises, raw values/negatives,
entity colors fixed across subsets, provenance hover/customdata,
show_periods, None≠0, colorbar unit, empty raises, 1/3/10 countries, no
episode bands, colorscale token/monotonicity.

Lint/syntax: ruff check `All checks passed!` exit 0; ruff format --check
`3 files already formatted` exit 0 (one RUF007 fixed via itertools.pairwise;
note: ruff 0.17.7 runs a broad parent/user config rule set — no [tool.ruff]
in pyproject). `node --check scripts/smoke_browser.js` OK exit 0; "US–China"
en dash verified U+2013.

Harness (code only, NOT run in Phase 1): NEW u05-comparison session
(desktop 1440×900 + mobile 390×844) covering Contract-5 steps 1–9 with
independent API-derived expectations (commonPeriodExpectation /
latestAvailableExpectation / heatmapExpectation), react-aria selection
reads, key-scoped preset presses, glide accessibility matrix reads,
per-step + scroll-into-view chart captures; existing u03-coverage /
u04-overview / u041-display-modes comparison flows now press "All covered"
first and keep EVERY expectation (u041 adds explicit 40-bridge total + MEX
endpoint pins). 9 sessions total; briefing never clicked.

Real-data expectations pinned by A (full pagination): account common(all
10) = 2011/2014/2017/2024 (MEX 2022), common(default3) adds 2021, latest
common 2024-01-01; bar values @2024 pinned per country (BRA
86.3811782311541 … ZAF 81.1259662052011); cpi USA latest 2024 vs others
2025 (latest-available disclosure case); policy_rate USA-only 866 monthly
rows, common(USA,BRA)=[]; gdp USA 1960 null; entity colors pinned.

A limitations recorded: harness targets Phase-2 widgets (not yet wired);
DASH_URL default 8501 — Phase 2 overrides to :8130; readMatrixColumn reads
the glide virtualized loaded row window (full-grid proof rides the heatmap
z identity); zero-extra-API-requests on expander open deferred to the
Phase-2 AppTest request counter (browser cannot see server-side fetches);
pyFloatRepr assumes no exponent-notation values (served data are
percentages).

Main review verdict on A Phase 1: PASS (builders contract-faithful, the
one deviation reviewed and accepted with rationale, 107 focused green,
lint/syntax clean). Phase 2 authorized: dashboard wiring + AppTest wiring
tests + harness debugging against the restarted :8130.

## Phase 2 — subagent A (dashboard wiring + AppTest + browser), completed 2026-12-16

Changed files: `app/dashboard.py` (Contract-4 wiring steps 1–14 + Overview
"Country-by-time heatmaps" expander), `tests/test_comparison_views.py`
(+15 AppTest wiring tests = 54 in file), `scripts/smoke_browser.js`
(debug/robustness only). Main's diff review of dashboard.py: faithful to
Contract 4 — fetch-before-widgets, preset keys/labels/help + session_state
+ st.rerun, multiselect stable key initialized once (no default param),
empty/empty-obs/mixed-unit/no-common/missing guards, full-history in all
views, view radio key comparison-view, SUMMARY_PREAMBLE + view summary
first, line branch unchanged (modes/bands/keys/captions), bar branch
(common default + latest-available disclosure + no-value naming), heatmap
branch (encoding note + text-equivalent line + grid span), data-level
captions + matrix/freshness tables under EVERY view, "Reading the chart"
updated; Overview expander 2x2, per-available-card keyed heatmaps from
already-fetched overview_obs, no SUMMARY_PREAMBLE inside. One reviewed
concretization: the bar-only latest-available checkbox renders with the
other controls (before the text summary) because the summary depends on
its value; commented in code.

AppTest wiring coverage (Contract 6 A phase 2): default ≤3 covered;
presets; selection stability across views/reruns/indicator change;
common-period identity; latest-available disclosure; no-common-period
recovery; missing country; mixed-units guard; empty selection + empty obs
recovery; heatmap-figure-vs-table identity; tables byte-identical across
views; ZERO extra API requests on view switch (request counter); Overview
expander USA 4 / BRA 3; line honors display modes, bar/heatmap never
bridge.

A's focused results (verbatim): `54 passed in 9.74s`
(tests/test_comparison_views.py); 7-file focused `271 passed in 13.32s`.
ruff check `All checks passed!` + format --check exit 0; node --check OK.

Browser attempts (each recorded, none hidden; logs
browser-smoke-attempt1/2/3.txt + browser-smoke-u05diag-attempt.txt,
reports smoke-report-attempt1/2/3.json):
1. FULL exit 1 — u041 setDisplayMode("Observed Points") 30s timeout:
   readiness gate filtered .js-plotly-plot by getClientRects>0, which
   counts the 4 COLLAPSED-expander Overview heatmaps (rects:1, no mode)
   that Playwright :visible excludes → markers-only every() unsatisfiable.
   Fix: scope Observed-Points readiness to scatter-bearing (display-mode-
   bearing) plots; bar/heatmap are contract-excluded types.
2. u05 isolation ×2 + DOM-dump diag exit 1 — selectIndicator 10s timeout;
   dump showed optionCount:0, aria-expanded:false (click swallowed
   mid-rerun). Fix: bounded open-retry in selectIndicator.
3. FULL exit 1 — ensureExpanderOpen used getClientRects>0 to detect
   "open", so it never clicked summary on the collapsed expander. Fix:
   Playwright isVisible/waitFor-visible (this Streamlit build reports
   rects=1 for collapsed expander content).
4. FULL exit 1 — selectEconomy (USA→BRA) same swallowed-click timeout.
   Fix: same open-retry.
5. FULL exit 0 — PASS, NINE sessions (cold-1/2/3, warm-switch,
   asset-block, u03-coverage, u04-overview, u041-display-modes 17 steps,
   u05-comparison 11 steps). briefingGenerationTriggered:false.
All fixes are timing/robustness gates in the harness; every session
assertion byte-identical (u041's :visible count=4 + per-chart markers/data
untouched; 40-bridge + MEX pins kept).

A capture review (scroll-into-view chart-level): common-period bar title
+ "% of adults" + 10 entity colors + no legend; heatmap sparse wave grid,
blank missing cells, reversed-y, visible lowest colorbar stop;
latest-available per-bar own dates (USA 2024 vs others 2025); Overview
expander open, encoding note, 2-col grid, no preamble; mobile 390×844 bar
+ heatmap fit, no horizontal overflow.

## Main integration gates (2026-12-16, after Phase 2)

- Focused (8 files: comparison_assembly, comparison_views, coverage,
  display_modes, views, labels, reliability, theme): `350 passed in
  13.46s` (evidence/U05/pytest-focused.txt).
- FULL suite (`--ignore-glob='tests/* 2.py'`, env -u NEON_DATABASE_URL
  -u FRED_API_KEY, mp-dev): `1077 passed, 1 warning in 31.46s`
  (944 U04.1 baseline + 79 B + 54 A = 1077; the 1 pre-existing third-party
  StarletteDeprecationWarning; NO test-count reduction)
  (evidence/U05/pytest-full.txt).
- Smoke module: `MacroPulse query service smoke test passed:
  {'status': 'ok', 'data_mode': 'database'}` (evidence/U05/smoke.txt).
- Scoped ruff check + format --check on the 8 changed Python files:
  exit 0 (evidence/U05/ruff-run.txt).
- Pinned contract: `git diff --quiet -- src/macropulse/api/` exit 0
  (schemas.py AND the whole API layer 0 diff vs U04.1).
- Secret scan of all changed/new files (key/token/credential-URL
  patterns): no matches.
- Browser smoke (A's final run, main-verified report + captures): PASS
  exit 0, nine sessions, u05ComparisonFlow:true,
  briefingGenerationTriggered:false; asset-block session's 21 console
  errors + 1 failed request are the EXPECTED blocked-Plotly-bundle fault
  (text summary + tables survive, 0 stException).

## Capture-review revision (main, U04 lesson applied): preset help plural

Main's own capture review of u05-comparison-step5-no-common-period.png
caught a cosmetic defect the DOM assertions could not: with covered==1
(policy_rate) the All-covered preset help read "All 1 covered economies:
USA". Neither the harness (caption phrase checks only) nor B's tests
(membership content only) pin the exact plural, so main fixed the
pluralization in assembly.py ("economy" when len(covered)==1) — a main
integration fix after B landed, recorded not hidden. Pre-fix evidence
preserved: browser-smoke-pre-grammar-fix.txt +
browser/smoke-report-pre-grammar-fix.json. ALL gates re-run on the fixed
tree: focused `350 passed in 13.32s`, full `1077 passed, 1 warning in
30.27s`, ruff check + format exit 0 (8 files), Streamlit :8130 restarted
from mp-dev (module cache; pid inspected first, Chrome client socket left
alone), browser smoke re-run PASS exit 0 (nine sessions,
evidence/U05/browser-smoke.txt + browser/smoke-report.json), and the
corrected caption verified ON SCREEN ("All 1 covered economy: USA").

## Gate receipt (U05)

1 prior-state/remote verified · 2 state+prompt+skills read · 3 design
contract pinned before parallel work · 4 baseline preserved (944) ·
5 owned-paths-only implementation · 6 focused new tests (133) ·
7 existing focused regressions · 8 full suite 1077 · 9 smoke module ·
10 scoped ruff · 11 schemas pin 0 diff · 12 API layer 0 diff · 13 secret
scan · 14 browser smoke PASS exit 0 (9 sessions) · 15 capture review
incl. chart-level + one revision fixed and re-gated · 16 in-browser
API identity (bar values, heatmap z, common periods) · 17 acceptance on
real data + isolated synthetic fixtures · 18 evidence complete ·
19 state docs updated · 20 staged review · 21 commit+push+remote branch
verify · 22 annotated tag+push+peeled verify · 23 post-push receipt.
(Gates 20–23 are the Git checkpoint itself. Per the U05 prompt — "Report
post-push verification outside the tested commit" — and the U04.1
precedent, the post-push receipt (both remote refs, commit SHA, previous
good SHA, evidence path) is reported outside this commit and carried
into the U06 gate-1 prior-state log, where the remote branch and peeled
tag are re-verified against the starting HEAD before U06 work begins.)