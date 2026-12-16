# U16 — Dashboard and Research UX: gate results (final tree)

RUN r20261215a · branch `innovationlab-upgrade` · previous good SHA / rollback
target `66ea1b1d7f167c39d5636f80b12bdd4dd3b4fea5` (U15, annotated tag
`macropulse/r20261215a/U15`). All commands run with
`env -u NEON_DATABASE_URL -u DATABASE_URL -u FRED_API_KEY PYTHONPATH=src`
against the ISOLATED LOCAL dev DB (docker `macro-pulse-db-1`, db `macropulse`)
and the local services (API :8000 pid 10402, Streamlit :8130 pid 50962).
No credential, connection string or env value is reproduced anywhere here.

| # | Gate | Command / scope | Result |
|---|------|-----------------|--------|
| 1 | Previous checkpoint verified | `git rev-parse HEAD origin/innovationlab-upgrade` + peeled tags U01–U15 vs `git ls-remote origin` | HEAD == remote branch == `66ea1b1…`; all 16 tags U01–U15 UNMOVED (local == remote peeled); `origin/main` `0d2fbbe9…` untouched |
| 2 | Focused U16 tests | `pytest tests/test_u16_annual_comparison.py tests/test_u16_presentation.py tests/test_u16_dashboard.py -q` | **87 passed** in 7.34s (51 annual-basis + 27 presentation + 9 dashboard AppTest) |
| 3 | Preservation suites | overview / display_modes / comparison_views / comparison_assembly / research_lab / integration_journey (also inside full suite) | **258 passed** (53.47s); U04.1 three display modes, exports, metadata, keyboard paths intact |
| 4 | Full pytest | `python -m pytest --ignore-glob='tests/* 2.py' -q -p no:cacheprovider` | **2316 passed**, 1 pre-existing warning, 138.03s, exit 0 (re-run on the FINAL tree after the last harness edit) |
| 5 | Lint | `ruff check` on the 8 owned/changed Python files | All checks passed |
| 6 | Format | `ruff format --check` on the same 8 files | 8 files already formatted |
| 7 | CLI smoke | `python -m macropulse.smoke` | passed: `{'status': 'ok', 'data_mode': 'database'}`, exit 0 |
| 8 | Real-data acceptance | `python scripts/u16_acceptance.py` (read-only DB + local API) | **10/10 PASS**, exit 0 → `evidence/U16/acceptance.md` |
| 9 | Browser smoke desktop 1440×900 + mobile 390×844 | `node scripts/smoke_browser.js` (19 sessions) | **SMOKE RESULT: PASS**, 19/19 sessions, `passed: true`, u16 session 12/12 steps, 0 page errors in every session → `browser/smoke-report.json`, `browser-summary.md` |
| 10 | Secret scan | grep over full U16 diff + new files + evidence | clean; only 32-hex hit is the PUBLIC preservation md5 anchor `f1690d11…`; no credential/URL/key material |
| 11 | Frozen-layer 0-diff | `git diff --numstat` vs U15 for `src/macropulse/api/`, views/{pairing,overview,assembly,charts,theme,summary,naming,labels,replay,revisions,regression}.py, `briefing/` | 0 lines changed (pinned S03 schemas + whole API layer + briefing engine untouched) |
| 12 | Visual inspection (directive §5) | rendered screenshots inspected: desktop after, mobile after, BRA unavailable, research-results region, provenance expanded region, policy-annual region, plotly-blocked fallback; before = U15 shots | no clipped essential text, no hidden fallback, no U16-introduced layout defect → `visual-comparison.md` |
| 13 | Services healthy | `curl /health`, `curl :8130`, `ps` | API 200 `ok/database` (pid 10402, NOT restarted — U16 adds no enum); Streamlit 200 (pid 50962, restarted for view code) |
| 14 | Paid generation untouched | harness `briefingGenerationTriggered` | `false`; "Generate briefing" visible but NEVER clicked |

## Changed / new paths (intended set, see `intended-paths.md`)

- `app/dashboard.py` (M): results-first Overview/Research/Provenance layout,
  2×2 compact cards + sparklines + collapsible card details, mobile inline
  chart-mode expander synced with the sidebar, annual-basis opt-in + coverage
  notices, mixed-latest-date notice, full-vintage table collapsed in place.
- `src/macropulse/views/annual_comparison.py` (NEW): 12-month-complete annual
  mean rule, common complete years, coverage/incompatible/no-common/mixed-date
  messages, annual bar text summary.
- `src/macropulse/views/sparkline.py` (NEW): pure-text unicode sparkline.
- `src/macropulse/views/chrome_css.py` (M, additive only): density/typography
  rules for the compact first screen.
- `tests/test_u16_{annual_comparison,presentation,dashboard}.py` (NEW, 87 tests).
- `scripts/u16_acceptance.py` (NEW): read-only real-data acceptance (10 checks).
- `scripts/smoke_browser.js` (M): new `u16-dashboard-ux` session + helpers;
  three harness-only assertion fixes across attempts 1–3 (diagnoses preserved).
- `evidence/U16/` (NEW): acceptance, visual comparison, browser evidence,
  intended paths, this file.

No data import, no migration, no enum change, no production write, no merge,
no deploy in U16. The U15 recovery snapshot
(`/tmp/u15_pre_import_20261216a.dump`, sha256 `4b57c148…`) and the U15 tag remain
the rollback points; the preserved-store md5 anchor is unchanged
(`f1690d1101d2ca5321f290d0af022137`, 8764 rows; normalized total 15771).