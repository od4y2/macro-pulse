"use strict";
const assert = require("node:assert/strict");
const { CORE, complete, validateDiagnostic, requirePins, replayReady } = require("../scripts/smoke_contract");
const pins = { alias: "fixture", normalizedObservations: 42, alembicHead: "abc" };
const sentinel = { alias: "fixture", normalized_observations: 42, alembic_head: "abc", host_tail: "127.0.0.1" };
const good = { source: "query-service", revision: "local.1:42", sentinel };
const validate = o => validateDiagnostic(JSON.stringify(o), pins);
assert.equal(validate(good).normalizedObservations, 42);
assert.deepEqual(validateDiagnostic(JSON.stringify(good, null, 2).replaceAll(",\n", "\n"), pins), validate(good));
for (const key of Object.keys(pins)) {
  for (const bad of [null, undefined, false, {}]) assert.throws(() => requirePins({...pins, [key]:bad}));
}
for (const patch of [
  {alias:"other"}, {normalized_observations: "42"}, {normalized_observations:41},
  {alembic_head:null}, {host_tail:""}, {host_tail:99}, {host_tail:"db.test"},
  {host_tail:"db.example.test"}, {username:"echo"}, {branch:"postgresql+psycopg://bad"},
]) assert.throws(() => validate({...good, sentinel:{...sentinel,...patch}}), /^Error: invalid or unpinned service diagnostic$/);
assert.throws(() => validate({...good, sentinel:{}, echo:sentinel}));
assert.throws(() => validate({...good, note:"unavailable"}));
assert.throws(() => validate(sentinel));
const normal = { mode:"normal", observations:[{textSummaryPreamble:1}], steps:["load"],
  consoleErrors:[], pageErrors:[], failedRequests:[] };
const asset = "http://localhost/static/js/PlotlyChart.abc.js";
const fault = { ...normal, mode:"asset-block", failedRequests:["GET " + asset + " :: net::ERR_FAILED"],
  consoleErrors:["Failed to load resource: net::ERR_FAILED", "TypeError: Failed to fetch dynamically imported module: " + asset] };
const results = CORE.map(session => ({...session === "asset-block" ? fault : normal, session}));
assert(complete(results, [], false));
const withLines = line => results.map(r => r.mode !== "asset-block" ? r :
  {...r,consoleErrors:[...r.consoleErrors, r.consoleErrors[1] + "\n" + line]});
assert(complete(withLines(fault.consoleErrors[1]), [], false));
assert(!complete(withLines("unrelated"), [], false));
assert(!complete([], [], false));
assert(!complete(results, [], true));
assert(!complete(results.slice(0,-1), [], false));
assert(!complete([...results.slice(0,-1),results[0]], [], false));
assert(!complete(results, ["unknown"], false));
for (const change of [{steps:[]},{failedRequests:["X"]},{pageErrors:["X"]},{consoleErrors:["X"]},{pageErrors:null}]) {
  assert(!complete([{...results[0],...change},...results.slice(1)], [], false));
}
assert(!complete(results.map(r => r.mode === "asset-block" ? {...r,consoleErrors:["bad"]} : r), [], false));
const latest = "Latest available", past = "Historical cutoff";
let label = latest, input = null, title = "Replay cutoff latest", failed = false;
global.document = {
  querySelectorAll: () => [{textContent:label, querySelector:()=>true}],
  querySelector: sel => sel.includes("input") ? input : sel.includes("Exception") ? failed : {layout:{title:{text:title}}},
};
assert(replayReady(latest));
label = past;
assert(!replayReady(past));
input = {value:"2026-03-15"};
assert(!replayReady(past));
title = "<b>Replay cutoff<br>2026-03-15</b>";
assert(replayReady(past));
failed = true;
assert(!replayReady(past));
failed = false;
label = latest;
assert(!replayReady(latest));
input = null;
assert(!replayReady(latest));
title = "Replay cutoff latest";
assert(replayReady(latest));
console.log("Session, diagnostic and replay controls passed");
