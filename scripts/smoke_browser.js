#!/usr/bin/env node
/**
 * U01 repeatable browser smoke harness for the MacroPulse Streamlit dashboard.
 *
 * Runs two isolated sessions against a RUNNING app (start the API + Streamlit
 * first; this script never starts or stops services):
 *   1. fresh  - brand-new browser context, first ever visit
 *   2. warm   - second isolated context, initial load then reload
 *
 * Each session visits all four tabs (Country, Comparison, Provenance,
 * AI briefing) and performs one country change in the Country view.
 * The AI briefing tab is inspected only - "Generate briefing" is NEVER
 * clicked (no paid LLM generation during smoke).
 *
 * Failures are recorded, not guessed at: console errors and page errors are
 * captured verbatim; Plotly JS / DataFrame CSS problems are classified only
 * when the captured text actually mentions them.
 *
 * Usage:
 *   node scripts/smoke_browser.js
 * Environment overrides:
 *   DASH_URL   (default http://127.0.0.1:8501)
 *   API_URL    (default http://127.0.0.1:8000) - health-probed before start
 *   EVID_DIR   (default evidence/U01/browser)
 *   CHROME     (default "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
 * Exit code: 0 = smoke passed, 1 = smoke failed, 2 = environment/app unreachable.
 */
"use strict";

const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");

const DASH_URL = process.env.DASH_URL || "http://127.0.0.1:8501";
const API_URL = process.env.API_URL || "http://127.0.0.1:8000";
const EVID_DIR = process.env.EVID_DIR || path.join("evidence", "U01", "browser");
const CHROME =
  process.env.CHROME ||
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

const TABS = ["Country view", "Comparison view", "Provenance view", "AI briefing"];
const DESKTOP = { width: 1440, height: 900 };
const MOBILE = { width: 390, height: 844 };
const STEP_TIMEOUT = 60_000;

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
  // Streamlit renders progressively; wait until the first tab button exists
  // and the running-man indicator is gone.
  await page.getByRole("tab", { name: TABS[0] }).waitFor({ timeout: STEP_TIMEOUT });
  await page
    .waitForFunction(
      () => !document.querySelector('[data-testid="stStatusWidget"] img[alt="Running"]'),
      { timeout: STEP_TIMEOUT }
    )
    .catch(() => log("status widget still busy after wait; continuing"));
}

async function clickTab(page, name, evidName, shots, observations) {
  await page.getByRole("tab", { name }).click();
  await page
    .getByRole("tab", { name })
    .evaluate((el) => el.scrollIntoView({ block: "start" }))
    .catch(() => {});
  await page.waitForTimeout(2500); // let charts finish drawing
  // Observations, recorded not guessed: exception widgets, chart elements.
  const exceptions = await page.locator('[data-testid="stException"]').count();
  const plotly = await page.locator(".js-plotly-plot").count();
  const dataframes = await page.locator('[data-testid="stDataFrame"]').count();
  observations.push({ tab: name, stExceptionWidgets: exceptions, plotlyCharts: plotly, dataFrames: dataframes });
  if (exceptions > 0) throw new Error(`stException widget visible in tab "${name}"`);
  const file = path.join(EVID_DIR, `${evidName}.png`);
  await page.screenshot({ path: file, fullPage: true });
  shots.push(file);
  log(`tab visited: ${name} (exceptions=${exceptions} plotly=${plotly} dataframes=${dataframes}) -> ${file}`);
}

async function changeCountry(page, shots, evidPrefix) {
  // One country change in the Country view: open the "Country" selectbox and
  // pick the second option (different from the default first entry).
  const box = page.locator('[data-testid="stSidebar"], .main, body')
    .getByLabel(/^Country$/, { exact: true })
    .first();
  let target;
  try {
    target = box;
    await target.click({ timeout: 10_000 });
  } catch {
    // Fallback: Streamlit renders the label text above a combobox input.
    target = page.getByRole("combobox").first();
    await target.click({ timeout: 10_000 });
  }
  // Streamlit (react-aria) renders selectbox options as <div role="option">,
  // not <li>; match the role generically so the dropdown is found.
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

async function runSession(browser, name, { reload }) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();

  log(`session ${name}: navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");
  await page.screenshot({ path: path.join(EVID_DIR, `${name}-load.png`), fullPage: true });
  shots.push(path.join(EVID_DIR, `${name}-load.png`));

  if (reload) {
    log(`session ${name}: reloading (warm session)`);
    await page.reload({ waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
    await waitApp(page);
    steps.push("reload");
  }

  // All four tabs, in order.
  for (const tab of TABS) {
    await clickTab(page, tab, `${name}-tab-${tab.split(" ")[0].toLowerCase()}`, shots, observations);
    steps.push(`tab:${tab}`);
  }

  // One country change happens in the Country view.
  await clickTab(page, TABS[0], `${name}-tab-country-pre-change`, shots, observations);
  await changeCountry(page, shots, name);
  steps.push("country-change");

  // Mobile viewport snapshot of the country tab (interface skill sizes).
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1500);
  const mobile = path.join(EVID_DIR, `${name}-mobile-390x844.png`);
  await page.screenshot({ path: mobile, fullPage: false });
  shots.push(mobile);
  steps.push("mobile-viewport");

  // Never press "Generate briefing"; assert the button exists but is untouched.
  await page.setViewportSize(DESKTOP);
  await clickTab(page, TABS[3], `${name}-tab-briefing-final`, shots, observations);
  const gen = page.getByRole("button", { name: "Generate briefing" });
  const genVisible = await gen.isVisible().catch(() => false);
  steps.push(`briefing-button-visible:${genVisible}`);
  log(`session ${name}: Generate briefing button visible=${genVisible} (NOT clicked)`);

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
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
    results.push(await runSession(browser, "fresh", { reload: false }));
    results.push(await runSession(browser, "warm", { reload: true }));
  } catch (err) {
    log(`SMOKE FAILURE: ${err.stack || err}`);
    failed = true;
  } finally {
    await browser.close();
  }

  for (const r of results) {
    // Failure = uncaught page error (charts/scripts broken) or a thrown step
    // (stException widget, missing tab, failed interaction). Console errors
    // are RECORDED as observations, not auto-failures: browsers emit console
    // noise that does not break the app; they are classified verbatim above.
    if (r.pageErrors.length > 0) failed = true;
    log(
      `session ${r.session}: steps=${r.steps.length} elapsed=${r.elapsedMs}ms ` +
        `consoleErrors=${r.consoleErrors.length} pageErrors=${r.pageErrors.length} ` +
        `failedRequests=${r.failedRequests.length} ` +
        `plotlyMentioned=${r.classification.plotlyMentioned} ` +
        `dataframeCssMentioned=${r.classification.dataframeCssMentioned}`
    );
  }
  if (results.length < 2) failed = true; // a session never completed

  const report = {
    generatedAt: new Date().toISOString(),
    dashUrl: DASH_URL,
    apiUrl: API_URL,
    tabs: TABS,
    viewportDesktop: DESKTOP,
    viewportMobile: MOBILE,
    briefingGenerationTriggered: false,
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
