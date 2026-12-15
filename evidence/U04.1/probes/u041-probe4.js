const { chromium } = require("playwright-core");
(async () => {
  const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await page.goto("http://127.0.0.1:8130", { waitUntil: "domcontentloaded" });
  await page.waitForSelector('[data-testid="stAppViewContainer"]', { state: "visible", timeout: 60000 });
  await page.getByRole("tab", { name: "Country view" }).waitFor({ timeout: 60000 });
  await page.waitForTimeout(5000);
  await page.locator('[data-testid="stExpandSidebarButton"]').click();
  await page.waitForTimeout(1500);
  const info = await page.evaluate(() => {
    const hdr = document.querySelector('[data-testid="stSidebarHeader"]');
    const sb = document.querySelector('[data-testid="stSidebar"]');
    return {
      sidebarWidth: sb.getBoundingClientRect().width,
      headerButtons: hdr ? [...hdr.querySelectorAll('button')].map(b => ({ testid: b.getAttribute('data-testid'), aria: b.getAttribute('aria-label'), kind: b.getAttribute('kind'), visible: b.getClientRects().length > 0 })) : null,
      modeInputValue: (document.querySelector('input[aria-label="Chart Display Mode"]') || {}).value,
    };
  });
  console.log(JSON.stringify(info, null, 2));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
