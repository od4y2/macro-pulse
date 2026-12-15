# U04 — Overview and Navigation: test and smoke results (measured)

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · 2026-12-15
Starting HEAD / previous good SHA (U03): `2a9face89eddf22b8966df65c8b56d53013ba4e5`
Test env: `~/venvs/mp-dev` (outside iCloud; Python 3.13, pytest 9.2.0,
ruff 0.17.7, streamlit 1.68.0, plotly 7.2.0, pandas 3.1.2), the resident
clone `~/Developer/macro-pulse`, local docker Postgres via `.env.local`
DATABASE_URL, `env -u NEON_DATABASE_URL -u FRED_API_KEY`, `PYTHONPATH=src`.
Services: uvicorn :8000 (pid 59501) + Streamlit :8130, both from mp-dev +
clone; Streamlit RESTARTED after adding `views/overview.py` (Streamlit
caches imported modules). Neon production and FRED data untouched; no
refresh/ingest ran; the dev-DB briefing_runs append-only history untouched.

## 1. Baseline (before any edit)

- Full pytest equivalent → **846 passed**, 1 pre-existing third-party
  StarletteDeprecation warning, 27.11 s, exit 0 (`baseline-pytest-full.txt`).
- `python -m macropulse.smoke` equivalent →
  `{'status': 'ok', 'data_mode': 'database'}`, exit 0 (`baseline-smoke.txt`).
- Prior-state: remote branch AND peeled tag `macropulse/r20261215a/U03`
  both resolved to the starting HEAD; working tree clean; correct branch.

## 2. Focused suite — 118 passed (46 NEW overview + 32 reliability + 40 coverage)

Command:
`env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-dev/bin/python -m pytest tests/test_overview.py tests/test_reliability.py tests/test_coverage.py -q -p no:cacheprovider`
Result: **118 passed** in 3.44 s, exit 0 (`pytest-focused.txt`).

Contract-required cases (isolated synthetic fixtures,
`evidence_label="synthetic"`; real catalog metadata for the coverage note):
- ACCEPTANCE: 4.1 − 3.9 renders **+0.2 pp** (exact `Decimal(repr(...))`
  subtraction; percent-family suffix set incl. `percent_gross`).
- missing rate: fixture with no policy rows → "Unavailable" +
  "No observations served for this economy. The catalog covers USA only."
- different latest periods: fixture + REAL USA data (2025 / 2024 / 2025 /
  2026-08) — each card compares only within its own series.
- one observation: value shown, change explicitly "no consecutive prior
  period", U03 single-observation coverage note on the trend.
- country switch: headless AppTest economy switch + running-app browser
  session (USA → BRA → USA).
- narrow layout + return from each original tab: running-app browser
  session (390x844; click each of the four tabs, click back to Overview).
- boundary/invalid: NULL tail never wins; gap prior → no comparison;
  missing prior value → no comparison; unknown frequency raises
  ValueError; non-finite difference → "not comparable (non-finite
  value)"; zero → "0 pp"; tiny nonzero keeps the "<0.01" honesty
  (negative: "-<0.01 pp"); ten-year window clamped to the observed span,
  Feb-29 → day 28, years < 1 raises; unregistered indicator → named card;
  all-missing → newest period + recorded missing_reason named.
- wiring (headless AppTest): Overview first tab + USA default; text
  summary BEFORE metrics; original-tab widget keys/state preserved;
  diagnostics NOT in the sidebar; fetch failure → recovery WITHOUT
  st.stop (other tabs render); source-level pin: overview.py imports no
  streamlit/plotly.

## 3. Full suite — 892 passed

Command:
`env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-dev/bin/python -m pytest --ignore-glob='tests/* 2.py' -q -p no:cacheprovider`
Result: **892 passed** (846 U03 + 46 new), 1 pre-existing third-party
StarletteDeprecation warning, 29.61 s, exit 0 (`pytest-full.txt`).

## 4. Smoke module

`env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-dev/bin/python -m macropulse.smoke`
→ `MacroPulse query service smoke test passed: {'status': 'ok',
'data_mode': 'database'}`, exit 0 (`smoke.txt`).

## 5. ruff

`ruff check` + `ruff format --check` on the 4 changed Python files
(app/dashboard.py, src/macropulse/views/overview.py, tests/test_overview.py,
tests/test_reliability.py): "All checks passed!" / "4 files already
formatted", both exit 0 (`ruff-run.txt`, re-run at checkpoint preparation).
Earlier in the unit 3 touched files were auto-formatted to the repo's
format-clean convention (no unrelated churn); all suites re-run green after.

## 6. Running-app browser smoke — PASS exit 0, SEVEN sessions

Command:
`DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000 NODE_PATH=/tmp/node_modules node scripts/smoke_browser.js > evidence/U04/browser-smoke.txt 2>&1; ec=$?`
Final: **SMOKE RESULT: PASS**, exit 0 (`browser-smoke.txt`,
`browser/smoke-report.json`). Sessions: cold-1/2/3, warm-switch (BRA→CHN),
asset-block (plotly=0 expected fault; dataframes=5 + text summary survive;
13 console errors + 1 failed request recorded verbatim,
plotlyMentioned=true, passed=true), u03-coverage (regression, unchanged),
and NEW **u04-overview** (steps=12, elapsed=33882ms, consoleErrors=0,
pageErrors=0, failedRequests=0).

u04-overview observations (all asserted, none loosened):
- tab order ["Overview","Country view","Comparison view","Provenance
  view","AI briefing"]; Overview aria-selected=true on first load.
- group map names Explore/Research/Briefing/Methodology; text-summary
  preamble visible with real values.
- USA cards exact: 2.16 % per year (2025-01-01 · -0.63 pp vs 2024-01-01,
  down); 2.95 % per year (2024-01-01 · -1.17 pp vs 2023-01-01, down);
  4.2 % (2025-01-01 · +0.18 pp vs 2024-01-01, up); 3.63 % per annum
  (2026-08-01 · 0 pp vs 2026-07-01, unchanged).
- 4 provider source links, canonical hrefs (WB NY.GDP.MKTP.KD.ZG /
  FP.CPI.TOTL.ZG / SL.UEM.TOTL.ZS; FRED FEDFUNDS), count 1 each.
- USA 4 trend charts, x-ranges exactly ten years ending at the latest
  observed period (log order): [["2015-01-01","2025-01-01"],
  ["2015-01-01","2025-01-01"],["2014-01-01","2024-01-01"],
  ["2016-08-01","2026-08-01"]].
- BRA switch: 3 valued cards + policy "Unavailable" with the catalog
  USA-only note; 3 trend charts (2015→2025 each); USA restored after
  switching back.
- return from EACH original tab (Country/Comparison/Provenance/AI
  briefing): Overview re-selected, cards present, stException=0; AI
  briefing inspected only — Generate briefing visible, NEVER clicked
  (briefingGenerationTriggered:false in every session).
- sidebar: no localhost code block; "Service: ok" status line present.
  Page-foot "Developer diagnostics" expander (collapsed by default)
  carries 127.0.0.1:8000 + data version + cache TTL; opens and collapses
  cleanly.
- mobile 390x844: scrollWidth == innerWidth (no horizontal overflow),
  text summary visible, stException=0; the 2x2 card grid stacks.

TWO earlier attempts preserved (recorded, not silently rewritten —
design-notes.md "Revisions"):
- attempt 1 (`browser-smoke-attempt1.txt`,
  `browser/smoke-report-attempt1.json`): FAIL exit 1 — harness race: the
  u04 session asserted cards before the first script run's server-side
  fetch completed. Fixed by waiting for the expected metric value to be
  VISIBLE (assertOverviewActive/assertOverviewCards) + the chart-settling
  wait clickTab uses. NO assertion loosened.
- attempt 2 (`browser-smoke-attempt2.txt`,
  `browser/smoke-report-attempt2.json`): PASS exit 0, but screenshot
  review found `st.columns(4)` ellipsizing the longest value+unit
  ("3.63 % per ann…") at 1440x900 — preserved as
  `browser/u04-overview-overview-usa-attempt2-truncated.png`. Fixed to a
  2x2 grid (`st.columns(2) + st.columns(2)`); focused suite + full
  browser smoke re-run green on the final code.

## 7. Source-link live verification (`verify_source_links.js`)

- FRED https://fred.stlouisfed.org/series/FEDFUNDS → HTTP 200 in system
  Chrome, exact title "Federal Funds Effective Rate (FEDFUNDS) | FRED |
  St. Louis Fed" (`source-links-run.txt`).
- WB codes machine-verified via the provider's keyless API (HTTP 200,
  exact indicator names): NY.GDP.MKTP.KD.ZG = "GDP growth (annual %)";
  FP.CPI.TOTL.ZG = "Inflation, consumer prices (annual %)";
  SL.UEM.TOTL.ZS = "Unemployment, total (% of total labor force)
  (modeled ILO estimate)".
- WB HTML indicator pages bot-challenged from this environment (curl 403
  "Just a moment..."; Chrome headless+headful ERR_CONNECTION_CLOSED) —
  `source-links-wb-retry.txt`, limitations.md §1. No alternative URL
  invented.

## 8. Governance checks

- Pinned `src/macropulse/api/schemas.py`: 0 diff (not in the change set).
- Secret scan of all changed/new files (credential-bearing connection
  strings, key patterns): no matches; `.env.local` git-ignored, never
  staged; no secret values printed.
- No fabricated figures: every real-data expectation queried from the
  running API (paginated to exhaustion) BEFORE implementation and pinned
  in design-notes.md; synthetic fixtures isolated and labelled.
- No paid LLM generation: Generate briefing never clicked; all mocked
  AppTest requests asserted GET-only.
- No data change: no refresh/ingest ran; dev DB, Neon, FRED untouched.

## 9. Git checkpoint

Checkpoint sequence per the unit contract (executed after these results;
each command separately, stop on failure): branch check → explicit-path
`git add` → `git diff --cached --check` → staged-diff inspection → commit
"U04: Overview and Navigation" → push HEAD:refs/heads/innovationlab-upgrade
→ ls-remote branch == SHA → annotated tag macropulse/r20261215a/U04 → push
tag → peeled tag == SHA → git status --short. These local results are
recorded as PENDING REMOTE VERIFICATION; the commit SHA and both verified
remote refs are reported at acceptance (TASKS.md / STATUS.md carry the
checkpoint record).
