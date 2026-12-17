# U16.4-fix01 test results (sanitized)

Forward correction: cloud wheel cache-bust (version 0.1.2 → 0.1.3). NO logic change,
NO schema/API/data change, NO assertion lowered. The U16.4 tag (a61181b) is PRESERVED.

Trigger: a post-push read-only no-capture probe of the authorized test app found the
app healthy (appReady, httpStatus 200, pageErrors 0, a 6-trace comparison line) but
serving the STALE U16.3 layout — legend.orientation null, margin.b 40, height 450,
autosize null (U16.4 sets h / 76 / 420 / true). Root cause: U16.4 modifies runtime-imported
views/theme.py + views/charts.py at unchanged package version 0.1.2; Streamlit Cloud caches
the `.` wheel by version (the U16.2-fix01 empirical guard), so the modified modules did not
reach the cloud. See diagnosis.md + cloud-probe-before.json. Raw consoles stay untracked.

## Gates (fix01 FINAL tree; project venv py3.13.14)
- FULL pytest 2462 passed, 1 pre-existing StarletteDeprecationWarning, 188.32s, exit 0
  (executable src/macropulse/__init__.py version changed; zero logic change → same 2462).
  Command: python -m pytest -q --ignore-glob='tests/* 2.py' -p no:cacheprovider
  (NEON_DATABASE_URL / FRED_API_KEY unset).
- ruff check --extend-select I001 + format --check clean on src/macropulse/__init__.py
  (the only changed .py; pyproject.toml / requirements.txt are never ruff targets).
- CLI smoke ok/database exit 0; macropulse.__version__ == 0.1.3 == pyproject version.
- Packaging proof (independent of the editable install): built macropulse-0.1.3 wheel
  (sha256 8800de1b…) includes views/chart_spec.py + modified views/theme.py (orientation h,
  margin b 76) + views/charts.py + features/__init__.py + ops/db_sentinel.py + __init__ 0.1.3
  (wheel-proof.txt). A fresh cloud install ships the modified modules.
- Apps restarted env-only: local pid 22208 :8130, staging pid 22210 :8131 (staging env
  preserved: DATABASE_URL :5435/staging, MACROPULSE_API_URL :8001, MACROPULSE_DB_ALIAS=staging-local);
  both APIs /health ok/database; both Streamlit HTTP 200.
- Browser staging PASS exit 0: 22 sessions / 201 steps / pageErrors 0 everywhere /
  sentinelPanel true (staging-local, 16065, b7e3f1a9c2d4, sanitized) / u164ChartComparisonFlow
  + u163 + u16 + all earlier flags true / briefingGenerationTriggered false / zero captures.
- Browser local default regression PASS exit 0: 21 sessions / 198 steps / pageErrors 0 /
  u164 true / sentinel env-gated off / zero captures.
- u164-chart-comparison session: 10 steps, pageErrors 0, both stacks (rendering modules
  byte-identical to the U16.4 PASS; the version bump changes no rendering).
- Zero screenshots/traces/video (0 PNG / 0 webm / 0 zip in evidence/U16.4-fix01).

## Post-push cloud verification
After the fix01 push, a read-only cloud RE-probe of the test app must show the fresh 0.1.3
wheel rendering orientation h / margin.b 76 / height 420 / autosize true. That result is
recorded in the external receipt (outside the tested commit); never inferred from HTTP 200.

## Cost
Zero paid AI calls; briefing never generated; zero captures.
