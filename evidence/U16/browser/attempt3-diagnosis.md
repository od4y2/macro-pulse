# U16 browser smoke — attempt 3 diagnosis (harness-only)

Run: `run-2026-12-16T11-41-08-853Z.log` (preserved as `attempt3-run.log`),
report preserved as `attempt3-smoke-report.json`.
Result: `passed: false`, `u16DashboardUxFlow: false`; **all 18 pre-existing
sessions/flows true** (cold-1/2/3, warm-switch, asset-block, u03…u12, u14, u15).
Failure point: new `u16-dashboard-ux` session, step 7, message
`u16 research: fit/pairs/exclusions keyed tables not all present`.
Steps 1–6 of the u16 session passed (desktop fold, sparkline, native-first
summary, BRA Unavailable, mobile mode sync without overflow, Brazil survey
0/0/4 dashed bridges, cpi mixed latest dates, annual mean vs independent API
recomputation, no-common-annual recovery).

## Root causes (two DOM assumptions in the NEW harness assertions)

Live probes (`/tmp/probe_dom3.js`, `/tmp/probe_research_prov.js`) established:

1. **Fit-table header signature was too strict.** The glide-data-grid sr-only
   accessibility grid IS horizontally virtualized: with the default viewport it
   exposes 9 of the 10 fit columns
   (`n, slope, intercept, Pearson r, R², slope SE, 95% CI low, 95% CI high, df`)
   — the trailing `status` column is outside the rendered column window. Exact
   equality against `FIT_TABLE_HEADERS` (10 entries) therefore never matched and
   `fit` stayed `null`. (The pre-existing `readGridByHeaders` helper already
   tolerates this, which is why u08 passed.)
2. **Provenance collapse probe used the wrong signal and the wrong heading
   selector.** Streamlit 1.68 clips collapsed expander content inside a
   zero-height wrapper, so the inner `[data-testid=stDataFrame]` keeps layout
   rects (`getClientRects().length == 1`, `display: inline-block`) and
   Playwright `isVisible()` returns true even while the expander is closed —
   a screenshot (`/tmp/prov_default.png`) confirms the table is NOT painted and
   the chevron is closed. The authoritative signal is `<details open>`.
   Additionally `st.subheader` renders as `DIV[data-testid=stHeading]`, not
   `stSubheader`/`h3`, so the revision/replay heading probe returned `[]`.

## Fixes (scripts/smoke_browser.js only — NO application code changed)

- `assertResearchResultsOrder`: classify the fit table by its stable LEFT prefix
  `n / slope / intercept` plus `Pearson r` (unique vs the window table, whose
  first header is `window`); pairs/exclusions signatures unchanged. The predicate
  is inlined inside both browser-side closures (no Node-side closure capture).
  Ordering assertion unchanged: `fit.top < pairs.top < exclusions.top`.
- Step 8: collapse asserted via `details.hasAttribute("open") === false` before
  expanding and `=== true` after the summary click (waitForFunction), then
  `=== false` again after re-collapsing; heading probe switched to
  `[data-testid="stHeading"]:visible`. Grid read still waits for ATTACHMENT and
  reads `aria-rowcount` as an attribute (sr-only grid contract).

No assertion was weakened: the fit match still requires four distinctive
headers, and the collapse check is now asserted in BOTH directions (closed by
default, open after click, closed again) instead of a single unreliable
visibility probe.

## Pre-run verification of the fixes (live DOM, before attempt 4)

`/tmp/probe_fix_verify.js` against the running dashboard:
`RESEARCH_ORDER {"fit":3048.2,"pairs":3150.2,"excl":3559.3} ORDER_OK true`;
`PROV_COLLAPSED_DETAILS_OPEN false`; headings `["Revision explorer","Historical replay"]`;
`PROV_EXPANDED_ARIA 67`; `PROV_RECOLLAPSED_OK true`.
`node --check scripts/smoke_browser.js` → SYNTAX_OK.