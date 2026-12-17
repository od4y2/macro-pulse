# U16.3 browser smoke summary (final tree, 2026-12-17)

No screenshots, videos or browser traces: `MACROPULSE_SMOKE_NO_CAPTURE=1`
on every run; zero PNG/webm files written (log lines print nominal paths
only). Reports carry repo-relative paths; no private home path enters Git.

## Staging (union dataset) — attempt 5 PASS

`DASH_URL=http://127.0.0.1:8131 API_URL=http://127.0.0.1:8001`,
`MACROPULSE_SMOKE_PINS=evidence/U16.2/staging-pins.json`,
`MACROPULSE_SMOKE_SENTINEL=1`. **STAGING_BROWSER_EXIT=0, SMOKE RESULT: PASS,
report passed=true — 21 sessions, 191 steps, pageErrors=0 everywhere.**
Console errors / failed requests are 0 for every session except the
INTENTIONAL asset-block isolation (27 / 1 = the route-blocked Plotly bundle;
text summary + tables survive, 0 stException).

All unit flow flags true: u03CoverageFlow, u04OverviewFlow,
u041DisplayModesFlow, u05ComparisonFlow, u06IndexedFlow, u07ResearchLabFlow,
u08RegressionFlow, u09RevisionFlow, u10ReplayFlow, u11BriefingFlow,
u12IntegrationFlow, u14Gdpc1Flow, u15GdpRatesFlow, u16DashboardUxFlow,
**u163OverviewLayoutFlow**; chartAssetIsolation true;
**briefingGenerationTriggered=false** ("Generate briefing" visible, NEVER
clicked — zero paid requests).

**sentinelPanel=true** — db-sentinel session (3 steps): alias
"staging-local", normalized_observations 16065, alembic_head b7e3f1a9c2d4,
host_tail 9 chars, sanitized=true (no connection URL, no password field);
panel collapsed again afterwards.

NEW u163-overview-layout session (10 steps, 31.3s, 0 errors):
initial-load → USA cards+dates+status line above the 1440×900 fold
("4 of 4 headline series · World Bank + FRED · freshness: lagging") →
BRA switch (policy Unavailable in order, "3 of 4 headline series ·
World Bank · freshness: current") → USA restored → return from Research lab
→ 1366×768 no-clipping (4 cards, scrollWidth ≤ clientWidth, no horizontal
overflow) → mobile 390×844 one-column stack, first card value+period in
viewport, no overflow → rounded GDP card reconciled to the FULL-PRECISION
Country table (USA, Real GDP growth) → briefing button visible → briefing
inspected-only, zero paid, no duplicate observations.

u16-dashboard-ux (12 steps) PASS confirms the fold fix end-to-end on the
union dataset; the three U04.1 display modes, byte-identical exports and
the Plotly-blocked native fallback all stay green.

## Local regression (default pins) — PASS

`DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000`, no pins
override, no sentinel. **LOCAL_BROWSER_EXIT=0, SMOKE RESULT: PASS, report
passed=true — 20 sessions, 188 steps, pageErrors=0**, session names and
counts identical to the staging run minus db-sentinel; u163OverviewLayoutFlow
and u16DashboardUxFlow true; briefingGenerationTriggered=false; zero
captures. Local USA policy 3.63@2026-08-01 (0 pp) vs staging 3.75@2026-09-01
(+0.12 pp) — the dataset-aware pins hold on BOTH datasets.

## Attempt history (all preserved; no assertion ever lowered)

1. FAIL — stale heatmap ramp pin in the harness (pre-DESIGN tokens); synced
   to [SELECTED, BORDER, ACCENT, ACCENT_HOVER] with strict full-ramp equality
   unchanged. `attempt1-smoke-report-FAIL.json`.
2. FAIL — u16 fold: 2/4 metrics above 900px (real product regression from
   the DESIGN 16px root + status caption). Fixed product-side (subheader
   removal, picker+status columns, keyed container + merged equal-halves
   footer, scoped 0.25rem rhythm, sparkline width 14). See
   `attempt2-diagnosis.md`.
3. FAIL — u163 step 7: the multiselect options popover stayed open after
   indicator narrowing and its overlay intercepted the AI-briefing tab
   click. Fixed in the harness helper (Escape after the chart-title wait;
   selection unchanged). See `attempt3-diagnosis.md`.
4. FAIL — db-sentinel: alias "local-dev" != pinned "staging-local" because
   the staging Streamlit restart lacked `MACROPULSE_DB_ALIAS`. Fixed by
   restarting the service with the full U16.2 environment (pid 21505);
   DOM probe confirmed the alias before re-running. See
   `attempt4-diagnosis.md`.
5. PASS — 21/21 staging + 20/20 local on the final tree.

Raw consoles (`attempt*-run.txt`, `run-*.log`, `browser-*-run.txt`) are
preserved UNTRACKED per the U16.2 Git evidence-hygiene decision; the
committed evidence is the sanitized structured reports (final PASS +
attempt FAIL jsons) and the diagnosis notes.

## Services

Local API :8000 + Streamlit :8130 (pid 23716, local docker :5432); staging
API :8001 + Streamlit :8131 (pid 21505, union docker :5435/staging,
`MACROPULSE_DB_ALIAS=staging-local`). Both APIs `ok / database`. No Neon
production access during the browser gates; no paid call; no capture.