# U16.3 staging browser attempt 3 — failure diagnosis (2026-12-17)

Run: `run-2026-12-16T22-45-00-841Z.log`, report `attempt3-smoke-report-FAIL.json`
(19 sessions passed — including u16-dashboard-ux, confirming the fold fix —
then fail-fast abort inside u163). Console: `attempt3-run.txt`,
`STAGING_BROWSER_EXIT=1`.

## Failure (harness interaction bug, NOT a product regression)

u163 steps 1–6 all passed (USA fold at 1440×900, USA→BRA→USA, Research
return, 1366 no-clipping, mobile stack, restored fold + GDP card↔Country
table full-precision reconciliation). Step 7 then timed out:
`locator.click … waiting for getByRole('tab', { name: 'AI briefing' })`.

Reproduced with a DOM-dump probe: all six tabs present, zero stException,
app healthy — but the Country indicator multiselect's options popover was
still OPEN (Streamlit keeps it open after a selection). u163 is the first
session to click a tab immediately after `selectCountryIndicatorOnly` with
only `page.evaluate` calls in between (grid scroll/read never dismiss the
popover), so the overlay intercepted the tab click. Earlier sessions always
had an intermediate real click that closed it.

## Fix (interaction hygiene; no assertion changed)

`selectCountryIndicatorOnly` now presses Escape after the chart-title wait
to dismiss the popover without changing the selection. Verified with the
same repro probe: BRIEFING CLICK OK. All other callers are unaffected
(Escape on an already-closed popover is a no-op).

The product tree is unchanged by this fix; the 2432-pass full suite remains
valid (smoke_browser.js is not a pytest input — test_overview.py mentions it
in a docstring only).