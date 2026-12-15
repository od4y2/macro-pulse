const { chromium } = require("playwright-core");
(async () => {
  const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://127.0.0.1:8130", { waitUntil: "domcontentloaded" });
  await page.waitForSelector('[data-testid="stAppViewContainer"]', { state: "visible", timeout: 60000 });
  await page.getByRole("tab", { name: "Country view" }).waitFor({ timeout: 60000 });
  await page.waitForTimeout(4000);
  const info = await page.evaluate(() => {
    const w = document.querySelector('.st-key-chart-display-mode [data-testid="stSelectbox"]') || document.querySelector('[data-testid="stSelectbox"]');
    const cb = w.querySelector('[role="combobox"]');
    return {
      widgetHTML: w.innerHTML.slice(0, 1500),
      cbOuter: cb ? cb.outerHTML.slice(0, 600) : null,
      cbValue: cb ? cb.value : null,
      cbAria: cb ? { activedescendant: cb.getAttribute('aria-activedescendant'), expanded: cb.getAttribute('aria-expanded'), label: cb.getAttribute('aria-label') } : null,
      inputs: [...w.querySelectorAll('input')].map(i => ({ type: i.type, value: i.value, role: i.getAttribute('role') })),
    };
  });
  console.log(JSON.stringify(info, null, 2));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
