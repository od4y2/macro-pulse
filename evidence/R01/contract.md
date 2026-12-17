# R01 · Database Safety — frozen interface contract (main-owned)

BASE 809d8ba369dbc51396affc506c9e72c962c2954a · RUN refactor-20261217 ·
BRANCH codex/macropulse-refactor-20261217 · audit finding T1 (+ secondary:
union-reconcile independent DDL). Frozen BEFORE parallel implementation.

## Ownership (disjoint writable paths)

| Owner | Writable paths |
| --- | --- |
| Main | `tests/conftest.py`, `tests/test_u16_2_union_reconcile.py`, state/evidence/docs, Git |
| Agent A | `tests/refactor_db_guard.py` (new) |
| Agent B | `tests/test_r01_database_safety.py` (new, independent black-box) |
| Agent C | read-only review after integration (optional, justified: highest-risk safety unit) |

No other production/test path may change. `src/macropulse/db/base.py` (production
URL resolution) is UNCHANGED. No schema migration. No Git ops by workers.

## Disposable infrastructure (provisioned + verified by main, 2026-12-17)

NEW dedicated docker cluster, isolated from every pre-existing service:
container `mp-refactor-20261217-pg`, volume `mp-refactor-20261217-pgdata`,
image `postgres:16-alpine`, published ONLY on `127.0.0.1:5439` (existing
5432/5433/5434/5435 clusters untouched). Exact role pair:
`mp_refactor_admin` (superuser, maintenance) / `mp_refactor_test`
(LOGIN CREATEDB, fixtures). Marker database `mp_refactor_run` holds
`run_registry(run_id PK, system_identifier, provisioned_at, owner_note)` and
`db_ownership(dbname PK, run_id FK, created_at)`. Run row:
`run_id='refactor-20261217'`, `system_identifier` = live `pg_control_system()`
value (unique per initdb — the primary cluster identity; a name suffix or an
env var alone is NEVER proof). Pre-provisioned anchor DB
`mp_refactor_20261217_suite` (empty, owned by test role, registered).
Provisioning record (private, outside repo):
`~/.macropulse/refactor/refactor-20261217/provisioning.json`; credentials in
sibling `db.env` (0600, never printed, never committed). 16/16 boolean identity
checks passed (admin + target + marker connections).

Record schema (required keys): `run_id, client_host, client_port, server_host,
server_port, driver, admin_role, test_role, maintenance_db, marker_db,
anchor_db, db_prefix, system_identifier` (metadata extras allowed).
`client_host/client_port` = the ONLY accepted URL endpoint (127.0.0.1:5439);
`server_host/server_port` = identity observed ON the server connection
(docker reports the container endpoint); `db_prefix = "mp_refactor_20261217_"`.

## Environment (explicit; no implicit fallback, no string slicing)

- `MACROPULSE_TEST_DB_URL` — test-role URL, database = anchor (or any
  allowlisted run-scoped name). REQUIRED for DB fixtures. Skip/raise rule
  (AMENDED after C review, frozen): ALL THREE guard vars absent → fixtures
  SKIP (unit tests stay runnable); PARTIAL presence or present-but-invalid
  → RAISE (fail closed — a typo'd gated run must never go green by skipping
  all DB coverage).
- `MACROPULSE_REFACTOR_ADMIN_URL` — admin-role maintenance URL. REQUIRED.
- `MACROPULSE_REFACTOR_PROVISIONING` — path to the provisioning record. REQUIRED.
- `NEON_DATABASE_URL` / `DATABASE_URL` / `FRED_API_KEY` must be UNSET for every
  gated run. The guard NEVER reads them and NEVER imports `macropulse.db.base`.

## Module API — `tests/refactor_db_guard.py` (Agent A)

```python
class DatabaseSafetyError(RuntimeError): ...
class TargetRejectedError(DatabaseSafetyError): ...    # offline URL/config refusal
class IdentityMismatchError(DatabaseSafetyError): ...  # live server identity refusal
class OwnershipError(DatabaseSafetyError): ...         # ownership/teardown refusal

ENV_TARGET_URL = "MACROPULSE_TEST_DB_URL"
ENV_ADMIN_URL = "MACROPULSE_REFACTOR_ADMIN_URL"
ENV_PROVISIONING = "MACROPULSE_REFACTOR_PROVISIONING"
PROTECTED_DB_NAMES = frozenset({"macropulse", "macropulse_test", "staging",
    "postgres", "template0", "template1", "mp_refactor_run"})

@dataclass(frozen=True)
class ProvisioningRecord:  # fields = required record keys above (typed)

def load_provisioning(path: str | Path) -> ProvisioningRecord
def parse_target_url(url: str, record: ProvisioningRecord, *, role: str) -> URL
    # role in {"test", "admin"}; exact role pair enforced

class GuardedCluster:
    def __init__(self, target_url: str, admin_url: str, provisioning_path: str): ...
    @classmethod
    def from_env(cls) -> "GuardedCluster": ...
    @property
    def record(self) -> ProvisioningRecord: ...
    def verify(self) -> dict[str, bool]: ...
    def target_engine(self, database: str) -> Engine: ...
    def create_database(self, name: str) -> None: ...
    def drop_database(self, name: str, *, drain_timeout: float = 0.0) -> None: ...
    def owned_databases(self) -> list[str]: ...
    def database_digest(self, engine: Engine) -> dict: ...

@contextmanager
def isolated_session(engine: Engine):  # yields a Session
```

Semantics (mandatory):

1. **Offline refusal precedes any connection.** `load_provisioning`,
   `parse_target_url` and `GuardedCluster.__init__`/`from_env` create NO engine
   and open NO connection. Rejections raise the explicit exceptions above —
   never `assert` (assert-only guards are forbidden; they vanish under `-O`).
   `parse_target_url` rejects: wrong driver (only `postgresql+psycopg`), host
   not the literal `record.client_host` (`localhost`, sockets, other IPs and
   cloud aliases rejected), port ≠ `record.client_port`, ANY query parameter
   (override injection), empty password, wrong role for the URL kind, and a
   database that is protected or (for test role) lacks the `db_prefix`.
   Admin URL database must equal `maintenance_db`. ANY `make_url` parse
   failure (`ArgumentError` OR `ValueError`, e.g. malformed port) is wrapped
   in `TargetRejectedError` with safe text — never a raw exception echoing
   URL fragments (AMENDED after C review).
2. **`verify()` protocol, in order, on live connections:** (a) admin
   maintenance connection reads `inet_server_addr(), inet_server_port(),
   current_database(), current_user, session_user` and live
   `pg_control_system().system_identifier` — all must equal the record;
   (b) marker connection (test role) reads the `run_registry` row —
   `run_id` AND `system_identifier` must equal the record (stale/missing run
   row → refuse); (c) target connection (test role) reads server addr/port,
   `current_database()` == URL database, `current_user == session_user ==
   test_role`. Returns a BOOLEAN-ONLY report (no URLs, hosts, roles or
   credentials in the return value or in exception messages). Any false →
   `IdentityMismatchError` BEFORE any mutation. SELECT-only.
3. **`create_database(name)`**: requires a passed `verify()` on the instance
   (auto-running `verify()` when not yet passed is an accepted strengthening);
   `name` must fully match `^{db_prefix}[a-z0-9_]{1,40}$` AND be ≤63 characters
   total (PostgreSQL identifier limit — AMENDED after C review), not be
   protected, and NOT already exist (checked via `pg_database`; no
   `DROP IF EXISTS` startup semantics). Issues `CREATE DATABASE "<name>" OWNER <test_role>`
   (safely quoted identifier) on the admin maintenance connection, then
   registers the ownership row (test role, marker DB). If registration fails,
   the just-created DB is removed via the guarded teardown and the error
   propagates.
4. **`drop_database(name, *, drain_timeout=0.0)`**: re-validates admin server
   identity AND the ownership row for THIS run AND that no other backend is
   connected to the target (`pg_stat_activity`, excluding the guard's own
   connection). Refuses otherwise (`OwnershipError`/`IdentityMismatchError`).
   NO `IF EXISTS`, NO `WITH (FORCE)`, no cleanup by name alone, NEVER
   `pg_terminate_backend`. Deletes the ownership row, then `DROP DATABASE
   "<name>"`.
   `drain_timeout` (AMENDED after the full-suite teardown race): when > 0, if
   other backends are still connected the guard POLLS `pg_stat_activity` with
   short sleeps until they drain NATURALLY or `drain_timeout` seconds elapse;
   backends persisting at timeout → the same `OwnershipError` refusal. This
   only waits for the client-side close (already issued by the caller's
   `engine.dispose()`) to be reaped server-side; it never forces a disconnect.
   Default `0.0` preserves the immediate strict refusal (all existing tests
   unchanged). Callers (conftest/union teardown) pass `drain_timeout=2.0`.
5. **`target_engine(database)`**: allowlisted name only; URL derived from the
   ONE parsed target via `make_url(...).set(database=...)` — never string
   slicing. Caller owns disposal.
6. **`database_digest(engine)`**: `{"schema_sha256", "rows_sha256",
   "row_counts"}`. Schema digest: sorted
   `(table, column, ordinal, data_type, is_nullable, column_default)` from
   `information_schema` (public schema). Row digest: per table ordered by
   primary key, stable serialization (dates ISO, Decimal as str, None
   distinct from 0/"") — captures periods, values, provenance and missing
   reasons, not counts alone.
7. **`isolated_session(engine)`**: outer connection-level transaction; Session
   bound with `join_transaction_mode="create_savepoint"` so an inner
   `commit()` releases a savepoint only; normal exit AND exceptional exit
   close the session and ROLL BACK the outer transaction (interrupted cleanup
   safe). A failed setup inside the body leaves the next session clean.
8. **Purity**: module import has no side effects (no env reads, no engine, no
   network at import); no import of `macropulse.db.base`, Streamlit or app
   code. `sqlalchemy.create_engine` is imported at module level (patchable
   spy surface for Agent B).

## Integration contract (main-owned files, frozen for Agent B's black-box tests)

- `tests/conftest.py`: import-time side-effect free (no env resolution, no
  connection at collection). `session` fixture: ALL THREE env vars absent →
  `pytest.skip`; PARTIAL presence or invalid config → RAISE (never skips);
  `verify()`; unreachable server (`OSError`/`SQLAlchemyError`) → skip;
  identity mismatch → RAISE. Per test: fresh run-scoped DB
  `{db_prefix}suite_{pid}_{n}` created via guard, `Base.metadata.create_all`,
  sessionmaker as before; teardown closes/disposes then guarded
  `drop_database(name, drain_timeout=2.0)` (tolerates the transient
  server-side backend-reaping race after `engine.dispose()`; legacy dropped
  at the NEXT test's setup, masking the race — R01 drops immediately at
  teardown). `seeded` fixture content unchanged.
- `tests/test_u16_2_union_reconcile.py`: session-scoped `_engines` uses the
  same guard and the same ALL-absent-skip / PARTIAL-or-invalid-raise rule;
  names `{db_prefix}u162_{pid}_{src_a|src_b|target}`; no
  `DEFAULT_DATABASE_URL` derivation, no `DROP IF EXISTS`, no `WITH (FORCE)`;
  fixture-only `ALTER ... DROP NOT NULL` and per-test `TRUNCATE` remain INSIDE
  verified owned disposable DBs. Teardown drops ONLY successfully created
  names (AMENDED after C review — a mid-loop create failure must not mask
  the root cause with teardown refusals for never-created names) via
  `drop_database(name, drain_timeout=2.0)`. All existing test assertions
  unchanged.
- Sentinel (`tests/test_u16_2_db_sentinel.py`, sqlite tmp_path) and
  `tests/test_api_service.py` (unreachable localhost:1) are untouched.

## Verification gates (Tier 1 → Tier 2)

Negative guard tests FIRST (B), before any legacy DB fixture runs. Then
focused legacy DB tests, then ONE full pytest on final code with the guarded
env (mandatory for R01), 5 browser scenarios
(cold-1, warm-switch, u12-integration, u166-country-profiles, u07-research-lab),
ruff, CLI smoke, secret scan, Git checkpoint per GIT_CHECKPOINT.md.
Evidence: `evidence/R01/guard-matrix.md` (test IDs, measured outcomes, risks).
