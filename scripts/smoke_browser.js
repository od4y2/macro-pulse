#!/usr/bin/env node
/**
 * Repeatable browser smoke harness for the MacroPulse Streamlit dashboard.
 *
 * U01 baseline: isolated fresh/warm sessions visiting all four tabs with one
 * country change; console/page errors captured verbatim; Plotly/DataFrame
 * problems classified only when the captured text actually mentions them.
 *
 * U02 extension (Chart and Table Reliability) - the changed flow:
 *   - THREE cold loads (cold-1/2/3): brand-new contexts, normal assets. Each
 *     must render the chart AND the table AND the component-free text summary
 *     on first visit, with no extra refresh and no stException.
 *   - ONE warm country switch (warm-switch): initial load then a country
 *     change; the chart, table and text summary must re-render, no stException.
 *   - ONE chart-asset isolation (asset-block): the Plotly JS bundle is
 *     route-blocked in an isolated context. The text summary MUST survive and
 *     no stException may appear - a blank chart region is the expected fault,
 *     not an app crash. (A query timeout is simulated separately in the
 *     focused pytest suite via httpx.MockTransport, because the dashboard
 *     calls the API server-side and a browser route-block cannot reach it.)
 *
 * U03 extension (Coverage and Date Defaults) - the changed flow, on REAL data:
 *   - ONE u03-coverage session: the Country view opens on the default
 *     indicator (account_ownership_pct), the REAL sparse Findex survey series
 *     - 5 observed waves (2011/2014/2017/2021/2024) over a 66-period 1960-2025
 *     grid, 61 source-confirmed gaps. It must show the coverage headline
 *     (Observed 5 values / Grid 66 periods / Source-confirmed gaps 61 / No
 *     record 0), the metadata-gated "Survey waves" note, and the "Show full
 *     history" toggle (observed-span default -> full grid); toggling re-renders
 *     with no stException. The Comparison view then switches its Indicator
 *     selectbox to a DENSE series (Real GDP growth): the headline still
 *     separates the two missingness kinds, the survey note is gated OFF, and
 *     the same toggle works. All four tabs are revisited (briefing inspected
 *     only), plus a 390x844 mobile viewport. The all-missing / single-point /
 *     date-filter-excludes-all states are exercised in the focused pytest suite
 *     on an isolated synthetic fixture (no real single-country+indicator
 *     selection is fully all-NULL in latest vintage).
 *
 * U04 extension (Overview and Navigation) - the changed flow, on REAL data:
 *   - ONE u04-overview session: Overview is the FIRST tab and is selected by
 *     default (the entry point); the group map names Explore/Research/
 *     Briefing/Methodology; the four USA headline cards show the pinned real
 *     values, periods and percentage-point changes (the latest periods
 *     DIFFER: 2025/2024/2025/2026-08); provider source links carry the
 *     canonical WB/FRED URLs; four ten-year trend charts render with ~10-year
 *     x-ranges. Economy switch to BRA: the policy rate is an explicit
 *     Unavailable card (catalog covers USA only), three charts. Each original
 *     tab is visited and Overview is returned to (state kept); the public
 *     sidebar carries no localhost code block (the Developer diagnostics
 *     expander at the page foot does); 390x844 mobile viewport with no
 *     horizontal overflow. All six earlier sessions are kept unchanged.
 *
 * U04.1 extension (Chart Display Modes) - the changed flow, on REAL data:
 *   - ONE u041-display-modes session: the global sidebar "Chart Display Mode"
 *     selector offers exactly Observed Points / Continuous Segments /
 *     Connect All Observations and defaults to Continuous Segments. On the
 *     Overview the four dense USA trend charts are verified trace-by-trace
 *     against the paginated API (x == served periods, y == served values with
 *     NULLs preserved, connectgaps False); Observed Points keeps the SAME
 *     data as markers-only traces; Connect All leaves the analytical lines
 *     identical and adds ZERO bridges on dense series. The Country view's
 *     real sparse Findex survey (BRA: 5 waves 2011/2014/2017/2021/2024 over a
 *     66-period grid, 61 source gaps) must show exactly 4 dashed bridges
 *     between GENUINE observed endpoints (no intermediate value, no legend
 *     entry, no hover), the exact visual-only note, and unchanged coverage
 *     captions across all three modes; the full-history toggle keeps the
 *     bridge set. The preference persists across a country change (BRA->CHN),
 *     tab navigation and an indicator change. The Comparison view (all 10
 *     economies, account ownership) verifies per-country bridges against the
 *     API (including MEX's 2022 wave), a 10-entry duplicate-free legend, and
 *     zero bridges after switching to dense Real GDP growth. Provenance and
 *     briefing are revisited (briefing inspected only). A 390x844 mobile
 *     viewport drives the selector through the collapsed sidebar and verifies
 *     the note reaches the MAIN area with no horizontal overflow. The session
 *     restores Continuous Segments at the end. All seven earlier sessions are
 *     kept unchanged.
 *
 * U05 extension (Comparison Controls and Charts) - the changed flow, on REAL
 * data:
 *   - ONE u05-comparison session: the Comparison view now opens on at most
 *     three covered economies (account default = BRA, CHN, DEU) with preset
 *     buttons "Default (3 covered)" / "US–China" (en dash) / "All covered" and
 *     a documented default rule. Presets drive the selection (US–China ->
 *     USA+CHN, All covered -> 10, Default -> BRA/CHN/DEU); a "Chart view"
 *     radio switches Line / Common-period bar / Country-by-time heatmap. The
 *     bar's x/y/customdata/colors are verified against the paginated API at
 *     the independently computed latest common observed period; the heatmap's
 *     z is verified cell-by-cell (observed raw, missing null) with the exact
 *     encoding note, sequential colorscale and colorbar unit; the selection
 *     survives every view switch and the Line view still honors the U04.1
 *     display mode (40 bridges / MEX endpoints on the survey). The
 *     latest-available toggle (cpi, where USA's latest 2024 differs from the
 *     others' 2025) prints each bar's OWN period and the exact disclosure
 *     note; OFF returns the common period. policy_rate + custom-added BRA
 *     exercises the no-common-period recovery (USA's last period named, BRA
 *     none), the heatmap's blank BRA row and the matrix's all-"missing" BRA
 *     column. Clearing the selection shows the recovery info; a preset
 *     restores it. The Overview "Country-by-time heatmaps" expander
 *     pre-renders four keyed USA heatmaps (gdp z identity, 1960 null) and
 *     three for BRA (policy absent, Unavailable card) with no rerun on open.
 *     A 390x844 mobile section drives the radio and renders bar + heatmap
 *     with no horizontal overflow. Captures are per-step, including
 *     scroll-into-view chart-level shots.
 *   - The u03 / u04 / u041 comparison flows now press "All covered" first
 *     (exercising the preset) and keep EVERY existing expectation (10
 *     analytical traces, 40 bridges, MEX endpoints, 10-entry legend, coverage
 *     captions). No assertion is weakened; all eight earlier sessions still
 *     run. Per-attempt logs go to DISTINCT timestamped files (U04.1 lesson).
 *
 * U06 extension (Indexed Comparison) - the changed flow, on REAL data:
 *   - ONE u06-indexed session: a "Value mode" radio (Raw values / Indexed
 *     (base = 100)) on the Comparison Line view. Indexed uses ONE common base
 *     period shared by every selected country (earliest eligible = every
 *     country observed AND strictly positive); I(t) = 100 × X(t) / X(base),
 *     base = 100 by definition. account BRA/CHN/DEU base 2011 is pinned by
 *     hand (BRA 2024 == 154.63763556988297) and every indexed y is checked
 *     against an independent full-pagination API calculation; raw values
 *     travel in the fourth hover/customdata column; the base caption, formula
 *     note, indexed matrix and labeled CSV export render. An alternative base
 *     (2014) recomputes; switching back to Raw reproduces the EXACT original
 *     figure (to_plotly_json identity). internet BRA/CHN exercises the
 *     zero-base alternative (1990 = 0 excluded, default moves to 1993).
 *     gdp_real_growth exercises the ineligible-growth-series guard (named
 *     reason, no chart) and Raw recovery. The no-eligible-base guard has NO
 *     real registered-country selection (exhaustive pair scan across all six
 *     eligible indicators finds none) so it is pinned by the isolated
 *     synthetic AppTest fixture in tests/test_indexed_views.py. A 390x844
 *     mobile section renders indexed account with no horizontal overflow.
 *     All nine earlier sessions still run; no assertion is weakened.
 *
 * U16.3 extension (Overview Redesign) - the changed flow, on REAL data:
 *   - ONE u163-overview-layout session: the compact Overview header status
 *     line (served count / human provider names / freshness cue, no raw field
 *     codes), the four headline cards + their period captions measured from
 *     the LIVE render at 1440x900 (all four bottoms above the fold at
 *     scrollTop 0, rendered fonts recorded), no value clipping or horizontal
 *     overflow at 1366x768 (the prompt's fold target is 1440x900), and a
 *     390x844 mobile pass (cards stacked one column
 *     at full width, first card value + period in the viewport, no app-level
 *     horizontal overflow). USA -> BRA -> USA via the Economy selector, a
 *     Research lab visit and return, then the displayed rounded GDP card
 *     value reconciled against the Country table's FULL-precision raw value
 *     (2-decimal rounding, same period). A request recorder proves zero paid
 *     generation calls and no duplicate /observations fetch. All 19 earlier
 *     core sessions and every pin are kept unchanged.
 *
 * U16.4 extension (Chart System and Comparison) - the changed flow, on REAL
 * data:
 *   - ONE u164-chart-comparison session: the NEW prominent one-click recovery
 *     button in the empty-intersection state (USA-only policy rate with BRA+CHN
 *     selected -> "Select 1 covered: USA", count + names), its click refreshing
 *     the chart to the covered selection (no stale figure), the partial-support
 *     caption naming an unsupported economy while keeping it in the selection,
 *     the ten-economy horizontal legend with unambiguous focus identity (one
 *     2.5-width focus line + direct label, nine 1.75 context lines),
 *     common-period bar parity against an independent API expectation, zero
 *     extra /observations fetch on a pure display/view toggle, and a 390x844
 *     mobile pass with no app-level horizontal overflow. Request neutrality
 *     (zero paid generation, no duplicate /observations). All 20 earlier core
 *     sessions and every pin are kept unchanged.
 *
 * The AI briefing tab is inspected only - "Generate briefing" is NEVER
 * clicked (no paid LLM generation during smoke).
 *
 * Usage:
 *   node scripts/smoke_browser.js
 * Environment overrides:
 *   DASH_URL   (default http://127.0.0.1:8501)
 *   API_URL    (default http://127.0.0.1:8000) - health-probed before start
 *   EVID_DIR   (default evidence/U05/browser)
 *   CHROME     (default "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
 *   MACROPULSE_SMOKE_NO_CAPTURE (default unset; "1" = zero-capture mode:
 *              every screenshot write is skipped; all assertions, waits,
 *              observations, logs, the JSON report and exit codes are unchanged)
 *   MACROPULSE_SMOKE_PINS (default unset; path to a JSON file of dataset-specific
 *              expected values. When unset, EVERY pin keeps its frozen-local
 *              default below and the logic is identical to the pre-U16.2 harness.
 *              When set, the file's keys deep-merge over the defaults and override
 *              ONLY data expectations (cards, periods, counts, indexed pins,
 *              revision-state expectations, ...). No assertion, wait, session or
 *              exit-code structure changes: a pin swap re-points the SAME checks
 *              at another dataset's independently computed ground truth.)
 *   MACROPULSE_SMOKE_SENTINEL (default unset; "1" = run the ADDITIONAL
 *              db-sentinel session: expand the Provenance "Database sentinel"
 *              panel and assert alias / normalized count / alembic head from
 *              PINS.sentinel plus the sanitization contract. Off by default;
 *              the 21 core sessions and their pass gate are unchanged.)
 * Exit code: 0 = smoke passed, 1 = smoke failed, 2 = environment/app unreachable.
 */
"use strict";

const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");

const DASH_URL = process.env.DASH_URL || "http://127.0.0.1:8501";
const API_URL = process.env.API_URL || "http://127.0.0.1:8000";
const EVID_DIR = process.env.EVID_DIR || path.join("evidence", "U05", "browser");
const CHROME =
  process.env.CHROME ||
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

// U16.2 zero-capture opt-out (owner zero-capture directive): set
// MACROPULSE_SMOKE_NO_CAPTURE=1 to disable ALL image/trace/video artifact
// writes. Screenshots are the only capture kind this harness produces (no
// Playwright tracing or recordVideo is configured); every screenshot write
// below is guarded by this flag. Assertions, wait conditions, observations,
// run logs, the JSON report and exit codes are IDENTICAL either way; with
// the variable unset the logic is byte-identical to the pre-U16.2 harness.
const NO_CAPTURE = process.env.MACROPULSE_SMOKE_NO_CAPTURE === "1";

// --- U16.2: dataset pins (ONE object; frozen-local defaults) -----------------
// Every DATASET-SPECIFIC expected value the harness asserts is centralized here.
// The defaults below are EXACTLY the frozen-local constants the harness carried
// before U16.2 (queried from the local API/DB, paginated to exhaustion, before
// implementation). With MACROPULSE_SMOKE_PINS unset, loadPins() returns these
// defaults untouched and every check behaves byte-identically. With it set, the
// JSON file deep-merges over the defaults (objects recursive; arrays/scalars
// replaced wholesale) so another dataset (e.g. the staging union) can supply its
// OWN independently computed ground truth. Structural constants (tab labels,
// widget keys, CSV headers, theme colors, tolerances, published t-values,
// disclosure prose) are NOT pins: they are app contracts, identical on every
// dataset. No assertion is ever removed or weakened by a pin swap - gated
// expectations (e.g. the single-vintage-only revision UI) carry an explicit
// equally strong alternative expectation for the other state.
const DEFAULT_PINS = {
  // U04 Overview headline cards (value string + change/reason caption, exact).
  usaCards: [
    { label: "Real GDP growth", value: "2.16 % per year", caption: "2025-01-01 · -0.63 pp vs 2024-01-01 (down)" },
    { label: "Consumer price inflation", value: "2.95 % per year", caption: "2024-01-01 · -1.17 pp vs 2023-01-01 (down)" },
    { label: "Unemployment rate", value: "4.2 %", caption: "2025-01-01 · +0.18 pp vs 2024-01-01 (up)" },
    { label: "Short-term policy rate", value: "3.63 % per annum", caption: "2026-08-01 · 0 pp vs 2026-07-01 (unchanged)" },
  ],
  braCards: [
    { label: "Real GDP growth", value: "2.29 % per year", caption: "2025-01-01 · -1.13 pp vs 2024-01-01 (down)" },
    { label: "Consumer price inflation", value: "5.02 % per year", caption: "2025-01-01 · +0.65 pp vs 2024-01-01 (up)" },
    { label: "Unemployment rate", value: "5.97 %", caption: "2025-01-01 · -0.83 pp vs 2024-01-01 (down)" },
    { label: "Short-term policy rate", value: "Unavailable", caption: "No observations served for this economy. The catalog covers USA only." },
  ],
  // U04 Developer-diagnostics expander service URL (the API this run targets).
  diagnosticsUrl: "127.0.0.1:8000",
  // Registration order (the API /countries order, alphabetical).
  registered: ["BRA", "CHN", "DEU", "GBR", "IND", "JPN", "KOR", "MEX", "USA", "ZAF"],
  // The real sparse Findex survey (account_ownership_pct, BRA default).
  survey: {
    observedValues: 5, gridPeriods: 66, sourceGaps: 61,
    waves: ["2011-01-01", "2014-01-01", "2017-01-01", "2021-01-01", "2024-01-01"],
    bridgesPerCountry: 4, totalBridges: 40,
    // MEX serves 2022 where the other economies serve 2021.
    mexEndpoints: [
      ["2011-01-01", "2014-01-01"],
      ["2014-01-01", "2017-01-01"],
      ["2017-01-01", "2022-01-01"],
      ["2022-01-01", "2024-01-01"],
    ],
    fullHistoryStart: "1960-01-01", fullHistoryEnd: "2025-01-01",
  },
  u05: {
    // The Comparison default selection: the app rule "first three covered in
    // registration order" applied to THIS dataset (account ownership).
    defaultSelection: ["BRA", "CHN", "DEU"],
    accountCommonPeriod: "2024-01-01",
    cpiCommonPeriod: "2024-01-01",
    usaCpiLatest: "2024-01-01",
    otherCpiLatest: "2025-01-01",
    policyLatest: "2026-08-01",
    gdpFirstPeriod: "1960-01-01",
  },
  u06: {
    accountBase: "2011-01-01",
    accountBases: ["2011-01-01", "2014-01-01", "2017-01-01", "2021-01-01", "2024-01-01"],
    gapPeriod: "2012-01-01",
    braHandPeriod: "2024-01-01",
    bra2024Indexed: 154.63763556988297,
    altBase: "2014-01-01",
    internetBase: "1993-01-01",
    internetExcludedZeroBase: "1990-01-01",
  },
  u07: {
    phillipsCount: 34,
    phillipsHand: { period: "2024-01-01", x: 4.022, y: 2.94952520485207, xVintage: "2026-09-10", yVintage: "2026-09-10" },
    lag1Count: 33,
    lag1First: { y: "1992-01-01", x: "1991-01-01" },
    okunCount: 34,
    okunHand: { period: "2025-01-01", y: 0.17600000000000016, x: 2.16138195623856 },
    policyCount: 65,
    policyHand2024: { period: "2024-01-01", x: 5.1433333333333335, n: 12, quality: "ungraded", evidence: "real" },
    policyHand1960: { period: "1960-01-01", x: 3.2158333333333338, n: 12 },
    fiCount: 10,
    fiCommon: "2024-01-01",
    fiUsa: { x: 94.69380188, y: 97.0230983290589 },
    reversedWindow: { start: "2024-01-01", end: "1991-01-01" },
  },
  u08: {
    // Documented independent numpy.polyfit(cov=True) + numeric-t pins for the
    // REAL Phillips USA sample (evidence/U08/real-data-pins.txt).
    realFull: {
      n: 34, df: 32, status: "ok", slope: -0.3103672548567011,
      intercept: 4.39468610116999, r: -0.35923892743972885, r2: 0.1290526069880472,
      se: 0.14253236013932521, ciLow: -0.6006961722619517, ciHigh: -0.020038337451450505,
    },
    realWindows: [
      { label: "1990-2007", coverage: "1991-2007", n: 17, df: 15, status: "ok", slope: 0.15556213555913678, ciLow: -0.199346733183336, ciHigh: 0.5104710043016096, r2: 0.05498828050278726 },
      { label: "2008-2019", coverage: "2008-2019", n: 12, df: 10, status: "ok", slope: -0.07676421705812175, ciLow: -0.44964799647540143, ciHigh: 0.29611956235915793, r2: 0.020606878931270334 },
      { label: "2020-2024", coverage: "2020-2024", n: 5, df: 3, status: "ok", slope: -0.9014399572642919, ciLow: -2.710652022303133, ciHigh: 0.9077721077745493, r2: 0.45595980667174774 },
    ],
    windowEdit: { startYear: 2021, label: "2021-2024", n: 4 },
    window3Start: 2020,
  },
  u09: {
    cpi: {
      // Frozen-local USA cpi: ONE stored vintage, ZERO multi-vintage groups.
      nMulti: 0, nVintages: 1,
      // Disclosure needles asserted against the visible captions. The last two
      // (SINGLE_VINTAGE_NOTE + the no-multivintage rule) render ONLY when no
      // chain has >1 vintage (app/dashboard.py gate); a multi-vintage dataset
      // supplies the always-rendered needles plus barCaptionNeedles below.
      disclosureNeedles: [
        "latest stored value minus the earliest comparable stored value", // REVISION_NOTE
        "not a causal effect",
        "not a confirmed first release", // FIRST_STORED_NOTE
        "retrieval proxy",
        "a revision is unavailable, not zero", // SINGLE_VINTAGE_NOTE
        "revision needs at least 2 stored vintages", // no_multivintage_message rule
      ],
      // null => the NO_MULTIVINTAGE_NOTE alert must be ABSENT (multi-vintage data).
      noMultivintageAlert: "No observation period has more than one stored vintage",
      // false => the vintage-coverage alternative table must be ABSENT.
      coverageVisible: true,
      // Per-period history/CSV expectations. multiVintage maps period -> row
      // expectation for chains with >1 stored vintage; every other period uses
      // singleVintage. deltaRepr is Python repr(chain.delta) ("" when None).
      singleVintage: { vintages: "1", status: "single_vintage", revision: "unavailable (single vintage)", deltaRepr: "" },
      multiVintage: {},
      // Sorted multi-vintage periods, cross-checked against the live API.
      multiPeriods: [],
      // Revision bar: {traces:0} = honestly EMPTY. With traces:1 the SAME
      // session asserts the full bar identity (x/y/customdata) against these
      // independently computed arrays - never a weaker check.
      bar: { traces: 0 },
      // Extra summary/caption needles for the multi-vintage state (null/[] =
      // not applicable). summaryOkNeedle is checked against the revision
      // MARKDOWN summary; barCaptionNeedles against the visible captions.
      summaryOkNeedle: null,
      barCaptionNeedles: [],
      historyCaptionNeedle: null,
      step1Name: "cpi-single-vintage-unavailable-not-zero-empty-bar+coverage-alternative",
      step4Name: "revision-csv-export-per-point-unavailable-delta-empty",
    },
    gdp: {
      // Frozen-local USA gdp: TWO DISJOINT vintages, ZERO multi-vintage groups.
      nMulti: 0, nVintages: 2,
      singleVintage: { status: "single_vintage", revision: "unavailable (single vintage)" },
      multiVintage: {},
      bar: { traces: 0 },
      // false => coverage alternative + disjoint captions must be ABSENT.
      coverageVisible: true,
    },
  },
  u10: {
    cpiConfirmedCount: 0,
    archiveState: "unavailable",
    // Replay chart trace count (0 = honestly EMPTY, no fabricated series).
    chartTraces: 0,
    historyStatus: "no_confirmed_release",
    confirmedDisplay: "unavailable",
    nConfirmed: "0",
    nAvailable: "0",
    headlineAvailability: "unavailable",
    headlineConfirmedDisplay: "unavailable (no confirmed release date)",
    unavailableAlert: "History is UNAVAILABLE",
    archiveUnavailableNeedle: "Archive unavailable",
    unavailableSeriesNeedle: "Unavailable series",
  },
  u12: {
    gdpConfirmedCount: 0,
    gdpArchiveState: "unavailable",
    unavailableAlert: "History is UNAVAILABLE",
  },
  u14: {
    threePointPeriod: "2024-01-01",
    firstValue: "22768.866",
    firstDate: "2024-04-25",
    revValue: "22749.846",
    revDate: "2024-05-30",
    delta: "-19.020",
    archiveBefore: "2023-04-26",
    archiveToday: "2026-12-16",
  },
  u15: { gdpBase: "1960-01-01", minCommonBases: 10 },
  // U16.2 sentinel panel (Provenance tab foot). null count/head = not asserted
  // (the local default run keeps the panel check OFF entirely via the env gate).
  sentinel: { alias: "local-dev", normalizedObservations: null, alembicHead: null },
};

// Deep-merge a pins file over the defaults: objects merge recursively; arrays,
// scalars and null replace wholesale (a pins file lists a FULL array, never a
// partial patch). Unset env => the defaults object itself, untouched.
function loadPins() {
  const file = process.env.MACROPULSE_SMOKE_PINS;
  if (!file) return DEFAULT_PINS;
  const raw = JSON.parse(fs.readFileSync(file, "utf8"));
  const merge = (base, over) => {
    if (Array.isArray(base) || Array.isArray(over) || base === null || over === null ||
        typeof base !== "object" || typeof over !== "object") return over === undefined ? base : over;
    const out = { ...base };
    for (const k of Object.keys(over)) out[k] = k in base ? merge(base[k], over[k]) : over[k];
    return out;
  };
  return merge(DEFAULT_PINS, raw);
}
const PINS = loadPins();
// U16.2 sentinel-panel session gate (default OFF; the 21 core sessions unchanged).
const SENTINEL = process.env.MACROPULSE_SMOKE_SENTINEL === "1";
// Targeted-session filter (TEST EXECUTION OPTIMIZATION): when MACROPULSE_SMOKE_ONLY
// is a comma-separated list of session names, run ONLY those sessions (changed
// functionality + critical existing journeys) instead of the full navigation loop.
// The full 22/23-session regression is deferred to U20. Unset => full suite unchanged.
const ONLY = (process.env.MACROPULSE_SMOKE_ONLY || "")
  .split(",").map((x) => x.trim()).filter(Boolean);
function want(name) { return ONLY.length === 0 || ONLY.includes(name); }

// U07: the Research lab tab is inserted after Comparison view, before Provenance
// view. The original five tabs keep their EXACT labels and relative order. Named
// constants keep the positional references self-documenting (no index churn).
const COUNTRY_TAB = "Country view";
const COMPARISON_TAB = "Comparison view";
const RESEARCH_TAB = "Research lab"; // U07 paired sample + scatter
const PROVENANCE_TAB = "Provenance view";
const BRIEFING_TAB = "AI briefing";
const TABS = [COUNTRY_TAB, COMPARISON_TAB, RESEARCH_TAB, PROVENANCE_TAB, BRIEFING_TAB];
const OVERVIEW_TAB = "Overview"; // U04 entry point; the original tabs keep their labels
// Tabs that carry a component-free text-summary fallback. Research lab embeds
// its preamble in markdown (pair_text_summary); AI briefing does not.
const DATA_TABS = [COUNTRY_TAB, COMPARISON_TAB, RESEARCH_TAB, PROVENANCE_TAB];
const DESKTOP = { width: 1440, height: 900 };
const MOBILE = { width: 390, height: 844 };
const STEP_TIMEOUT = 60_000;
const SUMMARY_PREAMBLE = "Plain-text summary";

// Per-attempt logs to DISTINCT files (U04.1 lesson: a single overwritten
// smoke.log lost the earlier attempt's evidence). Each process run appends
// to its own timestamped file under EVID_DIR; the console mirror is kept.
const RUN_STAMP = new Date().toISOString().replace(/[:.]/g, "-");
let RUN_LOG_PATH = null;

function log(msg) {
  const stamp = new Date().toISOString();
  const line = `[${stamp}] ${msg}`;
  console.log(line);
  if (RUN_LOG_PATH) {
    try {
      fs.appendFileSync(RUN_LOG_PATH, line + "\n");
    } catch {
      // A log-sink failure must never fail the smoke itself.
    }
  }
}

async function probe(url, label) {
  try {
    const res = await fetch(url, { signal: AbortSignal.timeout(10_000) });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    log(`${label} reachable: ${url} -> ${res.status}`);
    return true;
  } catch (err) {
    log(`${label} UNREACHABLE: ${url} (${err.message})`);
    return false;
  }
}

function attachRecorder(context, sessionName) {
  const record = { session: sessionName, consoleErrors: [], pageErrors: [], failedRequests: [] };
  for (const page of context.pages()) wire(page);
  context.on("page", wire);
  function wire(page) {
    page.on("console", (m) => {
      if (m.type() === "error") record.consoleErrors.push(m.text());
    });
    page.on("pageerror", (e) => record.pageErrors.push(String(e)));
    page.on("requestfailed", (r) =>
      record.failedRequests.push(`${r.method()} ${r.url()} :: ${r.failure()?.errorText}`)
    );
  }
  return record;
}

function classify(records) {
  // Record only what is observed; never infer causes.
  const all = [...records.consoleErrors, ...records.pageErrors].join("\n").toLowerCase();
  return {
    plotlyMentioned: all.includes("plotly"),
    dataframeCssMentioned: all.includes("dataframe") || all.includes("stylesheet"),
  };
}

async function waitApp(page) {
  await page.waitForSelector('[data-testid="stAppViewContainer"]', {
    state: "visible",
    timeout: STEP_TIMEOUT,
  });
  await page.getByRole("tab", { name: COUNTRY_TAB }).waitFor({ timeout: STEP_TIMEOUT });
  await page
    .waitForFunction(
      () => !document.querySelector('[data-testid="stStatusWidget"] img[alt="Running"]'),
      { timeout: STEP_TIMEOUT }
    )
    .catch(() => log("status widget still busy after wait; continuing"));
}

// U02: the component-free text summary must be present in every data tab.
// The preamble is rendered via st.caption; the values via st.markdown. Both
// are native Streamlit elements that survive a chart/table bundle failure.
async function assertTextSummary(page, tabName, observations, { requireValue = false } = {}) {
  const preambleCount = await page.getByText(SUMMARY_PREAMBLE, { exact: false }).count();
  const markdownBlocks = await page.locator('[data-testid="stMarkdownContainer"]').count();
  let valueBullets = 0;
  if (requireValue) {
    valueBullets = await page
      .locator('[data-testid="stMarkdownContainer"]')
      .filter({ hasText: /vintage/ })
      .count();
  }
  observations.push({
    tab: tabName,
    textSummaryPreamble: preambleCount,
    markdownBlocks,
    valueBullets,
  });
  if (preambleCount === 0)
    throw new Error(`text-summary preamble missing in tab "${tabName}"`);
  if (requireValue && valueBullets === 0)
    throw new Error(`text-summary value bullet missing in tab "${tabName}"`);
}

async function clickTab(page, name, evidName, shots, observations, { checkSummary = false } = {}) {
  await page.getByRole("tab", { name }).click();
  await page
    .getByRole("tab", { name })
    .evaluate((el) => el.scrollIntoView({ block: "start" }))
    .catch(() => {});
  await page.waitForTimeout(2500); // let charts finish drawing
  const exceptions = await page.locator('[data-testid="stException"]').count();
  const plotly = await page.locator(".js-plotly-plot").count();
  const dataframes = await page.locator('[data-testid="stDataFrame"]').count();
  observations.push({ tab: name, stExceptionWidgets: exceptions, plotlyCharts: plotly, dataFrames: dataframes });
  if (exceptions > 0) throw new Error(`stException widget visible in tab "${name}"`);
  if (checkSummary) {
    await assertTextSummary(page, name, observations, { requireValue: name === COUNTRY_TAB });
  }
  const file = path.join(EVID_DIR, `${evidName}.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: file, fullPage: true });
  shots.push(file);
  log(`tab visited: ${name} (exceptions=${exceptions} plotly=${plotly} dataframes=${dataframes}) -> ${file}`);
}

async function changeCountry(page, shots, evidPrefix) {
  const box = page.locator('[data-testid="stSidebar"], .main, body')
    .getByLabel(/^Country$/, { exact: true })
    .first();
  let target;
  try {
    target = box;
    await target.click({ timeout: 10_000 });
  } catch {
    target = page.getByRole("combobox").first();
    await target.click({ timeout: 10_000 });
  }
  const options = page.locator('[role="option"]');
  await options.first().waitFor({ timeout: 10_000 });
  const texts = await options.allTextContents();
  if (texts.length < 2) throw new Error("country selectbox has fewer than 2 options");
  await options.nth(1).click();
  log(`country changed to: ${texts[1].trim()}`);
  await page.waitForTimeout(3000); // wait for the chart to re-render
  const file = path.join(EVID_DIR, `${evidPrefix}-country-change.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: file, fullPage: true });
  shots.push(file);
}

async function briefingUntouched(page, name, steps) {
  const gen = page.getByRole("button", { name: "Generate briefing" });
  const genVisible = await gen.isVisible().catch(() => false);
  steps.push(`briefing-button-visible:${genVisible}`);
  log(`session ${name}: Generate briefing button visible=${genVisible} (NOT clicked)`);
}

// --- U03: coverage headline, explicit states, full-history toggle -------------

// The coverage headline (labels.coverage_caption) and the metadata-gated
// survey note render via st.caption; an explicit no-data state would render
// via st.info. Scope to VISIBLE elements so the counts reflect the ACTIVE tab
// (Streamlit keeps every tab's widgets in the DOM, hidden). On real latest-
// vintage data every single-country+indicator selection has values, so the
// all-missing/single states are exercised in the synthetic pytest suite, not
// here; this asserts the real sparse-survey legibility + the survey gate.
async function assertCoverageCaption(page, scope, observations, expect) {
  const caps = (await page.locator('[data-testid="stCaptionContainer"]:visible').allInnerTexts()).join("\n");
  const alerts = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  const has = (t) => caps.includes(t);
  const rec = {
    scope,
    observed: has("Observed"),
    grid: has("Grid"),
    srcGaps: has("Source-confirmed gaps"),
    noRecord: has("No record"),
    survey: has("Survey waves"),
    noDataAlert: alerts.includes("No observed values"),
  };
  observations.push(rec);
  if (!rec.srcGaps || !rec.noRecord)
    throw new Error(`coverage headline (source gaps / no record) missing in ${scope}`);
  if (expect.observedValues != null && !has(`Observed ${expect.observedValues} values`))
    throw new Error(`${scope}: expected "Observed ${expect.observedValues} values"`);
  if (expect.gridPeriods != null && !has(`Grid ${expect.gridPeriods} periods`))
    throw new Error(`${scope}: expected "Grid ${expect.gridPeriods} periods"`);
  if (expect.sourceGaps != null && !has(`Source-confirmed gaps ${expect.sourceGaps}`))
    throw new Error(`${scope}: expected "Source-confirmed gaps ${expect.sourceGaps}"`);
  if (expect.survey === true && !rec.survey)
    throw new Error(`${scope}: metadata-gated survey-wave note missing`);
  if (expect.survey === false && rec.survey)
    throw new Error(`${scope}: unexpected survey note on a non-survey series`);
  if (expect.noData === false && rec.noDataAlert)
    throw new Error(`${scope}: unexpected no-data alert (selection has values)`);
  if (expect.noData === true && !rec.noDataAlert)
    throw new Error(`${scope}: explicit no-data alert missing`);
  log(`coverage ${scope}: ${JSON.stringify(rec)}`);
}

// The "Show full history" checkbox must exist, start unchecked, and toggle the
// chart window without an stException. Scope to the VISIBLE checkbox (Streamlit
// renders every tab's widgets in the DOM; inactive tabs are hidden).
async function assertFullHistoryToggle(page, evidName, shots, observations) {
  const cb = page
    .locator('[data-testid="stCheckbox"]:visible')
    .filter({ hasText: "Show full history" })
    .first();
  await cb.waitFor({ timeout: STEP_TIMEOUT });
  const input = cb.locator('input[type="checkbox"]').first();
  const before = await input.isChecked().catch(() => null);
  await cb.click();
  await page.waitForTimeout(2500);
  const exceptions = await page.locator('[data-testid="stException"]').count();
  const after = await input.isChecked().catch(() => null);
  observations.push({ fullHistoryToggle: evidName, checkedBefore: before, checkedAfter: after, stExceptionWidgets: exceptions });
  if (exceptions > 0) throw new Error(`stException after full-history toggle (${evidName})`);
  const file = path.join(EVID_DIR, `${evidName}.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: file, fullPage: true });
  shots.push(file);
  log(`full-history toggle ${evidName}: checked ${before} -> ${after}, exceptions=${exceptions}`);
  // Return to the default window so the view is left in its initial state.
  await cb.click();
  await page.waitForTimeout(1500);
}

// Drive the Comparison view's single-indicator selectbox (label exactly
// "Indicator"; the provenance one is "Indicator (provenance)", so no clash).
async function selectIndicator(page, matchText) {
  const box = page.getByLabel(/^Indicator$/, { exact: true }).first();
  const options = page.locator('[role="option"]');
  // A click that lands mid-rerun can be swallowed by the combobox (the U05
  // Overview heatmaps + comparison machinery lengthen each rerun), leaving
  // aria-expanded=false with zero options. Retry the open until the listbox
  // actually appears; the option-presence/selection assertion is unchanged.
  let opened = false;
  for (let attempt = 0; attempt < 6 && !opened; attempt++) {
    await box.click({ timeout: 10_000 });
    opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
  }
  if (!opened) throw new Error(`Indicator dropdown did not open for "${matchText}"`);
  const target = options.filter({ hasText: matchText }).first();
  await target.click();
  log(`comparison indicator switched to: ${matchText}`);
  await page.waitForTimeout(3000);
}

// U03 changed-flow session on real data: all-NULL no-data state + coverage
// headline + full-history toggle (Country default), then a dense series via
// the Comparison selectbox; all four tabs revisited; mobile viewport.
async function runU03Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();

  log(`session ${name} (u03-coverage): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Country view: the default indicator account_ownership_pct is the REAL
  // sparse Findex survey series - 5 observed waves (2011/2014/2017/2021/2024)
  // over a 66-period 1960-2025 grid, 61 source-confirmed gaps. The chart opens
  // on the observed span (2011-2024); the survey note is metadata-gated ON.
  await clickTab(page, COUNTRY_TAB, `${name}-country-survey`, shots, observations, { checkSummary: true });
  await assertCoverageCaption(page, "country/account(sparse-survey)", observations, {
    observedValues: PINS.survey.observedValues, gridPeriods: PINS.survey.gridPeriods, sourceGaps: PINS.survey.sourceGaps, survey: true, noData: false,
  });
  await assertFullHistoryToggle(page, `${name}-country-fullhistory`, shots, observations);
  steps.push("country-sparse-survey+fullhistory");

  // Comparison view: switch to a DENSE series (Real GDP growth). The coverage
  // headline still separates the two missingness kinds, the survey note is
  // gated OFF (GDP metadata never says "survey"), and the same toggle works.
  await clickTab(page, COMPARISON_TAB, `${name}-comparison-default`, shots, observations, { checkSummary: true });
  await selectIndicator(page, "Real GDP growth");
  // U05: the comparison default is now <=3 covered; press "All covered" to
  // restore the dense multi-country flow this session verifies (the preset
  // is exercised, every existing expectation below is kept).
  await pressPreset(page, PRESETS[2].label, REGISTERED, observations, "u03-comparison-gdp");
  await assertCoverageCaption(page, "comparison/gdp(dense)", observations, { survey: false, noData: false });
  await assertFullHistoryToggle(page, `${name}-comparison-fullhistory`, shots, observations);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error("stException in comparison after indicator switch");
  const gdpShot = path.join(EVID_DIR, `${name}-comparison-gdp.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: gdpShot, fullPage: true });
  shots.push(gdpShot);
  steps.push("comparison-gdp+fullhistory");

  // Remaining tabs; briefing inspected only (no paid generation).
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations, { checkSummary: true });
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  steps.push("tabs:provenance,briefing");

  // Mobile viewport (390x844).
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  steps.push("mobile-viewport");
  await page.setViewportSize(DESKTOP);

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u03-coverage",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U04: Overview entry point, headline cards, navigation ------------------

// Real-data expectations pinned to the frozen dev database (queried from the
// running API, paginated to exhaustion, BEFORE implementation; see
// evidence/U04/design-notes.md). The four USA latest periods DIFFER - the
// real instance of the required different-periods case. BRA policy_rate
// serves 0 rows -> the explicit Unavailable card. No refresh ran during U04;
// a mismatch here is a signal to investigate, never to loosen silently.
// U16.2: the card expectations are dataset pins (defaults = the frozen-local
// values above); every reference below keeps the same name and checks.
const USA_CARDS = PINS.usaCards;
const BRA_CARDS = PINS.braCards;
const SOURCE_HREFS = [
  "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG",
  "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG",
  "https://data.worldbank.org/indicator/SL.UEM.TOTL.ZS",
  "https://fred.stlouisfed.org/series/FEDFUNDS",
];

async function visibleText(page, selector) {
  return (await page.locator(`${selector}:visible`).allInnerTexts()).join("\n");
}

// Assert every expected card (label + value + change/reason caption) against
// the VISIBLE metrics/captions of the active Overview tab (Streamlit keeps
// every tab's widgets in the DOM, hidden).
async function assertOverviewCards(page, scope, cards, observations) {
  // Wait for the re-render to land (initial load / economy switch) before
  // reading; a fixed sleep alone races the server-side fetch.
  await page
    .locator('[data-testid="stMetric"]:visible')
    .filter({ hasText: cards[0].value })
    .first()
    .waitFor({ timeout: STEP_TIMEOUT });
  const metrics = await visibleText(page, '[data-testid="stMetric"]');
  const captions = await visibleText(page, '[data-testid="stCaptionContainer"]');
  const rec = { scope, cards: [] };
  for (const c of cards) {
    const ok = metrics.includes(c.label) && metrics.includes(c.value) && captions.includes(c.caption);
    rec.cards.push({ label: c.label, value: c.value, ok });
    if (!ok)
      throw new Error(`${scope}: card "${c.label}" missing value "${c.value}" or caption "${c.caption}"`);
  }
  observations.push(rec);
  log(`overview cards ${scope}: all ${cards.length} verified`);
}

// Visible ten-year trend charts + their rendered x-ranges. The range is a
// VIEW DEFAULT (U03): the trace keeps every served period; here we verify
// the default window really is ~10 years ending at the latest observed period.
async function assertTrendCharts(page, scope, expectedCount, observations) {
  await page.waitForTimeout(2500); // let the charts finish drawing (as clickTab does)
  const charts = page.locator(".js-plotly-plot:visible");
  const count = await charts.count();
  const ranges = await charts.evaluateAll((els) =>
    els.map((el) => (el.layout && el.layout.xaxis && el.layout.xaxis.range) || null)
  );
  observations.push({ scope, visibleTrendCharts: count, xRanges: ranges });
  if (count !== expectedCount)
    throw new Error(`${scope}: expected ${expectedCount} visible trend charts, saw ${count}`);
  for (const r of ranges) {
    if (!r || r.length !== 2)
      throw new Error(`${scope}: trend chart without an explicit x-range`);
    const years = (Date.parse(r[1]) - Date.parse(r[0])) / (365.25 * 24 * 3600 * 1000);
    if (!(years >= 9 && years <= 11))
      throw new Error(`${scope}: trend window ${r[0]}..${r[1]} spans ${years.toFixed(2)} years, not ~10`);
  }
  log(`trend charts ${scope}: ${count} visible, ranges ${JSON.stringify(ranges)}`);
}

// Drive the Overview economy selectbox (label exactly "Economy"; the Country
// view's widget is "Country", so no clash).
async function selectEconomy(page, iso3) {
  const box = page.getByLabel(/^Economy$/, { exact: true }).first();
  const options = page.locator('[role="option"]');
  // Retry the open: a click landing mid-rerun (heavier U05 Overview render)
  // can be swallowed, leaving the listbox closed. Assertion unchanged.
  let opened = false;
  for (let attempt = 0; attempt < 6 && !opened; attempt++) {
    await box.click({ timeout: 10_000 });
    opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
  }
  if (!opened) throw new Error(`Economy dropdown did not open for "${iso3}"`);
  const target = options.filter({ hasText: iso3 }).first();
  await target.click();
  log(`overview economy switched to: ${iso3}`);
  await page.waitForTimeout(3000);
}

async function assertOverviewActive(page, scope, expectedValue, observations) {
  // The first script run may still be fetching when waitApp returns; wait
  // for the expected card value to be VISIBLE before asserting.
  await page
    .locator('[data-testid="stMetric"]:visible')
    .filter({ hasText: expectedValue })
    .first()
    .waitFor({ timeout: STEP_TIMEOUT });
  const selected = await page.getByRole("tab", { name: OVERVIEW_TAB }).getAttribute("aria-selected");
  const metrics = await visibleText(page, '[data-testid="stMetric"]');
  const exceptions = await page.locator('[data-testid="stException"]').count();
  observations.push({ scope, overviewAriaSelected: selected, stExceptionWidgets: exceptions });
  if (selected !== "true") throw new Error(`${scope}: Overview tab not selected`);
  if (!metrics.includes(expectedValue))
    throw new Error(`${scope}: Overview cards not rendered after return`);
  if (exceptions > 0) throw new Error(`${scope}: stException visible`);
}

// U04 changed-flow session on real data: Overview entry point, USA cards +
// source links + ten-year trends, BRA economy switch (unavailable policy
// rate), return-from-each-original-tab, diagnostics out of the sidebar,
// mobile viewport. Briefing inspected only (no paid generation).
async function runU04Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();

  log(`session ${name} (u04-overview): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Overview is the FIRST tab and is selected by default - the entry point.
  // Wait for the FULL tab bar to paint before asserting its order: Streamlit
  // renders the st.tabs buttons progressively, and waitApp only guarantees the
  // Country tab plus an idle status widget. Reading immediately after load can
  // catch a partial bar (Overview/Country/Comparison) - a render race, not a
  // missing tab. The exact 6-tab order assertion below is UNCHANGED; we only
  // wait until every tab is in the DOM so the order is testable.
  await page.waitForFunction(
    (n) => document.querySelectorAll('[role="tab"]').length >= n,
    TABS.length + 1,
    { timeout: STEP_TIMEOUT }
  );
  const tabLabels = (await page.getByRole("tab").allInnerTexts()).map((t) => t.trim());
  observations.push({ tabOrder: tabLabels });
  if (tabLabels[0] !== OVERVIEW_TAB || JSON.stringify(tabLabels.slice(1)) !== JSON.stringify(TABS))
    throw new Error(`tab bar must be [Overview, ...the five data/nav tabs in order], saw ${JSON.stringify(tabLabels)}`);
  await assertOverviewActive(page, "default-entry", USA_CARDS[0].value, observations);
  const usaShot = path.join(EVID_DIR, `${name}-overview-usa.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: usaShot, fullPage: true });
  shots.push(usaShot);
  steps.push("overview-default-usa");

  // Group map + component-free text summary before the metrics.
  const mapCaption = await visibleText(page, '[data-testid="stCaptionContainer"]');
  for (const group of ["Explore", "Research", "Briefing", "Methodology"]) {
    if (!mapCaption.includes(group)) throw new Error(`group map missing "${group}"`);
  }
  await assertTextSummary(page, OVERVIEW_TAB, observations, { requireValue: true });
  await assertOverviewCards(page, "USA", USA_CARDS, observations);

  // Provider source links: canonical URLs built from the SERVED codes.
  for (const href of SOURCE_HREFS) {
    const n = await page.locator(`[data-testid="stMarkdownContainer"] a[href="${href}"]:visible`).count();
    observations.push({ sourceLink: href, visibleCount: n });
    if (n < 1) throw new Error(`source link not rendered: ${href}`);
  }

  // Ten-year trends: four charts, each opening on a ~10-year window.
  await assertTrendCharts(page, "USA", 4, observations);
  steps.push("usa-cards+sources+trends");

  // Economy switch: BRA policy rate is explicitly Unavailable (USA-only catalog).
  await selectEconomy(page, "BRA");
  await assertOverviewCards(page, "BRA", BRA_CARDS, observations);
  await assertTrendCharts(page, "BRA", 3, observations);
  const braShot = path.join(EVID_DIR, `${name}-overview-bra.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: braShot, fullPage: true });
  shots.push(braShot);
  steps.push("bra-switch-unavailable-policy");

  // Switch back: USA cards restored (no stale BRA values).
  await selectEconomy(page, "USA");
  await assertOverviewCards(page, "USA-restored", USA_CARDS, observations);
  steps.push("usa-restored");

  // Return from EACH original tab: visit, then click back to Overview.
  for (const tab of TABS) {
    await clickTab(page, tab, `${name}-visit-${tab.split(" ")[0].toLowerCase()}`, shots, observations, {
      checkSummary: DATA_TABS.includes(tab),
    });
    // U05: the Comparison default is now <=3 covered; press "All covered"
    // so the visited comparison carries the full panel (preset exercised).
    if (tab === COMPARISON_TAB)
      await pressPreset(page, PRESETS[2].label, REGISTERED, observations, "u04-comparison");
    if (tab === BRIEFING_TAB) await briefingUntouched(page, name, steps);
    await page.getByRole("tab", { name: OVERVIEW_TAB }).click();
    await page.waitForTimeout(1500);
    await assertOverviewActive(page, `return-from-${tab}`, USA_CARDS[0].value, observations);
    steps.push(`return-from:${tab}`);
  }

  // Diagnostics: no localhost code in the public sidebar; the collapsed
  // Developer diagnostics expander at the page foot still carries it.
  const sidebarCode = (await page.locator('[data-testid="stSidebar"] code').allInnerTexts()).join("\n");
  const sidebarText = await visibleText(page, '[data-testid="stSidebar"]');
  observations.push({
    sidebarLocalhostCode: sidebarCode.includes("127.0.0.1"),
    sidebarStatusLine: sidebarText.includes("Service: ok"),
  });
  if (sidebarCode.includes("127.0.0.1")) throw new Error("localhost code block still in the public sidebar");
  if (!sidebarText.includes("Service: ok")) throw new Error("sidebar service-status line missing");
  const exp = page.locator('[data-testid="stExpander"]').filter({ hasText: "Developer diagnostics" }).first();
  await exp.waitFor({ timeout: STEP_TIMEOUT });
  await exp.locator("summary").click();
  await page.waitForTimeout(800);
  const expCode = (await page.locator('[data-testid="stExpander"] code:visible').allInnerTexts()).join("\n");
  observations.push({ diagnosticsExpanderCode: expCode.includes(PINS.diagnosticsUrl) });
  if (!expCode.includes(PINS.diagnosticsUrl))
    throw new Error("Developer diagnostics expander does not carry the service URL");
  await exp.locator("summary").click(); // collapse again
  steps.push("diagnostics-out-of-sidebar");

  // Mobile viewport (390x844): Overview readable, no horizontal overflow.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  const mobileCaptions = await visibleText(page, '[data-testid="stCaptionContainer"]');
  const mobileExc = await page.locator('[data-testid="stException"]').count();
  observations.push({
    mobileViewport: MOBILE,
    ...overflow,
    textSummaryVisible: mobileCaptions.includes(SUMMARY_PREAMBLE),
    stExceptionWidgets: mobileExc,
  });
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  if (mobileExc > 0) throw new Error("stException on mobile Overview");
  if (!mobileCaptions.includes(SUMMARY_PREAMBLE)) throw new Error("text summary missing on mobile Overview");
  if (overflow.scrollWidth > overflow.innerWidth)
    throw new Error(`mobile horizontal overflow: scrollWidth ${overflow.scrollWidth} > innerWidth ${overflow.innerWidth}`);
  steps.push("mobile-viewport");
  await page.setViewportSize(DESKTOP);

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u04-overview",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U04.1: chart display modes (view-only preference, never a data change) --

const MODE_LABELS = ["Observed Points", "Continuous Segments", "Connect All Observations"];
const CONNECT_ALL_NOTE =
  "Dashed lines connect available observations for visual reference only. " +
  "Missing values remain unobserved and are excluded from calculations.";
// Substring mapping (exact-title matching failed historically: wrap_title
// inserts <br> into long titles). Order is irrelevant for the four headline
// series; "Account ownership" is the survey series' stable prefix.
const TITLE_TO_INDICATOR = [
  ["Real GDP growth", "gdp_real_growth"],
  ["Consumer price inflation", "cpi_inflation"],
  ["Unemployment rate", "unemployment_rate"],
  ["Short-term policy rate", "policy_rate"],
  ["Account ownership", "account_ownership_pct"],
];

const normText = (s) => String(s || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
const sameJson = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Paginated to exhaustion (limit=500 + X-Total-Count): page 1 alone never
// proves a series all-NULL. Sorted by period - the served grid order.
async function apiObs(indicatorId, countryIso3) {
  const rows = [];
  let offset = 0;
  for (;;) {
    const q = new URLSearchParams({
      indicator_id: indicatorId, country_iso3: countryIso3,
      latest_vintage: "true", limit: "500", offset: String(offset),
    }).toString();
    const res = await fetch(`${API_URL}/observations?${q}`, { signal: AbortSignal.timeout(30_000) });
    if (!res.ok) throw new Error(`API /observations -> ${res.status} (${indicatorId}/${countryIso3})`);
    const total = Number(res.headers.get("x-total-count"));
    const pageRows = await res.json();
    rows.push(...pageRows);
    offset += pageRows.length;
    if (!pageRows.length || (total && offset >= total) || (!total && pageRows.length < 500)) break;
  }
  return rows.sort((a, b) => (a.period < b.period ? -1 : a.period > b.period ? 1 : 0));
}

// Independently derived bridge expectation: consecutive OBSERVED grid
// positions separated by >=1 missing period. Two genuine endpoints only.
function expectedBridges(rows) {
  const observedIdx = [];
  rows.forEach((r, i) => { if (r.value !== null) observedIdx.push(i); });
  const pairs = [];
  for (let k = 0; k + 1 < observedIdx.length; k++) {
    const a = observedIdx[k], b = observedIdx[k + 1];
    if (b > a + 1) pairs.push({ x: [rows[a].period, rows[b].period], y: [rows[a].value, rows[b].value] });
  }
  return pairs;
}

function isolatedPeriods(rows) {
  const out = [];
  rows.forEach((r, i) => {
    if (r.value === null) return;
    const prev = i > 0 && rows[i - 1].value !== null;
    const next = i + 1 < rows.length && rows[i + 1].value !== null;
    if (!prev && !next) out.push(r.period);
  });
  return out;
}

// Visible Plotly figures with their FULL trace data (x/y arrays included) so
// data identity with the API is checked, not just trace counts.
async function extractCharts(page) {
  return page.locator(".js-plotly-plot:visible").evaluateAll((els) =>
    els.map((el) => ({
      title: (el.layout && el.layout.title && el.layout.title.text) || "",
      xrange: (el.layout && el.layout.xaxis && el.layout.xaxis.range) || null,
      traces: (el.data || []).map((t) => ({
        name: t.name,
        mode: t.mode,
        connectgaps: t.connectgaps,
        showlegend: t.showlegend,
        hoverinfo: t.hoverinfo || null,
        dash: (t.line && t.line.dash) || null,
        x: Array.from(t.x || []),
        y: Array.from(t.y || []),
      })),
    }))
  );
}

// A bridge is a 2-point line trace with hover suppressed; the analytical line
// is a full-grid line trace with hover. Marker traces are neither.
const isBridge = (t) => t.mode === "lines" && t.hoverinfo === "skip" && t.x.length === 2;
const isAnalytical = (t) => t.mode === "lines" && t.hoverinfo !== "skip";

async function visibleCaptions(page) {
  return page.locator('[data-testid="stCaptionContainer"]:visible').allInnerTexts();
}

async function noteVisible(page) {
  const caps = await visibleCaptions(page);
  return caps.some((t) => normText(t) === CONNECT_ALL_NOTE);
}

// The coverage headline caption (U03) - must be IDENTICAL across display modes.
async function coverageCaptionText(page) {
  const caps = await visibleCaptions(page);
  const hit = caps.find((t) => t.includes("Observed") && t.includes("Grid"));
  if (!hit) throw new Error("coverage caption not found among visible captions");
  return normText(hit);
}

async function displayModeValue(page) {
  // Streamlit 1.68 renders a react-aria ComboBox: the selected label is the
  // combobox input's value, and the input carries aria-label "Chart Display
  // Mode" (the widget container also has the stable st-key-chart-display-mode
  // class). No baseweb select element exists.
  const input = page.getByLabel(/^Chart Display Mode$/, { exact: true }).first();
  return (await input.inputValue()).trim();
}

// Drive the global selector. Readiness is CONTENT-based (the rendered charts
// and captions must reflect the new mode), never a fixed sleep alone.
async function setDisplayMode(page, label, observations, scope) {
  // Streamlit keeps the sidebar collapsed across viewport resizes: after the
  // mobile section closes the sidebar and the page returns to desktop width,
  // the selector sits in a zero-width off-canvas sidebar. Expand it first
  // (the button is hidden whenever the sidebar is already open, so this is a
  // no-op in the normal desktop/mobile-open flows).
  const expand = page.locator('[data-testid="stExpandSidebarButton"]').first();
  if (await expand.isVisible().catch(() => false)) {
    await expand.click();
    await page.waitForTimeout(1200);
  }
  const box = page.getByLabel(/^Chart Display Mode$/, { exact: true }).first();
  await box.click({ timeout: 10_000 });
  const options = page.locator('[role="option"]');
  await options.first().waitFor({ timeout: 10_000 });
  const texts = (await options.allTextContents()).map((t) => t.trim());
  if (!sameJson(texts, MODE_LABELS))
    throw new Error(`display-mode options ${JSON.stringify(texts)} != ${JSON.stringify(MODE_LABELS)}`);
  await options.filter({ hasText: label }).first().click();
  if (label === "Connect All Observations") {
    await page.waitForFunction(
      () => [...document.querySelectorAll('[data-testid="stCaptionContainer"]')].some(
        (el) => el.getClientRects().length > 0 &&
          el.textContent.includes("Dashed lines connect available observations")),
      { timeout: STEP_TIMEOUT });
  } else if (label === "Observed Points") {
    // Readiness scope: display modes apply ONLY to time-series (scatter)
    // charts. Bar and heatmap are contractually EXCLUDED chart types and never
    // carry a `mode`; the U05 Overview country-by-time heatmaps sit in a
    // collapsed expander yet still report client rects, so counting them here
    // makes the markers-only gate unsatisfiable. Scope to scatter-bearing plots
    // (the same charts extractCharts/assertTrendCharts assert on via :visible);
    // the per-chart markers/data assertions below are unchanged.
    await page.waitForFunction(() => {
      const els = [...document.querySelectorAll(".js-plotly-plot")].filter(
        (el) => el.getClientRects().length > 0 && (el.data || []).some((t) => t.type === "scatter" || t.type === "scattergl"));
      return els.length > 0 && els.every((el) => (el.data || []).length > 0 && el.data.every((t) => t.mode === "markers"));
    }, { timeout: STEP_TIMEOUT });
  } else {
    await page.waitForFunction(() => {
      const els = [...document.querySelectorAll(".js-plotly-plot")].filter((el) => el.getClientRects().length > 0);
      const noBridges = els.every((el) => (el.data || []).every((t) => !(t.mode === "lines" && t.hoverinfo === "skip")));
      const noNote = ![...document.querySelectorAll('[data-testid="stCaptionContainer"]')].some(
        (el) => el.getClientRects().length > 0 && el.textContent.includes("Dashed lines connect available observations"));
      return noBridges && noNote;
    }, { timeout: STEP_TIMEOUT });
  }
  await page.waitForTimeout(1200); // let Plotly finish redrawing
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after display-mode switch to "${label}" (${scope})`);
  observations.push({ displayModeSwitch: scope, label, stExceptionWidgets: exc });
  log(`display mode -> ${label} (${scope})`);
}

async function selectCountry(page, iso3) {
  const box = page.getByLabel(/^Country$/, { exact: true }).first();
  const options = page.locator('[role="option"]');
  // Retry the open: a click landing mid-rerun (the heavier U16.6 profile render)
  // can be swallowed, leaving the listbox closed (the proven selectEconomy idiom).
  let opened = false;
  for (let attempt = 0; attempt < 6 && !opened; attempt++) {
    await box.click({ timeout: 10_000 });
    opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
  }
  if (!opened) throw new Error(`Country dropdown did not open for "${iso3}"`);
  await options.filter({ hasText: iso3 }).first().click();
  // Wait until a visible chart actually carries the new country's series.
  await page.waitForFunction((iso) => {
    const els = [...document.querySelectorAll(".js-plotly-plot")].filter((el) => el.getClientRects().length > 0);
    return els.some((el) => (el.data || []).some((t) => t.name === iso));
  }, iso3, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1500);
  log(`country changed to: ${iso3}`);
}

// Single-country chart vs the API: exact x/y identity (NULLs preserved),
// connectgaps False, and the mode-correct bridge set (none in the default
// mode; exactly the API-derived genuine-endpoint pairs in connect_all).
async function assertChartMatchesApi(chart, indicatorId, countryIso3, scope, observations, mode) {
  const rows = await apiObs(indicatorId, countryIso3);
  const xs = rows.map((r) => r.period);
  const ys = rows.map((r) => r.value);
  const analytical = chart.traces.filter(isAnalytical);
  if (analytical.length !== 1)
    throw new Error(`${scope}: expected 1 analytical trace, saw ${analytical.length}`);
  const t = analytical[0];
  if (!sameJson(t.x, xs)) throw new Error(`${scope}: trace.x != served periods (${t.x.length} vs ${xs.length})`);
  if (!sameJson(t.y, ys)) throw new Error(`${scope}: trace.y != served values (NULLs must be preserved)`);
  if (t.connectgaps !== false) throw new Error(`${scope}: analytical connectgaps != false`);
  const bridges = chart.traces.filter(isBridge).sort((a, b) => (a.x[0] < b.x[0] ? -1 : 1));
  const expected = mode === "connect_all" ? expectedBridges(rows) : [];
  const got = bridges.map((b) => ({ x: b.x, y: b.y }));
  if (!sameJson(got, expected))
    throw new Error(`${scope}: bridges ${JSON.stringify(got)} != expected ${JSON.stringify(expected)}`);
  for (const b of bridges) {
    if (b.showlegend !== false) throw new Error(`${scope}: bridge carries a legend entry`);
    if (b.hoverinfo !== "skip") throw new Error(`${scope}: bridge carries hover`);
    if (b.dash !== "dash") throw new Error(`${scope}: bridge dash != "dash"`);
  }
  observations.push({
    scope, indicatorId, countryIso3, mode, periods: xs.length,
    nulls: ys.filter((v) => v === null).length, bridges: bridges.length,
  });
  return { rows, analytical: t, bridges };
}

// U04.1 changed-flow session on real data: all three display modes across
// Overview / Country / Comparison, API data identity per mode, persistence,
// the exact visual-only note, mobile sidebar operation. Briefing inspected
// only (no paid generation). Restores the default mode at the end.
async function runU041Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();

  log(`session ${name} (u041-display-modes): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Selector: exact option set + default Continuous Segments.
  const defaultValue = await displayModeValue(page);
  if (defaultValue !== "Continuous Segments")
    throw new Error(`default display mode is "${defaultValue}", expected "Continuous Segments"`);
  const stableKey = await page.evaluate(() => !!document.querySelector(".st-key-chart-display-mode"));
  if (!stableKey) throw new Error("stable widget key class st-key-chart-display-mode missing");
  observations.push({ selectorDefault: defaultValue, stableWidgetKey: stableKey });
  await setDisplayMode(page, "Continuous Segments", observations, "selector-default");
  steps.push("selector-default-continuous-segments");

  // Overview baseline (default mode): four dense charts, trace data == API.
  await assertTrendCharts(page, "u041-overview-baseline", 4, observations);
  let charts = await extractCharts(page);
  if (charts.length !== 4) throw new Error(`Overview: expected 4 charts, saw ${charts.length}`);
  if (await noteVisible(page)) throw new Error("connect-all note visible in the default mode");
  const baseline = [];
  for (const chart of charts) {
    const title = normText(chart.title);
    const hit = TITLE_TO_INDICATOR.find(([frag]) => title.includes(frag));
    if (!hit) throw new Error(`Overview chart title unmapped: "${title}"`);
    const { analytical } = await assertChartMatchesApi(
      chart, hit[1], "USA", `overview/${hit[1]}`, observations, "continuous_segments");
    baseline.push({ indicator: hit[1], x: analytical.x, y: analytical.y });
  }
  steps.push("overview-baseline-api-identity");

  // Observed Points: markers only, the SAME full grid (None preserved).
  await setDisplayMode(page, "Observed Points", observations, "overview");
  charts = await extractCharts(page);
  if (charts.length !== 4) throw new Error("Overview observed_points: chart count changed");
  for (let i = 0; i < charts.length; i++) {
    const c = charts[i];
    if (c.traces.length !== 1)
      throw new Error(`Overview observed_points: chart ${i} has ${c.traces.length} traces, expected 1 markers-only`);
    const t = c.traces[0];
    if (t.mode !== "markers") throw new Error(`Overview observed_points: chart ${i} trace mode ${t.mode}`);
    if (!sameJson(t.x, baseline[i].x) || !sameJson(t.y, baseline[i].y))
      throw new Error(`Overview observed_points: chart ${i} data differs from the analytical baseline`);
    if (t.showlegend !== false) throw new Error("single-series markers trace must not add a legend entry");
  }
  if (await noteVisible(page)) throw new Error("connect-all note visible in Observed Points");
  const opShot = path.join(EVID_DIR, `${name}-overview-observed-points.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: opShot, fullPage: true });
  shots.push(opShot);
  steps.push("overview-observed-points");

  // Connect All on dense USA: analytical identical, ZERO bridges, note shown.
  await setDisplayMode(page, "Connect All Observations", observations, "overview");
  if (!(await noteVisible(page))) throw new Error("connect-all note missing on Overview");
  charts = await extractCharts(page);
  for (let i = 0; i < charts.length; i++) {
    const c = charts[i];
    const analytical = c.traces.filter(isAnalytical);
    if (analytical.length !== 1) throw new Error(`Overview connect_all: chart ${i} analytical trace count`);
    if (!sameJson(analytical[0].x, baseline[i].x) || !sameJson(analytical[0].y, baseline[i].y))
      throw new Error(`Overview connect_all: chart ${i} analytical data differs from baseline`);
    if (analytical[0].connectgaps !== false) throw new Error(`Overview connect_all: chart ${i} connectgaps != false`);
    if (c.traces.filter(isBridge).length !== 0)
      throw new Error(`Overview connect_all: dense chart ${i} grew bridges`);
  }
  const caShot = path.join(EVID_DIR, `${name}-overview-connect-all.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: caShot, fullPage: true });
  shots.push(caShot);
  steps.push("overview-connect-all-dense-zero-bridges");

  // Country view: BRA + the real sparse Findex survey (default indicator).
  await clickTab(page, COUNTRY_TAB, `${name}-country-connect-all`, shots, observations, { checkSummary: true });
  let countryCharts = await extractCharts(page);
  if (countryCharts.length !== 1) throw new Error("Country view: expected 1 chart");
  if (!normText(countryCharts[0].title).includes("Account ownership"))
    throw new Error(`Country default indicator is not the survey series: "${countryCharts[0].title}"`);
  const bra = await assertChartMatchesApi(
    countryCharts[0], "account_ownership_pct", "BRA", "country/BRA/survey", observations, "connect_all");
  if (bra.rows.length !== PINS.survey.gridPeriods) throw new Error(`BRA survey grid ${bra.rows.length} != ${PINS.survey.gridPeriods}`);
  const braObserved = bra.rows.filter((r) => r.value !== null).map((r) => r.period);
  if (!sameJson(braObserved, PINS.survey.waves))
    throw new Error(`BRA survey waves ${JSON.stringify(braObserved)} != pinned ${JSON.stringify(PINS.survey.waves)}`);
  if (bra.bridges.length !== PINS.survey.bridgesPerCountry) throw new Error(`BRA bridges ${bra.bridges.length} != ${PINS.survey.bridgesPerCountry}`);
  const braMarkers = countryCharts[0].traces.filter((t) => t.mode === "markers");
  if (braMarkers.length !== 1 || !sameJson(braMarkers[0].x, braObserved))
    throw new Error("BRA isolated-marker trace must mark exactly the pinned observed waves");
  await assertCoverageCaption(page, "u041-country/BRA(sparse-survey)", observations, {
    observedValues: PINS.survey.observedValues, gridPeriods: PINS.survey.gridPeriods, sourceGaps: PINS.survey.sourceGaps, survey: true, noData: false,
  });
  const covConnect = await coverageCaptionText(page);
  steps.push("country-BRA-survey-connect-all");

  // Full-history toggle in connect_all: the window expands, the bridge set
  // and the served grid do not change.
  const cb = page.locator('[data-testid="stCheckbox"]:visible').filter({ hasText: "Show full history" }).first();
  await cb.click();
  await page.waitForTimeout(2500);
  countryCharts = await extractCharts(page);
  const fh = countryCharts[0];
  if (!fh.xrange || Date.parse(fh.xrange[0]) !== Date.parse(PINS.survey.fullHistoryStart) || Date.parse(fh.xrange[1]) !== Date.parse(PINS.survey.fullHistoryEnd))
    throw new Error(`full-history window ${JSON.stringify(fh.xrange)} does not span the ${PINS.survey.fullHistoryStart}..${PINS.survey.fullHistoryEnd} grid`);
  if (fh.traces.filter(isBridge).length !== PINS.survey.bridgesPerCountry) throw new Error("full-history toggle changed the bridge set");
  const fhAnalytical = fh.traces.filter(isAnalytical)[0];
  if (!sameJson(fhAnalytical.x, bra.rows.map((r) => r.period))) throw new Error("full-history toggle dropped periods");
  const fhShot = path.join(EVID_DIR, `${name}-country-fullhistory-connect-all.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: fhShot, fullPage: true });
  shots.push(fhShot);
  await cb.click(); // back to the observed-span default
  await page.waitForTimeout(1500);
  steps.push("country-fullhistory-connect-all");

  // Mode switches on Country: data identity + identical coverage captions.
  await setDisplayMode(page, "Observed Points", observations, "country");
  countryCharts = await extractCharts(page);
  const opTraces = countryCharts[0].traces;
  if (opTraces.length !== 1 || opTraces[0].mode !== "markers")
    throw new Error("Country observed_points must be a single markers-only trace");
  if (!sameJson(opTraces[0].x, bra.rows.map((r) => r.period)) || !sameJson(opTraces[0].y, bra.rows.map((r) => r.value)))
    throw new Error("Country observed_points data differs from the served grid");
  if (await noteVisible(page)) throw new Error("note visible in Observed Points");
  const covObserved = await coverageCaptionText(page);
  if (covObserved !== covConnect) throw new Error("coverage caption changed between display modes (Country)");

  await setDisplayMode(page, "Continuous Segments", observations, "country");
  countryCharts = await extractCharts(page);
  const cs = await assertChartMatchesApi(
    countryCharts[0], "account_ownership_pct", "BRA", "country/BRA/continuous", observations, "continuous_segments");
  if (cs.bridges.length !== 0) throw new Error("Continuous Segments must draw no bridges");
  const csMarkers = countryCharts[0].traces.filter((t) => t.mode === "markers");
  if (csMarkers.length !== 1 || !sameJson(csMarkers[0].x, braObserved))
    throw new Error("isolated markers must survive in Continuous Segments");
  if (await noteVisible(page)) throw new Error("note visible in Continuous Segments");
  const covContinuous = await coverageCaptionText(page);
  if (covContinuous !== covConnect) throw new Error("coverage caption changed between display modes (Country)");
  steps.push("country-mode-switches-caption-identity");

  // Persistence: country change BRA -> CHN keeps connect_all.
  await setDisplayMode(page, "Connect All Observations", observations, "country-pre-change");
  await selectCountry(page, "CHN");
  if ((await displayModeValue(page)) !== "Connect All Observations")
    throw new Error("display mode lost on country change");
  if (!(await noteVisible(page))) throw new Error("note missing after country change");
  countryCharts = await extractCharts(page);
  await assertChartMatchesApi(countryCharts[0], "account_ownership_pct", "CHN", "country/CHN/survey", observations, "connect_all");
  steps.push("country-change-CHN-mode-persisted");

  // Persistence: tab navigation (Comparison -> Country) keeps the mode.
  await clickTab(page, COMPARISON_TAB, `${name}-comparison-nav`, shots, observations, { checkSummary: true });
  if ((await displayModeValue(page)) !== "Connect All Observations")
    throw new Error("display mode lost on tab navigation");
  await clickTab(page, COUNTRY_TAB, `${name}-country-return`, shots, observations, { checkSummary: true });
  if ((await displayModeValue(page)) !== "Connect All Observations")
    throw new Error("display mode lost on return to Country");
  countryCharts = await extractCharts(page);
  await assertChartMatchesApi(countryCharts[0], "account_ownership_pct", "CHN", "country/CHN/return", observations, "connect_all");
  steps.push("tab-navigation-mode-persisted");

  // Comparison: all 10 economies on the survey series - per-country bridges
  // against the API (MEX's 2022 wave included), duplicate-free 10-entry legend.
  await clickTab(page, COMPARISON_TAB, `${name}-comparison-connect-all`, shots, observations, { checkSummary: true });
  // U05: the comparison default is now <=3 covered; press "All covered" to
  // restore the 10-economy survey flow (preset exercised, every expectation
  // below kept: 10 analytical traces, per-country API bridges, 10-entry legend).
  await pressPreset(page, PRESETS[2].label, REGISTERED, observations, "u041-comparison-survey");
  let compCharts = await extractCharts(page);
  if (compCharts.length !== 1) throw new Error("Comparison: expected 1 chart");
  if (!normText(compCharts[0].title).includes("Account ownership"))
    throw new Error("Comparison default indicator is not the survey series");
  const compTraces = compCharts[0].traces;
  const compAnalytical = compTraces.filter(isAnalytical);
  if (compAnalytical.length !== REGISTERED.length)
    throw new Error(`Comparison: ${compAnalytical.length} analytical traces, expected ${REGISTERED.length}`);
  const legendNames = compTraces.filter((t) => t.showlegend === true).map((t) => t.name);
  if (legendNames.length !== REGISTERED.length || new Set(legendNames).size !== REGISTERED.length)
    throw new Error(`Comparison legend duplicated/missing: ${JSON.stringify(legendNames)}`);
  const compBridges = compTraces.filter(isBridge);
  let totalExpected = 0;
  for (const at of compAnalytical) {
    const rows = await apiObs("account_ownership_pct", at.name);
    if (!sameJson(at.x, rows.map((r) => r.period)) || !sameJson(at.y, rows.map((r) => r.value)))
      throw new Error(`Comparison ${at.name}: trace data != served grid`);
    if (at.connectgaps !== false) throw new Error(`Comparison ${at.name}: connectgaps != false`);
    const expected = expectedBridges(rows);
    totalExpected += expected.length;
    const mine = compBridges.filter((b) => b.name === at.name);
    const got = mine.map((b) => ({ x: b.x, y: b.y })).sort((a, b) => (a.x[0] < b.x[0] ? -1 : 1));
    if (!sameJson(got, expected))
      throw new Error(`Comparison ${at.name}: bridges ${JSON.stringify(got)} != API ${JSON.stringify(expected)}`);
    for (const b of mine) {
      if (b.showlegend !== false || b.hoverinfo !== "skip" || b.dash !== "dash")
        throw new Error(`Comparison ${at.name}: bridge must be legend-free, hover-free, dashed`);
    }
    const iso = isolatedPeriods(rows);
    const mk = compTraces.filter((t) => t.mode === "markers" && t.name === at.name);
    if (mk.length !== 1 || !sameJson(mk[0].x, iso))
      throw new Error(`Comparison ${at.name}: isolated markers != observed waves`);
  }
  if (compBridges.length !== totalExpected) throw new Error("Comparison: unexpected extra bridges");
  if (!(await noteVisible(page))) throw new Error("note missing on Comparison");
  observations.push({
    scope: "comparison/survey/10-countries", analytical: compAnalytical.length,
    bridges: compBridges.length, legend: legendNames.length,
    mexBridgeEndpoints: compBridges.filter((b) => b.name === "MEX").map((b) => b.x),
  });
  // U05 explicit pins on top of the API-derived checks: the survey bridge
  // total is 40, and MEX's endpoints are its OWN waves 2011/2014/2017/2022/
  // 2024 (MEX serves 2022 where the other economies serve 2021).
  if (compBridges.length !== PINS.survey.totalBridges)
    throw new Error(`Comparison survey bridges ${compBridges.length} != pinned ${PINS.survey.totalBridges}`);
  const mexEndpoints = compBridges
    .filter((b) => b.name === "MEX")
    .map((b) => b.x)
    .sort((a, b) => (a[0] < b[0] ? -1 : 1));
  const MEX_PINNED = PINS.survey.mexEndpoints;
  if (!sameJson(mexEndpoints, MEX_PINNED))
    throw new Error(`MEX bridge endpoints ${JSON.stringify(mexEndpoints)} != pinned ${JSON.stringify(MEX_PINNED)}`);
  const compShot = path.join(EVID_DIR, `${name}-comparison-connect-all.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: compShot, fullPage: true });
  shots.push(compShot);
  steps.push(`comparison-survey-${REGISTERED.length}-countries`);

  // Dense switch: Real GDP growth -> zero bridges, mode kept, note kept.
  await selectIndicator(page, "Real GDP growth");
  await page.waitForFunction(() => {
    const els = [...document.querySelectorAll(".js-plotly-plot")].filter((el) => el.getClientRects().length > 0);
    return els.some((el) => el.layout && el.layout.title && /Real GDP growth/.test(el.layout.title.text || ""));
  }, { timeout: STEP_TIMEOUT });
  compCharts = await extractCharts(page);
  const denseAnalytical = compCharts[0].traces.filter(isAnalytical);
  if (denseAnalytical.length !== REGISTERED.length) throw new Error("dense comparison lost countries");
  if (compCharts[0].traces.filter(isBridge).length !== 0) throw new Error("dense GDP comparison grew bridges");
  if (!(await noteVisible(page))) throw new Error("note missing after dense switch");
  if ((await displayModeValue(page)) !== "Connect All Observations") throw new Error("mode lost on indicator change");
  await assertCoverageCaption(page, "u041-comparison/gdp(dense)", observations, { survey: false, noData: false });
  const gdpShot = path.join(EVID_DIR, `${name}-comparison-gdp-connect-all.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: gdpShot, fullPage: true });
  shots.push(gdpShot);
  steps.push("comparison-dense-gdp-zero-bridges");

  // Data identity across modes on the dense multi-country chart.
  const denseBaseline = denseAnalytical.map((t) => ({ name: t.name, x: t.x, y: t.y }));
  await setDisplayMode(page, "Continuous Segments", observations, "comparison-dense");
  compCharts = await extractCharts(page);
  const csDense = compCharts[0].traces.filter(isAnalytical);
  if (!sameJson(csDense.map((t) => ({ name: t.name, x: t.x, y: t.y })), denseBaseline))
    throw new Error("Comparison dense data changed between display modes");
  if (compCharts[0].traces.filter(isBridge).length !== 0) throw new Error("bridges in Continuous Segments");
  if (await noteVisible(page)) throw new Error("note visible in Continuous Segments");
  await setDisplayMode(page, "Connect All Observations", observations, "comparison-dense-return");
  steps.push("comparison-dense-mode-identity");

  // Provenance + briefing revisited; briefing inspected only (no generation).
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations, { checkSummary: true });
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  if ((await displayModeValue(page)) !== "Connect All Observations") throw new Error("mode lost across provenance/briefing");
  steps.push("provenance+briefing-revisited");

  // Mobile 390x844: drive the selector through the collapsed sidebar; the
  // note must reach the MAIN area (the sidebar caption alone would not).
  await clickTab(page, COUNTRY_TAB, `${name}-country-pre-mobile`, shots, observations, { checkSummary: true });
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  // Streamlit 1.68: the collapsed-sidebar control is stExpandSidebarButton
  // (aria "Expand sidebar"); the close button lives in stSidebarHeader.
  const openBtn = page.locator('[data-testid="stExpandSidebarButton"]').first();
  await openBtn.waitFor({ timeout: STEP_TIMEOUT });
  await openBtn.click();
  await page.waitForTimeout(1200);
  if ((await displayModeValue(page)) !== "Connect All Observations") throw new Error("mode not readable in mobile sidebar");
  const closeSidebar = async () => {
    const closeBtn = page.locator('[data-testid="stSidebarHeader"] button').first();
    if (await closeBtn.isVisible().catch(() => false)) await closeBtn.click();
    else await page.keyboard.press("Escape");
    await page.waitForTimeout(1200);
  };
  await setDisplayMode(page, "Continuous Segments", observations, "mobile");
  await closeSidebar();
  if (await noteVisible(page)) throw new Error("note visible on mobile in Continuous Segments");
  await openBtn.click();
  await page.waitForTimeout(1200);
  await setDisplayMode(page, "Connect All Observations", observations, "mobile-connect-all");
  await closeSidebar();
  // A visible caption OUTSIDE the sidebar carries the exact note.
  const mainNote = await page.evaluate(() => {
    const sidebar = document.querySelector('[data-testid="stSidebar"]');
    return [...document.querySelectorAll('[data-testid="stCaptionContainer"]')]
      .filter((el) => el.getClientRects().length > 0 && (!sidebar || !sidebar.contains(el)))
      .some((el) => el.textContent.includes("Dashed lines connect available observations"));
  });
  if (!mainNote) throw new Error("connect-all note not visible in the mobile MAIN area");
  const mobCharts = await extractCharts(page);
  await assertChartMatchesApi(mobCharts[0], "account_ownership_pct", "CHN", "mobile/CHN", observations, "connect_all");
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth,
  }));
  if (overflow.scrollWidth > overflow.innerWidth)
    throw new Error(`mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobileExc = await page.locator('[data-testid="stException"]').count();
  if (mobileExc > 0) throw new Error("stException on mobile");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ mobileViewport: MOBILE, ...overflow, noteVisibleInMain: mainNote, stExceptionWidgets: mobileExc });
  steps.push("mobile-sidebar-mode-switch");
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);

  // Restore the default mode; the analytical behavior is the verified U04 one.
  await setDisplayMode(page, "Continuous Segments", observations, "restore-default");
  countryCharts = await extractCharts(page);
  const restored = await assertChartMatchesApi(
    countryCharts[0], "account_ownership_pct", "CHN", "country/CHN/restored", observations, "continuous_segments");
  if (restored.bridges.length !== 0) throw new Error("bridges remain after restoring the default mode");
  if (await noteVisible(page)) throw new Error("note remains after restoring the default mode");
  steps.push("restored-default-continuous-segments");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u041-display-modes",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U05: comparison controls and charts (presets, views, heatmaps) ---------

// Registration order (the API /countries order, alphabetical) - the preset
// and default-selection order. Pinned from the paginated API, not assumed.
// U16.2: a dataset pin (default = the frozen-local registration order).
const REGISTERED = PINS.registered;

// Entity-fixed panel colors (views/theme.py COUNTRY_COLORS: the S01 panel
// order USA,CHN,JPN,DEU,GBR,IND,BRA,KOR,ZAF,MEX zipped with the validated
// hues). Color follows the entity, never its rank - a bar keeps its hue
// across selection changes.
const COUNTRY_COLORS = {
  USA: "#9d2244", CHN: "#0e95a6", JPN: "#a5760d", DEU: "#7a4a9e",
  GBR: "#c05a2e", IND: "#3a66c4", BRA: "#a0447c", KOR: "#4c8a4f",
  ZAF: "#b8912a", MEX: "#17a6b3",
};

// The sequential heatmap scale (views/theme.py HEATMAP_COLORSCALE): chrome
// tokens, light -> dark; the lowest stop is visibly tinted against the white
// plot surface so a real 0.0 never reads as a blank cell. U16.3 DESIGN refresh:
// SELECTED -> BORDER -> ACCENT -> ACCENT_HOVER (the refresh made INK_SECONDARY
// darker than ACCENT, so the dark end runs ACCENT -> ACCENT_HOVER to stay
// strictly light-to-dark in one blue family). The pin tracks the verified new
// tokens exactly - the strict full-ramp equality assertion is unchanged.
const HEATMAP_COLORSCALE = [
  [0.0, "#E7EEF7"], [1 / 3, "#D8DEE7"], [2 / 3, "#1956A3"], [1.0, "#134A8C"],
];

// Contract 2 exact texts (views/labels.py) - asserted verbatim via normText.
const LATEST_AVAILABLE_NOTE =
  "Latest-available mode: each bar is that country's own latest observed " +
  "period - the dates differ across countries and are shown on every bar. " +
  "This is not a common-period comparison.";
const HEATMAP_ENCODING_NOTE =
  "Rows are countries, columns are every served period. Colored cells are " +
  "observed values (hover for value and provenance); blank cells are " +
  "missing - never zero.";
const commonPeriodCaption = (period) =>
  `Common period: ${period} - the latest period observed for every selected country. No dates are mixed.`;

// Contract 4 pinned widgets: the view radio labels (insertion order = UI
// order), their chart keys, and the preset buttons (label -> stable key).
// "US–China" uses an EN DASH (U+2013), not a hyphen.
const VIEW_LABELS = ["Line", "Common-period bar", "Country-by-time heatmap"];
const VIEW_KEYS = {
  Line: "comparison-view-chart",
  "Common-period bar": "comparison-bar-chart",
  "Country-by-time heatmap": "comparison-heatmap-chart",
};
const PRESETS = [
  { label: "Default (3 covered)", key: "comparison-preset-default" },
  { label: "US–China", key: "comparison-preset-us-chn" },
  { label: "All covered", key: "comparison-preset-all-covered" },
];
const OVERVIEW_HEATMAP_IDS = ["gdp_real_growth", "cpi_inflation", "unemployment_rate", "policy_rate"];

// Python repr(float) keeps a ".0" for integral values; JS String() drops it.
// The builders' hover uses Python repr, so mirror it here. Served values are
// ordinary decimals (no exponent notation), where the two agree otherwise.
const pyFloatRepr = (v) => {
  const s = String(v);
  return /^-?\d+$/.test(s) ? s + ".0" : s;
};

// The comparison multiselect's selection, read from its react-aria tags.
// Each tag's aria-label is the formatted value "ISO3 — Name" (em dash), so
// the ISO3 is the first token. Scoped to the stable widget key class.
async function comparisonSelection(page) {
  const root = page.locator(".st-key-comparison-countries").first();
  await root.waitFor({ timeout: STEP_TIMEOUT });
  return root.locator("[data-tag]").evaluateAll((els) =>
    els.map((el) => {
      const label = el.getAttribute("aria-label") || el.textContent || "";
      const m = label.trim().match(/^([A-Z]{3})\b/);
      return m ? m[1] : label.trim();
    })
  );
}

// Content-based wait: the selection tags equal the expected ISO3 SET
// (membership is what a preset pins; the click order is recorded, not
// asserted, so a manual add cannot false-fail on ordering).
async function waitSelection(page, expected, scope) {
  await page.waitForFunction((exp) => {
    const root = document.querySelector(".st-key-comparison-countries");
    if (!root) return false;
    const got = [...root.querySelectorAll("[data-tag]")].map((el) => {
      const label = el.getAttribute("aria-label") || el.textContent || "";
      const m = label.trim().match(/^([A-Z]{3})\b/);
      return m ? m[1] : label.trim();
    });
    const s = (a) => JSON.stringify([...a].sort());
    return got.length === exp.length && s(got) === s(exp);
  }, expected, { timeout: STEP_TIMEOUT });
  const got = await comparisonSelection(page);
  log(`selection ${scope}: ${got.join(",")}`);
  return got;
}

// Wait until the keyed LINE chart carries exactly n analytical traces
// (content-based; never a fixed sleep alone). Bridges are excluded.
async function waitComparisonLine(page, n, scope) {
  await page.waitForFunction((count) => {
    const el = document.querySelector(".st-key-comparison-view-chart .js-plotly-plot");
    if (!el || el.getClientRects().length === 0) return false;
    const analytical = (el.data || []).filter((t) => t.mode === "lines" && t.hoverinfo !== "skip");
    return analytical.length === count;
  }, n, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1200); // let Plotly finish redrawing
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException waiting for comparison line chart (${scope})`);
}

// Press a preset button (exact label asserted), wait for the selection, and
// (in the Line view) for the chart to re-render with the new country count.
async function pressPreset(page, label, expected, observations, scope, { lineChart = true } = {}) {
  const preset = PRESETS.find((p) => p.label === label);
  if (!preset) throw new Error(`unknown preset label "${label}"`);
  const btn = page.locator(`.st-key-${preset.key} button`).first();
  await btn.waitFor({ timeout: STEP_TIMEOUT });
  const text = (await btn.innerText()).trim();
  if (text !== label) throw new Error(`preset button label "${text}" != "${label}"`);
  await btn.click();
  const got = await waitSelection(page, expected, `${scope}/${label}`);
  if (lineChart) await waitComparisonLine(page, expected.length, `${scope}/${label}`);
  else await page.waitForTimeout(1500);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after preset "${label}" (${scope})`);
  observations.push({ preset: scope, label, selection: got, stExceptionWidgets: exc });
  return got;
}

async function comparisonViewValue(page) {
  return page.locator('.st-key-comparison-view [data-testid="stRadioOption"]').evaluateAll((els) => {
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit ? (hit.textContent || "").trim() : null;
  });
}

// Drive the "Chart view" radio. The exact option set/order is asserted, the
// selection must land, and readiness is CONTENT-based: the target view's
// keyed chart renders with data (or, for a recovery state, the named alert).
async function setComparisonView(page, label, observations, scope, { expect = "chart", alertText = null } = {}) {
  const group = page.locator(".st-key-comparison-view").first();
  await group.waitFor({ timeout: STEP_TIMEOUT });
  const opts = group.locator('[data-testid="stRadioOption"]');
  const texts = await opts.evaluateAll((els) => els.map((el) => (el.textContent || "").trim()));
  if (!sameJson(texts, VIEW_LABELS))
    throw new Error(`chart-view options ${JSON.stringify(texts)} != ${JSON.stringify(VIEW_LABELS)}`);
  await opts.nth(VIEW_LABELS.indexOf(label)).click();
  await page.waitForFunction((lbl) => {
    const els = [...document.querySelectorAll('.st-key-comparison-view [data-testid="stRadioOption"]')];
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit && (hit.textContent || "").trim() === lbl;
  }, label, { timeout: STEP_TIMEOUT });
  const key = VIEW_KEYS[label];
  if (expect === "chart") {
    await page.waitForFunction((k) => {
      const el = document.querySelector(`.st-key-${k} .js-plotly-plot`);
      return el && el.getClientRects().length > 0 && (el.data || []).length > 0;
    }, key, { timeout: STEP_TIMEOUT });
  } else if (expect === "alert") {
    await page.waitForFunction((t) =>
      [...document.querySelectorAll('[data-testid="stAlert"]')].some(
        (el) => el.getClientRects().length > 0 && (el.textContent || "").includes(t)),
      alertText, { timeout: STEP_TIMEOUT });
  }
  await page.waitForTimeout(1200); // let Plotly finish redrawing
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after view switch to "${label}" (${scope})`);
  observations.push({ comparisonViewSwitch: scope, label, expect, stExceptionWidgets: exc });
  log(`comparison view -> ${label} (${scope})`);
}

// One keyed comparison/overview chart with FULL bar/heatmap detail (z, text,
// customdata, marker colors, colorscale, colorbar, hovertext) so data identity
// with the API is checked, not just trace counts.
async function extractComparisonChart(page, key) {
  const loc = page.locator(`.st-key-${key} .js-plotly-plot`).first();
  await loc.waitFor({ timeout: STEP_TIMEOUT });
  return loc.evaluate((el) => ({
    title: (el.layout && el.layout.title && el.layout.title.text) || "",
    yaxisTitle: (el.layout && el.layout.yaxis && el.layout.yaxis.title && el.layout.yaxis.title.text) || "",
    shapes: (el.layout && el.layout.shapes) || [],
    annotations: (el.layout && el.layout.annotations) || [],
    traces: (el.data || []).map((t) => ({
      type: t.type,
      name: t.name,
      mode: t.mode,
      connectgaps: t.connectgaps,
      showlegend: t.showlegend,
      hoverinfo: t.hoverinfo || null,
      dash: (t.line && t.line.dash) || null,
      x: Array.from(t.x || []),
      y: Array.from(t.y || []),
      z: t.z ? Array.from(t.z, (row) => Array.from(row)) : null,
      text: t.text ? Array.from(t.text) : null,
      textposition: t.textposition || null,
      base: t.base === undefined ? null : t.base,
      customdata: t.customdata ? Array.from(t.customdata, (r) => Array.from(r)) : null,
      markerColor: t.marker && t.marker.color
        ? (Array.isArray(t.marker.color) ? Array.from(t.marker.color) : t.marker.color)
        : null,
      colorscale: t.colorscale ? Array.from(t.colorscale, (s) => Array.from(s)) : null,
      colorbarTitle: (t.colorbar && t.colorbar.title && t.colorbar.title.text) || null,
      zmin: t.zmin === undefined ? null : t.zmin,
      zmax: t.zmax === undefined ? null : t.zmax,
      xgap: t.xgap,
      ygap: t.ygap,
      hoverongaps: t.hoverongaps,
      hovertext: t.hovertext ? Array.from(t.hovertext, (r) => Array.from(r)) : null,
      hovertemplate: t.hovertemplate || null,
    })),
  }));
}

// Add one country through the comparison multiselect (react-aria ComboBox):
// open the input, pick the option, wait for the tag to land.
async function addCountry(page, iso3) {
  const root = page.locator(".st-key-comparison-countries").first();
  await root.locator("input").first().click({ timeout: 10_000 });
  const options = page.locator('[role="option"]');
  await options.first().waitFor({ timeout: 10_000 });
  await options.filter({ hasText: iso3 }).first().click();
  await page.waitForFunction((iso) => {
    const r = document.querySelector(".st-key-comparison-countries");
    return r && [...r.querySelectorAll("[data-tag]")].some((el) =>
      (el.getAttribute("aria-label") || el.textContent || "").trim().startsWith(iso));
  }, iso3, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1500);
  log(`comparison country added: ${iso3}`);
}

// Deselect everything via the multiselect's "Clear all" control.
async function clearSelection(page) {
  const root = page.locator(".st-key-comparison-countries").first();
  await root.locator('[aria-label="Clear all"]').first().click({ timeout: 10_000 });
  await page.waitForFunction(() => {
    const r = document.querySelector(".st-key-comparison-countries");
    return r && r.querySelectorAll("[data-tag]").length === 0;
  }, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1500);
  log("comparison selection cleared");
}

// Read one country column from the comparison matrix's glide-data-grid
// accessibility DOM (role=grid / columnheader / gridcell). The accessibility
// tree renders the loaded row window (virtualized), so this returns the
// rendered cells plus aria-rowcount; the heatmap z identity carries the FULL
// grid proof. Cells are matched by header index (thead/tbody share columns).
async function readMatrixColumn(page, iso3) {
  const grids = page.locator('[data-testid="stDataFrame"] [role="grid"]');
  const n = await grids.count();
  for (let i = 0; i < n; i++) {
    const data = await grids.nth(i).evaluate((el, target) => {
      const headers = [...el.querySelectorAll('[role="columnheader"]')].map((h) => (h.textContent || "").trim());
      const col = headers.indexOf(target);
      if (col < 0) return null;
      const body = el.querySelector('tbody[role="rowgroup"]') || el;
      const cells = [...body.querySelectorAll('tr[role="row"]')].map((tr) => {
        const tds = [...tr.querySelectorAll('td[role="gridcell"]')];
        const td = tds[col];
        return { rowIndex: Number(tr.getAttribute("aria-rowindex")), text: td ? (td.textContent || "").trim() : null };
      }).filter((c) => c.text !== null);
      return { headers, col, cells, ariaRowCount: Number(el.getAttribute("aria-rowcount")) };
    }, iso3);
    if (data) return data;
  }
  throw new Error(`matrix column "${iso3}" not found in any dataframe accessibility grid`);
}

// Independently computed latest-common-period bar expectation from the API
// (full pagination per country). The common period is the latest period
// observed for EVERY selected country; entries exclude uncovered countries.
async function commonPeriodExpectation(indicatorId, selected) {
  const perCountry = {};
  for (const c of selected) perCountry[c] = await apiObs(indicatorId, c);
  const sets = selected.map((c) => new Set(perCountry[c].filter((r) => r.value !== null).map((r) => r.period)));
  const common = sets.length ? [...sets[0]].filter((p) => sets.every((s) => s.has(p))).sort() : [];
  const period = common.length ? common[common.length - 1] : null;
  const entries = period
    ? selected.map((c) => {
        const r = perCountry[c].find((x) => x.period === period && x.value !== null);
        return r && { country: c, period, value: r.value, unit: r.unit, vintage: r.vintage, evidence_label: r.evidence_label, quality_grade: r.quality_grade };
      }).filter(Boolean)
    : [];
  return { perCountry, common, period, entries };
}

// Independently computed latest-available bar expectation: each country's
// OWN latest observed period (period desc, vintage tie-break); countries with
// no observed value are excluded (no bar drawn - never zero).
async function latestAvailableExpectation(indicatorId, selected) {
  const entries = [];
  for (const c of selected) {
    const o = (await apiObs(indicatorId, c)).filter((r) => r.value !== null);
    if (!o.length) continue;
    const l = o.reduce((a, b) => (b.period > a.period || (b.period === a.period && b.vintage > a.vintage)) ? b : a);
    entries.push({ country: c, period: l.period, value: l.value, unit: l.unit, vintage: l.vintage, evidence_label: l.evidence_label, quality_grade: l.quality_grade });
  }
  return entries;
}

// Independently computed heatmap expectation: the union served grid, raw
// observed values, null for every missing cell (source gap OR no record).
async function heatmapExpectation(indicatorId, selected) {
  const perCountry = {};
  for (const c of selected) perCountry[c] = await apiObs(indicatorId, c);
  const periods = [...new Set(selected.flatMap((c) => perCountry[c].map((r) => r.period)))].sort();
  const z = selected.map((c) => periods.map((p) => {
    const r = perCountry[c].find((x) => x.period === p);
    return r ? r.value : null;
  }));
  return { perCountry, periods, countries: selected, z };
}

function assertBarChart(chart, entries, scope, observations, showPeriods) {
  if (chart.traces.length !== 1) throw new Error(`${scope}: bar chart must be a single trace, saw ${chart.traces.length}`);
  const t = chart.traces[0];
  if (t.type !== "bar") throw new Error(`${scope}: trace type "${t.type}" != bar`);
  const xs = entries.map((e) => e.country);
  if (!sameJson(t.x, xs)) throw new Error(`${scope}: bar x ${JSON.stringify(t.x)} != entry order ${JSON.stringify(xs)}`);
  if (!sameJson(t.y, entries.map((e) => e.value))) throw new Error(`${scope}: bar y != raw API values`);
  if (!sameJson(t.markerColor, xs.map((c) => COUNTRY_COLORS[c]))) throw new Error(`${scope}: bar colors != entity palette`);
  const cd = entries.map((e) => [e.period, e.vintage, e.evidence_label, e.quality_grade]);
  if (!sameJson(t.customdata, cd)) throw new Error(`${scope}: bar customdata != provenance`);
  if (showPeriods) {
    if (!sameJson(t.text, entries.map((e) => e.period))) throw new Error(`${scope}: latest-available bar text != each country's own period`);
    if (t.textposition !== "outside") throw new Error(`${scope}: bar textposition != outside`);
  } else if (t.text != null) {
    throw new Error(`${scope}: common-period bar must carry no per-bar text`);
  }
  if (t.base != null) throw new Error(`${scope}: bar base shifted (negatives must draw below zero)`);
  if ((chart.shapes || []).length || (chart.annotations || []).length) throw new Error(`${scope}: bar chart carries episode bands`);
  observations.push({ scope, bars: entries.length, period: entries[0] && entries[0].period, showPeriods });
}

function assertHeatmapIdentity(chart, exp, unitTitle, scope, observations) {
  if (chart.traces.length !== 1) throw new Error(`${scope}: heatmap must be a single trace, saw ${chart.traces.length}`);
  const t = chart.traces[0];
  if (t.type !== "heatmap") throw new Error(`${scope}: trace type "${t.type}" != heatmap`);
  if (!sameJson(t.x, exp.periods)) throw new Error(`${scope}: heatmap x != union served grid`);
  if (!sameJson(t.y, exp.countries)) throw new Error(`${scope}: heatmap y != selected countries`);
  if (!sameJson(t.z, exp.z)) throw new Error(`${scope}: heatmap z != API identity (missing must be null, never zero)`);
  if (!sameJson(t.colorscale, HEATMAP_COLORSCALE)) throw new Error(`${scope}: heatmap colorscale != theme.HEATMAP_COLORSCALE`);
  if (t.colorbarTitle !== unitTitle) throw new Error(`${scope}: colorbar title "${t.colorbarTitle}" != "${unitTitle}"`);
  if (t.xgap !== 1 || t.ygap !== 1) throw new Error(`${scope}: heatmap gaps != 1`);
  if (t.hoverongaps !== true) throw new Error(`${scope}: hoverongaps != true`);
  if (t.zmin != null || t.zmax != null) throw new Error(`${scope}: heatmap overrides zmin/zmax`);
  if ((chart.shapes || []).length || (chart.annotations || []).length) throw new Error(`${scope}: heatmap carries episode bands`);
  for (let j = 0; j < exp.countries.length; j++) {
    for (let i = 0; i < exp.periods.length; i++) {
      const hv = t.hovertext[j][i];
      const v = exp.z[j][i];
      if (v === null) {
        if (hv.includes("value:")) throw new Error(`${scope}: missing cell hover fabricates a value (${exp.countries[j]}/${exp.periods[i]})`);
        if (!hv.includes("missing (")) throw new Error(`${scope}: missing cell hover not named missing`);
      } else if (!hv.includes(`value: ${pyFloatRepr(v)}`)) {
        throw new Error(`${scope}: observed cell hover missing value ${v} (${exp.countries[j]}/${exp.periods[i]})`);
      }
    }
  }
  observations.push({ scope, countries: exp.countries.length, periods: exp.periods.length, observed: exp.z.flat().filter((v) => v !== null).length });
}

async function fullShot(page, name, shots) {
  const file = path.join(EVID_DIR, `${name}.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: file, fullPage: true });
  shots.push(file);
}

// Scroll-into-view chart-level capture (viewport-only lesson: a full-page
// shot can miss a chart's rendered pixels; capture the element itself).
async function chartShot(page, key, name, shots) {
  const loc = page.locator(`.st-key-${key} .js-plotly-plot`).first();
  await loc.scrollIntoViewIfNeeded().catch(() => {});
  await page.waitForTimeout(600);
  const file = path.join(EVID_DIR, `${name}.png`);
  try {
    if (!NO_CAPTURE) await loc.screenshot({ path: file });
  } catch {
    if (!NO_CAPTURE) await page.screenshot({ path: file, fullPage: false });
  }
  shots.push(file);
}

async function captionVisible(page, text) {
  const caps = await visibleCaptions(page);
  return caps.some((t) => normText(t) === text);
}

// Open an expander only if its content is not already visible (the open
// state can survive a rerun, so an unconditional summary click could CLOSE
// it). Opening is a client-side toggle - the keyed plots are pre-rendered.
async function ensureExpanderOpen(page, expander, probeKey) {
  const probe = page.locator(`.st-key-${probeKey} .js-plotly-plot`).first();
  // Collapsed-expander content still reports client rects in this Streamlit
  // build, so getClientRects cannot detect the open state; use Playwright's
  // visibility - the same predicate extractComparisonChart waits on.
  const visible = await probe.isVisible().catch(() => false);
  if (!visible) {
    await expander.locator("summary").click();
    await probe.waitFor({ state: "visible", timeout: STEP_TIMEOUT });
  }
  await page.waitForTimeout(1500);
}

// U05 changed-flow session on real data: default <=3 covered + presets, the
// three views with API data identity, latest-available disclosure, the
// no-common-period / missing-country recovery, empty-selection recovery, the
// Overview heatmap expander, and a mobile section. Briefing inspected only.
async function runU05Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();

  log(`session ${name} (u05-comparison): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: the Comparison default is at most three covered economies. On
  // account ownership the covered order is BRA,CHN,DEU,... so the default is
  // BRA/CHN/DEU with three analytical traces; the default rule is documented.
  await clickTab(page, COMPARISON_TAB, `${name}-comparison-default`, shots, observations, { checkSummary: true });
  const defaultSel = await waitSelection(page, PINS.u05.defaultSelection, "default");
  if (defaultSel.length > 3) throw new Error(`default selection ${defaultSel.length} > 3`);
  await waitComparisonLine(page, PINS.u05.defaultSelection.length, "default");
  let lineChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  let analytical = lineChart.traces.filter((t) => t.mode === "lines" && t.hoverinfo !== "skip");
  if (!sameJson(analytical.map((t) => t.name).sort(), [...PINS.u05.defaultSelection].sort()))
    throw new Error(`default line traces ${JSON.stringify(analytical.map((t) => t.name))} != ${JSON.stringify(PINS.u05.defaultSelection)}`);
  for (const at of analytical) {
    const rows = await apiObs("account_ownership_pct", at.name);
    if (!sameJson(at.x, rows.map((r) => r.period)) || !sameJson(at.y, rows.map((r) => r.value)))
      throw new Error(`default ${at.name}: line data != served grid`);
  }
  // The default-rule caption + the three preset buttons (exact labels).
  const caps = await visibleCaptions(page);
  const ruleCap = caps.find((t) => t.includes("first three covered") && t.includes("at most three"));
  if (!ruleCap) throw new Error("default-rule caption (first three covered / at most three) missing");
  if (!ruleCap.includes("registration order")) throw new Error("default-rule caption does not name registration order");
  for (const p of PRESETS) {
    const btn = page.locator(`.st-key-${p.key} button`).first();
    await btn.waitFor({ timeout: STEP_TIMEOUT });
    if ((await btn.innerText()).trim() !== p.label) throw new Error(`preset button label != "${p.label}"`);
  }
  observations.push({ defaultSelection: defaultSel, defaultRuleCaption: normText(ruleCap), presets: PRESETS.map((p) => p.label) });
  await assertCoverageCaption(page, "u05-comparison/account(default3)", observations, { survey: true, noData: false });
  await fullShot(page, `${name}-step1-default`, shots);
  steps.push(`default-${PINS.u05.defaultSelection.length}-covered+presets+rule`);

  // Step 2: presets drive the selection (membership pinned; order recorded).
  await pressPreset(page, PRESETS[1].label, ["USA", "CHN"], observations, "preset-us-chn");
  await pressPreset(page, PRESETS[2].label, REGISTERED, observations, "preset-all-covered");
  await pressPreset(page, PRESETS[0].label, PINS.u05.defaultSelection, observations, "preset-default");
  steps.push("presets-us-chn-all-default");

  // Step 3: view switches on account ownership with ALL covered. The bar's
  // x/y/customdata/colors match the API at the independently computed latest
  // common period; the heatmap's z matches cell-by-cell; the selection is
  // unchanged across switches; the Line view still honors the U04.1 mode.
  await pressPreset(page, PRESETS[2].label, REGISTERED, observations, "views-all-covered");
  const selBefore = await comparisonSelection(page);
  const accCommon = await commonPeriodExpectation("account_ownership_pct", REGISTERED);
  if (accCommon.period !== PINS.u05.accountCommonPeriod)
    throw new Error(`account common period ${accCommon.period} != pinned ${PINS.u05.accountCommonPeriod} (MEX serves 2022, not 2021)`);

  await setComparisonView(page, "Common-period bar", observations, "account-bar");
  let barChart = await extractComparisonChart(page, VIEW_KEYS["Common-period bar"]);
  assertBarChart(barChart, accCommon.entries, "account/bar/common", observations, false);
  if (!(await captionVisible(page, commonPeriodCaption(accCommon.period))))
    throw new Error("common-period caption missing on the bar view");
  if (!normText(barChart.title).includes(`common period ${PINS.u05.accountCommonPeriod}`))
    throw new Error(`bar title does not name the common period: "${barChart.title}"`);
  if (!sameJson(await comparisonSelection(page), selBefore)) throw new Error("selection changed on Line->bar switch");
  await chartShot(page, VIEW_KEYS["Common-period bar"], `${name}-step3-bar`, shots);

  await setComparisonView(page, "Country-by-time heatmap", observations, "account-heatmap");
  const accHeat = await heatmapExpectation("account_ownership_pct", REGISTERED);
  let heatChart = await extractComparisonChart(page, VIEW_KEYS["Country-by-time heatmap"]);
  assertHeatmapIdentity(heatChart, accHeat, "% of adults", "account/heatmap", observations);
  if (!(await captionVisible(page, HEATMAP_ENCODING_NOTE))) throw new Error("heatmap encoding note missing");
  if (!sameJson(await comparisonSelection(page), selBefore)) throw new Error("selection changed on bar->heatmap switch");
  await chartShot(page, VIEW_KEYS["Country-by-time heatmap"], `${name}-step3-heatmap`, shots);

  await setComparisonView(page, "Line", observations, "account-line-return");
  if (!sameJson(await comparisonSelection(page), selBefore)) throw new Error("selection changed on heatmap->Line switch");
  await waitComparisonLine(page, REGISTERED.length, "line-return");
  if ((await displayModeValue(page)) !== "Continuous Segments") throw new Error("display mode not honored after view switches");
  lineChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (lineChart.traces.filter((t) => t.mode === "lines" && t.hoverinfo === "skip").length !== 0)
    throw new Error("bridges present in the default Continuous Segments mode");
  // The Line view still honors connect_all: 40 survey bridges, MEX's own waves.
  await setDisplayMode(page, "Connect All Observations", observations, "u05-line-connect-all");
  lineChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  const u05Bridges = lineChart.traces.filter((t) => t.mode === "lines" && t.hoverinfo === "skip");
  if (u05Bridges.length !== PINS.survey.totalBridges) throw new Error(`u05 line connect_all bridges ${u05Bridges.length} != ${PINS.survey.totalBridges}`);
  const u05Mex = u05Bridges.filter((b) => b.name === "MEX").map((b) => b.x).sort((a, b) => (a[0] < b[0] ? -1 : 1));
  if (!sameJson(u05Mex, PINS.survey.mexEndpoints))
    throw new Error(`u05 MEX endpoints ${JSON.stringify(u05Mex)} != pinned waves`);
  await setDisplayMode(page, "Continuous Segments", observations, "u05-line-restore");
  await fullShot(page, `${name}-step3-views`, shots);
  steps.push("view-switches-bar-heatmap-line-api-identity");

  // Step 4: latest-available disclosure on cpi (USA's latest 2024 differs
  // from the others' 2025 - the real unequal-final-dates case). The selection
  // persists across the indicator change; every bar prints its OWN period.
  await selectIndicator(page, "Consumer price inflation");
  await waitComparisonLine(page, REGISTERED.length, "cpi-line");
  if (!sameJson((await comparisonSelection(page)).sort(), [...REGISTERED].sort()))
    throw new Error("selection did not persist across the indicator change");
  await setComparisonView(page, "Common-period bar", observations, "cpi-bar-common");
  const cpiCommon = await commonPeriodExpectation("cpi_inflation", REGISTERED);
  if (cpiCommon.period !== PINS.u05.cpiCommonPeriod) throw new Error(`cpi common period ${cpiCommon.period} != ${PINS.u05.cpiCommonPeriod}`);
  barChart = await extractComparisonChart(page, VIEW_KEYS["Common-period bar"]);
  assertBarChart(barChart, cpiCommon.entries, "cpi/bar/common", observations, false);

  const latestCb = page
    .locator('.st-key-comparison-latest-available-cpi_inflation [data-testid="stCheckbox"]')
    .first();
  await latestCb.waitFor({ timeout: STEP_TIMEOUT });
  await latestCb.click();
  await page.waitForFunction(() => {
    const el = document.querySelector(".st-key-comparison-bar-chart .js-plotly-plot");
    return el && (el.data || []).some((t) => t.type === "bar" && t.text && t.text.length > 0);
  }, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1200);
  const cpiLatest = await latestAvailableExpectation("cpi_inflation", REGISTERED);
  barChart = await extractComparisonChart(page, VIEW_KEYS["Common-period bar"]);
  assertBarChart(barChart, cpiLatest, "cpi/bar/latest", observations, true);
  const usaBar = cpiLatest.find((e) => e.country === "USA");
  if (usaBar.period !== PINS.u05.usaCpiLatest) throw new Error(`USA cpi latest ${usaBar.period} != ${PINS.u05.usaCpiLatest}`);
  if (cpiLatest.filter((e) => e.country !== "USA").some((e) => e.period !== PINS.u05.otherCpiLatest))
    throw new Error(`non-USA cpi latest periods != ${PINS.u05.otherCpiLatest} (dates must differ)`);
  if (!(await captionVisible(page, LATEST_AVAILABLE_NOTE))) throw new Error("latest-available disclosure note missing");
  if (!normText(barChart.title).includes("latest available per country")) throw new Error("latest-available bar title missing");
  await chartShot(page, VIEW_KEYS["Common-period bar"], `${name}-step4-latest-available`, shots);

  await latestCb.click(); // OFF returns the common period
  await page.waitForFunction(() => {
    const el = document.querySelector(".st-key-comparison-bar-chart .js-plotly-plot");
    return el && (el.data || []).some((t) => t.type === "bar" && (t.text == null || t.text.length === 0));
  }, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1200);
  barChart = await extractComparisonChart(page, VIEW_KEYS["Common-period bar"]);
  assertBarChart(barChart, cpiCommon.entries, "cpi/bar/common-restored", observations, false);
  if (!(await captionVisible(page, commonPeriodCaption(cpiCommon.period)))) throw new Error("common-period caption not restored after toggle OFF");
  steps.push("latest-available-disclosure-cpi");

  // Step 5: policy_rate (USA-only catalog) + custom-added BRA -> no common
  // period. The Default preset resets the selection to the covered [USA];
  // adding BRA (zero rows) triggers the recovery, the heatmap's blank BRA
  // row, and the matrix's all-"missing" BRA column.
  await selectIndicator(page, "Short-term policy rate");
  await pressPreset(page, PRESETS[0].label, ["USA"], observations, "policy-default", { lineChart: false });
  await setComparisonView(page, "Common-period bar", observations, "policy-bar-usa");
  const polCommon = await commonPeriodExpectation("policy_rate", ["USA"]);
  if (polCommon.period !== PINS.u05.policyLatest) throw new Error(`USA policy latest ${polCommon.period} != ${PINS.u05.policyLatest}`);
  barChart = await extractComparisonChart(page, VIEW_KEYS["Common-period bar"]);
  assertBarChart(barChart, polCommon.entries, "policy/bar/usa", observations, false);

  await addCountry(page, "BRA");
  await page.waitForFunction(() =>
    [...document.querySelectorAll('[data-testid="stAlert"]')].some(
      (el) => el.getClientRects().length > 0 && /no observed value/i.test(el.textContent || "")),
    { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1200);
  const recoveryAlert = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  // USA's last observed period is named; BRA (zero rows) is "no observed
  // value". Country naming may be ISO3 or full name - accept either.
  if (!recoveryAlert.includes(PINS.u05.policyLatest) || !/no observed value/i.test(recoveryAlert))
    throw new Error(`no-common-period recovery does not name USA's last period (${PINS.u05.policyLatest}) and BRA's none: "${recoveryAlert}"`);
  if (!/(USA|United States)/.test(recoveryAlert) || !/(BRA|Brazil)/.test(recoveryAlert))
    throw new Error(`no-common-period recovery does not name both countries: "${recoveryAlert}"`);
  if (await page.locator(`.st-key-${VIEW_KEYS["Common-period bar"]} .js-plotly-plot`).count() !== 0)
    throw new Error("a bar chart rendered despite no common period");
  observations.push({ noCommonPeriodRecovery: normText(recoveryAlert) });
  await fullShot(page, `${name}-step5-no-common-period`, shots);

  await setComparisonView(page, "Country-by-time heatmap", observations, "policy-heatmap");
  const polHeat = await heatmapExpectation("policy_rate", ["USA", "BRA"]);
  heatChart = await extractComparisonChart(page, VIEW_KEYS["Country-by-time heatmap"]);
  assertHeatmapIdentity(heatChart, polHeat, "% per annum", "policy/heatmap", observations);
  const braRow = polHeat.z[polHeat.countries.indexOf("BRA")];
  if (braRow.some((v) => v !== null)) throw new Error("BRA policy heatmap row is not entirely blank");
  const braCol = await readMatrixColumn(page, "BRA");
  if (!braCol.cells.length || braCol.cells.some((c) => !c.text.startsWith("missing")))
    throw new Error(`matrix BRA column not all missing: ${JSON.stringify(braCol.cells.slice(0, 5))}`);
  observations.push({ matrixBraColumn: { renderedCells: braCol.cells.length, ariaRowCount: braCol.ariaRowCount, allMissing: true } });
  await chartShot(page, VIEW_KEYS["Country-by-time heatmap"], `${name}-step5-heatmap-bra-blank`, shots);
  steps.push("policy-no-common-period+bra-blank-row+matrix-missing");

  // Step 6: empty-selection recovery, then a preset restores the selection.
  await clearSelection(page);
  await page.waitForFunction(() =>
    [...document.querySelectorAll('[data-testid="stAlert"]')].some(
      (el) => el.getClientRects().length > 0 && (el.textContent || "").includes("Select at least one country")),
    { timeout: STEP_TIMEOUT });
  const emptyAlert = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!emptyAlert.includes("Default") || !emptyAlert.includes("All covered"))
    throw new Error(`empty-selection recovery does not name the presets: "${emptyAlert}"`);
  for (const key of Object.values(VIEW_KEYS)) {
    if (await page.locator(`.st-key-${key} .js-plotly-plot:visible`).count() !== 0)
      throw new Error(`a comparison chart rendered with an empty selection (${key})`);
  }
  observations.push({ emptySelectionRecovery: normText(emptyAlert) });
  await fullShot(page, `${name}-step6-empty-selection`, shots);
  await pressPreset(page, PRESETS[0].label, ["USA"], observations, "policy-recover", { lineChart: false });
  await setComparisonView(page, "Line", observations, "policy-line-recover");
  await waitComparisonLine(page, 1, "policy-recover-line");
  steps.push("empty-selection-recovery+preset-restore");

  // Step 7: the Overview "Country-by-time heatmaps" expander. USA pre-renders
  // four keyed heatmaps (gdp z identity, 1960 null); BRA three (policy absent,
  // Unavailable card). The heatmaps are in the DOM BEFORE opening (the fetch
  // already happened at page load), so opening is a client-side toggle with no
  // rerun and no extra API request. (The rigorous zero-request proof is the
  // phase-2 AppTest request counter; browser-side fetches are server-side.)
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations);
  await assertOverviewActive(page, "u05-overview-usa", USA_CARDS[0].value, observations);
  const expander = page.locator('[data-testid="stExpander"]').filter({ hasText: "Country-by-time heatmaps" }).first();
  await expander.waitFor({ timeout: STEP_TIMEOUT });
  const preRendered = {};
  for (const id of OVERVIEW_HEATMAP_IDS) {
    preRendered[id] = await page.locator(`.st-key-overview-heatmap-${id} .js-plotly-plot`).count();
  }
  if (OVERVIEW_HEATMAP_IDS.some((id) => preRendered[id] < 1))
    throw new Error(`USA overview heatmaps not pre-rendered in the DOM: ${JSON.stringify(preRendered)}`);
  const hiddenBefore = !(await page.locator(`.st-key-overview-heatmap-gdp_real_growth .js-plotly-plot`).first()
    .isVisible().catch(() => false));
  observations.push({ overviewHeatmapsPreRendered: preRendered, collapsedBeforeOpen: hiddenBefore });
  await ensureExpanderOpen(page, expander, "overview-heatmap-gdp_real_growth");
  const gdpExp = await heatmapExpectation("gdp_real_growth", ["USA"]);
  const gdpChart = await extractComparisonChart(page, "overview-heatmap-gdp_real_growth");
  assertHeatmapIdentity(gdpChart, gdpExp, "% per year", "overview/heatmap/gdp", observations);
  if (gdpExp.periods[0] !== PINS.u05.gdpFirstPeriod) throw new Error(`USA gdp first served period ${gdpExp.periods[0]} != ${PINS.u05.gdpFirstPeriod}`);
  if (gdpExp.z[0][0] !== null) throw new Error(`USA gdp ${PINS.u05.gdpFirstPeriod} cell is not null (the pinned missing first period)`);
  if (!(await captionVisible(page, HEATMAP_ENCODING_NOTE))) throw new Error("overview heatmap encoding note missing");
  const expText = await expander.innerText();
  if (expText.includes(SUMMARY_PREAMBLE)) throw new Error("SUMMARY_PREAMBLE leaked into the overview expander (count-of-4 invariant)");
  const expCaps = (await expander.locator('[data-testid="stCaptionContainer"]').allInnerTexts()).join("\n");
  if (!expCaps.includes("Observed") || !expCaps.includes("Grid")) throw new Error("overview heatmaps missing coverage captions");
  await chartShot(page, "overview-heatmap-gdp_real_growth", `${name}-step7-overview-gdp-heatmap`, shots);
  await fullShot(page, `${name}-step7-overview-usa`, shots);

  await selectEconomy(page, "BRA");
  await assertOverviewCards(page, "u05-BRA", BRA_CARDS, observations);
  const braPre = {};
  for (const id of OVERVIEW_HEATMAP_IDS) braPre[id] = await page.locator(`.st-key-overview-heatmap-${id} .js-plotly-plot`).count();
  if (braPre.policy_rate !== 0) throw new Error("BRA policy heatmap rendered despite the Unavailable card");
  if (["gdp_real_growth", "cpi_inflation", "unemployment_rate"].some((id) => braPre[id] < 1))
    throw new Error(`BRA overview heatmaps missing: ${JSON.stringify(braPre)}`);
  const braExpander = page.locator('[data-testid="stExpander"]').filter({ hasText: "Country-by-time heatmaps" }).first();
  await ensureExpanderOpen(page, braExpander, "overview-heatmap-gdp_real_growth");
  observations.push({ braOverviewHeatmaps: braPre, policyAbsent: braPre.policy_rate === 0 });
  await fullShot(page, `${name}-step7-overview-bra`, shots);
  await selectEconomy(page, "USA");
  await assertOverviewActive(page, "u05-overview-usa-restored", USA_CARDS[0].value, observations);
  steps.push("overview-heatmap-expander-usa4-bra3");

  // Step 8: mobile 390x844 - the radio is usable, bar + heatmap render, no
  // horizontal overflow. Chart-level captures reviewed.
  await clickTab(page, COMPARISON_TAB, `${name}-comparison-pre-mobile`, shots, observations, { checkSummary: true });
  await selectIndicator(page, "Account ownership");
  await pressPreset(page, PRESETS[2].label, REGISTERED, observations, "mobile-all-covered");
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  await setComparisonView(page, "Common-period bar", observations, "mobile-bar");
  barChart = await extractComparisonChart(page, VIEW_KEYS["Common-period bar"]);
  assertBarChart(barChart, accCommon.entries, "mobile/bar", observations, false);
  await chartShot(page, VIEW_KEYS["Common-period bar"], `${name}-step8-mobile-bar`, shots);
  await setComparisonView(page, "Country-by-time heatmap", observations, "mobile-heatmap");
  heatChart = await extractComparisonChart(page, VIEW_KEYS["Country-by-time heatmap"]);
  assertHeatmapIdentity(heatChart, accHeat, "% of adults", "mobile/heatmap", observations);
  await chartShot(page, VIEW_KEYS["Country-by-time heatmap"], `${name}-step8-mobile-heatmap`, shots);
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth,
  }));
  if (overflow.scrollWidth > overflow.innerWidth)
    throw new Error(`mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobileExc = await page.locator('[data-testid="stException"]').count();
  if (mobileExc > 0) throw new Error("stException on mobile comparison");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ mobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobileExc });
  await setComparisonView(page, "Line", observations, "mobile-line-restore");
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-radio-bar-heatmap-no-overflow");

  // Briefing inspected only (no paid generation).
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  steps.push("briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u05-comparison",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U06 indexed-comparison helpers -------------------------------------------

const VALUE_MODE_LABELS = ["Raw values", "Indexed (base = 100)"];

async function valueModeValue(page) {
  return page.locator('.st-key-comparison-value-mode [data-testid="stRadioOption"]').evaluateAll((els) => {
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit ? (hit.textContent || "").trim() : null;
  });
}

// Drive the "Value mode" radio (stable key comparison-value-mode). Readiness is
// CONTENT-based: indexed -> the keyed line chart's y-axis title names the Index;
// raw -> the keyed line chart renders WITHOUT an Index title; alert -> the named
// unavailable state. Never a fixed sleep alone.
async function setValueMode(page, label, observations, scope, { expect = "indexed", alertText = null } = {}) {
  const group = page.locator(".st-key-comparison-value-mode").first();
  await group.waitFor({ timeout: STEP_TIMEOUT });
  const opts = group.locator('[data-testid="stRadioOption"]');
  const texts = await opts.evaluateAll((els) => els.map((el) => (el.textContent || "").trim()));
  if (!sameJson(texts, VALUE_MODE_LABELS))
    throw new Error(`value-mode options ${JSON.stringify(texts)} != ${JSON.stringify(VALUE_MODE_LABELS)}`);
  await opts.nth(VALUE_MODE_LABELS.indexOf(label)).click();
  await page.waitForFunction((lbl) => {
    const els = [...document.querySelectorAll('.st-key-comparison-value-mode [data-testid="stRadioOption"]')];
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit && (hit.textContent || "").trim() === lbl;
  }, label, { timeout: STEP_TIMEOUT });
  if (expect === "indexed" || expect === "raw") {
    const wantIndex = expect === "indexed";
    await page.waitForFunction((wi) => {
      const el = document.querySelector(".st-key-comparison-view-chart .js-plotly-plot");
      if (!el || el.getClientRects().length === 0 || !(el.data || []).length) return false;
      const yt = (el.layout && el.layout.yaxis && el.layout.yaxis.title && el.layout.yaxis.title.text) || "";
      return wi ? yt.includes("Index") : !yt.includes("Index");
    }, wantIndex, { timeout: STEP_TIMEOUT });
  } else if (expect === "alert") {
    await page.waitForFunction((t) =>
      [...document.querySelectorAll('[data-testid="stAlert"]')].some(
        (el) => el.getClientRects().length > 0 && (el.textContent || "").includes(t)),
      alertText, { timeout: STEP_TIMEOUT });
  }
  await page.waitForTimeout(1200);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after value mode "${label}" (${scope})`);
  observations.push({ valueModeSwitch: scope, label, expect, stExceptionWidgets: exc });
  log(`value mode -> ${label} (${scope})`);
}

// Drive the base-period selectbox (react-aria ComboBox, label "Base period
// (common, = 100)"). Readiness: the keyed line chart's y-axis title names the
// new base period. Bounded open-retry (a click mid-rerun can be swallowed).
async function selectBase(page, period, observations, scope) {
  const box = page.getByLabel(/^Base period \(common, = 100\)$/, { exact: true }).first();
  await box.waitFor({ timeout: STEP_TIMEOUT });
  const options = page.locator('[role="option"]');
  let opened = false;
  for (let attempt = 0; attempt < 6 && !opened; attempt++) {
    await box.click({ timeout: 10_000 });
    opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
  }
  if (!opened) throw new Error(`base dropdown did not open (${scope})`);
  await options.filter({ hasText: period }).first().click();
  await page.waitForFunction((p) => {
    const el = document.querySelector(".st-key-comparison-view-chart .js-plotly-plot");
    return el && el.layout && el.layout.yaxis && el.layout.yaxis.title &&
      (el.layout.yaxis.title.text || "").includes(p);
  }, period, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1200);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after base switch to ${period} (${scope})`);
  observations.push({ baseSwitch: scope, period, stExceptionWidgets: exc });
  log(`indexed base -> ${period} (${scope})`);
}

// Independently computed indexed expectation from the API (full pagination per
// country). Eligible common bases = periods where EVERY country is observed and
// strictly positive; default base = earliest. I(t) = 100 * X(t) / X(base), the
// base period EXACTLY 100 by definition; missing stays null. Mirrors the Python
// views.indexing arithmetic (IEEE754 double, left-to-right) so equality is exact.
async function indexedExpectation(indicatorId, countries) {
  const perCountry = {};
  for (const c of countries) perCountry[c] = await apiObs(indicatorId, c);
  const valAt = (c, p) => { const r = perCountry[c].find((x) => x.period === p); return r ? r.value : null; };
  const observedSets = countries.map((c) => new Set(perCountry[c].filter((r) => r.value !== null).map((r) => r.period)));
  const common = [...observedSets[0]].filter((p) => observedSets.every((s) => s.has(p))).sort();
  const bases = common.filter((p) => countries.every((c) => { const v = valAt(c, p); return v !== null && v > 0; }));
  const base = bases.length ? bases[0] : null;
  const baseValues = {};
  if (base) for (const c of countries) baseValues[c] = valAt(c, base);
  const traces = countries.map((c) => {
    const rows = perCountry[c];
    return {
      country: c,
      xs: rows.map((r) => r.period),
      raw: rows.map((r) => r.value),
      ys: rows.map((r) => (r.value === null ? null : r.period === base ? 100.0 : (100.0 * r.value) / baseValues[c])),
    };
  });
  return { bases, base, baseValues, traces };
}

const indexedBaseCaption = (base, baseValues) =>
  `Base ${base} (= 100): ` + Object.entries(baseValues).map(([c, v]) => `${c} ${pyFloatRepr(v)}`).join(" · ");

// Count the period+countries comparison matrices (indexed + raw). Dataframes
// carry NO st-key class in this Streamlit version, so a matrix is identified by
// its accessibility grid headers: a leading "Period" column followed by ISO3
// country columns. The indexed matrix renders first, the raw matrix last
// (mirrors the AppTest _matrix_dfs ordering). Cell values are pinned exactly by
// the AppTest fixture; here we only prove how many matrices render.
async function comparisonMatrixCount(page) {
  const grids = page.locator('[data-testid="stDataFrame"] [role="grid"]');
  const n = await grids.count();
  let count = 0;
  for (let i = 0; i < n; i++) {
    const isMatrix = await grids.nth(i).evaluate((el) => {
      const headers = [...el.querySelectorAll('[role="columnheader"]')].map((h) => (h.textContent || "").trim());
      if (headers.length < 2 || headers[0] !== "Period") return false;
      return headers.slice(1).every((h) => /^[A-Z]{3}$/.test(h));
    });
    if (isMatrix) count++;
  }
  return count;
}

// U06 changed-flow session on real data: the Indexed value mode on the Line
// view — one common base, base=100, raw values in hover/export, the zero-base
// alternative (internet 1990->1993), the ineligible-indicator guard, switch
// back to raw (figure identity), and a mobile section. The no-eligible-base
// guard has NO real registered-country selection (an exhaustive pair scan
// across all six eligible indicators finds none), so it is pinned by the
// isolated synthetic AppTest fixture in tests/test_indexed_views.py instead.
// Briefing inspected only (no paid generation).
async function runU06Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();

  log(`session ${name} (u06-indexed): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: Comparison default (account, BRA/CHN/DEU) in RAW mode. Record the
  // raw figure for the switch-back identity pin.
  await clickTab(page, COMPARISON_TAB, `${name}-comparison-default`, shots, observations, { checkSummary: true });
  await waitSelection(page, PINS.u05.defaultSelection, "u06-default");
  await waitComparisonLine(page, PINS.u05.defaultSelection.length, "u06-default");
  if ((await valueModeValue(page)) !== "Raw values") throw new Error("value mode default is not Raw values");
  const rawChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  const rawFigJson = JSON.stringify(rawChart);
  const rawAnalytical = rawChart.traces.filter(isAnalytical);
  if (!sameJson(rawAnalytical.map((t) => t.name).sort(), [...PINS.u05.defaultSelection].sort()))
    throw new Error(`u06 default raw traces != ${JSON.stringify(PINS.u05.defaultSelection)}`);
  if (rawChart.yaxisTitle.includes("Index")) throw new Error("raw default y-axis is indexed");
  for (const at of rawAnalytical) {
    const rows = await apiObs("account_ownership_pct", at.name);
    if (!sameJson(at.x, rows.map((r) => r.period)) || !sameJson(at.y, rows.map((r) => r.value)))
      throw new Error(`u06 default raw ${at.name}: line data != served grid`);
    if (!at.customdata || at.customdata.some((r) => r.length !== 3))
      throw new Error(`u06 raw ${at.name}: customdata is not the 3-column raw form`);
  }
  observations.push({ u06RawDefault: { selection: PINS.u05.defaultSelection, yaxisTitle: rawChart.yaxisTitle } });
  await fullShot(page, `${name}-step1-raw-default`, shots);
  steps.push(`raw-default-${PINS.u05.defaultSelection.length}-covered`);

  // Step 2: Indexed mode on account. One common base 2011; base=100 for every
  // country; indexed ys match the independent API calculation exactly; raw
  // values travel in the fourth customdata column; the base caption + formula
  // note are visible; the indexed matrix + labeled CSV export render.
  const trio = PINS.u05.defaultSelection;
  const exp = await indexedExpectation("account_ownership_pct", trio);
  if (exp.base !== PINS.u06.accountBase) throw new Error(`account earliest eligible base ${exp.base} != ${PINS.u06.accountBase}`);
  if (!sameJson(exp.bases, PINS.u06.accountBases))
    throw new Error(`account eligible bases ${JSON.stringify(exp.bases)} != the pinned waves ${JSON.stringify(PINS.u06.accountBases)}`);
  await setValueMode(page, "Indexed (base = 100)", observations, "account-indexed", { expect: "indexed" });
  let idxChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (idxChart.yaxisTitle !== `Index (${PINS.u06.accountBase} = 100)`)
    throw new Error(`indexed y-axis title "${idxChart.yaxisTitle}" != Index (${PINS.u06.accountBase} = 100)`);
  if (!normText(idxChart.title).includes(`indexed (base ${PINS.u06.accountBase} = 100)`))
    throw new Error("indexed title does not name the base");
  const idxAnalytical = idxChart.traces.filter(isAnalytical);
  if (!sameJson(idxAnalytical.map((t) => t.name).sort(), [...trio].sort())) throw new Error(`indexed traces != ${JSON.stringify(trio)}`);
  for (const at of idxAnalytical) {
    const e = exp.traces.find((x) => x.country === at.name);
    if (!sameJson(at.x, e.xs)) throw new Error(`indexed ${at.name}: xs != served grid`);
    if (!sameJson(at.y, e.ys)) throw new Error(`indexed ${at.name}: ys != independent 100*X/Xbase calculation`);
    const bi = e.xs.indexOf(exp.base);
    if (at.y[bi] !== 100.0) throw new Error(`indexed ${at.name}: base period y ${at.y[bi]} != 100`);
    const ni = e.xs.indexOf(PINS.u06.gapPeriod);
    if (ni >= 0 && at.y[ni] !== null) throw new Error(`indexed ${at.name}: ${PINS.u06.gapPeriod} gap is not null`);
    if (!at.customdata || at.customdata.some((r) => r.length !== 4))
      throw new Error(`indexed ${at.name}: customdata is not 4-column`);
    for (let k = 0; k < e.raw.length; k++) {
      const got = at.customdata[k][3];
      if (e.raw[k] === null) {
        if (!String(got).startsWith("missing")) throw new Error(`indexed ${at.name} raw hover col ${k}: "${got}" not named missing`);
      } else if (got !== pyFloatRepr(e.raw[k])) {
        throw new Error(`indexed ${at.name} raw hover col ${k}: "${got}" != "${pyFloatRepr(e.raw[k])}"`);
      }
    }
    if (!at.hovertemplate || !at.hovertemplate.includes("index: %{y}") || !at.hovertemplate.includes("raw: %{customdata[3]}"))
      throw new Error(`indexed ${at.name}: hovertemplate does not disclose index + raw`);
  }
  // Real-data hand pin: BRA 2024 indexed from base 2011 (dataset pins).
  const braExp = exp.traces.find((x) => x.country === "BRA");
  const bra2024 = braExp.ys[braExp.xs.indexOf(PINS.u06.braHandPeriod)];
  if (Math.abs(bra2024 - PINS.u06.bra2024Indexed) > 1e-9)
    throw new Error(`BRA ${PINS.u06.braHandPeriod} indexed ${bra2024} != pinned ${PINS.u06.bra2024Indexed}`);
  if (!(await captionVisible(page, indexedBaseCaption(exp.base, exp.baseValues))))
    throw new Error("indexed base-value caption missing/incorrect");
  const caps2 = await visibleCaptions(page);
  if (!caps2.some((t) => t.includes("I(t) = 100 × X(t) / X(base)"))) throw new Error("index formula note missing");
  // The indexed matrix renders as a SECOND period+countries grid above the raw
  // matrix. Dataframes carry NO st-key class in this Streamlit version, so it
  // is identified by header/position; its CELL VALUES are pinned exactly by the
  // AppTest fixture. Here prove it renders via its caption + the two-grid count.
  if (!caps2.some((t) => t.includes(`Indexed values (base ${PINS.u06.accountBase} = 100)`)))
    throw new Error("indexed matrix caption missing");
  if ((await comparisonMatrixCount(page)) !== 2)
    throw new Error("indexed mode must render TWO period+countries matrices (indexed + raw)");
  const dl = page.locator(".st-key-comparison-indexed-export button").first();
  await dl.waitFor({ timeout: STEP_TIMEOUT });
  if ((await dl.innerText()).trim() !== `Download indexed CSV (base ${PINS.u06.accountBase})`)
    throw new Error("indexed export button label incorrect");
  observations.push({ u06Indexed: { base: exp.base, bases: exp.bases, baseValues: exp.baseValues, bra2024, yaxisTitle: idxChart.yaxisTitle } });
  await chartShot(page, VIEW_KEYS.Line, `${name}-step2-indexed-line`, shots);
  await fullShot(page, `${name}-step2-indexed`, shots);
  steps.push(`indexed-base-${PINS.u06.accountBase.slice(0, 4)}-handpins-raw-hover-export`);

  // Step 3: alternative base 2014 recomputes from the new common base.
  await selectBase(page, PINS.u06.altBase, observations, "account-base-2014");
  const base14 = PINS.u06.altBase;
  const bv14 = {};
  for (const c of trio) {
    const r = (await apiObs("account_ownership_pct", c)).find((x) => x.period === base14);
    bv14[c] = r.value;
  }
  idxChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (idxChart.yaxisTitle !== `Index (${base14} = 100)`) throw new Error("alternative base y-axis title incorrect");
  if (!(await captionVisible(page, indexedBaseCaption(base14, bv14)))) throw new Error("base 2014 caption incorrect");
  for (const at of idxChart.traces.filter(isAnalytical)) {
    const rows = await apiObs("account_ownership_pct", at.name);
    const want = rows.map((r) => (r.value === null ? null : r.period === base14 ? 100.0 : (100.0 * r.value) / bv14[at.name]));
    if (!sameJson(at.y, want)) throw new Error(`base 2014 ${at.name}: ys != recomputed`);
    if (at.y[rows.findIndex((r) => r.period === base14)] !== 100.0) throw new Error(`base 2014 ${at.name}: base y != 100`);
  }
  await chartShot(page, VIEW_KEYS.Line, `${name}-step3-base-2014`, shots);
  steps.push(`alternative-base-${PINS.u06.altBase.slice(0, 4)}-recompute`);

  // Step 4: switch back to Raw reproduces the EXACT original raw figure.
  await selectBase(page, PINS.u06.accountBase, observations, "account-base-restore");
  await setValueMode(page, "Raw values", observations, "account-raw-return", { expect: "raw" });
  const backChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (JSON.stringify(backChart) !== rawFigJson) throw new Error("switch back to Raw did not reproduce the original raw figure");
  if ((await comparisonMatrixCount(page)) !== 1) throw new Error("indexed matrix persists in Raw mode (expected exactly one period+countries matrix)");
  if ((await page.locator(".st-key-comparison-indexed-export").count()) !== 0) throw new Error("indexed export persists in Raw mode");
  observations.push({ u06RawIdentity: true });
  steps.push("switch-back-to-raw-figure-identity");

  // Step 5: zero-base alternative on internet (BRA/CHN 1990 = 0 -> ineligible;
  // the default base moves to the first strictly-positive common base 1993).
  await selectIndicator(page, "Internet users");
  await clearSelection(page);
  await addCountry(page, "BRA");
  await addCountry(page, "CHN");
  await waitSelection(page, ["BRA", "CHN"], "internet-pair");
  const netExp = await indexedExpectation("internet_users_pct", ["BRA", "CHN"]);
  if (netExp.base !== PINS.u06.internetBase) throw new Error(`internet earliest eligible base ${netExp.base} != ${PINS.u06.internetBase} (${PINS.u06.internetExcludedZeroBase} zero)`);
  if (netExp.bases.includes(PINS.u06.internetExcludedZeroBase)) throw new Error(`internet ${PINS.u06.internetExcludedZeroBase} zero base offered as eligible`);
  await setValueMode(page, "Indexed (base = 100)", observations, "internet-indexed", { expect: "indexed" });
  const netChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (netChart.yaxisTitle !== `Index (${PINS.u06.internetBase} = 100)`)
    throw new Error(`internet indexed y-axis "${netChart.yaxisTitle}" != Index (${PINS.u06.internetBase} = 100)`);
  for (const at of netChart.traces.filter(isAnalytical)) {
    const e = netExp.traces.find((x) => x.country === at.name);
    if (!sameJson(at.y, e.ys)) throw new Error(`internet indexed ${at.name}: ys != independent calculation`);
    if (at.y[e.xs.indexOf(PINS.u06.internetBase)] !== 100.0) throw new Error(`internet ${at.name}: ${PINS.u06.internetBase} base y != 100`);
  }
  if (!(await captionVisible(page, indexedBaseCaption(netExp.base, netExp.baseValues)))) throw new Error("internet base caption incorrect");
  observations.push({ u06ZeroBaseAlternative: { indicator: "internet_users_pct", excludedZeroBase: PINS.u06.internetExcludedZeroBase, base: netExp.base, baseValues: netExp.baseValues } });
  await chartShot(page, VIEW_KEYS.Line, `${name}-step5-internet-zero-base`, shots);
  steps.push(`internet-zero-base-${PINS.u06.internetExcludedZeroBase.slice(0, 4)}-excluded-default-${PINS.u06.internetBase.slice(0, 4)}`);

  // Step 6: ineligible-indicator guard (gdp_real_growth is a growth series).
  await selectIndicator(page, "Real GDP growth");
  await setValueMode(page, "Indexed (base = 100)", observations, "gdp-ineligible", { expect: "alert", alertText: "Indexed mode is unavailable for gdp_real_growth" });
  const gdpAlert = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!gdpAlert.includes("already a transformed growth series")) throw new Error("gdp exclusion does not name the growth-series reason");
  if ((await page.locator(`.st-key-${VIEW_KEYS.Line} .js-plotly-plot`).count()) !== 0)
    throw new Error("a line chart rendered for an ineligible indicator in Indexed mode");
  await pressPreset(page, PRESETS[0].label, PINS.u05.defaultSelection, observations, "gdp-default", { lineChart: false });
  await setValueMode(page, "Raw values", observations, "gdp-raw-return", { expect: "raw" });
  await waitComparisonLine(page, PINS.u05.defaultSelection.length, "gdp-raw-return");
  observations.push({ u06IneligibleGuard: { indicator: "gdp_real_growth", alert: normText(gdpAlert) } });
  await fullShot(page, `${name}-step6-ineligible-guard`, shots);
  steps.push("ineligible-growth-series-guard+raw-recovery");

  // Step 7: mobile 390x844 — indexed account renders, no horizontal overflow.
  await selectIndicator(page, "Account ownership");
  await pressPreset(page, PRESETS[0].label, PINS.u05.defaultSelection, observations, "u06-mobile-default");
  await setValueMode(page, "Indexed (base = 100)", observations, "u06-mobile-indexed", { expect: "indexed" });
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const mobChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (mobChart.yaxisTitle !== `Index (${PINS.u06.accountBase} = 100)`) throw new Error("mobile indexed y-axis incorrect");
  const overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u06 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile indexed comparison");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ u06MobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await chartShot(page, VIEW_KEYS.Line, `${name}-step7-mobile-indexed`, shots);
  await setValueMode(page, "Raw values", observations, "u06-mobile-raw", { expect: "raw" });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-indexed-no-overflow");

  // Step 8: revisit all tabs; briefing inspected only (no paid generation).
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations);
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  steps.push("all-tabs-revisited-briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u06-indexed",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U07: paired sample + scatter (Research lab) -----------------------------
// Independent JS re-derivation of build_pair_sample (evidence/U07/contract.md),
// mirroring /tmp/u07_pairs_expect.js (verified bit-for-bit against the Python
// real-data pins). The in-browser API-identity gate asserts the rendered
// scatter's x/y/customdata EQUAL this expectation exactly, and the ACCEPTANCE:
// visible scatter point count == pairs-table rows == exported CSV data rows.
const PAIR_STEP = { monthly: 1, quarterly: 3, annual: 12 };
const PAIR_FREQ = {
  unemployment_rate: "annual", cpi_inflation: "annual", gdp_real_growth: "annual",
  policy_rate: "monthly", internet_users_pct: "annual", account_ownership_pct: "annual",
};
const PAIR_MODE_LABELS = ["Within-country time series", "Cross-sectional (one period)"];
const PAIR_TRANSFORM_LABELS = ["Level (raw)", "Year-over-year % change", "Percentage-point change (1 step)"];
const PAIR_PRESETS = [
  { key: "phillips", label: "Phillips curve" },
  { key: "okun", label: "Okun" },
  { key: "policy_rate", label: "Policy rate" },
  { key: "financial_inclusion", label: "Financial inclusion" },
];
const PAIR_CSV_HEADER = [
  "country_iso3", "x_period", "y_period", "x_value", "y_value", "x_unit", "y_unit",
  "x_vintage", "y_vintage", "x_evidence_label", "y_evidence_label", "x_quality_grade",
  "y_quality_grade", "x_transform", "y_transform", "lag_steps", "frequency", "mode",
  "aggregation", "x_aggregation_n", "y_aggregation_n",
].join(",");
const PAIRING_NOTE =
  "Each point is one auditable pair: X at t-k paired with Y at t (positive k). " +
  "Transforms are applied before pairing on exact calendar keys; missing legs " +
  "are excluded, never filled. Association is not causation; time-series pairs " +
  "are serially correlated, so treat any pattern as descriptive, not inference.";
const LAG_NOTE =
  "Lag k (frequency steps): X is taken k steps before Y. k=0 pairs the same " +
  "period. Calendar keys are exact (a missing month breaks the pair); pairs " +
  "never shift by row number across a gap.";
const CROSS_SECTION_NOTE =
  "Cross-sectional sample: one pair per economy at a single common observed " +
  "period (lag forced to 0). This is not a within-country time series.";

// --- U08: Regression and period comparison (descriptive; NO causal claim) -----
// The three pinned notes are rendered VERBATIM by st.caption (no markdown * / _
// in them, so normText equality holds). The covariance/assumptions/sample-policy
// constants DO contain * / _ that markdown consumes, so those are asserted by
// distinctive substring, never re-typed (single source of truth: views.regression).
const REGRESSION_NOTE =
  "Descriptive ordinary-least-squares fit of Y on X with an intercept, on the " +
  "U07 paired sample. Pearson r, R², n and a 95% Student-t slope interval are " +
  "reported where valid; undefined estimates are labeled, never fabricated. " +
  "Association is not causation.";
const NO_CAUSAL_NOTE =
  "No causal claim is made. A fitted slope or a correlation describes " +
  "association in this sample only; it does not identify a causal effect. " +
  "Time-series pairs are serially correlated and trending, so treat the fit and " +
  "interval as descriptive, not inference.";
const WINDOW_NOTE =
  "Editable historical windows (default 1990-2007, 2008-2019, 2020-latest) for " +
  "compatible annual within-country data. Membership is by the Y observation " +
  "year; actual coverage is reported and may be narrower than the nominal " +
  "window. Trends, autocorrelation and structural changes differ across " +
  "windows. Do NOT infer statistical significance from slope differences alone " +
  "- no formal test of slope equality is performed; the comparison is " +
  "descriptive.";
const REGRESSION_CSV_HEADER =
  "scope,label,n,status,slope,intercept,pearson_r,r_squared,slope_std_err," +
  "slope_ci_low,slope_ci_high,df,ci_level,actual_start_year,actual_end_year";
const FIT_TABLE_HEADERS = [
  "n", "slope", "intercept", "Pearson r", "R²", "slope SE",
  "95% CI low", "95% CI high", "df", "status",
];
const WINDOW_TABLE_HEADERS = [
  "window", "nominal", "actual coverage", "n", "slope",
  "95% CI low", "95% CI high", "R²", "status",
];

// --- U09: Revision Explorer (descriptive; unavailable != zero) ----------------
// The pinned 15-column per-vintage-point audit header (single source of truth:
// views.revisions.REVISION_CSV_HEADER). The history/coverage grid signatures are
// the column_config DISPLAY labels (the accessibility grid renders those, not the
// snake_case row keys). The disclosure NOTES are asserted by distinctive
// substring (never re-typed here; single source of truth: views.labels).
const REVISION_CSV_HEADER =
  "country_iso3,indicator_id,unit,period,vintage,value,release_time," +
  "retrieval_time,source_system,source_code,evidence_label,quality_grade," +
  "missing_reason,n_vintages,revision_delta";
const REVISION_HISTORY_HEADERS = [
  "Period", "Unit", "Vintages", "First stored vintage", "First stored value",
  "Latest stored vintage", "Latest stored value", "Revision", "Status",
  "Source", "Source link",
];
const VINTAGE_COVERAGE_HEADERS = [
  "Indicator code", "Vintage", "Periods", "First period", "Last period",
];
// Structural app prose (views.labels.NO_MULTIVINTAGE_NOTE): rendered ONLY when
// no chain has >1 stored vintage. The pins carry whether it must be present
// (default single-vintage dataset) or absent (multi-vintage dataset) - the
// assertion runs either way, never silently skipped.
const NO_MULTIVINTAGE_ALERT_TEXT = "No observation period has more than one stored vintage";
// U10: the replay audit CSV (19 cols; replay_mode/replay_cutoff carry context),
// the replay history table (one row per period), the exclusions report (every
// unverifiable / after-cutoff period named) and the Overview latest-releases
// panel (latest STORED snapshot kept distinct from confirmed PUBLIC availability).
const REPLAY_CSV_HEADER =
  "country_iso3,indicator_id,unit,period,replay_mode,replay_cutoff," +
  "selected_vintage,selected_value,confirmed_release,retrieval_time,status," +
  "n_vintages,n_confirmed,n_available_at_cutoff,source_system,source_code," +
  "evidence_label,quality_grade,missing_reason";
const REPLAY_HISTORY_HEADERS = [
  "Period", "Unit", "Selected vintage", "Selected value", "Confirmed release",
  "Status", "Confirmed releases", "Available at cutoff", "Source", "Source link",
];
const REPLAY_EXCLUSIONS_HEADERS = ["Period", "Reason", "Detail", "Stored vintages"];
const LATEST_RELEASES_HEADERS = [
  "Indicator code", "Indicator", "Stored vintage", "Stored period",
  "Confirmed public release", "Public availability", "Source", "Source link",
];
const REPLAY_MODE_OPTIONS = ["Latest available", "Historical cutoff"];
// U14: the GDPC1 pilot (gdp_real_level_usa) carries CONFIRMED release-53 calendar
// mappings and genuine revisions. Four grids: the per-period release-evidence
// marks (first stored / earliest archive-visible / confirmed first release marked
// SEPARATELY), the three-point before-release / first-release / revision comparison,
// the explicitly-labeled ARCHIVE VIEW (latest STORED vintage, NOT public release)
// and the release-evidence expander (DATE precision only). Exact ordered headers
// from app/dashboard.py _VINTAGE_MARKS_COLUMNS / _THREE_POINT_COLUMNS /
// _ARCHIVE_HISTORY_COLUMNS / _RELEASE_EVIDENCE_COLUMNS.
const VINTAGE_MARKS_HEADERS = [
  "Country", "Indicator code", "Unit", "Period", "First stored",
  "Earliest archive-visible", "Confirmed first release", "Vintages",
  "Value changes", "Same-value transitions",
];
const THREE_POINT_HEADERS = [
  "Timepoint", "Cutoff (UTC day)", "Status", "Vintage", "Value", "Confirmed release",
];
const ARCHIVE_HISTORY_HEADERS = [
  "Period", "Unit", "Selected vintage", "Selected value", "Status",
  "Visible at cutoff", "Source", "Source link",
];
const RELEASE_EVIDENCE_HEADERS = [
  "Period", "Vintage", "Confirmed release", "Value", "Precision",
];
// U16.7: the chronological economic timeline (FOUR date kinds stay distinct:
// observation period / confirmed publication / stored vintage / retrieval time)
// and the Overview latest-updates feed. Exact ordered headers from the
// app/dashboard.py tl_rows / update_rows projections.
const TIMELINE_EVENT_HEADERS = [
  "Type", "Indicator", "Observation period", "Confirmed publication",
  "Stored vintage", "Retrieval time", "Value", "Delta", "Source", "Order",
  "Confirmation", "Evidence path",
];
const LATEST_UPDATE_HEADERS = [
  "Indicator", "Period", "Update type", "Latest value", "Revision",
  "Stored vintage", "Confirmed publication", "Public availability", "Source",
  "Evidence path",
];
const TIMELINE_EVENT_TYPES = ["confirmed_release", "revision", "stored_update", "contextual_event"];
// Published two-sided 95% Student-t critical values — INDEPENDENT of B's
// incomplete-beta inverse (cross-checked vs numerical integration to ~1e-9 in
// evidence/U08/real-data-pins.txt). df 8 covers the 10-economy cross-section.
const T_PUBLISHED_975 = {
  1: 12.706204736432095, 2: 4.302652729911275, 3: 3.182446305284263,
  4: 2.7764451051977987, 5: 2.5705818366147395, 8: 2.306004135204166,
  10: 2.2281388519649385, 15: 2.131449545559323, 16: 2.119905299221011,
  17: 2.1098155778331806, 30: 2.0422724563012373, 32: 2.036933343460101,
};
const U08_TOL = 1e-9; // slope/intercept/r/R²/SE (contract tolerance)
const U08_TOL_CI = 1e-6; // interval bounds + fit-line geometry (t differs ~1e-9)
// Documented independent numpy.polyfit(cov=True) + numeric-t pins for the REAL
// Phillips USA sample (evidence/U08/real-data-pins.txt). The browser ALSO
// re-derives a raw-sums OLS from the live API and cross-checks BOTH references.
// U16.2: dataset pins (defaults = the frozen-local documented values).
const U08_REAL_FULL = PINS.u08.realFull;
const U08_REAL_WINDOWS = PINS.u08.realWindows;

// Independent OLS via the RAW-SUMS computational formula — a DIFFERENT numerical
// route from B's centered math.fsum Sxy/Sxx — plus published Student-t constants
// (vs B's incomplete-beta). Genuine independence; no scipy/statsmodels needed.
function jsOls(xs, ys) {
  const n = xs.length;
  if (n === 0) return { n, status: "empty" };
  if (n === 1) return { n, status: "insufficient_n" };
  let sx = 0, sy = 0, sxx = 0, syy = 0, sxy = 0;
  for (let i = 0; i < n; i++) {
    const x = xs[i], y = ys[i];
    sx += x; sy += y; sxx += x * x; syy += y * y; sxy += x * y;
  }
  const den = n * sxx - sx * sx;
  if (den === 0) return { n, status: "constant_x" };
  const slope = (n * sxy - sx * sy) / den;
  const intercept = (sy - slope * sx) / n;
  const ybar = sy / n;
  let sse = 0, sst = 0;
  for (let i = 0; i < n; i++) {
    const yh = intercept + slope * xs[i];
    sse += (ys[i] - yh) ** 2; sst += (ys[i] - ybar) ** 2;
  }
  if (sst === 0) return { n, status: "constant_y", slope, intercept };
  const r = (n * sxy - sx * sy) / Math.sqrt(den * (n * syy - sy * sy));
  const r2 = 1 - sse / sst;
  const df = n - 2;
  if (df < 1) return { n, status: "insufficient_df", slope, intercept, r, r2, df };
  const se = Math.sqrt(sse / df) / Math.sqrt(sxx - (sx * sx) / n);
  const t = T_PUBLISHED_975[df];
  return { n, status: "ok", slope, intercept, r, r2, se, df, ciLow: slope - t * se, ciHigh: slope + t * se };
}
const closeEnough = (a, b, tol) => Math.abs(a - b) <= tol;
// Window membership by the Y observation year (inclusive), mirroring the engine.
function windowSubset(pairs, start, end) {
  return pairs.filter((p) => {
    const yr = Number(String(p.y_period).slice(0, 4));
    return yr >= start && yr <= end;
  });
}

// Read a dataframe's glide-data-grid ACCESSIBILITY DOM by its exact ordered
// header signature (dataframes carry no st-key class in this Streamlit build).
// glide-data-grid VIRTUALIZES columns: the accessibility tree only renders the
// horizontally-visible column window, so a wide table (the 10-column U08 fit
// table) hides its last column ("status") at rest and its first ("n") when
// scrolled right - no single scroll position shows every column. We therefore
// scroll the .dvn-scroller through its horizontal range and ACCUMULATE headers
// and cells by aria-colindex (cells also by their row's aria-rowindex), then
// reconstruct the full ordered header row + data rows. The exact ordered-header
// match and the caller's value assertions are UNCHANGED; returns null if absent.
async function findGridByHeaders(page, signature, rootSelector = null) {
  // rootSelector (optional) scopes the search to a keyed container when TWO
  // grids share the same header signature (U16.7: the three-cutoff history grid
  // reuses the U10 REPLAY_HISTORY_HEADERS). Default null == the original
  // app-wide search; every existing caller is unchanged.
  const grids = page.locator(`${rootSelector ? rootSelector + " " : ""}[data-testid="stDataFrame"] [role="grid"]`);
  const n = await grids.count();
  for (let i = 0; i < n; i++) {
    // The accessibility tree is readable via evaluate without vertical scrolling
    // (it is a screen-reader-only table); horizontal column virtualization is
    // defeated inside evaluate by scrolling the .dvn-scroller, not the page.
    const data = await grids.nth(i).evaluate(async (el, sig) => {
      const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
      const frame = el.closest('[data-testid="stDataFrame"]');
      const scroller = frame ? frame.querySelector(".dvn-scroller") : null;
      const headersByCi = new Map();
      const cellsByRow = new Map(); // aria-rowindex -> Map(aria-colindex -> text)
      const collect = () => {
        for (const h of el.querySelectorAll('[role="columnheader"]')) {
          const ci = Number(h.getAttribute("aria-colindex"));
          if (ci) headersByCi.set(ci, (h.textContent || "").trim());
        }
        const body = el.querySelector('tbody[role="rowgroup"]') || el;
        for (const tr of body.querySelectorAll('tr[role="row"]')) {
          const ri = Number(tr.getAttribute("aria-rowindex"));
          if (!ri) continue;
          let row = cellsByRow.get(ri);
          if (!row) { row = new Map(); cellsByRow.set(ri, row); }
          for (const td of tr.querySelectorAll('td[role="gridcell"]')) {
            const ci = Number(td.getAttribute("aria-colindex"));
            if (ci) row.set(ci, (td.textContent || "").trim());
          }
        }
      };
      const goto = async (x) => {
        scroller.scrollLeft = x;
        scroller.dispatchEvent(new Event("scroll"));
        await sleep(250); // let glide re-render the accessibility column window
        collect();
      };
      if (scroller && scroller.scrollWidth > scroller.clientWidth + 1) {
        const max = scroller.scrollWidth - scroller.clientWidth;
        const step = Math.max(1, Math.floor(scroller.clientWidth / 2));
        await goto(0);
        for (let x = step; x < max; x += step) await goto(x);
        await goto(max);
        scroller.scrollLeft = 0; // restore for later reads/screenshots
        scroller.dispatchEvent(new Event("scroll"));
      } else {
        collect();
      }
      const total = sig.length;
      const headers = [];
      for (let ci = 1; ci <= total; ci++) headers.push(headersByCi.get(ci));
      if (headers.some((h) => h === undefined) || !sig.every((s, j) => headers[j] === s)) return null;
      const rows = [...cellsByRow.entries()]
        .sort((a, b) => a[0] - b[0])
        .map(([, row]) => { const arr = []; for (let ci = 1; ci <= total; ci++) arr.push(row.get(ci)); return arr; })
        .filter((r) => r.every((c) => c !== undefined));
      return { headers, rows, ariaRowCount: Number(el.getAttribute("aria-rowcount")) };
    }, signature);
    if (data) return data;
  }
  return null;
}
async function readGridByHeaders(page, signature, scope, rootSelector = null) {
  // The accessibility DOM is painted asynchronously after the dataframe element
  // appears; a single immediate read can catch it empty (a render race, not a
  // missing/wrong table). Poll until the grid with the EXACT ordered header
  // signature is readable, up to STEP_TIMEOUT. The header/value assertions are
  // UNCHANGED - we only wait for the grid to be testable; a genuinely absent or
  // mismatched grid still throws after the timeout.
  const deadline = Date.now() + STEP_TIMEOUT;
  let g = await findGridByHeaders(page, signature, rootSelector);
  while (!g && Date.now() < deadline) {
    await page.waitForTimeout(250);
    g = await findGridByHeaders(page, signature, rootSelector);
  }
  if (!g) throw new Error(`${scope}: grid with headers ${JSON.stringify(signature)} not found`);
  return g;
}

// The fitted line is ONE extra go.Scatter(mode="lines") TRACE named "OLS fit",
// spanning the X range at yhat=intercept+slope*x. The U07 markers identity and
// zero shapes are asserted SEPARATELY by assertScatterIdentity (UNCHANGED): the
// fit line is additive-safe, never a layout.shape and never a display mode.
function assertFitLine(chart, fit, xs, scope, observations) {
  if (chart.shapes.length !== 0) throw new Error(`${scope}: fit line must be a trace, not a shape (shapes=${chart.shapes.length})`);
  const lines = chart.traces.filter((t) => t.mode === "lines");
  if (lines.length !== 1) throw new Error(`${scope}: expected exactly 1 fit-line trace, got ${lines.length}`);
  const ln = lines[0];
  if (ln.name !== "OLS fit") throw new Error(`${scope}: fit-line name "${ln.name}" != "OLS fit"`);
  const xmin = Math.min(...xs), xmax = Math.max(...xs);
  if (!sameJson(ln.x, [xmin, xmax])) throw new Error(`${scope}: fit-line x ${JSON.stringify(ln.x)} != [${xmin},${xmax}]`);
  const y0 = fit.intercept + fit.slope * xmin, y1 = fit.intercept + fit.slope * xmax;
  if (!closeEnough(ln.y[0], y0, U08_TOL_CI) || !closeEnough(ln.y[1], y1, U08_TOL_CI))
    throw new Error(`${scope}: fit-line y ${JSON.stringify(ln.y)} != intercept+slope*x [${y0},${y1}]`);
  observations.push({ u08FitLine: { scope, name: ln.name, x: ln.x, y: ln.y, shapes: chart.shapes.length } });
}

// Capture the regression CSV: exact 15-column header, one full + one row/window.
async function captureRegressionCsv(page, scope) {
  const btn = page.locator(".st-key-research-lab-regression-export button").first();
  await btn.waitFor({ timeout: STEP_TIMEOUT });
  const label = (await btn.innerText()).trim();
  if (label !== "Download regression CSV") throw new Error(`${scope}: regression export label "${label}" != "Download regression CSV"`);
  const [download] = await Promise.all([
    page.waitForEvent("download", { timeout: STEP_TIMEOUT }),
    btn.click(),
  ]);
  const suggested = download.suggestedFilename();
  const content = fs.readFileSync(await download.path(), "utf8");
  const lines = content.split(/\r\n/).filter((l) => l.length > 0);
  if (lines[0] !== REGRESSION_CSV_HEADER) throw new Error(`${scope}: regression CSV header != the pinned 15-column header`);
  return { suggested, dataRows: lines.length - 1, content, lines };
}

// Drive an editable window year (number_input carries a stable st-key).
async function setWindowYear(page, key, value, observations, scope) {
  const input = page.locator(`.st-key-${key} input`).first();
  await input.waitFor({ timeout: STEP_TIMEOUT });
  await input.fill(String(value));
  await input.press("Enter");
  await page.waitForTimeout(2000);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after window year ${key}=${value} (${scope})`);
  observations.push({ u08WindowYear: { scope, key, value, stExceptionWidgets: exc } });
}

// Full-pagination observations; country omitted when null (all countries).
async function pairObs(indicatorId, countryIso3) {
  const rows = []; let offset = 0;
  for (;;) {
    const q = new URLSearchParams({ indicator_id: indicatorId, latest_vintage: "true", limit: "500", offset: String(offset) });
    if (countryIso3) q.set("country_iso3", countryIso3);
    const res = await fetch(`${API_URL}/observations?${q}`, { signal: AbortSignal.timeout(30_000) });
    if (!res.ok) throw new Error(`API /observations -> ${res.status} (${indicatorId}/${countryIso3})`);
    const total = Number(res.headers.get("x-total-count"));
    const pr = await res.json(); rows.push(...pr); offset += pr.length;
    if (!pr.length || (total && offset >= total) || (!total && pr.length < 500)) break;
  }
  return rows;
}
// One row per (country, period) = max vintage (ISO-date string compare).
function pairLatestByPeriod(rows) {
  const best = new Map();
  for (const r of rows) {
    const k = r.country_iso3 + "|" + r.period;
    const cur = best.get(k);
    if (!cur || r.vintage > cur.vintage) best.set(k, r);
  }
  return best;
}
// Exact calendar shift by months, day clamped (mirrors transforms._shift_months).
function pairShiftMonths(iso, months) {
  const [y, m, d] = iso.split("-").map(Number);
  const total = (y * 12 + (m - 1)) + months;
  const ny = Math.floor(total / 12), nm = (total % 12) + 1;
  const dim = new Date(Date.UTC(ny, nm, 0)).getUTCDate();
  const nd = Math.min(d, dim);
  return `${ny}-${String(nm).padStart(2, "0")}-${String(nd).padStart(2, "0")}`;
}
// Exactly-rounded (Shewchuk) sum == CPython 3.12+ builtin sum() / math.fsum.
// A naive JS reduce differs in the last bit for some policy years; this matches
// Python bit-for-bit (verified across all 73 policy years, 0 mismatches).
function pairFsum(vals) {
  const partials = [];
  for (let x of vals) {
    let i = 0;
    for (let y of partials) {
      if (Math.abs(x) < Math.abs(y)) { const t = x; x = y; y = t; }
      const hi = x + y, lo = y - (hi - x);
      if (lo) partials[i++] = lo;
      x = hi;
    }
    partials.length = i;
    partials.push(x);
  }
  let s = 0;
  for (const p of partials) s += p;
  return s;
}
// Transform BEFORE pairing: level identity / yoy(12mo, zero-base guard) /
// pp_change(one freq step). Missing input -> excluded (never zero-filled).
function pairTransformMap(rows, country, transform, freq) {
  const pts = [...pairLatestByPeriod(rows).values()].filter((r) => r.country_iso3 === country)
    .sort((a, b) => (a.period < b.period ? -1 : 1));
  const out = new Map();
  if (transform === "level") {
    for (const r of pts) if (r.value !== null) out.set(r.period, { value: r.value, row: r });
    return out;
  }
  const lagMonths = transform === "yoy" ? 12 : PAIR_STEP[freq];
  const byPeriod = new Map(pts.map((r) => [r.period, r]));
  for (const r of pts) {
    const prior = byPeriod.get(pairShiftMonths(r.period, -lagMonths));
    if (r.value === null || !prior || prior.value === null) continue;
    if (transform === "yoy") {
      if (prior.value === 0) continue;
      out.set(r.period, { value: ((r.value - prior.value) / prior.value) * 100.0, row: r });
    } else {
      out.set(r.period, { value: r.value - prior.value, row: r });
    }
  }
  return out;
}
// annual_mean of OBSERVED members (missing never counted/filled); count disclosed,
// vintage = max contributor, evidence "real" iff every contributor real, quality
// "ungraded" (an aggregate is not a raw observation).
function pairAnnualMean(rows, country) {
  const byYear = new Map();
  for (const r of pairLatestByPeriod(rows).values()) {
    if (r.country_iso3 !== country || r.value === null) continue;
    const yr = r.period.slice(0, 4);
    if (!byYear.has(yr)) byYear.set(yr, []);
    byYear.get(yr).push(r);
  }
  const out = new Map();
  for (const [yr, rs0] of byYear) {
    const rs = rs0.slice().sort((a, b) => (a.period < b.period ? -1 : 1));
    out.set(`${yr}-01-01`, {
      value: pairFsum(rs.map((r) => r.value)) / rs.length,
      n: rs.length,
      vintage: rs.map((r) => r.vintage).sort().pop(),
      evidence: rs.every((r) => r.evidence_label === "real") ? "real" : "excluded",
      quality: "ungraded",
    });
  }
  return out;
}
// Normalize a leg map entry (level/transform carry .row; aggregate carries fields).
function pairLeg(entry) {
  if (entry.row) {
    const r = entry.row;
    return { value: entry.value, vintage: r.vintage, evidence: r.evidence_label, quality: r.quality_grade, n: null };
  }
  return { value: entry.value, vintage: entry.vintage, evidence: entry.evidence, quality: entry.quality, n: entry.n };
}
// time_series: X at t-k*step paired with Y at t (exact calendar keys). A pair
// requires BOTH transformed legs observed. Sorted (y_period, x_period).
function pairTimeSeries(xMap, yMap, lagSteps, freq, country) {
  const pairs = [];
  for (const [t, yEntry] of [...yMap.entries()].sort()) {
    const xIso = pairShiftMonths(t, -lagSteps * PAIR_STEP[freq]);
    const xEntry = xMap.get(xIso);
    if (!xEntry) continue;
    const x = pairLeg(xEntry), y = pairLeg(yEntry);
    pairs.push({
      country_iso3: country, x_period: xIso, y_period: t,
      x_value: x.value, y_value: y.value, x_vintage: x.vintage, y_vintage: y.vintage,
      x_evidence: x.evidence, y_evidence: y.evidence, x_quality: x.quality, y_quality: y.quality,
      x_n: x.n, y_n: y.n,
    });
  }
  return pairs.sort((a, b) => (a.y_period < b.y_period ? -1 : a.y_period > b.y_period ? 1 : a.x_period < b.x_period ? -1 : 1));
}
// cross_section: latest COMMON observed period across all countries (both legs);
// one pair per country observed there (lag forced 0).
function pairCrossSection(xRows, yRows, countries) {
  const xb = pairLatestByPeriod(xRows), yb = pairLatestByPeriod(yRows);
  const obsPeriods = (bm, c) => new Set([...bm.values()].filter((r) => r.country_iso3 === c && r.value !== null).map((r) => r.period));
  let common = null;
  if (countries.length) {
    const sets = countries.map((c) => ({ x: obsPeriods(xb, c), y: obsPeriods(yb, c) }));
    const inter = [...sets[0].x].filter((p) => sets.every((s) => s.x.has(p) && s.y.has(p))).sort();
    common = inter.length ? inter[inter.length - 1] : null;
  }
  const pairs = [];
  if (common) {
    for (const c of countries) {
      const xr = [...xb.values()].find((r) => r.country_iso3 === c && r.period === common && r.value !== null);
      const yr = [...yb.values()].find((r) => r.country_iso3 === c && r.period === common && r.value !== null);
      if (xr && yr) pairs.push({
        country_iso3: c, x_period: common, y_period: common,
        x_value: xr.value, y_value: yr.value, x_vintage: xr.vintage, y_vintage: yr.vintage,
        x_evidence: xr.evidence_label, y_evidence: yr.evidence_label,
        x_quality: xr.quality_grade, y_quality: yr.quality_grade, x_n: null, y_n: null,
      });
    }
  }
  return { common, pairs };
}
// Dispatcher: re-derive the expected paired sample from the live API.
async function pairExpectation({ xIndicator, yIndicator, mode, lagSteps, xTransform, yTransform, aggregation, countries }) {
  const xFreq = PAIR_FREQ[xIndicator], yFreq = PAIR_FREQ[yIndicator];
  const compatible = xFreq === yFreq;
  const xRows = await pairObs(xIndicator, null);
  const yRows = await pairObs(yIndicator, null);
  if (mode === "cross_section") {
    const { common, pairs } = pairCrossSection(xRows, yRows, countries);
    return { mode, common, pairs, count: pairs.length, countries: [...new Set(pairs.map((p) => p.country_iso3))], aggregation: null };
  }
  const country = countries[0];
  const appliedAgg = !compatible && aggregation === "annual_mean" && (xFreq === "annual" || yFreq === "annual") ? "annual_mean" : null;
  const xMap = appliedAgg && xFreq !== "annual" ? pairAnnualMean(xRows, country) : pairTransformMap(xRows, country, xTransform, xFreq);
  const yMap = appliedAgg && yFreq !== "annual" ? pairAnnualMean(yRows, country) : pairTransformMap(yRows, country, yTransform, yFreq);
  const freq = appliedAgg ? "annual" : xFreq;
  const pairs = pairTimeSeries(xMap, yMap, lagSteps, freq, country);
  return { mode, common: null, pairs, count: pairs.length, countries: [country], aggregation: appliedAgg };
}

// The scatter is an EXCLUDED chart type: markers only, NO display modes, NO
// episode bands. The U08 OLS fit line is a SEPARATE additive go.Scatter
// (mode="lines") TRACE — never a layout.shape, never a display mode — so the
// markers-only scatter identity below is unchanged. hovertext is a 1-D array of
// per-point strings (unlike the heatmap's 2-D grid): extract strings, not chars.
async function extractResearchChart(page) {
  const loc = page.locator(".st-key-research-lab-chart .js-plotly-plot").first();
  await loc.waitFor({ timeout: STEP_TIMEOUT });
  return loc.evaluate((el) => ({
    title: (el.layout && el.layout.title && el.layout.title.text) || "",
    xaxisTitle: (el.layout && el.layout.xaxis && el.layout.xaxis.title && el.layout.xaxis.title.text) || "",
    yaxisTitle: (el.layout && el.layout.yaxis && el.layout.yaxis.title && el.layout.yaxis.title.text) || "",
    shapes: (el.layout && el.layout.shapes) || [],
    traces: (el.data || []).map((t) => ({
      type: t.type, name: t.name, mode: t.mode, showlegend: t.showlegend,
      x: Array.from(t.x || []), y: Array.from(t.y || []),
      customdata: t.customdata ? Array.from(t.customdata, (r) => Array.from(r)) : null,
      hovertext: t.hovertext ? Array.from(t.hovertext, (h) => String(h)) : null,
      hovertemplate: t.hovertemplate || null,
      markerColor: (t.marker && t.marker.color) || null,
      markerSymbol: (t.marker && t.marker.symbol) || null,
    })),
  }));
}
const isScatterTrace = (t) => t.type === "scatter" && t.mode === "markers";

// Content-based readiness: the keyed scatter carries exactly n marker points.
async function waitResearchScatter(page, n, scope) {
  await page.waitForFunction((count) => {
    const el = document.querySelector(".st-key-research-lab-chart .js-plotly-plot");
    if (!el || el.getClientRects().length === 0) return false;
    const traces = (el.data || []).filter((t) => t.type === "scatter" && t.mode === "markers");
    return traces.reduce((s, t) => s + (t.x ? t.x.length : 0), 0) === count;
  }, n, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1000);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException waiting for research scatter (${scope})`);
}

// Assert the rendered scatter EQUALS the independent expectation: one marker
// trace per country, raw x/y, the 9-column customdata audit, full-repr hover,
// legend iff multi-country, NO shapes (no bands; the U08 fit line is a TRACE,
// not a shape, and is filtered out here). Returns the visible point count (the
// acceptance's "visible count"). The U07 assertion is UNCHANGED by U08.
function assertScatterIdentity(chart, exp, scope, observations) {
  if (chart.shapes.length !== 0) throw new Error(`${scope}: scatter carries shapes (bands excluded; the U08 fit line is a trace, not a shape)`);
  const traces = chart.traces.filter(isScatterTrace);
  if (traces.length !== exp.countries.length)
    throw new Error(`${scope}: scatter trace count ${traces.length} != expected countries ${exp.countries.length}`);
  const multi = exp.countries.length > 1;
  let total = 0;
  for (const c of exp.countries) {
    const t = traces.find((tr) => tr.name === c);
    if (!t) throw new Error(`${scope}: no scatter trace for ${c}`);
    const cp = exp.pairs.filter((p) => p.country_iso3 === c);
    if (!sameJson(t.x, cp.map((p) => p.x_value))) throw new Error(`${scope} ${c}: scatter x != independent paired X values`);
    if (!sameJson(t.y, cp.map((p) => p.y_value))) throw new Error(`${scope} ${c}: scatter y != independent paired Y values`);
    if (t.showlegend !== multi) throw new Error(`${scope} ${c}: showlegend ${t.showlegend} != ${multi}`);
    const cd = cp.map((p) => [p.country_iso3, p.x_period, p.y_period, p.x_vintage, p.y_vintage, p.x_evidence, p.y_evidence, p.x_quality, p.y_quality]);
    if (!sameJson(t.customdata, cd)) throw new Error(`${scope} ${c}: customdata != the 9-column pair audit`);
    for (let i = 0; i < cp.length; i++) {
      const ht = t.hovertext ? String(t.hovertext[i]) : "";
      if (!ht.includes(pyFloatRepr(cp[i].x_value)) || !ht.includes(pyFloatRepr(cp[i].y_value)))
        throw new Error(`${scope} ${c}: hovertext[${i}] does not disclose full-precision X/Y`);
    }
    total += t.x.length;
  }
  if (total !== exp.count) throw new Error(`${scope}: visible scatter points ${total} != expected ${exp.count}`);
  observations.push({ scope, scatterTraces: traces.length, scatterPoints: total, expectedCount: exp.count, showlegend: multi, shapes: chart.shapes.length });
  return total;
}

// The pairs table is identified by its 13-column header signature (dataframes
// carry no st-key class in this Streamlit build). aria-rowcount is the FULL row
// count (glide-data-grid virtualizes the rendered window).
async function researchPairsTable(page) {
  const grids = page.locator('[data-testid="stDataFrame"] [role="grid"]');
  const n = await grids.count();
  for (let i = 0; i < n; i++) {
    const info = await grids.nth(i).evaluate((el) => {
      const headers = [...el.querySelectorAll('[role="columnheader"]')].map((h) => (h.textContent || "").trim());
      return { headers, ariaRowCount: Number(el.getAttribute("aria-rowcount")) };
    });
    if (info.headers[0] === "Country" && info.headers.includes("X period") && info.headers.includes("X value") && info.headers.includes("X evidence"))
      return info;
  }
  throw new Error("Research lab pairs table not found by its header signature");
}

// Capture the pairs CSV download: exact 21-column header, ONE data row per point.
async function capturePairsCsv(page, scope) {
  const btn = page.locator(".st-key-research-lab-export button").first();
  await btn.waitFor({ timeout: STEP_TIMEOUT });
  const label = (await btn.innerText()).trim();
  if (label !== "Download pairs CSV") throw new Error(`${scope}: export label "${label}" != "Download pairs CSV"`);
  const [download] = await Promise.all([
    page.waitForEvent("download", { timeout: STEP_TIMEOUT }),
    btn.click(),
  ]);
  const suggested = download.suggestedFilename();
  const content = fs.readFileSync(await download.path(), "utf8");
  const lines = content.split(/\r\n/).filter((l) => l.length > 0);
  if (lines[0] !== PAIR_CSV_HEADER) throw new Error(`${scope}: CSV header != the pinned 21-column header`);
  return { suggested, dataRows: lines.length - 1, content };
}

// --- Research lab control drivers (stable keys; content-based readiness) ------
async function pressPairPreset(page, key, observations, scope) {
  const preset = PAIR_PRESETS.find((p) => p.key === key);
  const btn = page.locator(`.st-key-research-lab-preset-${key} button`).first();
  await btn.waitFor({ timeout: STEP_TIMEOUT });
  const text = (await btn.innerText()).trim();
  if (text !== preset.label) throw new Error(`preset button label "${text}" != "${preset.label}"`);
  await btn.click();
  await page.waitForTimeout(2500);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after pair preset "${preset.label}" (${scope})`);
  observations.push({ pairPreset: scope, key, label: preset.label, stExceptionWidgets: exc });
  log(`pair preset -> ${preset.label} (${scope})`);
}
async function setPairLag(page, value, observations, scope) {
  const input = page.locator(".st-key-research-lab-lag input").first();
  await input.waitFor({ timeout: STEP_TIMEOUT });
  await input.fill(String(value));
  await input.press("Enter");
  await page.waitForTimeout(2000);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after lag ${value} (${scope})`);
  observations.push({ pairLag: scope, value, stExceptionWidgets: exc });
}
async function setPairAggregate(page, on, observations, scope) {
  const cb = page.locator(".st-key-research-lab-aggregate").first();
  await cb.waitFor({ timeout: STEP_TIMEOUT });
  const input = cb.locator('input[type="checkbox"]').first();
  const before = await input.isChecked();
  if (before !== on) await cb.click();
  await page.waitForFunction((want) => {
    const el = document.querySelector(".st-key-research-lab-aggregate input[type='checkbox']");
    return el && el.checked === want;
  }, on, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(2000);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after aggregate=${on} (${scope})`);
  observations.push({ pairAggregate: scope, on, stExceptionWidgets: exc });
}
async function setPairWindow(page, start, end, observations, scope) {
  for (const [label, value] of [["Y window start (inclusive)", start], ["Y window end (inclusive)", end]]) {
    const box = page.getByLabel(label, { exact: true }).first();
    await box.waitFor({ timeout: STEP_TIMEOUT });
    const options = page.locator('[role="option"]');
    let opened = false;
    for (let attempt = 0; attempt < 6 && !opened; attempt++) {
      await box.click({ timeout: 10_000 });
      opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
    }
    if (!opened) throw new Error(`pair window dropdown did not open (${scope})`);
    // The react-aria listbox VIRTUALIZES long option lists: the served Y grid
    // spans 66 periods (1960-2025) but only ~11 options render at a time, so a
    // far-down date (e.g. 2024-01-01) is NOT in the DOM until filtered. Type the
    // exact value into the searchable combobox to filter the list to the target,
    // then click it. The selected-value assertion is unchanged (exact option).
    await box.fill(value);
    await page.waitForTimeout(800);
    const target = options.filter({ hasText: value }).first();
    await target.waitFor({ state: "visible", timeout: STEP_TIMEOUT });
    await target.click();
    await page.waitForTimeout(1500);
  }
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after window ${start}..${end} (${scope})`);
  observations.push({ pairWindow: scope, start, end, stExceptionWidgets: exc });
}

// U07 changed-flow session on real data: the Research lab paired sample +
// scatter. Default Phillips (34 pairs, summary-first, notes, scatter==API,
// acceptance visible==exported), calendar-exact lag 1 (33), Okun pp_change
// hand pin, the policy incompatible-frequency guard + documented annual-mean
// bridge (65, fsum hand pins, ungraded/real provenance), the financial-inclusion
// cross-section (10 @2024, multi-country legend), the reversed-window honest
// state, cache neutrality, mobile, all tabs revisited. Briefing inspected only
// (no paid generation). NO regression / fit line / causal claim (U08 owns those).
async function runU07Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let apiRequests = 0;
  page.on("request", (r) => { if (r.url().includes("/observations")) apiRequests += 1; });

  log(`session ${name} (u07-research-lab): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: Research lab default = Phillips USA time_series lag 0 level/level.
  await clickTab(page, RESEARCH_TAB, `${name}-research-default`, shots, observations, { checkSummary: true });
  // Summary FIRST: a visible markdown block embeds the preamble + names the
  // sample. Filter on BOTH the preamble and "Paired sample" so the tab HEADER
  // ("Research lab - paired sample and scatter", a case-insensitive hasText
  // match) is never mistaken for the summary body.
  const summaryMd = await page.locator('[data-testid="stMarkdownContainer"]:visible')
    .filter({ hasText: SUMMARY_PREAMBLE })
    .filter({ hasText: "Paired sample" }).first().innerText();
  if (!summaryMd.includes(SUMMARY_PREAMBLE)) throw new Error("Research lab summary does not embed the preamble");
  if (!summaryMd.includes(`${PINS.u07.phillipsCount} pairs`)) throw new Error(`default Phillips summary does not name ${PINS.u07.phillipsCount} pairs: ${normText(summaryMd).slice(0, 160)}`);
  const caps1 = await visibleCaptions(page);
  if (!caps1.some((t) => normText(t) === PAIRING_NOTE)) throw new Error("PAIRING_NOTE caption missing");
  if (!caps1.some((t) => normText(t) === LAG_NOTE)) throw new Error("LAG_NOTE caption missing");
  // Sample-mode radio offers EXACTLY the pinned vocabulary, default time series.
  const modeOpts1 = await page.locator('.st-key-research-lab-mode [data-testid="stRadioOption"]')
    .evaluateAll((els) => els.map((el) => (el.textContent || "").trim()));
  if (!sameJson(modeOpts1, PAIR_MODE_LABELS)) throw new Error(`pair mode options ${JSON.stringify(modeOpts1)} != ${JSON.stringify(PAIR_MODE_LABELS)}`);
  const modeChecked1 = await page.locator('.st-key-research-lab-mode [data-testid="stRadioOption"]').evaluateAll((els) => {
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit ? (hit.textContent || "").trim() : null;
  });
  if (modeChecked1 !== PAIR_MODE_LABELS[0]) throw new Error(`default pair mode "${modeChecked1}" != "${PAIR_MODE_LABELS[0]}"`);
  const expPhillips = await pairExpectation({ xIndicator: "unemployment_rate", yIndicator: "cpi_inflation", mode: "time_series", lagSteps: 0, xTransform: "level", yTransform: "level", aggregation: null, countries: ["USA"] });
  if (expPhillips.count !== PINS.u07.phillipsCount) throw new Error(`independent Phillips expectation ${expPhillips.count} != pinned ${PINS.u07.phillipsCount}`);
  await waitResearchScatter(page, PINS.u07.phillipsCount, "phillips-default");
  const chart1 = await extractResearchChart(page);
  const visible1 = assertScatterIdentity(chart1, expPhillips, "phillips-default", observations);
  // Real-data hand pin @2024: X=4.022 Y=2.94952520485207, both vintage 2026-09-10.
  const hand1 = expPhillips.pairs.find((p) => p.y_period === PINS.u07.phillipsHand.period);
  if (hand1.x_value !== PINS.u07.phillipsHand.x || hand1.y_value !== PINS.u07.phillipsHand.y || hand1.x_vintage !== PINS.u07.phillipsHand.xVintage || hand1.y_vintage !== PINS.u07.phillipsHand.yVintage)
    throw new Error(`Phillips ${PINS.u07.phillipsHand.period} hand pin mismatch: ${JSON.stringify(hand1)}`);
  // ACCEPTANCE: visible scatter count == pairs-table rows == exported CSV rows.
  const tbl1 = await researchPairsTable(page);
  const csv1 = await capturePairsCsv(page, "phillips-default");
  if (csv1.suggested !== "macropulse-pairs-unemployment_rate-cpi_inflation.csv") throw new Error(`pairs CSV filename ${csv1.suggested} incorrect`);
  if (!(visible1 === PINS.u07.phillipsCount && csv1.dataRows === PINS.u07.phillipsCount && (tbl1.ariaRowCount === PINS.u07.phillipsCount || tbl1.ariaRowCount === PINS.u07.phillipsCount + 1)))
    throw new Error(`ACCEPTANCE fail: visible ${visible1}, CSV rows ${csv1.dataRows}, table aria-rowcount ${tbl1.ariaRowCount} (expected ${PINS.u07.phillipsCount})`);
  observations.push({ u07AcceptancePhillips: { visible: visible1, csvRows: csv1.dataRows, tableAriaRowCount: tbl1.ariaRowCount, header: PAIR_CSV_HEADER } });
  await chartShot(page, "research-lab-chart", `${name}-step1-phillips-scatter`, shots);
  await fullShot(page, `${name}-step1-phillips`, shots);
  steps.push(`phillips-default-${PINS.u07.phillipsCount}-summary-first-acceptance`);

  // Step 2: calendar-exact lag 1 -> 33 pairs (earliest Y 1991 loses its pair:
  // X at 1990 absent). Cache neutrality: a lag change costs ZERO extra requests.
  const reqBeforeLag = apiRequests;
  await setPairLag(page, 1, observations, "phillips-lag1");
  const expLag1 = await pairExpectation({ xIndicator: "unemployment_rate", yIndicator: "cpi_inflation", mode: "time_series", lagSteps: 1, xTransform: "level", yTransform: "level", aggregation: null, countries: ["USA"] });
  if (expLag1.count !== PINS.u07.lag1Count) throw new Error(`independent lag-1 expectation ${expLag1.count} != pinned ${PINS.u07.lag1Count}`);
  const firstLag1 = expLag1.pairs[0];
  if (firstLag1.y_period !== PINS.u07.lag1First.y || firstLag1.x_period !== PINS.u07.lag1First.x)
    throw new Error(`lag-1 first pair ${JSON.stringify(firstLag1)} != Y${PINS.u07.lag1First.y}/X${PINS.u07.lag1First.x} (calendar-exact)`);
  await waitResearchScatter(page, PINS.u07.lag1Count, "phillips-lag1");
  const visibleLag1 = assertScatterIdentity(await extractResearchChart(page), expLag1, "phillips-lag1", observations);
  const csvLag1 = await capturePairsCsv(page, "phillips-lag1");
  if (!(visibleLag1 === PINS.u07.lag1Count && csvLag1.dataRows === PINS.u07.lag1Count)) throw new Error(`lag-1 acceptance fail: visible ${visibleLag1}, CSV ${csvLag1.dataRows}`);
  if (apiRequests !== reqBeforeLag) throw new Error(`lag change cost ${apiRequests - reqBeforeLag} extra API requests (must be cache-neutral)`);
  observations.push({ u07Lag1: { visible: visibleLag1, csvRows: csvLag1.dataRows, firstPair: firstLag1, extraApiRequests: apiRequests - reqBeforeLag } });
  await chartShot(page, "research-lab-chart", `${name}-step2-lag1-scatter`, shots);
  steps.push(`calendar-exact-lag1-${PINS.u07.lag1Count}-cache-neutral`);
  await setPairLag(page, 0, observations, "phillips-lag-restore");
  await waitResearchScatter(page, PINS.u07.phillipsCount, "phillips-lag-restore");

  // Step 3: Okun preset (gdp level X / unemployment pp_change Y). 34 pairs;
  // hand @2025 Y(pp_change)=0.17600000000000016. Y transform label pinned.
  await pressPairPreset(page, "okun", observations, "okun");
  const yTransformVal = await page.getByLabel("Y transform", { exact: true }).first().inputValue();
  if (yTransformVal.trim() !== "Percentage-point change (1 step)") throw new Error(`Okun Y transform "${yTransformVal}" != pp_change label`);
  const expOkun = await pairExpectation({ xIndicator: "gdp_real_growth", yIndicator: "unemployment_rate", mode: "time_series", lagSteps: 0, xTransform: "level", yTransform: "pp_change", aggregation: null, countries: ["USA"] });
  if (expOkun.count !== PINS.u07.okunCount) throw new Error(`independent Okun expectation ${expOkun.count} != pinned ${PINS.u07.okunCount}`);
  await waitResearchScatter(page, PINS.u07.okunCount, "okun");
  const visibleOkun = assertScatterIdentity(await extractResearchChart(page), expOkun, "okun", observations);
  const handOkun = expOkun.pairs.find((p) => p.y_period === PINS.u07.okunHand.period);
  if (handOkun.y_value !== PINS.u07.okunHand.y || handOkun.x_value !== PINS.u07.okunHand.x)
    throw new Error(`Okun ${PINS.u07.okunHand.period} hand pin mismatch: ${JSON.stringify(handOkun)}`);
  const csvOkun = await capturePairsCsv(page, "okun");
  if (!(visibleOkun === PINS.u07.okunCount && csvOkun.dataRows === PINS.u07.okunCount)) throw new Error(`Okun acceptance fail: visible ${visibleOkun}, CSV ${csvOkun.dataRows}`);
  observations.push({ u07Okun: { visible: visibleOkun, csvRows: csvOkun.dataRows, hand2025: handOkun } });
  await chartShot(page, "research-lab-chart", `${name}-step3-okun-scatter`, shots);
  steps.push(`okun-pp-change-${PINS.u07.okunCount}-hand-pin`);

  // Step 4: Policy rate preset (monthly X vs annual Y -> incompatible). The
  // documented annual-mean bridge yields 65 pairs; fsum hand pins; the X leg is
  // quality "ungraded", evidence "real" (all contributors real). Unchecking the
  // bridge restores the explicit unavailable state (NO chart, NO export).
  await pressPairPreset(page, "policy_rate", observations, "policy");
  const expPolicy = await pairExpectation({ xIndicator: "policy_rate", yIndicator: "cpi_inflation", mode: "time_series", lagSteps: 0, xTransform: "level", yTransform: "level", aggregation: "annual_mean", countries: ["USA"] });
  if (expPolicy.count !== PINS.u07.policyCount) throw new Error(`independent policy expectation ${expPolicy.count} != pinned ${PINS.u07.policyCount}`);
  await waitResearchScatter(page, PINS.u07.policyCount, "policy-agg");
  const chartPolicy = await extractResearchChart(page);
  const visiblePolicy = assertScatterIdentity(chartPolicy, expPolicy, "policy-agg", observations);
  const hand2024 = expPolicy.pairs.find((p) => p.y_period === PINS.u07.policyHand2024.period);
  const hand1960 = expPolicy.pairs.find((p) => p.y_period === PINS.u07.policyHand1960.period);
  if (hand2024.x_value !== PINS.u07.policyHand2024.x || hand2024.x_n !== PINS.u07.policyHand2024.n || hand2024.x_quality !== PINS.u07.policyHand2024.quality || hand2024.x_evidence !== PINS.u07.policyHand2024.evidence)
    throw new Error(`policy ${PINS.u07.policyHand2024.period} hand pin mismatch: ${JSON.stringify(hand2024)}`);
  if (hand1960.x_value !== PINS.u07.policyHand1960.x || hand1960.x_n !== PINS.u07.policyHand1960.n)
    throw new Error(`policy ${PINS.u07.policyHand1960.period} fsum hand pin mismatch: ${JSON.stringify(hand1960)}`);
  const capsPolicy = await visibleCaptions(page);
  if (!capsPolicy.some((t) => normText(t).includes("annual_mean") || normText(t).includes("Documented aggregation"))) throw new Error("aggregation note caption missing");
  const csvPolicy = await capturePairsCsv(page, "policy-agg");
  if (!(visiblePolicy === PINS.u07.policyCount && csvPolicy.dataRows === PINS.u07.policyCount)) throw new Error(`policy acceptance fail: visible ${visiblePolicy}, CSV ${csvPolicy.dataRows}`);
  if (!csvPolicy.content.includes("annual_mean")) throw new Error("policy CSV does not disclose the annual_mean aggregation");
  observations.push({ u07PolicyAgg: { visible: visiblePolicy, csvRows: csvPolicy.dataRows, hand2024, hand1960 } });
  await chartShot(page, "research-lab-chart", `${name}-step4-policy-agg-scatter`, shots);
  // Uncheck the bridge -> explicit incompatible-frequency unavailable state.
  await setPairAggregate(page, false, observations, "policy-guard");
  await page.waitForFunction(() => {
    const chart = document.querySelector(".st-key-research-lab-chart .js-plotly-plot");
    const chartVisible = chart && chart.getClientRects().length > 0;
    const alert = [...document.querySelectorAll('[data-testid="stAlert"]')].some((el) => el.getClientRects().length > 0 && /incompatible|compatible frequencies|annual/i.test(el.textContent || ""));
    return !chartVisible && alert;
  }, { timeout: STEP_TIMEOUT });
  if ((await page.locator(".st-key-research-lab-export").count()) !== 0) throw new Error("pairs export persists in the incompatible-frequency guard state");
  const guardAlert = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!/policy_rate/.test(guardAlert) || !/monthly/.test(guardAlert) || !/annual/.test(guardAlert)) throw new Error("guard alert does not name both indicators + frequencies");
  observations.push({ u07PolicyGuard: { alert: normText(guardAlert).slice(0, 200), exportPresent: false } });
  await fullShot(page, `${name}-step4-policy-guard`, shots);
  // Re-check -> 65 pairs restored.
  await setPairAggregate(page, true, observations, "policy-restore");
  await waitResearchScatter(page, PINS.u07.policyCount, "policy-restore");
  steps.push(`policy-incompatible-guard+annual-mean-${PINS.u07.policyCount}-fsum-pins`);

  // Step 5: Financial inclusion cross-section (internet X / account Y). 10 pairs
  // at the latest common observed period 2024-01-01; multi-country legend; lag
  // forced 0; CROSS_SECTION_NOTE; per-country hand pins.
  await pressPairPreset(page, "financial_inclusion", observations, "fi");
  const modeVal = await page.locator('.st-key-research-lab-mode [data-testid="stRadioOption"]').evaluateAll((els) => {
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit ? (hit.textContent || "").trim() : null;
  });
  if (modeVal !== "Cross-sectional (one period)") throw new Error(`FI mode "${modeVal}" != cross_section label`);
  const capsFi = await visibleCaptions(page);
  if (!capsFi.some((t) => normText(t) === CROSS_SECTION_NOTE)) throw new Error("CROSS_SECTION_NOTE caption missing");
  const fiCountries = PINS.registered;
  const expFi = await pairExpectation({ xIndicator: "internet_users_pct", yIndicator: "account_ownership_pct", mode: "cross_section", lagSteps: 0, xTransform: "level", yTransform: "level", aggregation: null, countries: fiCountries });
  if (expFi.count !== PINS.u07.fiCount || expFi.common !== PINS.u07.fiCommon) throw new Error(`independent FI expectation ${expFi.count}@${expFi.common} != pinned ${PINS.u07.fiCount}@${PINS.u07.fiCommon}`);
  await waitResearchScatter(page, PINS.u07.fiCount, "fi");
  const chartFi = await extractResearchChart(page);
  const visibleFi = assertScatterIdentity(chartFi, expFi, "fi", observations);
  if (!chartFi.title.includes(PINS.u07.fiCommon)) throw new Error("FI scatter title does not name the cross-section period");
  const usaFi = expFi.pairs.find((p) => p.country_iso3 === "USA");
  if (usaFi.x_value !== PINS.u07.fiUsa.x || usaFi.y_value !== PINS.u07.fiUsa.y) throw new Error(`FI USA hand pin mismatch: ${JSON.stringify(usaFi)}`);
  const csvFi = await capturePairsCsv(page, "fi");
  if (!(visibleFi === PINS.u07.fiCount && csvFi.dataRows === PINS.u07.fiCount)) throw new Error(`FI acceptance fail: visible ${visibleFi}, CSV ${csvFi.dataRows}`);
  observations.push({ u07FinancialInclusion: { visible: visibleFi, csvRows: csvFi.dataRows, common: expFi.common, countries: expFi.countries, usa: usaFi } });
  await chartShot(page, "research-lab-chart", `${name}-step5-fi-scatter`, shots);
  await fullShot(page, `${name}-step5-fi`, shots);
  steps.push(`financial-inclusion-cross-section-${PINS.u07.fiCount}-at-${PINS.u07.fiCommon.slice(0, 4)}`);

  // Step 6: reversed Y window honest state (start after end) -> warning, NO
  // chart; reset to full range restores the sample. Restore Phillips first.
  await pressPairPreset(page, "phillips", observations, "phillips-restore");
  await waitResearchScatter(page, PINS.u07.phillipsCount, "phillips-restore");
  await setPairWindow(page, PINS.u07.reversedWindow.start, PINS.u07.reversedWindow.end, observations, "reversed-window");
  await page.waitForFunction(() => {
    const chart = document.querySelector(".st-key-research-lab-chart .js-plotly-plot");
    const chartVisible = chart && chart.getClientRects().length > 0;
    const warn = [...document.querySelectorAll('[data-testid="stAlert"]')].some((el) => el.getClientRects().length > 0 && /start is after its end/i.test(el.textContent || ""));
    return !chartVisible && warn;
  }, { timeout: STEP_TIMEOUT });
  observations.push({ u07ReversedWindow: { chartPresent: false, warning: true } });
  await fullShot(page, `${name}-step6-reversed-window`, shots);
  await setPairWindow(page, "(full range)", "(full range)", observations, "window-reset");
  await waitResearchScatter(page, PINS.u07.phillipsCount, "window-reset");
  steps.push("reversed-window-honest-state+reset");

  // Step 7: mobile 390x844 — Research lab Phillips renders, no horizontal overflow.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const mobChart = await extractResearchChart(page);
  if (mobChart.traces.filter(isScatterTrace).reduce((s, t) => s + t.x.length, 0) !== PINS.u07.phillipsCount) throw new Error(`mobile Phillips scatter point count != ${PINS.u07.phillipsCount}`);
  const overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u07 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile Research lab");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ u07MobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-research-lab-no-overflow");

  // Step 8: revisit all tabs; briefing inspected only (no paid generation).
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations, { checkSummary: true });
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations);
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  observations.push({ u07TotalApiRequests: apiRequests });
  steps.push("all-tabs-revisited-briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u07-research-lab",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// U08 changed-flow session on real data: the descriptive regression panel +
// editable historical windows on the U07 Phillips sample. The full fit + 95%
// slope interval agree with an INDEPENDENT reference (raw-sums OLS + published
// t, AND the documented numpy pins) within the contract tolerance; the fitted
// line is ONE additive line trace (the U07 markers + zero shapes are UNCHANGED);
// windows report ACTUAL coverage; a window-year edit recomputes with ZERO extra
// API requests; a cross-section gives an honest window-unavailable state while
// the fit still renders; mobile; all tabs revisited; briefing inspected only (NO
// paid generation). NO causal claim; undefined estimates labeled, never
// fabricated; significance is never inferred from slope differences alone.
async function runU08Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let apiRequests = 0;
  page.on("request", (r) => { if (r.url().includes("/observations")) apiRequests += 1; });

  log(`session ${name} (u08-regression): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: Research lab default Phillips -> the regression panel. Summary FIRST
  // (component-free, embeds the preamble + the estimator/assumptions/policy
  // disclosure + the no-causal caveat). The fit table equals BOTH independent
  // references; the scatter markers are unchanged and the fit line is additive.
  await clickTab(page, RESEARCH_TAB, `${name}-research-default`, shots, observations, { checkSummary: true });
  const expPhillips = await pairExpectation({ xIndicator: "unemployment_rate", yIndicator: "cpi_inflation", mode: "time_series", lagSteps: 0, xTransform: "level", yTransform: "level", aggregation: null, countries: ["USA"] });
  if (expPhillips.count !== PINS.u07.phillipsCount) throw new Error(`independent Phillips expectation ${expPhillips.count} != pinned ${PINS.u07.phillipsCount}`);
  await waitResearchScatter(page, PINS.u07.phillipsCount, "u08-phillips-default");
  const regMd = await page.locator('[data-testid="stMarkdownContainer"]:visible')
    .filter({ hasText: SUMMARY_PREAMBLE }).filter({ hasText: "descriptive OLS fit" }).first().innerText();
  if (!regMd.includes(SUMMARY_PREAMBLE)) throw new Error("regression summary does not embed the preamble");
  for (const needle of [`${PINS.u07.phillipsCount} pairs`, "status ok", "Covariance estimator", "Assumptions", "Sample policy", "No causal claim"]) {
    if (!regMd.includes(needle)) throw new Error(`regression summary missing "${needle}": ${normText(regMd).slice(0, 200)}`);
  }
  const caps = await visibleCaptions(page);
  for (const note of [REGRESSION_NOTE, NO_CAUSAL_NOTE]) {
    if (!caps.some((t) => normText(t) === note)) throw new Error(`regression caption missing: ${note.slice(0, 60)}`);
  }
  if (!caps.some((t) => normText(t).includes("Sample covariance") && normText(t).includes("(n-1)"))) throw new Error("covariance-estimator caption missing");
  if (!caps.some((t) => normText(t).includes("Classical linear model"))) throw new Error("OLS-assumptions caption missing");
  if (!caps.some((t) => normText(t).includes("missing legs are excluded"))) throw new Error("sample-policy caption missing");
  const regLower = normText(regMd).toLowerCase();
  for (const bad of ["causes", "causal effect identified", "proves that", "drives"]) {
    if (regLower.includes(bad)) throw new Error(`regression summary makes a causal claim: "${bad}"`);
  }
  const xs = expPhillips.pairs.map((p) => p.x_value), ys = expPhillips.pairs.map((p) => p.y_value);
  const refFull = jsOls(xs, ys);
  const fitGrid = await readGridByHeaders(page, FIT_TABLE_HEADERS, "u08-fit-table");
  if (fitGrid.rows.length !== 1) throw new Error(`fit table rows ${fitGrid.rows.length} != 1`);
  const fr = fitGrid.rows[0];
  const fitCell = { n: Number(fr[0]), slope: parseFloat(fr[1]), intercept: parseFloat(fr[2]), r: parseFloat(fr[3]), r2: parseFloat(fr[4]), se: parseFloat(fr[5]), ciLow: parseFloat(fr[6]), ciHigh: parseFloat(fr[7]), df: Number(fr[8]), status: fr[9] };
  if (fitCell.n !== U08_REAL_FULL.n || fitCell.df !== U08_REAL_FULL.df || fitCell.status !== U08_REAL_FULL.status) throw new Error(`fit table n/df/status ${JSON.stringify(fitCell)} != ${U08_REAL_FULL.n}/${U08_REAL_FULL.df}/${U08_REAL_FULL.status}`);
  for (const [k, tol] of [["slope", U08_TOL], ["intercept", U08_TOL], ["r", U08_TOL], ["r2", U08_TOL], ["se", U08_TOL], ["ciLow", U08_TOL_CI], ["ciHigh", U08_TOL_CI]]) {
    if (!closeEnough(fitCell[k], refFull[k], tol)) throw new Error(`fit ${k} ${fitCell[k]} != independent JS OLS ${refFull[k]} (tol ${tol})`);
    if (!closeEnough(fitCell[k], U08_REAL_FULL[k], tol)) throw new Error(`fit ${k} ${fitCell[k]} != documented numpy pin ${U08_REAL_FULL[k]} (tol ${tol})`);
  }
  observations.push({ u08FullFit: { ...fitCell, jsOls: refFull, pin: U08_REAL_FULL } });
  const chart1 = await extractResearchChart(page);
  const visible1 = assertScatterIdentity(chart1, expPhillips, "u08-phillips-default", observations);
  assertFitLine(chart1, refFull, xs, "u08-phillips-default", observations);
  if (visible1 !== PINS.u07.phillipsCount) throw new Error(`u08 Phillips visible markers ${visible1} != ${PINS.u07.phillipsCount}`);
  await chartShot(page, "research-lab-chart", `${name}-step1-phillips-fitline`, shots);
  await fullShot(page, `${name}-step1-regression`, shots);
  steps.push("phillips-regression-fit+interval+additive-fitline");

  // Step 2: three editable windows; ACTUAL coverage (may be narrower than
  // nominal); each fit equals the independent JS OLS on its Y-year subset AND
  // the documented numpy pin. The real Phillips slope SIGN FLIPS across windows
  // (+0.156 / -0.077 / -0.901) — the structural change WINDOW_NOTE cautions about.
  const winGrid = await readGridByHeaders(page, WINDOW_TABLE_HEADERS, "u08-window-table");
  if (winGrid.rows.length !== U08_REAL_WINDOWS.length) throw new Error(`window table rows ${winGrid.rows.length} != ${U08_REAL_WINDOWS.length}`);
  if (!caps.some((t) => normText(t) === WINDOW_NOTE) && !(await visibleCaptions(page)).some((t) => normText(t) === WINDOW_NOTE)) throw new Error("WINDOW_NOTE caption missing");
  const winSummaryMd = await page.locator('[data-testid="stMarkdownContainer"]:visible')
    .filter({ hasText: SUMMARY_PREAMBLE }).filter({ hasText: "Window comparison" }).first().innerText();
  if (!winSummaryMd.includes("membership by the Y observation")) throw new Error("window summary does not name the Y-year membership rule");
  for (let i = 0; i < U08_REAL_WINDOWS.length; i++) {
    const row = winGrid.rows[i], pin = U08_REAL_WINDOWS[i];
    const cell = { label: row[0], nominal: row[1], coverage: row[2], n: Number(row[3]), slope: parseFloat(row[4]), ciLow: parseFloat(row[5]), ciHigh: parseFloat(row[6]), r2: parseFloat(row[7]), status: row[8] };
    if (cell.label !== pin.label) throw new Error(`window ${i} label "${cell.label}" != "${pin.label}"`);
    if (cell.coverage !== pin.coverage) throw new Error(`window ${i} actual coverage "${cell.coverage}" != "${pin.coverage}"`);
    if (cell.n !== pin.n || cell.status !== pin.status) throw new Error(`window ${i} n/status ${cell.n}/${cell.status} != ${pin.n}/${pin.status}`);
    const sub = windowSubset(expPhillips.pairs, Number(pin.label.slice(0, 4)), Number(pin.label.slice(5)));
    const wref = jsOls(sub.map((p) => p.x_value), sub.map((p) => p.y_value));
    if (wref.n !== pin.n) throw new Error(`window ${i} independent membership ${wref.n} != ${pin.n}`);
    for (const [k, tol] of [["slope", U08_TOL], ["ciLow", U08_TOL_CI], ["ciHigh", U08_TOL_CI], ["r2", U08_TOL]]) {
      if (!closeEnough(cell[k], wref[k], tol)) throw new Error(`window ${i} ${k} ${cell[k]} != independent JS OLS ${wref[k]}`);
      if (!closeEnough(cell[k], pin[k], tol)) throw new Error(`window ${i} ${k} ${cell[k]} != documented numpy pin ${pin[k]}`);
    }
    observations.push({ u08Window: { ...cell, jsOls: wref, pin } });
  }
  if (!(U08_REAL_WINDOWS[0].slope > 0 && U08_REAL_WINDOWS[2].slope < 0)) throw new Error("expected the documented Phillips slope sign flip across windows");
  await fullShot(page, `${name}-step2-windows`, shots);
  steps.push("three-windows-actual-coverage-independent-fits+sign-flip-caution");

  // Step 3: edit window 3 start 2020 -> 2021: PURE client-side recompute, ZERO
  // extra /observations requests (cache neutrality, the U06/U07 pattern).
  const reqBeforeEdit = apiRequests;
  const editStart = PINS.u08.windowEdit.startYear;
  const editEnd = Number(PINS.u08.windowEdit.label.slice(5));
  await setWindowYear(page, "research-lab-window-2-start", editStart, observations, "u08-window-edit");
  const winGrid2 = await readGridByHeaders(page, WINDOW_TABLE_HEADERS, "u08-window-edit");
  const editRow = winGrid2.rows.find((r) => r[0] === PINS.u08.windowEdit.label);
  if (!editRow) throw new Error(`edited window ${PINS.u08.windowEdit.label} not found in the window table`);
  const sub21 = windowSubset(expPhillips.pairs, editStart, editEnd);
  const ref21 = jsOls(sub21.map((p) => p.x_value), sub21.map((p) => p.y_value));
  if (Number(editRow[3]) !== PINS.u08.windowEdit.n || ref21.n !== PINS.u08.windowEdit.n) throw new Error(`edited window n ${editRow[3]}/${ref21.n} != ${PINS.u08.windowEdit.n}`);
  if (editRow[8] !== "ok") throw new Error(`edited window status "${editRow[8]}" != ok`);
  if (editRow[2] !== PINS.u08.windowEdit.label) throw new Error(`edited window actual coverage "${editRow[2]}" != ${PINS.u08.windowEdit.label}`);
  if (!closeEnough(parseFloat(editRow[4]), ref21.slope, U08_TOL)) throw new Error("edited window slope != independent JS OLS");
  if (apiRequests !== reqBeforeEdit) throw new Error(`window-year edit cost ${apiRequests - reqBeforeEdit} extra API requests (must be cache-neutral)`);
  observations.push({ u08WindowEdit: { label: PINS.u08.windowEdit.label, n: Number(editRow[3]), coverage: editRow[2], slope: parseFloat(editRow[4]), jsOls: ref21, extraApiRequests: apiRequests - reqBeforeEdit } });
  steps.push("window-year-edit-recomputes-cache-neutral");
  await setWindowYear(page, "research-lab-window-2-start", PINS.u08.window3Start, observations, "u08-window-restore");
  await readGridByHeaders(page, WINDOW_TABLE_HEADERS, "u08-window-restore");

  // Step 4: regression CSV export — pinned 15-column header, 1 full + 3 window
  // rows, full precision; the full-row slope agrees with the independent fit.
  const csv = await captureRegressionCsv(page, "u08-regression-export");
  if (csv.suggested !== "macropulse-regression-unemployment_rate-cpi_inflation.csv") throw new Error(`regression CSV filename ${csv.suggested} incorrect`);
  if (csv.dataRows !== 1 + U08_REAL_WINDOWS.length) throw new Error(`regression CSV data rows ${csv.dataRows} != ${1 + U08_REAL_WINDOWS.length} (full + ${U08_REAL_WINDOWS.length} windows)`);
  if (!csv.lines[1].startsWith("full,")) throw new Error("regression CSV first data row is not the full-sample row");
  const fullCells = csv.lines[1].split(",");
  if (fullCells[3] !== "ok") throw new Error("regression CSV full-row status != ok");
  if (!closeEnough(parseFloat(fullCells[4]), refFull.slope, U08_TOL)) throw new Error("regression CSV full-row slope != independent fit");
  observations.push({ u08RegressionCsv: { suggested: csv.suggested, dataRows: csv.dataRows, header: REGRESSION_CSV_HEADER, fullSlope: parseFloat(fullCells[4]) } });
  steps.push(`regression-csv-export-${1 + U08_REAL_WINDOWS.length}-rows-full-precision`);

  // Step 5: cross-section preset -> honest window-unavailable state (NO window
  // table); the descriptive fit table STILL renders (n=10) and the fit line is
  // still ONE additive trace. Restore Phillips afterwards.
  await pressPairPreset(page, "financial_inclusion", observations, "u08-fi");
  await waitResearchScatter(page, PINS.u07.fiCount, "u08-fi");
  const fiFitGrid = await readGridByHeaders(page, FIT_TABLE_HEADERS, "u08-fi-fit");
  if (Number(fiFitGrid.rows[0][0]) !== PINS.u07.fiCount || fiFitGrid.rows[0][9] !== "ok") throw new Error(`cross-section fit table n/status != ${PINS.u07.fiCount}/ok`);
  if ((await findGridByHeaders(page, WINDOW_TABLE_HEADERS)) !== null) throw new Error("window table persists in the cross-section unavailable state");
  const fiAlert = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!/Window comparison unavailable/i.test(fiAlert) || !/ANNUAL/i.test(fiAlert)) throw new Error("cross-section window-unavailable alert missing/incomplete");
  const fiCountries = PINS.registered;
  const expFi = await pairExpectation({ xIndicator: "internet_users_pct", yIndicator: "account_ownership_pct", mode: "cross_section", lagSteps: 0, xTransform: "level", yTransform: "level", aggregation: null, countries: fiCountries });
  const chartFi = await extractResearchChart(page);
  assertScatterIdentity(chartFi, expFi, "u08-fi", observations);
  const fiXs = expFi.pairs.map((p) => p.x_value);
  assertFitLine(chartFi, jsOls(fiXs, expFi.pairs.map((p) => p.y_value)), fiXs, "u08-fi", observations);
  observations.push({ u08CrossSectionWindowUnavailable: { fitN: PINS.u07.fiCount, windowTablePresent: false, alert: normText(fiAlert).slice(0, 160) } });
  await fullShot(page, `${name}-step5-cross-section-window-unavailable`, shots);
  steps.push("cross-section-window-unavailable-fit-still-renders");
  await pressPairPreset(page, "phillips", observations, "u08-phillips-restore");
  await waitResearchScatter(page, PINS.u07.phillipsCount, "u08-phillips-restore");

  // Step 6: mobile 390x844 — regression fit + window tables render, the fit line
  // survives, no horizontal overflow, no stException.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  await readGridByHeaders(page, FIT_TABLE_HEADERS, "u08-mobile-fit");
  await readGridByHeaders(page, WINDOW_TABLE_HEADERS, "u08-mobile-window");
  const mobChart = await extractResearchChart(page);
  if (mobChart.traces.filter(isScatterTrace).reduce((s, t) => s + t.x.length, 0) !== PINS.u07.phillipsCount) throw new Error(`mobile Phillips markers != ${PINS.u07.phillipsCount}`);
  if (mobChart.traces.filter((t) => t.mode === "lines").length !== 1) throw new Error("mobile fit-line trace missing");
  const overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u08 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile regression panel");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ u08MobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-regression-no-overflow");

  // Step 7: revisit all tabs; briefing inspected only (NO paid generation).
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations, { checkSummary: true });
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations);
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  observations.push({ u08TotalApiRequests: apiRequests });
  steps.push("all-tabs-revisited-briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u08-regression",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U09 helpers: provenance selectboxes, all-vintage fetch, revision chart/CSV -

// Drive a keyed Provenance selectbox (react-aria ComboBox, virtualized listbox).
// Mirrors selectIndicator's open-retry; falls back to type-to-filter when the
// target option is not in the rendered window. The selection assertion is the
// caller's (the grid/chart must reflect the new selection).
async function selectProvenance(page, key, matchText, scope) {
  const box = page.locator(`.st-key-${key} [role="combobox"]`).first();
  await box.waitFor({ timeout: STEP_TIMEOUT });
  const options = page.locator('[role="option"]');
  let opened = false;
  for (let attempt = 0; attempt < 6 && !opened; attempt++) {
    await box.click({ timeout: 10_000 });
    opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
  }
  if (!opened) throw new Error(`${scope}: provenance selectbox "${key}" did not open`);
  let target = options.filter({ hasText: matchText }).first();
  if (!(await target.isVisible().catch(() => false))) {
    await box.fill(matchText); // type-to-filter the virtualized listbox
    await page.waitForTimeout(700);
    target = options.filter({ hasText: matchText }).first();
  }
  await target.click({ timeout: 10_000 });
  await page.waitForTimeout(3000);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`${scope}: stException after provenance ${key}="${matchText}"`);
  log(`provenance ${key} -> ${matchText}`);
}

// Full-pagination ALL-vintage observations (latest_vintage omitted == the
// provenance fetch's vintage_mode="all"). Page 1 alone never proves coverage.
async function provObs(indicatorId, countryIso3) {
  const rows = []; let offset = 0;
  for (;;) {
    const q = new URLSearchParams({ indicator_id: indicatorId, country_iso3: countryIso3, limit: "500", offset: String(offset) });
    const res = await fetch(`${API_URL}/observations?${q}`, { signal: AbortSignal.timeout(30_000) });
    if (!res.ok) throw new Error(`API /observations(all) -> ${res.status} (${indicatorId}/${countryIso3})`);
    const total = Number(res.headers.get("x-total-count"));
    const pr = await res.json(); rows.push(...pr); offset += pr.length;
    if (!pr.length || (total && offset >= total) || (!total && pr.length < 500)) break;
  }
  return rows;
}

// Independently re-derive the revision expectation from the live API: group by
// (country, indicator, unit, period), count multi-vintage groups, and build the
// per-(indicator, vintage) coverage spans. This is the browser's OWN reference
// (it does not import the engine); the rendered grids must equal it.
function provExpectation(rows) {
  const groups = new Map();
  for (const r of rows) {
    const k = `${r.country_iso3}|${r.indicator_id}|${r.unit}|${r.period}`;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(r);
  }
  let nMulti = 0;
  for (const members of groups.values()) if (members.length > 1) nMulti += 1;
  const covMap = new Map();
  for (const r of rows) {
    const k = `${r.indicator_id}|${r.vintage}`;
    if (!covMap.has(k)) covMap.set(k, { indicator_id: r.indicator_id, vintage: r.vintage, periods: new Set() });
    covMap.get(k).periods.add(r.period);
  }
  const coverage = [...covMap.values()]
    .map((c) => ({ indicator_id: c.indicator_id, vintage: c.vintage, n_periods: c.periods.size, first_period: [...c.periods].sort()[0], last_period: [...c.periods].sort().slice(-1)[0] }))
    .sort((a, b) => (a.indicator_id + a.vintage < b.indicator_id + b.vintage ? -1 : 1));
  const vintages = [...new Set(rows.map((r) => r.vintage))].sort();
  return { rows: rows.length, groups: groups.size, nMulti, vintages, coverage };
}

// The revision bar is a NEW EXCLUDED chart type: NO display modes, NO episode
// bands, NO shapes. On real single-vintage data the figure is honestly EMPTY
// (no fabricated zero bars). Extract traces + shapes + the unavailable annotation.
async function extractRevisionChart(page) {
  const loc = page.locator(".st-key-provenance-revision-chart .js-plotly-plot").first();
  await loc.waitFor({ timeout: STEP_TIMEOUT });
  return loc.evaluate((el) => ({
    title: (el.layout && el.layout.title && el.layout.title.text) || "",
    yaxisTitle: (el.layout && el.layout.yaxis && el.layout.yaxis.title && el.layout.yaxis.title.text) || "",
    shapes: (el.layout && el.layout.shapes) || [],
    annotations: (el.layout && el.layout.annotations || []).map((a) => String(a.text || "")),
    traces: (el.data || []).map((t) => ({
      type: t.type, name: t.name, showlegend: t.showlegend,
      x: Array.from(t.x || []), y: Array.from(t.y || []),
      customdata: t.customdata ? Array.from(t.customdata, (r) => Array.from(r)) : null,
    })),
  }));
}

// Capture the revision CSV: exact 15-column header, one row PER VINTAGE POINT.
async function captureRevisionCsv(page, scope) {
  const btn = page.locator(".st-key-provenance-revision-export button").first();
  await btn.waitFor({ timeout: STEP_TIMEOUT });
  const label = (await btn.innerText()).trim();
  if (label !== "Download revision CSV") throw new Error(`${scope}: revision export label "${label}" != "Download revision CSV"`);
  const [download] = await Promise.all([
    page.waitForEvent("download", { timeout: STEP_TIMEOUT }),
    btn.click(),
  ]);
  const suggested = download.suggestedFilename();
  const content = fs.readFileSync(await download.path(), "utf8");
  const lines = content.split(/\r\n/).filter((l) => l.length > 0);
  if (lines[0] !== REVISION_CSV_HEADER) throw new Error(`${scope}: revision CSV header != the pinned 15-column header`);
  return { suggested, dataRows: lines.length - 1, content, lines };
}

// U09 changed-flow session on REAL data, INDICATOR-SCOPED. cpi_inflation is a
// single-vintage series and gdp_real_growth has DISJOINT stored vintages
// (independently swept: evidence/U09/real-vintage-coverage.txt), so for THESE
// selections the browser verifies the HONEST UNAVAILABLE state (a single vintage
// is unavailable, never zero; the bar figure is empty) plus the gdp_real_growth
// DISJOINT-vintage VERIFIED ALTERNATIVE (separate stored coverage spans, never a
// fabricated chain). NOTE: the U14 GDPC1 pilot (gdp_real_level_usa, added later)
// DOES carry confirmed multi-vintage revisions — that CONFIRMED flow is exercised
// separately in runU14Session; these cpi/gdp assertions are unchanged by it.
// The synthetic +0.7 pp revision MATH is pinned in pytest (engine + views +
// AppTest), not here. The revision explorer is pure client-side over the SAME
// all-vintage obs the rows table fetched -> cache-neutral. Briefing NEVER clicked.
async function runU09Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let apiRequests = 0;
  page.on("request", (r) => { if (r.url().includes("/observations")) apiRequests += 1; });

  log(`session ${name} (u09-revision): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: Provenance tab -> USA / Consumer price inflation. The revision
  // explorer's dataset state is PINNED (PINS.u09.cpi): on the frozen-local DB
  // cpi is single-vintage (honest unavailable state: every history row
  // single_vintage / "unavailable (single vintage)", NEVER zero; EMPTY bar;
  // coverage-span alternative offered); a multi-vintage dataset pins the
  // per-period ok-chain expectations + the full bar identity instead. Either
  // way the descriptive + first-stored disclosures render and the summary is
  // preamble-FIRST. No assertion is skipped: gated UI is asserted PRESENT or
  // ABSENT exactly as the pins declare.
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance-default`, shots, observations, { checkSummary: true });
  await selectProvenance(page, "provenance-country", "USA", "u09-country");
  await selectProvenance(page, "provenance-indicator", "Consumer price inflation", "u09-cpi");
  const cpiRows = await provObs("cpi_inflation", "USA");
  const expCpi = provExpectation(cpiRows);
  if (expCpi.nMulti !== PINS.u09.cpi.nMulti) throw new Error(`real USA cpi has ${expCpi.nMulti} multi-vintage groups (expected ${PINS.u09.cpi.nMulti})`);
  if (expCpi.vintages.length !== PINS.u09.cpi.nVintages) throw new Error(`real USA cpi vintages ${JSON.stringify(expCpi.vintages)} != ${PINS.u09.cpi.nVintages}`);
  // Cross-check the pinned multi-vintage period set against the live API
  // (works on every dataset: the local default pins the EMPTY set).
  const cpiPerPeriod = new Map();
  for (const r of cpiRows) cpiPerPeriod.set(r.period, (cpiPerPeriod.get(r.period) || 0) + 1);
  const apiMultiPeriods = [...cpiPerPeriod.entries()].filter(([, n]) => n > 1).map(([p]) => p).sort();
  if (!sameJson(apiMultiPeriods, PINS.u09.cpi.multiPeriods))
    throw new Error(`USA cpi multi-vintage periods ${JSON.stringify(apiMultiPeriods)} != pinned ${JSON.stringify(PINS.u09.cpi.multiPeriods)}`);
  const revMd = await page.locator('[data-testid="stMarkdownContainer"]:visible')
    .filter({ hasText: SUMMARY_PREAMBLE }).filter({ hasText: "Revision explorer" }).first().innerText();
  if (!revMd.includes(SUMMARY_PREAMBLE)) throw new Error("revision summary does not embed the preamble");
  const revLower = normText(revMd).toLowerCase();
  for (const bad of ["causes", "causal effect identified", "proves that", "drives"]) {
    if (revLower.includes(bad)) throw new Error(`revision summary makes a causal claim: "${bad}"`);
  }
  const caps = await visibleCaptions(page);
  const capAll = caps.map(normText).join("\n");
  for (const needle of PINS.u09.cpi.disclosureNeedles) {
    if (!capAll.includes(needle)) throw new Error(`revision disclosure missing: "${needle}"`);
  }
  // Multi-vintage state: the summary names the ok-chain count and the bar/
  // history captions name the plotted/unavailable split (needles are pins;
  // null/[] = not applicable on the single-vintage default).
  if (PINS.u09.cpi.summaryOkNeedle !== null && !revMd.includes(PINS.u09.cpi.summaryOkNeedle))
    throw new Error(`revision summary does not name the comparable-revision chains: "${PINS.u09.cpi.summaryOkNeedle}"`);
  for (const needle of PINS.u09.cpi.barCaptionNeedles) {
    if (!capAll.includes(needle)) throw new Error(`revision bar caption missing: "${needle}"`);
  }
  if (PINS.u09.cpi.historyCaptionNeedle !== null && !capAll.includes(PINS.u09.cpi.historyCaptionNeedle))
    throw new Error(`revision history caption missing: "${PINS.u09.cpi.historyCaptionNeedle}"`);
  const alerts = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (PINS.u09.cpi.noMultivintageAlert !== null) {
    if (!alerts.includes(PINS.u09.cpi.noMultivintageAlert)) throw new Error("NO_MULTIVINTAGE_NOTE alert missing");
  } else if (alerts.includes(NO_MULTIVINTAGE_ALERT_TEXT)) {
    throw new Error("NO_MULTIVINTAGE_NOTE alert rendered despite multi-vintage chains");
  }
  const histGrid = await readGridByHeaders(page, REVISION_HISTORY_HEADERS, "u09-cpi-history");
  // The glide-data-grid accessibility tree VIRTUALIZES rows: a tall table (66
  // periods) only paints the visible window (~12 rows) at rest, so rows.length is
  // the visible subset, NOT the total. aria-rowcount is the grid's OWN authoritative
  // total (data rows + 1 header). The rendered row COUNT is verified against it; the
  // visible rows are spot-checked for the unavailable display; EVERY period's content
  // is verified comprehensively via the non-virtualized per-point CSV export (step 4).
  if (histGrid.ariaRowCount !== expCpi.groups + 1) throw new Error(`cpi history aria-rowcount ${histGrid.ariaRowCount} != independent groups ${expCpi.groups} + 1 header`);
  if (histGrid.rows.length === 0) throw new Error("cpi history grid painted no readable rows");
  for (const row of histGrid.rows) {
    // columns: Period,Unit,Vintages,FirstVintage,FirstValue,LatestVintage,LatestValue,Revision,Status,Source,SourceLink
    // Per-period expectation: pinned ok-chain rows override the single-vintage
    // default (on the frozen-local DB the override map is EMPTY, so every row
    // is checked against the exact original single-vintage constants).
    const expRow = PINS.u09.cpi.multiVintage[row[0]] || PINS.u09.cpi.singleVintage;
    if (row[2] !== expRow.vintages) throw new Error(`cpi history Vintages "${row[2]}" != ${expRow.vintages} (${row[0]})`);
    if (row[8] !== expRow.status) throw new Error(`cpi history Status "${row[8]}" != ${expRow.status} (${row[0]})`);
    if (row[7] !== expRow.revision) throw new Error(`cpi history Revision "${row[7]}" != ${expRow.revision} (${row[0]}) — exact pinned display`);
    if (expRow.status === "single_vintage" && (row[7] === "0 pp" || row[7] === "0")) throw new Error("cpi single-vintage revision rendered as ZERO (forbidden)");
    if (!String(row[10]).includes("://")) throw new Error(`cpi history Source link not retained: "${row[10]}"`);
  }
  const chart1 = await extractRevisionChart(page);
  if (chart1.shapes.length !== 0) throw new Error(`revision bar carries shapes (${chart1.shapes.length}) — excluded type`);
  if (chart1.traces.length !== PINS.u09.cpi.bar.traces) throw new Error(`revision bar traces ${chart1.traces.length} != pinned ${PINS.u09.cpi.bar.traces} (single-vintage: EMPTY, no fabricated zero bars; multi-vintage: ONE bar trace of ok deltas)`);
  if (PINS.u09.cpi.bar.traces > 0) {
    // Multi-vintage state: the FULL bar identity against independently
    // computed pins (x periods ascending, y raw deltas, 4-column customdata
    // period/repr(delta)/status/source) - an equally strong check, not a skip.
    const bt = chart1.traces[0];
    if (bt.type !== "bar") throw new Error(`revision bar trace type "${bt.type}" != bar`);
    if (bt.showlegend !== false) throw new Error("revision bar trace must be legend-free (one trace over periods)");
    if (!sameJson(bt.x, PINS.u09.cpi.bar.x)) throw new Error(`revision bar x ${JSON.stringify(bt.x)} != pinned ok periods`);
    if (!sameJson(bt.y, PINS.u09.cpi.bar.y)) throw new Error("revision bar y != pinned raw deltas (never rounded/zero-filled)");
    if (!sameJson(bt.customdata, PINS.u09.cpi.bar.customdata)) throw new Error("revision bar customdata != pinned period/repr(delta)/status/source audit");
  }
  let cpiCoverageRows = 0;
  if (PINS.u09.cpi.coverageVisible) {
    const covGrid = await readGridByHeaders(page, VINTAGE_COVERAGE_HEADERS, "u09-cpi-coverage");
    if (covGrid.rows.length !== expCpi.coverage.length) throw new Error(`cpi coverage rows ${covGrid.rows.length} != ${expCpi.coverage.length}`);
    const covRow = covGrid.rows[0];
    if (covRow[0] !== "cpi_inflation" || covRow[1] !== expCpi.vintages[0] || Number(covRow[2]) !== expCpi.coverage[0].n_periods) throw new Error(`cpi coverage span ${JSON.stringify(covRow)} != independent ${JSON.stringify(expCpi.coverage[0])}`);
    cpiCoverageRows = covGrid.rows.length;
  } else if ((await findGridByHeaders(page, VINTAGE_COVERAGE_HEADERS)) !== null) {
    throw new Error("vintage-coverage alternative rendered despite multi-vintage chains (gated UI must be absent)");
  }
  observations.push({ u09CpiUnavailable: { groups: expCpi.groups, vintages: expCpi.vintages, nMulti: expCpi.nMulti, historyAriaRowCount: histGrid.ariaRowCount, historyVisibleRows: histGrid.rows.length, barTraces: chart1.traces.length, coverageRows: cpiCoverageRows } });
  await chartShot(page, "provenance-revision-chart", `${name}-step1-cpi-revision-bar-empty`, shots);
  await fullShot(page, `${name}-step1-cpi-unavailable`, shots);
  steps.push(PINS.u09.cpi.step1Name);

  // Step 2: USA / Real GDP growth — the two DISJOINT vintages are offered as
  // separate stored coverage spans (the verified alternative), NEVER merged into
  // a revision chain: every period stays single vintage, the bar stays empty.
  await selectProvenance(page, "provenance-indicator", "Real GDP growth", "u09-gdp");
  const expGdp = provExpectation(await provObs("gdp_real_growth", "USA"));
  if (expGdp.nMulti !== PINS.u09.gdp.nMulti) throw new Error(`real USA gdp has ${expGdp.nMulti} multi-vintage groups (expected ${PINS.u09.gdp.nMulti} — disjoint)`);
  if (expGdp.vintages.length !== PINS.u09.gdp.nVintages) throw new Error(`real USA gdp vintages ${JSON.stringify(expGdp.vintages)} != ${PINS.u09.gdp.nVintages} disjoint`);
  const gdpHist = await readGridByHeaders(page, REVISION_HISTORY_HEADERS, "u09-gdp-history");
  // aria-rowcount is the authoritative total (rows virtualize; see step 1). Every
  // period stays single vintage even though two disjoint vintages exist overall.
  if (gdpHist.ariaRowCount !== expGdp.groups + 1) throw new Error(`gdp history aria-rowcount ${gdpHist.ariaRowCount} != ${expGdp.groups} + 1 header`);
  if (gdpHist.rows.length === 0) throw new Error("gdp history grid painted no readable rows");
  for (const row of gdpHist.rows) {
    const expRow = PINS.u09.gdp.multiVintage[row[0]] || PINS.u09.gdp.singleVintage;
    if (row[8] !== expRow.status) throw new Error(`gdp history Status "${row[8]}" != ${expRow.status} (no fabricated chain)`);
    if (row[7] !== expRow.revision) throw new Error(`gdp history Revision "${row[7]}" != ${expRow.revision}`);
  }
  const gdpChart = await extractRevisionChart(page);
  if (gdpChart.traces.length !== PINS.u09.gdp.bar.traces) throw new Error(`gdp revision bar traces ${gdpChart.traces.length} != pinned ${PINS.u09.gdp.bar.traces} (disjoint vintages: EMPTY, never a fabricated chain)`);
  if (PINS.u09.gdp.bar.traces > 0) {
    const gt = gdpChart.traces[0];
    if (gt.type !== "bar") throw new Error(`gdp revision bar trace type "${gt.type}" != bar`);
    if (gt.showlegend !== false) throw new Error("gdp revision bar trace must be legend-free");
    if (!sameJson(gt.x, PINS.u09.gdp.bar.x)) throw new Error("gdp revision bar x != pinned ok periods");
    if (!sameJson(gt.y, PINS.u09.gdp.bar.y)) throw new Error("gdp revision bar y != pinned raw deltas");
    if (!sameJson(gt.customdata, PINS.u09.gdp.bar.customdata)) throw new Error("gdp revision bar customdata != pinned audit");
  }
  if (PINS.u09.gdp.coverageVisible) {
    const gdpCov = await readGridByHeaders(page, VINTAGE_COVERAGE_HEADERS, "u09-gdp-coverage");
    if (gdpCov.rows.length !== expGdp.coverage.length) throw new Error(`gdp coverage rows ${gdpCov.rows.length} != ${expGdp.coverage.length} disjoint spans`);
    for (let i = 0; i < expGdp.coverage.length; i++) {
      const pin = expGdp.coverage[i], row = gdpCov.rows[i];
      if (row[0] !== pin.indicator_id || row[1] !== pin.vintage || Number(row[2]) !== pin.n_periods || row[3] !== pin.first_period || row[4] !== pin.last_period)
        throw new Error(`gdp coverage span ${i} ${JSON.stringify(row)} != independent ${JSON.stringify(pin)}`);
    }
    const gdpCaps = (await visibleCaptions(page)).map(normText).join("\n");
    if (!gdpCaps.includes("disjoint") || !gdpCaps.includes("verified alternative")) throw new Error("gdp disjoint-vintage verified-alternative explanation missing");
  } else if ((await findGridByHeaders(page, VINTAGE_COVERAGE_HEADERS)) !== null) {
    throw new Error("gdp vintage-coverage alternative rendered despite multi-vintage chains (gated UI must be absent)");
  }
  observations.push({ u09GdpDisjointAlternative: { vintages: expGdp.vintages, groups: expGdp.groups, coverage: expGdp.coverage, barTraces: gdpChart.traces.length } });
  await fullShot(page, `${name}-step2-gdp-disjoint-alternative`, shots);
  steps.push("gdp-disjoint-vintages-verified-alternative-no-fabricated-chain");

  // Step 3: cache neutrality — revisiting the SAME cpi selection is a cache hit:
  // the revision explorer is pure client-side over the shared all-vintage fetch,
  // so re-selecting cpi costs ZERO extra /observations requests.
  const reqBeforeRevisit = apiRequests;
  await selectProvenance(page, "provenance-indicator", "Consumer price inflation", "u09-cpi-revisit");
  await readGridByHeaders(page, REVISION_HISTORY_HEADERS, "u09-cpi-revisit");
  if (apiRequests !== reqBeforeRevisit) throw new Error(`cpi revisit cost ${apiRequests - reqBeforeRevisit} extra API requests (revision explorer must be cache-neutral)`);
  observations.push({ u09CacheNeutrality: { extraApiRequests: apiRequests - reqBeforeRevisit } });
  steps.push("cpi-revisit-cache-neutral-zero-extra-requests");

  // Step 4: revision CSV export — pinned 15-column header, one row PER VINTAGE
  // POINT. Per-period pinned expectations: single-vintage rows carry n_vintages
  // "1" and an EMPTY revision_delta (unavailable, never a fabricated 0); pinned
  // ok-chain rows carry their exact n_vintages and repr(delta) (a genuine zero
  // revision is "0.0", never blanked).
  const csv = await captureRevisionCsv(page, "u09-revision-export");
  if (csv.suggested !== "macropulse-revisions-cpi_inflation-USA.csv") throw new Error(`revision CSV filename ${csv.suggested} incorrect`);
  if (csv.dataRows !== expCpi.rows) throw new Error(`revision CSV data rows ${csv.dataRows} != independent all-vintage rows ${expCpi.rows}`);
  // The CSV is the NON-virtualized full audit: verify EVERY period's content here
  // (the grid accessibility tree virtualizes rows, so the grid count is checked via
  // aria-rowcount and the visible rows spot-checked; the CSV proves every row).
  const expPeriods = new Set((await provObs("cpi_inflation", "USA")).map((r) => r.period));
  const csvPeriods = new Set();
  for (const line of csv.lines.slice(1)) {
    const f = line.split(",");
    if (f[0] !== "USA" || f[1] !== "cpi_inflation") throw new Error(`revision CSV row scope "${f[0]}/${f[1]}" != USA/cpi_inflation`);
    const expRow = PINS.u09.cpi.multiVintage[f[3]] || PINS.u09.cpi.singleVintage;
    if (f[13] !== expRow.vintages) throw new Error(`revision CSV n_vintages "${f[13]}" != ${expRow.vintages} (${f[3]})`);
    if (f[14] !== expRow.deltaRepr) throw new Error(`revision CSV revision_delta "${f[14]}" != pinned "${expRow.deltaRepr}" (${f[3]}, ${expRow.status})`);
    csvPeriods.add(f[3]);
  }
  if (csvPeriods.size !== expPeriods.size || [...expPeriods].some((p) => !csvPeriods.has(p))) throw new Error(`revision CSV periods (${csvPeriods.size}) != independent API periods (${expPeriods.size}) — every period must be exported once`);
  observations.push({ u09RevisionCsv: { suggested: csv.suggested, dataRows: csv.dataRows, distinctPeriods: csvPeriods.size, header: REVISION_CSV_HEADER } });
  steps.push(PINS.u09.cpi.step4Name);

  // Step 5: mobile 390x844 — history grid renders, the coverage alternative
  // renders ONLY in the pinned single-vintage state (else its absence is
  // asserted), the bar keeps its pinned trace count, no horizontal overflow,
  // no stException.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  await readGridByHeaders(page, REVISION_HISTORY_HEADERS, "u09-mobile-history");
  if (PINS.u09.cpi.coverageVisible) {
    await readGridByHeaders(page, VINTAGE_COVERAGE_HEADERS, "u09-mobile-coverage");
  } else if ((await findGridByHeaders(page, VINTAGE_COVERAGE_HEADERS)) !== null) {
    throw new Error("mobile vintage-coverage alternative rendered despite multi-vintage chains");
  }
  const mobChart = await extractRevisionChart(page);
  if (mobChart.traces.length !== PINS.u09.cpi.bar.traces) throw new Error(`mobile revision bar traces ${mobChart.traces.length} != pinned ${PINS.u09.cpi.bar.traces}`);
  const overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u09 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile revision panel");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ u09MobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-revision-no-overflow");

  // Step 6: revisit all tabs; briefing inspected only (NO paid generation).
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations, { checkSummary: true });
  await clickTab(page, RESEARCH_TAB, `${name}-research`, shots, observations, { checkSummary: true });
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  observations.push({ u09TotalApiRequests: apiRequests });
  steps.push("all-tabs-revisited-briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u09-revision",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U10 helpers: replay mode/cutoff controls, independent reference, chart/CSV -

// Independently re-derive the replay expectation from the live API: a stored
// vintage has a CONFIRMED public release ONLY when release_time is a genuine
// publication timestamp DISTINCT from retrieval_time (equal -> ingestion proxy ->
// unverifiable). This is the browser's OWN reference (it does not import the
// engine). On the verified real data release_time == retrieval_time for EVERY row,
// so confirmedCount is 0 and the archive is UNAVAILABLE — nothing is fabricated.
function replayExpectation(rows) {
  const groups = new Map();
  let confirmedCount = 0;
  for (const r of rows) {
    const k = `${r.country_iso3}|${r.indicator_id}|${r.unit}|${r.period}`;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(r);
    const rel = Date.parse(r.release_time);
    const ret = Date.parse(r.retrieval_time);
    if (Number.isFinite(rel) && Number.isFinite(ret) && rel !== ret) confirmedCount += 1;
  }
  const archiveState = confirmedCount === 0 ? "unavailable" : "available-or-incomplete";
  return { rows: rows.length, groups: groups.size, confirmedCount, archiveState };
}

// Drive the keyed "Replay mode" radio (st-key-replay-mode). The exact option
// set/order is asserted and the selection must land (checked input).
async function setReplayMode(page, label, scope) {
  const group = page.locator(".st-key-replay-mode").first();
  await group.waitFor({ timeout: STEP_TIMEOUT });
  const opts = group.locator('[data-testid="stRadioOption"]');
  const texts = await opts.evaluateAll((els) => els.map((el) => (el.textContent || "").trim()));
  if (!sameJson(texts, REPLAY_MODE_OPTIONS))
    throw new Error(`${scope}: replay-mode options ${JSON.stringify(texts)} != ${JSON.stringify(REPLAY_MODE_OPTIONS)}`);
  await opts.nth(REPLAY_MODE_OPTIONS.indexOf(label)).click();
  await page.waitForFunction((lbl) => {
    const els = [...document.querySelectorAll('.st-key-replay-mode [data-testid="stRadioOption"]')];
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit && (hit.textContent || "").trim() === lbl;
  }, label, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1500);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`${scope}: stException after replay mode "${label}"`);
  log(`replay mode -> ${label} (${scope})`);
}

// Drive the keyed historical-cutoff date_input (native input[type=date],
// st-key-replay-cutoff). SEPARATE from the sidebar freshness as-of date. The
// native input is visually hidden (bbox -1,-1): fill() focuses it programmatically
// and sets the value, but Streamlit commits ONLY on a GENUINE user-activation blur
// (a real mouse click). Enter / Tab / programmatic el.blur() / dispatched
// input+change events do NOT fire the trusted native change event (verified by
// probe). So: fill, then real-click the neutral "Historical replay" heading (main
// area, right of the sidebar) to blur the input and commit, then wait until the
// replay chart title carries the new cutoff (the commit landed). The replay is a
// pure client-side filter (no extra fetch).
async function setReplayCutoff(page, isoDate, scope) {
  const input = page.locator(".st-key-replay-cutoff input").first();
  await input.waitFor({ timeout: STEP_TIMEOUT });
  await input.scrollIntoViewIfNeeded();
  await input.fill(isoDate);
  const heading = page.getByRole("heading", { name: /Historical replay/ }).first();
  await heading.scrollIntoViewIfNeeded();
  await heading.click();
  await page.waitForFunction((d) => {
    const el = document.querySelector(".st-key-provenance-replay-chart .js-plotly-plot");
    const t = el && el.layout && el.layout.title ? el.layout.title.text : "";
    return t.includes(d);
  }, isoDate, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(800);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`${scope}: stException after cutoff ${isoDate}`);
  log(`replay cutoff -> ${isoDate} (${scope})`);
}

// The replay chart REUSES the frozen line_chart (scatter). On real data with no
// confirmed releases it is honestly EMPTY (no fabricated series). The cutoff
// travels in the title so the replay context is visible in the chart.
async function extractReplayChart(page) {
  const loc = page.locator(".st-key-provenance-replay-chart .js-plotly-plot").first();
  await loc.waitFor({ timeout: STEP_TIMEOUT });
  return loc.evaluate((el) => ({
    title: (el.layout && el.layout.title && el.layout.title.text) || "",
    shapes: (el.layout && el.layout.shapes) || [],
    traces: (el.data || []).map((t) => ({
      type: t.type, mode: t.mode, name: t.name,
      x: Array.from(t.x || []), y: Array.from(t.y || []),
    })),
  }));
}

// Capture the replay CSV: exact 19-column header, one row PER GROUP, with the
// replay_mode/replay_cutoff context on every row.
async function captureReplayCsv(page, scope) {
  const btn = page.locator(".st-key-provenance-replay-export button").first();
  await btn.waitFor({ timeout: STEP_TIMEOUT });
  const label = (await btn.innerText()).trim();
  if (label !== "Download replay CSV") throw new Error(`${scope}: replay export label "${label}" != "Download replay CSV"`);
  const [download] = await Promise.all([
    page.waitForEvent("download", { timeout: STEP_TIMEOUT }),
    btn.click(),
  ]);
  const suggested = download.suggestedFilename();
  const content = fs.readFileSync(await download.path(), "utf8");
  const lines = content.split(/\r\n/).filter((l) => l.length > 0);
  if (lines[0] !== REPLAY_CSV_HEADER) throw new Error(`${scope}: replay CSV header != the pinned 19-column header`);
  return { suggested, dataRows: lines.length - 1, content, lines };
}

// U10 changed-flow session on REAL data, INDICATOR-SCOPED. cpi_inflation and the
// headline latest-releases panel series (gdp_real_growth, cpi_inflation,
// unemployment_rate, policy_rate) have NO confirmed public release dates
// (release_time == retrieval_time; release_calendar unpopulated for them —
// evidence/U10/real-release-coverage.txt), so for THESE selections the browser
// verifies the HONEST UNAVAILABLE history state in BOTH latest and historical-cutoff modes
// (every period unverifiable + excluded + reported; the replay chart is empty),
// the Overview latest-releases panel (stored snapshot distinct from public
// availability, every series unavailable), the cutoff control (separate from
// freshness, cache-neutral) and the replay CSV export. The synthetic
// Jan/Feb-10/Mar-15 look-ahead-prevention MATH is pinned in pytest (engine + views
// + AppTest), not here. NOTE: the U14 GDPC1 pilot (gdp_real_level_usa, NOT a headline
// series) DOES carry confirmed release-53 dates — that CONFIRMED replay flow is
// exercised separately in runU14Session; the headline panel stays unavailable.
// Briefing NEVER clicked.
async function runU10Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let apiRequests = 0;
  page.on("request", (r) => { if (r.url().includes("/observations")) apiRequests += 1; });

  log(`session ${name} (u10-replay): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: Provenance -> USA / Consumer price inflation. The historical-replay
  // panel renders the honest UNAVAILABLE state in default latest mode: every
  // history row no_confirmed_release / confirmed release "unavailable" (NEVER a
  // fabricated date), the replay chart is EMPTY, every period is named in the
  // exclusions report, and the descriptive + UTC-timezone disclosures render.
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance-default`, shots, observations, { checkSummary: true });
  await selectProvenance(page, "provenance-country", "USA", "u10-country");
  await selectProvenance(page, "provenance-indicator", "Consumer price inflation", "u10-cpi");
  const exp = replayExpectation(await provObs("cpi_inflation", "USA"));
  if (exp.confirmedCount !== PINS.u10.cpiConfirmedCount) throw new Error(`real USA cpi has ${exp.confirmedCount} confirmed releases (expected ${PINS.u10.cpiConfirmedCount} — release_time is an ingestion proxy)`);
  if (exp.archiveState !== PINS.u10.archiveState) throw new Error(`real USA cpi archive "${exp.archiveState}" != ${PINS.u10.archiveState}`);
  const replayMd = await page.locator('[data-testid="stMarkdownContainer"]:visible')
    .filter({ hasText: SUMMARY_PREAMBLE }).filter({ hasText: "Historical replay" }).first().innerText();
  if (!replayMd.includes(SUMMARY_PREAMBLE)) throw new Error("replay summary does not embed the preamble");
  if (!normText(replayMd).includes(PINS.u10.archiveUnavailableNeedle)) throw new Error(`replay summary does not name the archive state: "${PINS.u10.archiveUnavailableNeedle}"`);
  const replayLower = normText(replayMd).toLowerCase();
  for (const bad of ["causes", "causal effect identified", "proves that", "drives"]) {
    if (replayLower.includes(bad)) throw new Error(`replay summary makes a causal claim: "${bad}"`);
  }
  const caps = (await visibleCaptions(page)).map(normText).join("\n");
  for (const needle of [
    "latest confirmed public release at or before the chosen UTC-day cutoff", // REPLAY_NOTE
    "Confirmed release timestamps are UTC; the cutoff is a UTC day (inclusive).", // REPLAY_TIMEZONE_NOTE
    "Latest mode: each period shows its latest confirmed public release", // REPLAY_LATEST_NOTE
    "A period with no confirmed public release date is unverifiable and excluded", // REPLAY_NO_RELEASE_NOTE
  ]) {
    if (!caps.includes(needle)) throw new Error(`replay disclosure missing: "${needle}"`);
  }
  const alerts = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!alerts.includes(PINS.u10.unavailableAlert)) throw new Error(`replay alert missing: "${PINS.u10.unavailableAlert}"`);
  const histGrid = await readGridByHeaders(page, REPLAY_HISTORY_HEADERS, "u10-cpi-history");
  // glide-data-grid virtualizes rows: aria-rowcount is the authoritative total
  // (data rows + 1 header); every period's content is proven via the CSV (step 5).
  if (histGrid.ariaRowCount !== exp.groups + 1) throw new Error(`cpi replay history aria-rowcount ${histGrid.ariaRowCount} != independent groups ${exp.groups} + 1 header`);
  if (histGrid.rows.length === 0) throw new Error("cpi replay history grid painted no readable rows");
  for (const row of histGrid.rows) {
    // cols: Period,Unit,SelectedVintage,SelectedValue,ConfirmedRelease,Status,ConfirmedReleases,AvailableAtCutoff,Source,SourceLink
    if (row[5] !== PINS.u10.historyStatus) throw new Error(`cpi replay Status "${row[5]}" != ${PINS.u10.historyStatus}`);
    if (row[4] !== PINS.u10.confirmedDisplay) throw new Error(`cpi replay Confirmed release "${row[4]}" != ${PINS.u10.confirmedDisplay} (never a fabricated date)`);
    if (row[6] !== PINS.u10.nConfirmed) throw new Error(`cpi replay Confirmed releases "${row[6]}" != ${PINS.u10.nConfirmed}`);
    if (row[7] !== PINS.u10.nAvailable) throw new Error(`cpi replay Available at cutoff "${row[7]}" != ${PINS.u10.nAvailable}`);
    if (!String(row[9]).includes("://")) throw new Error(`cpi replay Source link not retained: "${row[9]}"`);
  }
  const exclGrid = await readGridByHeaders(page, REPLAY_EXCLUSIONS_HEADERS, "u10-cpi-exclusions");
  if (exclGrid.ariaRowCount !== exp.groups + 1) throw new Error(`cpi exclusions aria-rowcount ${exclGrid.ariaRowCount} != ${exp.groups} + 1 header (every period excluded + reported)`);
  for (const row of exclGrid.rows) if (row[1] !== PINS.u10.historyStatus) throw new Error(`cpi exclusion Reason "${row[1]}" != ${PINS.u10.historyStatus}`);
  const chart1 = await extractReplayChart(page);
  if (chart1.shapes.length !== 0) throw new Error(`replay chart carries shapes (${chart1.shapes.length})`);
  if (chart1.traces.length !== PINS.u10.chartTraces) throw new Error(`replay chart traces ${chart1.traces.length} != pinned ${PINS.u10.chartTraces} (unavailable: EMPTY, no fabricated series)`);
  if (!normText(chart1.title).includes("Historical replay")) throw new Error(`replay chart title "${chart1.title}" missing "Historical replay"`);
  observations.push({ u10CpiUnavailable: { groups: exp.groups, confirmedCount: exp.confirmedCount, archiveState: exp.archiveState, historyAriaRowCount: histGrid.ariaRowCount, exclusionsAriaRowCount: exclGrid.ariaRowCount, chartTraces: chart1.traces.length } });
  await chartShot(page, "provenance-replay-chart", `${name}-step1-cpi-replay-chart-empty`, shots);
  await fullShot(page, `${name}-step1-cpi-unavailable`, shots);
  steps.push("cpi-replay-unavailable-not-fabricated-empty-chart+exclusions-reported");

  // Step 2: Overview latest-releases panel — ACTUAL confirmed release dates only;
  // every headline series reports public availability UNAVAILABLE (no confirmed
  // release date) while the latest STORED snapshot is still named (distinct).
  await clickTab(page, OVERVIEW_TAB, `${name}-overview-releases`, shots, observations);
  const relGrid = await readGridByHeaders(page, LATEST_RELEASES_HEADERS, "u10-latest-releases");
  if (relGrid.rows.length === 0) throw new Error("latest-releases panel painted no rows");
  for (const row of relGrid.rows) {
    // cols: IndicatorCode,Indicator,StoredVintage,StoredPeriod,ConfirmedPublicRelease,PublicAvailability,Source,SourceLink
    if (row[5] !== PINS.u10.headlineAvailability) throw new Error(`latest-releases Public availability "${row[5]}" != ${PINS.u10.headlineAvailability}`);
    if (row[4] !== PINS.u10.headlineConfirmedDisplay) throw new Error(`latest-releases Confirmed public release "${row[4]}" != ${PINS.u10.headlineConfirmedDisplay}`);
    if (!row[2] || row[2] === "unavailable") throw new Error(`latest-releases Stored vintage not named: "${row[2]}" (stored snapshot must be distinct from public availability)`);
  }
  const relMd = await page.locator('[data-testid="stMarkdownContainer"]:visible')
    .filter({ hasText: SUMMARY_PREAMBLE }).filter({ hasText: "Latest releases" }).first().innerText();
  if (!relMd.includes(SUMMARY_PREAMBLE)) throw new Error("latest-releases summary does not embed the preamble");
  if (!normText(relMd).includes(PINS.u10.unavailableSeriesNeedle)) throw new Error(`latest-releases summary missing needle: "${PINS.u10.unavailableSeriesNeedle}"`);
  observations.push({ u10LatestReleases: { rows: relGrid.rows.length, publicAvailability: "unavailable", ariaRowCount: relGrid.ariaRowCount } });
  await fullShot(page, `${name}-step2-overview-latest-releases`, shots);
  steps.push("overview-latest-releases-stored-distinct-from-public-unavailable");

  // Step 3: historical-cutoff mode — the cutoff control appears (SEPARATE from the
  // sidebar freshness as-of). On real data the unavailable state is cutoff-
  // independent: setting Feb 10 then Mar 15 keeps every period unverifiable, the
  // chart empty, and costs ZERO extra /observations (pure client-side filter).
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance-cutoff`, shots, observations, { checkSummary: true });
  await setReplayMode(page, "Historical cutoff", "u10-mode-historical");
  await page.locator(".st-key-replay-cutoff").first().waitFor({ timeout: STEP_TIMEOUT });
  const reqBeforeCutoff = apiRequests;
  await setReplayCutoff(page, "2026-02-10", "u10-cutoff-feb10");
  if (apiRequests !== reqBeforeCutoff) throw new Error(`cutoff Feb10 cost ${apiRequests - reqBeforeCutoff} extra API requests (replay must be cache-neutral)`);
  await setReplayCutoff(page, "2026-03-15", "u10-cutoff-mar15");
  if (apiRequests !== reqBeforeCutoff) throw new Error(`cutoff Mar15 cost ${apiRequests - reqBeforeCutoff} extra API requests (replay must be cache-neutral)`);
  const histCut = await readGridByHeaders(page, REPLAY_HISTORY_HEADERS, "u10-cutoff-history");
  for (const row of histCut.rows) if (row[5] !== PINS.u10.historyStatus) throw new Error(`cutoff replay Status "${row[5]}" != ${PINS.u10.historyStatus} (real data is cutoff-independent)`);
  const chartCut = await extractReplayChart(page);
  if (chartCut.traces.length !== PINS.u10.chartTraces) throw new Error(`cutoff replay chart traces ${chartCut.traces.length} != pinned ${PINS.u10.chartTraces}`);
  if (!normText(chartCut.title).includes("2026-03-15")) throw new Error(`replay chart title "${chartCut.title}" does not carry the cutoff 2026-03-15`);
  const alertsCut = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!alertsCut.includes(PINS.u10.unavailableAlert)) throw new Error(`replay alert missing in historical-cutoff mode: "${PINS.u10.unavailableAlert}"`);
  observations.push({ u10CutoffCacheNeutrality: { extraApiRequests: apiRequests - reqBeforeCutoff, cutoffs: ["2026-02-10", "2026-03-15"], chartTraces: chartCut.traces.length } });
  await fullShot(page, `${name}-step3-historical-cutoff-unavailable`, shots);
  steps.push("historical-cutoff-separate-from-freshness-cache-neutral-unavailable");

  // Step 4: toggle BACK to latest — the cutoff control disappears, REPLAY_LATEST_NOTE
  // returns, and the unavailable state persists (no fabricated history).
  await setReplayMode(page, "Latest available", "u10-mode-latest");
  if ((await page.locator(".st-key-replay-cutoff").count()) !== 0) throw new Error("cutoff date_input persists in latest mode");
  const capsLatest = (await visibleCaptions(page)).map(normText).join("\n");
  if (!capsLatest.includes("Latest mode: each period shows its latest confirmed public release")) throw new Error("REPLAY_LATEST_NOTE missing after toggle back to latest");
  steps.push("toggle-back-to-latest-cutoff-control-removed");

  // Step 5: replay CSV export — pinned 19-column header, one row PER GROUP, the
  // replay_mode/replay_cutoff context on every row, every period no_confirmed_release
  // with NO fabricated value/vintage/release. Evidence label travels verbatim (real
  // data exports 'real'; the synthetic isolation is pinned in pytest).
  await setReplayMode(page, "Historical cutoff", "u10-export-mode");
  await setReplayCutoff(page, "2026-03-15", "u10-export-cutoff");
  const csv = await captureReplayCsv(page, "u10-replay-export");
  if (csv.suggested !== "macropulse-replay-cpi_inflation-USA.csv") throw new Error(`replay CSV filename ${csv.suggested} incorrect`);
  if (csv.dataRows !== exp.groups) throw new Error(`replay CSV data rows ${csv.dataRows} != independent groups ${exp.groups} (one row per group)`);
  const expPeriods = new Set((await provObs("cpi_inflation", "USA")).map((r) => r.period));
  const csvPeriods = new Set();
  for (const line of csv.lines.slice(1)) {
    const f = line.split(",");
    if (f[0] !== "USA" || f[1] !== "cpi_inflation") throw new Error(`replay CSV row scope "${f[0]}/${f[1]}" != USA/cpi_inflation`);
    if (f[4] !== "historical") throw new Error(`replay CSV replay_mode "${f[4]}" != historical`);
    if (f[5] !== "2026-03-15") throw new Error(`replay CSV replay_cutoff "${f[5]}" != 2026-03-15`);
    if (f[10] !== PINS.u10.historyStatus) throw new Error(`replay CSV status "${f[10]}" != ${PINS.u10.historyStatus}`);
    if (f[6] !== "" || f[7] !== "" || f[8] !== "") throw new Error(`replay CSV fabricated selected vintage/value/release on an unverifiable row: "${f[6]}/${f[7]}/${f[8]}"`);
    if (f[12] !== PINS.u10.nConfirmed || f[13] !== PINS.u10.nAvailable) throw new Error(`replay CSV n_confirmed/n_available "${f[12]}/${f[13]}" != ${PINS.u10.nConfirmed}/${PINS.u10.nAvailable}`);
    if (f[16] !== "real") throw new Error(`replay CSV evidence_label "${f[16]}" != real (real data exports verbatim)`);
    csvPeriods.add(f[3]);
  }
  if (csvPeriods.size !== expPeriods.size || [...expPeriods].some((p) => !csvPeriods.has(p))) throw new Error(`replay CSV periods (${csvPeriods.size}) != independent API periods (${expPeriods.size}) — every period exported once`);
  observations.push({ u10ReplayCsv: { suggested: csv.suggested, dataRows: csv.dataRows, distinctPeriods: csvPeriods.size, replayMode: "historical", replayCutoff: "2026-03-15", header: REPLAY_CSV_HEADER } });
  steps.push("replay-csv-export-per-group-context-no-fabricated-release");

  // Step 6: mobile 390x844 — history + exclusions grids render, the (empty) chart
  // survives, no horizontal overflow, no stException.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  await readGridByHeaders(page, REPLAY_HISTORY_HEADERS, "u10-mobile-history");
  await readGridByHeaders(page, REPLAY_EXCLUSIONS_HEADERS, "u10-mobile-exclusions");
  const mobChart = await extractReplayChart(page);
  if (mobChart.traces.length !== PINS.u10.chartTraces) throw new Error(`mobile replay chart traces ${mobChart.traces.length} != pinned ${PINS.u10.chartTraces}`);
  const overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u10 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile replay panel");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ u10MobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-replay-no-overflow");

  // Step 7: revisit all tabs; briefing inspected only (NO paid generation).
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations, { checkSummary: true });
  await clickTab(page, RESEARCH_TAB, `${name}-research`, shots, observations, { checkSummary: true });
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  observations.push({ u10TotalApiRequests: apiRequests });
  steps.push("all-tabs-revisited-briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u10-replay",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// U11 changed-flow session on real data: the evidence-linked AI briefing tab is
// inspected ONLY — "Generate briefing" is NEVER clicked (no paid LLM request).
// Without a stored briefing the tab shows the honest empty state and the
// Overview shows NO preview (the preview is a read-only match of an existing
// verified briefing). The enhanced presentation math (thematic evidence /
// conflicting signals / methodology audit / preview match / context invalidation
// / one-action-one-request / rejected-claim isolation) is pinned in
// tests/test_briefing_lab.py against a MOCKED provider; here we verify the
// real-data wiring, the AI-boundary disclosure, paid-call neutrality and mobile.
async function runU11Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let briefingRequests = 0;
  let apiRequests = 0;
  page.on("request", (r) => {
    if (r.url().includes("/observations")) apiRequests += 1;
    if (r.url().includes("/briefing") && r.method() === "POST") briefingRequests += 1;
  });

  log(`session ${name} (u11-briefing): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: AI briefing tab default — the explicit Generate action exists (NOT
  // clicked), the data-basis/checks/fallback AI-boundary disclosure renders, the
  // honest empty state names that nothing is cached/replayed, and the briefing
  // economy defaults to the headline economy USA (coherent with the Overview).
  await clickTab(page, BRIEFING_TAB, `${name}-briefing-default`, shots, observations);
  await briefingUntouched(page, name, steps);
  const gen = page.getByRole("button", { name: "Generate briefing" });
  if (!(await gen.isVisible().catch(() => false))) throw new Error("Generate briefing button not visible");
  const briefCaps = (await visibleCaptions(page)).map(normText).join("\n");
  if (!briefCaps.includes("No forecasts, no causal claims, no investment advice.")) throw new Error("briefing AI-boundary disclosure missing");
  if (!briefCaps.includes("validated observations (evidence: real) only")) throw new Error("briefing data-basis disclosure missing");
  const briefAlerts = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!briefAlerts.includes("No briefing generated yet")) throw new Error("briefing honest empty state missing");
  const briefCountry = (await page.locator('.st-key-briefing-country [role="combobox"]').first().inputValue()).trim();
  if (!briefCountry.startsWith("USA")) throw new Error(`briefing economy default "${briefCountry}" != USA (headline economy)`);
  // No thematic presentation without a generation (nothing fabricated).
  if ((await page.getByText("Thematic evidence", { exact: true }).count()) !== 0) throw new Error("thematic evidence rendered without a generation");
  if (briefingRequests !== 0) throw new Error(`briefing tab made ${briefingRequests} POST /briefing without a click`);
  observations.push({ u11BriefingDefault: { buttonVisible: true, buttonClicked: false, emptyState: true, defaultCountry: briefCountry, briefingRequests } });
  await fullShot(page, `${name}-step1-briefing-empty-state`, shots);
  steps.push("briefing-empty-state-generate-visible-not-clicked-usa-default");

  // Step 2: Overview — NO briefing preview without a stored verified briefing
  // (read-only match only); the navigation guidance names the on-demand Generate
  // action and that the Overview never requests one. Zero paid calls.
  await clickTab(page, OVERVIEW_TAB, `${name}-overview-no-preview`, shots, observations);
  if ((await page.getByText("Briefing preview", { exact: true }).count()) !== 0) throw new Error("Overview preview rendered without a stored briefing");
  const ovMd = (await page.locator('[data-testid="stMarkdownContainer"]:visible').allInnerTexts()).join("\n");
  if (!normText(ovMd).includes("this view never requests one")) throw new Error("Overview briefing guidance (never requests one) missing");
  if (briefingRequests !== 0) throw new Error(`Overview made ${briefingRequests} POST /briefing (preview must be read-only)`);
  observations.push({ u11OverviewNoPreview: { previewPresent: false, briefingRequests } });
  await fullShot(page, `${name}-step2-overview-no-preview`, shots);
  steps.push("overview-no-preview-without-generation-read-only");

  // Step 3: change the briefing economy and back — a context change with no
  // stored briefing stays in the honest empty state and costs ZERO paid calls
  // (the invalidation/preview math is pinned in pytest; here no generation).
  await clickTab(page, BRIEFING_TAB, `${name}-briefing-country`, shots, observations);
  await selectProvenance(page, "briefing-country", "BRA", "u11-briefing-bra");
  const braAlerts = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!braAlerts.includes("No briefing generated yet")) throw new Error("briefing empty state lost after economy change");
  await selectProvenance(page, "briefing-country", "USA", "u11-briefing-usa");
  if (briefingRequests !== 0) throw new Error(`economy change made ${briefingRequests} POST /briefing (no generation)`);
  observations.push({ u11BriefingCountryChange: { briefingRequests, emptyStatePersisted: true } });
  steps.push("briefing-economy-change-no-paid-call-empty-state-persists");

  // Step 4: mobile 390x844 — the briefing tab renders, no horizontal overflow,
  // no stException; the Generate button stays visible (NOT clicked).
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  await briefingUntouched(page, name, steps);
  const overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u11 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile briefing tab");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ u11MobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-briefing-no-overflow");

  // Step 5: revisit all tabs; briefing inspected only (NO paid generation).
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations, { checkSummary: true });
  await clickTab(page, RESEARCH_TAB, `${name}-research`, shots, observations, { checkSummary: true });
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations, { checkSummary: true });
  await clickTab(page, OVERVIEW_TAB, `${name}-overview-final`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing-final`, shots, observations);
  await briefingUntouched(page, name, steps);
  if (briefingRequests !== 0) throw new Error(`session made ${briefingRequests} POST /briefing (Generate never clicked)`);
  observations.push({ u11TotalBriefingRequests: briefingRequests, u11TotalApiRequests: apiRequests, briefingGenerationTriggered: false });
  steps.push("all-tabs-revisited-briefing-inspected-only-zero-paid");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u11-briefing",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// U12 integration changed-flow session on real data: ONE continuous first-visit
// journey across every tab in canonical order. It RECONCILES A SHARED VALUE —
// the USA real-GDP-growth latest OBSERVED value — across the Overview headline
// card and the Comparison common-period bar against the API ground truth (full
// pagination), proving the tabs share one underlying dataset/filters in a single
// user session. It cycles the three U04.1 display modes on the Country chart
// (canonical BRA sparse survey) with per-mode API data identity, visits the
// Research lab, Provenance (incl. the honest-unavailable Historical replay panel)
// and the AI briefing inspect-only. "Generate briefing" is NEVER clicked (zero
// paid calls); mobile viewport + all-tabs revisit. The exact cross-tab numeric
// reconciliation on a controlled mock is pinned in tests/test_integration_journey.py.
async function runU12Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let briefingRequests = 0;
  let apiRequests = 0;
  page.on("request", (r) => {
    if (r.url().includes("/observations")) apiRequests += 1;
    if (r.url().includes("/briefing") && r.method() === "POST") briefingRequests += 1;
  });

  log(`session ${name} (u12-integration): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: cold start — Overview is the entry point; the full 6-tab bar paints
  // in order; the USA headline cards render. Ground truth: the USA real-GDP-growth
  // latest OBSERVED value from the API (the SHARED value reconciled below).
  await page.waitForFunction(
    (n) => document.querySelectorAll('[role="tab"]').length >= n,
    TABS.length + 1,
    { timeout: STEP_TIMEOUT }
  );
  const tabLabels = (await page.getByRole("tab").allInnerTexts()).map((t) => t.trim());
  if (tabLabels[0] !== OVERVIEW_TAB || JSON.stringify(tabLabels.slice(1)) !== JSON.stringify(TABS))
    throw new Error(`u12 tab bar must be [Overview, ...TABS], saw ${JSON.stringify(tabLabels)}`);
  await assertOverviewActive(page, "u12-entry", USA_CARDS[0].value, observations);
  await assertOverviewCards(page, "u12-USA", USA_CARDS, observations);
  const gdpRows = await apiObs("gdp_real_growth", "USA");
  const gdpObserved = gdpRows.filter((r) => r.value !== null);
  if (!gdpObserved.length) throw new Error("u12: USA gdp_real_growth has no observed value (API ground truth)");
  const latest = gdpObserved.reduce((a, b) => (b.period > a.period ? b : a));
  const sharedValue = latest.value;
  const sharedPeriod = latest.period;
  // The Overview card rounds to 2 decimals (ROUND_HALF_UP); reconcile it to the
  // API latest observed value + period (never a fabricated figure).
  const cardRounded = Math.round(sharedValue * 100) / 100;
  if (!USA_CARDS[0].value.startsWith(String(cardRounded)))
    throw new Error(`u12: Overview GDP card "${USA_CARDS[0].value}" != API latest ${sharedValue} (rounded ${cardRounded})`);
  if (!USA_CARDS[0].caption.includes(sharedPeriod))
    throw new Error(`u12: Overview GDP card caption missing latest observed period ${sharedPeriod}`);
  observations.push({ u12SharedValue: { indicator: "gdp_real_growth", country: "USA", period: sharedPeriod, value: sharedValue, overviewCard: USA_CARDS[0].value } });
  await fullShot(page, `${name}-step1-overview-entry`, shots);
  steps.push("overview-entry-usa-cards-shared-gdp-value-api-ground-truth");

  // Step 2: Comparison — reconcile the SAME shared value. USA-only selection,
  // Real GDP growth, Common-period bar: the single bar must equal the API latest
  // observed value at the latest common period (== the Overview card value/period).
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations, { checkSummary: true });
  await selectIndicator(page, "Real GDP growth");
  await clearSelection(page);
  await addCountry(page, "USA");
  await setComparisonView(page, "Common-period bar", observations, "u12-usa-gdp", { expect: "chart" });
  const barExp = await commonPeriodExpectation("gdp_real_growth", ["USA"]);
  if (barExp.period !== sharedPeriod)
    throw new Error(`u12: comparison common period ${barExp.period} != Overview shared period ${sharedPeriod}`);
  if (barExp.entries.length !== 1 || barExp.entries[0].value !== sharedValue)
    throw new Error(`u12: comparison bar ${JSON.stringify(barExp.entries)} != shared API value ${sharedValue}`);
  const barChart = await extractComparisonChart(page, VIEW_KEYS["Common-period bar"]);
  assertBarChart(barChart, barExp.entries, "u12-usa-gdp-bar", observations, false);
  observations.push({ u12ComparisonReconcile: { period: barExp.period, value: barExp.entries[0].value, matchesOverviewCard: true, matchesApi: true } });
  await chartShot(page, VIEW_KEYS["Common-period bar"], `${name}-step2-comparison-usa-gdp-bar`, shots);
  steps.push("comparison-usa-gdp-bar-reconciled-to-overview-card-and-api");

  // Step 3: Country — the three U04.1 display modes on the canonical BRA sparse
  // survey (default indicator account_ownership_pct). Per-mode API data identity;
  // the coverage caption is byte-identical across modes; the visual-only note
  // appears ONLY in Connect All; the default mode is restored at the end.
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await selectCountry(page, "BRA");
  let countryCharts = await extractCharts(page);
  if (countryCharts.length !== 1) throw new Error("u12 Country: expected 1 chart");
  if (!normText(countryCharts[0].title).includes("Account ownership"))
    throw new Error(`u12 Country default indicator is not the survey series: "${countryCharts[0].title}"`);
  await setDisplayMode(page, "Connect All Observations", observations, "u12-country/BRA/connect_all");
  countryCharts = await extractCharts(page);
  const bra = await assertChartMatchesApi(countryCharts[0], "account_ownership_pct", "BRA", "u12-country/BRA/connect_all", observations, "connect_all");
  if (bra.bridges.length !== PINS.survey.bridgesPerCountry) throw new Error(`u12 BRA connect_all bridges ${bra.bridges.length} != ${PINS.survey.bridgesPerCountry}`);
  if (!(await noteVisible(page))) throw new Error("u12: Connect All note missing");
  const covBaseline = await coverageCaptionText(page);
  await setDisplayMode(page, "Observed Points", observations, "u12-country/BRA/observed_points");
  countryCharts = await extractCharts(page);
  const opTraces = countryCharts[0].traces;
  if (opTraces.length !== 1 || opTraces[0].mode !== "markers")
    throw new Error("u12 Country Observed Points must be a single markers-only trace");
  if (!sameJson(opTraces[0].x, bra.rows.map((r) => r.period)) || !sameJson(opTraces[0].y, bra.rows.map((r) => r.value)))
    throw new Error("u12 Country Observed Points data != served grid");
  if (await noteVisible(page)) throw new Error("u12: note visible in Observed Points");
  if ((await coverageCaptionText(page)) !== covBaseline) throw new Error("u12: coverage caption changed across modes (Observed Points)");
  await setDisplayMode(page, "Continuous Segments", observations, "u12-country/BRA/continuous");
  countryCharts = await extractCharts(page);
  const cs = await assertChartMatchesApi(countryCharts[0], "account_ownership_pct", "BRA", "u12-country/BRA/continuous", observations, "continuous_segments");
  if (cs.bridges.length !== 0) throw new Error("u12 Continuous Segments must draw no bridges");
  if (await noteVisible(page)) throw new Error("u12: note visible in Continuous Segments");
  if ((await coverageCaptionText(page)) !== covBaseline) throw new Error("u12: coverage caption changed across modes (Continuous)");
  if ((await displayModeValue(page)) !== "Continuous Segments") throw new Error("u12: default display mode not restored");
  await fullShot(page, `${name}-step3-country-display-modes`, shots);
  steps.push("country-bra-survey-three-display-modes-api-identity-caption-identical-default-restored");

  // Step 4: Research lab — healthy render (paired sample + scatter; descriptive
  // association only). The text summary preamble survives.
  await clickTab(page, RESEARCH_TAB, `${name}-research`, shots, observations, { checkSummary: true });
  steps.push("research-lab-healthy");

  // Step 5: Provenance + Historical replay — the honest UNAVAILABLE archive on
  // the dev DB (release_time is an ingestion proxy, never a confirmed release):
  // no fabricated date, the replay chart is EMPTY, every period excluded AND
  // reported. Reconciled against the API all-vintage ground truth.
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations, { checkSummary: true });
  await selectProvenance(page, "provenance-country", "USA", "u12-prov-country");
  await selectProvenance(page, "provenance-indicator", "Real GDP growth", "u12-prov-indicator");
  const replayExp = replayExpectation(await provObs("gdp_real_growth", "USA"));
  if (replayExp.confirmedCount !== PINS.u12.gdpConfirmedCount)
    throw new Error(`u12: real USA gdp has ${replayExp.confirmedCount} confirmed releases (expected ${PINS.u12.gdpConfirmedCount} — release_time is an ingestion proxy)`);
  if (replayExp.archiveState !== PINS.u12.gdpArchiveState) throw new Error(`u12: USA gdp replay archive "${replayExp.archiveState}" != ${PINS.u12.gdpArchiveState}`);
  const provAlerts = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!provAlerts.includes(PINS.u12.unavailableAlert)) throw new Error(`u12: replay alert missing: "${PINS.u12.unavailableAlert}"`);
  const replayHeading = await page.getByRole("heading", { name: /Historical replay/ }).count();
  if (replayHeading === 0) throw new Error("u12: Historical replay panel heading missing in Provenance");
  observations.push({ u12ReplayUnavailable: { groups: replayExp.groups, confirmedCount: replayExp.confirmedCount, archiveState: replayExp.archiveState } });
  await fullShot(page, `${name}-step5-provenance-replay-unavailable`, shots);
  steps.push("provenance-historical-replay-honest-unavailable-not-fabricated");

  // Step 6: AI briefing — inspect ONLY. Generate visible (NOT clicked), honest
  // empty state, AI-boundary disclosure; zero paid calls.
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  const gen = page.getByRole("button", { name: "Generate briefing" });
  if (!(await gen.isVisible().catch(() => false))) throw new Error("u12: Generate briefing button not visible");
  const briefAlerts = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!briefAlerts.includes("No briefing generated yet")) throw new Error("u12: briefing honest empty state missing");
  if (briefingRequests !== 0) throw new Error(`u12: briefing tab made ${briefingRequests} POST /briefing without a click`);
  observations.push({ u12BriefingInspectOnly: { buttonVisible: true, buttonClicked: false, emptyState: true, briefingRequests } });
  await fullShot(page, `${name}-step6-briefing-empty-state`, shots);
  steps.push("briefing-inspect-only-generate-visible-not-clicked-zero-paid");

  // Step 7: mobile 390x844 — no horizontal overflow, no stException.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u12 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("u12: stException on mobile");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ u12MobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-no-overflow-no-exception");

  // Step 8: revisit all tabs in the canonical journey order; briefing inspected
  // only. The complete healthy journey made ZERO paid calls.
  await clickTab(page, OVERVIEW_TAB, `${name}-overview-final`, shots, observations);
  await clickTab(page, COUNTRY_TAB, `${name}-country-final`, shots, observations, { checkSummary: true });
  await clickTab(page, COMPARISON_TAB, `${name}-comparison-final`, shots, observations, { checkSummary: true });
  await clickTab(page, RESEARCH_TAB, `${name}-research-final`, shots, observations, { checkSummary: true });
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance-final`, shots, observations, { checkSummary: true });
  await clickTab(page, BRIEFING_TAB, `${name}-briefing-final`, shots, observations);
  await briefingUntouched(page, name, steps);
  if (briefingRequests !== 0) throw new Error(`u12: session made ${briefingRequests} POST /briefing (Generate never clicked)`);
  observations.push({ u12TotalBriefingRequests: briefingRequests, u12TotalApiRequests: apiRequests, briefingGenerationTriggered: false });
  steps.push("complete-healthy-journey-all-tabs-revisited-zero-paid");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u12-integration",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// One isolated session. mode: 'cold' | 'warm-switch' | 'asset-block'.
async function runSession(browser, name, { mode, mobile = false }) {
  const context = await browser.newContext({ viewport: DESKTOP });
  if (mode === "asset-block") {
    // Simulate an unavailable chart asset: abort the Plotly JS bundle(s).
    // The native text summary must still render; the chart region goes blank.
    await context.route(/plotly/i, (route) => route.abort());
    log(`session ${name}: route-blocking Plotly chart bundle (asset-fault isolation)`);
  }
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();

  log(`session ${name} (${mode}): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");
  if (!NO_CAPTURE)
    await page.screenshot({ path: path.join(EVID_DIR, `${name}-load.png`), fullPage: true });
  shots.push(path.join(EVID_DIR, `${name}-load.png`));

  if (mode === "asset-block") {
    // Fault session: the text summary must survive in every data tab and no
    // stException may appear. A blank chart (plotly=0) is the expected fault.
    for (const tab of DATA_TABS) {
      await clickTab(page, tab, `${name}-tab-${tab.split(" ")[0].toLowerCase()}`, shots, observations, {
        checkSummary: true,
      });
      steps.push(`tab:${tab}`);
    }
    await page.setViewportSize(DESKTOP);
    await clickTab(page, BRIEFING_TAB, `${name}-tab-briefing`, shots, observations);
    await briefingUntouched(page, name, steps);
  } else {
    // Normal assets: all four tabs; assert the text summary in the data tabs.
    for (const tab of TABS) {
      await clickTab(page, tab, `${name}-tab-${tab.split(" ")[0].toLowerCase()}`, shots, observations, {
        checkSummary: DATA_TABS.includes(tab),
      });
      steps.push(`tab:${tab}`);
    }
    if (mode === "warm-switch") {
      // One warm country switch in the Country view, then re-verify render.
      await clickTab(page, COUNTRY_TAB, `${name}-tab-country-pre-change`, shots, observations, {
        checkSummary: true,
      });
      await changeCountry(page, shots, name);
      await assertTextSummary(page, `${COUNTRY_TAB} (after switch)`, observations, { requireValue: true });
      const exceptions = await page.locator('[data-testid="stException"]').count();
      if (exceptions > 0) throw new Error("stException after country switch");
      steps.push("country-change");
    }
    if (mobile) {
      await page.setViewportSize(MOBILE);
      await page.waitForTimeout(1500);
      const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
      if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
      shots.push(mobileShot);
      steps.push("mobile-viewport");
      await page.setViewportSize(DESKTOP);
    }
    await clickTab(page, BRIEFING_TAB, `${name}-tab-briefing-final`, shots, observations);
    await briefingUntouched(page, name, steps);
  }

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode,
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// Drive the keyed ARCHIVE-VIEW cutoff date_input (st-key-provenance-archive-cutoff).
// SEPARATE from the U10 official-replay cutoff: this selects the latest STORED
// vintage (ALFRED archive visibility), NOT confirmed public release. Same native
// date-input commit semantics as setReplayCutoff (fill + a GENUINE user-activation
// blur via a real click on the neutral "Confirmed releases & archive view"
// heading). There is no chart title carrying this cutoff, so the commit is
// confirmed by polling the archive-history grid until `verify(grid)` holds.
async function setArchiveCutoff(page, isoDate, scope, verify) {
  const input = page.locator(".st-key-provenance-archive-cutoff input").first();
  await input.waitFor({ timeout: STEP_TIMEOUT });
  await input.scrollIntoViewIfNeeded();
  await input.fill(isoDate);
  const heading = page.getByRole("heading", { name: /Confirmed releases/ }).first();
  await heading.scrollIntoViewIfNeeded();
  await heading.click();
  const deadline = Date.now() + STEP_TIMEOUT;
  for (;;) {
    await page.waitForTimeout(600);
    const grid = await readGridByHeaders(page, ARCHIVE_HISTORY_HEADERS, scope);
    if (!verify || verify(grid)) break;
    if (Date.now() > deadline) throw new Error(`${scope}: archive cutoff ${isoDate} did not land in the archive-history grid`);
  }
  await page.waitForTimeout(500);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`${scope}: stException after archive cutoff ${isoDate}`);
  log(`archive cutoff -> ${isoDate} (${scope})`);
}

// U14 changed-flow session on REAL data: the GDPC1 pilot (gdp_real_level_usa / USA)
// imported via ops/alfred_history.py carries CONFIRMED release-53 calendar mappings
// and genuine revisions (2024Q1 advance 22768.866 -> second estimate 22749.846, a
// verified -19.020 revision; a later revision to 23115.975 first carried 2026-09-30).
// The browser verifies the per-period release-evidence marks (first stored / earliest
// archive-visible / confirmed first release marked SEPARATELY), the three-point
// before-release / first-release / revision comparison with the EXACT verified delta,
// the explicitly-labeled ARCHIVE VIEW (latest STORED vintage, NOT public release) at
// a before-first-vintage cutoff (every period not_yet_visible + named Excluded) and
// at today (2024Q1 = 23115.975), and the release-evidence expander (DATE precision
// only, confirmed_release == vintage). The full 46-vintage chain math + no-look-ahead
// is pinned in scripts/u14_acceptance.py (18/18) and pytest; here we verify the
// rendered UI against an INDEPENDENT live-API reference. Briefing NEVER clicked.
async function runU14Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let apiRequests = 0;
  page.on("request", (r) => { if (r.url().includes("/observations")) apiRequests += 1; });

  log(`session ${name} (u14-gdpc1): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: Provenance -> USA / Real GDP level (US). The confirmed-release section
  // renders the marks table, the three-point comparison and the archive view. The
  // live API reference proves this selection HAS confirmed releases (release_time !=
  // retrieval_time) and multi-vintage groups — the honest CONFIRMED state, not the
  // unavailable state U09/U10 verify on cpi / gdp_real_growth.
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance-default`, shots, observations, { checkSummary: true });
  await selectProvenance(page, "provenance-country", "USA", "u14-country");
  // U15 added a SECOND "Real GDP level …" indicator (gdp_real_level, constant LCU).
  // selectProvenance matches by substring + .first(), so the bare prefix "Real GDP
  // level" became ambiguous and could resolve to the WB levels (no confirmed
  // release-53 calendar). Select the EXACT U14 GDPC1 display name. No assertion
  // weakened: all five disclosure needles + confirmed>0 + multi-vintage still run.
  await selectProvenance(page, "provenance-indicator", "Real GDP level (US)", "u14-gdpc1");
  const obs = await provObs("gdp_real_level_usa", "USA");
  const exp = replayExpectation(obs);
  const expProv = provExpectation(obs);
  if (exp.confirmedCount === 0) throw new Error(`real GDPC1 has 0 confirmed releases (expected > 0 — release-53 calendar mapped)`);
  if (exp.archiveState === "unavailable") throw new Error(`real GDPC1 archive "${exp.archiveState}" == unavailable (expected confirmed)`);
  if (expProv.nMulti === 0) throw new Error("real GDPC1 has no multi-vintage groups (expected genuine revisions)");
  const caps = (await visibleCaptions(page)).map(normText).join("\n");
  for (const needle of [
    "release 53, Gross Domestic Product", // CONFIRMED_RELEASE_NOTE
    "First stored, earliest archive-visible and confirmed first release are marked separately", // FIRST_RELEASE_MARKS_NOTE
    "not a claim of confirmed public availability", // ARCHIVE_VIEW_NOTE
    "Three-point comparison: the day before the first confirmed release", // THREE_POINT_NOTE
    "a republication with an unchanged value is a genuine zero revision", // SAME_VALUE_NOTE
  ]) {
    if (!caps.includes(needle)) throw new Error(`u14 disclosure missing: "${needle}"`);
  }
  // Marks grid: one row per observation period (319 — the import stored full history
  // at the latest vintage). glide-data-grid VERTICAL virtualization paints only the
  // first rows, so the authoritative total is aria-rowcount; the pilot period's exact
  // marks are proven via the 3-row three-point grid below (all painted). Every stored
  // GDPC1 vintage is an official release-53 date, so every period has a confirmed first
  // release (never "unavailable") and the three marks are separate columns.
  const marksGrid = await readGridByHeaders(page, VINTAGE_MARKS_HEADERS, "u14-marks");
  if (marksGrid.ariaRowCount !== expProv.groups + 1) throw new Error(`marks aria-rowcount ${marksGrid.ariaRowCount} != independent groups ${expProv.groups} + 1 header`);
  if (marksGrid.rows.length === 0) throw new Error("marks grid painted no readable rows");
  for (const row of marksGrid.rows) {
    if (row[6] === "unavailable") throw new Error(`marks Confirmed first release "unavailable" on a confirmed GDPC1 period "${row[3]}"`);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(String(row[6]))) throw new Error(`marks Confirmed first release "${row[6]}" not an official calendar DATE`);
  }
  observations.push({ u14Marks: { groups: expProv.groups, nMulti: expProv.nMulti, confirmedCount: exp.confirmedCount, marksAriaRowCount: marksGrid.ariaRowCount } });

  // Three-point comparison for 2024Q1: select the period explicitly, then verify the
  // EXACT verified delta -19.020 (advance 22768.866 -> second estimate 22749.846) and
  // the three named timepoints. The metric is the UNCHANGED U10 replay engine's verdict.
  await selectProvenance(page, "provenance-threepoint-period", PINS.u14.threePointPeriod, "u14-threepoint-period");
  const tpGrid = await readGridByHeaders(page, THREE_POINT_HEADERS, "u14-three-point");
  if (tpGrid.ariaRowCount !== 4) throw new Error(`three-point aria-rowcount ${tpGrid.ariaRowCount} != 3 timepoints + 1 header`);
  const tpFirst = tpGrid.rows.find((r) => r[0] === "after_first_release");
  const tpRev = tpGrid.rows.find((r) => r[0] === "after_revision");
  const tpBefore = tpGrid.rows.find((r) => r[0] === "before_release");
  if (!tpFirst || !tpRev || !tpBefore) throw new Error(`three-point timepoints missing: ${JSON.stringify(tpGrid.rows.map((r) => r[0]))}`);
  if (tpBefore[2] !== "after_cutoff") throw new Error(`three-point before-release Status "${tpBefore[2]}" != after_cutoff (nothing public the day before)`);
  if (!String(tpFirst[4]).includes(PINS.u14.firstValue)) throw new Error(`three-point first-release value "${tpFirst[4]}" != ${PINS.u14.firstValue}`);
  if (tpFirst[5] !== PINS.u14.firstDate) throw new Error(`three-point first-release confirmed date "${tpFirst[5]}" != ${PINS.u14.firstDate}`);
  if (!String(tpRev[4]).includes(PINS.u14.revValue)) throw new Error(`three-point revision value "${tpRev[4]}" != ${PINS.u14.revValue}`);
  if (tpRev[5] !== PINS.u14.revDate) throw new Error(`three-point revision confirmed date "${tpRev[5]}" != ${PINS.u14.revDate}`);
  const metrics = await visibleText(page, '[data-testid="stMetric"]');
  if (!metrics.includes("Verified revision") || !metrics.includes(PINS.u14.delta)) throw new Error(`verified-revision metric missing or != ${PINS.u14.delta}: "${metrics}"`);
  observations.push({ u14ThreePoint: { period: PINS.u14.threePointPeriod, ariaRowCount: tpGrid.ariaRowCount, firstValue: tpFirst[4], revisionValue: tpRev[4], verifiedDelta: PINS.u14.delta } });
  await fullShot(page, `${name}-step1-confirmed-releases-three-point`, shots);
  steps.push("gdpc1-confirmed-marks-separate+three-point-verified-exact-delta");

  // Step 2: ARCHIVE VIEW cutoff before the earliest stored vintage (2023-04-27) ->
  // every period not_yet_visible, named Excluded (never zero-filled). This is the
  // STORED-vintage archive view, explicitly NOT confirmed public availability.
  const reqBeforeArchive = apiRequests;
  await setArchiveCutoff(page, PINS.u14.archiveBefore, "u14-archive-before", (g) => g.rows.length > 0 && g.rows.every((r) => r[4] === "not_yet_visible"));
  if (apiRequests !== reqBeforeArchive) throw new Error(`archive cutoff cost ${apiRequests - reqBeforeArchive} extra API requests (archive view must be cache-neutral)`);
  const archBefore = await readGridByHeaders(page, ARCHIVE_HISTORY_HEADERS, "u14-archive-before-grid");
  if (archBefore.ariaRowCount !== expProv.groups + 1) throw new Error(`archive-before aria-rowcount ${archBefore.ariaRowCount} != ${expProv.groups} + 1 header (every period named)`);
  for (const row of archBefore.rows) if (row[4] !== "not_yet_visible") throw new Error(`archive-before Status "${row[4]}" != not_yet_visible`);
  const capsBefore = (await visibleCaptions(page)).map(normText).join("\n");
  // st.caption renders markdown: "**Excluded**" becomes bold "Excluded" in innerText
  // (the AppTest asserts the raw .value WITH asterisks; the browser sees rendered text).
  if (!capsBefore.includes("Excluded") || !capsBefore.includes("named, never filled or implied")) throw new Error(`archive-before caption does not name Excluded periods: "${capsBefore}"`);
  if (!capsBefore.includes("not confirmed public availability")) throw new Error("archive view does not disclaim confirmed public availability");
  // Reset to today: every period now has a stored vintage <= cutoff (status ok). The
  // commit is confirmed by the painted rows flipping not_yet_visible -> ok. The pilot
  // 2024Q1 archive value (23115.975 at the latest stored vintage) is proven precisely
  // in scripts/u14_acceptance.py; here the grid is 319 rows (vertically virtualized).
  await setArchiveCutoff(page, PINS.u14.archiveToday, "u14-archive-today", (g) => g.rows.length > 0 && g.rows.every((r) => r[4] === "ok"));
  const archToday = await readGridByHeaders(page, ARCHIVE_HISTORY_HEADERS, "u14-archive-today-grid");
  if (archToday.ariaRowCount !== expProv.groups + 1) throw new Error(`archive-today aria-rowcount ${archToday.ariaRowCount} != ${expProv.groups} + 1 header`);
  for (const row of archToday.rows) {
    if (row[4] !== "ok") throw new Error(`archive-today Status "${row[4]}" != ok`);
    if (!String(row[7]).includes("://")) throw new Error(`archive Source link not retained: "${row[7]}"`);
  }
  observations.push({ u14ArchiveView: { beforeCutoff: PINS.u14.archiveBefore, beforeStatus: "not_yet_visible", todayCutoff: PINS.u14.archiveToday, todayStatus: "ok", archiveAriaRowCount: archToday.ariaRowCount, extraApiRequests: apiRequests - reqBeforeArchive } });
  await fullShot(page, `${name}-step2-archive-view`, shots);
  steps.push("archive-view-stored-vintage-not-public-before-excluded-today-revised");

  // Step 3: release-evidence expander — confirmed publication DATES (date precision
  // only), confirmed_release == vintage convention. Expand and verify the grid.
  const evExpander = page.locator('[data-testid="stExpander"]').filter({ hasText: "Release evidence" }).first();
  await evExpander.waitFor({ timeout: STEP_TIMEOUT });
  const evGridProbe = page.locator(".st-key-provenance-release-evidence").first();
  if (!(await evGridProbe.isVisible().catch(() => false))) {
    await evExpander.locator("summary").click();
    await page.waitForTimeout(1500);
  }
  const evGrid = await readGridByHeaders(page, RELEASE_EVIDENCE_HEADERS, "u14-release-evidence");
  // One evidence row per confirmed vintage-point (638); aria-rowcount is authoritative.
  if (evGrid.ariaRowCount !== exp.confirmedCount + 1) throw new Error(`release-evidence aria-rowcount ${evGrid.ariaRowCount} != confirmed ${exp.confirmedCount} + 1 header`);
  if (evGrid.rows.length === 0) throw new Error("release-evidence grid painted no readable rows");
  for (const row of evGrid.rows) {
    if (row[4] !== "date") throw new Error(`release-evidence Precision "${row[4]}" != date (calendar publishes dates, not timestamps)`);
    if (row[2] !== row[1]) throw new Error(`release-evidence confirmed_release "${row[2]}" != vintage "${row[1]}" (confirmed convention)`);
  }
  observations.push({ u14ReleaseEvidence: { ariaRowCount: evGrid.ariaRowCount, confirmedCount: exp.confirmedCount, precision: "date", confirmedEqualsVintage: true } });
  await fullShot(page, `${name}-step3-release-evidence`, shots);
  steps.push("release-evidence-date-precision-confirmed-equals-vintage");

  // Step 4: mobile 390x844 — marks + three-point + archive grids render, no
  // horizontal overflow, no stException.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  await readGridByHeaders(page, VINTAGE_MARKS_HEADERS, "u14-mobile-marks");
  await readGridByHeaders(page, THREE_POINT_HEADERS, "u14-mobile-three-point");
  await readGridByHeaders(page, ARCHIVE_HISTORY_HEADERS, "u14-mobile-archive");
  const overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u14 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile u14 panel");
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobileShot, fullPage: false });
  shots.push(mobileShot);
  observations.push({ u14MobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-u14-no-overflow");

  // Step 5: revisit all tabs; briefing inspected only (NO paid generation).
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations, { checkSummary: true });
  await clickTab(page, RESEARCH_TAB, `${name}-research`, shots, observations, { checkSummary: true });
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  observations.push({ u14TotalApiRequests: apiRequests });
  steps.push("all-tabs-revisited-briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u14-gdpc1",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// Open an expander by its title text and return its locator. Robust to the open
// state surviving a rerun: click summary only when the content is not already
// visible (Playwright visibility, not client rects - the U05 ensureExpanderOpen
// lesson). For the U15 coverage/definition expanders, whose content is an UNKEYED
// st.dataframe: glide-data-grid renders a VISIBLE [data-testid="stDataFrame"]
// canvas container PLUS a permanently sr-only [role="grid"] accessibility table
// that stays HIDDEN even when the expander is fully open (verified by probe:
// stDataFrame.visible=true while role=grid.visible=false, canvasCount=2). Probe
// the CONTAINER for visibility (the U14 .st-key-<key> container lesson), never the
// hidden accessibility table; aria-rowcount is still read as an ATTRIBUTE later
// (attributes are readable on hidden elements). The expander is a DIV wrapper with
// no `open` attribute, so the container visibility is the reliable open signal.
async function openExpanderByTitle(page, title) {
  const exp = page.locator('[data-testid="stExpander"]').filter({ hasText: title }).first();
  await exp.waitFor({ timeout: STEP_TIMEOUT });
  const frame = exp.locator('[data-testid="stDataFrame"]').first();
  if (!(await frame.isVisible().catch(() => false))) {
    await exp.locator("summary").click();
    await frame.waitFor({ state: "visible", timeout: STEP_TIMEOUT });
    await page.waitForTimeout(1200);
  }
  return exp;
}

// U15 changed-flow session on real data: the constant-LCU GDP cross-country
// index (USA+China share >=10 common years, both exactly 100 at the common base
// 1960, ys match the independent 100*GDP/GDPbase calculation, the relative-growth
// legend renders verbatim, the coverage table maps all 10 economies) and the
// international BIS policy-rate pilot (10 source-verified month-end series, the
// time-convention distinction, the DEU euro-area jurisdiction gap never spliced,
// BIS US != FEDFUNDS, indexed mode correctly EXCLUDED for a policy instrument).
// Desktop + mobile; briefing inspected only (no paid generation).
async function runU15Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let apiRequests = 0;
  page.on("request", (r) => { if (r.url().includes("/observations")) apiRequests += 1; });

  log(`session ${name} (u15-gdp-rates): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // --- GDP levels: USA + China common-base index (required real screenshot) ---
  await clickTab(page, COMPARISON_TAB, `${name}-comparison-default`, shots, observations, { checkSummary: true });
  await selectIndicator(page, "Real GDP level (constant LCU)");
  await pressPreset(page, PRESETS[1].label, ["USA", "CHN"], observations, "u15-gdp-us-chn");
  await waitComparisonLine(page, 2, "u15-gdp-raw");
  const gdpRaw = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (gdpRaw.yaxisTitle.includes("Index")) throw new Error("GDP raw default y-axis is indexed");
  // The relative-growth legend renders VERBATIM below every view.
  const gdpCaps = (await visibleCaptions(page)).map(normText);
  if (!gdpCaps.some((t) => t.includes("Relative growth, not economy size")))
    throw new Error("GDP relative-growth legend note missing");
  if (!gdpCaps.some((t) => t.includes("MUST NOT be compared across countries as economy size")))
    throw new Error("GDP legend does not forbid cross-country size comparison");
  // Indexed: one common base 1960; both == 100; ys match the independent calc.
  const pair = ["USA", "CHN"];
  const gdpExp = await indexedExpectation("gdp_real_level", pair);
  if (gdpExp.base !== PINS.u15.gdpBase) throw new Error(`GDP earliest eligible base ${gdpExp.base} != ${PINS.u15.gdpBase}`);
  if (gdpExp.bases.length < PINS.u15.minCommonBases) throw new Error(`GDP USA+CHN common bases ${gdpExp.bases.length} < ${PINS.u15.minCommonBases}`);
  const reqBeforeIdx = apiRequests;
  await setValueMode(page, "Indexed (base = 100)", observations, "u15-gdp-indexed", { expect: "indexed" });
  if (apiRequests !== reqBeforeIdx) throw new Error(`GDP indexed toggle cost ${apiRequests - reqBeforeIdx} extra API requests (must be cache-neutral)`);
  const gdpIdx = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (gdpIdx.yaxisTitle !== `Index (${PINS.u15.gdpBase} = 100)`) throw new Error(`GDP indexed y-axis "${gdpIdx.yaxisTitle}" != Index (${PINS.u15.gdpBase} = 100)`);
  for (const at of gdpIdx.traces.filter(isAnalytical)) {
    const e = gdpExp.traces.find((x) => x.country === at.name);
    if (!sameJson(at.x, e.xs)) throw new Error(`GDP indexed ${at.name}: xs != served grid`);
    if (!sameJson(at.y, e.ys)) throw new Error(`GDP indexed ${at.name}: ys != independent 100*GDP/GDPbase`);
    if (at.y[e.xs.indexOf(gdpExp.base)] !== 100.0) throw new Error(`GDP indexed ${at.name}: base y != 100`);
  }
  if (!(await captionVisible(page, indexedBaseCaption(gdpExp.base, gdpExp.baseValues))))
    throw new Error("GDP indexed base-value caption missing/incorrect");
  observations.push({ u15GdpIndex: { base: gdpExp.base, commonBases: gdpExp.bases.length, baseValues: gdpExp.baseValues, bothAtBase100: true, extraApiRequests: apiRequests - reqBeforeIdx } });
  await chartShot(page, VIEW_KEYS.Line, `${name}-gdp-us-chn-indexed`, shots);
  await fullShot(page, `${name}-gdp-us-chn-indexed-full`, shots);
  steps.push(`gdp-us-chn-index-base-${PINS.u15.gdpBase.slice(0, 4)}-both-100-handpins`);

  // GDP coverage expander: 2 economies, the source code, 66 observed years each.
  let gdpCovExp = await openExpanderByTitle(page, "GDP-level coverage");
  const gdpCovText = await gdpCovExp.innerText();
  if (!gdpCovText.includes("NY.GDP.MKTP.KN")) throw new Error("GDP coverage expander missing source code");
  let gdpCovRows = Number(await gdpCovExp.locator('[role="grid"]').first().evaluate((el) => el.getAttribute("aria-rowcount")));
  if (gdpCovRows !== pair.length + 1) throw new Error(`GDP coverage aria-rowcount ${gdpCovRows} != ${pair.length} economies + header`);
  observations.push({ u15GdpCoverage: { economies: pair.length, ariaRowCount: gdpCovRows } });
  await fullShot(page, `${name}-gdp-coverage`, shots);
  steps.push(`gdp-coverage-table-${pair.length}-economies`);

  // All 10 economies mapped: All covered -> 10 indexed traces, coverage 10 rows.
  await pressPreset(page, PRESETS[2].label, REGISTERED, observations, "u15-gdp-all", { lineChart: false });
  await waitComparisonLine(page, REGISTERED.length, "u15-gdp-all");
  gdpCovExp = await openExpanderByTitle(page, "GDP-level coverage");
  gdpCovRows = Number(await gdpCovExp.locator('[role="grid"]').first().evaluate((el) => el.getAttribute("aria-rowcount")));
  if (gdpCovRows !== REGISTERED.length + 1) throw new Error(`GDP all-covered coverage aria-rowcount ${gdpCovRows} != ${REGISTERED.length} + header`);
  observations.push({ u15GdpAllEconomies: { count: REGISTERED.length, coverageAriaRowCount: gdpCovRows } });
  await fullShot(page, `${name}-gdp-all-10`, shots);
  steps.push(`gdp-all-${REGISTERED.length}-economies-mapped`);

  // --- International rates: 10 source-verified month-end series ---
  await selectIndicator(page, "Policy rate (international)");
  // Value mode persisted as Indexed from GDP; a policy instrument is EXCLUDED.
  await setValueMode(page, "Indexed (base = 100)", observations, "u15-rate-indexed-excluded", { expect: "alert", alertText: "Indexed mode is unavailable for policy_rate_international" });
  const rateAlert = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!rateAlert.includes("policy interest rate that can sit at or near zero")) throw new Error("rate exclusion does not name the policy-instrument reason");
  if ((await page.locator(`.st-key-${VIEW_KEYS.Line} .js-plotly-plot`).count()) !== 0) throw new Error("a line chart rendered for the excluded rate indicator in Indexed mode");
  observations.push({ u15RateIndexExcluded: { alert: normText(rateAlert) } });
  steps.push("rate-indexed-mode-excluded-policy-instrument");
  // Raw mode: 10 month-end traces; the convention caption is visible.
  await setValueMode(page, "Raw values", observations, "u15-rate-raw", { expect: "raw" });
  await pressPreset(page, PRESETS[2].label, REGISTERED, observations, "u15-rate-all");
  await waitComparisonLine(page, REGISTERED.length, "u15-rate-raw");
  const rateCaps = (await visibleCaptions(page)).map(normText);
  if (!rateCaps.some((t) => t.includes("Month-end (end of period)"))) throw new Error("rate month-end convention caption missing");
  const rateChart = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (rateChart.yaxisTitle.includes("Index")) throw new Error("rate raw y-axis is indexed");
  for (const at of rateChart.traces.filter(isAnalytical)) {
    const rows = await apiObs("policy_rate_international", at.name);
    if (!sameJson(at.x, rows.map((r) => r.period)) || !sameJson(at.y, rows.map((r) => r.value)))
      throw new Error(`rate raw ${at.name}: line data != served grid`);
  }
  observations.push({ u15RateRaw: { economies: REGISTERED.length, yaxisTitle: rateChart.yaxisTitle } });
  await chartShot(page, VIEW_KEYS.Line, `${name}-rate-pilot-raw`, shots);
  steps.push(`rate-${REGISTERED.length}-month-end-series-raw-api-identity`);

  // Rate definitions expander: pilot caveats, coverage 10 rows, DEU gap, BIS US.
  const rateExp = await openExpanderByTitle(page, "International rate pilot");
  const rateExpText = await rateExp.innerText();
  for (const needle of [
    "ends 1998-12",            // DEU discontinuation (PILOT_NOTES + gap)
    "NEVER spliced",           // DEU euro-area reference never spliced
    "target-range mid-point",  // BIS US != FEDFUNDS
    "FEDFUNDS",
    "European Central Bank",   // euro-area jurisdiction
    "Month-end (end of period)",
  ]) {
    if (!rateExpText.includes(needle)) throw new Error(`rate definitions expander missing: "${needle}"`);
  }
  const rateCovRows = Number(await rateExp.locator('[role="grid"]').first().evaluate((el) => el.getAttribute("aria-rowcount")));
  if (rateCovRows !== REGISTERED.length + 1) throw new Error(`rate coverage aria-rowcount ${rateCovRows} != ${REGISTERED.length} + header`);
  observations.push({ u15RateDefinitions: { coverageAriaRowCount: rateCovRows, deuGap: true, neverSpliced: true, bisUsNotFedfunds: true } });
  await fullShot(page, `${name}-rate-definitions`, shots);
  steps.push("rate-definitions-coverage-deu-gap-bis-us-distinct");

  // --- Mobile 390x844: GDP indexed + rate definitions, no overflow/exception ---
  await selectIndicator(page, "Real GDP level (constant LCU)");
  await pressPreset(page, PRESETS[1].label, ["USA", "CHN"], observations, "u15-mobile-gdp", { lineChart: false });
  await setValueMode(page, "Indexed (base = 100)", observations, "u15-mobile-gdp-indexed", { expect: "indexed" });
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const mobGdp = await extractComparisonChart(page, VIEW_KEYS.Line);
  if (mobGdp.yaxisTitle !== `Index (${PINS.u15.gdpBase} = 100)`) throw new Error(`mobile GDP indexed y-axis "${mobGdp.yaxisTitle}" != Index (${PINS.u15.gdpBase} = 100)`);
  let overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u15 mobile GDP horizontal overflow: ${JSON.stringify(overflow)}`);
  let mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile GDP comparison");
  const mobGdpShot = path.join(EVID_DIR, `${name}-mobile-gdp-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobGdpShot, fullPage: false });
  shots.push(mobGdpShot);
  observations.push({ u15MobileGdp: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await chartShot(page, VIEW_KEYS.Line, `${name}-mobile-gdp-indexed`, shots);
  // Rate raw on mobile with the definitions expander open (wide grids + notes).
  await selectIndicator(page, "Policy rate (international)");
  await setValueMode(page, "Raw values", observations, "u15-mobile-rate-raw", { expect: "raw" });
  await openExpanderByTitle(page, "International rate pilot");
  await page.waitForTimeout(1200);
  overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u15 mobile rate horizontal overflow: ${JSON.stringify(overflow)}`);
  mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile rate panel");
  const mobRateShot = path.join(EVID_DIR, `${name}-mobile-rate-390x844.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobRateShot, fullPage: false });
  shots.push(mobRateShot);
  observations.push({ u15MobileRate: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-gdp-indexed+rate-definitions-no-overflow");

  // --- Revisit all tabs; briefing inspected only (no paid generation) ---
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await clickTab(page, RESEARCH_TAB, `${name}-research`, shots, observations, { checkSummary: true });
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations);
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  observations.push({ u15TotalApiRequests: apiRequests });
  steps.push("all-tabs-revisited-briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u15-gdp-rates",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U16: dashboard / research UX (first screen, mobile mode entry, basis) ----

// The U16 acceptance: the four headline cards AND their dates sit above the
// 1440x900 desktop fold WITHOUT scrolling or expanding any detail. The cards
// are a 2x2 grid, so BOTH rows must fit. Measured from the live render (the
// directive requires inspecting actual pixels, not a layout assumption).
async function assertOverviewFold(page, cards, observations) {
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(600);
  const data = await page.evaluate((cardCaptions) => {
    const vis = (el) => el.getClientRects().length > 0;
    const metrics = [...document.querySelectorAll('[data-testid="stMetric"]')].filter(vis);
    const caps = [...document.querySelectorAll('[data-testid="stCaptionContainer"]')].filter(vis);
    const box = (el) => { const r = el.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom) }; };
    const metricBoxes = metrics.map((el) => ({ text: (el.textContent || "").trim().slice(0, 48), ...box(el) }));
    const dateBoxes = cardCaptions.map((c) => {
      const el = caps.find((x) => (x.textContent || "").includes(c));
      return el ? { caption: c.slice(0, 40), found: true, ...box(el) } : { caption: c.slice(0, 40), found: false };
    });
    return { vh: window.innerHeight, metricBoxes, dateBoxes };
  }, cards.map((c) => c.caption));
  const above = data.metricBoxes.filter((b) => b.top >= 0 && b.bottom <= data.vh);
  if (data.metricBoxes.length !== cards.length || above.length !== cards.length)
    throw new Error(`u16 fold: ${above.length}/${data.metricBoxes.length} metrics above the ${data.vh}px fold (need ${cards.length}): ${JSON.stringify(data.metricBoxes)}`);
  for (const d of data.dateBoxes) {
    if (!d.found) throw new Error(`u16 fold: date caption not found: "${d.caption}"`);
    if (!(d.top >= 0 && d.bottom <= data.vh))
      throw new Error(`u16 fold: date caption below the ${data.vh}px fold: ${JSON.stringify(d)}`);
  }
  observations.push({ u16OverviewFold: data });
  log(`u16 overview fold: ${cards.length} cards + dates above ${data.vh}px`);
}

// Independent common-annual expectation from the live API (mirrors
// views.annual_comparison: max-vintage per (year, month), only years with all
// 12 months OBSERVED, common = complete for EVERY selected economy).
async function annualMeanExpectation(indicatorId, countries) {
  const perCountry = {};
  for (const c of countries) {
    const rows = await apiObs(indicatorId, c);
    const byYear = new Map();
    for (const r of rows) {
      if (r.frequency !== "monthly") continue;
      const y = Number(r.period.slice(0, 4)), m = Number(r.period.slice(5, 7));
      if (!byYear.has(y)) byYear.set(y, new Map());
      byYear.get(y).set(m, r.value);
    }
    const complete = [];
    for (const [y, months] of byYear) {
      const observed = [...months.values()].filter((v) => v !== null);
      if (observed.length === 12) complete.push({ year: y, mean: observed.reduce((s, v) => s + v, 0) / 12 });
    }
    complete.sort((a, b) => a.year - b.year);
    perCountry[c] = complete;
  }
  const sets = countries.map((c) => new Set(perCountry[c].map((e) => e.year)));
  const common = [...sets[0]].filter((y) => sets.every((s) => s.has(y))).sort((a, b) => a - b);
  return { perCountry, common, latest: common.length ? common[common.length - 1] : null };
}

// Drive the NEW in-page mobile chart-mode radio (key chart-display-mode-inline,
// inside the "Chart display mode" expander in the MAIN area - reachable on a
// phone without opening the collapsed sidebar). Syncs the sidebar selectbox.
async function setInlineDisplayMode(page, label, observations, scope) {
  const group = page.locator(".st-key-chart-display-mode-inline").first();
  const exp = page.locator('[data-testid="stExpander"]').filter({ has: page.locator(".st-key-chart-display-mode-inline") }).first();
  await exp.waitFor({ timeout: STEP_TIMEOUT });
  await exp.scrollIntoViewIfNeeded().catch(() => {});
  const opts = group.locator('[data-testid="stRadioOption"]');
  if (!(await opts.first().isVisible().catch(() => false))) {
    await exp.locator("summary").click();
    await opts.first().waitFor({ state: "visible", timeout: STEP_TIMEOUT });
  }
  const texts = await opts.evaluateAll((els) => els.map((el) => (el.textContent || "").trim()));
  if (!sameJson(texts, MODE_LABELS))
    throw new Error(`inline mode options ${JSON.stringify(texts)} != ${JSON.stringify(MODE_LABELS)}`);
  await opts.nth(MODE_LABELS.indexOf(label)).click();
  await page.waitForFunction((lbl) => {
    const els = [...document.querySelectorAll('.st-key-chart-display-mode-inline [data-testid="stRadioOption"]')];
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit && (hit.textContent || "").trim() === lbl;
  }, label, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1500);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after inline mode switch to "${label}" (${scope})`);
  observations.push({ inlineDisplayModeSwitch: scope, label, stExceptionWidgets: exc });
  log(`inline chart mode -> ${label} (${scope})`);
}

// Toggle a keyed checkbox to a target state (idempotent; content-confirmed).
async function setKeyedCheckbox(page, key, checked, observations, scope) {
  const cb = page.locator(`.st-key-${key}`).first();
  await cb.waitFor({ timeout: STEP_TIMEOUT });
  await cb.scrollIntoViewIfNeeded().catch(() => {});
  const input = cb.locator('input[type="checkbox"]').first();
  if ((await input.isChecked()) !== checked) {
    await cb.click();
    await page.waitForTimeout(2200);
  }
  if ((await input.isChecked()) !== checked) throw new Error(`checkbox ${key} did not reach ${checked} (${scope})`);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after checkbox ${key} (${scope})`);
  observations.push({ keyedCheckbox: scope, key, checked, stExceptionWidgets: exc });
}

// U16 research results-first: the fit table renders BEFORE the matched-pairs
// and exclusions tables. Streamlit does NOT emit .st-key- wrappers for
// st.dataframe (only widgets/plotly/buttons), so the three tables are located
// by their sr-only accessibility-grid header signatures (column_config DISPLAY
// labels) and ordered by live vertical position. The sr-only grid IS
// horizontally virtualized (trailing columns such as "status" drop out of the
// rendered window), so the fit table is matched by its stable LEFT prefix
// n/slope/intercept + "Pearson r" — unique vs the window table ("window" first).
async function assertResearchResultsOrder(page, observations) {
  const scan = () => {
    const norm = (s) => (s || "").replace(/\s+/g, " ").trim();
    const isFit = (h) => h[0] === "n" && h[1] === "slope" && h[2] === "intercept" && h.includes("Pearson r");
    const out = { fit: null, pairs: null, excl: null };
    for (const df of document.querySelectorAll('[data-testid="stDataFrame"]')) {
      const grid = df.querySelector('[role="grid"]');
      if (!grid) continue;
      const h = [...grid.querySelectorAll('[role="columnheader"]')].map((x) => norm(x.textContent));
      const top = df.getBoundingClientRect().top;
      if (isFit(h)) out.fit = top;
      else if (h[0] === "Country" && h.includes("X value") && h.includes("X evidence")) out.pairs = top;
      else if (h[0] === "Country" && h.includes("Leg") && h.includes("Reason") && h.includes("Detail")) out.excl = top;
    }
    return out;
  };
  await page.waitForFunction(() => {
    const norm = (s) => (s || "").replace(/\s+/g, " ").trim();
    const isFit = (h) => h[0] === "n" && h[1] === "slope" && h[2] === "intercept" && h.includes("Pearson r");
    let fit = false, pairs = false, excl = false;
    for (const df of document.querySelectorAll('[data-testid="stDataFrame"]')) {
      const grid = df.querySelector('[role="grid"]');
      if (!grid) continue;
      const h = [...grid.querySelectorAll('[role="columnheader"]')].map((x) => norm(x.textContent));
      if (isFit(h)) fit = true;
      else if (h[0] === "Country" && h.includes("X value") && h.includes("X evidence")) pairs = true;
      else if (h[0] === "Country" && h.includes("Leg") && h.includes("Reason") && h.includes("Detail")) excl = true;
    }
    return fit && pairs && excl;
  }, null, { timeout: STEP_TIMEOUT });
  const order = await page.evaluate(scan);
  if (order.fit === null || order.pairs === null || order.excl === null)
    throw new Error(`u16 research: fit/pairs/exclusions tables not all present: ${JSON.stringify(order)}`);
  if (!(order.fit < order.pairs && order.pairs < order.excl))
    throw new Error(`u16 research results not first: ${JSON.stringify(order)}`);
  observations.push({ u16ResearchResultsOrder: order });
  log(`u16 research order: fit ${Math.round(order.fit)} < pairs ${Math.round(order.pairs)} < exclusions ${Math.round(order.excl)}`);
}

// Failed chart bundle (isolated context): the Plotly JS bundle is route-blocked
// and the COMPACT U16 Overview must still show the component-free native
// summary + the four headline cards (no stException). The blocked asset's
// console/page noise is recorded as an observation, never a session failure.
async function assertOverviewFallbackUnderPlotlyBlock(browser, name, shots, observations) {
  const ctx = await browser.newContext({ viewport: DESKTOP });
  await ctx.route(/plotly/i, (route) => route.abort());
  const rec = attachRecorder(ctx, `${name}-plotly-block`);
  const page = await ctx.newPage();
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  await page.locator('[data-testid="stMetric"]:visible').filter({ hasText: USA_CARDS[0].value }).first().waitFor({ timeout: STEP_TIMEOUT });
  const preamble = await page.getByText(SUMMARY_PREAMBLE, { exact: false }).count();
  const valueBullets = await page.locator('[data-testid="stMarkdownContainer"]').filter({ hasText: /vintage/ }).count();
  const metrics = await visibleText(page, '[data-testid="stMetric"]');
  const exc = await page.locator('[data-testid="stException"]').count();
  const plotly = await page.locator(".js-plotly-plot:visible").count();
  const file = path.join(EVID_DIR, `${name}-overview-plotly-blocked.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: file, fullPage: true });
  shots.push(file);
  observations.push({
    u16PlotlyBlockedFallback: { preamble, valueBullets, plotlyVisible: plotly, stExceptionWidgets: exc, consoleErrors: rec.consoleErrors.length, pageErrors: rec.pageErrors.length },
  });
  await ctx.close();
  if (preamble === 0 || valueBullets === 0) throw new Error("u16: native summary missing under a blocked Plotly bundle");
  for (const c of USA_CARDS) if (!metrics.includes(c.value)) throw new Error(`u16: card "${c.label}" value missing under a blocked Plotly bundle`);
  if (exc > 0) throw new Error("u16: stException under a blocked Plotly bundle");
  log(`u16 plotly-blocked fallback: preamble=${preamble} valueBullets=${valueBullets} cards=4 plotly=${plotly} exceptions=${exc}`);
}

// U16 changed-flow session on REAL data: the compact first screen (four cards
// + dates above the desktop fold, collapsible technical detail, decorative
// sparkline, native fallback first), the obvious in-page mobile chart-mode
// entry synced two ways, the preserved Brazil 5-point 0/0/4 bridges, the
// monthly common-annual basis (derived 12-month mean vs an independent API
// calculation, definition + incompatible coverage + no-common state), the
// mixed latest-date notice, research results-before-tables with byte-identical
// exports across modes, the collapsed provenance full-vintage table, and a
// blocked-Plotly-bundle fallback check. Before/after desktop + mobile captures.
// Briefing inspected only (no paid generation).
async function runU16Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let apiRequests = 0;
  page.on("request", (r) => { if (r.url().includes("/observations")) apiRequests += 1; });

  log(`session ${name} (u16-dashboard-ux): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  await page.waitForFunction((n) => document.querySelectorAll('[role="tab"]').length >= n, TABS.length + 1, { timeout: STEP_TIMEOUT });
  steps.push("initial-load");

  // --- (1) Overview first screen: four cards + dates above the desktop fold ---
  await assertOverviewActive(page, "u16-entry", USA_CARDS[0].value, observations);
  await assertOverviewCards(page, "u16-USA", USA_CARDS, observations);
  await assertOverviewFold(page, USA_CARDS, observations);
  // Collapsible technical detail + the decorative TEXT sparkline (no 5th figure).
  for (const title of ["Card details — frequency, vintage, evidence, quality", "Methodology & reading guide"]) {
    const n = await page.locator('[data-testid="stExpander"]').filter({ hasText: title }).count();
    if (n < 1) throw new Error(`u16 overview expander missing: "${title}"`);
  }
  const sparkGlyphs = await page.locator('[data-testid="stCaptionContainer"]:visible').evaluateAll((els) =>
    els.some((el) => { const t = (el.textContent || "").trim(); return t.length >= 2 && /^[▁▂▃▄▅▆▇█·]+$/.test(t); }));
  if (!sparkGlyphs) throw new Error("u16 overview: no decorative unicode sparkline caption rendered");
  observations.push({ u16OverviewSparkline: sparkGlyphs });
  await assertTextSummary(page, OVERVIEW_TAB, observations, { requireValue: true });
  await assertTrendCharts(page, "u16-USA", USA_CARDS.filter((c) => c.value !== "Unavailable").length, observations);
  await fullShot(page, `${name}-overview-desktop-after`, shots);
  steps.push("overview-four-cards+dates-above-fold+sparkline+native-first");

  // --- (2) Missing rates: BRA policy rate is an explicit Unavailable card ---
  await selectEconomy(page, "BRA");
  await assertOverviewCards(page, "u16-BRA", BRA_CARDS, observations);
  await assertTrendCharts(page, "u16-BRA", BRA_CARDS.filter((c) => c.value !== "Unavailable").length, observations);
  await fullShot(page, `${name}-overview-bra-unavailable`, shots);
  await selectEconomy(page, "USA");
  await assertOverviewCards(page, "u16-USA-restored", USA_CARDS, observations);
  steps.push("bra-unavailable-policy-rate");

  // --- (3) Mobile 390x844: in-page chart-mode entry, no sidebar, no overflow ---
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  let overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u16 mobile overview overflow: ${JSON.stringify(overflow)}`);
  const mobCaps = await visibleText(page, '[data-testid="stCaptionContainer"]');
  if (!mobCaps.includes(SUMMARY_PREAMBLE)) throw new Error("u16 mobile: native summary missing");
  // The in-page radio defaults to Continuous Segments and offers the three modes.
  const inlineGroup = page.locator(".st-key-chart-display-mode-inline").first();
  const inlineExp = page.locator('[data-testid="stExpander"]').filter({ has: page.locator(".st-key-chart-display-mode-inline") }).first();
  await inlineExp.scrollIntoViewIfNeeded().catch(() => {});
  if (!(await inlineGroup.locator('[data-testid="stRadioOption"]').first().isVisible().catch(() => false))) {
    await inlineExp.locator("summary").click();
    await inlineGroup.locator('[data-testid="stRadioOption"]').first().waitFor({ state: "visible", timeout: STEP_TIMEOUT });
  }
  const inlineDefault = await inlineGroup.locator('[data-testid="stRadioOption"]').evaluateAll((els) => {
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit ? (hit.textContent || "").trim() : null;
  });
  if (inlineDefault !== "Continuous Segments") throw new Error(`u16 mobile inline default "${inlineDefault}" != Continuous Segments`);
  await setInlineDisplayMode(page, "Connect All Observations", observations, "u16-mobile-connect-all");
  if (!(await noteVisible(page))) throw new Error("u16 mobile: CONNECT_ALL_NOTE did not reach the main area");
  if ((await displayModeValue(page)) !== "Connect All Observations") throw new Error("u16 mobile: inline radio did not sync the sidebar selectbox");
  await setInlineDisplayMode(page, "Observed Points", observations, "u16-mobile-observed");
  if ((await displayModeValue(page)) !== "Observed Points") throw new Error("u16 mobile: observed-points sync failed");
  await setInlineDisplayMode(page, "Continuous Segments", observations, "u16-mobile-restore");
  overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u16 mobile mode-entry overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("u16 mobile: stException on the overview mode entry");
  const mobShot = path.join(EVID_DIR, `${name}-overview-mobile-after.png`);
  if (!NO_CAPTURE) await page.screenshot({ path: mobShot, fullPage: false });
  shots.push(mobShot);
  observations.push({ u16MobileOverview: MOBILE, ...overflow, inlineDefault, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-in-page-chart-mode-entry-synced-no-overflow");

  // --- (4) Preserved Brazil 5-point survey: 0 / 0 / 4 gap bridges via the radio ---
  await clickTab(page, COUNTRY_TAB, `${name}-country-bra`, shots, observations, { checkSummary: true });
  await selectCountry(page, "BRA");
  const surveyRows = await apiObs("account_ownership_pct", "BRA");
  const surveyObserved = surveyRows.filter((r) => r.value !== null).length;
  if (surveyObserved !== PINS.survey.observedValues) throw new Error(`u16 BRA survey observed ${surveyObserved} != ${PINS.survey.observedValues}`);
  const surveyBridges = expectedBridges(surveyRows).length;
  if (surveyBridges !== PINS.survey.bridgesPerCountry) throw new Error(`u16 BRA survey expected bridges ${surveyBridges} != ${PINS.survey.bridgesPerCountry}`);
  const countryChart = () => extractComparisonChart(page, "country-view-chart");
  const waitBridges = (n) => page.waitForFunction((count) => {
    const el = document.querySelector(".st-key-country-view-chart .js-plotly-plot");
    if (!el || el.getClientRects().length === 0) return false;
    return (el.data || []).filter((t) => t.mode === "lines" && t.hoverinfo === "skip" && t.x.length === 2).length === count;
  }, n, { timeout: STEP_TIMEOUT });
  // Continuous (default): one analytical line, ZERO bridges.
  await waitBridges(0);
  let cc = await countryChart();
  if (cc.traces.filter(isAnalytical).length !== 1) throw new Error("u16 BRA continuous: analytical line missing");
  if (cc.traces.filter(isBridge).length !== 0) throw new Error("u16 BRA continuous: unexpected bridges");
  // Observed Points: five markers, ZERO bridges.
  await setInlineDisplayMode(page, "Observed Points", observations, "u16-bra-observed");
  await page.waitForFunction(() => {
    const el = document.querySelector(".st-key-country-view-chart .js-plotly-plot");
    return el && el.getClientRects().length > 0 && (el.data || []).every((t) => t.mode === "markers");
  }, { timeout: STEP_TIMEOUT });
  cc = await countryChart();
  // U04.1 contract (pinned by u041): Observed Points is ONE markers-only trace
  // over the FULL served grid - missing values stay null and are never drawn,
  // interpolated or zero-filled. The FIVE observed waves are the five non-null
  // values; x/y must be identical to the served grid (not a 5-point subset).
  if (!normText(cc.title).includes("Account ownership"))
    throw new Error(`u16 BRA country indicator is not the survey series: "${cc.title}"`);
  const opTraces = cc.traces.filter((t) => t.mode === "markers");
  if (opTraces.length !== 1) throw new Error(`u16 BRA observed: ${opTraces.length} markers traces != 1`);
  if (!sameJson(opTraces[0].x, surveyRows.map((r) => r.period)) || !sameJson(opTraces[0].y, surveyRows.map((r) => r.value)))
    throw new Error("u16 BRA observed: trace data differs from the served grid");
  const observedPoints = opTraces[0].y.filter((v) => v !== null).length;
  if (observedPoints !== PINS.survey.observedValues) throw new Error(`u16 BRA observed points ${observedPoints} != ${PINS.survey.observedValues}`);
  if (cc.traces.filter(isBridge).length !== 0) throw new Error("u16 BRA observed: unexpected bridges");
  // Connect All: exactly FOUR dashed visual-only bridges between genuine endpoints.
  await setInlineDisplayMode(page, "Connect All Observations", observations, "u16-bra-connect-all");
  await waitBridges(PINS.survey.bridgesPerCountry);
  cc = await countryChart();
  const gotBridges = cc.traces.filter(isBridge).map((b) => ({ x: b.x, y: b.y })).sort((a, b) => (a.x[0] < b.x[0] ? -1 : 1));
  if (!sameJson(gotBridges, expectedBridges(surveyRows))) throw new Error("u16 BRA connect-all bridges != API-derived genuine endpoints");
  for (const b of cc.traces.filter(isBridge)) {
    if (b.dash !== "dash" || b.showlegend !== false || b.hoverinfo !== "skip") throw new Error("u16 BRA bridge not visual-only dashed");
  }
  observations.push({ u16BrazilSurvey: { observed: surveyObserved, grid: surveyRows.length, bridgesObserved: 0, bridgesContinuous: 0, bridgesConnectAll: PINS.survey.bridgesPerCountry } });
  await chartShot(page, "country-view-chart", `${name}-bra-connect-all-bridges`, shots);
  await setInlineDisplayMode(page, "Continuous Segments", observations, "u16-bra-restore");
  steps.push(`brazil-${PINS.survey.observedValues}-point-0-0-${PINS.survey.bridgesPerCountry}-bridges-preserved`);

  // --- (5) Mixed latest dates: cpi latest-available names each economy's date ---
  await clickTab(page, COMPARISON_TAB, `${name}-comparison-cpi`, shots, observations, { checkSummary: true });
  await selectIndicator(page, "Consumer price inflation");
  await pressPreset(page, PRESETS[2].label, REGISTERED, observations, "u16-cpi-all", { lineChart: false });
  await setComparisonView(page, "Common-period bar", observations, "u16-cpi-bar");
  await setKeyedCheckbox(page, "comparison-latest-available-cpi_inflation", true, observations, "u16-cpi-latest");
  const cpiCaps = (await visibleCaptions(page)).map(normText);
  if (!cpiCaps.some((t) => t === normText(LATEST_AVAILABLE_NOTE))) throw new Error("u16 cpi: latest-available note missing");
  const mixed = cpiCaps.find((t) => t.includes("Latest available dates differ:"));
  if (!mixed) throw new Error("u16 cpi: mixed latest-date notice missing");
  if (!mixed.includes(`USA ${PINS.u05.usaCpiLatest}`) || !mixed.includes(PINS.u05.otherCpiLatest))
    throw new Error(`u16 cpi: mixed-date notice does not name the differing dates (USA ${PINS.u05.usaCpiLatest} / ${PINS.u05.otherCpiLatest}): "${mixed}"`);
  observations.push({ u16MixedLatestDates: mixed });
  await fullShot(page, `${name}-cpi-mixed-latest-dates`, shots);
  await setKeyedCheckbox(page, "comparison-latest-available-cpi_inflation", false, observations, "u16-cpi-common");
  steps.push("cpi-mixed-latest-dates-named");

  // --- (6) Common-annual basis (monthly): derived 12-month mean vs the API ---
  await selectIndicator(page, "Short-term policy rate");
  await pressPreset(page, PRESETS[0].label, ["USA"], observations, "u16-rate-usa", { lineChart: false });
  await setComparisonView(page, "Common-period bar", observations, "u16-rate-bar");
  // The annual-basis control is monthly-only and OFF by default.
  const annualCb = page.locator(".st-key-comparison-annual-basis-policy_rate").first();
  await annualCb.waitFor({ timeout: STEP_TIMEOUT });
  if (await annualCb.locator('input[type="checkbox"]').isChecked()) throw new Error("u16: annual basis not OFF by default");
  const annualExp = await annualMeanExpectation("policy_rate", ["USA"]);
  if (annualExp.latest === null) throw new Error("u16: USA policy_rate has no complete annual year in the live data");
  await setKeyedCheckbox(page, "comparison-annual-basis-policy_rate", true, observations, "u16-rate-annual-on");
  const rateCaps = (await visibleCaptions(page)).map(normText);
  if (!rateCaps.some((t) => t.includes("Annual mean = the arithmetic mean of the 12 observed month-end values")))
    throw new Error("u16 annual: conversion definition not disclosed");
  if (!rateCaps.some((t) => t.includes("Only years with all 12 months observed for every compared economy")))
    throw new Error("u16 annual: 12-complete-month rule not disclosed");
  const annualBar = await extractComparisonChart(page, VIEW_KEYS["Common-period bar"]);
  if (!annualBar.title.includes(`common annual mean ${annualExp.latest}`))
    throw new Error(`u16 annual bar title "${annualBar.title}" != common annual mean ${annualExp.latest}`);
  const usaMean = annualExp.perCountry.USA.find((e) => e.year === annualExp.latest).mean;
  if (!closeEnough(annualBar.traces[0].y[0], usaMean, 1e-9))
    throw new Error(`u16 annual bar y ${annualBar.traces[0].y[0]} != independent 12-month mean ${usaMean}`);
  // The latest partial year is named explicitly (never partial-averaged).
  const covNote = rateCaps.find((t) => t.includes("Excluded incomplete years"));
  if (!covNote) throw new Error("u16 annual: incompatible-coverage note missing");
  observations.push({ u16CommonAnnual: { year: annualExp.latest, mean: usaMean, barY: annualBar.traces[0].y[0], coverageNote: covNote.slice(0, 120) } });
  await fullShot(page, `${name}-policy-annual-mean`, shots);
  // Add BRA (no policy rows): no common complete year -> explicit recovery.
  await addCountry(page, "BRA");
  await page.waitForFunction(() => [...document.querySelectorAll('[data-testid="stAlert"]')].some((el) => el.getClientRects().length > 0 && (el.textContent || "").includes("No common complete annual year")), { timeout: STEP_TIMEOUT });
  const noCommon = (await page.locator('[data-testid="stAlert"]:visible').allInnerTexts()).join("\n");
  if (!noCommon.includes("No common complete annual year.")) throw new Error("u16 annual: no-common recovery message missing");
  observations.push({ u16NoCommonAnnual: normText(noCommon).slice(0, 160) });
  await fullShot(page, `${name}-policy-annual-no-common`, shots);
  await setKeyedCheckbox(page, "comparison-annual-basis-policy_rate", false, observations, "u16-rate-annual-off");
  await pressPreset(page, PRESETS[0].label, ["USA"], observations, "u16-rate-reset", { lineChart: false });
  steps.push("monthly-common-annual-mean-definition-coverage-no-common");

  // --- (7) Research results-first + byte-identical exports across modes ---
  await clickTab(page, RESEARCH_TAB, `${name}-research`, shots, observations, { checkSummary: true });
  await assertResearchResultsOrder(page, observations);
  const fitGrid = await readGridByHeaders(page, FIT_TABLE_HEADERS, "u16-fit-table");
  if (fitGrid.rows.length !== 1) throw new Error(`u16 fit table rows ${fitGrid.rows.length} != 1`);
  const pairsTbl = await researchPairsTable(page);
  const csvA = await capturePairsCsv(page, "u16-export-continuous");
  if (!(csvA.dataRows === pairsTbl.ariaRowCount || csvA.dataRows === pairsTbl.ariaRowCount - 1))
    throw new Error(`u16 pairs CSV rows ${csvA.dataRows} != table ${pairsTbl.ariaRowCount}`);
  const reqBeforeMode = apiRequests;
  await setInlineDisplayMode(page, "Connect All Observations", observations, "u16-research-connect-all");
  const csvB = await capturePairsCsv(page, "u16-export-connect-all");
  if (csvB.content !== csvA.content) throw new Error("u16: pairs CSV changed across display modes (exports must be byte-identical)");
  if (apiRequests !== reqBeforeMode) throw new Error(`u16: research mode switch cost ${apiRequests - reqBeforeMode} extra API requests`);
  await setInlineDisplayMode(page, "Continuous Segments", observations, "u16-research-restore");
  observations.push({ u16ResearchExport: { rows: csvA.dataRows, identicalAcrossModes: true, extraApiRequests: apiRequests - reqBeforeMode } });
  await fullShot(page, `${name}-research-results-first`, shots);
  steps.push("research-results-before-tables-identical-exports");

  // --- (8) Provenance: full-vintage table collapsed; revision/replay lead ---
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations);
  const provExp = page.locator('[data-testid="stExpander"]').filter({ hasText: "Full vintage table" }).first();
  await provExp.waitFor({ timeout: STEP_TIMEOUT });
  // Streamlit clips collapsed expander content inside a zero-height wrapper, so
  // the inner glide frame KEEPS layout rects and isVisible() stays true even
  // when closed. The authoritative collapse signal is <details open> (verified
  // against a live screenshot: closed chevron, table not painted).
  const provDetailsOpen = () => {
    const exp = [...document.querySelectorAll('[data-testid="stExpander"]')].find((e) => (e.textContent || "").includes("Full vintage table"));
    const d = exp && exp.querySelector("details");
    return !!d && d.hasAttribute("open");
  };
  if (await page.evaluate(provDetailsOpen)) throw new Error("u16 provenance: full-vintage table not collapsed by default");
  // st.subheader renders as DIV[data-testid=stHeading] in Streamlit 1.68.
  const provSubs = await page.locator('[data-testid="stHeading"]:visible').allInnerTexts();
  if (!provSubs.some((t) => t.includes("Revision explorer")) || !provSubs.some((t) => t.includes("Historical replay")))
    throw new Error(`u16 provenance: revision/replay sections not leading: ${JSON.stringify(provSubs)}`);
  await provExp.locator("summary").click();
  await page.waitForFunction(provDetailsOpen, null, { timeout: STEP_TIMEOUT });
  // glide renders a VISIBLE canvas + a permanently sr-only [role=grid]; wait
  // for ATTACHMENT (never visibility) and read aria-rowcount as an attribute.
  const provGrid = provExp.locator('[role="grid"]').first();
  await provGrid.waitFor({ state: "attached", timeout: STEP_TIMEOUT });
  const provRows = Number(await provGrid.evaluate((el) => el.getAttribute("aria-rowcount")));
  if (!(provRows > 1)) throw new Error("u16 provenance: expanded full-vintage grid empty");
  observations.push({ u16ProvenanceCollapsed: { collapsedByDefault: true, expandedAriaRowCount: provRows } });
  await fullShot(page, `${name}-provenance-full-vintage-expanded`, shots);
  await provExp.locator("summary").click(); // collapse again
  await page.waitForFunction(() => {
    const exp = [...document.querySelectorAll('[data-testid="stExpander"]')].find((e) => (e.textContent || "").includes("Full vintage table"));
    const d = exp && exp.querySelector("details");
    return !!d && !d.hasAttribute("open");
  }, null, { timeout: STEP_TIMEOUT });
  steps.push("provenance-full-vintage-collapsed-revision-replay-lead");

  // --- (9) Failed chart bundle: native fallback survives (isolated context) ---
  await assertOverviewFallbackUnderPlotlyBlock(browser, name, shots, observations);
  steps.push("plotly-bundle-blocked-native-fallback-survives");

  // --- (10) Revisit all tabs; briefing inspected only (no paid generation) ---
  await clickTab(page, OVERVIEW_TAB, `${name}-overview-final`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  observations.push({ u16TotalApiRequests: apiRequests });
  steps.push("all-tabs-revisited-briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u16-dashboard-ux",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U16.3: Overview layout legibility (fold at two desktop sizes, mobile ----
// stack, rounded-card vs raw-table reconciliation, request neutrality).

// The 13 ordered Country-table display headers (column_config labels; the
// freshness table below it has no "Period"/"Value", so this signature is
// unique). Structural app contract, not a dataset pin.
const U163_COUNTRY_TABLE_HEADERS = [
  "Indicator code", "Period", "Value", "Unit", "Frequency", "Vintage",
  "Evidence", "Quality", "Source", "Role", "Released", "Retrieved", "Missing reason",
];

// U16.3 layout measurement: the four VISIBLE Overview headline cards with
// their rendered boxes, fonts (getComputedStyle) and period captions, at the
// CURRENT viewport. Resets BOTH scroll containers (window + stMain) to the
// top first, so the desktop fold assertions are measured at scrollTop 0 -
// never a scrolled position masquerading as the first screen. The period
// caption is the first date-leading stCaptionContainer in the SAME stColumn
// as the metric (the sparkline/source captions never lead with a date).
async function overviewCardBoxes(page) {
  await page.evaluate(() => {
    window.scrollTo(0, 0);
    const main = document.querySelector('[data-testid="stMain"]');
    if (main) main.scrollTop = 0;
  });
  await page.waitForTimeout(600);
  return page.evaluate(() => {
    const vis = (el) => el.getClientRects().length > 0;
    const box = (el) => {
      const r = el.getBoundingClientRect();
      return { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), width: Math.round(r.width) };
    };
    const metrics = [...document.querySelectorAll('[data-testid="stMetric"]')].filter(vis);
    const cards = metrics.map((el) => {
      const valueEl = el.querySelector('[data-testid="stMetricValue"]');
      const labelEl = el.querySelector('[data-testid="stMetricLabel"]');
      const col = el.closest('[data-testid="stColumn"]');
      const parent = col ? col.parentElement : null;
      const caps = col ? [...col.querySelectorAll('[data-testid="stCaptionContainer"]')].filter(vis) : [];
      const periodEl = caps.find((c) => /^\d{4}-\d{2}-\d{2}/.test((c.textContent || "").trim()));
      const vs = valueEl ? getComputedStyle(valueEl) : null;
      const ls = labelEl ? getComputedStyle(labelEl) : null;
      // Clipping: any rendered value node whose content overflows its box.
      let clipped = false;
      if (valueEl) {
        for (const n of [valueEl, ...valueEl.querySelectorAll("*")]) {
          if (n.clientWidth > 0 && n.scrollWidth > n.clientWidth) clipped = true;
        }
      }
      return {
        label: labelEl ? (labelEl.textContent || "").trim() : "",
        valueText: valueEl ? (valueEl.textContent || "").trim() : "",
        metric: box(el),
        value: valueEl ? box(valueEl) : null,
        valueFontSize: vs ? vs.fontSize : null,
        valueFontFamily: vs ? vs.fontFamily : null,
        labelFontSize: ls ? ls.fontSize : null,
        clipped,
        periodText: periodEl ? (periodEl.textContent || "").trim() : null,
        period: periodEl ? box(periodEl) : null,
        column: col ? box(col) : null,
        columnParentWidth: parent ? Math.round(parent.getBoundingClientRect().width) : null,
      };
    });
    const main = document.querySelector('[data-testid="stMain"]');
    return {
      vw: window.innerWidth,
      vh: window.innerHeight,
      windowScrollY: Math.round(window.scrollY),
      mainScrollTop: main ? Math.round(main.scrollTop) : null,
      cards,
    };
  });
}

// All four cards (metric AND value AND period caption) fully above the fold
// at scrollTop 0, with a rendered (nonzero) value font. No tolerance slack.
function assertCardsAboveFold(data, scope) {
  if (data.cards.length !== 4)
    throw new Error(`${scope}: expected 4 visible headline cards, saw ${data.cards.length}`);
  if (data.windowScrollY !== 0 || (data.mainScrollTop !== null && data.mainScrollTop !== 0))
    throw new Error(`${scope}: fold measured at a scrolled position (window ${data.windowScrollY} / main ${data.mainScrollTop})`);
  for (const c of data.cards) {
    if (!(c.metric.top >= 0 && c.metric.bottom <= data.vh))
      throw new Error(`${scope}: card "${c.label}" bottom ${c.metric.bottom} below the ${data.vh}px fold`);
    if (!c.value || !(c.value.top >= 0 && c.value.bottom <= data.vh))
      throw new Error(`${scope}: card "${c.label}" value not fully above the ${data.vh}px fold`);
    if (!c.valueFontSize || !(parseFloat(c.valueFontSize) > 0))
      throw new Error(`${scope}: card "${c.label}" value has no rendered font size`);
    if (!c.period) throw new Error(`${scope}: card "${c.label}" period caption not found`);
    if (!(c.period.top >= 0 && c.period.bottom <= data.vh))
      throw new Error(`${scope}: card "${c.label}" period caption below the ${data.vh}px fold`);
  }
}

// The U16.3 compact header status line: served count derived from the SAME
// pins as the cards (unavailable counted out), human provider names, the
// closed freshness vocabulary - and NEVER a raw field code.
async function assertStatusLine(page, cards, observations, scope) {
  const caps = (await visibleCaptions(page)).map(normText);
  const line = caps.find((t) => /\d+ of 4 headline series · .+ · freshness: /.test(t));
  if (!line) throw new Error(`${scope}: overview status line missing among visible captions`);
  const served = cards.filter((c) => c.value !== "Unavailable").length;
  if (!line.startsWith(`${served} of 4 headline series`))
    throw new Error(`${scope}: status line "${line}" does not start with "${served} of 4 headline series"`);
  if (!/freshness: (current|lagging|no data|n\/a)$/.test(line))
    throw new Error(`${scope}: status line freshness cue outside the closed vocabulary: "${line}"`);
  for (const raw of ["world_bank", "fred", "gdp_real_growth", "cpi_inflation", "unemployment_rate", "policy_rate", "FEDFUNDS", "NY.GDP", "FP.CPI", "SL.UEM"]) {
    if (line.includes(raw)) throw new Error(`${scope}: raw field code "${raw}" leaked into the status line`);
  }
  observations.push({ u163StatusLine: { scope, line, served } });
  log(`u163 status line (${scope}): ${line}`);
}

// Narrow the Country view's Indicators multiselect to ONE series so the raw
// table carries the same headline figure. Clear-all first (the default is the
// survey series), then pick the option; readiness is CONTENT-based (the keyed
// Country chart must carry the series title), never a fixed sleep alone.
async function selectCountryIndicatorOnly(page, label) {
  const root = page.locator('[data-testid="stMultiSelect"]')
    .filter({ hasText: "Indicators (one for the chart" }).first();
  await root.waitFor({ timeout: STEP_TIMEOUT });
  const clear = root.locator('[aria-label="Clear all"]').first();
  if (await clear.isVisible().catch(() => false)) {
    await clear.click({ timeout: 10_000 });
    await page.waitForFunction(() => {
      const r = [...document.querySelectorAll('[data-testid="stMultiSelect"]')]
        .find((x) => (x.textContent || "").includes("Indicators (one for the chart"));
      return r && r.querySelectorAll("[data-tag]").length === 0;
    }, { timeout: STEP_TIMEOUT });
    await page.waitForTimeout(1500);
  }
  const input = root.locator("input").first();
  const options = page.locator('[role="option"]');
  // Retry the open: a click landing mid-rerun can be swallowed (U05 lesson).
  let opened = false;
  for (let attempt = 0; attempt < 6 && !opened; attempt++) {
    await input.click({ timeout: 10_000 });
    opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
  }
  if (!opened) throw new Error(`Indicators multiselect did not open for "${label}"`);
  await options.filter({ hasText: label }).first().click();
  await page.waitForFunction((lbl) => {
    const el = document.querySelector(".st-key-country-view-chart .js-plotly-plot");
    if (!el || !el.layout || !el.layout.title) return false;
    return ((el.layout.title.text || "").replace(/<[^>]+>/g, " ")).includes(lbl);
  }, label, { timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1500);
  // Close the options popover: Streamlit's multiselect keeps it OPEN after a
  // selection, and the overlay intercepts the next tab click (u163 step 7
  // lesson: evaluate-only grid reads never dismiss it). Escape dismisses the
  // popover without changing the selection - interaction hygiene only, no
  // assertion touched.
  await page.keyboard.press("Escape");
  await page.waitForTimeout(500);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`stException after Country indicator switch to "${label}"`);
  log(`country indicator narrowed to: ${label}`);
}

// glide-data-grid virtualizes ROWS too (~12-row accessibility window): the
// latest GDP row is the LAST of 66, so scroll the country grid's .dvn-scroller
// to the BOTTOM before readGridByHeaders' horizontal column sweep. The grid
// is identified by its visible "Indicator code"/"Period"/"Value" headers (the
// freshness table has no Period/Value; other tabs' grids are hidden).
async function scrollCountryGridToBottom(page) {
  const scrolled = await page.evaluate(async () => {
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    for (const df of document.querySelectorAll('[data-testid="stDataFrame"]')) {
      if (df.getClientRects().length === 0) continue;
      const grid = df.querySelector('[role="grid"]');
      if (!grid) continue;
      const headers = [...grid.querySelectorAll('[role="columnheader"]')].map((h) => (h.textContent || "").trim());
      if (!(headers.includes("Indicator code") && headers.includes("Period") && headers.includes("Value"))) continue;
      const scroller = df.querySelector(".dvn-scroller");
      if (!scroller) return { found: true, scrolled: false };
      scroller.scrollTop = scroller.scrollHeight;
      scroller.dispatchEvent(new Event("scroll"));
      await sleep(500); // let glide re-render the accessibility row window
      return { found: true, scrolled: true, scrollTop: Math.round(scroller.scrollTop), scrollHeight: Math.round(scroller.scrollHeight) };
    }
    return { found: false };
  });
  if (!scrolled.found)
    throw new Error("u163: country table (Indicator code/Period/Value) not found among visible dataframes");
  return scrolled;
}

// U16.3 changed-flow session on REAL data: the compact status line, the four
// headline cards + dates measured from the LIVE render at 1440x900 (scrollTop
// 0, rendered fonts), no clipping / no horizontal overflow at 1366x768 (the
// prompt's fold target is 1440x900, asserted at full strength in steps 1/6
// and by the u16 session), the 390x844
// one-column mobile stack with the first card readable and no app-level
// horizontal overflow, USA->BRA->USA via the Economy selector, a Research lab
// visit and return, and the displayed rounded GDP card value reconciled
// against the Country table's FULL-precision raw value at the SAME period.
// A request recorder proves zero paid generation calls and no duplicate
// /observations fetch. Briefing inspected only (no paid generation).
async function runU163Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  const obsRequests = [];
  const paidRequests = [];
  page.on("request", (r) => {
    const url = r.url();
    if (url.includes("/observations")) obsRequests.push({ method: r.method(), url });
    if (r.method() === "POST" && (url.includes("/briefing") || url.includes("/generate")))
      paidRequests.push({ method: r.method(), url });
  });

  log(`session ${name} (u163-overview-layout): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // --- (1) Entry: Overview selected, four USA cards + dates, native summary,
  // compact status line, and the LIVE fold measurement at 1440x900.
  await page.waitForFunction(
    (n) => document.querySelectorAll('[role="tab"]').length >= n,
    TABS.length + 1,
    { timeout: STEP_TIMEOUT }
  );
  await assertOverviewActive(page, "u163-entry", USA_CARDS[0].value, observations);
  await assertTextSummary(page, OVERVIEW_TAB, observations, { requireValue: true });
  await assertOverviewCards(page, "u163-USA", USA_CARDS, observations);
  await assertStatusLine(page, USA_CARDS, observations, "u163-USA");
  const desk = await overviewCardBoxes(page);
  assertCardsAboveFold(desk, "u163-fold-1440");
  observations.push({ u163Fold1440: desk });
  await fullShot(page, `${name}-fold-1440x900`, shots);
  steps.push("overview-usa-cards-dates-status-line-fold-1440x900");

  // --- (2) USA -> BRA -> USA via the Economy selector (pins unchanged; BRA
  // policy rate stays the explicit Unavailable card, served count 3 of 4).
  await selectEconomy(page, "BRA");
  await assertOverviewCards(page, "u163-BRA", BRA_CARDS, observations);
  await assertStatusLine(page, BRA_CARDS, observations, "u163-BRA");
  steps.push("bra-switch-unavailable-policy-status-3-of-4");
  await selectEconomy(page, "USA");
  await assertOverviewCards(page, "u163-USA-restored", USA_CARDS, observations);
  steps.push("usa-restored");
  if (paidRequests.length)
    throw new Error(`u163: ${paidRequests.length} paid request(s) during Overview navigation`);

  // --- (3) Research lab visit and return (Overview state kept).
  await clickTab(page, RESEARCH_TAB, `${name}-research`, shots, observations, { checkSummary: true });
  await page.getByRole("tab", { name: OVERVIEW_TAB }).click();
  await page.waitForTimeout(1500);
  await assertOverviewActive(page, "u163-return-from-research", USA_CARDS[0].value, observations);
  steps.push("return-from-research-lab");

  // --- (4) 1366x768 per the prompt: all four cards present, no value
  // clipping, no app-level horizontal overflow. (The prompt's fold target is
  // 1440x900 - asserted at full strength in steps 1 and 6 and by the u16
  // session; at 768 the pinned legend/group-map/tab-bar/native summary sit
  // above the cards, so a full fold there is not the contract.)
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.waitForTimeout(1200);
  const mid = await overviewCardBoxes(page);
  if (mid.cards.length !== 4)
    throw new Error(`u163 1366: expected 4 cards, saw ${mid.cards.length}`);
  for (const c of mid.cards) {
    if (c.clipped)
      throw new Error(`u163 1366: card "${c.label}" value clipped (scrollWidth > clientWidth)`);
  }
  const midOverflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  if (midOverflow.scrollWidth > midOverflow.innerWidth)
    throw new Error(`u163 1366 horizontal overflow: ${JSON.stringify(midOverflow)}`);
  observations.push({ u163NoClipping1366: mid });
  await fullShot(page, `${name}-no-clipping-1366x768`, shots);
  steps.push("1366x768-no-clipping");

  // --- (5) Mobile 390x844: one-column full-width stack, first card value +
  // period in the viewport, no app-level horizontal overflow.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const mob = await overviewCardBoxes(page);
  if (mob.cards.length !== 4)
    throw new Error(`u163 mobile: expected 4 cards, saw ${mob.cards.length}`);
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  if (overflow.scrollWidth > overflow.innerWidth)
    throw new Error(`u163 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  for (const c of mob.cards) {
    if (!c.column || c.columnParentWidth === null)
      throw new Error(`u163 mobile: card "${c.label}" has no stColumn box`);
    if (c.column.width < 0.9 * c.columnParentWidth)
      throw new Error(`u163 mobile: card "${c.label}" column ${c.column.width}px not full width (parent ${c.columnParentWidth}px)`);
  }
  const stacked = [...mob.cards].sort((a, b) => a.column.top - b.column.top);
  for (let i = 1; i < stacked.length; i++) {
    if (stacked[i].column.top < stacked[i - 1].column.bottom - 2)
      throw new Error(`u163 mobile: cards not stacked one column ("${stacked[i - 1].label}" bottom ${stacked[i - 1].column.bottom} vs "${stacked[i].label}" top ${stacked[i].column.top})`);
  }
  const firstAtTop = !!(mob.cards[0].value && mob.cards[0].period &&
    mob.cards[0].value.top >= 0 && mob.cards[0].value.bottom <= mob.vh &&
    mob.cards[0].period.top >= 0 && mob.cards[0].period.bottom <= mob.vh);
  await page.locator('[data-testid="stMetric"]:visible').first().scrollIntoViewIfNeeded();
  await page.waitForTimeout(500);
  const first = await page.evaluate(() => {
    const vis = (el) => el.getClientRects().length > 0;
    const m = [...document.querySelectorAll('[data-testid="stMetric"]')].filter(vis)[0];
    const v = m.querySelector('[data-testid="stMetricValue"]');
    const col = m.closest('[data-testid="stColumn"]');
    const p = [...col.querySelectorAll('[data-testid="stCaptionContainer"]')].filter(vis)
      .find((c) => /^\d{4}-\d{2}-\d{2}/.test((c.textContent || "").trim()));
    const b = (el) => { const r = el.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom) }; };
    return {
      vh: window.innerHeight,
      label: (m.querySelector('[data-testid="stMetricLabel"]').textContent || "").trim(),
      value: b(v),
      period: p ? b(p) : null,
    };
  });
  if (!(first.value.top >= 0 && first.value.bottom <= first.vh))
    throw new Error(`u163 mobile: first card value not in the viewport: ${JSON.stringify(first)}`);
  if (!first.period || !(first.period.top >= 0 && first.period.bottom <= first.vh))
    throw new Error(`u163 mobile: first card period caption not in the viewport: ${JSON.stringify(first)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("u163: stException on mobile Overview");
  observations.push({
    u163Mobile: { viewport: MOBILE, ...overflow, stackedOneColumn: true, firstCardVisibleAtTop: firstAtTop, firstCard: first, stExceptionWidgets: mobExc },
  });
  await fullShot(page, `${name}-mobile-390x844`, shots);
  steps.push("mobile-stacked-one-column-first-card-visible-no-overflow");

  // --- (6) Rounded card vs FULL-precision Country table (same period). The
  // displayed GDP number is read from the LIVE Overview DOM; the raw value
  // from the Country table's last row (rows sort by indicator, period).
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  const restored = await overviewCardBoxes(page);
  assertCardsAboveFold(restored, "u163-fold-1440-restored");
  const gdpCard = restored.cards.find((c) => c.label === USA_CARDS[0].label);
  if (!gdpCard) throw new Error("u163: GDP headline card not found for reconciliation");
  const numMatch = gdpCard.valueText.match(/^-?\d+(?:\.\d+)?/);
  if (!numMatch) throw new Error(`u163: GDP card value "${gdpCard.valueText}" has no leading number`);
  const displayed = Number(numMatch[0]);
  const cardPeriod = (gdpCard.periodText || "").slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(cardPeriod))
    throw new Error(`u163: GDP card period caption missing: "${gdpCard.periodText}"`);
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await selectCountry(page, "USA");
  await selectCountryIndicatorOnly(page, "Real GDP growth");
  const gridScroll = await scrollCountryGridToBottom(page);
  const grid = await readGridByHeaders(page, U163_COUNTRY_TABLE_HEADERS, "u163-country-table");
  const row = grid.rows.find((r) => r[0] === "gdp_real_growth" && r[1] === cardPeriod);
  if (!row)
    throw new Error(`u163: Country table has no gdp_real_growth row at ${cardPeriod} (rows=${grid.rows.length}, ariaRowCount=${grid.ariaRowCount})`);
  const rawText = row[2];
  const raw = Number(rawText);
  if (!Number.isFinite(raw))
    throw new Error(`u163: Country table raw value "${rawText}" is not a number`);
  const rounded = Math.round(raw * 100) / 100;
  if (rounded !== displayed)
    throw new Error(`u163: rounded table value ${rounded} != displayed card value ${displayed} (raw "${rawText}")`);
  if (raw !== rounded && rawText === String(rounded))
    throw new Error(`u163: Country table value pre-rounded to "${rawText}" (full precision required)`);
  observations.push({
    u163CardTableReconcile: { period: cardPeriod, displayed, raw: rawText, rounded, gridScroll, ariaRowCount: grid.ariaRowCount },
  });
  await fullShot(page, `${name}-country-table-reconciled`, shots);
  steps.push("rounded-card-reconciled-to-full-precision-country-table");

  // --- (7) Briefing inspected only; request neutrality for the WHOLE session.
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  const dupCounts = {};
  for (const r of obsRequests) {
    const k = `${r.method} ${r.url}`;
    dupCounts[k] = (dupCounts[k] || 0) + 1;
  }
  const duplicates = Object.entries(dupCounts).filter(([, n]) => n > 1);
  if (duplicates.length)
    throw new Error(`u163: duplicate /observations requests: ${JSON.stringify(duplicates)}`);
  if (paidRequests.length)
    throw new Error(`u163: ${paidRequests.length} paid generation request(s) without a click`);
  observations.push({
    u163Requests: { observations: obsRequests.length, duplicateObservations: duplicates.length, paid: paidRequests.length },
  });
  steps.push("briefing-inspected-only-zero-paid-no-duplicate-observations");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u163-overview-layout",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// U16.4 changed-flow session on REAL data: the Comparison chart system. The
// NEW prominent one-click recovery button in the empty-intersection state
// (USA-only policy rate, BRA+CHN selected -> "Select 1 covered: USA"), its
// click refreshing the chart to the covered selection (no stale figure), the
// partial-support caption naming an unsupported economy while keeping it in
// the selection, the ten-economy horizontal legend with unambiguous focus
// identity (one 2.5-width focus line + direct label, nine 1.75 context lines),
// common-period bar parity against an independent API expectation, zero extra
// /observations fetch on a pure display/view toggle, mobile 390x844 with no
// app-level horizontal overflow, and request neutrality (zero paid generation,
// no duplicate /observations). Briefing inspected only.
async function runU164Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  const obsRequests = [];
  const paidRequests = [];
  page.on("request", (r) => {
    const url = r.url();
    if (url.includes("/observations")) obsRequests.push({ method: r.method(), url });
    if (r.method() === "POST" && (url.includes("/briefing") || url.includes("/generate")))
      paidRequests.push({ method: r.method(), url });
  });

  log(`session ${name} (u164-chart-comparison): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // --- (1) USA-only policy rate; select two uncovered economies -> the empty
  // intersection carries the NEW prominent recovery button (count + names).
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations, { checkSummary: true });
  await selectIndicator(page, "Short-term policy rate");
  await clearSelection(page);
  await addCountry(page, "BRA");
  await addCountry(page, "CHN");
  await waitSelection(page, ["BRA", "CHN"], "u164-empty-intersection");
  const recover = page.locator(".st-key-comparison-recover-covered button").first();
  await recover.waitFor({ timeout: STEP_TIMEOUT });
  const recoverLabel = (await recover.innerText()).trim();
  if (recoverLabel !== "Select 1 covered: USA")
    throw new Error(`u164 recovery label "${recoverLabel}" != "Select 1 covered: USA"`);
  observations.push({ u164RecoveryButton: { label: recoverLabel, key: "comparison-recover-covered" } });
  steps.push("empty-intersection-recovery-button-count-and-names");

  // --- (2) Click recovery -> selection becomes the covered set, line renders
  // fresh (no stale chart left from the empty state).
  await recover.click();
  await waitSelection(page, ["USA"], "u164-recovered");
  await waitComparisonLine(page, 1, "u164-recovered-line");
  if ((await page.locator('[data-testid="stException"]').count()) > 0)
    throw new Error("u164: stException after recovery click");
  steps.push("recovery-click-selects-covered-refreshes-chart");

  // --- (3) Partial support: add an uncovered economy to a covered one. The
  // caption names it; the selection keeps BOTH; the covered line still draws.
  await addCountry(page, "BRA");
  await waitSelection(page, ["USA", "BRA"], "u164-partial");
  await waitComparisonLine(page, 1, "u164-partial-line");
  const partialCaption = "Not covered for this indicator: BRA (kept in selection; no values inferred).";
  if (!(await captionVisible(page, partialCaption)))
    throw new Error("u164: partial-support caption missing");
  observations.push({ u164PartialCaption: partialCaption });
  steps.push("partial-support-caption-names-unsupported-keeps-selection");

  // --- (4) Dense GDP, all ten covered: horizontal legend, ten entries, one
  // unambiguous focus line (2.5) + direct label, nine context lines (1.75).
  await selectIndicator(page, "Real GDP growth");
  await pressPreset(page, "All covered", REGISTERED, observations, "u164-gdp-all");
  await waitComparisonLine(page, REGISTERED.length, "u164-gdp-10");
  const legendInfo = await page.locator(".st-key-comparison-view-chart .js-plotly-plot").first().evaluate((el) => {
    const analytical = (el.data || []).filter((t) => t.mode === "lines" && t.hoverinfo !== "skip");
    const widths = analytical.map((t) => (t.line && t.line.width) || null);
    return {
      orientation: (el.layout.legend && el.layout.legend.orientation) || null,
      legendEntries: analytical.filter((t) => t.showlegend !== false).length,
      focusWidthCount: widths.filter((w) => w === 2.5).length,
      contextWidthCount: widths.filter((w) => w === 1.75).length,
      annotations: (el.layout.annotations || []).map((a) => a.text),
      autosize: el.layout.autosize === undefined ? null : el.layout.autosize,
      height: el.layout.height === undefined ? null : el.layout.height,
    };
  });
  if (legendInfo.orientation !== "h")
    throw new Error(`u164 legend orientation "${legendInfo.orientation}" != h`);
  if (legendInfo.legendEntries !== REGISTERED.length)
    throw new Error(`u164 legend entries ${legendInfo.legendEntries} != ${REGISTERED.length}`);
  if (legendInfo.focusWidthCount !== 1)
    throw new Error(`u164 focus width 2.5 count ${legendInfo.focusWidthCount} != 1`);
  if (legendInfo.contextWidthCount !== REGISTERED.length - 1)
    throw new Error(`u164 context width 1.75 count ${legendInfo.contextWidthCount} != ${REGISTERED.length - 1}`);
  if (!legendInfo.annotations.some((t) => t && t.includes(REGISTERED[0])))
    throw new Error(`u164 focus annotation missing for ${REGISTERED[0]}`);
  observations.push({ u164LegendFocus: legendInfo });
  steps.push("ten-country-horizontal-legend-focus-identity");

  // --- (5) Common-period bar parity on the default three (independent API).
  await pressPreset(page, "Default (3 covered)", REGISTERED.slice(0, 3), observations, "u164-gdp-3", { lineChart: false });
  const sel3 = await comparisonSelection(page);
  await setComparisonView(page, "Common-period bar", observations, "u164-bar");
  const gdpCommon = await commonPeriodExpectation("gdp_real_growth", sel3);
  const barChart = await extractComparisonChart(page, VIEW_KEYS["Common-period bar"]);
  assertBarChart(barChart, gdpCommon.entries, "u164/bar/common", observations, false);
  steps.push("common-period-bar-independent-api-parity");

  // --- (6) A pure display/view toggle costs NO extra /observations fetch.
  const before = obsRequests.length;
  await setComparisonView(page, "Line", observations, "u164-line-return");
  await waitComparisonLine(page, sel3.length, "u164-line-return");
  await setDisplayMode(page, "Connect All Observations", observations, "u164-connect-all");
  await setDisplayMode(page, "Continuous Segments", observations, "u164-restore");
  if (obsRequests.length !== before)
    throw new Error(`u164: display/view toggle added ${obsRequests.length - before} /observations request(s)`);
  observations.push({ u164FetchNeutrality: { before, after: obsRequests.length } });
  steps.push("display-toggle-zero-extra-observations-fetch");

  // --- (7) Mobile 390x844: no app-level horizontal overflow on the comparison.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  if (overflow.scrollWidth > overflow.innerWidth)
    throw new Error(`u164 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("u164: stException on mobile comparison");
  observations.push({ u164Mobile: { viewport: MOBILE, ...overflow, stExceptionWidgets: mobExc } });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1000);
  steps.push("mobile-390-no-horizontal-overflow");

  // --- (8) Briefing inspected only; request neutrality for the WHOLE session.
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  const dupCounts = {};
  for (const r of obsRequests) {
    const k = `${r.method} ${r.url}`;
    dupCounts[k] = (dupCounts[k] || 0) + 1;
  }
  const duplicates = Object.entries(dupCounts).filter(([, n]) => n > 1);
  if (duplicates.length)
    throw new Error(`u164: duplicate /observations requests: ${JSON.stringify(duplicates)}`);
  if (paidRequests.length)
    throw new Error(`u164: ${paidRequests.length} paid generation request(s) without a click`);
  observations.push({
    u164Requests: { observations: obsRequests.length, duplicateObservations: duplicates.length, paid: paidRequests.length },
  });
  steps.push("briefing-inspected-only-zero-paid-no-duplicate-observations");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u164-chart-comparison",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// U16.5: the one-click research-cases changed flow on real data — four Overview
// cards each open a configured result INLINE (sample period / countries /
// variables / lag / source / size visible), one editable parameter change per
// case, return, and NO stale-sample leakage between cases; mobile 390x844;
// briefing inspect-only, zero paid calls, no duplicate /observations fetch.
async function runU165Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  const obsRequests = [];
  const paidRequests = [];
  page.on("request", (r) => {
    const url = r.url();
    if (url.includes("/observations")) obsRequests.push({ method: r.method(), url });
    if (r.method() === "POST" && (url.includes("/briefing") || url.includes("/generate")))
      paidRequests.push({ method: r.method(), url });
  });

  log(`session ${name} (u165-research-cases): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations, { checkSummary: true });

  const CASES = [
    { id: "phillips_curve", result: "chart", param: "lag" },
    { id: "us_china_gdp", result: "chart", param: "base" },
    { id: "rates_inflation", result: "chart", param: "lag" },
    { id: "policymakers_knew", result: "three-point", param: "cutoff" },
  ];

  // --- (1) four accessible cards present on Overview.
  for (const c of CASES) {
    await page.locator(`.st-key-research-case-open-${c.id} button`).first().waitFor({ timeout: STEP_TIMEOUT });
  }
  observations.push({ u165Cards: CASES.map((c) => c.id) });
  steps.push("four-research-case-cards-present");

  // --- (2) open each case, change one parameter, return; no stale leakage.
  let prev = null;
  for (const c of CASES) {
    await page.locator(`.st-key-research-case-open-${c.id} button`).first().click();
    await page.waitForTimeout(2500);
    const resultLoc = page.locator(`.st-key-research-case-${c.id}-${c.result}`).first();
    await resultLoc.waitFor({ timeout: STEP_TIMEOUT });
    let exc = await page.locator('[data-testid="stException"]').count();
    if (exc > 0) throw new Error(`u165: stException opening ${c.id}`);
    const caps = await visibleCaptions(page);
    const sampleCap = caps.find((t) => t.includes("Sample:") && t.includes("n="));
    if (!sampleCap) throw new Error(`u165: sample caption missing for ${c.id}`);
    if (prev) {
      const stale = await page.locator(`.st-key-research-case-${prev.id}-${prev.result}`).count();
      if (stale > 0) throw new Error(`u165: stale ${prev.id} result leaked into ${c.id}`);
    }
    observations.push({ u165Case: c.id, sampleCaption: sampleCap, stExceptionWidgets: exc });
    steps.push(`open-${c.id}-result-sample-no-leakage`);

    if (c.param === "lag") {
      const input = page.locator(`.st-key-research-case-${c.id}-lag input`).first();
      await input.waitFor({ timeout: STEP_TIMEOUT });
      const next = Number(await input.inputValue()) + 1;
      await input.fill(String(next));
      await input.press("Enter");
      await page.waitForTimeout(2000);
      exc = await page.locator('[data-testid="stException"]').count();
      if (exc > 0) throw new Error(`u165: stException after ${c.id} lag ${next}`);
      const caps2 = await visibleCaptions(page);
      if (!caps2.some((t) => t.includes(`lag ${next}`)))
        throw new Error(`u165: ${c.id} sample caption did not reflect lag ${next}`);
      await resultLoc.waitFor({ timeout: STEP_TIMEOUT });
      observations.push({ u165ParamChange: c.id, param: "lag", value: next });
      steps.push(`change-${c.id}-lag-${next}-result-updates`);
    } else if (c.param === "base") {
      const box = page.locator(`.st-key-research-case-${c.id}-base`).first();
      const options = page.locator('[role="option"]');
      let opened = false;
      for (let attempt = 0; attempt < 6 && !opened; attempt++) {
        await box.click({ timeout: 10_000 });
        opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
      }
      if (!opened) throw new Error(`u165: ${c.id} base dropdown did not open`);
      const n = await options.count();
      const pick = n > 1 ? 1 : 0;
      const chosen = (await options.nth(pick).innerText()).trim();
      await options.nth(pick).click();
      await page.waitForTimeout(2500);
      exc = await page.locator('[data-testid="stException"]').count();
      if (exc > 0) throw new Error(`u165: stException after ${c.id} base change`);
      await resultLoc.waitFor({ timeout: STEP_TIMEOUT });
      const caps2 = await visibleCaptions(page);
      if (!caps2.some((t) => t.includes(chosen)))
        throw new Error(`u165: ${c.id} base caption did not reflect ${chosen}`);
      observations.push({ u165ParamChange: c.id, param: "base", value: chosen, options: n });
      steps.push(`change-${c.id}-base-result-updates`);
    } else {
      const input = page.locator(`.st-key-research-case-${c.id}-cutoff input`).first();
      await input.waitFor({ timeout: STEP_TIMEOUT });
      await input.scrollIntoViewIfNeeded();
      await input.fill("2023-06-30");
      // Streamlit's native date_input commits ONLY on a genuine user-activation
      // blur (a real mouse click); Enter does NOT fire the trusted change event
      // (the proven setReplayCutoff idiom). Click the neutral case-title heading
      // to blur + commit, then wait event-driven for the cutoff caption to land.
      const heading = page.getByRole("heading", { name: /What policymakers knew/i }).first();
      await heading.scrollIntoViewIfNeeded();
      await heading.click();
      await page.waitForFunction((d) => {
        return Array.from(document.querySelectorAll('[data-testid="stCaptionContainer"]'))
          .some((el) => (el.textContent || "").includes(d));
      }, "2023-06-30", { timeout: STEP_TIMEOUT });
      exc = await page.locator('[data-testid="stException"]').count();
      if (exc > 0) throw new Error(`u165: stException after ${c.id} cutoff change`);
      await resultLoc.waitFor({ timeout: STEP_TIMEOUT });
      observations.push({ u165ParamChange: c.id, param: "cutoff", value: "2023-06-30" });
      steps.push(`change-${c.id}-cutoff-result-updates`);
    }

    await page.locator(`.st-key-research-case-${c.id}-close button`).first().click();
    await page.waitForTimeout(1500);
    prev = c;
  }
  steps.push("return-after-each-case-no-stale-sample");

  // --- (3) mobile 390x844: open one case, result renders, no overflow.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1200);
  await page.locator(".st-key-research-case-open-phillips_curve button").first().click();
  await page.waitForTimeout(2500);
  await page.locator(".st-key-research-case-phillips_curve-chart").first().waitFor({ timeout: STEP_TIMEOUT });
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  if (overflow.scrollWidth > overflow.innerWidth)
    throw new Error(`u165 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("u165: stException on mobile case");
  observations.push({ u165Mobile: { viewport: MOBILE, ...overflow, stExceptionWidgets: mobExc } });
  await page.locator(".st-key-research-case-phillips_curve-close button").first().click();
  await page.waitForTimeout(1000);
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(800);
  steps.push("mobile-390-case-result-no-overflow");

  // --- (4) briefing inspect-only; request neutrality for the whole session.
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  const dupCounts = {};
  for (const r of obsRequests) {
    const k = `${r.method} ${r.url}`;
    dupCounts[k] = (dupCounts[k] || 0) + 1;
  }
  const duplicates = Object.entries(dupCounts).filter(([, n]) => n > 1);
  if (duplicates.length)
    throw new Error(`u165: duplicate /observations requests: ${JSON.stringify(duplicates)}`);
  if (paidRequests.length)
    throw new Error(`u165: ${paidRequests.length} paid generation request(s) without a click`);
  observations.push({
    u165Requests: { observations: obsRequests.length, duplicateObservations: duplicates.length, paid: paidRequests.length },
  });
  steps.push("briefing-inspected-only-zero-paid-no-duplicate-observations");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u165-research-cases",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U16.6 Country Profile helpers (scoped to the keyed profile containers) ---

// Read ONE profile snapshot metric's displayed value by its label, scoped to the
// keyed snapshot container so Overview / detailed-view metrics never leak in.
async function profileMetricValue(page, label) {
  const metric = page
    .locator('.st-key-country-profile-snapshot [data-testid="stMetric"]:visible')
    .filter({ hasText: label })
    .first();
  await metric.waitFor({ timeout: STEP_TIMEOUT });
  return (await metric.locator('[data-testid="stMetricValue"]').innerText()).trim();
}

// Wait until the profile header reflects `iso3` (the rerun landed) and the keyed
// snapshot container is present. Content-based, never a fixed sleep alone.
async function waitProfileEconomy(page, iso3) {
  await page.waitForFunction((iso) => {
    return Array.from(document.querySelectorAll('[data-testid="stMarkdownContainer"]'))
      .some((el) => (el.textContent || "").includes(`${iso} —`));
  }, iso3, { timeout: STEP_TIMEOUT });
  await page.locator(".st-key-country-profile-snapshot").first().waitFor({ timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1200);
}

// Drive a profile selectbox by its widget key (react-aria ComboBox): open the
// input, pick the option whose text contains `match`, let the rerun settle.
async function pickProfileSelect(page, key, match) {
  const input = page.locator(`.st-key-${key} input`).first();
  await input.scrollIntoViewIfNeeded();
  const options = page.locator('[role="option"]');
  let opened = false;
  for (let attempt = 0; attempt < 6 && !opened; attempt++) {
    await input.click({ timeout: 10_000 });
    opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
  }
  if (!opened) throw new Error(`u166: selectbox ${key} did not open`);
  await options.filter({ hasText: match }).first().click();
  await page.waitForTimeout(2000);
}

// The latest OBSERVED value of a served series (NULLs skipped), for reconciliation.
function latestObserved(rows) {
  for (let i = rows.length - 1; i >= 0; i--) if (rows[i].value !== null) return rows[i];
  return null;
}

// U16.6 Country Profile changed flow on REAL staging data: the structured dated
// snapshot (output/prices/labour/monetary/structural) with a native fallback
// first; an ATOMIC USA->CHN->BRA->USA switch (distinct latest values, no stale
// value under a new name, USA-on-return byte-identical) reconciled to the raw
// served series; the USA-only FEDFUNDS rate named Unavailable for a non-US
// economy with its BIS alternative; a survey-wave prior labelled "prior wave";
// the peer action opening a same-indicator / same-economies / COMMON-PERIOD bar
// comparison (stable per-country colors) AND pre-seeding the full Comparison
// tab; a cross-currency constant-LCU level REFUSED as size with a named
// alternative (no chart); a best-effort real-data no-common-period explanation;
// mobile 390x844 with no overflow; briefing inspect-only, zero paid, no dup fetch.
async function runU166Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  const obsRequests = [];
  const paidRequests = [];
  page.on("request", (r) => {
    const url = r.url();
    if (url.includes("/observations")) obsRequests.push({ method: r.method(), url });
    if (r.method() === "POST" && (url.includes("/briefing") || url.includes("/generate")))
      paidRequests.push({ method: r.method(), url });
  });

  log(`session ${name} (u166-country-profiles): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");
  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });

  // --- (1) the structured profile boots: keyed snapshot + native fallback first.
  await selectCountry(page, "USA");
  await waitProfileEconomy(page, "USA");
  await page.locator(".st-key-country-profile-snapshot").first().waitFor({ timeout: STEP_TIMEOUT });
  const sectionHeaders = await visibleText(page, '[data-testid="stMarkdownContainer"]');
  for (const label of ["Output", "Prices", "Labour", "Monetary", "Structural"]) {
    if (!sectionHeaders.includes(label)) throw new Error(`u166: profile section "${label}" missing`);
  }
  const caps0 = await visibleCaptions(page);
  if (!caps0.some((t) => t.includes("Dated snapshot as of")))
    throw new Error("u166: dated-snapshot caption missing");
  if (!caps0.some((t) => t.includes("Sections share no single reference date")))
    throw new Error("u166: no-shared-reference-date disclosure missing");
  observations.push({ u166ProfileBoot: { economy: "USA", sections: 5, datedSnapshot: true } });
  steps.push("profile-snapshot-five-sections-native-fallback");

  // --- (2) ATOMIC switch USA->CHN->BRA->USA: distinct values, no leak, return.
  const gdpLabel = "Real GDP growth";
  const usaGdp = await profileMetricValue(page, gdpLabel);
  await selectCountry(page, "CHN");
  await waitProfileEconomy(page, "CHN");
  const chnGdp = await profileMetricValue(page, gdpLabel);
  await selectCountry(page, "BRA");
  await waitProfileEconomy(page, "BRA");
  const braGdp = await profileMetricValue(page, gdpLabel);
  await selectCountry(page, "USA");
  await waitProfileEconomy(page, "USA");
  const usaReturn = await profileMetricValue(page, gdpLabel);
  if (new Set([usaGdp, chnGdp, braGdp]).size !== 3)
    throw new Error(`u166: country switch did not change the latest value (${usaGdp}/${chnGdp}/${braGdp})`);
  if (usaReturn !== usaGdp)
    throw new Error(`u166: USA-on-return "${usaReturn}" != original "${usaGdp}" (stale leak)`);
  // Reconcile ONE profile (USA) with the raw served series (display rounds to 2dp).
  const usaRows = await apiObs("gdp_real_growth", "USA");
  const usaLatest = latestObserved(usaRows);
  const usaNum = parseFloat(usaGdp);
  if (usaLatest && Number.isFinite(usaNum) && Math.abs(usaNum - usaLatest.value) > 0.0051)
    throw new Error(`u166: USA profile GDP ${usaGdp} != served latest ${usaLatest.value}`);
  observations.push({
    u166AtomicSwitch: { usa: usaGdp, chn: chnGdp, bra: braGdp, usaReturn, servedUsaLatest: usaLatest && usaLatest.value },
  });
  steps.push("atomic-usa-chn-bra-usa-no-leak-reconciled-to-raw");

  // --- (3) non-US rate convention: FEDFUNDS Unavailable for CHN, BIS named.
  await selectCountry(page, "CHN");
  await waitProfileEconomy(page, "CHN");
  const chnRate = await profileMetricValue(page, "Short-term policy rate");
  if (chnRate !== "Unavailable")
    throw new Error(`u166: CHN USA-only policy rate should be Unavailable, saw "${chnRate}"`);
  const chnCaps = await visibleCaptions(page);
  if (!chnCaps.some((t) => t.includes("covers the USA only") && t.includes("policy_rate_international")))
    throw new Error("u166: CHN unavailable-rate reason does not name the BIS alternative");
  const chnIntl = await profileMetricValue(page, "Policy rate (international)");
  observations.push({ u166NonUsRate: { economy: "CHN", usaOnly: chnRate, bisCard: chnIntl } });
  steps.push("non-us-rate-unavailable-named-bis-alternative");

  // --- (4) survey-wave prior is the prior WAVE (USA account ownership).
  await selectCountry(page, "USA");
  await waitProfileEconomy(page, "USA");
  const acctLabel = "Account ownership (financial or mobile-money)";
  const acctVal = await profileMetricValue(page, acctLabel);
  const usaCaps = await visibleCaptions(page);
  const surveyWave = usaCaps.some((t) => t.includes("prior wave"));
  if (acctVal !== "Missing" && acctVal !== "Unavailable" && !surveyWave)
    throw new Error("u166: served survey-wave card lacks a 'prior wave' comparable change");
  observations.push({ u166SurveyWave: { economy: "USA", value: acctVal, priorWaveCaption: surveyWave } });
  steps.push("survey-wave-prior-is-prior-wave");

  // --- (5) peer handoff: USA vs CHN on Real GDP growth at the COMMON period.
  await pickProfileSelect(page, "country-profile-peer", "CHN");
  await pickProfileSelect(page, "country-profile-compare-indicator", "Real GDP growth");
  await page.locator(".st-key-country-profile-compare button").first().click();
  await page.locator(".st-key-country-profile-comparison-result").first().waitFor({ timeout: STEP_TIMEOUT });
  await page.waitForTimeout(2000);
  let exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error("u166: stException opening the peer comparison");
  const compChart = await extractComparisonChart(page, "country-profile-comparison-chart");
  const bar = compChart.traces.find((t) => t.type === "bar");
  if (!bar) throw new Error("u166: peer comparison did not render a bar chart");
  const barMap = Object.fromEntries(bar.x.map((c, i) => [c, bar.y[i]]));
  if (!("USA" in barMap) || !("CHN" in barMap))
    throw new Error(`u166: comparison bar economies ${JSON.stringify(bar.x)} != USA+CHN`);
  // Independent common-period expectation from the raw served series.
  const chnRows = await apiObs("gdp_real_growth", "CHN");
  const usaPeriods = new Set(usaRows.filter((r) => r.value !== null).map((r) => r.period));
  const common = chnRows.filter((r) => r.value !== null && usaPeriods.has(r.period)).map((r) => r.period).sort();
  const commonPeriod = common[common.length - 1];
  const usaAt = usaRows.find((r) => r.period === commonPeriod);
  const chnAt = chnRows.find((r) => r.period === commonPeriod);
  if (Math.abs(barMap.USA - usaAt.value) > 1e-6 || Math.abs(barMap.CHN - chnAt.value) > 1e-6)
    throw new Error(`u166: comparison bars ${JSON.stringify(barMap)} != served common-period ${commonPeriod}`);
  const colors = Array.isArray(bar.markerColor) ? bar.markerColor : [bar.markerColor];
  if (new Set(colors).size < 2) throw new Error("u166: comparison lacks stable per-country colors");
  const compCaps = await visibleCaptions(page);
  if (!compCaps.some((t) => t.includes(`Same basis for both economies at ${commonPeriod}`)))
    throw new Error("u166: common-period basis caption missing");
  observations.push({
    u166PeerComparison: { indicator: "gdp_real_growth", commonPeriod, bars: barMap, colors },
  });
  steps.push("peer-handoff-common-period-bar-stable-colors");

  // The handoff pre-seeds the full Comparison tab (same indicator + economies).
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations);
  await waitSelection(page, ["USA", "CHN"], "u166-handoff-selection");
  const compIndicator = (await page.locator(".st-key-comparison-indicator input").first().inputValue()).trim();
  if (!compIndicator.includes("Real GDP growth"))
    throw new Error(`u166: Comparison tab indicator not pre-seeded (${compIndicator})`);
  observations.push({ u166Handoff: { selection: ["USA", "CHN"], indicator: compIndicator } });
  steps.push("comparison-tab-preseeded-same-indicator-economies");
  await clickTab(page, COUNTRY_TAB, `${name}-country-return`, shots, observations);
  await waitProfileEconomy(page, "USA");

  // --- (6) cross-currency constant-LCU level REFUSED as size (named alternative).
  await pickProfileSelect(page, "country-profile-compare-indicator", "constant LCU");
  await page.locator(".st-key-country-profile-compare button").first().click();
  await page.locator(".st-key-country-profile-comparison-result").first().waitFor({ timeout: STEP_TIMEOUT });
  await page.waitForTimeout(1500);
  const lcuChart = await page.locator(".st-key-country-profile-comparison-chart").count();
  if (lcuChart > 0) throw new Error("u166: a raw cross-currency size comparison was drawn");
  const alerts = await visibleText(page, '[data-testid="stAlert"]');
  if (!alerts.includes("gdp_real_growth") || !(alerts.includes("INDEXED") || alerts.includes("constant-LCU")))
    throw new Error("u166: cross-currency refusal does not name the growth/indexed alternative");
  observations.push({ u166CrossCurrencyRefusal: { indicator: "gdp_real_level", chartDrawn: false, alternativeNamed: true } });
  steps.push("cross-currency-level-refused-named-alternative-no-chart");

  // --- (7) best-effort REAL-DATA no-common-period explanation (sparse survey).
  // Staging's aligned annual panels share common periods; a disjoint pair exists
  // only where a peer's survey waves are absent. Scan a bounded candidate set; if
  // none is disjoint, the explanation stays pinned deterministically by the
  // main-owned AppTest (custom disjoint panel) — recorded, never fabricated.
  let noCommon = null;
  for (const [ind, peer] of [
    ["account_ownership_pct", "ZAF"],
    ["internet_users_pct", "ZAF"],
    ["account_ownership_pct", "BRA"],
  ]) {
    const u = (await apiObs(ind, "USA")).filter((r) => r.value !== null).map((r) => r.period);
    const p = (await apiObs(ind, peer)).filter((r) => r.value !== null).map((r) => r.period);
    const pset = new Set(p);
    if (!u.some((x) => pset.has(x))) { noCommon = { ind, peer }; break; }
  }
  if (noCommon) {
    await pickProfileSelect(page, "country-profile-peer", noCommon.peer);
    // Select the indicator by its display name via the served option labels.
    const indName = noCommon.ind === "account_ownership_pct"
      ? "Account ownership" : "Internet users";
    await pickProfileSelect(page, "country-profile-compare-indicator", indName);
    await page.locator(".st-key-country-profile-compare button").first().click();
    await page.locator(".st-key-country-profile-comparison-result").first().waitFor({ timeout: STEP_TIMEOUT });
    await page.waitForTimeout(1500);
    const ncChart = await page.locator(".st-key-country-profile-comparison-chart").count();
    if (ncChart > 0) throw new Error("u166: a no-common-period comparison was drawn");
    const ncAlerts = await visibleText(page, '[data-testid="stAlert"]');
    if (!ncAlerts.includes("no common observed period"))
      throw new Error("u166: no-common-period explanation missing");
    observations.push({ u166NoCommonPeriod: { ...noCommon, chartDrawn: false, explained: true } });
    steps.push("no-common-period-explained-no-chart");
  } else {
    observations.push({ u166NoCommonPeriod: { realDataDisjointPair: false, pinnedBy: "tests/test_u16_6_profile_ui.py" } });
    steps.push("no-common-period-pinned-by-apptest-no-real-disjoint-pair");
  }

  // --- (8) mobile 390x844: a clean profile renders with no horizontal overflow.
  // Let the prior comparison rerun settle so the country click is not swallowed.
  await page
    .waitForFunction(() => !document.querySelector('[data-testid="stStatusWidget"] img[alt="Running"]'), { timeout: STEP_TIMEOUT })
    .catch(() => {});
  await page.waitForTimeout(1000);
  await selectCountry(page, "BRA"); // atomic change clears the active comparison
  await waitProfileEconomy(page, "BRA");
  await selectCountry(page, "USA");
  await waitProfileEconomy(page, "USA");
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1200);
  await page.locator(".st-key-country-profile-snapshot").first().waitFor({ timeout: STEP_TIMEOUT });
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  if (overflow.scrollWidth > overflow.innerWidth)
    throw new Error(`u166 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobMetrics = await page.locator('.st-key-country-profile-snapshot [data-testid="stMetric"]:visible').count();
  if (mobMetrics === 0) throw new Error("u166: no profile metric visible on mobile");
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("u166: stException on mobile profile");
  observations.push({ u166Mobile: { viewport: MOBILE, ...overflow, visibleMetrics: mobMetrics, stExceptionWidgets: mobExc } });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(800);
  steps.push("mobile-390-profile-no-overflow");

  // --- (9) briefing inspect-only; request neutrality for the whole session.
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  const dupCounts = {};
  for (const r of obsRequests) {
    const k = `${r.method} ${r.url}`;
    dupCounts[k] = (dupCounts[k] || 0) + 1;
  }
  const duplicates = Object.entries(dupCounts).filter(([, n]) => n > 1);
  if (duplicates.length)
    throw new Error(`u166: duplicate /observations requests: ${JSON.stringify(duplicates)}`);
  if (paidRequests.length)
    throw new Error(`u166: ${paidRequests.length} paid generation request(s) without a click`);
  observations.push({
    u166Requests: { observations: obsRequests.length, duplicateObservations: duplicates.length, paid: paidRequests.length },
  });
  steps.push("briefing-inspected-only-zero-paid-no-duplicate-observations");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u166-country-profiles",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// --- U16.7 Releases and Economic Timeline helpers ----------------------------

// Independent timeline reference over the ALL-vintage rows: snapshot identity
// is the pinned _release_key (group + vintage); one event per clean snapshot +
// one revision per multi-vintage chain whose latest stored value is non-null.
// The simplified latest-wins dedup is only valid when identities are UNIQUE
// (the caller asserts that precondition — never a silently weakened reference).
function timelineExpectation(rows) {
  const snaps = new Map();
  const groups = new Map();
  for (const r of rows) {
    const sk = `${r.country_iso3}|${r.indicator_id}|${r.unit}|${r.period}|${r.vintage}`;
    snaps.set(sk, r);
    const gk = `${r.country_iso3}|${r.indicator_id}|${r.unit}|${r.period}`;
    if (!groups.has(gk)) groups.set(gk, []);
    groups.get(gk).push(r);
  }
  let revisions = 0, nMulti = 0;
  for (const members of groups.values()) {
    const vintages = [...new Set(members.map((m) => m.vintage))].sort();
    if (vintages.length >= 2) {
      nMulti += 1;
      const latestVintage = vintages[vintages.length - 1];
      const latest = members.filter((m) => m.vintage === latestVintage).slice(-1)[0];
      if (latest.value !== null) revisions += 1;
    }
  }
  return { snapshots: snaps.size, revisions, nMulti, events: snaps.size + revisions };
}

// Independent Overview-feed reference: the SAME USA/latest-vintage query the
// dashboard fetches server-side, full pagination, latest row per group by
// (vintage, release_time, retrieval_time), confirmed ONLY when release !=
// retrieval as instants, recency = confirmed publication else stored vintage.
async function overviewFeedReference() {
  const rows = []; let offset = 0;
  for (;;) {
    const q = new URLSearchParams({ country_iso3: "USA", vintage_mode: "latest", limit: "500", offset: String(offset) });
    const res = await fetch(`${API_URL}/observations?${q}`, { signal: AbortSignal.timeout(30_000) });
    if (!res.ok) throw new Error(`API /observations(latest USA) -> ${res.status}`);
    const total = Number(res.headers.get("x-total-count"));
    const pr = await res.json(); rows.push(...pr); offset += pr.length;
    if (!pr.length || (total && offset >= total) || (!total && pr.length < 500)) break;
  }
  const rank = (o) => `${o.vintage}|${o.release_time}|${o.retrieval_time}`;
  const groups = new Map();
  for (const r of rows) {
    const k = `${r.indicator_id}|${r.unit}|${r.period}`;
    const cur = groups.get(k);
    if (!cur || rank(r) > rank(cur)) groups.set(k, r);
  }
  const feed = [...groups.values()].map((o) => {
    const confirmed = Date.parse(o.release_time) !== Date.parse(o.retrieval_time);
    return {
      indicator_id: o.indicator_id, period: o.period, value: o.value, vintage: o.vintage,
      confirmed, recency: confirmed ? o.release_time.slice(0, 10) : o.vintage,
    };
  });
  const maxRecency = feed.reduce((m, f) => (f.recency > m ? f.recency : m), "");
  return { rows: rows.length, feed, maxRecency };
}

// Read ONE three-cutoff metric by its exact label (the labels are unique
// app-wide; the U14 three-point metric is "Verified revision (first release →
// revision)", never "Verified revision delta").
async function timelineMetricValue(page, label) {
  const metric = page.locator('[data-testid="stMetric"]:visible').filter({ hasText: label }).first();
  await metric.waitFor({ timeout: STEP_TIMEOUT });
  return (await metric.locator('[data-testid="stMetricValue"]').innerText()).trim();
}

// Drive the keyed horizontal cutoff radio: the option must exist, the click
// must LAND (checked input — a mid-rerun click can be swallowed), event-driven.
async function setTimelineCutoff(page, label, scope) {
  const group = page.locator(".st-key-timeline-cutoff-mode").first();
  await group.waitFor({ timeout: STEP_TIMEOUT });
  const opts = group.locator('[data-testid="stRadioOption"]');
  await opts.first().waitFor({ state: "visible", timeout: STEP_TIMEOUT });
  const texts = await opts.evaluateAll((els) => els.map((el) => (el.textContent || "").trim()));
  const idx = texts.indexOf(label);
  if (idx < 0) throw new Error(`${scope}: cutoff "${label}" not in options ${JSON.stringify(texts)}`);
  const landed = () => page.waitForFunction((lbl) => {
    const els = [...document.querySelectorAll('.st-key-timeline-cutoff-mode [data-testid="stRadioOption"]')];
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit && (hit.textContent || "").trim() === lbl;
  }, label, { timeout: 5_000 }).then(() => true, () => false);
  let ok = false;
  for (let attempt = 0; attempt < 4 && !ok; attempt++) {
    await opts.nth(idx).click({ timeout: 10_000 });
    ok = await landed();
  }
  if (!ok) throw new Error(`${scope}: cutoff "${label}" did not land`);
  await page.waitForTimeout(1500);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`${scope}: stException after cutoff "${label}"`);
  log(`timeline cutoff -> ${label} (${scope})`);
}

// Drive the timeline event-type multiselect: Clear all (its own control), then
// add exactly `keep` through the react-aria listbox, waiting for each tag.
async function setTimelineEventTypes(page, keep, scope) {
  const root = page.locator(".st-key-timeline-event-types").first();
  await root.scrollIntoViewIfNeeded();
  const clear = root.locator('[aria-label="Clear all"]').first();
  if (await clear.isVisible().catch(() => false)) {
    await clear.click({ timeout: 10_000 });
    await page.waitForFunction(() => {
      const r = document.querySelector(".st-key-timeline-event-types");
      return r && r.querySelectorAll("[data-tag]").length === 0;
    }, { timeout: STEP_TIMEOUT });
    await page.waitForTimeout(1200);
  }
  for (const t of keep) {
    await root.locator("input").first().click({ timeout: 10_000 });
    const options = page.locator('[role="option"]');
    await options.first().waitFor({ timeout: 10_000 });
    await options.filter({ hasText: t }).first().click();
    await page.waitForFunction((tag) => {
      const r = document.querySelector(".st-key-timeline-event-types");
      return r && [...r.querySelectorAll("[data-tag]")].some((el) =>
        (el.getAttribute("aria-label") || el.textContent || "").includes(tag));
    }, t, { timeout: STEP_TIMEOUT });
    await page.waitForTimeout(1200);
  }
  await page.keyboard.press("Escape");
  await page.waitForTimeout(1500);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error(`${scope}: stException after event-type filter`);
  log(`timeline event types -> ${JSON.stringify(keep)} (${scope})`);
}

const dayBefore = (iso) => {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() - 1);
  return d.toISOString().slice(0, 10);
};

// The single-period replay chart plots EXACTLY one observed point (the gated
// selection). A lone point renders as the analytical line trace PLUS the
// isolated-marker trace (charts.py isolated_point_indices) — both carry the
// SAME point, so a trace count is the wrong invariant. Assert the union of
// non-null plotted (x, y) pairs instead: stronger than a count — it pins that
// the chart shows exactly the selected value at the selected period, with no
// look-ahead point and no fabricated zero.
function assertSinglePoint(chart, period, value, scope) {
  const pts = [];
  for (const t of chart.traces) {
    for (let i = 0; i < (t.x || []).length; i++) {
      const y = t.y ? t.y[i] : null;
      if (y !== null && y !== undefined) pts.push([String(t.x[i]), Number(y)]);
    }
  }
  if (pts.length === 0) throw new Error(`${scope}: chart plotted no points`);
  for (const [x, y] of pts) {
    if (x !== period || !closeEnough(y, Number(value), 1e-9)) {
      throw new Error(`${scope}: chart point (${x}, ${y}) != (${period}, ${value}) — look-ahead or fabricated data`);
    }
  }
}

// U16.7 changed-flow session on REAL staging data: the Overview latest-updates
// feed (honest stored-vs-confirmed labeling, independent API reference), the
// Provenance chronological timeline (four date kinds DISTINCT, confirmed
// releases with official DATE precision, independent event count), the
// three-cutoff replay for GDPC1 2024Q1 (before / after-first / after-revision —
// no look-ahead, history == chart == CSV, values cross-checked against the
// U14 release-evidence pins), event-type filter + reset, a retrieval-proxy
// series (archive-only, never enters replay), mobile 390x844, all tabs
// revisited, briefing inspect-only (zero paid), zero extra client-side fetch.
async function runU167Session(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  let apiRequests = 0;
  page.on("request", (r) => { if (r.url().includes("/observations")) apiRequests += 1; });

  log(`session ${name} (u167-releases-timeline): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  // Step 1: Overview latest-updates feed — 8 rows (limit 8 + header), every row
  // reconciled to the independent USA/latest-vintage reference: newest recency
  // first, stored updates NEVER labeled publications, evidence path per row.
  const feedRef = await overviewFeedReference();
  const upGrid = await readGridByHeaders(page, LATEST_UPDATE_HEADERS, "u167-updates");
  if (upGrid.ariaRowCount !== 9) throw new Error(`updates aria-rowcount ${upGrid.ariaRowCount} != 8 feed rows + 1 header`);
  if (upGrid.rows.length === 0) throw new Error("updates grid painted no readable rows");
  let confirmedRows = 0;
  for (const row of upGrid.rows) {
    const match = feedRef.feed.find((f) => f.period === row[1] && f.vintage === row[5]
      && f.value !== null && closeEnough(Number(row[3]), f.value, 1e-9));
    if (!match) throw new Error(`updates row (${row[0]}, ${row[1]}, ${row[3]}, ${row[5]}) has no independent API reference`);
    if (match.recency !== feedRef.maxRecency) throw new Error(`updates row recency ${match.recency} != newest ${feedRef.maxRecency} (feed must be recency-DESC)`);
    const wantType = match.confirmed ? "confirmed release" : "stored update";
    if (row[2] !== wantType) throw new Error(`updates Update type "${row[2]}" != ${wantType} (ingestion is never a publication)`);
    if (row[7] !== (match.confirmed ? "confirmed" : "unavailable")) throw new Error(`updates Public availability "${row[7]}" inconsistent with "${wantType}"`);
    if (match.confirmed) {
      confirmedRows += 1;
      if (!/^\d{4}-\d{2}-\d{2}$/.test(row[6])) throw new Error(`confirmed updates publication "${row[6]}" not an ISO date`);
    } else if (row[6] !== "unavailable (no confirmed release date)") {
      throw new Error(`stored updates publication "${row[6]}" != "unavailable (no confirmed release date)"`);
    }
    if (!row[8] || !String(row[9]).startsWith("Provenance →")) throw new Error(`updates row missing source/evidence path: ${JSON.stringify(row)}`);
  }
  const upText = await visibleText(page, '[data-testid="stMarkdownContainer"]');
  if (!upText.includes("latest update(s)")) throw new Error("updates component-free summary missing");
  observations.push({ u167OverviewFeed: { ariaRowCount: upGrid.ariaRowCount, paintedRows: upGrid.rows.length, confirmedRows, maxRecency: feedRef.maxRecency, referenceRows: feedRef.rows } });
  steps.push("overview-latest-updates-honest-labels-independent-reference");

  // Step 2: Provenance -> USA / Real GDP level (US) (EXACT name — U15 added a
  // second "Real GDP level …" indicator). The chronological timeline merges
  // confirmed releases + revisions; the event count is independently derived.
  await clickTab(page, PROVENANCE_TAB, `${name}-provenance-default`, shots, observations, { checkSummary: true });
  await selectProvenance(page, "provenance-country", "USA", "u167-country");
  await selectProvenance(page, "provenance-indicator", "Real GDP level (US)", "u167-gdpc1");
  const obs = await provObs("gdp_real_level_usa", "USA");
  const exp = replayExpectation(obs);
  const tlExp = timelineExpectation(obs);
  if (exp.confirmedCount === 0) throw new Error("real GDPC1 has 0 confirmed releases (expected > 0 — release-53 calendar mapped)");
  if (tlExp.snapshots !== obs.length) throw new Error("GDPC1 snapshot identities are not unique; the simplified timeline reference would need the full dedup rank");
  if (tlExp.nMulti === 0) throw new Error("real GDPC1 has no multi-vintage chains (expected genuine revisions)");
  const retrievalStamps = new Set(obs.map((o) => o.retrieval_time));
  const tlGrid = await readGridByHeaders(page, TIMELINE_EVENT_HEADERS, "u167-timeline");
  if (tlGrid.ariaRowCount !== tlExp.events + 1) throw new Error(`timeline aria-rowcount ${tlGrid.ariaRowCount} != independent events ${tlExp.events} + 1 header`);
  if (tlGrid.rows.length === 0) throw new Error("timeline grid painted no readable rows");
  for (const row of tlGrid.rows) {
    if (!TIMELINE_EVENT_TYPES.includes(row[0])) throw new Error(`timeline Type "${row[0]}" outside the closed vocabulary`);
    if (row[0] === "stored_update") throw new Error("GDPC1 timeline carries a stored_update (every snapshot is a confirmed release)");
    if (!row[1] || !row[8] || !String(row[11]).startsWith("Provenance →")) throw new Error(`timeline row missing indicator/source/evidence path: ${JSON.stringify(row)}`);
    if (!["ok", "uncertain"].includes(row[9])) throw new Error(`timeline Order "${row[9]}" invalid`);
    if (row[0] === "confirmed_release") {
      if (row[10] !== "confirmed") throw new Error(`confirmed_release Confirmation "${row[10]}" != confirmed`);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(row[3])) throw new Error(`confirmed publication "${row[3]}" not an official DATE`);
      if (row[4] !== row[3]) throw new Error(`confirmed convention broken: vintage "${row[4]}" != publication "${row[3]}"`);
      if (row[2] === row[3]) throw new Error(`observation period conflated with publication (${row[2]})`);
      if (retrievalStamps.size === 1) {
        const stamp = [...retrievalStamps][0];
        if (row[5] !== stamp) throw new Error(`retrieval time "${row[5]}" != the single import instant "${stamp}"`);
        if (row[3] === stamp.slice(0, 10)) throw new Error("publication date equals the retrieval DATE (ingestion promoted to publication)");
      }
    }
    if (row[0] === "revision" && !Number.isFinite(Number(row[7]))) throw new Error(`revision Delta "${row[7]}" not numeric`);
  }
  observations.push({ u167Timeline: { events: tlExp.events, confirmed: exp.confirmedCount, revisions: tlExp.revisions, ariaRowCount: tlGrid.ariaRowCount, paintedRows: tlGrid.rows.length } });
  steps.push("gdpc1-timeline-four-date-kinds-distinct-independent-event-count");

  // Step 3: three-cutoff replay for 2024Q1. The cutoff DATES are cross-checked
  // against the U14 release-evidence pins (first 2024-04-25, revision
  // 2024-05-30, before = the day before the first confirmed release).
  const reqBeforeReplay = apiRequests;
  await selectProvenance(page, "timeline-replay-period", PINS.u14.threePointPeriod, "u167-replay-period");
  const beforeDate = dayBefore(PINS.u14.firstDate);
  // STABLE radio labels: react-aria tracks the visual selection by option
  // label, so period-dependent labels would show NO selection after a period
  // switch (verified in-browser). The period's cutoff DATES render on the
  // dedicated markdown line below — asserted against the release-evidence pins.
  const cutoffLabels = ["Before first release", "After first release", "After revision"];
  const radioGroup = page.locator(".st-key-timeline-cutoff-mode").first();
  await radioGroup.waitFor({ timeout: STEP_TIMEOUT });
  // Event-driven: wait for the period-change rerun to paint the options AND
  // hydrate the default checked state. The strict assertions below are
  // unchanged — a genuine wrong default still fails.
  await page.waitForFunction((labels) => {
    const els = [...document.querySelectorAll('.st-key-timeline-cutoff-mode [data-testid="stRadioOption"]')];
    const texts = els.map((el) => (el.textContent || "").trim());
    if (JSON.stringify(texts) !== JSON.stringify(labels)) return false;
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return Boolean(hit && (hit.textContent || "").trim() === labels[0]);
  }, cutoffLabels, { timeout: STEP_TIMEOUT });
  const optTexts = await radioGroup.locator('[data-testid="stRadioOption"]').evaluateAll((els) => els.map((el) => (el.textContent || "").trim()));
  if (!sameJson(optTexts, cutoffLabels)) throw new Error(`cutoff options ${JSON.stringify(optTexts)} != ${JSON.stringify(cutoffLabels)}`);
  const checkedLabel = await radioGroup.locator('[data-testid="stRadioOption"]').evaluateAll((els) => {
    const hit = els.find((el) => el.querySelector('input[type="radio"]:checked'));
    return hit ? (hit.textContent || "").trim() : null;
  });
  if (checkedLabel !== cutoffLabels[0]) throw new Error(`default cutoff "${checkedLabel}" != before first release`);
  const datesLine = `Cutoffs for ${PINS.u14.threePointPeriod} (UTC days, inclusive): Before first release = ${beforeDate} · After first release = ${PINS.u14.firstDate} · After revision = ${PINS.u14.revDate}`;
  const mdText = normText(await visibleText(page, '[data-testid="stMarkdownContainer"]'));
  if (!mdText.includes(normText(datesLine))) throw new Error(`cutoff dates line missing/mismatched; expected "${datesLine}"`);

  // before_release: NOTHING is public — gated metrics unavailable, the history
  // names after_cutoff (missing named, never zero-filled), the chart is EMPTY
  // and the excluded vintages are reported with reasons.
  if ((await timelineMetricValue(page, "First release value (gated)")) !== "unavailable") throw new Error("before-release first-value metric != unavailable (look-ahead)");
  if ((await timelineMetricValue(page, "Revision value (gated)")) !== "not yet public") throw new Error("before-release revision metric != not yet public (look-ahead)");
  if ((await timelineMetricValue(page, "Verified revision delta")) !== "unavailable") throw new Error("before-release delta metric != unavailable (look-ahead)");
  const histBefore = await readGridByHeaders(page, REPLAY_HISTORY_HEADERS, "u167-history-before", ".st-key-timeline-replay-history");
  if (histBefore.ariaRowCount !== 2) throw new Error(`before-release history aria-rowcount ${histBefore.ariaRowCount} != 1 period + 1 header`);
  const hb = histBefore.rows[0];
  if (hb[0] !== PINS.u14.threePointPeriod || hb[5] !== "after_cutoff") throw new Error(`before-release history row != period after_cutoff: ${JSON.stringify(hb)}`);
  if (!String(hb[3]).startsWith("missing")) throw new Error(`before-release Selected value "${hb[3]}" != named missing (never zero-filled)`);
  if (hb[4] !== "unavailable") throw new Error(`before-release Confirmed release "${hb[4]}" != unavailable`);
  const chartBefore = await extractComparisonChart(page, "timeline-replay-chart");
  if (chartBefore.traces.length !== 0) throw new Error(`before-release chart has ${chartBefore.traces.length} traces (nothing is public yet)`);
  if (!normText(chartBefore.title).includes(`cutoff ${beforeDate}`)) throw new Error(`before-release chart title missing cutoff ${beforeDate}: "${chartBefore.title}"`);
  const exclBefore = await readGridByHeaders(page, REPLAY_EXCLUSIONS_HEADERS, "u167-exclusions-before", ".st-key-timeline-replay-exclusions");
  if (exclBefore.rows.length === 0) throw new Error("before-release exclusions grid painted no rows (excluded vintages must be reported)");
  for (const row of exclBefore.rows) {
    if (row[0] !== PINS.u14.threePointPeriod || row[1] !== "after_cutoff") throw new Error(`exclusion row != period after_cutoff: ${JSON.stringify(row)}`);
  }
  observations.push({ u167BeforeRelease: { cutoff: beforeDate, historyStatus: "after_cutoff", chartTraces: 0, exclusionRows: exclBefore.rows.length } });
  steps.push("three-cutoff-before-release-nothing-public-no-look-ahead");

  // after_first_release: ONLY the advance estimate 22768.866 is public; the
  // revision is still gated. History == chart at the first-release cutoff.
  await setTimelineCutoff(page, cutoffLabels[1], "u167-after-first");
  if ((await timelineMetricValue(page, "First release value (gated)")) !== PINS.u14.firstValue) throw new Error(`after-first first-value metric != ${PINS.u14.firstValue}`);
  if ((await timelineMetricValue(page, "Revision value (gated)")) !== "not yet public") throw new Error("after-first revision metric != not yet public (look-ahead)");
  if ((await timelineMetricValue(page, "Verified revision delta")) !== "unavailable") throw new Error("after-first delta metric != unavailable (revision not public)");
  const histFirst = await readGridByHeaders(page, REPLAY_HISTORY_HEADERS, "u167-history-first", ".st-key-timeline-replay-history");
  const hf = histFirst.rows[0];
  if (hf[5] !== "ok" || !closeEnough(Number(hf[3]), Number(PINS.u14.firstValue), 1e-9)) throw new Error(`after-first history != ok ${PINS.u14.firstValue}: ${JSON.stringify(hf)}`);
  if (hf[4] !== PINS.u14.firstDate) throw new Error(`after-first history Confirmed release "${hf[4]}" != ${PINS.u14.firstDate}`);
  const chartFirst = await extractComparisonChart(page, "timeline-replay-chart");
  assertSinglePoint(chartFirst, PINS.u14.threePointPeriod, PINS.u14.firstValue, "after-first chart");
  steps.push("three-cutoff-after-first-release-advance-only-public");

  // after_revision: the revised value 22749.846 and the EXACT verified delta
  // -19.020 are public. History == chart == CSV (the same obs + cutoff).
  await setTimelineCutoff(page, cutoffLabels[2], "u167-after-revision");
  if ((await timelineMetricValue(page, "First release value (gated)")) !== PINS.u14.firstValue) throw new Error(`after-revision first-value metric != ${PINS.u14.firstValue}`);
  if ((await timelineMetricValue(page, "Revision value (gated)")) !== PINS.u14.revValue) throw new Error(`after-revision revision metric != ${PINS.u14.revValue}`);
  if ((await timelineMetricValue(page, "Verified revision delta")) !== PINS.u14.delta) throw new Error(`after-revision delta metric != ${PINS.u14.delta}`);
  const histRev = await readGridByHeaders(page, REPLAY_HISTORY_HEADERS, "u167-history-revision", ".st-key-timeline-replay-history");
  const hr = histRev.rows[0];
  if (hr[5] !== "ok" || !closeEnough(Number(hr[3]), Number(PINS.u14.revValue), 1e-9)) throw new Error(`after-revision history != ok ${PINS.u14.revValue}: ${JSON.stringify(hr)}`);
  if (hr[4] !== PINS.u14.revDate) throw new Error(`after-revision history Confirmed release "${hr[4]}" != ${PINS.u14.revDate}`);
  const chartRev = await extractComparisonChart(page, "timeline-replay-chart");
  assertSinglePoint(chartRev, PINS.u14.threePointPeriod, hr[3], "after-revision chart");
  if (!normText(chartRev.title).includes(`cutoff ${PINS.u14.revDate}`)) throw new Error(`after-revision chart title missing cutoff ${PINS.u14.revDate}`);
  // The ok selection has NO phantom exclusions (the container is not rendered).
  if ((await page.locator(".st-key-timeline-replay-exclusions").count()) !== 0) throw new Error("after-revision renders an exclusions grid for an ok selection");
  const csvBtn = page.locator(".st-key-timeline-replay-export button").first();
  await csvBtn.waitFor({ timeout: STEP_TIMEOUT });
  const [download] = await Promise.all([
    page.waitForEvent("download", { timeout: STEP_TIMEOUT }),
    csvBtn.click(),
  ]);
  const suggested = download.suggestedFilename();
  if (suggested !== `macropulse-timeline-replay-gdp_real_level_usa-USA-${PINS.u14.threePointPeriod}.csv`) throw new Error(`replay CSV filename "${suggested}" unexpected`);
  const csvLines = fs.readFileSync(await download.path(), "utf8").split(/\r\n/).filter((l) => l.length > 0);
  if (csvLines[0] !== REPLAY_CSV_HEADER) throw new Error("replay CSV header != the pinned 19-column header");
  if (csvLines.length !== 2) throw new Error(`replay CSV data rows ${csvLines.length - 1} != 1 (single period)`);
  const csvRow = csvLines[1].split(",");
  if (csvRow[3] !== PINS.u14.threePointPeriod || csvRow[5] !== PINS.u14.revDate) throw new Error(`replay CSV period/cutoff != ${PINS.u14.threePointPeriod}/${PINS.u14.revDate}: ${JSON.stringify(csvRow.slice(0, 6))}`);
  if (!closeEnough(Number(csvRow[7]), Number(hr[3]), 1e-9) || csvRow[10] !== "ok") throw new Error(`replay CSV selected_value/status != history (${hr[3]}, ok)`);
  observations.push({ u167ThreeCutoff: { period: PINS.u14.threePointPeriod, firstValue: PINS.u14.firstValue, revisionValue: PINS.u14.revValue, verifiedDelta: PINS.u14.delta, historyChartCsvIdentity: true, csvSuggested: suggested } });
  steps.push("three-cutoff-after-revision-exact-delta-history-chart-csv-identity");

  // Step 4: event-type filter + reset. GDPC1 has NO stored updates: filtering
  // to stored_update empties the list (0 events, named); Reset restores it.
  await setTimelineEventTypes(page, ["stored_update"], "u167-filter");
  await page.waitForFunction(() => Array.from(document.querySelectorAll('[data-testid="stMarkdownContainer"]'))
    .some((el) => (el.textContent || "").includes("0 timeline event(s)")), { timeout: STEP_TIMEOUT });
  if (await findGridByHeaders(page, TIMELINE_EVENT_HEADERS)) throw new Error("filtered-to-zero timeline still renders the event grid");
  await page.locator(".st-key-timeline-reset button").first().click();
  const resetDeadline = Date.now() + STEP_TIMEOUT;
  let restored = await findGridByHeaders(page, TIMELINE_EVENT_HEADERS);
  while ((!restored || restored.ariaRowCount !== tlExp.events + 1) && Date.now() < resetDeadline) {
    await page.waitForTimeout(400);
    restored = await findGridByHeaders(page, TIMELINE_EVENT_HEADERS);
  }
  if (!restored || restored.ariaRowCount !== tlExp.events + 1) throw new Error(`reset did not restore the full timeline (${tlExp.events + 1} rows)`);
  if (apiRequests !== reqBeforeReplay) throw new Error(`replay/filter interactions cost ${apiRequests - reqBeforeReplay} extra client-side /observations requests (must be cache-neutral)`);
  observations.push({ u167FilterReset: { filteredEvents: 0, restoredAriaRowCount: restored.ariaRowCount, extraApiRequests: apiRequests - reqBeforeReplay } });
  steps.push("event-type-filter-zero-named-reset-restores-cache-neutral");

  // Step 5: a retrieval-proxy series (Real GDP growth, USA) — 0 confirmed
  // releases: the timeline is stored-update-only (Confirmation missing,
  // publication unavailable) and the series NEVER enters the cutoff replay.
  await selectProvenance(page, "provenance-indicator", "Real GDP growth", "u167-proxy");
  const proxyObs = await provObs("gdp_real_growth", "USA");
  const proxyExp = replayExpectation(proxyObs);
  const proxyTl = timelineExpectation(proxyObs);
  if (proxyExp.confirmedCount !== 0) throw new Error("gdp_real_growth unexpectedly has confirmed releases (proxy premise broken)");
  const proxyGrid = await readGridByHeaders(page, TIMELINE_EVENT_HEADERS, "u167-proxy-timeline");
  if (proxyGrid.ariaRowCount !== proxyTl.events + 1) throw new Error(`proxy timeline aria-rowcount ${proxyGrid.ariaRowCount} != ${proxyTl.events} + 1 header`);
  for (const row of proxyGrid.rows) {
    if (row[0] !== "stored_update") throw new Error(`proxy timeline Type "${row[0]}" != stored_update (ingestion proxy)`);
    if (row[10] !== "missing") throw new Error(`proxy Confirmation "${row[10]}" != missing`);
    if (row[3] !== "unavailable") throw new Error(`proxy Confirmed publication "${row[3]}" != unavailable`);
  }
  if ((await page.locator(".st-key-timeline-cutoff-mode").count()) !== 0) throw new Error("proxy series renders a cutoff radio (retrieval-only must never enter replay)");
  const proxyInfo = await visibleText(page, '[data-testid="stAlert"]');
  const proxyNeedle = proxyTl.nMulti === 0 ? "No multi-vintage period" : "archive-only, never enters replay";
  if (!proxyInfo.includes(proxyNeedle)) throw new Error(`proxy archive-only note missing "${proxyNeedle}": "${proxyInfo}"`);
  observations.push({ u167Proxy: { events: proxyTl.events, confirmed: 0, nMulti: proxyTl.nMulti, cutoffRadio: false, note: proxyNeedle } });
  steps.push("retrieval-proxy-stored-update-only-archive-never-replay");

  // Step 6: mobile 390x844 — the timeline grid renders, no horizontal overflow,
  // no stException; then all tabs revisited, briefing inspect-only (zero paid).
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  await readGridByHeaders(page, TIMELINE_EVENT_HEADERS, "u167-mobile-timeline");
  const overflow = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
  if (overflow.scrollWidth > overflow.innerWidth) throw new Error(`u167 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("stException on mobile u167 panel");
  observations.push({ u167MobileViewport: MOBILE, ...overflow, stExceptionWidgets: mobExc });
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(1200);
  steps.push("mobile-u167-no-overflow");

  await clickTab(page, COUNTRY_TAB, `${name}-country`, shots, observations, { checkSummary: true });
  await clickTab(page, COMPARISON_TAB, `${name}-comparison`, shots, observations, { checkSummary: true });
  await clickTab(page, RESEARCH_TAB, `${name}-research`, shots, observations, { checkSummary: true });
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations);
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  observations.push({ u167TotalApiRequests: apiRequests });
  steps.push("all-tabs-revisited-briefing-inspected-only");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u167-releases-timeline",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// U16.2 ADDITIVE session (env-gated, default OFF): the sanitized database
// sentinel panel at the BOTTOM of the Provenance tab. Expands the "Database
// sentinel" expander, asserts the operator alias plus (when pinned non-null)
// the normalized-observation count and the alembic head, and verifies the
// sanitization contract (no connection URL, no password, host TAIL only, no
// degraded-unavailable note). Collapses the panel again afterwards. With
// MACROPULSE_SMOKE_SENTINEL unset this session never runs and the 20 core
// sessions + their pass gate are unchanged.
async function runSentinelSession(browser, name) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();

  log(`session ${name} (db-sentinel): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");

  await clickTab(page, PROVENANCE_TAB, `${name}-provenance`, shots, observations, { checkSummary: true });
  const exp = page.locator('[data-testid="stExpander"]').filter({ hasText: "Database sentinel" }).first();
  await exp.waitFor({ timeout: STEP_TIMEOUT });
  await exp.scrollIntoViewIfNeeded();
  // Streamlit clips collapsed expander content inside a zero-height wrapper;
  // the authoritative open signal is <details open> (the U16 lesson).
  const sentinelDetailsOpen = () => {
    const el = [...document.querySelectorAll('[data-testid="stExpander"]')].find((e) => (e.textContent || "").includes("Database sentinel"));
    const d = el && el.querySelector("details");
    return !!d && d.hasAttribute("open");
  };
  if (!(await page.evaluate(sentinelDetailsOpen))) {
    await exp.locator("summary").click();
    await page.waitForFunction(sentinelDetailsOpen, null, { timeout: STEP_TIMEOUT });
  }
  // R04 requires an explicit request to the query service.
  const load = exp.getByRole("button", { name: "Load service diagnostic", exact: true });
  await load.waitFor({ state: "visible", timeout: STEP_TIMEOUT });
  const jsonEl = exp.locator('[data-testid="stJson"]').first();
  if (await jsonEl.count()) throw new Error("sentinel JSON rendered before explicit request");
  if (/postgres(ql)?:\/\/|password/i.test(await exp.innerText()))
    throw new Error("sentinel panel exposed connection details before request");
  await load.click();
  steps.push("sentinel-requested");
  const unavailable = exp.getByText(/(?:Database sentinel|Service diagnostic|sentinel) unavailable/i);
  await jsonEl.or(unavailable).first().waitFor({ state: "visible", timeout: STEP_TIMEOUT });
  const panelText = await exp.innerText();
  if (/sentinel unavailable|service diagnostic unavailable/i.test(panelText))
    throw new Error("sentinel panel degraded to the unavailable note");
  const raw = await jsonEl.innerText();
  // Streamlit's JSON viewer may render key/value markup instead of valid JSON.
  let parsed = null;
  try { parsed = JSON.parse(raw); } catch { /* viewer markup: per-field fallback */ }
  const sentinel = parsed?.sentinel ?? parsed;
  const field = (key) => {
    if (sentinel && key in sentinel) return sentinel[key];
    const m = raw.match(new RegExp(`"${key}"\\s*:\\s*(?:"([^"]*)"|([-0-9.eE+]+))`));
    if (!m) return undefined;
    return m[1] !== undefined ? m[1] : Number(m[2]);
  };
  const alias = field("alias");
  const count = field("normalized_observations");
  const head = field("alembic_head");
  if (alias !== PINS.sentinel.alias) throw new Error(`sentinel alias "${alias}" != pinned "${PINS.sentinel.alias}"`);
  if (PINS.sentinel.normalizedObservations !== null && count !== PINS.sentinel.normalizedObservations)
    throw new Error(`sentinel normalized_observations ${count} != pinned ${PINS.sentinel.normalizedObservations}`);
  if (PINS.sentinel.alembicHead !== null && head !== PINS.sentinel.alembicHead)
    throw new Error(`sentinel alembic_head "${head}" != pinned "${PINS.sentinel.alembicHead}"`);
  // Sanitization contract: never a connection URL, never a password, host TAIL
  // only (<= 12 chars). The full panel text is scanned, not just the JSON.
  if (/postgres(ql)?:\/\//i.test(panelText)) throw new Error("sentinel panel leaked a connection URL");
  if (/password/i.test(panelText)) throw new Error("sentinel panel leaked a password field");
  const hostTail = field("host_tail");
  if (typeof hostTail === "string" && hostTail.length > 12) throw new Error(`sentinel host_tail longer than 12 chars (${hostTail.length})`);
  observations.push({ dbSentinel: { alias, normalizedObservations: count === undefined ? null : count, alembicHead: head === undefined ? null : head, hostTailLength: typeof hostTail === "string" ? hostTail.length : null, sanitized: true } });
  steps.push("sentinel-alias-count-head-sanitized");
  // Collapse again: the panel is collapsible and leaves the tab as found.
  await exp.locator("summary").click();
  await page.waitForFunction(() => {
    const el = [...document.querySelectorAll('[data-testid="stExpander"]')].find((e) => (e.textContent || "").includes("Database sentinel"));
    const d = el && el.querySelector("details");
    return !!d && !d.hasAttribute("open");
  }, null, { timeout: STEP_TIMEOUT });
  steps.push("sentinel-collapsed-again");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "db-sentinel",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

// Per-mode pass criteria. Normal sessions must have zero uncaught page errors.
// The asset-block session deliberately breaks a frontend asset, so its
// invariant is "readable fallback survives + no stException", and the blocked
// asset's console/page noise is recorded as an observation, not a failure.
function sessionPassed(r) {
  const summaryOk = r.observations.some(
    (o) => o.textSummaryPreamble !== undefined && o.textSummaryPreamble > 0
  );
  const noException = !r.observations.some((o) => (o.stExceptionWidgets || 0) > 0);
  if (r.mode === "asset-block") return summaryOk && noException;
  return r.pageErrors.length === 0 && summaryOk && noException;
}

(async () => {
  fs.mkdirSync(EVID_DIR, { recursive: true });
  RUN_LOG_PATH = path.join(EVID_DIR, `run-${RUN_STAMP}.log`);
  log(`run log: ${RUN_LOG_PATH}`);
  const envOk = (await probe(`${API_URL}/health`, "API")) && (await probe(DASH_URL, "Dashboard"));
  if (!envOk) {
    log("environment probe failed; start uvicorn + streamlit first (see docs/Dashboard.md)");
    process.exit(2);
  }

  const browser = await chromium.launch({
    executablePath: CHROME,
    headless: true,
    args: ["--no-first-run", "--no-default-browser-check"],
  });

  const results = [];
  let failed = false;
  try {
    // U02: three cold loads + one warm country switch (normal assets),
    // then one chart-asset-fault isolation session.
    if (want("cold-1")) results.push(await runSession(browser, "cold-1", { mode: "cold", mobile: true }));
    if (want("cold-2")) results.push(await runSession(browser, "cold-2", { mode: "cold" }));
    if (want("cold-3")) results.push(await runSession(browser, "cold-3", { mode: "cold" }));
    if (want("warm-switch")) results.push(await runSession(browser, "warm-switch", { mode: "warm-switch" }));
    if (want("asset-block")) results.push(await runSession(browser, "asset-block", { mode: "asset-block" }));
    // U03: the coverage/date-defaults changed flow on real data.
    if (want("u03-coverage")) results.push(await runU03Session(browser, "u03-coverage"));
    // U04: the Overview/navigation changed flow on real data.
    if (want("u04-overview")) results.push(await runU04Session(browser, "u04-overview"));
    // U04.1: the chart-display-modes changed flow on real data.
    if (want("u041-display-modes")) results.push(await runU041Session(browser, "u041-display-modes"));
    // U05: the comparison-controls-and-charts changed flow on real data.
    if (want("u05-comparison")) results.push(await runU05Session(browser, "u05-comparison"));
    // U06: the indexed-comparison changed flow on real data.
    if (want("u06-indexed")) results.push(await runU06Session(browser, "u06-indexed"));
    // U07: the paired-sample-and-scatter Research lab changed flow on real data.
    if (want("u07-research-lab")) results.push(await runU07Session(browser, "u07-research-lab"));
    // U08: the regression-and-period-comparison changed flow on real data.
    if (want("u08-regression")) results.push(await runU08Session(browser, "u08-regression"));
    // U09: the revision-explorer changed flow on real data (honest unavailable
    // state + gdp disjoint-vintage verified alternative; synthetic math in pytest).
    if (want("u09-revision")) results.push(await runU09Session(browser, "u09-revision"));
    // U10: the historical-replay-and-releases changed flow on real data (honest
    // unavailable history + Overview latest-releases panel; synthetic look-ahead
    // math in pytest).
    if (want("u10-replay")) results.push(await runU10Session(browser, "u10-replay"));
    // U11: the evidence-linked AI briefing changed flow on real data (honest
    // empty state + AI-boundary disclosure + read-only Overview preview absence +
    // paid-call neutrality + mobile; "Generate briefing" NEVER clicked, enhanced
    // presentation math pinned in tests/test_briefing_lab.py against a mock).
    if (want("u11-briefing")) results.push(await runU11Session(browser, "u11-briefing"));
    // U12: the end-to-end integration changed flow on real data — ONE continuous
    // first-visit journey reconciling a shared USA GDP value across Overview and
    // Comparison against the API, the three U04.1 display modes on the Country
    // chart, Research/Provenance(Replay)/Briefing inspect-only, zero paid calls.
    if (want("u12-integration")) results.push(await runU12Session(browser, "u12-integration"));
    // U14: the GDPC1 revision-chain changed flow on real data — confirmed release-53
    // marks (first stored / earliest archive-visible / confirmed first release marked
    // separately), the three-point verified -19.020 revision, the explicitly-labeled
    // archive view (stored-vintage visibility, not public release) and the release-
    // evidence expander (date precision). Full 46-vintage chain math in u14_acceptance.
    if (want("u14-gdpc1")) results.push(await runU14Session(browser, "u14-gdpc1"));
    // U15: the GDP-levels + international-rates changed flow on real data — the
    // constant-LCU USA+China common-base index (both 100 at base 1960, >=10 common
    // years, relative-growth legend, all-10 coverage) and the BIS month-end rate
    // pilot (10 source-verified series, convention distinction, DEU euro-area gap
    // never spliced, BIS US != FEDFUNDS, indexed mode excluded). Desktop + mobile.
    if (want("u15-gdp-rates")) results.push(await runU15Session(browser, "u15-gdp-rates"));
    // U16: the dashboard/research UX changed flow on real data — four cards +
    // dates above the desktop fold, collapsible detail + decorative sparkline +
    // native fallback first, the in-page mobile chart-mode entry synced two ways,
    // the preserved Brazil 5-point 0/0/4 bridges, the monthly common-annual basis
    // (derived 12-month mean vs an independent API calculation + definition +
    // incompatible coverage + no-common state), the mixed latest-date notice,
    // research results-before-tables with byte-identical exports, the collapsed
    // provenance full-vintage table, and a blocked-Plotly-bundle fallback check.
    if (want("u16-dashboard-ux")) results.push(await runU16Session(browser, "u16-dashboard-ux"));
    // U16.3: the Overview-layout legibility changed flow on real data — the
    // compact status line (served count / human providers / freshness cue, no
    // raw codes), four cards + dates measured live above the fold at 1440x900
    // (scrollTop 0, rendered fonts) and 1366x768 (no clipping), the 390x844
    // one-column mobile stack with the first card readable and no horizontal
    // overflow, USA->BRA->USA + Research lab return, the rounded GDP card
    // reconciled to the Country table's full-precision raw value, and request
    // neutrality (zero paid calls, no duplicate /observations fetch).
    if (want("u163-overview-layout")) results.push(await runU163Session(browser, "u163-overview-layout"));
    // U16.4: the Comparison chart-system changed flow on real data — the new
    // prominent empty-intersection recovery button (count + names) and its
    // chart-refreshing click, the partial-support caption, the ten-economy
    // horizontal legend with unambiguous focus identity, common-period bar
    // parity against an independent API expectation, zero extra /observations
    // fetch on a pure display/view toggle, and mobile 390x844 with no overflow.
    if (want("u164-chart-comparison")) results.push(await runU164Session(browser, "u164-chart-comparison"));
    // U16.5: the four one-click research cases on Overview — open each, change one
    // parameter, return with no stale-sample leakage; mobile; zero paid / no dup fetch.
    if (want("u165-research-cases")) results.push(await runU165Session(browser, "u165-research-cases"));
    // U16.6: the structured Country Profile on real data — five-section dated
    // snapshot + native fallback, atomic USA->CHN->BRA->USA switch reconciled to
    // the raw series, USA-only rate named Unavailable for a non-US economy, a
    // survey-wave prior, the peer handoff opening a common-period bar comparison
    // AND pre-seeding the Comparison tab, a cross-currency level refused as size,
    // a best-effort no-common-period explanation, mobile; zero paid / no dup fetch.
    if (want("u166-country-profiles")) results.push(await runU166Session(browser, "u166-country-profiles"));
    // U16.7: the Overview latest-updates feed + the Provenance chronological
    // timeline (four date kinds distinct, independent event count) + the
    // three-cutoff replay (no look-ahead, history == chart == CSV, exact
    // -19.020 revision cross-checked vs the U14 release-evidence pins) +
    // event-type filter/reset + a retrieval-proxy series archive-only + mobile;
    // zero paid / no dup fetch.
    if (want("u167-releases-timeline")) results.push(await runU167Session(browser, "u167-releases-timeline"));
    // U16.2 ADDITIVE (env-gated, default OFF): the sanitized DB sentinel panel.
    if (SENTINEL && want("db-sentinel")) results.push(await runSentinelSession(browser, "db-sentinel"));
  } catch (err) {
    log(`SMOKE FAILURE: ${err.stack || err}`);
    failed = true;
  } finally {
    await browser.close();
  }

  for (const r of results) {
    const ok = sessionPassed(r);
    if (!ok) failed = true;
    log(
      `session ${r.session} (${r.mode}): steps=${r.steps.length} elapsed=${r.elapsedMs}ms ` +
        `consoleErrors=${r.consoleErrors.length} pageErrors=${r.pageErrors.length} ` +
        `failedRequests=${r.failedRequests.length} ` +
        `plotlyMentioned=${r.classification.plotlyMentioned} ` +
        `dataframeCssMentioned=${r.classification.dataframeCssMentioned} ` +
        `passed=${ok}`
    );
  }
  if (ONLY.length) {
    // Targeted run: every eligible named session must have completed.
    const eligible = ONLY.filter((x) => x !== "db-sentinel" || SENTINEL).length;
    if (results.length < eligible) failed = true;
  } else {
    if (results.length < 23) failed = true; // a session never completed
    if (SENTINEL && results.length < 24) failed = true; // the gated sentinel session never completed
  }

  const report = {
    generatedAt: new Date().toISOString(),
    dashUrl: DASH_URL,
    apiUrl: API_URL,
    tabs: TABS,
    viewportDesktop: DESKTOP,
    viewportMobile: MOBILE,
    briefingGenerationTriggered: false,
    coldLoads: results.filter((r) => r.mode === "cold").length,
    warmCountrySwitch: results.some((r) => r.mode === "warm-switch"),
    chartAssetIsolation: results.some((r) => r.mode === "asset-block"),
    u03CoverageFlow: results.some((r) => r.mode === "u03-coverage"),
    u04OverviewFlow: results.some((r) => r.mode === "u04-overview"),
    u041DisplayModesFlow: results.some((r) => r.mode === "u041-display-modes"),
    u05ComparisonFlow: results.some((r) => r.mode === "u05-comparison"),
    u06IndexedFlow: results.some((r) => r.mode === "u06-indexed"),
    u07ResearchLabFlow: results.some((r) => r.mode === "u07-research-lab"),
    u08RegressionFlow: results.some((r) => r.mode === "u08-regression"),
    u09RevisionFlow: results.some((r) => r.mode === "u09-revision"),
    u10ReplayFlow: results.some((r) => r.mode === "u10-replay"),
    u11BriefingFlow: results.some((r) => r.mode === "u11-briefing"),
    u12IntegrationFlow: results.some((r) => r.mode === "u12-integration"),
    u14Gdpc1Flow: results.some((r) => r.mode === "u14-gdpc1"),
    u15GdpRatesFlow: results.some((r) => r.mode === "u15-gdp-rates"),
    u16DashboardUxFlow: results.some((r) => r.mode === "u16-dashboard-ux"),
    u163OverviewLayoutFlow: results.some((r) => r.mode === "u163-overview-layout"),
    u164ChartComparisonFlow: results.some((r) => r.mode === "u164-chart-comparison"),
    u165ResearchCasesFlow: results.some((r) => r.mode === "u165-research-cases"),
    u166CountryProfilesFlow: results.some((r) => r.mode === "u166-country-profiles"),
    sentinelPanel: results.some((r) => r.mode === "db-sentinel"),
    pinsFile: process.env.MACROPULSE_SMOKE_PINS || null,
    entryTab: OVERVIEW_TAB,
    passed: !failed,
    sessions: results,
  };
  const reportPath = path.join(EVID_DIR, "smoke-report.json");
  fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));
  log(`report written: ${reportPath}`);
  log(failed ? "SMOKE RESULT: FAIL" : "SMOKE RESULT: PASS");
  process.exit(failed ? 1 : 0);
})().catch((err) => {
  log(`harness crashed: ${err.stack || err}`);
  process.exit(2);
});
