// Read-only UI01 regression against the local USA/BRA staging panel.
// Requires playwright-core and a local Chrome installation. No captures.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const port = Number(process.argv[2] || 8160);
assert(Number.isInteger(port) && port > 0 && port < 65536);

async function check(browser) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", route => {
    const { hostname, protocol } = new URL(route.request().url());
    return hostname === "127.0.0.1" || protocol === "data:" ? route.continue() : route.abort();
  });
  await page.goto("http://127.0.0.1:" + port + "/classic/");
  const main = ".st-key-mp-main-";
  const overview = page.locator(".st-key-mp-overview");
  const ready = async id => {
    // During a Streamlit rerun the preceding plot can briefly remain
    // under the incoming container. Wait for the selected trace itself.
    const ink = {gdp_real_growth:"#6EE6C2",cpi_inflation:"#FFAE87",policy_rate:"#91C8FF"}[id];
    await page.waitForFunction(({selector, ink}) => {
      const plots = document.querySelectorAll(selector + " .js-plotly-plot");
      const chart = plots[0];
      return plots.length === 1 && chart?.layout?.plot_bgcolor === "#142C3D" &&
        chart?.data?.[0]?.line?.color === ink &&
        document.querySelectorAll(".st-key-mp-overview .mp-headline").length === 1 &&
        document.querySelectorAll(".st-key-mp-overview .js-plotly-plot").length >= 3;
    }, {selector:main + id, ink});
    console.log('Focus', id);
  };
  await ready("gdp_real_growth");
  await page.getByText("Developer diagnostics", { exact: true }).waitFor({ state: "attached" });
  assert.equal(await page.getByRole("tab").count(), 6);
  for (const [width, height] of [[1440, 900], [390, 844]]) {
    await page.setViewportSize({ width, height });
    await page.waitForFunction(() => {
      const plot = document.querySelector(".st-key-mp-overview .js-plotly-plot");
      return plot && Math.abs(plot.getBoundingClientRect().width - plot.querySelector("svg.main-svg")?.getBoundingClientRect().width) < 3;
    });
    const m = await overview.evaluate(root => {
      const box = selector => root.querySelector(selector).getBoundingClientRect();
      const chart = box(".js-plotly-plot");
      const panel = box('[class*="st-key-mp-main-"]');
      const peer = box('[class*="st-key-mp-side-"]');
      return { top: Math.round(chart.top), bottom: Math.round(chart.bottom),
        overflow: document.querySelector('[data-testid="stMain"]').scrollWidth > innerWidth,
        beside: peer.left >= panel.right, stacked: peer.top >= panel.bottom,
        hints: [...root.querySelectorAll("img.mp-trajectory")].filter(i => i.complete && i.naturalWidth).length };
    });
    console.log(width, m);
    assert(!m.overflow && m.top > 0 && m.bottom <= height);
    assert(width > 800 ? m.beside : m.stacked);
    assert.equal(m.hints, 3);
  }
  await page.getByRole("button", { name: /Text summary/ }).click();
  await page.getByText(/Plain-text summary/).filter({visible:true}).first().waitFor();
  await page.keyboard.press("Escape");
  await overview.getByRole("button", { name: /Consumer price inflation/ }).click();
  await ready("cpi_inflation");
  const chart = page.locator(main + "cpi_inflation .js-plotly-plot").first();
  const before = await chart.evaluate(p => ({ xs:p.data[0].x, ys:p.data[0].y, span:p.layout.xaxis.range }));
  await overview.getByRole("radio", { name: "5Y" }).click();
  await page.waitForFunction(first => {
    const plot = document.querySelector(".st-key-mp-main-cpi_inflation .js-plotly-plot");
    return plot && plot.layout.xaxis.range[0] !== first;
  }, before.span[0]);
  const after = await chart.evaluate(p => ({ xs:p.data[0].x, ys:p.data[0].y, span:p.layout.xaxis.range }));
  assert.equal(after.span[1],before.span[1]);
  assert.equal(Number(after.span[1].slice(0,4)) - Number(after.span[0].slice(0,4)),5);
  assert.deepEqual(after.xs,before.xs);
  assert.deepEqual(after.ys,before.ys);
  await overview.getByRole("button", { name:/Short-term policy rate/ }).click();
  await ready("policy_rate");
  // A Streamlit rerun may close the list while other tabs finish rendering.
  const economy = page.locator(".st-key-overview-economy [role=combobox]");
  const brazil = page.locator('[role="option"]').filter({hasText: "BRA"}).first();
  for (let tries = 0; tries < 4 && !await brazil.isVisible(); tries++) {
    await economy.click();
    await brazil.waitFor({state:"visible",timeout:2500}).catch(() => {});
  }
  await brazil.click({timeout:5000});
  await ready("gdp_real_growth");
  await overview.getByText(/is unavailable for BRA/).waitFor();
  await page.waitForFunction(() => document.querySelectorAll(".st-key-mp-overview img.mp-trajectory").length === 2);
  assert.equal(await overview.locator("img.mp-trajectory").count(),2);
  assert.equal(await page.locator('[data-testid="stException"]').count(),0);
  assert.deepEqual(errors,[]);
  console.log("PASS: first screen, text, focus, range, source data and country fallback");
}
(async()=>{
  const browser=await chromium.launch({channel:"chrome",headless:true});
  try { await check(browser); } finally { await browser.close(); }
})().catch(e=>{ console.error(e); process.exitCode=1; });
