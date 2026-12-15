# U01 Baseline Inventory (r20261215a)

Recorded 2026-12-15 on branch `innovationlab-upgrade` at base SHA
`c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b`. Every item below was observed
directly this session (git, filesystem, code, local dev DB); nothing is
inferred from documentation alone.

## Session constants (approved)

- REMOTE: `origin` = https://github.com/od4y2/macro-pulse.git (authorized project remote)
- BRANCH: `innovationlab-upgrade` (new, isolated, non-deploy; reused for all U-units)
- RUN: `r20261215a` → tags `macropulse/r20261215a/U01` …
- Base for U01: tip of `ui-editorial-refinement-connector` after round-3 commit `c463e4d`
  (user-approved: round-3 work committed and pushed first, U01 branch cut from that tip).

## Git baseline state (observed 2026-12-15)

- Round-3 uncommitted work (connector-toggle withdrawal + `connected_observed_pairs`
  + palette validator re-add) was committed as `c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b`
  on `ui-editorial-refinement-connector` and pushed; remote ref verified equal.
  Focused tests before commit: `tests/test_views.py tests/test_labels.py` → 77 passed.
- Base SHA retrievability from approved remote: `git fetch origin c463e4d…` succeeded
  and `git cat-file -t` → `commit`. Verified BEFORE proceeding.
- Previous good SHA (rollback target for U01): `c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b`.
- `origin/main` moved since the S19-era record (SESSION_STATE said main diverged and
  must not be pulled). Observed now: `origin/main` = `0d2fbbe9ec3394231bb990376dfd5d8136d10adb`
  which contains PR #1 (merge of `c2e3618`, UI rounds 1–2) and PR #2 (merge of `23fa99b`,
  "Fix Streamlit startup by installing MacroPulse in editable mode" — changes ONLY
  `requirements.txt`: `.` → `-e .`, a Streamlit Community Cloud install concern).
  Local `main` = `218af5e…` is an ancestor of `origin/main`. The U01 base (`c463e4d`,
  carrying round 3) is NOT an ancestor of `origin/main`, and `origin/main`'s
  requirements fix is not in the U01 branch. U01 forbids merging; the divergence is
  recorded here as a limitation instead. Local `main` was not pulled or touched.
- `deploy` branch (orphan, SCC): not touched, not pushed, not merged (standing rule).
- No CI: `.github/workflows` does not exist. Deployment triggers are manual only:
  Streamlit Community Cloud watches the `deploy` branch (repo od4y2/macro-pulse);
  GitHub PR merges to `main` are the only other integration path observed.

## Route inventory (FastAPI query service, read from src/macropulse/api/)

Routers mounted by `create_app()` in `main.py`: `routes.router`,
`methodology.router`, `briefing.router`.

| Method | Path | Source |
|---|---|---|
| GET | /health | main.py (truthful DB check; status ok / degraded / database-unreachable) |
| GET | /countries | routes.py |
| GET | /indicators | routes.py |
| GET | /observations | routes.py |
| GET | /metrics | routes.py |
| GET | /methodology/formulas | methodology.py |
| GET | /methodology/metrics/{metric_key} | methodology.py |
| POST | /briefing | briefing.py (LLM generation — paid; NOT exercised in smoke) |
| GET | /briefing/{run_id} | briefing.py |

Streamlit dashboard (`app/dashboard.py`): 4 tabs — "Country view",
"Comparison view", "Provenance view", "AI briefing"; sidebar has service health
check (`st.stop()` when unreachable), as-of date input, Labels legend.
Consumes the API over HTTP only (never the DB directly).

## Startup commands (docs/Dashboard.md, verified this session)

- API: `PYTHONPATH=src .venv/bin/python -m uvicorn macropulse.api.main:app --port 8000`
- Dashboard: `PYTHONPATH=src .venv/bin/streamlit run app/dashboard.py`
  (session convention: `--server.port 8130`; default would be 8501)
- Service URL default `http://127.0.0.1:8000`, override `MACROPULSE_API_URL`.
- DB resolution (`src/macropulse/db/base.py`): `NEON_DATABASE_URL` > `DATABASE_URL` >
  `postgresql+psycopg://<credentials-redacted>@localhost:5432/macropulse` (local docker; credentials never recorded here).
  For all U01 local runs `NEON_DATABASE_URL` and `FRED_API_KEY` are explicitly unset;
  the backing store is local docker Postgres (`docker compose up -d db`,
  container `macro-pulse-db-1`, healthy). Neon production is NOT touched.

## Test entry points

- Full suite: `env -u NEON_DATABASE_URL -u FRED_API_KEY .venv/bin/python -m pytest --ignore-glob='tests/* 2.py' -q`
  - The ignore-glob is REQUIRED: 20 gitignored Finder-duplicate files
    (`tests/test_* 2.py`) sit in tests/ and duplicate module names; without the
    glob pytest collection fails. The same duplicates exist under
    `src/macropulse/` (e.g. `api/main 2.py`) but are not collected.
- Service smoke: `env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src .venv/bin/python -m macropulse.smoke`
  (boots create_app via TestClient, asserts /health → `{'status': 'ok', 'data_mode': 'database'}`)
- Browser smoke harness (NEW in U01): `node scripts/smoke_browser.js`
  (playwright-core driving system Chrome against the RUNNING app; see
  evidence/U01/browser/smoke-report.json for per-run results)
- Test DB isolation: `tests/conftest.py` builds `macropulse_test` from
  `database_url()`, DROPs/CREATEs it per test, and SKIPS when Postgres is
  unreachable. Synthetic fixtures are confined to tests/ and never reach the
  governed dev store; dev-DB briefing rows are append-only and were not
  modified by U01.

## S-series state (recorded, order unchanged)

TASKS.md at base SHA: S01–S19 checked (S19 accepted 2026-10-11, 598 tests then;
one duplicate S19 placeholder line kept visible, not deleted). S20 unchecked.
C01/C02 reserve unchecked. Later commits (218af5e briefing redesign, 9c8beb4
prompt cut, dd7930e timeout fix, c2e3618 UI rounds 1–2, c463e4d round 3)
delivered S20-adjacent work without checking S20 off — recorded as-is; U01 does
not change the S-series order or acceptance state. The upgrade pack now lives
at `prompts/MacroPulse_Upgrade/` (moved per 00_START.md, relative paths kept).

## Intermittent fault record (observed facts only — cause NOT guessed beyond evidence)

- Symptom: `pytest tests/test_views.py tests/test_labels.py` hung > 300 s with
  ~1 s CPU consumed in 5 min wall; `sample` showed the interpreter blocked in a
  `read` syscall inside `PyImport_ImportModuleLevelObject` / `_io_FileIO_readall_impl`;
  a single `import macropulse.views.assembly` took 2:01.85 wall / 0.6 s CPU once,
  then 0.415 s immediately after.
- Observed environment facts: the project lives under ~/Desktop (iCloud-synced);
  `find -flags +dataless` counted 13,706 evicted files in the repo (13,223 in
  `.venv`, 134 in `src`, 119 `evidence`, 102 `tests`, 729 in `.git`, 1,197 in
  `node_modules`). Reading one evicted file (`cat`) took ~8 s and cleared its
  flag; `brctl download` on directories reported success but produced no
  measurable progress within minutes.
- Remediation applied this session: parallel reads (`find … -flags +dataless … |
  xargs -P 8 cat`) materialized ALL project trees (src, app, tests, scripts,
  docs, evidence, alembic, prompts, .streamlit, .git, logs, data → 0 remaining)
  and `.venv` was materialized before service startup. After materialization
  the focused tests ran in 0.19 s and the full suite completed in 7:31.
- Standing consequence for later units: if the machine re-evicts files under
  iCloud storage optimization, test/import/service startup can stall again;
  re-materialize (same command) rather than debugging the interpreter.

## Environment (measured this session)

- macOS (Darwin 24.6.0), Python 3.13 via `.venv` (resolves to
  /opt/anaconda3/envs/macropulse), pytest 9.1.1.
- Local docker Postgres 16-alpine healthy; alembic head in dev DB `c9af6b543047`.
- No orphan uvicorn on :8000 at session start; no services listening before U01
  startup.
