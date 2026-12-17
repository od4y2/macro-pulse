# U16.7 · Releases and Economic Timeline — test results (final code)

## Full pytest suite — ONCE on final code (owner-approved destructive-test gate)
- Command: `env -u NEON_DATABASE_URL -u DATABASE_URL -u FRED_API_KEY
  MACROPULSE_TEST_DB_URL=<loopback macropulse_test URL, the documented local docker default>
  python -m pytest -q --ignore-glob='tests/* 2.py' -p no:cacheprovider` (project venv;
  exact invocation in the untracked raw log / external receipt).
- Result: **2682 passed**, 1 benign warning (Starlette httpx deprecation), 338.09s.
  (U16.6 final 2579 + Agent B 89 + main AppTest 14 = 2682 — exact.)
- Isolation: test DB URL explicitly PINNED to loopback `macropulse_test` (owner chose the
  strongest guarantee; bypasses conftest's env derivation). Union-reconcile fixtures are
  hard-loopback-guarded (`u162_fix_<pid>_*`, never `macropulse`, never Neon). Sentinel tests use
  sqlite tmp_path. No production/staging/Neon writes. Raw log: full-suite.log (untracked).

## Focused tests (during implementation, after the radio-label fix)
- `tests/test_u16_7_timeline_ui.py` (14) + `tests/test_u16_7_releases_timeline.py` (89) +
  `tests/test_u16_3_market_adapter.py` (11): **114 passed** in 12.29s.
- Agent B's 3 contract-faithful failures were fixed IN THE MODULE (exchange-close modeling:
  session close = 16:00 UTC convention / explicit close_time; release_time is the after-close
  release stamp), never by weakening tests.

## Targeted browser smoke — staging (preferred), desktop + mobile, NO captures
- Session `u167-releases-timeline`: **PASS**, steps=11, elapsed≈75.5s, consoleErrors=0,
  pageErrors=0, failedRequests=0. Report: smoke-report.json; details: browser-summary.md.
- Independent references matched: Overview feed 8 rows (ariaRowCount 9) vs 3197-row API
  reference; GDPC1 timeline 653 events (ariaRowCount 654); three-cutoff 22768.866 / 22749.846 /
  −19.020 with history==chart==CSV; filter→0→reset→654 with 0 extra API requests; proxy
  Real GDP growth 66 stored_update events, no cutoff radio; mobile 390×844 clean; briefing
  inspect-only (NOT clicked). Full navigation regression deferred to U20.

## Lint / format (owned changed .py only)
- `ruff check --extend-select I001` + `ruff format --check` on app/dashboard.py,
  src/macropulse/features/__init__.py, src/macropulse/features/releases_timeline.py,
  src/macropulse/__init__.py, tests/test_u16_7_timeline_ui.py,
  tests/test_u16_7_releases_timeline.py: **All checks passed; 6 files already formatted.**
- scripts/smoke_browser.js: `node --check` SYNTAX OK (JS — not ruff-owned).

## CLI smoke (read-only)
- Local :5432/macropulse and staging :5435/staging: both
  "MacroPulse query service smoke test passed: {'status': 'ok', 'data_mode': 'database'}".

## Cloud stale-wheel guard (0.1.6)
- `python -m pip wheel . --no-deps -w /tmp/u167-wheel` → macropulse-0.1.6-py3-none-any.whl
  (sha256 4f5c41cdc235e12808a2c5d57d289c7d3161573cd67692fc20b3687f0d90629e).
- Verified the wheel SHIPS `macropulse/features/releases_timeline.py` +
  `macropulse/features/__init__.py`; METADATA Version: 0.1.6; `__init__.__version__` 0.1.6.
- `build/` removed before staging (not gitignored).

## Cost / safety
- Zero paid AI calls (briefing inspect-only; running APIs carry no LLM_* env — U16.5 audit
  finding unchanged). Zero production writes. No screenshots/videos/traces. No live provider
  calls. All browser data server-side (0 browser /observations requests).