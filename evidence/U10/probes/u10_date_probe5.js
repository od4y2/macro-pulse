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

  // Dump layout: input bbox, sidebar bbox, headings, captions
  const layout = await page.evaluate(() => {
    const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) }; };
    const inp = document.querySelector(".st-key-replay-cutoff input");
    const sidebar = document.querySelector('[data-testid="stSidebar"]');
    const heads = [...document.querySelectorAll('[data-testid="stSubheader"], h1,h2,h3')].map((h) => ({ text: (h.textContent||"").trim().slice(0,40), testid: h.getAttribute("data-testid"), bbox: r(h) }));
    const main = document.querySelector('[data-testid="stMain"]');
    return { input: r(inp), sidebar: r(sidebar), main: r(main), heads };
  });
  console.log("LAYOUT", JSON.stringify(layout, null, 2));

  const input = page.locator(".st-key-replay-cutoff input").first();
  await input.scrollIntoViewIfNeeded();
  await input.fill("2026-03-15");
  // Try clicking the "Historical replay" heading via role
  const heading = page.getByRole("heading", { name: /Historical replay/ }).first();
  const hcount = await heading.count();
  console.log("HEADING_COUNT", hcount);
  if (hcount > 0) {
    await heading.scrollIntoViewIfNeeded();
    await heading.click();
    await sleep(3000);
    console.log("K_fill_headingclick value=", await val(page), "title=", await title(page));
  }
  await browser.close();
})().catch((e) => { console.error("PROBE_ERR", e.stack || e); process.exit(1); });
