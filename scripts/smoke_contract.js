"use strict";

// Independent expectation. A removed runner must leave a visible hole.
const CORE = Object.freeze([
  "cold-1", "cold-2", "cold-3", "warm-switch", "asset-block", "u03-coverage",
  "u04-overview", "u041-display-modes", "u05-comparison", "u06-indexed",
  "u07-research-lab", "u08-regression", "u09-revision", "u10-replay",
  "u11-briefing", "u12-integration", "u14-gdpc1", "u15-gdp-rates",
  "u16-dashboard-ux", "u163-overview-layout", "u164-chart-comparison",
  "u165-research-cases", "u166-country-profiles", "u167-releases-timeline",
]);
function sessionPassed(r) {
  if (!["steps", "observations", "consoleErrors", "pageErrors", "failedRequests"]
      .every(k => Array.isArray(r[k])) || !r.steps.length || r.pageErrors.length ||
      !r.observations.some(o => o.textSummaryPreamble > 0) ||
      r.observations.some(o => o.stExceptionWidgets > 0)) return false;
  if (r.session !== "asset-block")
    return r.mode !== "asset-block" && !r.consoleErrors.length && !r.failedRequests.length;

  // The negative control has to have actually blocked Plotly. Unrelated
  // errors and generic failures without a matching blocked asset still fail.
  if (r.mode !== "asset-block" || !r.failedRequests.length || !r.consoleErrors.length) return false;
  const assets = r.failedRequests.map(line =>
    /^GET (https?:\/\/[^\s]+\/PlotlyChart\.[\w-]+\.js) :: net::ERR_FAILED$/.exec(line)?.[1]);
  return assets.every(Boolean) &&
    r.consoleErrors.filter(e => e === "Failed to load resource: net::ERR_FAILED").length === assets.length &&
    r.consoleErrors.flatMap(e => e.split("\n")).every(e => e === "Failed to load resource: net::ERR_FAILED" ||
      assets.some(url => e === "TypeError: Failed to fetch dynamically imported module: " + url));
}

function complete(results, only, sentinel) {
  const eligible = sentinel ? [...CORE, "db-sentinel", "db-sentinel-mobile"] : CORE;
  const expected = only.length ? only : eligible;
  const names = new Set(results.map(r => r.session));
  return expected.length > 0 && expected.length === new Set(expected).size &&
    results.length === expected.length && names.size === results.length &&
    expected.every(n => eligible.includes(n) && names.has(n)) && results.every(sessionPassed);
}

function requirePins(p) {
  if (!(typeof p?.alias === "string" && p.alias.trim() &&
        Number.isSafeInteger(p.normalizedObservations) && p.normalizedObservations > 0 &&
        typeof p.alembicHead === "string" && p.alembicHead.trim()))
    throw new Error("missing or invalid diagnostic pins");
}

function validateDiagnostic(raw, pins) {
  requirePins(pins);
  const fail = () => { throw new Error("invalid or unpinned service diagnostic"); };
  // Streamlit's expanded tree separates entries with line breaks, omitting
  // commas. Restore separators only between complete adjacent members.
  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    try {
      body = JSON.parse(raw.replace(/(["}\d])\s*\n\s*(?="\w+"\s*:)/g, "$1,"));
    } catch { fail(); }
  }
  const s = body?.sentinel;
  if (!s || body.source !== "query-service" || typeof body.revision !== "string" ||
      !/^[\w.-]+:\d+$/.test(body.revision) ||
      Object.keys(body).some(k => !["source","revision","sentinel"].includes(k)) ||
      Object.keys(s).some(k => !["alias","normalized_observations","alembic_head","host_tail",
        "branch","dbname","preserved_md5"].includes(k)) ||
      s.alias !== pins.alias || s.normalized_observations !== pins.normalizedObservations ||
      s.alembic_head !== pins.alembicHead ||
      typeof s.host_tail !== "string" || !/^[a-zA-Z0-9.:-]{1,12}$/.test(s.host_tail) ||
      (s.host_tail.includes(".") && s.host_tail.length < 12 && s.host_tail !== "127.0.0.1") ||
      Object.values(s).some(v => typeof v !== "string" && typeof v !== "number") ||
      /:\/\/|@|password|user(name)?["']?\s*[:=]/i.test(JSON.stringify(body))) fail();
  return { alias: s.alias, normalizedObservations: s.normalized_observations,
    alembicHead: s.alembic_head, hostTailLength: s.host_tail.length, sanitized: true };
}

// Browser predicate. A checked radio alone can be ahead of the server rerun.
function replayReady(label) {
  const options = document.querySelectorAll('.st-key-replay-mode [data-testid="stRadioOption"]');
  const option = [...options].find(el => el.querySelector('input[type="radio"]:checked'));
  const input = document.querySelector(".st-key-replay-cutoff input");
  const title = document.querySelector(".st-key-provenance-replay-chart .js-plotly-plot")?.layout?.title?.text?.replace(/<br>/g, " ").replace(/<[/]?b>/g, "");
  if (!option || option.textContent.trim() !== label || !title ||
      document.querySelector('[data-testid="stException"]')) return false;
  return label === "Latest available"
    ? !input && title.endsWith("cutoff latest")
    : !!input?.value && title.endsWith("cutoff " + input.value);
}

module.exports = { CORE, complete, sessionPassed, validateDiagnostic, requirePins, replayReady };
