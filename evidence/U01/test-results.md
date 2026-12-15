# U01 Test and Smoke Results (RUN r20261215a)

All runs on 2026-12-15, branch `innovationlab-upgrade`, base SHA
`c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b`. Environment for every Python run:
`NEON_DATABASE_URL` and `FRED_API_KEY` explicitly unset; backing DB = local
docker Postgres (`macro-pulse-db-1`, healthy); no orphan uvicorn at start.

## 1. Focused tests (round-3 pre-commit, on ui-editorial-refinement-connector)

```
env -u NEON_DATABASE_URL -u FRED_API_KEY .venv/bin/python -m pytest tests/test_views.py tests/test_labels.py -q
→ 77 passed in 0.19s   (exit 0)
```

Run after materializing iCloud-evicted files; the same command had hung >300 s
before materialization (see baseline-inventory.md, intermittent fault record).

## 2. Full suite

```
env -u NEON_DATABASE_URL -u FRED_API_KEY .venv/bin/python -m pytest --ignore-glob='tests/* 2.py' -q
→ 774 passed, 1 warning in 451.55s (0:07:31)   (exit 0)
```

The warning is a pre-existing StarletteDeprecationWarning from
fastapi/testclient.py (third-party, not project code). The `--ignore-glob`
excludes 20 gitignored Finder-duplicate files (`tests/test_* 2.py`); without
it collection fails on duplicate module names.

## 3. Service smoke module

```
env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src .venv/bin/python -m macropulse.smoke
→ MacroPulse query service smoke test passed: {'status': 'ok', 'data_mode': 'database'}   (exit 0)
```

## 4. Running-app browser smoke

Harness: `scripts/smoke_browser.js` (playwright-core 1.66.0 driving the system
Chrome headless). Services: API uvicorn :8000 + Streamlit :8130, both running
from `~/venvs/mp-u01` (a venv outside iCloud); backing DB = local docker
Postgres. Run:

```
DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000 \
  NODE_PATH=/tmp/node_modules node scripts/smoke_browser.js
→ SMOKE RESULT: PASS   (exit 0)
```

Report: `evidence/U01/browser/smoke-report.json` (`passed: true`,
`briefingGenerationTriggered: false`). Screenshots: `evidence/U01/browser/*.png`.

| session | steps | elapsed | consoleErrors | pageErrors | failedRequests | stException | plotly | dataframes |
|---|---|---|---|---|---|---|---|---|
| fresh | 8 | 23.3 s | 0 | 0 | 0 | 0 | 2 | 5 |
| warm (reload) | 9 | 23.6 s | 0 | 0 | 2 | 0 | 2 | 5 |

Both sessions visited all four tabs (Country, Comparison, Provenance, AI
briefing), performed ONE country change (default `BRA — Brazil` → `CHN —
China`), captured a mobile 390×844 snapshot (desktop 1440×900), and asserted the
"Generate briefing" button is visible — NEVER clicked (no paid LLM generation).
No Plotly JS / DataFrame CSS failure was observed: `plotlyMentioned=false` and
`dataframeCssMentioned=false` in both sessions; every tab rendered 2 Plotly
charts and 5 DataFrames with 0 exception widgets.

Observed non-fatal failed requests (warm session only, recorded verbatim;
external requests aborted during the reload, not app functionality):
- `GET https://data.streamlit.io/metrics.json :: net::ERR_ABORTED` (Streamlit telemetry)
- `GET https://fonts.googleapis.com/css2?family=Spectral:wght@500;600&display=swap :: net::ERR_ABORTED` (editorial web font)

### Intermittent fault encountered and remediated (observed, not guessed)

The first smoke attempt timed out waiting for the "Country view" tab. A live
probe showed the app container present but the script still running (status
widget "Stop"), no tabs, no exception widget, no console/page errors.
`find src -type f -flags +dataless` counted **168 iCloud-evicted files** under
`src/`; the dashboard script was blocked importing evicted `src/macropulse`
modules before reaching `st.tabs` (`app/dashboard.py:478`). Remediation per
`baseline-inventory.md`: parallel reads
(`find src -type f -flags +dataless -print0 | xargs -0 -P 12 -n 40 cat > /dev/null`)
cleared the flag (`src/` → 0 dataless); the dashboard then rendered all tabs.

A second attempt failed only at the country-change step: this Streamlit build
renders selectbox options as `<div role="option">` (react-aria), not
`<li role="option">`. A DOM probe confirmed 10 country options under
`[role="option"]` and 0 under `li[role="option"]`; the harness selector was
corrected to `[role="option"]`. The third attempt passed both sessions. No
application code was changed — only the smoke harness selector.
