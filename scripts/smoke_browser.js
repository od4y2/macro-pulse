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
 * The AI briefing tab is inspected only - "Generate briefing" is NEVER
 * clicked (no paid LLM generation during smoke).
 *
 * Usage:
 *   node scripts/smoke_browser.js
 * Environment overrides:
 *   DASH_URL   (default http://127.0.0.1:8501)
 *   API_URL    (default http://127.0.0.1:8000) - health-probed before start
 *   EVID_DIR   (default evidence/U04/browser)
 *   CHROME     (default "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
 * Exit code: 0 = smoke passed, 1 = smoke failed, 2 = environment/app unreachable.
 */
"use strict";

const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");

const DASH_URL = process.env.DASH_URL || "http://127.0.0.1:8501";
const API_URL = process.env.API_URL || "http://127.0.0.1:8000";
const EVID_DIR = process.env.EVID_DIR || path.join("evidence", "U04", "browser");
const CHROME =
  process.env.CHROME ||
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

const TABS = ["Country view", "Comparison view", "Provenance view", "AI briefing"];
const OVERVIEW_TAB = "Overview"; // U04 entry point; the original four keep their labels
const DATA_TABS = TABS.slice(0, 3); // tabs that carry a text-summary fallback
const DESKTOP = { width: 1440, height: 900 };
const MOBILE = { width: 390, height: 844 };
const STEP_TIMEOUT = 60_000;
const SUMMARY_PREAMBLE = "Plain-text summary";

function log(msg) {
  const stamp = new Date().toISOString();
  console.log(`[${stamp}] ${msg}`);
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
  await page.getByRole("tab", { name: TABS[0] }).waitFor({ timeout: STEP_TIMEOUT });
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
    await assertTextSummary(page, name, observations, { requireValue: name === TABS[0] });
  }
  const file = path.join(EVID_DIR, `${evidName}.png`);
  await page.screenshot({ path: file, fullPage: true });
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
  await page.screenshot({ path: file, fullPage: true });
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
  await page.screenshot({ path: file, fullPage: true });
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
  await box.click({ timeout: 10_000 });
  const options = page.locator('[role="option"]');
  await options.first().waitFor({ timeout: 10_000 });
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
  await clickTab(page, TABS[0], `${name}-country-survey`, shots, observations, { checkSummary: true });
  await assertCoverageCaption(page, "country/account(sparse-survey)", observations, {
    observedValues: 5, gridPeriods: 66, sourceGaps: 61, survey: true, noData: false,
  });
  await assertFullHistoryToggle(page, `${name}-country-fullhistory`, shots, observations);
  steps.push("country-sparse-survey+fullhistory");

  // Comparison view: switch to a DENSE series (Real GDP growth). The coverage
  // headline still separates the two missingness kinds, the survey note is
  // gated OFF (GDP metadata never says "survey"), and the same toggle works.
  await clickTab(page, TABS[1], `${name}-comparison-default`, shots, observations, { checkSummary: true });
  await selectIndicator(page, "Real GDP growth");
  await assertCoverageCaption(page, "comparison/gdp(dense)", observations, { survey: false, noData: false });
  await assertFullHistoryToggle(page, `${name}-comparison-fullhistory`, shots, observations);
  const exc = await page.locator('[data-testid="stException"]').count();
  if (exc > 0) throw new Error("stException in comparison after indicator switch");
  const gdpShot = path.join(EVID_DIR, `${name}-comparison-gdp.png`);
  await page.screenshot({ path: gdpShot, fullPage: true });
  shots.push(gdpShot);
  steps.push("comparison-gdp+fullhistory");

  // Remaining tabs; briefing inspected only (no paid generation).
  await clickTab(page, TABS[2], `${name}-provenance`, shots, observations, { checkSummary: true });
  await clickTab(page, TABS[3], `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  steps.push("tabs:provenance,briefing");

  // Mobile viewport (390x844).
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  await page.screenshot({ path: mobileShot, fullPage: false });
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
const USA_CARDS = [
  { label: "Real GDP growth", value: "2.16 % per year", caption: "2025-01-01 · -0.63 pp vs 2024-01-01 (down)" },
  { label: "Consumer price inflation", value: "2.95 % per year", caption: "2024-01-01 · -1.17 pp vs 2023-01-01 (down)" },
  { label: "Unemployment rate", value: "4.2 %", caption: "2025-01-01 · +0.18 pp vs 2024-01-01 (up)" },
  { label: "Short-term policy rate", value: "3.63 % per annum", caption: "2026-08-01 · 0 pp vs 2026-07-01 (unchanged)" },
];
const BRA_CARDS = [
  { label: "Real GDP growth", value: "2.29 % per year", caption: "2025-01-01 · -1.13 pp vs 2024-01-01 (down)" },
  { label: "Consumer price inflation", value: "5.02 % per year", caption: "2025-01-01 · +0.65 pp vs 2024-01-01 (up)" },
  { label: "Unemployment rate", value: "5.97 %", caption: "2025-01-01 · -0.83 pp vs 2024-01-01 (down)" },
  { label: "Short-term policy rate", value: "Unavailable", caption: "No observations served for this economy. The catalog covers USA only." },
];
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
  await box.click({ timeout: 10_000 });
  const options = page.locator('[role="option"]');
  await options.first().waitFor({ timeout: 10_000 });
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
  const tabLabels = (await page.getByRole("tab").allInnerTexts()).map((t) => t.trim());
  observations.push({ tabOrder: tabLabels });
  if (tabLabels[0] !== OVERVIEW_TAB || JSON.stringify(tabLabels.slice(1)) !== JSON.stringify(TABS))
    throw new Error(`tab bar must be [Overview, ...original four], saw ${JSON.stringify(tabLabels)}`);
  await assertOverviewActive(page, "default-entry", USA_CARDS[0].value, observations);
  const usaShot = path.join(EVID_DIR, `${name}-overview-usa.png`);
  await page.screenshot({ path: usaShot, fullPage: true });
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
  await page.screenshot({ path: braShot, fullPage: true });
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
    if (tab === TABS[3]) await briefingUntouched(page, name, steps);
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
  observations.push({ diagnosticsExpanderCode: expCode.includes("127.0.0.1:8000") });
  if (!expCode.includes("127.0.0.1:8000"))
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
  await page.screenshot({ path: mobileShot, fullPage: false });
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
    await clickTab(page, TABS[3], `${name}-tab-briefing`, shots, observations);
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
      await clickTab(page, TABS[0], `${name}-tab-country-pre-change`, shots, observations, {
        checkSummary: true,
      });
      await changeCountry(page, shots, name);
      await assertTextSummary(page, `${TABS[0]} (after switch)`, observations, { requireValue: true });
      const exceptions = await page.locator('[data-testid="stException"]').count();
      if (exceptions > 0) throw new Error("stException after country switch");
      steps.push("country-change");
    }
    if (mobile) {
      await page.setViewportSize(MOBILE);
      await page.waitForTimeout(1500);
      const mobileShot = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
      await page.screenshot({ path: mobileShot, fullPage: false });
      shots.push(mobileShot);
      steps.push("mobile-viewport");
      await page.setViewportSize(DESKTOP);
    }
    await clickTab(page, TABS[3], `${name}-tab-briefing-final`, shots, observations);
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
    results.push(await runSession(browser, "cold-1", { mode: "cold", mobile: true }));
    results.push(await runSession(browser, "cold-2", { mode: "cold" }));
    results.push(await runSession(browser, "cold-3", { mode: "cold" }));
    results.push(await runSession(browser, "warm-switch", { mode: "warm-switch" }));
    results.push(await runSession(browser, "asset-block", { mode: "asset-block" }));
    // U03: the coverage/date-defaults changed flow on real data.
    results.push(await runU03Session(browser, "u03-coverage"));
    // U04: the Overview/navigation changed flow on real data.
    results.push(await runU04Session(browser, "u04-overview"));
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
  if (results.length < 7) failed = true; // a session never completed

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
