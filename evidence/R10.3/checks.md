# R10.3 · Analysis package initialization · 2026-12-18

Parent R10.1 `b2420af9f9d4b0c7534d104b686c929851e8b403`. R10.2 HOLD remains recorded pending independent acceptance. No waiver or scanner edits.

## Dependency evidence

Reused R10.2 Main build and Tarjan functions without changing either resolution rule. Historical inputs from Git objects, candidate from the working tree under src/macropulse. Counts exclude stubs and dynamic lookups.

| Candidate | Modules | Direct edges | Parent-inclusive edges | Direct SCC | Parent-inclusive SCC |
|---|---:|---:|---:|---:|---:|
| U16.7 |95|227|392|1|7|
| R09 |113|347|557|2|8|
| R10.1 |113|346|557|1|8|
| R10.3 |113|343|553|1|7|

The parent-inclusive component containing analysis, aggregation and research disappeared. Neither graph adds any edges over R10.1. Equal component counts do not imply identical membership to U16.7. The existing features component includes registry since at least R09 because features/registry.py imports FeatureResult under TYPE_CHECKING. This edge is static only and unchanged here.

## Initialization and compatibility

The package now resolves 22 convenience exports and four child modules on demand. A separate .pyi declares static types. Dynamic imports still occur on attribute access. The cold tests inspect sys.modules before any such access, including after dir() and missing-name lookup. The installed wheel built offline with a local setuptools backend loaded in an isolated interpreter from a temporary installation. It contained the stub, loaded no child on package import, retained the exact R10.1 __all__ order and passed wildcard identity checks.

- 206 focused tests passed across analysis imports, import boundaries and research parity. Negative control against an isolated R10.1 source tree ran six applicable tests. Four cold-order cases and the static initializer guard failed as expected. Research-first passed. Stub check excluded from that control.
- Changed files passed Ruff check and formatting. Repository baseline persists at 18 findings and 54 files requiring formatting.
- CLI ok/database. Isolated clone 13 tables, 56,831 rows, generation 49809. R10 env1 pins reused. Full browser once with ONLY unset, SENTINEL=1, NO_CAPTURE=1. 25 sessions / 239 steps passed in 1212.01 s. No briefing generation.
- Full pytest run after browser completion with --durations=20 and guarded disposable databases. 3378 passed, 2 warnings in 210.63s (0:03:30)

## Browser sessions

|Session|Steps|ms|Console errors|Page errors|Failed requests|
|---|---:|---:|---:|---:|---:|
|cold-1|8|21005|0|0|0|
|cold-2|7|19371|0|0|0|
|cold-3|7|17518|0|0|0|
|warm-switch|8|22749|0|0|0|
|asset-block|6|14035|27|0|1|
|u03-coverage|6|26480|0|0|0|
|u04-overview|13|40119|0|0|0|
|u041-display-modes|17|68036|0|0|0|
|u05-comparison|11|101974|0|0|0|
|u06-indexed|10|68500|0|0|0|
|u07-research-lab|10|65845|0|0|0|
|u08-regression|9|45419|0|0|0|
|u09-revision|8|56365|0|0|0|
|u10-replay|9|54931|0|0|0|
|u11-briefing|9|34400|0|0|0|
|u12-integration|11|56240|0|0|0|
|u14-gdpc1|7|69137|0|0|0|
|u15-gdp-rates|10|72976|0|0|0|
|u16-dashboard-ux|12|81937|0|0|0|
|u163-overview-layout|10|32216|0|0|0|
|u164-chart-comparison|10|38411|0|0|0|
|u165-research-cases|14|35747|0|0|0|
|u166-country-profiles|12|57857|0|0|0|
|u167-releases-timeline|11|73270|0|0|0|
|db-sentinel|4|4679|0|0|0|

## SHA-256 of tested files

```
7cf0c7e576ce09c617f53e39f992e91c8c047e473965afef40c73133e718db7c src/macropulse/analysis/__init__.py
1f735b4d758b0f899dd0f3fa3601fe82e4b5a93f5675be7d99a86c32da01de46 src/macropulse/analysis/__init__.pyi
b2f6e3df8ed59fbf880fe4197c987222b0c5db7171457ec5de0aba1e10c0a1e2 tests/test_analysis_imports.py
```

Both owned services stopped and the R10.3 disposable clone removed. Independent review pending. No changes to production data, migrations or historical R10 reports.
