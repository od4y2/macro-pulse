# U16.6 · Country Profiles — test results (sanitized)

All gates run on the FINAL code (after the count-of-4 `SUMMARY_PREAMBLE` fix).

## Full pytest suite — ONE run on final tree
`env -u NEON_DATABASE_URL -u FRED_API_KEY python -m pytest -q --ignore-glob='tests/* 2.py' -p no:cacheprovider`
→ **2579 passed, 1 warning, 210.67s, exit 0** (`pytest-full.txt`, untracked raw log).
Composition: 2516 (U16.5 baseline) + 50 (Agent B `test_u16_6_country_profile.py`) +
13 (main `test_u16_6_profile_ui.py`) = 2579. No existing test removed; no assertion weakened.

## Regression found + fixed (no assertion lowered)
The first integration draft added a 5th standalone `st.caption(SUMMARY_PREAMBLE)` in the
Country profile, breaking the app-wide count-of-4 invariant pinned by 6 pre-existing tests
(`test_briefing_lab`, `test_comparison_views`, `test_overview` ×2, `test_reliability`,
`test_replay_lab`). Fix: the profile renders its component-free `text_summary` markdown
first but adds NO standalone preamble caption — it reuses the Country tab's ONE caption
from the preserved detailed view. Focused re-run of the 6 invariant tests + all 13 new
AppTest cases → **19 passed, 15.14s**. The new AppTest additionally pins the Country-tab
count-of-1 and the fallback-first ordering (profile text summary precedes the first metric).

## Lint / format
`ruff check --extend-select I001` + `ruff format --check` on the six owned/changed `.py`
(`app/dashboard.py`, `features/country_profile.py`, `features/__init__.py`,
`src/macropulse/__init__.py`, `tests/test_u16_6_country_profile.py`,
`tests/test_u16_6_profile_ui.py`) → **All checks passed; 6 files already formatted**.

## CLI smoke (`python -m macropulse.smoke`, Neon unset)
- local docker :5432/macropulse → `{'status': 'ok', 'data_mode': 'database'}`
- staging union :5435/staging → `{'status': 'ok', 'data_mode': 'database'}`

## Targeted browser smoke (TEST EXECUTION OPTIMIZATION directive)
Session `u166-country-profiles` on integrated **staging** (Streamlit :8131 → API :8001 →
isolated staging union, 15 indicators / 10 economies), desktop 1440×900 + mobile 390×844,
`MACROPULSE_SMOKE_NO_CAPTURE=1`, `MACROPULSE_SMOKE_ONLY=u166-country-profiles`. Re-run on
final code → **PASS, 12 steps, ~58s, 0 console errors, 0 page errors, 0 failed requests,
0 PNG captures, 0 paid generation** (`smoke-report.json`, `u166CountryProfilesFlow: true`).
Real-data reconciliation: USA/CHN/BRA real GDP growth latest `2.16 / 4.96 / 2.29 % per year`
(USA-on-return byte-identical), reconciled to raw served USA `2.16138195623856`; CHN USA-only
rate **Unavailable** + BIS `3 % per annum`; USA survey `97.02 % of adults` captioned **prior
wave**; peer bar at common `2025-01-01` (USA `2.16138195623856` / CHN `4.95994886240992`,
stable colors `#9d2244` / `#0e95a6`); Comparison pre-seed `[USA, CHN]` + same indicator;
cross-currency `gdp_real_level` **no chart** + named alternative; mobile `scrollWidth ==
innerWidth == 390`. No-common-period explanation pinned deterministically by AppTest (no real
disjoint pair in staging's aligned panels). Full navigation regression deferred to U20.

## Packaging (cloud stale-wheel guard)
Version 0.1.4 → 0.1.5 (`pyproject.toml` + `__init__.py`) + `requirements.txt` cache-bust.
Wheel `macropulse-0.1.5-py3-none-any.whl` built independently of the editable install ships
`features/country_profile.py` + `features/research_cases.py` (`wheel-proof.txt`, untracked).
Editable dist-info refreshed to 0.1.5 (cosmetic; nothing reads `importlib.metadata.version`).

## Deferred to U20 (documented, non-critical)
Full 22/23-session browser navigation regression on BOTH local and staging; full integration
+ migration/rollback + recovery checks. The u166 targeted session covers the changed Country
profile + the critical peer-handoff journey; unchanged journeys reuse their verified results.