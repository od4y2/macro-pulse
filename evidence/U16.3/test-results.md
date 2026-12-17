# U16.3 test results (final tree, 2026-12-17)

All runs on the exact tree staged for the checkpoint. Interpreter
`~/venvs/mp-dev/bin/python` (3.13), ruff 0.17.7. No screenshots, videos or
browser traces (`MACROPULSE_SMOKE_NO_CAPTURE=1`; zero PNG/webm files written).

## Full pytest suite (final tree, after the fold fix + ruff format)

`env -u NEON_DATABASE_URL -u FRED_API_KEY python -m pytest -q
--ignore-glob='tests/* 2.py' -p no:cacheprovider`

**2432 passed, 1 warning in 168.45s — FULL_SUITE_EXIT=0**
(the warning is the known StarletteDeprecationWarning). Baseline U16.2-fix01
was 2335; U16.3 adds 97 tests (A theme 42 + B features 15 / market adapter 11
/ overview layout 19 / header 10). Raw console preserved untracked at
`evidence/U16.3/pytest-full.txt` (excluded from the commit per the U16.2 Git
evidence-hygiene decision; results quoted here).

The suite was re-run after the layout fix because `app/dashboard.py` and
`src/macropulse/views/chrome_css.py` are executable inputs (checkpoint skill:
rerun full gates if any executable input changed). An earlier 2432-pass run
on the pre-fix tree was superseded; a mid-fix run was stopped and restarted
after `ruff format` so the tested tree equals the committed tree.

## Focused re-runs (layout fix)

- 230 passed (U16.3 five files 97 + test_u16_dashboard + test_overview 46 +
  test_u16_presentation + test_u16_annual_comparison), re-run after each
  layout iteration; the exact final tree is covered by the full suite above.
- Live DOM probes (staging :8131, rendered fonts, no captures):
  - 1440×900: all four metric boxes + date captions above the fold at
    scrollTop 0; row-2 date captions 856–877 (bottom 877 ≤ 900, 23px margin).
  - 1366×768: 4 cards present, no value clipping (scrollWidth ≤ clientWidth),
    no app-level horizontal overflow.
  - 390×844: 4 cards stacked one column, full width (334 ≥ 0.9×358), no
    horizontal overflow; first card value 416–453 + period 457–493 inside
    the 844px viewport after scrollIntoViewIfNeeded.

## Ruff (owned/changed files only, 15 files)

`ruff check --extend-select I001` → All checks passed! (CHECK_EXIT=0)
`ruff format --check` → 15 files already formatted (FORMAT_EXIT=0).
One line in dashboard.py exceeded 88 chars after the extra indent; fixed by
`ruff format app/dashboard.py` before the final full-suite run.

## Acceptance script (local API :8000, loopback-asserted)

`scripts/u16_3_acceptance.py` → **U16.3 acceptance: 30 passed, 0 failed —
ACCEPTANCE_EXIT=0** (USA headline pins, pure-import/registry contracts,
registration rejection, BRA policy Unavailable, header no raw codes).
Console: `evidence/U16.3/acceptance-run.txt`.

## CLI smoke

Local API :8000 and staging API :8001 both `ok / database`
(`evidence/U16.3/smoke.txt`). Staging serves the U16.2 union (16065 rows;
USA latest-vintage 2847 incl. the Neon-only Sep-2026 policy tail).

## Browser smoke

See `evidence/U16.3/browser-summary.md` (staging 21 sessions incl. the
db-sentinel + local regression 20 sessions, no captures).