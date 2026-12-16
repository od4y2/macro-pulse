# U15 browser smoke — final PASS + screenshot inspection

Final report: `browser/smoke-report.json` (generatedAt 2026-12-16T10:07:21.067Z,
**passed:true**, 18 sessions, all passed). Final run log:
`browser/run-2026-12-16T09-52-32-444Z.log` (attempt 5). `SMOKE RESULT: PASS`, exit 0.
`briefingGenerationTriggered:false` ("Generate briefing" visible in u11/u12/u15,
NEVER clicked). Desktop 1440×900 + mobile 390×844. Non-asset-block sessions:
consoleErrors=0 pageErrors=0 failedRequests=0; asset-block 27/1 = intentional Plotly
block (native summary survives). The three U04.1 chart display modes preserved
(u041-display-modes green, 17 steps).

## The 18th session `u15-gdp-rates` (10 steps, 15 shots, 68445ms, 0/0/0)
- GDP USA+CHN common-base index: base **1960-01-01**, **66** eligible common bases,
  baseValues USA 3715459348000 / CHN 1116839236334.34, **bothAtBase100:true**,
  indexed toggle **cache-neutral (0 extra /observations)**; ys match the independent
  100×GDP/GDPbase calc; y-axis "Index (1960-01-01 = 100)"; relative-growth legend
  verbatim ("Relative growth, not economy size" + "MUST NOT be compared across
  countries as economy size").
- GDP coverage expander: USA+CHN aria-rowcount **3** (2+header); All-covered (10
  economies) aria-rowcount **11** (10+header).
- International rates: Indexed mode correctly **EXCLUDED** (verbatim policy-instrument
  reason alert, no line chart); Raw mode **10** month-end traces, y-axis "% per annum",
  line data == served grid per economy; definitions expander carries the DEU gap
  (ends 1998-12, never spliced), BIS US target-range mid-point ≠ FEDFUNDS, ECB
  jurisdiction; coverage aria-rowcount **11**.
- Mobile 390×844: GDP indexed + rate definitions, **scrollWidth==innerWidth==390 (NO
  horizontal overflow)** both panels, stException 0; definition notes wrap via hard
  line breaks; wide coverage tables scroll internally (glide grid).
- All tabs revisited; briefing inspected only; u15TotalApiRequests 0 (chart data from
  cache; API hand-pins use independent full-pagination fetches).

## Five attempts — two environment layers + two harness precision fixes (NO assertion weakened)
1. **Attempt 1 FAIL** (`attempt1-smoke-report-FAIL.json`): stale Streamlit pid 32185
   cached the 13-indicator catalog → `gdp_levels.py` `next(...)` StopIteration → no tab
   bar. Fixed by restarting Streamlit (→96861). Environment, not application.
2. **Attempt 2 FAIL** (`attempt2-smoke-report-FAIL.json`): stale API pid 59501 (since
   Dec 15) cached the 3-value `source_system` enum → `LookupError: 'bis'` → HTTP 500 on
   /observations. Fixed by restarting the API (→10402, Neon/DATABASE_URL unset).
   U15 is the FIRST unit to add an enum value, so BOTH services needed restart.
3. **Attempt 3 FAIL** (`attempt3-smoke-report-FAIL.json`): both services fresh; all 16
   regression sessions green; **u14-gdpc1** aborted — `selectProvenance` substring
   `.first()` on the bare prefix "Real GDP level" became ambiguous when U15 added
   "Real GDP level (constant LCU)" and resolved to the WB levels (no confirmed
   release-53 calendar). Fixed by selecting the EXACT U14 name "Real GDP level (US)".
   Harness selector precision, not a product regression.
4. **Attempt 4 FAIL** (`attempt4-smoke-report-FAIL.json`): u14 fix held (u14-gdpc1
   passed); **u15-gdp-rates** timed out — `openExpanderByTitle` waited for the
   `[role="grid"]` accessibility table to be VISIBLE, but glide-data-grid keeps that
   table sr-only/hidden even inside an open expander. A focused probe confirmed
   `stDataFrame.visible=true` while `role=grid.visible=false`. Fixed by probing the
   visible `[data-testid="stDataFrame"]` container; aria-rowcount still read as an
   attribute. Harness visibility-probe bug, not a product defect.
5. **Attempt 5 PASS** (`smoke-report.json`, run-09-52-32): all 18 sessions green incl.
   u14-gdpc1 (7 steps) + u15-gdp-rates (10 steps). Full diagnosis: `attempt1-diagnosis.md`.

## Rendered-screenshot inspection (directive: inspect actual renders, fix visible defects)
Inspected: `u15-gdp-rates-gdp-us-chn-indexed-full.png`, `-rate-pilot-raw.png`,
`-rate-definitions.png`, `-gdp-coverage.png`, `-mobile-gdp-indexed.png`,
`-mobile-rate-390x844.png`, `-mobile-gdp-390x844.png`. Findings:
- GDP indexed (desktop+mobile): correct base-1960 index, both 100 at base, USA→676.8 /
  CHN→12049.1 by 2025 (honest relative growth, NOT size), base-value caption +
  indexed-mode note + real-evidence value bullets + raw LCU table all correct.
- GDP coverage table fits fully on desktop (9 columns, 0 missing / 0 no-record);
  caption verbatim; freshness counts correct (66 years 1960–2025).
- Rate definitions: all 5 PILOT_NOTES verbatim; per-economy instruments (BRA SELIC,
  CHN LPR, DEU Bundesbank discount/Lombard); DEU last 1998-12 lagging, IND last
  2026-09; mobile notes wrap cleanly, NO page overflow.
- **No U15-introduced layout defect.** Three honest characteristics recorded as U16
  polish considerations (NOT changed in U15 — no silent contract change, no clipping,
  no fabrication): (a) the BRA hyperinflation policy-rate spike (~350k% per annum
  c.1990) is REAL data and dominates the linear-scale raw rate chart — a U16 optional
  log-scale / outlier-note readability improvement; (b) long comparison chart titles
  clip within the plotly element on mobile (pre-existing title machinery, page does
  not overflow) — a U16 responsive-title consideration; (c) wide coverage tables use
  glide-grid internal scroll (intended mobile-safety design), full text reachable by
  scrolling the grid.

No credentials, DB URLs or raw payloads appear in any capture or log.