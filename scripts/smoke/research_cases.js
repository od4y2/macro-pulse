"use strict";

async function runU165Session(browser, name, {
  DESKTOP, MOBILE, STEP_TIMEOUT, DASH_URL, OVERVIEW_TAB, BRIEFING_TAB,
  attachRecorder, log, waitApp, clickTab, visibleCaptions, briefingUntouched, classify,
}) {
  const context = await browser.newContext({ viewport: DESKTOP });
  const record = attachRecorder(context, name);
  const page = await context.newPage();
  const steps = [];
  const shots = [];
  const observations = [];
  const t0 = Date.now();
  const obsRequests = [];
  const paidRequests = [];
  page.on("request", (r) => {
    const url = r.url();
    if (url.includes("/observations")) obsRequests.push({ method: r.method(), url });
    if (r.method() === "POST" && (url.includes("/briefing") || url.includes("/generate")))
      paidRequests.push({ method: r.method(), url });
  });

  log(`session ${name} (u165-research-cases): navigating to ${DASH_URL}`);
  await page.goto(DASH_URL, { waitUntil: "domcontentloaded", timeout: STEP_TIMEOUT });
  await waitApp(page);
  steps.push("initial-load");
  await clickTab(page, OVERVIEW_TAB, `${name}-overview`, shots, observations, { checkSummary: true });

  const CASES = [
    { id: "phillips_curve", result: "chart", param: "lag" },
    { id: "us_china_gdp", result: "chart", param: "base" },
    { id: "rates_inflation", result: "chart", param: "lag" },
    { id: "policymakers_knew", result: "three-point", param: "cutoff" },
  ];

  // --- (1) four accessible cards present on Overview.
  for (const c of CASES) {
    await page.locator(`.st-key-research-case-open-${c.id} button`).first().waitFor({ timeout: STEP_TIMEOUT });
  }
  observations.push({ u165Cards: CASES.map((c) => c.id) });
  steps.push("four-research-case-cards-present");

  // --- (2) open each case, change one parameter, return; no stale leakage.
  let prev = null;
  for (const c of CASES) {
    await page.locator(`.st-key-research-case-open-${c.id} button`).first().click();
    await page.waitForTimeout(2500);
    const resultLoc = page.locator(`.st-key-research-case-${c.id}-${c.result}`).first();
    await resultLoc.waitFor({ timeout: STEP_TIMEOUT });
    let exc = await page.locator('[data-testid="stException"]').count();
    if (exc > 0) throw new Error(`u165: stException opening ${c.id}`);
    const caps = await visibleCaptions(page);
    const sampleCap = caps.find((t) => t.includes("Sample:") && t.includes("n="));
    if (!sampleCap) throw new Error(`u165: sample caption missing for ${c.id}`);
    if (prev) {
      const stale = await page.locator(`.st-key-research-case-${prev.id}-${prev.result}`).count();
      if (stale > 0) throw new Error(`u165: stale ${prev.id} result leaked into ${c.id}`);
    }
    observations.push({ u165Case: c.id, sampleCaption: sampleCap, stExceptionWidgets: exc });
    steps.push(`open-${c.id}-result-sample-no-leakage`);

    if (c.param === "lag") {
      const input = page.locator(`.st-key-research-case-${c.id}-lag input`).first();
      await input.waitFor({ timeout: STEP_TIMEOUT });
      const next = Number(await input.inputValue()) + 1;
      await input.fill(String(next));
      await input.press("Enter");
      await page.waitForTimeout(2000);
      exc = await page.locator('[data-testid="stException"]').count();
      if (exc > 0) throw new Error(`u165: stException after ${c.id} lag ${next}`);
      const caps2 = await visibleCaptions(page);
      if (!caps2.some((t) => t.includes(`lag ${next}`)))
        throw new Error(`u165: ${c.id} sample caption did not reflect lag ${next}`);
      await resultLoc.waitFor({ timeout: STEP_TIMEOUT });
      observations.push({ u165ParamChange: c.id, param: "lag", value: next });
      steps.push(`change-${c.id}-lag-${next}-result-updates`);
    } else if (c.param === "base") {
      const box = page.locator(`.st-key-research-case-${c.id}-base`).first();
      const options = page.locator('[role="option"]');
      let opened = false;
      for (let attempt = 0; attempt < 6 && !opened; attempt++) {
        await box.click({ timeout: 10_000 });
        opened = await options.first().waitFor({ state: "visible", timeout: 4_000 }).then(() => true, () => false);
      }
      if (!opened) throw new Error(`u165: ${c.id} base dropdown did not open`);
      const n = await options.count();
      const pick = n > 1 ? 1 : 0;
      const chosen = (await options.nth(pick).innerText()).trim();
      await options.nth(pick).click();
      await page.waitForTimeout(2500);
      exc = await page.locator('[data-testid="stException"]').count();
      if (exc > 0) throw new Error(`u165: stException after ${c.id} base change`);
      await resultLoc.waitFor({ timeout: STEP_TIMEOUT });
      const caps2 = await visibleCaptions(page);
      if (!caps2.some((t) => t.includes(chosen)))
        throw new Error(`u165: ${c.id} base caption did not reflect ${chosen}`);
      observations.push({ u165ParamChange: c.id, param: "base", value: chosen, options: n });
      steps.push(`change-${c.id}-base-result-updates`);
    } else {
      const input = page.locator(`.st-key-research-case-${c.id}-cutoff input`).first();
      await input.waitFor({ timeout: STEP_TIMEOUT });
      await input.scrollIntoViewIfNeeded();
      await input.fill("2023-06-30");
      // Streamlit's native date_input commits ONLY on a genuine user-activation
      // blur (a real mouse click); Enter does NOT fire the trusted change event
      // (the proven setReplayCutoff idiom). Click the neutral case-title heading
      // to blur + commit, then wait event-driven for the cutoff caption to land.
      const heading = page.getByRole("heading", { name: /What policymakers knew/i }).first();
      await heading.scrollIntoViewIfNeeded();
      await heading.click();
      await page.waitForFunction((d) => {
        return Array.from(document.querySelectorAll('[data-testid="stCaptionContainer"]'))
          .some((el) => (el.textContent || "").includes(d));
      }, "2023-06-30", { timeout: STEP_TIMEOUT });
      exc = await page.locator('[data-testid="stException"]').count();
      if (exc > 0) throw new Error(`u165: stException after ${c.id} cutoff change`);
      await resultLoc.waitFor({ timeout: STEP_TIMEOUT });
      observations.push({ u165ParamChange: c.id, param: "cutoff", value: "2023-06-30" });
      steps.push(`change-${c.id}-cutoff-result-updates`);
    }

    await page.locator(`.st-key-research-case-${c.id}-close button`).first().click();
    await page.waitForTimeout(1500);
    prev = c;
  }
  steps.push("return-after-each-case-no-stale-sample");

  // --- (3) mobile 390x844: open one case, result renders, no overflow.
  await page.setViewportSize(MOBILE);
  await page.waitForTimeout(1200);
  await page.locator(".st-key-research-case-open-phillips_curve button").first().click();
  await page.waitForTimeout(2500);
  await page.locator(".st-key-research-case-phillips_curve-chart").first().waitFor({ timeout: STEP_TIMEOUT });
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  if (overflow.scrollWidth > overflow.innerWidth)
    throw new Error(`u165 mobile horizontal overflow: ${JSON.stringify(overflow)}`);
  const mobExc = await page.locator('[data-testid="stException"]').count();
  if (mobExc > 0) throw new Error("u165: stException on mobile case");
  observations.push({ u165Mobile: { viewport: MOBILE, ...overflow, stExceptionWidgets: mobExc } });
  await page.locator(".st-key-research-case-phillips_curve-close button").first().click();
  await page.waitForTimeout(1000);
  await page.setViewportSize(DESKTOP);
  await page.waitForTimeout(800);
  steps.push("mobile-390-case-result-no-overflow");

  // --- (4) briefing inspect-only; request neutrality for the whole session.
  await clickTab(page, BRIEFING_TAB, `${name}-briefing`, shots, observations);
  await briefingUntouched(page, name, steps);
  const dupCounts = {};
  for (const r of obsRequests) {
    const k = `${r.method} ${r.url}`;
    dupCounts[k] = (dupCounts[k] || 0) + 1;
  }
  const duplicates = Object.entries(dupCounts).filter(([, n]) => n > 1);
  if (duplicates.length)
    throw new Error(`u165: duplicate /observations requests: ${JSON.stringify(duplicates)}`);
  if (paidRequests.length)
    throw new Error(`u165: ${paidRequests.length} paid generation request(s) without a click`);
  observations.push({
    u165Requests: { observations: obsRequests.length, duplicateObservations: duplicates.length, paid: paidRequests.length },
  });
  steps.push("briefing-inspected-only-zero-paid-no-duplicate-observations");

  const elapsedMs = Date.now() - t0;
  await context.close();
  return {
    session: name,
    mode: "u165-research-cases",
    steps,
    shots,
    observations,
    elapsedMs,
    consoleErrors: record.consoleErrors,
    pageErrors: record.pageErrors,
    failedRequests: record.failedRequests,
    classification: classify(record),
  };
}

module.exports = { runU165Session };
