# R03 browser smoke summary (5 scenarios, worktree services)

Run: private run_smoke.py → `node scripts/smoke_browser.js`, exit 0, 154.32s.
Services: OWNED worktree API :8002 (pid 12130) / dash :8132 (pid 12131),
cwd/PYTHONPATH=worktree/src, R03 import identity verified BEFORE start
(LLM_TIMEOUT_MAX 250, guard TTL 900, client idempotency_key + BRIEFING_TIMEOUT
300, dashboard uuid4 per click, PaidPolicy disabled), read-only benign local
staging :5435 data. Pre-existing :8000/:8001/:8130/:8131 (ORIGINAL src) untouched.
MACROPULSE_SMOKE_NO_CAPTURE=1; MACROPULSE_SMOKE_ONLY=cold-1,warm-switch,
u11-briefing,u12-integration,asset-block (all five names verified present in the
harness before the run). Desktop 1440×900 + mobile 390×844.

**Top-level passed: true; sessions_reported 5 == requested 5** (empty selection
≠ success — every requested scenario actually executed with a full step list).
Raw harness log: run-2026-12-17T11-04-22-745Z.log (sanitized; loopback URLs only).

| session | steps | console/page/request errors | elapsed |
|---|---|---|---|
| cold-1 | 8 (initial-load, 5 tabs, mobile-viewport, briefing-button-visible) | 0 / 0 / 0 | 18.9s |
| warm-switch | 8 (5 tabs + country-change re-verify) | 0 / 0 / 0 | 24.0s |
| asset-block | 6 (4 data tabs + briefing; INTENTIONAL fault) | intentional only (below) | 13.9s |
| u11-briefing | 9 (inspect-only briefing journey + mobile) | 0 / 0 / 0 | 35.1s |
| u12-integration | 11 (cross-tab economic identity journey + mobile) | 0 / 0 / 0 | 56.3s |

## asset-block — intentional fault isolation (NOT a defect)

The harness route-blocks the Plotly bundle (`context.route(/plotly/i, abort)`,
smoke_browser.js:4783). Expected observations confirmed: plotlyCharts=0 in every
tab while the NATIVE TEXT SUMMARY SURVIVES (textSummaryPreamble 10,
markdownBlocks 283, valueBullets 22 in Country view), stExceptionWidgets=0
everywhere, pageErrors=[]. The recorded consoleErrors/failedRequests are exactly
the aborted `static/js/PlotlyChart.*.js` fetches (net::ERR_FAILED) — the
simulated asset outage. Pass criterion for this mode is summaryOk && noException
(smoke_browser.js:7352); chartAssetIsolation=true.

## Zero-paid proof (S1)

- briefingGenerationTriggered=false (top level AND per-session).
- u11-briefing is INSPECT-ONLY: buttonVisible=true, buttonClicked=false,
  emptyState=true, defaultCountry "USA — United States"; economy change keeps
  the empty state (no paid call); u11TotalBriefingRequests=0,
  u11TotalApiRequests=0; all tabs revisited, briefing inspected only.
- u12-integration: briefing inspect-only (buttonClicked=false, briefingRequests=0);
  u12TotalBriefingRequests=0, u12TotalApiRequests=0.
- Service env strips ALL LLM_* + MACROPULSE_PAID_* → even a clicked Generate
  could only serve the offline deterministic fallback (no egress). The browser
  smoke made ZERO briefing POSTs → fully read-only against staging.

## Economic / U16.7-preservation identities (u12-integration)

- USA Overview cards: Real GDP growth 2.16 % per year, CPI 2.95 % per year,
  Unemployment 4.2 %, Short-term policy rate 3.75 % per annum (all ok=true).
- Shared GDP value 2.16138195623856 (gdp_real_growth, USA, 2025-01-01):
  matchesOverviewCard=true, matchesApi=true (history==chart==API identity).
- BRA account_ownership_pct three display modes: connect_all 66 periods /
  61 nulls / 4 bridges; continuous_segments 66 / 61 / 0 bridges; observed_points
  switched clean; caption identical; default restored.
- Provenance historical replay: honest "unavailable" (66 groups, 0 confirmed) —
  not fabricated; no look-ahead.
- Mobile 390×844: scrollWidth==innerWidth==390 (u11 + u12), stExceptionWidgets=0;
  cold-1 mobile viewport step passed.

## Captures

ZERO capture files written (find under evidence/R03 for *.png/*.webm/*.zip = 0).
The report's "shots" arrays are NOMINAL paths only (NO_CAPTURE=1 skips the
screenshot calls). No screenshots/videos/traces exist.

## Flags

coldLoads=1, warmCountrySwitch=true, chartAssetIsolation=true,
u11BriefingFlow=true, u12IntegrationFlow=true; all other unit-flow flags false
(not requested under the ONLY filter — expected, not a skip concealment).
sentinelPanel=false (staging sentinel session not requested for R03).