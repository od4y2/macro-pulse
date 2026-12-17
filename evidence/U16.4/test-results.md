# U16.4 test results (sanitized)

Interpreter: project venv (py3.13.14). All gates run on the FINAL tree
(tested tree == committed tree; harness JS edits are not pytest inputs and no
product .py changed after the full-suite run). Raw consoles (pytest-full.txt,
smoke.txt, browser-*-run.txt, run-*.log) carry the private venv path and are
preserved UNTRACKED, matching the U16.3 pattern; this file is the committed record.

## Focused
288 passed = 258 existing chart suites (test_theme / test_display_modes /
test_comparison_views / test_indexed_views / test_u16_presentation /
test_u16_dashboard) + 30 new (16 test_u16_4_chart_spec + 14
test_u16_4_comparison_behavior, incl. the in-memory TSTX second-series reuse
through the EXISTING line_chart and the recovery/partial-caption behavior).

## Full suite
2462 passed, 1 warning (pre-existing third-party StarletteDeprecationWarning),
186.92s, exit 0. Baseline 2432 (U16.3) + 30 new.
Command: `python -m pytest -q --ignore-glob='tests/* 2.py' -p no:cacheprovider`
with NEON_DATABASE_URL / FRED_API_KEY unset.

## Lint
ruff check --extend-select I001 + ruff format --check clean on the 6 owned .py
files: app/dashboard.py, src/macropulse/views/charts.py,
src/macropulse/views/theme.py, src/macropulse/views/chart_spec.py,
tests/test_u16_4_chart_spec.py, tests/test_u16_4_comparison_behavior.py.
scripts/smoke_browser.js validated with `node --check` (JS, not ruff).

## CLI smoke
`python -m macropulse.smoke` → {"status":"ok","data_mode":"database"}, exit 0,
on local AND staging. Both APIs /health ok/database.

## Browser smoke (zero screenshots / traces / video)
- Staging: PASS exit 0 — 22 sessions (21 core + db-sentinel) / 201 steps /
  pageErrors 0 everywhere. Top-level flow flags true: u164ChartComparisonFlow,
  u163OverviewLayoutFlow, u16DashboardUxFlow + all earlier unit flows.
  sentinelPanel true (alias staging-local, normalizedObservations 16065,
  alembicHead b7e3f1a9c2d4, host TAIL only, sanitized — no URL/password).
  briefingGenerationTriggered false (Generate visible, never clicked).
  PINS=evidence/U16.2/staging-pins.json, SENTINEL=1, NO_CAPTURE=1.
- Local default regression: PASS exit 0 — 21 sessions / 198 steps / pageErrors 0;
  identical core session names/counts minus db-sentinel (env-gated OFF);
  u164ChartComparisonFlow true.
- u164-chart-comparison session: 10 steps, pageErrors 0, both stacks —
  (1) initial load; (2) USA-only policy rate + BRA/CHN → primary recovery button
  key comparison-recover-covered, label exactly "Select 1 covered: USA";
  (3) click → selection [USA], line redraws (no stale figure); (4) USA+BRA →
  partial caption "Not covered for this indicator: BRA (kept in selection; no
  values inferred).", both kept; (5) GDP All-covered (10) → legend orientation h,
  10 entries, exactly one 2.5-width focus + direct label, nine 1.75 context,
  autosize true, height 420; (6) default-3 common-period bar == independent API
  expectation; (7) Line↔bar + connect_all↔continuous toggle adds 0 /observations
  (mode/view not a cache-key dimension; cache warm); (8) mobile 390 scrollWidth ==
  innerWidth, no horizontal overflow; (9) briefing inspected-only; (10) close —
  0 duplicate observations, 0 paid.

## Attempt history (honest; NO assertion lowered)
One staging attempt FAIL exit 1, aborted at u164 (legend orientation "null" != h):
the running Streamlit processes held STALE sys.modules (predated the view-module
edits) so the imported theme.layout_update legend change was absent while the
dashboard.py recovery button (main script, re-executed on rerun) worked.
Fresh-import pytest (2462) + AppTest behavior tests had already passed. Fixed by
the OpsRunbook-documented (L196-197) environment-only RESTART of both Streamlit
apps (staging env preserved: DATABASE_URL :5435/staging, MACROPULSE_API_URL :8001,
MACROPULSE_DB_ALIAS=staging-local); pre-rerun probes confirmed legend h / b76 /
autosize / height420 AND sentinel staging-local/16065/b7e3f1a9c2d4 BEFORE re-running.
Attempt 2 PASS both stacks. Full diagnosis: browser-summary.md.

## Cost
Zero paid AI calls; briefing never generated. Zero captures repo-wide.
