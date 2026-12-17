# R01 · Database Safety — guard matrix (audit finding T1)

BASE/PREV 809d8ba369dbc51396affc506c9e72c962c2954a (U16.7) ·
RUN refactor-20261217 · BRANCH codex/macropulse-refactor-20261217 ·
Frozen contract: `evidence/R01/contract.md` (amended after independent review,
see §6). All outcomes below are MEASURED in this run; historical U16.7
numbers are references only.

## 1. Scope

T1: `tests/conftest.py` legacy env-or-`database_url()` fallback + string
slicing + fixed-name `DROP DATABASE IF EXISTS macropulse_test` per-test
reinit; secondary: `tests/test_u16_2_union_reconcile.py` independent
assert-only DDL guards + `WITH (FORCE)` teardown. R01 replaces both with a
fail-closed guarded lifecycle on a NEW independently verified disposable
cluster. No production code, no schema migration, no production URL
resolution change (`src/macropulse/db/base.py` untouched).

## 2. Disposable infrastructure (provisioned + verified by main)

- Container `mp-refactor-20261217-pg`, volume `mp-refactor-20261217-pgdata`,
  `postgres:16-alpine`, published ONLY on `127.0.0.1:5439`. Pre-existing
  clusters (:5432 dev, :5433/:5434 restore, :5435 staging) untouched.
- Exact role pair `mp_refactor_admin` (superuser, maintenance) /
  `mp_refactor_test` (LOGIN CREATEDB, fixtures). Marker DB `mp_refactor_run`
  (`run_registry`, `db_ownership`); anchor `mp_refactor_20261217_suite`.
- Primary cluster identity = live `pg_control_system().system_identifier`
  (unique per initdb), carried in the marker run row for non-superuser
  verification. A name suffix or an env var alone is NEVER proof.
- `verify_cluster.py`: 16/16 boolean identity checks ALL_TRUE (admin +
  marker + target connections). Credentials private (0600, outside repo,
  never printed/committed).
- Docker NAT: `inet_server_addr()/port()` report the CONTAINER endpoint
  (`server_host/server_port`); URLs use the published loopback endpoint
  (`client_host/client_port`). Both recorded and checked separately.

## 3. DDL inventory (complete)

| Path | Destructive DDL before R01 | Disposition |
| --- | --- | --- |
| `tests/conftest.py` | per-test `DROP DATABASE IF EXISTS macropulse_test` + CREATE | REWIRED to guard (run-scoped create/drop) |
| `tests/test_u16_2_union_reconcile.py` | assert-only guards, `DROP IF EXISTS` + `WITH (FORCE)` | REWIRED to guard (3 run-scoped DBs) |
| `tests/test_u14_alfred_history.py:763` | hardcodes legacy `macropulse_test` URL | INERT: CLI tests monkeypatch `import_vintage_chain`; `make_engine`/`Session` lazy → zero connections. Outside R01 allowed paths; unchanged |
| `tests/test_api_service.py` | localhost:1 (unreachable) / sqlite tmp_path | no real DB DDL; unchanged |
| `tests/test_u16_2_db_sentinel.py` | sqlite tmp_path | sentinel unchanged |
| all other test files | none | session/seeded consumers only (15 files) |

Collection purity: with guard env ABSENT, `pytest --collect-only` on the DB
files exits 0 (15 tests) with ZERO connections and ZERO import-time env
resolution (re-verified after the partial-config amendment).

## 4. Guard semantics (tests/refactor_db_guard.py, Agent A)

Explicit exception taxonomy (`DatabaseSafetyError(RuntimeError)` →
`TargetRejectedError` / `IdentityMismatchError` / `OwnershipError`); never
assert-only. Offline refusal before ANY connection (40-case URL matrix +
malformed-record matrix, zero `create_engine` calls). 13-boolean live
identity protocol (admin 6 incl. system_identifier → marker run row 2 →
target 5), SELECT-only, boolean-only secret-free report. Run-scoped
allowlist `^{db_prefix}[a-z0-9_]{1,40}$` + ≤63 chars total + protected-name
frozenset. Ownership registry gates create AND drop; drop revalidates
admin identity + this-run ownership + `pg_stat_activity` (excluding own
pid); NO `IF EXISTS`, NO `WITH (FORCE)`, no name-only cleanup, NEVER
`pg_terminate_backend`. `drop_database(name, *, drain_timeout=0.0)`: default
0.0 = immediate strict refusal; >0 polls for NATURAL backend drain up to the
timeout (never forces) then the same refusal if backends persist (§5a).
`create_database` checks the name FIRST (offline refusal, zero engines) before
auto-verify. All URLs
derived from ONE parsed target via `make_url().set(database=…)`.
`database_digest` = schema_sha256 (information_schema sorted tuples) +
rows_sha256 (PK-ordered stable JSON; Decimal str, dates ISO, None distinct
from 0/"") + row_counts. `isolated_session` = outer connection transaction
+ `create_savepoint` join mode; always rollback + close.

## 5. Independent verification (Agent B, black-box from contract only)

`tests/test_r01_database_safety.py` — B never read A's implementation.
Safety rails: mock tests route ALL engines through a spy (zero real
sockets); in-process integration drives block every socket except
127.0.0.1:5439 and block any non-guard-shaped CREATE/DROP DATABASE
(IF EXISTS / FORCE / anchor / marker / protected → blocked).

| Category | Coverage | Tests | Result |
| --- | --- | --- | --- |
| A offline | URL rejection matrix (host/port/protected/prefix/query/socket/driver/role/password/admin), malformed records, init/from_env refusals, no cloud fallback, API surface, frozen record, import purity (subprocess socket tripwire + canary leak scan), partial-env raise, malformed-port wrap, 63-char limit | 83 + addendum | PASS |
| B identity | admin 6 mismatches, marker missing/stale run_id/stale sysid, target 5 mismatches, boolean secret-free report, create-requires-verify (zero mutations on bad identity), mutation refused after failed verify | 17 | PASS |
| C ownership | unregistered/other-run/protected drop, preexisting create, 8 invalid names incl. injection, other-backend drop, identity drift at drop, happy SQL shape + order, registration-failure cleanup | 17 | PASS |
| D live valid | verify all-true secret-free, loss/rebuild rehearsal (schema AND rows digests reproduce; sensitivity to value/missing_reason/retrieval_time/period), target_engine allowlist, owned scope, live invalid create/drop | 9 | PASS |
| E isolation | inner commit rolled back, explicit rollback, failed setup clean, interrupted cleanup safe, normal commit persists | 5 | PASS |
| F integration | conftest env-absent skip (zero engines/sockets), invalid-target raise (zero engines/sockets), partial-env raise (conftest + union), run-scoped names + guarded teardown (socket allowlist + DDL safety net), union/conftest source contract, conftest import purity, union mid-loop-failure teardown | 6 + addendum | PASS |

Measured runs (guarded env, FINAL candidate after the drain fix; interpreter
`/Users/henryliu/venvs/mp-dev/bin/python` 3.13.14, import identity pinned to
`<worktree>/src/macropulse/__init__.py` on every run):

- Affected rerun (B file 160 + test_api_briefing 9 + focused legacy DB 55):
  **224 passed, 1 warning, 12.17s** (exit 0). Confirms the drain fix resolves
  both the api_briefing teardown error and B's F-test name collision.
- Focused legacy DB (test_db_integration, union, test_normalize,
  test_vintage_control): **55 passed** (within the 224 above).
- B file alone (negatives-first gate, pre-drain): 160 passed 4.11s; all 160
  re-passed within the post-drain affected rerun.
- **ONE full pytest (mandatory R01): 2842 passed, 1 warning, 267.16s (exit 0)**,
  `--durations=20`. First attempt (pre-drain) was 1 failed + 1 teardown error /
  2841 passed; the single failure fingerprint `teardown-backend-reap-race` was
  repaired once (attempt 1 of max 2) and the full candidate is now green.
- Post-suite ownership leak check (`diag_leaks.py`): verify ALL_TRUE,
  owned = `['mp_refactor_20261217_suite']` (anchor only), prefix DBs in
  `pg_database` = anchor only, `leaked_non_anchor = []`. ZERO leaked scratch DBs.
- Browser smoke (cold-1, warm-switch, u12-integration, u166-country-profiles,
  u07-research-lab) against staging :8131/:8001, `MACROPULSE_SMOKE_NO_CAPTURE=1`:
  **sessions_reported 5 == requested 5**, every session `passed=true`,
  consoleErrors/pageErrors/failedRequests = 0 across all five,
  `briefingGenerationTriggered=false` (Generate visible, NOT clicked → zero paid),
  239.92s wall. No screenshots/videos/traces written.
- CLI smoke (`python -m macropulse.smoke`, dev URL, read-only `SELECT 1`):
  `{'status': 'ok', 'data_mode': 'database'}` (exit 0).
- ruff (4 owned files): `check` All checks passed; `format --check` 4 files
  already formatted. Repo-wide pre-existing exclusions documented in checks.md.
- Secret scan (staged diff, real cluster passwords parsed privately): see
  checks.md — REAL_SECRET_HARD_FAIL must be 0.

### 5a. Teardown backend-reaping race (diagnosis + fix, repair attempt 1)

The first full-suite run failed with 1 test failure + 1 teardown ERROR. Root
cause was NOT a guard defect: `conftest` drops the scratch DB immediately after
`engine.dispose()`, but PostgreSQL reaps the closed client backend
ASYNCHRONOUSLY, so the guard's strict `pg_stat_activity` check transiently saw
"other backends connected" and correctly refused (`OwnershipError`). The
refused teardown leaked `suite_<pid>_2`; B's F integration test then collided
("database already exists") on that leaked name. `diag_leaks.py` confirmed the
leaked DB had 0 backends seconds later (transient race). The legacy conftest
masked this by dropping at the NEXT test's setup (a time gap), never at
teardown. Fix (contract §4 amended): `drop_database` gains optional
`drain_timeout=0.0`; when >0 it polls `pg_stat_activity` (excluding own pid)
with 0.1s sleeps against a monotonic deadline until backends drain NATURALLY or
timeout, then the SAME `OwnershipError` if any persist. It NEVER forces,
terminates, or uses `IF EXISTS`/`WITH (FORCE)`. Default 0.0 preserves the
immediate strict refusal (all 160 B tests unchanged). conftest + union callers
pass `drain_timeout=2.0`; B's two drop spies forward `**kwargs`. Post-fix: full
suite 2842 passed, ownership anchor-only.

## 6. Independent read-only review (Agent C) — verdict + disposition

Verdict: **"T1 closure sound-with-notes. No write path to an unverified
target found."** None found across: URL bypasses, identifier injection,
wrongful rollback drop, isolated_session escape, IF EXISTS/FORCE/assert
guards, legacy derivation, import side effects.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | Partial-config silent skip (1–2 of 3 env vars present → ALL DB tests skip; a typo'd gated run could go green without exercising T1) | FIXED. Contract amended: ALL THREE absent → skip; PARTIAL presence or invalid → RAISE. conftest + union rewired (main); fixture-level negatives added (B addendum) |
| 2 | `parse_target_url` caught only `ArgumentError`; raw `ValueError` (malformed port) escaped, echoing URL fragments | FIXED (A): wrap `(ArgumentError, ValueError)` → `TargetRejectedError` safe text; offline negative added (B) |
| 3 | Digest cross-type collisions: `Decimal("1.0")` ≡ `"1.0"` text, datetime ≡ ISO text | RESIDUAL (contract-inherent coercion). Cannot arise within a fixed column type; NULL/0/"" remain distinct; order stable. Rehearsal compares identical schemas/seeds, so unaffected. Documented limitation |
| 4 | Union teardown masked root cause: mid-loop create failure → drops never-created names → `errors[0]` replaces original error | FIXED (main): track `created` list; drop only successfully created names; original error propagates |
| 5 | Release-before-DROP orphan window: ownership row deleted before DROP; if DROP then fails, DB leaks and guard refuses future drops | RESIDUAL (contract-mandated order; leak only, NEVER wrong-target). Recovery: main re-registers ownership in the marker under explicit authority, then guarded drop. Documented |
| 6 | Marker spoofing residual: test role can write `db_ownership`; same-credential interlock is not a security boundary | RESIDUAL (inherent to shared test role). Cross-run refusal still holds; identity protocol (sysid + run row) is the primary boundary. Documented |

Contract ambiguities resolved: partial-presence semantics (→ raise, #1);
`db_prefix` length uncapped → full names now enforced ≤63 chars (PG
identifier limit; over-long prefixes fail closed at name validation).

## 7. Residual risks / limitations (carried to handoff)

- Digest type-coercion collisions (#3) — acceptable for loss/rebuild
  rehearsal on fixed schemas; not a general-purpose cross-type fingerprint.
- Orphan window (#5) — operational recovery procedure documented; no
  automatic cleanup by name (forbidden).
- Same-credential marker interlock (#6) — not a security boundary against
  a process holding the test credentials; the disposable cluster is
  loopback-only and run-scoped.
- `tests/test_u14_alfred_history.py:763` legacy URL remains (inert, outside
  R01 scope) — candidate for a later unit's fixture hygiene.
- Guard env absent → DB tests SKIP by design (unit tests stay runnable
  without Docker). Gated runs MUST set all three vars; partial presence
  now RAISES so a misconfigured gated run cannot pass green silently.

## 8. Preservation

No `src/` or `app/` changes; production URL resolution unchanged; no
schema migration; U16.7 features/tests untouched (releases_timeline 103
regression tests, stable cutoff labels, four date kinds, archive-only
proxies, history==chart==CSV, TSTX 16:00Z, market extension points,
widget identities/navigation/defaults/mobile/a11y). Full-suite outcome
recorded in `test-results.md`.