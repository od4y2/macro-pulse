# U01 Browser Smoke Harness — how to re-run

Harness: `scripts/smoke_browser.js` (playwright-core driving the system Chrome
at `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`, headless).
Dependency: `npm install` (devDependency `playwright-core`; no browser
download — the installed Chrome is used).

## Prerequisites (start these first; the harness never starts services)

1. Local docker Postgres healthy: `docker compose up -d db`
2. API on :8000:
   `PYTHONPATH=src .venv/bin/python -m uvicorn macropulse.api.main:app --port 8000`
   (with `NEON_DATABASE_URL` unset so the local docker DB backs it)
3. Dashboard on :8130:
   `PYTHONPATH=src .venv/bin/streamlit run app/dashboard.py --server.port 8130 --server.headless true`

## Run

```
DASH_URL=http://127.0.0.1:8130 node scripts/smoke_browser.js
```

Environment overrides: `DASH_URL` (default http://127.0.0.1:8501),
`API_URL` (default http://127.0.0.1:8000, health-probed before start),
`EVID_DIR` (default evidence/U01/browser), `CHROME` (executable path).

Exit codes: 0 = pass, 1 = smoke failure (step failed or console/page errors
observed), 2 = environment unreachable (start the services first).

## What it does

- Probes API /health and the dashboard URL; exits 2 if either is down.
- Session `fresh`: brand-new isolated browser context, first visit → waits for
  the app container + first tab → screenshots load state → visits all four
  tabs in order (Country, Comparison, Provenance, AI briefing) → performs ONE
  country change in the Country view (second option in the "Country"
  selectbox) → mobile-viewport snapshot (390×844; desktop is 1440×900) →
  asserts the "Generate briefing" button is visible and NEVER clicks it.
- Session `warm`: second isolated context → initial load → RELOAD → same
  four-tab + country-change pass.
- Records per session: steps, elapsed ms, every console error / page error /
  failed request verbatim, screenshots (full page) under `EVID_DIR`, and a
  classification flag that is set ONLY when captured error text actually
  mentions "plotly" or "dataframe"/"stylesheet" — failures are recorded, never
  guessed at.
- Writes `EVID_DIR/smoke-report.json` (machine-readable, includes
  `briefingGenerationTriggered: false`).

## Known environment caveat (2026-12-15)

The project directory is iCloud-synced; evicted (`dataless`) files stall
imports/reads intermittently. If a service or test run hangs with near-zero
CPU, re-materialize first (see evidence/U01/baseline-inventory.md,
"Intermittent fault record") and re-run.
