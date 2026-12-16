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
async function setup(page) {
  await page.goto(DASH, { waitUntil: "domcontentloaded", timeout: 60000 });
  await page.waitForSelector('[data-testid="stAppViewContainer"]', { timeout: 60000 });
  await sleep(4000);
  await page.getByRole("tab", { name: "Provenance view" }).click();
  await sleep(3000);
  await page.locator('.st-key-replay-mode [data-testid="stRadioOption"]').nth(1).click();
  await sleep(2500);
}
(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-first-run"] });

  // Method I: fill + REAL click on the "Historical replay" subheader (neutral, main area)
  {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await setup(page);
    const input = page.locator(".st-key-replay-cutoff input").first();
    await input.fill("2026-03-15");
    const sub = page.locator('[data-testid="stSubheader"]').filter({ hasText: "Historical replay" }).first();
    await sub.click();
    await sleep(2500);
    console.log("I_fill_realclick value=", await val(page), "title=", await title(page));
    await page.close();
  }

  // Method E: native value setter + input + change events (React-compatible)
  {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await setup(page);
    await page.evaluate(() => {
      const inp = document.querySelector(".st-key-replay-cutoff input");
      const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(inp), "value").set;
      setter.call(inp, "2026-03-15");
      inp.dispatchEvent(new Event("input", { bubbles: true }));
      inp.dispatchEvent(new Event("change", { bubbles: true }));
    });
    await sleep(2500);
    console.log("E_native_events value=", await val(page), "title=", await title(page));
    await page.close();
  }

  // Method J: focus + Ctrl+A + type ISO + Enter (keyboard)
  {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await setup(page);
    const input = page.locator(".st-key-replay-cutoff input").first();
    await input.click();
    await page.keyboard.press("ControlOrMeta+a");
    await page.keyboard.type("2026-03-15", { delay: 40 });
    await page.keyboard.press("Enter");
    await sleep(2500);
    console.log("J_type_enter value=", await val(page), "title=", await title(page));
    await page.close();
  }

  await browser.close();
})().catch((e) => { console.error("PROBE_ERR", e.stack || e); process.exit(1); });
