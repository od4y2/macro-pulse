# R03 test results (S1/S2 — final candidate)

All runs: interpreter ~/venvs/mp-dev/bin/python 3.13.14; import identity pinned to
`<worktree>/src/macropulse/__init__.py` (printed on every run); guarded env sourced
privately; NEON/DATABASE/FRED unset; raw logs private outside the repo.
Seconds below are runner wall-clock (pytest internal time in parentheses where noted).

## Tier-2 FULL pytest (MANDATORY for R03 per master testing tiers)

- **Attempt 1 (pre-repair candidate): exit 1 — 1 failed, 2927 passed, 1 warning in
  259.77s (wall 261.23s).** Sole failure fingerprint `table-set-pin-missing-ledger`:
  `tests/test_db_models.py::test_all_core_entities_present` — the exact-equality
  13-table pin saw extra item `'briefing_paid_ledger'` (the new R03 ledger model).
- **Repair (attempt 1 of max 2 for this fingerprint):** extended the expected set
  to 14 tables with a dated comment following the test's OWN recorded S17/U14
  additive-extension pattern. The `assert set(Base.metadata.tables) == expected`
  exact-equality assertion is UNCHANGED — a contract extension, NOT a weakening.
  The test is not in the protected-103 releases_timeline set; it is the only test
  referencing Base.metadata.tables; the frozen contract is silent on it → main's
  integration duty. ruff check + format --check clean on the repaired file.
- **Affected focused rerun (first, per Tier-1 rule): exit 0 — 13 passed in 0.07s
  (wall 0.51s)** on tests/test_db_models.py.
- **Attempt 2 (repaired FINAL candidate, run ONCE): exit 0 — 2928 passed, 1 warning
  in 250.89s (wall 252.45s).** = R02 2886 + 42 new R03 tests, ZERO regressions.
  The 1 warning is the pre-existing third-party StarletteDeprecationWarning.
  The candidate changed between attempts (test-file repair), so the rerun is
  required, not a duplicate (R01 precedent: first full failed, repaired once,
  rerun green). No further full-suite run for docs/evidence/receipt-only changes.

## Test-count arithmetic

R01 2842 → R02 2886 (+44 B pagination) → R03 2928 (+42). The 42 new tests are ALL
in Agent B's `tests/test_r03_paid_boundary.py`: 36 test functions, 42 collected
(parametrization expansion verified by `--collect-only -q`: "tests/test_r03_paid_boundary.py: 42").
main added no new test file; main's guard/ledger integration is exercised through
the existing protected suites + B's black-box tests.

## Tier-1 focused / integration (main independent verification of A+B)

- Integrated focused: **276 passed, 1 warning in 27.85s (wall 28.66s)** — protected
  briefing/API/client suites + B's 42 collected black-box tests + guard/ledger paths.
- Negatives-first (BEFORE any migration operation): **29 passed, 13 deselected,
  1 warning in 7.62s (wall 8.28s)** — S1/S2 rejections demonstrated on the guarded
  paths; zero real paid requests (httpx.MockTransport only).
- Additive-migration matrix (disposable cluster ONLY): **88 checks ALL_TRUE in
  4.13s** — revision identity/single head, additive-only non-ledger schema
  (byte-identical), full ledger publication consistency (types/nullables/PK/
  unique/FK/3 indexes/default), all-14-tables column-name parity, idempotent
  re-upgrade no-op, exact downgrade digest reversal, concurrent dual-upgrade
  one-winner convergence. See checks.md for the matrix detail.

## Post-suite database safety

- Ownership leak diagnostic: `owned_count: 1`, owned = anchor
  `mp_refactor_20261217_suite` ONLY; `leaked_non_anchor: []` (ZERO leaks).
- Cluster identity re-verification: 16/16 ALL_TRUE (admin + target + marker
  system_identifier, run row, ownership, hosts/ports/users).
- Pre-existing :5432/:5433/:5434/:5435 clusters + Neon UNTOUCHED.

## Other gates (final candidate)

- CLI smoke `python -m macropulse.smoke`: exit 0, `{'status': 'ok', 'data_mode': 'database'}`.
- ruff check + format --check: clean on ALL 13 owned Python files (list in checks.md).
- Ownership leak scan (git): 12 M + 4 ?? paths, ALL within frozen contract §0
  ownership; zero foreign paths; HEAD == PREV f010bfb before staging.
- Browser smoke (5 scenarios) + secret scan + committed-state smoke: recorded in
  browser-summary.md / summary.md / the external receipt at checkpoint.

## No-weakening attestation

Protected-103 releases_timeline regression tests untouched; B's held-row no-op
assertions untouched; no test removed, no skip concealed; the single table-set
pin extension follows the test's own documented additive pattern with the
exact-equality assertion preserved.