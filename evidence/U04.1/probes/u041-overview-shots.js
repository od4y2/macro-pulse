const { chromium } = require("playwright-core");
const path = require("path");
const OUT = path.join("evidence", "U04.1", "browser");
const MODES = [
  ["Observed Points", "observed-points"],
  ["Continuous Segments", "continuous-segments"],
  ["Connect All Observations", "connect-all"],
];
(async () => {
  const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://127.0.0.1:8130", { waitUntil: "domcontentloaded" });
  await page.getByRole("tab", { name: "Overview" }).waitFor({ timeout: 60000 });
  await page.waitForFunction(() => {
    const els = [...document.querySelectorAll(".js-plotly-plot")].filter((el) => el.getClientRects().length > 0);
    return els.length >= 4;
  }, { timeout: 60000 });
  await page.waitForTimeout(2500);
  for (const [label, slug] of MODES) {
    const box = page.getByLabel(/^Chart Display Mode$/, { exact: true }).first();
    await box.click();
    const opts = page.locator('[role="option"]');
    await opts.first().waitFor({ timeout: 10000 });
    await opts.filter({ hasText: label }).first().click();
    if (label === "Observed Points") {
      await page.waitForFunction(() => {
        const els = [...document.querySelectorAll(".js-plotly-plot")].filter((el) => el.getClientRects().length > 0);
        return els.length > 0 && els.every((el) => (el.data || []).length > 0 && el.data.every((t) => t.mode === "markers"));
      }, { timeout: 30000 });
    } else if (label === "Connect All Observations") {
      await page.waitForFunction(() => [...document.querySelectorAll('[data-testid="stCaptionContainer"]')].some(
        (el) => el.getClientRects().length > 0 && el.textContent.includes("Dashed lines connect available observations")), { timeout: 30000 });
    } else {
      await page.waitForFunction(() => {
        const els = [...document.querySelectorAll(".js-plotly-plot")].filter((el) => el.getClientRects().length > 0);
        return els.every((el) => (el.data || []).every((t) => !(t.mode === "lines" && t.hoverinfo === "skip")));
      }, { timeout: 30000 });
    }
    await page.waitForTimeout(1500);
    // bring the trend-chart block into the viewport for a chart-level capture
    await page.evaluate(() => {
      const el = [...document.querySelectorAll(".js-plotly-plot")].find((e) => e.getClientRects().length > 0);
      if (el) el.scrollIntoView({ block: "start" });
      window.scrollBy(0, -80);
    });
    await page.waitForTimeout(800);
    const file = path.join(OUT, `u041-overview-charts-${slug}.png`);
    await page.screenshot({ path: file, fullPage: false });
    console.log("captured", file);
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
