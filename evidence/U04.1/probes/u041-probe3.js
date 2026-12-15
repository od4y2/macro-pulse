const { chromium } = require("playwright-core");
(async () => {
  const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await page.goto("http://127.0.0.1:8130", { waitUntil: "domcontentloaded" });
  await page.waitForSelector('[data-testid="stAppViewContainer"]', { state: "visible", timeout: 60000 });
  await page.getByRole("tab", { name: "Country view" }).waitFor({ timeout: 60000 });
  await page.waitForTimeout(5000);
  const info = await page.evaluate(() => {
    const tids = [...new Set([...document.querySelectorAll('[data-testid]')].map(e => e.getAttribute('data-testid')))].filter(t => /sidebar|collapse|expand/i.test(t));
    const sb = document.querySelector('[data-testid="stSidebar"]');
    const btns = [...document.querySelectorAll('button')].map(b => ({ testid: b.getAttribute('data-testid'), aria: b.getAttribute('aria-label'), kind: b.getAttribute('kind'), visible: b.getClientRects().length > 0, text: (b.innerText||'').slice(0,30) })).filter(b => /sidebar|collapse|expand|menu/i.test((b.testid||'') + (b.aria||'') + (b.kind||'')));
    return {
      sidebarTestids: tids,
      sidebarVisible: sb ? sb.getClientRects().length > 0 : null,
      sidebarWidth: sb ? sb.getBoundingClientRect().width : null,
      sidebarButtons: btns,
      headerButtons: [...document.querySelectorAll('[data-testid="stHeader"] button, [data-testid="stToolbar"] button')].map(b => ({ testid: b.getAttribute('data-testid'), aria: b.getAttribute('aria-label'), visible: b.getClientRects().length > 0 })),
    };
  });
  console.log(JSON.stringify(info, null, 2));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
