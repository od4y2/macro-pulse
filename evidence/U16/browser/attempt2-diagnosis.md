# U16 browser smoke — attempt 2 diagnosis (2026-12-16)

**Result:** FAIL at the NEW u16-dashboard-ux session, step 4 (Brazil connect-all
bridge styling). All 18 pre-existing sessions PASSED; steps 1–3 of the new
session passed again (fold `4 cards + dates above 900px`, sparkline, native
first, BRA Unavailable, mobile mode entry). The attempt-1 marker-count fix
worked: step 4 now passed the Observed-Points grid-identity + 5-non-null
assertions and the connect-all `sameJson` bridge-endpoint comparison.

**Failure:** `u16 BRA bridge not visual-only dashed` (scripts/smoke_browser.js:5228).

**Root cause — a MISSING FIELD in the keyed chart extractor, not an application
defect.** The assertion reads `b.dash` on each bridge trace, but
`extractComparisonChart` (the keyed `.st-key-<key>` extractor used by the u16
session) did not include a `dash` property in its trace mapping, so `b.dash`
was `undefined` and `b.dash !== "dash"` threw. The sibling `extractCharts`
extractor DOES return `dash: (t.line && t.line.dash) || null` (line 831), and
the u041/u05 sessions verify dashed bridges through it / `assertChartMatchesApi`
(line 963) — which PASSED in this same run on the same data. The dashboard's
bridges ARE dashed (`line.dash == "dash"`); only the u16 extractor omitted the
field.

**Fix (harness-only, additive):** added `dash: (t.line && t.line.dash) || null`
to `extractComparisonChart`'s trace mapping, making the keyed extractor
consistent with `extractCharts`. No existing consumer of
`extractComparisonChart` reads `dash`, so no other session's behavior changes;
no assertion weakened. The u16 step-4 styling assertion (dash=="dash",
showlegend===false, hoverinfo==="skip") now reads a real field.

**No application code changed.** Python gates (full pytest 2316, ruff, CLI
smoke) unaffected by this JS-only edit. Browser smoke re-run in full
(attempt 3) as the final gate.