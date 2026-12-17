# R01 · Database Safety — gate checks

RUN refactor-20261217 · BRANCH codex/macropulse-refactor-20261217 ·
BASE/PREV 809d8ba369dbc51396affc506c9e72c962c2954a (U16.7).

## Lint / format gate (owned-files scope, documented exclusions)

R01 allowed/changed files (4):
`tests/conftest.py`, `tests/test_u16_2_union_reconcile.py`,
`tests/refactor_db_guard.py`, `tests/test_r01_database_safety.py`.

- `ruff check <4 files>` → **All checks passed!**
- `ruff format --check <4 files>` → **4 files already formatted**

Repo-wide baseline at BASE (PRE-EXISTING, all OUTSIDE R01 allowed paths — NOT
introduced or touched by R01; gate scope = owned/changed files clean, matching
the accepted U-series evidence convention; exclusions documented, never silent,
unrelated files never "fixed"):

- `ruff check .` → 18 pre-existing findings: `alembic/env.py` I001;
  `alembic/versions/bcc78be651f0` UP035/I001/UP007×3; `evidence/S11,S12,S14,S20`
  demo scripts; `scripts/validate_structure.py` I001/F401×2;
  `tests/test_case_study.py` RUF100×2.
- `ruff format --check .` → 55 pre-existing unformatted files (historical drift).

R01 adds ZERO new lint/format findings. The two `BLE001` noqa in B's test file
are justified (re-raised teardown error collectors) and pass `ruff check`.

## CLI smoke (read-only)

`python -m macropulse.smoke` (private `run_cli_smoke.py`; cloud + guard vars
cleared → default dev URL; PYTHONPATH pinned; import identity verified):
`MacroPulse query service smoke test passed: {'status': 'ok', 'data_mode':
'database'}` (exit 0). Health endpoint is `SELECT 1` only — ZERO writes, no
startup DDL, no production/Neon contact.

## Collection purity / import-time safety

With guard env ABSENT, `pytest --collect-only` on the DB files exits 0 (15
tests) with ZERO connections and ZERO import-time env resolution. Guard module
import has no side effects (no env read, no engine, no network); never imports
`macropulse.db.base`, Streamlit, or app code. Re-verified after the
partial-config amendment.

## Secret scan (staged diff)

Private `secret_scan.py` parses the two real cluster passwords from `db.env`
(0600, never printed) and counts occurrences in `git diff --cached`; generic
credential/endpoint markers counted for review (synthetic canaries
`r01-canary-*` / `canary.invalid` in B's tests are expected, NOT real secrets).

- REAL_SECRET_HARD_FAIL: **0** — MEASURED on the final staged R01 diff
  (`staged_diff_bytes: 272251`, `real_secret_values_loaded: 2`,
  `real_secret_1_occurrences: 0`, `real_secret_2_occurrences: 0`, scan exit 0).
  The two real cluster passwords (parsed privately from `db.env`, never printed)
  appear ZERO times in staged content.
- Generic-marker review (count-only review aids; the BINDING gate is
  REAL_SECRET_HARD_FAIL=0 above). Manual disposition of every marker class:
  - The ONLY `neon.tech` occurrence in executable test code is
    `tests/test_r01_database_safety.py:776`, case `wrong_host_cloud_alias` in
    `INVALID_URL_CASES` — a SYNTHETIC Neon-style cloud-alias hostname
    (placeholder name + synthetic number, NOT a real endpoint) carrying the
    synthetic canary password, which MUST raise `TargetRejectedError` OFFLINE
    with zero sockets / zero writes. It is the master-required negative proof
    ("reject cloud targets"), not a secret. (This document's own prose references
    to the marker name add further textual `neon.tech` hits; those are
    documentation, not endpoints.)
  - `canary_synthetic` hits are B's expected `r01-canary-*` / `canary.invalid`
    negative fixtures (synthetic, NOT real secrets).
  - `password_word` / `secret_word` / `token_word` / `api_key_word` / URL-scheme
    hits are conceptual credential vocabulary in the guard/test code plus
    loopback (`127.0.0.1:5439`) and synthetic-canary URLs, and this document's
    own references to the marker names.
  - No private-key block, no real AWS marker, no FRED key assignment, no real
    cloud endpoint, no real credential anywhere in staged content.
- Evidence files (`contract.md`, `guard-matrix.md`, `test-results.md`,
  `browser-summary.md`, `checks.md`, `summary.md`, `smoke-report.json`, run log)
  contain only loopback URLs (127.0.0.1:8001/8131/5439) and boolean/structured
  results — zero real passwords, zero real cloud endpoints, zero real DB
  connection strings. (The synthetic cloud-alias negative lives in the TEST
  file, not in evidence.)
- Raw pytest/browser logs and credentials remain private outside the repo.

## Deployment safety (non-deploying branch/tag)

- No `.github/workflows` or CI config in repo; no active git hooks.
- Streamlit cloud test app bound to `innovationlab-upgrade` (project pack);
  `codex/macropulse-refactor-20261217` branch + `macropulse/refactor-20261217/*`
  tags are NOT a configured deploy source. Remote `deploy` branch never pushed.
- Never push to `main`/`innovationlab-upgrade`; no auto-merge, no deploy.

## Data-integrity / authorization

- NEW isolated disposable cluster only (127.0.0.1:5439); pre-existing clusters
  (:5432 dev, :5433/:5434 restore, :5435 staging) and Neon untouched.
- No production data modification, no credential changes, no paid AI, no live
  provider imports, no production config changes, no original iCloud repo
  modification, no automatic DB restore.
- All destructive DDL confined to positively-identified run-created scratch DBs
  via the ownership registry; post-suite ownership = anchor only (zero leaks).
- No schema migration in R01; migration head unchanged.