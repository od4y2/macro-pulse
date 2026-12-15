const { chromium } = require("playwright-core");
(async () => {
  const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://127.0.0.1:8130", { waitUntil: "domcontentloaded" });
  await page.waitForSelector('[data-testid="stAppViewContainer"]', { state: "visible", timeout: 60000 });
  await page.getByRole("tab", { name: "Country view" }).waitFor({ timeout: 60000 });
  await page.waitForTimeout(4000);
  const info = await page.evaluate(() => {
    const out = {};
    out.selectboxTestids = [...document.querySelectorAll('[data-testid]')].map(e => e.getAttribute('data-testid')).filter(t => /select/i.test(t));
    const labels = [...document.querySelectorAll('label')].map(l => l.textContent.trim()).filter(t => /Chart Display Mode/.test(t));
    out.modeLabels = labels;
    // find the widget container that holds the Chart Display Mode label
    const lab = [...document.querySelectorAll('label')].find(l => /Chart Display Mode/.test(l.textContent));
    if (lab) {
      let el = lab, chain = [];
      for (let i = 0; i < 6 && el; i++) { chain.push({ tag: el.tagName, testid: el.getAttribute && el.getAttribute('data-testid'), cls: (el.className||'').toString().slice(0,80) }); el = el.parentElement; }
      out.chain = chain;
      const widget = lab.closest('[data-testid="stSelectbox"], [data-testid="stWidget"], .stSelectbox');
      out.widgetFound = !!widget;
      if (widget) {
        out.widgetTestid = widget.getAttribute('data-testid');
        out.baseweb = widget.querySelectorAll('[data-baseweb]').length;
        out.basewebVals = [...widget.querySelectorAll('[data-baseweb]')].map(e => e.getAttribute('data-baseweb'));
        out.combobox = widget.querySelectorAll('[role="combobox"]').length;
        out.widgetText = widget.innerText.slice(0, 200);
        const cb = widget.querySelector('[role="combobox"]');
        if (cb) out.comboboxText = cb.innerText || cb.textContent;
      }
    }
    return out;
  });
  console.log(JSON.stringify(info, null, 2));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
