# U16 browser smoke — attempt 1 diagnosis (2026-12-16)

**Result:** FAIL at the NEW u16-dashboard-ux session, step 4 (Brazil survey).
All 18 pre-existing sessions PASSED (report: attempt1-smoke-report.json,
log: attempt1-run.log, run-2026-12-16T11-06-08-861Z.log). Steps 1–3 of the new
session passed BEFORE the failure, including the headline U16 fold assertion:
`u16 overview fold: 4 cards + dates above 900px`, the decorative sparkline,
native-summary-first, BRA Unavailable policy card, and the mobile in-page
chart-mode entry (two-way sync, no overflow).

**Failure:** `u16 BRA observed markers 66 != 5` (scripts/smoke_browser.js:5209).

**Root cause — a WRONG NEW ASSERTION, not an application defect.** The U04.1
contract (pinned by the u041-display-modes session, which PASSED in this same
run on the same data) is that Observed Points mode renders ONE markers-only
trace whose x/y arrays are the FULL served grid (66 annual periods 1960–2025
for the BRA Findex survey); missing values stay null and are simply not drawn
by Plotly — never interpolated, never zero-filled, never dropped from the
exported grid. The five observed waves (2011/2014/2017/2021/2024) are the five
NON-NULL values. My new step-4 assertion incorrectly summed `x.length` (the
66-period grid) and demanded 5, confusing the served-grid length with the
observed-point count.

**Fix (harness-only, assertion STRENGTHENED, never weakened):** step 4 now
pins, exactly like u041:
- the country chart title is the survey series ("Account ownership");
- exactly ONE markers-only trace in Observed Points mode;
- its x AND y arrays are identical to the API served grid (`sameJson`);
- exactly 5 non-null observed values;
- zero bridges.
Also hardened step 8: the expanded provenance glide grid is waited for by
ATTACHMENT (never visibility — the sr-only [role=grid] lesson from U15) and
aria-rowcount is read as an attribute.

**No application code changed.** The dashboard behavior was already correct
(u041 passed on the identical data path). Python gates (full pytest 2316,
ruff, CLI smoke) are unaffected by this JS-only edit; the browser smoke is
re-run in full (attempt 2) as the final gate.