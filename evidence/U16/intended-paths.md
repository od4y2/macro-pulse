# U16 — Dashboard and Research UX · intended paths + design (listed FIRST)

RUN r20261215a · branch innovationlab-upgrade · rollback target U15 `66ea1b1d7f167c39d5636f80b12bdd4dd3b4fea5`
(tag `macropulse/r20261215a/U15`). Directive §5 + plan §U16 + U16 prompt. Stop after U16 (no U17).

## Goal
Make dates, comparison basis and model results visible before long tables; a substantial,
professional financial-research first screen. Preserve EVERY prior feature: the three U04.1
chart display modes (default continuous solid; dashed bridges visual-only), Brazil 5-point
0/0/4 bridges, country state, raw exports, metadata, keyboard navigation, and the accessible
native text fallback without Plotly. No frozen-layer change, no schema/API change, no DB write,
no paid call, no credential change, no fabricated data.

## Intended paths (non-overlapping ownership)
Main agent (integration + gates + Git):
- `app/dashboard.py` — overview first-screen compaction + sparklines + collapsible technical
  details; comparison latest/common separation + NEW common-annual basis (monthly only) +
  incompatible-coverage / mixed-date notices; research results (n/slope/CI/R²) BEFORE the
  pairs/exclusions tables; provenance vintage-changes + replay-conditions first, long full
  vintage table collapsed; obvious mobile chart-mode entry.
- `scripts/smoke_browser.js` — NEW `u16-dashboard-ux` session (19th; guard `<18`→`<19`);
  before/after desktop 1440×900 + mobile 390×844 captures; fold assertion (four cards + dates
  above the desktop fold); preserve all 18 existing sessions, no assertion weakened.
- `tests/test_u16_dashboard.py` — NEW AppTest integration (overview fold order, native fallback
  precedence, comparison annual basis + notices, research results-first, provenance reorder,
  mobile mode entry, exports/modes unchanged).
- `scripts/u16_acceptance.py` — NEW read-only DB-direct real-data acceptance (preserved-store +
  total + API parity anchors; common-annual mean vs an INDEPENDENT SQL max-vintage resolution;
  partial-year naming; no-common state; mixed cpi dates; BRA 5 waves). Writes acceptance.md.
- `evidence/U16/`, `TASKS.md`, `STATUS.md`, `SESSION_STATE.md`, `docs/decisions.md`,
  `docs/CoBuildLog.md` — evidence + append-only state.

Subagent A (annual-comparison pure logic):
- `src/macropulse/views/annual_comparison.py` — NEW pure module (no streamlit/plotly).
- `tests/test_u16_annual_comparison.py` — NEW pure tests.

Subagent B (presentation helpers + chrome):
- `src/macropulse/views/sparkline.py` — NEW pure unicode-sparkline helper (no streamlit/plotly).
- `src/macropulse/views/chrome_css.py` — density/typography/compact-card/mobile polish (stable
  hooks only; nothing native hidden; existing rules preserved; theme tokens NOT changed).
- `tests/test_u16_presentation.py` — NEW pure tests (sparkline + CSS builder).

NOT touched (frozen / preserved): `src/macropulse/api/`, `schemas.py`, `views/replay.py`,
`views/revisions.py`, `views/pairing.py`, `views/regression.py`, `briefing/`, `views/theme.py`
(chart tokens frozen), `views/overview.py` (native summary unchanged), `views/assembly.py`,
`views/charts.py`. The U16 common-annual rule is NEW presentation logic — NEVER a change to the
frozen `pairing.aggregate_annual_mean` (observed-member mean). `.env.local`, the four untracked
post-push receipts (U12–U15), logs/, /tmp dumps/archives: never staged/committed/printed.

## Design decisions (grounded in the existing tests + harness)
1. Overview: native summary + `SUMMARY_PREAMBLE` stay BEFORE the metrics (test_overview pins
   `summary_idx < metric_idx`, 4 standalone preamble captions, `/vintage/` visible). Metric
   labels/values and the change captions (`period · change vs prior (direction)`) stay exact and
   VISIBLE (harness `assertOverviewCards` reads visible metrics+captions; the date lives in the
   change caption). Source links stay VISIBLE markdown (harness `SOURCE_HREFS`). The verbose
   intro/methodology/Values-Changes-Unavailable/window notes move into a collapsed expander; the
   per-card metadata caption (frequency·vintage·evidence·quality) moves into a collapsed "Card
   details" expander. A non-Plotly unicode sparkline is added per available card (trend plotly
   count stays exactly 4 — harness `assertTrendCharts`). Group map (Explore/Research/Briefing/
   Methodology) stays visible. CSS density brings the four cards + dates above the 900px fold.
2. Comparison: the existing `comparison-latest-available-{indicator}` checkbox is PRESERVED
   (u05 drives `.st-key-comparison-latest-available-cpi_inflation`; cpi is annual). A NEW opt-in
   monthly-only basis control adds "Common annual mean (12 complete months)" using
   `annual_comparison`; default preserves all existing month-end latest/common behavior. Annual
   mean = arithmetic mean of the 12 observed month-end values; ONLY years with all 12 months
   observed for EVERY selected economy; month-end never mixed with annual mean; explicit
   conversion definition + incompatible-coverage notice + mixed-latest-date notice.
3. Research: move the regression RESULTS (subheader + `regression_text_summary` + fit table
   n/slope/intercept/r/R²/SE/95% CI/df/status + key notes) BEFORE the matched-pairs/exclusions
   tables and CSV. All keys (`research-lab-fit-table`, `research-lab-pairs-table`,
   `research-lab-exclusions-table`, `research-lab-export`, `research-lab-chart`) and CSV bytes
   preserved; harness reads grids by header signature (order-independent).
4. Provenance: native summary + the two metrics stay first; the LONG full all-vintage table
   (unkeyed, `_PROVENANCE_COLUMNS`, NOT harness-read) is wrapped in a collapsed-by-default
   expander at its original position (right after the two counts), so the VISIBLE page leads
   with the summary + counts and then version changes (Revision explorer) + replay conditions
   (Historical replay); the complete row-level table stays one click away, verbatim.
   Revision/replay/marks keyed tables stay visible (u09/u10/u14 read them by header signature
   without expanders). The NEW u16 session asserts the expander is collapsed by default and
   that the revision/replay subheaders lead.
5. Mobile chart-mode entry: keep the sidebar `chart-display-mode` selectbox (label/options/
   default/persistence preserved) AND add an obvious in-page chart-mode control synced to the
   same global preference, visible on mobile without opening the collapsed sidebar. Three modes,
   CONNECT_ALL_NOTE travel, tables/exports byte-identical across modes, zero API on switch — all
   preserved (test_display_modes).
6. Visual polish (chrome_css only): tighter rhythm, compact metric cards, consistent caption
   precision, collapsible technical styling, mobile mode-entry styling. Stable data-testid/ARIA/
   scoped-element hooks only; nothing native hidden; chart tokens untouched.

## Mandatory gates (after integration, re-run after any code change)
focused new tests + full pytest (`--ignore-glob='tests/* 2.py'`) + ruff check/format + CLI smoke
(`python -m macropulse.smoke`) + browser smoke 19 sessions (desktop 1440×900 + mobile 390×844,
before/after, inspect actual renders + fix visible defects) + real-data acceptance + secret scan
+ frozen-layer 0-diff. Commit "U16: Dashboard and Research UX"; push origin/innovationlab-upgrade;
annotated tag `macropulse/r20261215a/U16`; verify remote branch == HEAD == peeled tag + all 17
tags U01–U16 unmoved; post-push receipt OUTSIDE the commit; retain U15 + the U15 data snapshot.