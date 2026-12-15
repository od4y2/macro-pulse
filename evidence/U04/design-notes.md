# U04 design notes — Overview and Navigation

Date: 2026-12-15 · RUN r20261215a · BRANCH innovationlab-upgrade · REMOTE origin
Starting HEAD / previous good SHA / rollback target: `2a9face89eddf22b8966df65c8b56d53013ba4e5` (U03).
Prior-state check: U03 accepted; remote branch AND peeled tag `macropulse/r20261215a/U03` both resolve to the starting HEAD; working tree clean; correct branch.

## Baseline (before any edit)

- Services restarted from `~/venvs/mp-dev` + this clone (they were down at session start): uvicorn :8000 (pid 59501, local docker Postgres via `.env.local` DATABASE_URL), Streamlit :8130 (pid 60305). Health `{"status":"ok","data_mode":"database"}`; dashboard HTTP 200.
- `python -m macropulse.smoke` equivalent → exit 0, ok/database (`baseline-smoke.txt`).
- Full pytest equivalent → exit 0, **846 passed**, 1 pre-existing third-party StarletteDeprecation warning, 27.11 s (`baseline-pytest-full.txt`).

## Intended paths (stated before editing, per the unit contract)

1. `src/macropulse/views/overview.py` — NEW pure view-model (no streamlit/plotly import, pinned by test): headline-card builder, percentage-point change arithmetic, provider source-link templates, ten-year trend window, component-free text summary.
2. `app/dashboard.py` — Overview as the FIRST tab (entry point); original four tabs keep their exact labels, order-relative-to-each-other, widget keys and state; a one-line group map (Explore / Research / Briefing / Methodology) above the tab bar; localhost `st.code(API_URL)` moved OUT of the sidebar into a collapsed "Developer diagnostics" expander at the page foot; sidebar keeps a useful service-status line + the as-of control.
3. `tests/test_overview.py` — NEW focused tests on isolated synthetic fixtures + headless AppTest wiring.
4. `scripts/smoke_browser.js` — extend with a `u04-overview` session (the changed flow); default EVID_DIR → `evidence/U04/browser`; all six existing sessions kept unchanged as regression.
5. `docs/Dashboard.md` — document the Overview entry point, the group map, and the diagnostics move (also corrects a pre-existing doc inaccuracy: the Labels legend expander is in the main column, not the sidebar).
6. State/docs (append-only): `TASKS.md`, `STATUS.md`, `SESSION_STATE.md`, `docs/decisions.md`, `docs/CoBuildLog.md`.
7. `evidence/U04/` — logs, captures, limitations, previous-good SHA, source-link verification.

NOT touched: pinned `src/macropulse/api/schemas.py` (must stay 0-diff), any connector/DB/briefing-generation code, any data, deploy branch, CI.

## Design decisions

### Navigation (preserve old navigation and state)
- `st.tabs(["Overview", "Country view", "Comparison view", "Provenance view", "AI briefing"])` — Overview prepended; Streamlit selects the first tab by default, so Overview IS the entry point. The four original tabs keep their exact labels (the browser harness and any user muscle memory address them unchanged) and every existing widget key is untouched, so per-tab selections/state survive exactly as before.
- Grouping "as applicable": a one-line caption above the tab bar maps **Explore** → Country view · Comparison view, **Research** → Provenance view, **Briefing** → AI briefing, **Methodology** → Labels legend + each view's indicator-methodology expander; the Overview tab repeats the map as a "Where to go next" section with a route to the existing briefing. Streamlit tabs cannot be switched programmatically — the route is honest guidance text, never a fake link or a hidden paid call.
- Sidebar: keeps `Query service` subheader, a concise status caption (`Service: ok · data: database`), divider, as-of date input. The localhost URL code block, data version and cache TTL move into a collapsed `Developer diagnostics` expander at the page foot (out of the public sidebar, still reachable).

### Overview content (no placeholder figures)
- Economy selector (label "Economy", key `overview-economy` — distinct from the Country view's "Country" widget, no state clash). Default: USA when registered (the only economy covered by all four headline series — policy_rate is USA-only per catalog `countries=("USA",)`), else the first registered economy.
- One cached fetch `fetch_observations(API_URL, None, iso3, vintage_mode="latest")` (U02 complete cache key, TTL 60 s, failures never cached). A fetch failure renders the U02 recovery pattern (error + readable message + one user-initiated Retry) WITHOUT `st.stop`, so the other tabs still render.
- Four cards in fixed order (growth, inflation, unemployment, policy rate) from `views.overview.overview_cards`:
  - available → latest OBSERVED row (max period among valued rows; NULL tail rows never win), value rounded for display via the tested `briefing.prose.display_value` (2 decimals ROUND_HALF_UP, trailing zeros stripped), period, unit (`naming.unit_display`), frequency, vintage, evidence label, quality badge, and a source link built from the SERVED `source.system`+`source.code` via canonical provider templates (World Bank indicator page / FRED series page). Unknown system → no URL invented; the source is named as text.
  - change → only when a valued prior period is EXACTLY one frequency step before the latest (`briefing.claims.consecutive_periods`, the briefing change-claim rule — never across a gap). Difference computed in `Decimal(repr(...))` arithmetic (exact decimal subtraction, no binary-float artifact), displayed as **+0.2 pp** style for the percent-family units (closed set: percent, percent_per_year, percent_per_annum, percent_gross, percent_of_adults, percent_of_gdp); non-percent units would show their own unit, never "pp". Zero → "0 pp"; a nonzero difference rounding to zero keeps display_value's "<0.01" honesty. No `st.metric` delta (the U02/S18 arrow-glyph lesson): direction + change + prior period live in a caption.
  - unavailable → `st.metric(title, "Unavailable")` + an explicit reason: not registered / no observations served for this economy (+ catalog coverage note, e.g. "The catalog covers USA only.") / all served periods missing (newest period + recorded missing_reason named). Never a placeholder number, never zero-filled.
  - one observation → value shown, change explicitly "no consecutive prior period", U03 `coverage_state_note` single-observation caption on its trend.
- Component-free text summary (U02 rule): `overview_text_summary(cards)` rendered via `st.caption(SUMMARY_PREAMBLE)` + `st.markdown` BEFORE metrics/charts, so the headline numbers survive a plotly bundle failure. Values match the cards (display-rounded, documented); full precision stays in the Country view table.
- Ten-year trends: one `line_chart` per available card (2-column small multiples, keys `overview-trend-<indicator_id>`), `x_range = ten_year_range(rows)` — a window of 10 years ending at the latest OBSERVED period, clamped to the observed span when history is shorter (Feb-29 target clamps to day 28; never invents periods). U03 rule honored: the range is a VIEW DEFAULT — the trace keeps EVERY served period, gaps stay gaps (`connectgaps=False`), isolated points keep markers. Episode bands follow the rendered range and carry their citation caption exactly as the Country view does.
- First view needs no key and no AI request: everything is served by the query service; "Generate briefing" is never pressed by the Overview (the route only names it).

### Real-data expectations (queried from the running API this session, paginated to exhaustion)
USA latest vintage: gdp_real_growth 2025-01-01 = 2.16138195623856 (prior 2024: 2.79318715363841 → −0.63 pp); cpi_inflation 2024-01-01 = 2.94952520485207 (prior 2023: 4.11633838374488 → −1.17 pp); unemployment_rate 2025-01-01 = 4.198 (prior 2024: 4.022 → +0.18 pp); policy_rate 2026-08-01 = 3.63 monthly (prior 2026-07-01: 3.63 → 0 pp). The four latest periods DIFFER (2025 / 2024 / 2025 / 2026-08) — the real-data instance of the required "different latest periods" case.
BRA: gdp 2025 = 2.2857464902475 (→ 2.29, −1.13 pp vs 2024 3.41931516501906); cpi 2025 = 5.01675279604836 (→ 5.02, +0.65 pp); unemployment 2025 = 5.97 (−0.83 pp vs 6.801); policy_rate **0 rows** → the unavailable-card case on real data.

### Source-link live verification (recorded, with limitation)
`evidence/U04/verify_source_links.js` (system Chrome via playwright-core + keyless WB API):
- FRED `https://fred.stlouisfed.org/series/FEDFUNDS` → HTTP 200, title "Federal Funds Effective Rate (FEDFUNDS) | FRED | St. Louis Fed" — fully live-verified.
- WB code→indicator identity live-verified via the provider's own keyless API (HTTP 200): NY.GDP.MKTP.KD.ZG = "GDP growth (annual %)"; FP.CPI.TOTL.ZG = "Inflation, consumer prices (annual %)"; SL.UEM.TOTL.ZS = "Unemployment, total (% of total labor force) (modeled ILO estimate)".
- LIMITATION: the WB HTML indicator pages are bot-challenged from this environment (curl → 403 "Just a moment..."; system Chrome headless AND headful with a desktop UA → net::ERR_CONNECTION_CLOSED). The canonical `data.worldbank.org/indicator/{code}` pattern is the provider's indicator-page format and the codes are machine-verified against the provider API; human browser access could not be exercised from here. Recorded in `limitations.md`, not invented around.

## Revisions after the first browser runs (recorded, not silently rewritten)

1. **Harness race (attempt 1, exit 1):** the u04 session asserted the USA
   cards immediately after `waitApp`, before the first script run finished
   its server-side fetch (`browser-smoke-attempt1.txt`). Fixed by waiting
   for the expected metric value to be VISIBLE before asserting
   (`assertOverviewActive` / `assertOverviewCards`), plus the same chart
   settling wait `clickTab` uses. No assertion was loosened.
2. **Card grid (attempt 2 passed, screenshot review found a defect):** the
   initial `st.columns(4)` row ellipsized the longest metric value at
   desktop width ("3.63 % per ann…" — the unit was cut; preserved as
   `browser/u04-overview-overview-usa-attempt2-truncated.png`). Changed to
   a 2x2 grid (`st.columns(2) + st.columns(2)`): every value+unit fits at
   1440x900, and at 390x844 Streamlit stacks the columns (verified:
   scrollWidth 390 == innerWidth 390, no horizontal overflow). Focused
   suite re-run green (118), full browser smoke re-run green (7 sessions).