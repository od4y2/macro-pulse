# R01 · Database Safety — browser smoke summary

RUN refactor-20261217 · harness `scripts/smoke_browser.js` via private
`run_smoke.py` · `MACROPULSE_SMOKE_NO_CAPTURE=1` (NO screenshots/videos/traces) ·
target staging services API :8001 / dashboard :8131 (health `ok/database`,
HTTP 200 re-verified immediately before the run) · pins
`evidence/U16.2/staging-pins.json` (staging union :5435, 16065 rows, untouched).
R01 changes NO `src/`/`app/` code; `app/dashboard.py` byte-identical original vs
worktree → running services valid for read-only smoke reuse.

**Result: `sessions_reported 5 == requested 5`, every session `passed=true`,
`SMOKE RESULT: PASS`, wall 239.92s. Zero console errors, zero page errors, zero
failed requests across all five. `briefingGenerationTriggered=false` — Generate
briefing button visible but NOT clicked in every session → ZERO paid AI.**

| Scenario | Mode | Steps | Elapsed | console / page / request errors |
| --- | --- | --- | --- | --- |
| cold-1 | cold | 8 | 19744ms | 0 / 0 / 0 |
| warm-switch | warm-switch | 8 | 25142ms | 0 / 0 / 0 |
| u07-research-lab | u07-research-lab | 10 | 65935ms | 0 / 0 / 0 |
| u12-integration | u12-integration | 11 | 56072ms | 0 / 0 / 0 |
| u166-country-profiles | u166-country-profiles | 12 | 58007ms | 0 / 0 / 0 |

## Per-scenario exercised assertions (from harness step log)

- **cold-1**: initial-load; all six tabs visited (Country/Comparison/Research
  lab/Provenance/AI briefing/Overview); mobile-viewport; briefing button visible
  (NOT clicked). Each tab exceptions=0, plotly/dataframe assets present.
- **warm-switch**: initial-load; tabs; country-change → CHN — China; briefing
  visible (NOT clicked). Warm cache switch exercised.
- **u07-research-lab**: phillips default 34 summary-first acceptance; calendar
  exact lag1 33 cache-neutral; okun pp-change 34 hand-pin; policy-incompatible
  guard + annual-mean 65 fsum-pins; financial-inclusion cross-section 10 at 2024;
  reversed-window honest-state + reset; mobile-research-lab-no-overflow;
  briefing inspected only; all tabs revisited.
- **u12-integration**: overview-entry USA cards shared GDP value == API ground
  truth; comparison USA GDP bar reconciled to overview card AND API; country BRA
  survey three display modes API identity caption identical default restored;
  research-lab healthy; provenance historical replay honest unavailable (not
  fabricated); briefing inspect-only generate-visible-not-clicked zero-paid;
  mobile-no-overflow-no-exception; complete healthy journey all tabs revisited.
- **u166-country-profiles**: profile-snapshot five sections native fallback;
  atomic USA→CHN→BRA→USA no-leak reconciled to raw; non-US rate unavailable named
  BIS alternative; survey-wave prior-is-prior-wave; peer-handoff common-period bar
  stable colors; comparison-tab preseeded same indicator economies; cross-currency
  level refused named alternative no-chart; no-common-period pinned by AppTest (no
  real disjoint pair); mobile-390 profile no-overflow; briefing inspected only
  zero-paid no-duplicate-observations.

## Economic / data-integrity invariants observed

- history == chart == CSV reconciliation (u12 USA GDP overview==comparison==API).
- No look-ahead / honest-unavailable provenance replay (not fabricated).
- Cross-currency level refused with named alternative; no-common-period honest.
- Annual-mean policy metadata pins (65 fsum), exact lag/calendar pins.
- Atomic country switching with no data leak; default restored.
- Zero paid AI generation in every session (Generate never clicked).

Structured report: `evidence/R01/smoke-report.json` (harness; `passed=true`,
`sessions` length 5, only loopback URLs, zero credential/endpoint markers).
Concise session log: `evidence/R01/run-2026-12-17T09-13-43-095Z.log`.