# R10.1 corrective validation · 2026-12-18

Parent R09 `d6442a8469857ad7512720be4a4b0ceb2b410ac8`. The earlier R10 HOLD stands pending independent revalidation. No release, tag or remote checkpoint.

## Changes

- The Provenance sentinel session verifies no JSON or connection details before the explicit Load service diagnostic click. It waits for a visible result or an unavailable message, reads nested service data or viewer markup, and retains alias, count, head and sanitization checks. No timeout increase. No changes to U10.
- Research imports the aggregation submodule directly. Package exports and module identity are preserved. The AST regression checks absolute and relative imports back into the facade and public object identity.
- R10 Main AST/Tarjan scan reused on BASE, R09 and the candidate. SCC counts 1 → 2 → 1. The analysis/research SCC is gone. The pre-existing views/labels/regression SCC remains.

## Checks

- node --check scripts/smoke_browser.js passed. Changed Python files passed Ruff check and format. Repository-wide Ruff still reports 18 findings and 54 files requiring formatting.
- Import boundaries 9 passed. CLI health ok in database mode. Isolated clone of 13 tables / 56,831 rows, generation 49809. R10 env1 pins reused, 16,065 normalized observations and head c3d4e5f6a7b8.
- Focused db-sentinel 4 steps passed. One full browser run with ONLY unset, SENTINEL=1, NO_CAPTURE=1. Exit 0, 1226.82 s, 25 sessions, 239 steps. Only the intentional asset-block scenario recorded console or request errors. No briefing generation.
- Full pytest run after browser completion with --durations=20 and guarded disposable databases. 3371 passed, 2 warnings in 210.01s (0:03:30)

## Browser sessions

|Session|Steps|ms|Console errors|Page errors|Failed requests|
|---|---:|---:|---:|---:|---:|
|cold-1|8|19757|0|0|0|
|cold-2|7|16833|0|0|0|
|cold-3|7|16619|0|0|0|
|warm-switch|8|22974|0|0|0|
|asset-block|6|14231|27|0|1|
|u03-coverage|6|26843|0|0|0|
|u04-overview|13|39603|0|0|0|
|u041-display-modes|17|70609|0|0|0|
|u05-comparison|11|100976|0|0|0|
|u06-indexed|10|67711|0|0|0|
|u07-research-lab|10|67090|0|0|0|
|u08-regression|9|49707|0|0|0|
|u09-revision|8|59183|0|0|0|
|u10-replay|9|60097|0|0|0|
|u11-briefing|9|33865|0|0|0|
|u12-integration|11|58610|0|0|0|
|u14-gdpc1|7|72673|0|0|0|
|u15-gdp-rates|10|77548|0|0|0|
|u16-dashboard-ux|12|85335|0|0|0|
|u163-overview-layout|10|32763|0|0|0|
|u164-chart-comparison|10|39532|0|0|0|
|u165-research-cases|14|36322|0|0|0|
|u166-country-profiles|12|59008|0|0|0|
|u167-releases-timeline|11|69323|0|0|0|
|db-sentinel|4|4660|0|0|0|

## SHA-256 of tested files

```
5febe9b7dcfb91a85ddf5588671f87301d3c2e921aab838fad59b83b54a626f1 scripts/smoke_browser.js
e84467b53547522b98d923aa050943bff592bfca5526b16a2ebe3ecce5a3709c src/macropulse/analysis/research.py
5175c01e29185eaf7278b34b873d85cad682bc10fc64509e45b845618b19b9ab tests/test_import_boundaries.py
```

Cleanup passed 9 checks. Both temporary services stopped and the R10.1 clone was dropped.

R10 G15–G21, matched timing trials, independent SQL recount and independent release review remain outstanding. No changes to production data, migrations or historical R10 reports.
