# U16 browser smoke — final green run (attempt 4)

Command:
`DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000 NODE_PATH=/tmp/node_modules EVID_DIR=evidence/U16/browser node scripts/smoke_browser.js`
Run log preserved as `browser/attempt4-run.log` (`run-2026-12-16T12-11-52-015Z.log`),
report as `browser/attempt4-smoke-report.json` (== `browser/smoke-report.json`).
**SMOKE RESULT: PASS · `passed: true` · 19/19 sessions · 0 page errors everywhere.**
Viewports: desktop 1440×900, mobile 390×844. `briefingGenerationTriggered: false`.

| Session | Steps | pageErrors | consoleErrors | Passed |
|---|---|---|---|---|
| cold-1 / cold-2 / cold-3 | 8 / 7 / 7 | 0 | 0 | yes |
| warm-switch | 8 | 0 | 0 | yes |
| asset-block | 6 | 0 | 27 (expected: blocked Plotly bundle noise, recorded not failed) | yes |
| u03-coverage | 6 | 0 | 0 | yes |
| u04-overview | 13 | 0 | 0 | yes |
| u041-display-modes | 17 | 0 | 0 | yes |
| u05-comparison | 11 | 0 | 0 | yes |
| u06-indexed | 10 | 0 | 0 | yes |
| u07-research-lab | 10 | 0 | 0 | yes |
| u08-regression | 9 | 0 | 0 | yes |
| u09-revision | 8 | 0 | 0 | yes |
| u10-replay | 9 | 0 | 0 | yes |
| u11-briefing | 9 | 0 | 0 | yes |
| u12-integration | 11 | 0 | 0 | yes |
| u14-gdpc1 | 7 | 0 | 0 | yes |
| u15-gdp-rates | 10 | 0 | 0 | yes |
| **u16-dashboard-ux** | **12** | **0** | **0** | **yes** |

## u16-dashboard-ux steps (all passed)

1. initial-load
2. overview-four-cards+dates-above-fold+sparkline+native-first
3. bra-unavailable-policy-rate
4. mobile-in-page-chart-mode-entry-synced-no-overflow
5. brazil-5-point-0-0-4-bridges-preserved
6. cpi-mixed-latest-dates-named
7. monthly-common-annual-mean-definition-coverage-no-common
8. research-results-before-tables-identical-exports
9. provenance-full-vintage-collapsed-revision-replay-lead
10. plotly-bundle-blocked-native-fallback-survives
11. briefing-button-visible:true (NOT clicked)
12. all-tabs-revisited-briefing-inspected-only

## Key real-data observations (from the report, not synthetic)

- **Desktop fold (1440×900):** all four metric boxes AND their date captions
  inside the fold — row 1 top 628/bottom 678, row 2 top 771/bottom 821 (≤900);
  date captions e.g. `2025-01-01 · -0.63 pp vs 2024-01-01 (down)`. Sparkline
  present (`u16OverviewSparkline: true`). Native plain-text summary renders
  BEFORE the cards (preamble count 10, value bullets 19).
- **USA cards:** 2.16 % per year / 2.95 % per year / 4.2 % / 3.63 % per annum;
  4 trend charts with served x-ranges. **BRA:** policy card `Unavailable`
  (catalog covers USA only), 3 trend charts; USA restored afterwards.
- **Mobile 390×844:** in-page "Chart display mode" expander with the three
  radios; Observed Points → Connect All Observations → Continuous Segments all
  sync with the sidebar selectbox; `scrollWidth 390 == innerWidth 390`
  (no horizontal overflow); 0 stException.
- **Brazil survey (account ownership):** Observed Points = ONE markers trace
  over the full 66-period served grid with exactly **5** non-null observed
  values (2011/2014/2017/2021/2024); bridges **0 / 0 / 4** for
  Observed / Continuous / Connect-All; Connect-All bridges dashed visual-only.
- **cpi mixed latest dates:** notice names every economy's own date
  (USA 2024-01-01 vs the other nine 2025-01-01) and states these are not a
  common-period comparison.
- **Annual basis (monthly policy rate, opt-in checkbox):** common annual mean
  **2025 = 4.2124999999999995** recomputed independently from the API's monthly
  rows and EQUAL to the bar's y; definition caption always precedes the bars;
  coverage note names excluded incomplete years (USA 1954 6/12, USA 2026 8/12
  missing Sep–Dec); adding BRA yields the explicit
  "No common complete annual year." recovery (USA 2025; BRA none).
- **Research results-first:** fit table top 2777 < pairs 2879 < exclusions 3288;
  pairs CSV **34 rows byte-identical** across Continuous Segments and Connect
  All Observations; **0 extra API requests** for the mode switch.
- **Provenance:** full-vintage expander collapsed by default (`<details open>`
  false), Revision explorer + Historical replay headings lead; expanded
  sr-only grid `aria-rowcount 67`; re-collapsed afterwards.
- **Failed chart bundle (isolated context, /plotly/i aborted):** native summary
  preamble 10 + value bullets 19 still render, 0 visible Plotly plots,
  0 stException; the 27 console errors are the blocked-asset noise (recorded).
- **u16 session total extra API requests: 0** (view-only unit; all data already
  served from the U15 store).

## Visual-inspection captures (scroll-position viewport shots)

Streamlit scrolls inside an internal container, so `fullPage` screenshots only
capture the viewport; the changed below-fold regions were additionally captured
scrolled into view and inspected by eye (no clipping, no hidden fallback, no
layout defect): `u16-dashboard-ux-research-results-region.png`,
`u16-dashboard-ux-provenance-expanded-region.png`,
`u16-dashboard-ux-policy-annual-region.png`, plus the session shots
`…-overview-desktop-after.png`, `…-overview-mobile-after.png`,
`…-overview-bra-unavailable.png`, `…-bra-connect-all-bridges.png`,
`…-cpi-mixed-latest-dates.png`, `…-policy-annual-mean.png`,
`…-policy-annual-no-common.png`, `…-provenance-full-vintage-expanded.png`,
`…-overview-plotly-blocked.png`. Before/after comparison: `../visual-comparison.md`.

## Attempt history (harness-only fixes; NO application code changed)

- attempt 1 (`attempt1-*`): u16 step 4 summed markers-trace x.length (66-grid)
  instead of counting non-null observed (5). Fixed to grid-identity + 5 observed
  + series-title pin (strengthened).
- attempt 2 (`attempt2-*`): `extractComparisonChart` lacked the `dash` field so
  the visual-only dashed-bridge assertion read undefined. Added the field
  (additive; `extractCharts` already had it).
- attempt 3 (`attempt3-*`): two DOM assumptions — the fit table's sr-only grid is
  horizontally virtualized (9 of 10 headers; exact 10-header equality never
  matched) and the provenance collapse probe used `isVisible()` (true even when
  collapsed because Streamlit clips via a zero-height wrapper) plus a
  `stSubheader` selector (actual testid is `stHeading`). Fixed to a stable
  left-prefix fit signature and `<details open>` asserted in both directions.
- attempt 4: **PASS 19/19**. Each diagnosis file states the root cause, the fix,
  and that no assertion was weakened; failed reports/logs are preserved.