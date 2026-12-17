# R02 · Data Integrity and Pagination — browser smoke summary

RUN refactor-20261217 · BRANCH codex/macropulse-refactor-20261217 ·
PREV(R02) b5917c924d25926ffff517636b37da73d9936065 (verified R01 tag peeled).

## Run identity

- Harness: `scripts/smoke_browser.js` (unchanged; no large rewrite — R08's job).
- `MACROPULSE_SMOKE_NO_CAPTURE=1` · `MACROPULSE_SMOKE_ONLY=cold-1,warm-switch,u03-coverage,u05-comparison,u12-integration,u167-releases-timeline`.
- Pins: `evidence/U16.2/staging-pins.json` (dataset-aware, derived from staging).
- **NEW worktree-based services** (NOT the original staging :8001/:8131, which
  serve ORIGINAL repo src and are invalid for R02's changed journey):
  dash **http://127.0.0.1:8132** (pid 57617), api **http://127.0.0.1:8002**
  (pid 57616); cwd=WORKTREE, PYTHONPATH=WORKTREE/src; import identity verified
  before start (`client.__file__` under worktree, `_get_all` has `identity_keys`,
  `list_metrics` source contains `versions.any`). Data: read-only local staging
  union 127.0.0.1:5435/staging (benign public local dev credential pair already
  in scripts/u16_2_staging_union.py). No Neon, no paid, no writes.
- Viewports: desktop 1440×900 + mobile 390×844.
- Run window 2026-12-17T09:59:57Z → 10:05:16Z; **wall 319.42s**; report
  generatedAt 2026-12-17T10:05:16.055Z. `SMOKE RESULT: PASS`, exit 0.

## Executed-session verification (empty selection ≠ success)

`sessions_reported: 6` · `requested: 6` · report `passed: true`. All six named
scenarios ACTUALLY EXECUTED (each present in report.sessions with a full step
list); none aborted, none skipped.

| session | mode | steps | elapsedMs | console | page | failedReq | passed |
|---|---|---|---|---|---|---|---|
| cold-1 | cold | 8 | 19755 | 0 | 0 | 0 | true |
| warm-switch | warm-switch | 8 | 26669 | 0 | 0 | 0 | true |
| u03-coverage | u03-coverage | 6 | 30236 | 0 | 0 | 0 | true |
| u05-comparison | u05-comparison | 11 | 103765 | 0 | 0 | 0 | true |
| u12-integration | u12-integration | 11 | 56910 | 0 | 0 | 0 | true |
| u167-releases-timeline | u167-releases-timeline | 11 | 74102 | 0 | 0 | 0 | true |

55 steps total; **0 console errors, 0 page errors, 0 failed requests across all
six sessions**; `stExceptionWidgets=0` on every tab observation; `plotlyCharts=13`
rendered (this run did not block the Plotly asset — `chartAssetIsolation=false`,
charts rendered natively, `classification.plotlyMentioned=false`).

## Zero paid AI / zero captures

- `briefingGenerationTriggered: false` (report top level).
- Every session logged `Generate briefing button visible=true (NOT clicked)`.
- u12-integration: `u12BriefingInspectOnly.buttonClicked=false`,
  `briefingRequests=0`, `emptyState=true`; `u12TotalBriefingRequests=0`,
  `u12TotalApiRequests=0`. u167: `u167TotalApiRequests=0`.
- **No screenshots/videos/traces written**: `find evidence/R02 -name '*.png' -o
  -name '*.webm' -o -name '*.zip' …` → EMPTY. The report's `shots` arrays are
  NOMINAL repo-relative paths only (NO_CAPTURE=1 skips the write); the sanitized
  run log + smoke-report.json are the committed evidence.

## Changed-journey + preservation assertions (real staging data via NEW client)

The R02 change is `QueryServiceClient._get_all` (completeness) + `/metrics`
count==served. The browser exercises the full read journey through the NEW
worktree client → NEW worktree API → read-only staging union:

- **u12-integration** (the changed journey end-to-end): USA Overview cards
  2.16 % / 2.95 % / 4.2 % / **3.75 % per annum** (the Neon-only Sep-2026 policy
  value preserved in the staging union); `u12SharedValue` gdp_real_growth USA
  2025-01-01 = **2.16138195623856**, overviewCard "2.16 % per year",
  `matchesOverviewCard=true`, `matchesApi=true` (history==chart==API identity).
  Comparison USA GDP bar reconciled to the Overview card AND the API. BRA survey
  three display modes preserved (connect_all: 66 periods / 61 nulls / **4
  bridges**; continuous_segments: **0 bridges**). Provenance historical replay
  honest-UNAVAILABLE (66 groups / confirmedCount 0 / archiveState unavailable —
  nothing fabricated). Mobile 390×844 scrollWidth==innerWidth==390, no overflow,
  no exception. Briefing inspect-only, 0 requests.
- **u05-comparison**: default-3-covered + presets (Default/US–China/All covered)
  + rule caption verbatim; bar/heatmap/line view switches with API identity;
  latest-available disclosure (cpi common 2024-01-01 vs latest 2025-01-01
  showPeriods); policy no-common-period recovery + BRA blank row + matrix
  missing (ariaRowCount 868, allMissing); empty-selection recovery + preset
  restore; Overview heatmap expander USA 4 / BRA 3 (policy absent); BRA cards
  2.29 / 5.02 / 5.97 / **Unavailable** (honest, not displaced); mobile radio
  bar/heatmap no overflow.
- **u03-coverage**: sparse-survey country coverage (observed/grid/srcGaps/
  noRecord/survey true, noDataAlert false) + dense GDP comparison coverage;
  full-history toggles false→true, exceptions=0.
- **u167-releases-timeline** (U16.7 preservation): Overview latest-updates feed
  honest labels (ariaRowCount 9 / painted 8 / confirmedRows 0 / maxRecency
  2026-12-16 / referenceRows 3197); GDPC1 timeline **653 events / 638 confirmed /
  15 revisions** (four date kinds distinct); three-cutoff before-release
  2024-04-24 → after_cutoff / chartTraces 0 (**no look-ahead**); after-first →
  advance only; after-revision **22768.866 → 22749.846 = −19.020 exact**,
  `historyChartCsvIdentity=true`, CSV
  macropulse-timeline-replay-gdp_real_level_usa-USA-2024-01-01.csv; event-type
  filter → 0 named, reset restores ariaRowCount 654, **extraApiRequests=0**
  (cache-neutral); retrieval proxy 66 events / 0 confirmed / nMulti 0 /
  cutoffRadio false (**archive-only, never replay**); mobile no overflow.
- **cold-1 / warm-switch**: cold load + all five tabs + mobile viewport; warm
  country switch to CHN — China, all tabs revisited, briefing button visible.

## Gate result

**PASS** — 6/6 sessions executed, all passed=true, 0 console/page/request errors,
zero paid AI, zero captures, desktop+mobile. The R02 completeness change serves
the full real-data journey correctly and ALL U16.7 features (releases_timeline,
stable cutoff labels, four date kinds, no look-ahead, archive-only proxies,
history==chart==CSV, −19.020 delta, display modes, widget identities/navigation/
defaults/mobile/a11y) are preserved. Evidence: smoke-report.json + sanitized run
log run-2026-12-17T09-59-57-183Z.log (this dir).
