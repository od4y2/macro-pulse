# U16.3 staging browser attempt 4 — failure diagnosis (2026-12-17)

Run: `run-2026-12-16T23-09-12-710Z.log`, report `attempt4-smoke-report-FAIL.json`
(20 sessions passed — ALL core sessions incl. u16-dashboard-ux (fold) and
u163-overview-layout (10 steps, the Escape fix verified end-to-end) — then
fail-fast abort inside the 21st session, db-sentinel). Console:
`attempt4-run.txt`, `STAGING_BROWSER_EXIT=1`.

## Failure (service environment configuration, NOT product or harness)

`SMOKE FAILURE: Error: sentinel alias "local-dev" != pinned "staging-local"`.

The staging Streamlit :8131 had been restarted earlier in this unit WITHOUT
`MACROPULSE_DB_ALIAS=staging-local` in its environment. The sentinel panel
reads that operator-label env var (default "local-dev" — the U16.2 contract:
defaults are operator labels, not proof), so the panel honestly reported the
default while the pin (derived from the U16.2 staging service configuration)
expects "staging-local". The dataset itself was correct (staging union
:5435/staging); only the alias label was missing.

## Fix (environment only; no assertion, product or harness change)

Restarted staging Streamlit :8131 with the full U16.2 environment:
`DATABASE_URL=…@127.0.0.1:5435/staging`, `MACROPULSE_API_URL=http://127.0.0.1:8001`,
`MACROPULSE_DB_ALIAS=staging-local` (new pid 21505). A DOM probe of the
rendered sentinel panel confirmed alias "staging-local" before re-running.
The pin stays at full strength — the service was misconfigured, not the test.

Attempt 4 also CONFIRMS the two earlier fixes on the final product tree:
u16 fold PASS (attempt-2 product fix) and u163 steps 1–10 PASS incl. the
AI-briefing tab click after indicator narrowing (attempt-3 Escape fix).