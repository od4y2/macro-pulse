#!/usr/bin/env node
/**
 * U13 cold/warm timing baselines (audit-unit tooling; U20 re-runs the SAME
 * protocol under the same conditions).
 *
 * Protocol (fixed, documented in docs/SourceCoverageAudit.md):
 *   - 3 COLD starts: brand-new browser context each (isolated client cache),
 *     desktop viewport 1440x900, system Chrome headless, normal assets.
 *     Timed navigation-start -> CONTENT-AVAILABLE on the default Overview
 *     tab: app shell visible + "Headline overview" rendered + status widget
 *     idle + zero stException. Content-based waits, never fixed sleeps.
 *   - 3 WARM country switches: one fresh context, load, Country view tab,
 *     wait for its text-summary value bullet; then 3 consecutive country
 *     changes (first option whose label differs from the current selection,
 *     deterministic given the stable registration order). Each switch is
 *     timed option-click -> CONTENT-AVAILABLE: the visible text summary must
 *     CHANGE from its pre-switch snapshot (freshness proof - with a warm
 *     server cache the rerun can be instant and no busy widget ever
 *     renders), then status idle + visible value bullet + combobox shows
 *     the target + zero stException.
 *   - Request counts: browser HTTP requests / websockets / failed requests
 *     (Playwright events) AND server-side API requests (uvicorn access-log
 *     line delta; the dashboard fetches the API SERVER-SIDE, so browser
 *     counters alone never see /observations - the U11 lesson).
 *   - Exception counts: console errors, uncaught page errors, stException
 *     widgets. PASS = content reached + 0 page errors + 0 stException.
 *
 * Fixed conditions recorded per run: viewport, Chrome version, URLs, server
 * process uptimes, run timestamp. The data snapshot is verified UNCHANGED
 * before/after by the SQL fingerprint in evidence/U13 (no DB writes here).
 *
 * Run:
 *   DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000 \
 *   NODE_PATH=/tmp/node_modules EVID_DIR=evidence/U13/timing \
 *   UVICORN_LOG=logs/u04-uvicorn.log node scripts/u13_timing.js
 *
 * Exit 0 = all 6 measurements content-available with zero exceptions;
 * 1 = a session failed honestly; 2 = environment probe failed.
 */

const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");

const DASH_URL = process.env.DASH_URL || "http://127.0.0.1:8130";
const API_URL = process.env.API_URL || "http://127.0.0.1:8000";
const EVID_DIR = process.env.EVID_DIR || path.join("evidence", "U13", "timing");
const UVICORN_LOG = process.env.UVICORN_LOG || "logs/u04-uvicorn.log";
const CHROME =
  process.env.CHROME ||
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const DESKTOP = { width: 1440, height: 900 };
const STEP_TIMEOUT = 60_000;
const COUNTRY_TAB = "Country view";
const SUMMARY_PREAMBLE = "Plain-text summary";

function log(msg) {
  console.log(`[${new Date().toISOString()}] ${msg}`);
}

function apiLogLines() {
  try {
    return fs
      .readFileSync(UVICORN_LOG, "utf8")
      .split("\n")
      .filter((l) => l.includes('"GET /') || l.includes('"POST /'));
  } catch {
    return [];
  }
}

function attachRecorder(context) {
  const rec = {
    requests: 0,
    websockets: 0,
    failedRequests: 0,
    consoleErrors: [],
    pageErrors: [],
  };
  context.on("request", () => rec.requests++);
  context.on("websocket", () => rec.websockets++);
  context.on("requestfailed", (r) => {
    rec.failedRequests++;
    log(`requestfailed: ${r.url().slice(0, 120)} ${r.failure()?.errorText}`);
  });
  context.on("page", (page) => {
    page.on("console", (m) => {
      if (m.type() === "error") rec.consoleErrors.push(m.text().slice(0, 200));
    });
    page.on("pageerror", (e) => rec.pageErrors.push(String(e).slice(0, 200)));
  });
  return rec;
}

async function waitApp(page) {
  await page.waitForSelector('[data-testid="stAppViewContainer"]', {
    state: "visible",
    timeout: STEP_TIMEOUT,
  });
  await page.getByRole("tab", { name: COUNTRY_TAB }).waitFor({ timeout: STEP_TIMEOUT });
  await page.waitForFunction(
    () => !document.querySelector('[data-testid="stStatusWidget"]'),
    null,
    { timeout: STEP_TIMEOUT, polling: 100 }
  );
}

async function waitOverviewContent(page) {
  await page.getByText("Headline overview", { exact: false }).first().waitFor({
    state: "visible",
    timeout: STEP_TIMEOUT,
  });
  await page.waitForFunction(
    () => !document.querySelector('[data-testid="stStatusWidget"]'),
    null,
    { timeout: STEP_TIMEOUT, polling: 100 }
  );
  const exceptions = await page.locator('[data-testid="stException"]').count();
  if (exceptions > 0) throw new Error(`stException on Overview (${exceptions})`);
}

async function waitCountryContent(page) {
  // Visible text-summary preamble + a value bullet carrying provenance.
  // Scope to :visible - Streamlit keeps EVERY tab's widgets in the DOM
  // (hidden), so an unscoped .first() can match another tab's preamble.
  await page
    .locator('[data-testid="stCaptionContainer"]:visible')
    .filter({ hasText: SUMMARY_PREAMBLE })
    .first()
    .waitFor({ state: "visible", timeout: STEP_TIMEOUT });
  await page
    .locator('[data-testid="stMarkdownContainer"]:visible')
    .filter({ hasText: /vintage/ })
    .first()
    .waitFor({ state: "visible", timeout: STEP_TIMEOUT });
  await page.waitForFunction(
    () => !document.querySelector('[data-testid="stStatusWidget"]'),
    null,
    { timeout: STEP_TIMEOUT, polling: 100 }
  );
  const exceptions = await page.locator('[data-testid="stException"]').count();
  if (exceptions > 0) throw new Error(`stException in Country view (${exceptions})`);
}

function countryBox(page) {
  return page
    .locator('[data-testid="stSidebar"], .main, body')
    .getByLabel(/^Country$/, { exact: true })
    .first();
}

async function openCountryOptions(page) {
  const box = countryBox(page);
  // Read the CURRENT selection BEFORE opening the listbox: the react-aria
  // type-to-filter input can clear while open, which would make the
  // "different option" search pick the already-selected country (a no-op
  // click triggers no rerun and no busy signal).
  const current = (await box.inputValue()).trim();
  await box.click({ timeout: 10_000 });
  const options = page.locator('[role="option"]');
  await options.first().waitFor({ timeout: 10_000 });
  return { box, options, current };
}

async function visibleSummaryText(page) {
  return await page
    .locator('[data-testid="stMarkdownContainer"]:visible')
    .filter({ hasText: /vintage/ })
    .first()
    .innerText();
}

async function waitSwitchContent(page, targetLabel, prevSummary) {
  // Freshness guard = CONTENT CHANGE, not busy observation. Measured lesson:
  // with a warm server-side cache the rerun can be near-instant and the
  // stStatusWidget / stSpinner may NEVER render, so a busy-start guard is
  // unreliable. The visible text summary carries the country's latest
  // values + provenance; it differs between countries, so "summary text
  // changed from the pre-switch snapshot" proves the new content rendered
  // (a stale idle pass is impossible). Then: status idle + target shown.
  await page.waitForFunction(
    (prev) => {
      const els = Array.from(
        document.querySelectorAll('[data-testid="stMarkdownContainer"]')
      ).filter((e) => e.offsetParent !== null && /vintage/.test(e.textContent));
      return els.length > 0 && els[0].textContent !== prev;
    },
    prevSummary,
    { timeout: STEP_TIMEOUT, polling: 100 }
  );
  await page.waitForFunction(
    () =>
      !document.querySelector('[data-testid="stStatusWidget"]') &&
      !document.querySelector('[data-testid="stSpinner"]'),
    null,
    { timeout: STEP_TIMEOUT, polling: 100 }
  );
  await waitCountryContent(page);
  const value = await countryBox(page).inputValue();
  if (value.trim() !== targetLabel.trim())
    throw new Error(`combobox shows "${value}" not target "${targetLabel}"`);
}

function median(xs) {
  const s = [...xs].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

async function coldSession(browser, i) {
  const name = `cold-${i}`;
  const context = await browser.newContext({ viewport: DESKTOP });
  const rec = attachRecorder(context);
  const page = await context.newPage();
  const apiBefore = apiLogLines().length;
  const t0 = Date.now();
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  const tNav = Date.now();
  await waitApp(page);
  const tApp = Date.now();
  await waitOverviewContent(page);
  const tContent = Date.now();
  const apiAfter = apiLogLines();
  const apiDelta = apiAfter.slice(apiBefore);
  await page.screenshot({ path: path.join(EVID_DIR, `${name}.png`), fullPage: true });
  const exceptions = await page.locator('[data-testid="stException"]').count();
  await context.close();
  const r = {
    session: name,
    kind: "cold",
    cold_ms: tContent - t0,
    nav_ms: tNav - t0,
    app_ms: tApp - tNav,
    content_ms: tContent - tApp,
    browser_requests: rec.requests,
    websockets: rec.websockets,
    failed_requests: rec.failedRequests,
    console_errors: rec.consoleErrors.length,
    page_errors: rec.pageErrors.length,
    st_exceptions: exceptions,
    api_requests: apiDelta.length,
    api_observations_requests: apiDelta.filter((l) => l.includes("/observations")).length,
    pass: rec.pageErrors.length === 0 && exceptions === 0,
  };
  log(`${name}: cold_ms=${r.cold_ms} api_requests=${r.api_requests} pass=${r.pass}`);
  return r;
}

async function warmSession(browser) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const rec = attachRecorder(context);
  const page = await context.newPage();
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  await page.getByRole("tab", { name: COUNTRY_TAB }).click();
  await page
    .getByRole("tab", { name: COUNTRY_TAB })
    .evaluate((el) => el.scrollIntoView({ block: "start" }))
    .catch(() => {});
  await waitCountryContent(page);
  const results = [];
  for (let i = 1; i <= 3; i++) {
    const name = `warm-${i}`;
    const { box, options, current } = await openCountryOptions(page);
    const texts = await options.allTextContents();
    const idx = texts.findIndex((t) => t.trim() !== current);
    if (idx < 0) throw new Error("no option differs from current selection");
    log(`${name}: current="${current}" target="${texts[idx].trim()}" (option ${idx})`);
    const target = texts[idx].trim();
    const prevSummary = await visibleSummaryText(page);
    const apiBefore = apiLogLines().length;
    const reqBefore = rec.requests;
    const t0 = Date.now();
    await options.nth(idx).click();
    await waitSwitchContent(page, target, prevSummary);
    const tContent = Date.now();
    const apiDelta = apiLogLines().slice(apiBefore);
    await page.screenshot({
      path: path.join(EVID_DIR, `${name}.png`),
      fullPage: true,
    });
    const exceptions = await page.locator('[data-testid="stException"]').count();
    const r = {
      session: name,
      kind: "warm",
      from: current,
      to: target,
      warm_ms: tContent - t0,
      browser_requests: rec.requests - reqBefore,
      failed_requests: rec.failedRequests,
      console_errors: rec.consoleErrors.length,
      page_errors: rec.pageErrors.length,
      st_exceptions: exceptions,
      api_requests: apiDelta.length,
      api_observations_requests: apiDelta.filter((l) => l.includes("/observations")).length,
      pass: rec.pageErrors.length === 0 && exceptions === 0,
    };
    log(`${name}: ${current} -> ${target} warm_ms=${r.warm_ms} api_requests=${r.api_requests} pass=${r.pass}`);
    results.push(r);
  }
  await context.close();
  return results;
}

(async () => {
  fs.mkdirSync(EVID_DIR, { recursive: true });
  // Environment probe (same as the smoke harness).
  for (const [url, label] of [[`${API_URL}/health`, "API"], [DASH_URL, "Dashboard"]]) {
    const res = await fetch(url, { signal: AbortSignal.timeout(10_000) }).catch(() => null);
    if (!res || !res.ok) {
      log(`environment probe failed: ${label} ${url}`);
      process.exit(2);
    }
  }
  const browser = await chromium.launch({
    executablePath: CHROME,
    headless: true,
    args: ["--no-first-run", "--no-default-browser-check"],
  });
  const conditions = {
    timestamp: new Date().toISOString(),
    viewport: DESKTOP,
    chrome_version: browser.version(),
    headless: true,
    dash_url: DASH_URL,
    api_url: API_URL,
    uvicorn_log: UVICORN_LOG,
    protocol: "3 cold (fresh context, Overview content) + 3 warm (Country view switches, content-change freshness guard + idle + target combobox)",
    server_side_fetch_note:
      "dashboard fetches the API server-side; browser request counters see assets/websocket only, api_requests comes from the uvicorn access-log delta",
  };
  const sessions = [];
  let failed = false;
  try {
    for (let i = 1; i <= 3; i++) sessions.push(await coldSession(browser, i));
    sessions.push(...(await warmSession(browser)));
  } catch (e) {
    log(`SESSION ERROR: ${e}`);
    failed = true;
  } finally {
    await browser.close();
  }
  const cold = sessions.filter((s) => s.kind === "cold").map((s) => s.cold_ms);
  const warm = sessions.filter((s) => s.kind === "warm").map((s) => s.warm_ms);
  const report = {
    conditions,
    sessions,
    summary: {
      cold_n: cold.length,
      cold_median_ms: cold.length ? median(cold) : null,
      cold_min_ms: cold.length ? Math.min(...cold) : null,
      cold_max_ms: cold.length ? Math.max(...cold) : null,
      warm_n: warm.length,
      warm_median_ms: warm.length ? median(warm) : null,
      warm_min_ms: warm.length ? Math.min(...warm) : null,
      warm_max_ms: warm.length ? Math.max(...warm) : null,
      all_pass: sessions.length === 6 && sessions.every((s) => s.pass),
    },
  };
  fs.writeFileSync(path.join(EVID_DIR, "timing-baselines.json"), JSON.stringify(report, null, 2));
  log(`SUMMARY ${JSON.stringify(report.summary)}`);
  log(`report: ${path.join(EVID_DIR, "timing-baselines.json")}`);
  process.exit(failed || !report.summary.all_pass ? 1 : 0);
})();
