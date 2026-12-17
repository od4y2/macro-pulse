# R01 · Database Safety — measured test results

RUN refactor-20261217 · BRANCH codex/macropulse-refactor-20261217 ·
BASE/PREV 809d8ba369dbc51396affc506c9e72c962c2954a (U16.7).
Interpreter `/Users/henryliu/venvs/mp-dev/bin/python` (3.13.14). Every run pins
`PYTHONPATH=<worktree>/src` and asserts import identity
`<worktree>/src/macropulse/__init__.py` (the editable install otherwise points
at the ORIGINAL repo). Guarded env sourced privately from `db.env` (0600,
outside repo); `NEON_DATABASE_URL`/`DATABASE_URL`/`FRED_API_KEY` UNSET. Raw logs
stay private (`~/.macropulse/refactor/refactor-20261217/*.log`); only sanitized
summaries are committed. Historical U16.7 numbers (2682 passed/338.09s) are
references, NOT targets.

## Tier 1 — negatives first, then focused (development)

| Run | Scope | Result |
| --- | --- | --- |
| Collection purity (env ABSENT) | `pytest --collect-only` DB files | exit 0, 15 tests, ZERO connections, ZERO import-time env resolution |
| B negatives-first gate (pre-drain) | `tests/test_r01_database_safety.py` alone | 160 passed, 4.11s |
| Focused legacy DB (pre-drain) | test_db_integration, union, test_normalize, test_vintage_control | 55 passed, 7.20s |
| Affected rerun (POST-drain, final candidate) | B file 160 + test_api_briefing 9 + focused legacy DB 55 | **224 passed, 1 warning, 12.17s** (exit 0) |

The affected rerun confirms the `drain_timeout` fix resolves BOTH the
api_briefing teardown ERROR and B's F-test "database already exists" collision
that the first full-suite attempt exposed.

## Tier 2 — ONE full pytest on the final candidate (MANDATORY for R01)

Command: `python -m pytest -q -p no:cacheprovider --durations=20` (guarded env).

- First attempt (pre-drain): 1 failed + 1 teardown ERROR / 2841 passed, 251.53s.
  Single failure fingerprint `teardown-backend-reap-race` (see guard-matrix §5a).
  Repaired ONCE (attempt 1 of max 2 per fingerprint).
- **Final candidate: `2842 passed, 1 warning in 267.16s (0:04:27)`, exit 0.**
  Zero failures, zero errors, zero skips concealed. STDERR empty.

Warning (1, pre-existing, NOT introduced by R01):
`StarletteDeprecationWarning: Using httpx with starlette.testclient is
deprecated` from `fastapi/testclient.py:1` — third-party library deprecation,
unrelated to the guard.

Slowest 20 durations (all integration/journey/replay/comparison/research tests;
NO DB-guard test appears in the top 20 → guard overhead negligible):

```
4.53s tests/test_integration_journey.py::test_journey_healthy_briefing_leg_real_evidence
4.50s tests/test_integration_journey.py::test_journey_healthy_shared_value_and_filters
4.32s tests/test_replay_lab.py::test_replay_trap_never_selected_before_publication
4.06s tests/test_integration_journey.py::test_journey_stale_cache_ttl_and_paid_never_cached
2.86s tests/test_integration_journey.py::test_journey_stale_cache_context_invalidates_briefing
2.81s tests/test_briefing_lab.py::test_briefing_lab_navigation_and_preview_zero_paid
2.65s tests/test_comparison_views.py::test_dashboard_view_switch_costs_no_api_request
2.50s tests/test_integration_journey.py::test_journey_invalid_ai_fabricated_rejected_fallback
2.47s tests/test_integration_journey.py::test_journey_sparse_survey_waves
2.23s tests/test_comparison_views.py::test_dashboard_tables_byte_identical_across_views
2.14s tests/test_u16_4_comparison_behavior.py::test_identical_selection_rerun_identical_figure_json
1.95s tests/test_research_lab.py::test_research_lab_cache_neutrality_zero_extra_requests
1.90s tests/test_replay_lab.py::test_replay_cache_neutrality_zero_extra_requests
1.86s tests/test_u16_4_comparison_behavior.py::test_partial_support_caption_keeps_selection
1.85s tests/test_integration_journey.py::test_journey_invalid_ai_synthetic_cited_never_presented
1.84s tests/test_comparison_views.py::test_dashboard_no_common_period_and_missing_country_recovery
1.79s tests/test_u16_4_comparison_behavior.py::test_u164_horizontal_legend_height_and_margin_layout
1.78s tests/test_replay_lab.py::test_replay_csv_context_header_and_evidence
1.72s tests/test_comparison_views.py::test_dashboard_mixed_units_guard_no_chart_tables_render
1.69s tests/test_regression_lab.py::test_regression_reversed_y_window_then_reset_no_crash
```

## Post-suite data-integrity / ownership check

`diag_leaks.py` (guarded, read-only + ownership registry):
- verify ALL_TRUE
- owned = `['mp_refactor_20261217_suite']` (anchor only)
- prefix DBs in `pg_database` = `['mp_refactor_20261217_suite']`
- `leaked_non_anchor = []`

ZERO leaked scratch DBs after the full suite. Every run-scoped `suite_*` /
`u162_*` DB created during the suite was dropped at teardown via the guarded
lifecycle (drain_timeout=2.0). No pre-existing/protected DB touched.

## U16.7 preservation regression

Full suite green includes the mandatory U16.7 contract: releases_timeline 89
domain + 14 AppTest = 103 regression tests, u167-releases-timeline journey,
stable cutoff radio labels, four date kinds / four preambles, no look-ahead,
archive-only proxies, history==chart==CSV, exact −19.020 delta, TSTX 16:00Z
close semantics, market extension points, widget identities/navigation/
defaults/mobile/a11y. None weakened, removed, or skipped.