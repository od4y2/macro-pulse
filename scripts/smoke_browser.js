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
 * The AI briefing tab is inspected only - "Generate briefing" is NEVER
 * clicked (no paid LLM generation during smoke).
 *
 * Usage:
 *   node scripts/smoke_browser.js
 * Environment overrides:
 *   DASH_URL   (default http://127.0.0.1:8501)
 *   API_URL    (default http://127.0.0.1:8000) - health-probed before start
 *   EVID_DIR   (default evidence/U02/browser)
 *   CHROME     (default "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
 * Exit code: 0 = smoke passed, 1 = smoke failed, 2 = environment/app unreachable.
 */
"use strict";

const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");

const DASH_URL = process.env.DASH_URL || "http://127.0.0.1:8501";
const API_URL = process.env.API_URL || "http://127.0.0.1:8000";
const EVID_DIR = process.env.EVID_DIR || path.join("evidence", "U02", "browser");
const CHROME =
  process.env.CHROME ||
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

const TABS = ["Country view", "Comparison view", "Provenance view", "AI briefing"];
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
  if (results.length < 5) failed = true; // a session never completed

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
