# U16.5 · One Click Research Cases — test results (sanitized)

## Full suite (final tree, one run on the committed state)
- `pytest -q --ignore-glob='tests/* 2.py' -p no:cacheprovider` (NEON_DATABASE_URL /
  FRED_API_KEY unset): **2516 passed**, 1 warning, 208.54s, exit 0.
- Re-run on the final tree after the browser-gate container fix because headless
  `AppTest.from_file` dashboard tests exist; the fix is render-only and broke nothing
  (B's 54 tests are pure-builder, no AppTest). Pre-fix log preserved as
  `pytest-full-precontainer.txt` (also 2516 passed).

## Independent economic fixtures (worker B, different method than the engines, tol 1e-9)
- `tests/test_u16_5_research_cases.py`: **54 tests, all pass**.
- Engine cross-checks + builder headline reproduction: Phillips raw-moment slope
  +0.7 lag0 / +0.6 lag1 (positive — no sign assumption); GDP value/base·100 =
  108/106/105, I(base)=100.0 exact; rates complete-year mean 3.65 intermediate +
  headline slopes 0.5 lag1 / 0.66 lag0 / 1.04 gap n=2; vintage delta 50.2 plain
  subtraction vs engine Decimal.
- Missing-data: short-sample CI None; ineligible base requested → warning + empty;
  incompatible frequencies rejected; gap at lag named; no confirmed release excluded;
  cutoff before/on release day; single vintage delta None.
- Registry / fifth-case / purity: duplicate + empty + non-string id rejected;
  unsupported capability refused at registration; test-only fifth case registers by
  `register` alone, four defaults byte-unchanged; fresh-subprocess pure import pinned.
- No assertion lowered. B fixed its own `_leaves` dict-descent helper bug (absence
  checks now genuinely scan the headline) and corrected over-pins per the fixed contract.

## Lint / format (owned + changed .py only)
- `ruff check --extend-select I001`: All checks passed.
- `ruff format --check`: 5 files already formatted.
- Files: app/dashboard.py, src/macropulse/__init__.py,
  src/macropulse/features/__init__.py, src/macropulse/features/research_cases.py,
  tests/test_u16_5_research_cases.py. (requirements.txt / pyproject.toml never linted.)

## CLI smoke
- Local API :8000 and staging API :8001: `/health` → `{"status":"ok","data_mode":"database"}`.

## Packaging (cloud stale-wheel guard)
- Version 0.1.3 → 0.1.4 (pyproject + __init__) + requirements cache-bust; new installed
  module features/research_cases.py. Wheel built independently of the editable install
  (`pip wheel . --no-deps`): 0.1.4, sha256 a6f841c8…05f7e9f, 345050 bytes, contains
  research_cases.py + __init__ 0.1.4 (see wheel-proof.txt).

## Browser smoke
- See browser-summary.md (staging 23 sessions + local regression 22 sessions, both
  desktop 1440×900 + mobile 390×844, zero captures, zero paid, no duplicate /observations).
