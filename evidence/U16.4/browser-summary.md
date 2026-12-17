# U16.4 browser smoke summary (zero captures)

Harness: scripts/smoke_browser.js, MACROPULSE_SMOKE_NO_CAPTURE=1 (no screenshots/
traces/video). Chrome system binary via playwright-core. Content-based waits.

## Final results (committed evidence)
- Staging: evidence/U16.4/browser-staging/smoke-report.json — PASS, exit 0.
  22 sessions (21 core + db-sentinel), 201 steps, pageErrors 0 everywhere.
  Flow flags true: u164ChartComparisonFlow, u163OverviewLayoutFlow,
  u16DashboardUxFlow, all earlier unit flows. sentinelPanel true.
  briefingGenerationTriggered false (Generate visible, never clicked; zero paid).
  PINS=evidence/U16.2/staging-pins.json, SENTINEL=1.
  db-sentinel: alias staging-local, normalizedObservations 16065,
  alembicHead b7e3f1a9c2d4, hostTailLength 9, sanitized true (no URL/password).
- Local default regression: evidence/U16.4/browser-local-regression/smoke-report.json
  — PASS, exit 0. 21 sessions, 198 steps, pageErrors 0. Identical core session
  names/counts minus db-sentinel (env-gated OFF). u164ChartComparisonFlow true.
- Captures: 0 PNG files in both evidence dirs (verified by find).

## u164-chart-comparison session (10 steps, both stacks)
1. initial-load
2. empty-intersection-recovery-button-count-and-names — USA-only policy rate,
   BRA+CHN selected -> primary button key comparison-recover-covered, label
   exactly "Select 1 covered: USA".
3. recovery-click-selects-covered-refreshes-chart — click -> selection [USA],
   line redraws (no stale figure), stException 0.
4. partial-support-caption-names-unsupported-keeps-selection — USA+BRA ->
   caption "Not covered for this indicator: BRA (kept in selection; no values
   inferred)."; both kept; USA line still draws.
5. ten-country-horizontal-legend-focus-identity — GDP All covered (10):
   legend orientation h, 10 entries, exactly one 2.5-width focus line + direct
   label, nine 1.75 context lines, autosize true, height 420.
6. common-period-bar-independent-api-parity — default 3, bar values/periods
   equal an independent API expectation (commonPeriodExpectation).
7. display-toggle-zero-extra-observations-fetch — Line->bar->Line + connect_all
   ->continuous adds 0 /observations requests (cache-warm; mode/view not a
   cache-key dimension).
8. mobile-390-no-horizontal-overflow — scrollWidth 390 == innerWidth 390,
   stException 0.
9. briefing-inspected-only-zero-paid-no-duplicate-observations.
10. (session close) — observations 0 duplicate, 0 paid.

## Attempt history (honest; no assertion ever lowered)
- Staging attempt 1: FAIL exit 1, aborted at u164 (20 sessions recorded; the
  aborted u164 session is absent from report.sessions per the fail-fast schema).
  Cause: `u164 legend orientation "null" != h`. The running Streamlit processes
  (staging pid 21505 started ~07:25, local pid 23716 ~06:38) predated the
  view-module edits (theme.py mtime 08:19, charts.py 08:31) and held STALE
  sys.modules — the dashboard.py recovery button (main script, re-executed on
  rerun) worked, but the imported theme.layout_update legend change was not
  loaded. Fresh-import pytest (2462) and AppTest behavior tests already passed.
  Fix: RESTART both Streamlit processes per docs/OpsRunbook.md L196-197
  ("RESTART ... after any dashboard/view-module change — Streamlit caches
  imported modules"), environment-only, preserving the staging env
  (DATABASE_URL :5435/staging, MACROPULSE_API_URL :8001,
  MACROPULSE_DB_ALIAS=staging-local). New pids: local 80330, staging 80332.
  Pre-rerun probes confirmed legend orientation h / b 76 / autosize / height 420
  and sentinel alias staging-local / 16065 / b7e3f1a9c2d4 BEFORE re-running.
  The attempt-1 FAIL report/log were superseded by the attempt-2 PASS in the
  same EVID_DIR (this summary records the diagnosis; no assertion was changed).
- Local attempt 1: stopped mid-u16 (would hit the same stale-module legend
  failure); superseded by the post-restart PASS.
- Staging attempt 2 + local attempt 2 (post-restart): both PASS, exit 0.

## Services at gate time
local API :8000 + Streamlit :8130 (pid 80330, local docker :5432);
staging API :8001 + Streamlit :8131 (pid 80332, union :5435/staging,
alias staging-local). Both /health {"status":"ok","data_mode":"database"}.
Raw console logs preserved UNTRACKED (browser-*-run.txt); the sanitized
smoke-report.json files are the committed evidence.
