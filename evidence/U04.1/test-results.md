# U04.1 — test results (measured, verbatim)

All runs from `~/Developer/macro-pulse` with `~/venvs/mp-dev`, against the
running uvicorn :8000 + Streamlit :8130 services. Acceptance date
2026-12-16 (local); browser-log timestamps are UTC.

## 1. Focused tests — `pytest-focused.txt`

Command:

```bash
env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
  ~/venvs/mp-dev/bin/python -m pytest tests/test_display_modes.py -q -p no:cacheprovider
```

Result (verbatim): **`52 passed in 4.68s`**

Breakdown (52): 10 pure `bridge_pairs` (dense, survey waves, single gap,
consecutive missing, leading/trailing NULLs, single observation,
all-missing, empty, mixed, partition invariant) · 4 vocabulary (order /
labels, label roundtrip, unknown label raises, unknown mode raises) ·
3 default-mode identity/structure (to_plotly_json equality with the
pre-U04.1 builder, survey pinned rule, dense single line) · 7
observed_points (markers-only, full grid None preserved, hover
provenance, no duplicate isolated traces, marker count, colors/legend,
dense + all-missing) · 11 connect_all (analytical identical, isolated
identical, bridge count, two genuine endpoints, style, no hover/legend,
no extension, dense zero bridges, multi-country, monthly gaps, quarterly
gaps) · 3 BRA acceptance (5 markers / no segments; 5 markers / no
bridges; 5 markers + 4 dashed bridges) · 5 edges (single observation all
modes, all-missing all modes, empty traces, x_range every mode,
episode/layout identity) · 9 headless AppTest wiring (selector default,
observed-points switch, connect-all switch + note, persistence across
rerun/full-history, country change, indicator change, tab interaction,
tables CSV identity, zero extra API requests).

## 2. Full suite — `pytest-full.txt`

Command:

```bash
env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
  ~/venvs/mp-dev/bin/python -m pytest tests --ignore-glob='tests/* 2.py' -q -p no:cacheprovider
```

Result (verbatim): **`944 passed, 1 warning in 22.95s`**

Baseline arithmetic: 892 (U04) + 52 (new) = 944 — **no test-count
reduction**; no existing missing-data test weakened (the U04 pinned
join-rule tests still pass unchanged; the default figure is additionally
pinned by JSON equality).

The 1 warning is the known pre-existing third-party deprecation:

```
/Users/henryliu/venvs/mp-dev/lib/python3.13/site-packages/fastapi/testclient.py:1:
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated;
install `httpx2` instead.
```

## 3. Lint / format (scoped convention) — `ruff-run.txt`

Scoped to the unit's 5 changed Python files: `app/dashboard.py`,
`src/macropulse/views/assembly.py`, `src/macropulse/views/charts.py`,
`src/macropulse/views/theme.py`, `tests/test_display_modes.py`.

```bash
~/venvs/mp-dev/bin/ruff check <5 files>          # All checks passed!  exit=0
~/venvs/mp-dev/bin/ruff format --check <5 files> # 5 files already formatted  exit=0
```

Verbatim log: `All checks passed!` / `ruff check exit=0` /
`5 files already formatted` / `ruff format --check exit=0`.

Repo-wide pre-existing findings (scripts/validate_structure.py I001/F401,
tests/test_case_study.py RUF100 ×2, ~45 files format drift; no
[tool.ruff] config in pyproject) are out of scope per the established
scoped-lint convention — recorded, not touched.

## 4. Smoke module — `smoke.txt`

Command:

```bash
env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
  ~/venvs/mp-dev/bin/python -m macropulse.smoke
```

Result (verbatim): `MacroPulse query service smoke test passed:
{'status': 'ok', 'data_mode': 'database'}` / `exit=0` (plus the same
known third-party StarletteDeprecationWarning).

## 5. Running-app browser smoke — `browser-smoke.txt`, `browser/`

Command (exit code captured directly, never via `tee`):

```bash
DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000 \
  NODE_PATH=/tmp/node_modules node scripts/smoke_browser.js \
  > evidence/U04.1/browser-smoke.txt 2>&1; ec=$?
```

Result: **`SMOKE RESULT: PASS`**, ec=0. EIGHT sessions (the seven U04
sessions unchanged as regression + the new u041-display-modes):

| Session | Steps | Elapsed | Console/page errors | Failed requests | Passed |
|---|---|---|---|---|---|
| cold-1 | 7 | 15709 ms | 0 | 0 | true |
| cold-2 | 6 | 14688 ms | 0 | 0 | true |
| cold-3 | 6 | 14780 ms | 0 | 0 | true |
| warm-switch | 7 | 21449 ms | 0 | 0 | true |
| asset-block | 5 | 11708 ms | 13 console (expected fault) | 1 (blocked Plotly bundle, plotlyMentioned=true) | true |
| u03-coverage | 6 | 24223 ms | 0 | 0 | true |
| u04-overview | 12 | 32692 ms | 0 | 0 | true |
| **u041-display-modes** | **17** | **57483 ms** | **0 / 0** | **0** | **true** |

u041-display-modes verified (observations in `browser/smoke-report.json`,
40 entries): selector default "Continuous Segments" + stable widget key;
per-mode per-chart API identity on the four USA Overview charts (gdp
66 periods/1 null, unemp 66/31, cpi 66/1, policy 866/0; ranges
2015→2025 / 2015→2025 / 2014→2024 / 2016-08→2026-08; 0 bridges on dense
series); Country BRA survey connect_all (66/61/5 waves/4 bridges,
isolated markers, coverage flags observed/grid/srcGaps/noRecord/survey
true, noDataAlert false) + continuous (0 bridges) + CHN switch (4
bridges) + tab-navigation persistence; Comparison survey 10 countries
(10 analytical traces, 40 bridges, 10-entry legend, MEX bridge endpoints
[[2011,2014],[2014,2017],[2017,2022],[2022,2024]]) + dense GDP (survey
false, 0 bridges); Provenance + briefing untouched; mobile 390×844
(sidebar mode switches, note visible in main area, scrollWidth ==
innerWidth); desktop restore-default (CHN continuous, 0 bridges).
`briefingGenerationTriggered:false` in EVERY session — Generate briefing
visible, never clicked (no paid LLM request).

Captures: 62 PNGs + smoke-report.json in `browser/`, reviewed — including
country/comparison connect-all (entity-colored dashed bridges, exact
note, WHO band + citation), mobile, full-history, and the three
supplementary chart-level Overview shots
(`u041-overview-charts-{observed-points,continuous-segments,connect-all}.png`).

### Earlier attempts (recorded, not hidden)

Three failed browser attempts preceded the passing run; their raw logs
were overwritten by the final run's redirect (same output path). Root
causes, fixes and measured DOM state are recorded in `design-notes.md`
and `docs/decisions.md`; the diagnostic probe scripts are preserved in
`probes/`. (1) baseweb selector assumption → react-aria ComboBox value
read; (2) wrong mobile open-control testid → stExpandSidebarButton;
(3) sidebar collapse persists across viewport resizes → auto-expand in
setDisplayMode. No assertion was loosened; no application code was
changed to make the smoke pass.

## Gate summary

- Focused 52 ✓ · Full 944 (892+52, no reduction) ✓ · Known warning only ✓
- Scoped ruff check + format ✓ · Smoke ok/database ✓
- Browser smoke PASS, 8 sessions, desktop + mobile ✓ · Captures reviewed ✓
- API layer 0 diff vs U04; pinned schemas.py unchanged ✓ (see
  `data-integrity.md`)
- Secret scan of changed/new files ✓ (recorded at checkpoint)
