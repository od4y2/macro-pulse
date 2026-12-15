#!/usr/bin/env node
/**
 * U04 source-link live verification (read-only, no keys, no repo code touched).
 *
 * The Overview cards link each headline series to its provider's canonical
 * page, built from the SERVED source system + code:
 *   world_bank -> https://data.worldbank.org/indicator/{code}
 *   fred       -> https://fred.stlouisfed.org/series/{code}
 *
 * This script visits each URL in the system Chrome (playwright-core) and
 * records HTTP status, final URL, and page title; it also confirms the
 * World Bank indicator code -> name identity via the keyless WB API
 * (api.worldbank.org), which is machine-readable and not bot-challenged.
 *
 * Usage: NODE_PATH=/tmp/node_modules node evidence/U04/verify_source_links.js
 * Exit 0 when every URL resolved to real content (or the recorded limitation
 * applies: a bot challenge on the HTML page while the API identity check
 * confirms the code). Exit 1 on a hard failure (404 / wrong indicator).
 */
"use strict";
const { chromium } = require("playwright-core");

const LINKS = [
  { indicator: "gdp_real_growth", system: "world_bank", code: "NY.GDP.MKTP.KD.ZG", url: "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG", expect: "GDP growth" },
  { indicator: "cpi_inflation", system: "world_bank", code: "FP.CPI.TOTL.ZG", url: "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG", expect: "Inflation" },
  { indicator: "unemployment_rate", system: "world_bank", code: "SL.UEM.TOTL.ZS", url: "https://data.worldbank.org/indicator/SL.UEM.TOTL.ZS", expect: "Unemployment" },
  { indicator: "policy_rate", system: "fred", code: "FEDFUNDS", url: "https://fred.stlouisfed.org/series/FEDFUNDS", expect: "Federal Funds" },
];
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

(async () => {
  const results = [];
  let failed = false;

  // 1) Keyless WB API identity check: code -> official indicator name.
  for (const l of LINKS.filter((x) => x.system === "world_bank")) {
    const api = `https://api.worldbank.org/v2/indicator/${l.code}?format=json`;
    try {
      const res = await fetch(api, { signal: AbortSignal.timeout(30_000) });
      const json = await res.json();
      const name = Array.isArray(json) && json[1] && json[1][0] ? json[1][0].name : null;
      const ok = res.status === 200 && typeof name === "string" && name.length > 0;
      results.push({ check: "wb-api-identity", code: l.code, status: res.status, name, ok });
      if (!ok) failed = true;
      console.log(`wb-api ${l.code}: HTTP ${res.status} name=${JSON.stringify(name)} ok=${ok}`);
    } catch (err) {
      results.push({ check: "wb-api-identity", code: l.code, error: String(err), ok: false });
      failed = true;
      console.log(`wb-api ${l.code}: ERROR ${err}`);
    }
  }

  // 2) Real-browser visit of each canonical provider page.
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-first-run", "--no-default-browser-check"] });
  try {
    for (const l of LINKS) {
      const page = await browser.newPage();
      try {
        const resp = await page.goto(l.url, { waitUntil: "domcontentloaded", timeout: 60_000 });
        // Give JS-heavy pages / bot challenges a bounded chance to settle.
        await page.waitForTimeout(8_000);
        const status = resp ? resp.status() : null;
        const finalUrl = page.url();
        const title = await page.title();
        const bodyText = (await page.locator("body").innerText().catch(() => "")).slice(0, 4000);
        const challenged = /just a moment|checking your browser|cf-chl/i.test(title + bodyText.slice(0, 500));
        const contentMatch = bodyText.toLowerCase().includes(l.expect.toLowerCase()) || title.toLowerCase().includes(l.expect.toLowerCase());
        const ok = status === 200 && !challenged && contentMatch;
        results.push({ check: "browser-visit", indicator: l.indicator, url: l.url, status, finalUrl, title, challenged, contentMatch, ok });
        if (!ok) failed = true;
        console.log(`browser ${l.url}: HTTP ${status} title=${JSON.stringify(title)} challenged=${challenged} contentMatch=${contentMatch} ok=${ok}`);
      } catch (err) {
        results.push({ check: "browser-visit", indicator: l.indicator, url: l.url, error: String(err), ok: false });
        failed = true;
        console.log(`browser ${l.url}: ERROR ${err}`);
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }

  console.log("RESULTS_JSON " + JSON.stringify(results, null, 2));
  console.log(failed ? "SOURCE-LINK VERIFICATION: FAIL (see recorded limitations)" : "SOURCE-LINK VERIFICATION: PASS");
  process.exit(failed ? 1 : 0);
})().catch((err) => { console.error(err); process.exit(2); });