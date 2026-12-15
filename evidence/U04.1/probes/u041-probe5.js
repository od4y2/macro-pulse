const { chromium } = require("playwright-core");
(async () => {
  const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://127.0.0.1:8130", { waitUntil: "domcontentloaded" });
  await page.waitForSelector('[data-testid="stAppViewContainer"]', { state: "visible", timeout: 60000 });
  await page.getByRole("tab", { name: "Country view" }).waitFor({ timeout: 60000 });
  await page.waitForTimeout(4000);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(1500);
  await page.locator('[data-testid="stExpandSidebarButton"]').click();
  await page.waitForTimeout(1200);
  await page.locator('[data-testid="stSidebarHeader"] button').first().click();
  await page.waitForTimeout(1200);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForTimeout(1500);
  const info = await page.evaluate(() => {
    const sb = document.querySelector('[data-testid="stSidebar"]');
    const inp = document.querySelector('input[aria-label="Chart Display Mode"]');
    const exp = document.querySelector('[data-testid="stExpandSidebarButton"]');
    return {
      sidebarWidth: sb.getBoundingClientRect().width,
      inputRect: inp ? inp.getBoundingClientRect().toJSON() : null,
      expandVisible: exp ? exp.getClientRects().length > 0 : false,
      windowScrollY: window.scrollY,
    };
  });
  console.log(JSON.stringify(info, null, 2));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
