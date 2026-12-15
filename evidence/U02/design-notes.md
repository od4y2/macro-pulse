# U02 — Chart and Table Reliability: design notes (r20261215a)

Branch `innovationlab-upgrade`, RUN `r20261215a`, REMOTE `origin`.
Starting HEAD (verified U01 checkpoint): `b344c79d121bd0d654419a63f55a27b36ad8486f`
= peeled `macropulse/r20261215a/U01`. Previous good SHA / rollback target for
U02: `b344c79d121bd0d654419a63f55a27b36ad8486f` (U01). Base of the track:
`c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b`.

Objective: protect the FIRST VISIT against component and service failures.
Only evidence-backed fixes; no later-unit work, no architecture rewrite, no
invented data, no secrets, no merge/deploy/force-push.

## Baseline checks (observed this session)

- Services UP from `~/venvs/mp-u01` (outside iCloud): uvicorn :8000 (pid 2588),
  streamlit :8130 (pid 2589). `GET /health` -> `{"status":"ok","data_mode":"database"}`.
- iCloud eviction distinguished from app failure: `tests/` re-evicted to 112
  dataless files and `.venv/lib` imports stalled >120 s (interpreter blocked in
  read, no exception). Remediation = parallel-read materialization
  (`find <dir> -type f -flags +dataless -print0 | xargs -0 -P 24 -n 30 cat >/dev/null`);
  after materialization tests/scripts/src/app = 0 dataless. This is an
  environment stall, NOT an application loading failure.
- Locked dependency compatibility (MEASURED, two envs):
  - Test env `.venv` (interpreter anaconda python3.13 outside iCloud; own
    site-packages inside iCloud): pytest 9.1.1, streamlit 1.62.0, plotly 7.0.0,
    httpx 0.28.1.
  - Running-app env `~/venvs/mp-u01`: streamlit 1.68.0, plotly 7.2.0,
    httpx 0.29.0, fastapi 0.168.1, sqlalchemy 2.1.1, psycopg 3.3.10,
    alembic 1.20.1; macropulse editable -> repo src/.
  - Dashboard uses `width="stretch"`, `st.column_config`, `connectgaps=False`,
    `st.tabs` — valid in BOTH streamlit versions. U01 browser smoke rendered
    2 Plotly + 5 DataFrames per session with 0 exceptions on 1.68/7.2. No
    incompatibility observed. (The old EnvironmentRecord's 1.62/7.0 matches the
    TEST env, not the running-app env; both recorded here as measured.)

## Evidence-backed gaps (what U02 fixes)

- G1 No lightweight text summary independent of rich components. Country /
  comparison / provenance values appear ONLY in `st.plotly_chart` (plotly.js
  bundle) and `st.dataframe` (glide-data-grid bundle). A static-bundle failure
  on first visit leaves blank regions with no numbers and no exception.
- G2 No loading feedback. All four `st.cache_data` fetchers use
  `show_spinner=False`; no spinner/status around cold fetches (Neon cold start
  can take seconds) — the first visit shows nothing while fetching.
- G3 No bounded retry / reload instruction. `QueryServiceError` -> `st.error`
  + `st.stop`; the health branch shows a dev uvicorn command, the panel branch
  shows no recovery path. No capped retry, no user-facing reload/retry.
- G4 Cache keys not explicit/verified. `fetch_latest` hardcodes
  `latest_vintage=True` in the body (not a key dimension); no data-version
  dimension; invalidation / failures-not-cached / paid-not-cached never tested.

## Distinguishing static bundle errors from query failures

- Query failure: `client._request` wraps `httpx.HTTPError` (incl.
  `httpx.TimeoutException`) and non-200 into `QueryServiceError`; the dashboard
  shows an error and stops. A timeout is a QUERY failure.
- Static bundle / component failure: the chart/table region renders blank with
  NO `stException` and NO `QueryServiceError` (the data fetched fine; the JS
  component did not load). The U01 smoke's only failed requests were benign
  telemetry/font aborts (`data.streamlit.io/metrics.json`,
  `fonts.googleapis.com` Spectral) — NOT chart bundles. So the normal app has
  no asset failure; the unavailable-chart-asset case is SIMULATED in isolation
  (browser route-block) per the U02 test requirement, and the text summary is
  the fallback that survives it.

## Decisions

- D-U02-1 Text summary: NEW pure module `views/summary.py` builds markdown text
  from the SAME tested assembly formatting (`country_view_rows`,
  `comparison_matrix`, `provenance_rows`) so the text matches the tables exactly
  — full-precision values (repr), missing named with reason, units/dates/
  vintage/evidence/quality preserved. Rendered with `st.markdown` (native HTML,
  no JS component bundle) BEFORE/alongside the rich components, so the numbers
  survive a Plotly/glide-data-grid bundle failure. No value rounded, converted,
  imputed, or zero-filled.
- D-U02-2 Loading feedback: explicit `st.spinner` around cold panel/view fetches
  (cached hits return instantly). Fetchers keep `show_spinner=False` so the
  spinner is owned by the caller, not duplicated per cache miss.
- D-U02-3 Bounded retry: client gains a capped retry (default 1 extra attempt)
  on TRANSIENT GET transport errors only (`httpx.TransportError`, incl.
  ConnectError/TimeoutException). Non-200 and logical errors are NOT retried;
  `POST /briefing` (paid) is NEVER retried. Cap is hard — no loop. Dashboard
  failure path shows readable context + a single user-initiated "Retry" button
  (clears the read cache, reruns once) + a "reload the page" instruction. No
  automatic retry loop.
- D-U02-4 Caching: extract fetchers to `views/fetch.py` with EXPLICIT complete
  keys: `api_url`, `indicator_id`, `country_iso3`, `vintage_mode`
  ("latest"|"all"), and `data_version`. `data_version` = the served S03 contract
  version constant (`s03-v1`); the vintage-resolution mode is now an explicit
  key dimension. `st.cache_data` does not cache exceptions (failures never
  cached) and `generate_briefing` is never wrapped (paid never cached) — both
  verified by tests. Invalidation verified by tests (dimension change -> new
  entry; TTL expiry -> refetch).
  HOST/CONTRACT LIMITATION (documented, not invented around): the S03-pinned
  API exposes NO row-level data-version endpoint (`HealthOut` is
  `{status,data_mode}` and is pinned). Therefore within a schema version,
  row-refresh invalidation is TTL-bounded (<= 60 s); the in-memory cache is
  per-process (on a multi-worker host each worker caches independently; on the
  single-process Streamlit Community Cloud host there is one cache). Immediate
  row-level invalidation would require an API change outside U02's scope.
- D-U02-5 Synthetic fixtures stay confined to tests/ (MockTransport payloads,
  AppTest panels); never written to the governed dev store; dev-DB briefing
  rows append-only; Neon untouched; FRED/LLM env unset for tests.

## Intended paths

- NEW `src/macropulse/views/summary.py`
- NEW `src/macropulse/views/fetch.py`
- MODIFY `src/macropulse/views/client.py` (bounded retry)
- MODIFY `app/dashboard.py` (text summary, loading, recovery, new fetchers)
- NEW `tests/test_reliability.py`; extend `tests/test_views.py`
- MODIFY `scripts/smoke_browser.js` (text-summary assertion + asset-block isolation)
- Docs/state: TASKS.md, STATUS.md, SESSION_STATE.md, docs/decisions.md,
  docs/CoBuildLog.md; evidence/U02/.

## Actual paths (as built)

- NEW `src/macropulse/views/summary.py` (193 lines, pure — no streamlit/plotly).
- NEW `src/macropulse/views/fetch.py` (85 lines, explicit complete cache keys).
- MODIFY `src/macropulse/views/client.py` (bounded GET-only transport retry;
  paid POST never retried; `retries` validated >= 0).
- MODIFY `app/dashboard.py` (text summary first, spinners, `_render_query_failure`
  bounded recovery, new fetchers, explicit chart keys).
- NEW `tests/test_reliability.py` (533 lines, 32 tests). The intended
  "extend tests/test_views.py" was realized as a DEDICATED reliability file
  instead (cleaner separation; test_views.py unchanged, 48 tests still pass).
- MODIFY `scripts/smoke_browser.js` (3 cold loads + 1 warm switch + asset-block
  isolation; text-summary assertion; per-mode pass criteria).
- Pinned `src/macropulse/api/schemas.py` UNCHANGED (0 diff).

## Verification results (measured 2026-12-15; see test-results.md)

- Focused reliability 32 passed; focused views 48 passed; combined 80 passed.
- Full suite 806 passed (774 U01 + 32 new), 1 pre-existing third-party warning,
  164.57 s. Smoke module `{'status':'ok','data_mode':'database'}`.
- Browser smoke PASS exit 0: cold-1/2/3 + warm-switch (BRA->CHN) all 0
  exceptions, 2 Plotly + 5 DataFrames, text summary asserted; asset-block
  isolation -> plotly=0 (blank chart) but dataframes=5 + text summary survive,
  stException=0, pageErrors=0. Briefing never clicked.
- ruff check + format --check on changed files: All checks passed; 5 formatted.
- Test env: run from `~/venvs/mp-u01` (outside iCloud; pytest 9.2.0, ruff
  0.17.7 added) because `.venv/lib` re-evicted (≈7,000+ dataless) and stalled
  imports — an ENVIRONMENT stall, not an app failure. Same editable src/, same
  docker DB. Streamlit restarted from mp-u01 before the browser smoke so the
  new modules load.

## Real bug found and fixed (evidence-backed, beyond the four gaps)

`StreamlitDuplicateElementId`: country-view and comparison-view
`st.plotly_chart` had no explicit key; identical figures (comparison narrowed
to the country view's single country+indicator) collide on auto-generated IDs
and CRASH the first visit. Reproduced via headless AppTest with identical mock
data; fixed with `key="country-view-chart"` / `key="comparison-view-chart"`;
regression test added. This is a latent first-visit crash in the exact class
U02 protects against.
