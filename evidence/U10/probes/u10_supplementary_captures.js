const { chromium } = require("playwright-core");
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const DASH = "http://127.0.0.1:8130";
const EVID = "/Users/henryliu/Developer/macro-pulse/evidence/U10/browser";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-first-run"] });

  // Desktop: Overview "Latest releases" panel scrolled into view.
  {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(DASH, { waitUntil: "domcontentloaded", timeout: 60000 });
    await page.waitForSelector('[data-testid="stAppViewContainer"]', { timeout: 60000 });
    await sleep(4000);
    await page.getByRole("tab", { name: "Overview" }).click();
    await sleep(3000);
    const sub = page.getByRole("heading", { name: /Latest releases/ }).first();
    await sub.scrollIntoViewIfNeeded();
    await sleep(1500);
    await page.screenshot({ path: `${EVID}/u10-replay-overview-latest-releases-scrolled.png`, fullPage: false });
    console.log("captured overview latest-releases scrolled");
    await page.close();
  }

  // Mobile: Provenance replay panel (USA/cpi, historical cutoff 2026-03-15).
  {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    await page.goto(DASH, { waitUntil: "domcontentloaded", timeout: 60000 });
    await page.waitForSelector('[data-testid="stAppViewContainer"]', { timeout: 60000 });
    await sleep(4000);
    // expand sidebar if collapsed, set provenance country/indicator via the main selectboxes
    await page.getByRole("tab", { name: "Provenance view" }).click();
    await sleep(3000);
    const sub = page.getByRole("heading", { name: /Historical replay/ }).first();
    await sub.scrollIntoViewIfNeeded();
    await sleep(1000);
    await page.locator('.st-key-replay-mode [data-testid="stRadioOption"]').nth(1).click();
    await sleep(2000);
    const input = page.locator(".st-key-replay-cutoff input").first();
    await input.scrollIntoViewIfNeeded();
    await input.fill("2026-03-15");
    await sub.scrollIntoViewIfNeeded();
    await sub.click();
    await page.waitForFunction(() => {
      const el = document.querySelector(".st-key-provenance-replay-chart .js-plotly-plot");
      const t = el && el.layout && el.layout.title ? el.layout.title.text : "";
      return t.includes("2026-03-15");
    }, { timeout: 60000 });
    await sleep(1500);
    await sub.scrollIntoViewIfNeeded();
    await sleep(800);
    await page.screenshot({ path: `${EVID}/u10-replay-mobile-replay-panel.png`, fullPage: false });
    console.log("captured mobile replay panel");
    await page.close();
  }

  await browser.close();
})().catch((e) => { console.error("CAP_ERR", e.stack || e); process.exit(1); });
