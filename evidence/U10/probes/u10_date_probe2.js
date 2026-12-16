const { chromium } = require("playwright-core");
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const DASH = "http://127.0.0.1:8130";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function title(page) {
  return page.evaluate(() => {
    const el = document.querySelector(".st-key-provenance-replay-chart .js-plotly-plot");
    return el && el.layout && el.layout.title ? el.layout.title.text : "(no chart)";
  });
}
async function val(page) {
  return page.evaluate(() => {
    const i = document.querySelector(".st-key-replay-cutoff input");
    return i ? i.value : "(none)";
  });
}
(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-first-run"] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(DASH, { waitUntil: "domcontentloaded", timeout: 60000 });
  await page.waitForSelector('[data-testid="stAppViewContainer"]', { timeout: 60000 });
  await sleep(4000);
  await page.getByRole("tab", { name: "Provenance view" }).click();
  await sleep(3000);
  await page.locator('.st-key-replay-mode [data-testid="stRadioOption"]').nth(1).click();
  await sleep(2500);
  const input = page.locator(".st-key-replay-cutoff input").first();

  // Strategy F: fill + programmatic blur
  await input.fill("2026-03-15");
  await input.evaluate((el) => el.blur());
  await sleep(2500);
  console.log("F_fill_blur value=", await val(page), "title=", await title(page));

  // Strategy G: fill + Tab
  await input.fill("2026-02-10");
  await input.press("Tab");
  await sleep(2500);
  console.log("G_fill_tab value=", await val(page), "title=", await title(page));

  // Strategy H: fill + blur, then back to a different date (re-commit)
  await input.fill("2026-03-15");
  await input.evaluate((el) => el.blur());
  await sleep(2500);
  console.log("H_recommit value=", await val(page), "title=", await title(page));

  await browser.close();
})().catch((e) => { console.error("PROBE_ERR", e.stack || e); process.exit(1); });
