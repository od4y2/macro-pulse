# U02 — Chart and Table Reliability: test results (r20261215a)

Branch `innovationlab-upgrade`, RUN `r20261215a`, REMOTE `origin`.
Starting HEAD / previous good SHA / rollback target:
`b344c79d121bd0d654419a63f55a27b36ad8486f` (U01, peeled
`macropulse/r20261215a/U01`). Track base: `c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b`.
All results below were MEASURED this session (2026-12-15); raw run logs are
saved alongside this file. Local results are recorded as PENDING REMOTE
VERIFICATION until the checkpoint push + tag refs are confirmed.

## Test environment (iCloud eviction distinguished from app failure)

The project `.venv` re-evicted under iCloud (≈7,000+ dataless files in
`.venv/lib`, including plotly/pandas/numpy/streamlit); importing from it
stalled the interpreter in a blocking read with NO exception. This is an
ENVIRONMENT stall, not an application loading failure (the U01 lesson).
Rather than wait on eviction, the suite was run from `~/venvs/mp-u01` — the
venv OUTSIDE iCloud that already runs the demo stack — with `pytest` and
`ruff` added to it. It imports the SAME editable `macropulse` source
(`src/`) and the SAME local docker Postgres (`macro-pulse-db-1`,
postgres:16-alpine, healthy), so the results are equivalent to the documented
`.venv` env. Measured toolchain in `mp-u01`: Python 3.13.14, pytest 9.2.0,
ruff 0.17.7, streamlit 1.68.0, plotly 7.2.0, httpx 0.29.0, fastapi 0.168.1,
sqlalchemy 2.1.1, psycopg 3.3.10. (The old EnvironmentRecord's pytest 9.1.1 /
streamlit 1.62 / plotly 7.0 matches the evicted `.venv`, not the running-app
env; both are recorded as measured in design-notes.md.) `.venv/lib`
materialization was left running in the background; it is not required for
these results.

Commands (from repo root):
- Focused: `env -u NEON_DATABASE_URL -u FRED_API_KEY ~/venvs/mp-u01/bin/python -m pytest tests/test_reliability.py tests/test_views.py -q -p no:cacheprovider`
- Full: `env -u NEON_DATABASE_URL -u FRED_API_KEY ~/venvs/mp-u01/bin/python -m pytest --ignore-glob='tests/* 2.py' -q -p no:cacheprovider`
- Smoke: `env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-u01/bin/python -m macropulse.smoke`
- Browser: `DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000 EVID_DIR=evidence/U02/browser NODE_PATH=/tmp/node_modules node scripts/smoke_browser.js`
- Lint: `~/venvs/mp-u01/bin/ruff check <changed files>` + `ruff format --check <changed files>`

`--ignore-glob='tests/* 2.py'` excludes the 20 gitignored Finder duplicates;
`env -u NEON_DATABASE_URL -u FRED_API_KEY` keeps tests off Neon and off live
FRED. The Streamlit service was RESTARTED from `mp-u01` before the browser
smoke so it loads the new `fetch.py`/`summary.py`/modified `client.py`
(Streamlit caches imported modules; a restart is required for new modules).

## Results

| Gate | Result | Artifact |
| --- | --- | --- |
| Focused reliability (`tests/test_reliability.py`) | 32 passed | pytest-focused-run.txt |
| Focused views/client (`tests/test_views.py`) | 48 passed | pytest-focused-run.txt |
| Focused combined | 80 passed in ~2 s | pytest-focused-run.txt |
| Full suite | 806 passed, 1 warning in 164.57 s | pytest-full-run.txt |
| Smoke module | `{'status':'ok','data_mode':'database'}` | smoke-module-run.txt |
| Browser smoke (running app) | PASS, exit 0 | browser-smoke-run.txt, browser/smoke-report.json |
| ruff check + format --check (changed files) | All checks passed; 5 files formatted | ruff-run.txt |

Full suite 806 = U01's 774 + 32 new reliability tests. The single warning is
the pre-existing third-party `StarletteDeprecationWarning` (fastapi
testclient/httpx), unchanged from U01 — not introduced by U02.

## What the focused tests pin (normal / boundary / missing / invalid / empty)

- Text-summary builders (`views/summary.py`): normal full-precision value +
  provenance (period/vintage/evidence/quality/unit); value matches the table
  formatting EXACTLY (single source via `country_view_rows`); boundary single
  observation; boundary latest-period-missing → headline is the latest
  OBSERVED value (never the gap, never invented); missing all named with
  reason; missing without reason → "no reason recorded" (never blank);
  empty input → explicit line; invalid unknown indicator → falls back to the
  code (never a guessed name); multiple indicators sorted. Comparison:
  normal + named missing cell + country with no record. Provenance: revision
  counts (rows / distinct periods / periods with >1 vintage / newest-vintage
  rows) + empty.
- Independence: `inspect.getsource(summary)` contains no `import streamlit`
  and no `import plotly` — the fallback renders without the JS bundles.
- `failure_recovery_message`: names the URL + verbatim error, gives a reload
  + single Retry instruction, and states "no automatic retry loop".
- Client bounded retry (httpx.MockTransport): transient GET recovers (2
  attempts); query TIMEOUT (`ReadTimeout`) raises after the hard cap (2);
  configurable cap (retries=2 → 3); retries=0 → 1; paid POST NEVER retried
  (1); non-200 NOT retried (1); retries=-1 rejected (ValueError).
- Cache contract (AppTest headless ScriptRunContext): identical query → cache
  hit (1 call); country / vintage_mode / data_version dimension change → new
  entry (invalidation verified); failures NOT cached (a raising call
  re-executes); invalid vintage_mode rejected; paid generation NEVER cached
  (two calls → two real POSTs, distinct ids).
- Dashboard (AppTest.from_file, cloud bootstrap no-op'd, service mocked):
  text-summary preamble renders in all 3 data tabs + value markdown + 4 tabs,
  0 exceptions; service-failure path renders readable error + recovery
  markdown ("no automatic retry loop") + "Retry once" button and stops
  (0 tabs, nothing inferred).

## Real bug found and fixed (evidence-backed)

`StreamlitDuplicateElementId`: the country-view and comparison-view
`st.plotly_chart` calls had NO explicit key. When the two figures are
identical (e.g. the comparison narrowed to the same single country +
indicator as the country view), Streamlit's auto-generated element IDs
collide and the run CRASHES on first visit. The headless dashboard AppTest
with identical mock data reproduced the crash; adding `key="country-view-chart"`
and `key="comparison-view-chart"` fixed it (0 exceptions on re-run). A
regression test (`test_dashboard_identical_country_and_comparison_figures_do_not_crash`)
pins the fix. This is a latent first-visit crash, exactly the class U02 protects.

## Fault isolation (the two required simulations, SEPARATELY)

- Query timeout — simulated in the focused suite via `httpx.MockTransport`
  raising `ReadTimeout` (client hard-cap test) and `ConnectError` (dashboard
  recovery AppTest). This is the correct isolation layer: the dashboard calls
  the API SERVER-SIDE (Python httpx), so a browser route-block cannot reach
  the query path. Result: bounded retry then a readable `QueryServiceError`;
  the dashboard shows context + a single Retry + reload instruction, no loop.
- Unavailable chart asset — simulated in the RUNNING-APP browser smoke by
  route-blocking the Plotly JS bundle (`/static/js/PlotlyChart.<hash>.js`,
  matched `/plotly/i`) in an isolated context (`asset-block` session).
  Observed: `plotly=0` (chart region blank — the expected fault),
  `dataframes=5` (the table bundle is separate and still renders),
  `stException=0`, text-summary preamble PRESENT in every data tab,
  `pageErrors=0`. The blocked asset is recorded verbatim
  (`plotlyMentioned=true`, 1 failed request, 5 console errors) as an
  observation, not an app crash. This proves the component-free text fallback
  survives a real chart-bundle failure on first visit.

## Browser smoke detail (running app, normal assets unless noted)

PASS exit 0; `briefingGenerationTriggered:false` (Generate briefing visible,
NEVER clicked — no paid LLM generation). Five isolated sessions:
- cold-1 / cold-2 / cold-3 (three cold loads): each 0 exception widgets,
  2 Plotly charts + 5 DataFrames, text summary asserted in Country /
  Comparison / Provenance, 0 console errors, 0 page errors, 0 failed
  requests. cold-1 also captured the mobile 390x844 snapshot. Chart + table +
  text render on FIRST visit with no extra refresh.
- warm-switch (one warm country switch): initial load then Country selectbox
  changed (second option, CHN — China); chart + table + text summary
  re-rendered, 0 exceptions, 0 page errors.
- asset-block (chart-asset isolation): as above — blank chart, surviving text
  summary + table, no stException, no page error.

Counts are global DOM counts (this Streamlit build renders all tab panels in
the DOM), consistent with the U01 harness. Screenshots + smoke-report.json in
`evidence/U02/browser/` (33 files).

## Governance preserved

- Pinned S03 `api/schemas.py` UNCHANGED (0 diff). No fabricated values/dates/
  citations/results; text summary shows exactly what the service served at
  full precision, missing named with reason. Synthetic fixtures confined to
  tests/ (MockTransport / AppTest); never written to the governed dev store;
  dev-DB briefing rows append-only; Neon untouched; FRED/LLM env unset for
  tests. Secret scan of changed/new files: CLEAN (env vars referenced only as
  names). No merge/deploy/force-push; U01 tag preserved.
