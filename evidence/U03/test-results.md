# U03 — Coverage and Date Defaults: test and smoke results (measured)

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · 2026-12-15
Starting HEAD / previous good SHA (U02): `7448445d6b319e2a3a12424e5e8232b6d7b49f13`
Test env: `~/venvs/mp-u01` (outside iCloud; pytest 9.2.0, ruff 0.17.7), local
docker Postgres `macro-pulse-db-1` (healthy), `env -u NEON_DATABASE_URL
-u FRED_API_KEY`, `PYTHONPATH=src`. Neon production untouched.

## 1. Focused suite — `tests/test_coverage.py` (NEW, 40 tests)

Command:
`env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-u01/bin/python -m pytest tests/test_coverage.py -q -p no:cacheprovider`
Result: **40 passed** in 1.48 s, exit 0. Log: `pytest-focused-run.txt`.

Coverage of the contract's required cases (isolated synthetic fixture,
`evidence_label="synthetic"`, 1960–2025 grid, values only in
2011/2014/2017/2021/2024):
- normal: observed_span/grid_span/default_chart_range; coverage_counts fixture
  (observed=5, missing=61, source_no_data=61, no_record=0, total_periods=66);
  country_view_rows 66 rows / 61 named gaps.
- boundary: inclusive date-filter bounds; single-period filter; unbounded sides.
- missing: all-missing fixture (66 NULL → 66 source gaps, explicit no-data);
  date filter excluding every value (→ no_data); filter after last observation;
  filter outside the grid (→ empty).
- invalid: start > end (→ empty); unsorted input order (spans/counts invariant).
- one point: coverage_state "single" + single-observation note.
- survey gate: supported metadata → note; non-survey metadata / empty → None;
  case-insensitive.
- figure: line_chart x-range = observed span by default, full grid when passed,
  auto when None; keeps 66 periods / 5 non-None / 61 None / no 0.0;
  connectgaps=False; 5 discrete isolated markers; all-missing → no markers.
- wiring (headless AppTest.from_file, mocked service + synthetic fixture):
  coverage caption + "Show full history" checkbox default False; toggle reruns
  with no exception; all-missing → explicit no-data st.info.

Acceptance numbers pinned exactly: **5 observations over 2011–2024**, **66
periods**, **61 gaps**, no invented annual observations (gap years carry
value=None + missing_reason, never 0.0 / interpolated).

NOTE: 3 initial focused failures were TEST-expectation/input bugs, not code
bugs, and were fixed (code verified correct by independent recomputation):
(a) coverage_caption aggregates `no_record` across countries (USA 1 + BRA 2 = 3,
not 1); (b) the all-missing fixture has 66 source gaps (not the survey
fixture's 61); (c) a survey-gate negative input must not contain the substring
"survey" ("annual; no survey" → "annual; dense series").

## 2. Full suite — `python -m pytest`

Command:
`env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-u01/bin/python -m pytest --ignore-glob='tests/* 2.py' -q -p no:cacheprovider`
Result: **846 passed**, 1 warning, in 19.90 s, exit 0. Log: `pytest-full-run.txt`.
846 = 806 (U02) + 40 (U03). The 1 warning is the pre-existing third-party
`StarletteDeprecationWarning` (httpx/starlette testclient), unchanged from U01/U02.
`--ignore-glob='tests/* 2.py'` skips 20 gitignored Finder duplicates.

ENVIRONMENT NOTE: an initial full-suite invocation exceeded a 480 s timeout
because an over-broad `find . -flags +dataless | xargs cat` materialization
preamble (scanning `.venv`/`node_modules`/`.git`) blocked pytest from starting;
it was killed and the suite re-run with materialization scoped to `tests/src/app`
only — then 846 passed in 19.90 s. This was an environment stall, not a test
failure (the U01/U02 iCloud-eviction lesson).

## 3. CLI smoke — `python -m macropulse.smoke`

Command:
`env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-u01/bin/python -m macropulse.smoke`
Result: **passed** — `{'status': 'ok', 'data_mode': 'database'}`, exit 0.
Log: `smoke-module-run.txt`.

## 4. Running-app browser smoke — `scripts/smoke_browser.js` (6 sessions)

Stack: uvicorn :8000 (health ok/database) + Streamlit :8130 RESTARTED from
mp-u01 so the NEW `views/charts.py` module loads. Command:
`DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000 NODE_PATH=/tmp/node_modules node scripts/smoke_browser.js`
Result: **SMOKE RESULT: PASS**, node exit 0. Log: `browser-smoke-run.txt`;
report: `browser/smoke-report.json` (passed:true, u03CoverageFlow:true,
briefingGenerationTriggered:false); 40 PNG captures under `browser/`.

Sessions (all passed=true):
- cold-1/2/3 (normal assets, mobile on cold-1): all four tabs, 0 stException,
  2 Plotly + 5 DataFrames, text-summary preamble asserted in the 3 data tabs,
  0 console/page errors.
- warm-switch: BRA→CHN country change, chart/table/text re-render, 0 stException.
- asset-block (route-block `/plotly/i`): plotly=0 (blank chart, the EXPECTED
  fault) but dataframes=5 + text summary SURVIVE, stException=0, pageErrors=0;
  5 console errors + 1 failed request recorded verbatim (plotlyMentioned=true).
- **u03-coverage (the changed flow, REAL data)**:
  - Country view default `account_ownership_pct` = the REAL sparse Findex survey
    series. Visible coverage headline asserted: **Observed 5 values
    (2011-01-01 to 2024-01-01), Grid 66 periods (1960-01-01 to 2025-01-01),
    Source-confirmed gaps 61, No record 0**, plus the metadata-gated **"Survey
    waves"** note; no-data alert absent (selection has values). "Show full
    history" checkbox present, starts unchecked, toggles false→true with
    **0 stException** (observed-span default window → full served grid).
  - Comparison view: Indicator selectbox switched to **Real GDP growth** (dense).
    Coverage headline still separates source-confirmed gaps from no-record;
    **survey note gated OFF** (GDP metadata never says "survey"); no-data alert
    absent; full-history toggle false→true, 0 stException.
  - Provenance + AI briefing tabs revisited; "Generate briefing" visible but
    **NEVER clicked** (no paid LLM generation); mobile 390×844 snapshot.

NOTE: the first u03-coverage run FAILED on a wrong TEST assumption
(`expectNoData:true` for the default indicator). Diagnosis against the live app
showed the default `account_ownership_pct` is the sparse survey series WITH 5
valued waves (coverage_state "ok"), not all-NULL. The earlier "all-NULL" belief
was a pagination artifact: a direct `GET /observations?latest_vintage=true`
without a large `limit` returns only page 1 (periods 1960–2009, all NULL because
the waves start in 2011); the client `_get_all` paginates all 66 periods. The
smoke assertion was corrected to the real shape (and the all-missing/single
states remain covered by the synthetic pytest suite). No application code was
changed to make the smoke pass — the code was already correct.

## 5. Lint / format / contract

- `ruff format --check` + `ruff check` on the 5 changed Python files
  (dashboard.py, assembly.py, labels.py, charts.py, test_coverage.py):
  **5 files already formatted; All checks passed!** Log: `ruff-run.txt`.
- Pinned S03 `api/schemas.py`: **UNCHANGED** (absent from `git status`; 0 diff).
- No secrets printed or committed; Neon/FRED/.env untouched; no paid generation.

## 6. Status

All required focused tests, full pytest, CLI smoke and running-app browser
smoke PASS. Local results recorded as **pending remote verification** at the
U03 checkpoint (branch + annotated tag must resolve to the same tested commit).

## 7. Permanent-directory migration + authoritative clone rerun (2026-12-15)

The original working repo `~/Desktop/y11/macro-pulse` is iCloud-synced and its
`.git` metadata (index, loose objects, `FETCH_HEAD`, reflogs) became iCloud-
evicted (`dataless`) with sync stuck (`needs-sync`, uploads pending), so
`git diff`/`commit`/`push` failed there with `fatal: mmap failed: Operation
timed out`. `brctl download` and a git-native `git fetch --refetch` both failed
on the evicted metadata; the safe local repair (moving evicted `.git` files
aside) was blocked by the safety classifier pending explicit user authorization.
The user chose a **fresh resident clone** and named `~/Developer/macro-pulse`
(outside iCloud) as the PERMANENT development directory; the original repo is
PRESERVED (not deleted).

Transfer (verified, non-destructive):
- U02 checkpoint verified on origin BEFORE transfer: branch
  `innovationlab-upgrade` = `7448445…`, annotated tag `macropulse/r20261215a/U02`
  peeled = `7448445…`, U01 peeled = `b344c79…`.
- `git clone --branch innovationlab-upgrade https://github.com/od4y2/macro-pulse.git
  ~/Developer/macro-pulse` → HEAD `7448445…`, `.git` 0 dataless (fully resident),
  `git diff` works.
- A `diff -rq` of the original working tree vs the clone U02 base confirmed the
  U03 change set EXACTLY (9 modified tracked files + 3 new: `charts.py`,
  `test_coverage.py`, `evidence/U03/`); `package.json`/`pyproject.toml`/
  `requirements.txt`/`.gitignore` SAME (not U03). All 11 transferred files
  byte-identical (`cmp`), `evidence/U03` identical (`diff -rq`), pinned
  `api/schemas.py` 0 diff. `.env.local` copied for local use and confirmed
  `git check-ignore` IGNORED (never staged/committed; no secrets printed).

Environment: NEW venv `~/venvs/mp-dev` (outside iCloud), editable install bound
to the CLONE (`macropulse.__file__` = `~/Developer/macro-pulse/src/macropulse/…`).
`pip freeze` identical to the U03-verified `mp-u01` env (streamlit 1.68.0,
plotly 7.2.0, pandas 3.1.2, numpy 2.5.5, fastapi 0.168.1, pytest 9.2.0,
ruff 0.17.7); the only delta (urllib3 2.8.1→2.8.0) was pinned to match exactly.
Services RESTARTED from mp-dev + clone: uvicorn :8000 (health ok/database) +
Streamlit :8130. Local docker Postgres `macro-pulse-db-1` (healthy),
`macropulse`/`macropulse_test` present; `env -u NEON_DATABASE_URL -u FRED_API_KEY`,
`PYTHONPATH=src`. Neon production untouched.

Authoritative rerun IN THE CLONE (logs in this dir now reflect this run):
- Focused `tests/test_coverage.py`: **40 passed** in 13.18 s, exit 0
  (`pytest-focused-run.txt`). [original-dir run: 40 passed in 1.48 s]
- Full suite: **846 passed**, 1 pre-existing StarletteDeprecationWarning,
  in 22.85 s, exit 0 (`pytest-full-run.txt`). [original-dir: 19.90 s]
- CLI smoke: `{'status':'ok','data_mode':'database'}`, exit 0
  (`smoke-module-run.txt`).
- ruff format --check + check on the 5 changed Python files: **5 files already
  formatted; All checks passed!** (`ruff-run.txt`).
- Browser smoke (6 sessions): **SMOKE RESULT: PASS**, node exit 0
  (`browser-smoke-run.txt`); `browser/smoke-report.json` passed:true,
  u03CoverageFlow:true, briefingGenerationTriggered:false; 40 fresh PNG captures.
  u03-coverage on REAL data: Country account sparse-survey headline (Observed 5 /
  Grid 66 / Source-confirmed gaps 61 / No record 0) + "Survey waves" ON +
  full-history toggle false→true 0 stException; Comparison Real GDP growth dense
  (survey gated OFF) + toggle; Provenance + AI briefing tabs; "Generate briefing"
  visible but NEVER clicked; mobile 390×844. asset-block: plotly=0 expected fault,
  text summary + 5 dataframes survive, stException=0.

The U03 Git checkpoint (commit/push/annotated tag/remote-ref verification) is
performed FROM THE CLONE `~/Developer/macro-pulse`; all subsequent development
uses this directory. The original repo is left intact (its `.git` remains
iCloud-evicted — an environment limitation, not a code/test issue).
