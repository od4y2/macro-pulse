const { chromium } = require("playwright-core");
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const DASH = "http://127.0.0.1:8130";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function chartTitle(page) {
  return page.evaluate(() => {
    const el = document.querySelector(".st-key-provenance-replay-chart .js-plotly-plot");
    return el && el.layout && el.layout.title ? el.layout.title.text : "(no chart)";
  });
}
async function inputState(page) {
  return page.evaluate(() => {
    const w = document.querySelector(".st-key-replay-cutoff");
    if (!w) return { present: false };
    const input = w.querySelector("input");
    return {
      present: true,
      type: input ? input.getAttribute("type") : null,
      value: input ? input.value : null,
      ariaLabel: input ? input.getAttribute("aria-label") : null,
      testid: w.getAttribute("data-testid"),
      html: w.innerHTML.slice(0, 400),
    };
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
  // set historical mode
  await page.locator('.st-key-replay-mode [data-testid="stRadioOption"]').nth(1).click();
  await sleep(2500);
  console.log("INITIAL", JSON.stringify(await inputState(page)));
  console.log("INITIAL_TITLE", await chartTitle(page));

  const input = page.locator(".st-key-replay-cutoff input").first();

  // Strategy A: fill + Enter (current)
  await input.fill("2026-03-15");
  await input.press("Enter");
  await sleep(2500);
  console.log("A_fill_enter value=", (await inputState(page)).value, "title=", await chartTitle(page));

  // Strategy B: fill + blur (click body)
  await input.fill("2026-04-01");
  await page.locator('[data-testid="stAppViewContainer"]').click({ position: { x: 5, y: 5 } });
  await sleep(2500);
  console.log("B_fill_blur value=", (await inputState(page)).value, "title=", await chartTitle(page));

  // Strategy C: focus, select all, type, Enter
  await input.click();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.type("2026-05-20", { delay: 30 });
  await page.keyboard.press("Enter");
  await sleep(2500);
  console.log("C_type_enter value=", (await inputState(page)).value, "title=", await chartTitle(page));

  // Strategy D: fill + Tab
  await input.fill("2026-06-10");
  await input.press("Tab");
  await sleep(2500);
  console.log("D_fill_tab value=", (await inputState(page)).value, "title=", await chartTitle(page));

  // Strategy E: native setter + input/change events
  await page.evaluate(() => {
    const w = document.querySelector(".st-key-replay-cutoff");
    const inp = w.querySelector("input");
    const proto = Object.getPrototypeOf(inp);
    const setter = Object.getOwnPropertyDescriptor(proto, "value").set;
    setter.call(inp, "2026-07-04");
    inp.dispatchEvent(new Event("input", { bubbles: true }));
    inp.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await sleep(2500);
  console.log("E_native_events value=", (await inputState(page)).value, "title=", await chartTitle(page));

  await browser.close();
})().catch((e) => { console.error("PROBE_ERR", e.stack || e); process.exit(1); });
