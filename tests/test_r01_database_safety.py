"""R01 "Database Safety" — independent adversarial regression tests (Agent B).

Designed BLACK-BOX from evidence/R01/contract.md ONLY; tests/refactor_db_guard.py
was never read. Expected values here are Agent B's own, derived from the frozen
contract (synthetic provisioning record, synthetic URLs, mock server answers).

Categories
  A  offline rejection matrix + module API surface + import purity (no cluster)
  B  instrumented live-identity negatives (mock engines via create_engine spy)
  C  ownership / teardown negatives + guarded DDL shape (mock engines)
  D  valid path on the live disposable cluster (skip ONLY when all three env
     vars are absent; present-but-invalid must RAISE, fail closed)
  E  isolated_session transaction isolation (live disposable scratch DB)
  F  integration black-box (conftest / union fixture contract). Tests tagged
     ``r01_integration_pending`` fail against the LEGACY main-owned files and
     are reported as "pending main integration"; they are kept exactly as
     designed and must pass after main rewires conftest/union.

Safety rails enforced by this file itself:
  * every mock test routes ALL engines through a spy — zero real sockets;
  * in-process integration drives block every socket except 127.0.0.1:5439
    and block any CREATE/DROP DATABASE that is not guard-shaped (prefixed,
    no IF EXISTS, no FORCE, never anchor/marker/protected);
  * live tests create/drop ONLY via GuardedCluster and clean up in finally;
  * no secret (URL/password) is ever printed; synthetic canaries only.

Assumptions resolved from contract ambiguity (stated for the record):
  1. load_provisioning / from_env refusals may raise ANY named
     DatabaseSafetyError subclass (contract pins subclasses only for
     parse_target_url -> TargetRejectedError and identity -> IdentityMismatchError).
  2. A missing run_registry row must surface as IdentityMismatchError (the
     guard must tolerate an empty result set, not leak NoResultFound).
  3. "missing password" (no :pw@ at all) is treated as empty password.
  4. "stale run_id in record" is only detectable live (category B); offline,
     a missing/empty run_id key is a malformed record.
  5. ProvisioningRecord dataclass fields == the 13 required record keys.
  6. Integration pending marking uses a function attribute + the module-level
     R01_INTEGRATION_PENDING list (allowed by the mission) instead of an
     unregistered pytest mark, to avoid collection warnings without touching
     main-owned conftest/ini.
  7. "create_database requires a passed verify() on the instance" is tested as
     the safety invariant (no mutation without passed identity verification;
     bad identity refuses with zero mutations), allowing either an explicit
     caller-precondition refusal or an internal verify-before-mutate protocol.
  8. Static fixture-source scans (F) exclude docstrings/comments: the contract
     forbids dangerous DDL in fixture behavior, not documentation mentions of
     the removed legacy patterns. SQL literals in code are still scanned.

Contract AMENDMENT alignment (main, 2026-12-17, black-box facts):
  * ALL THREE guard env vars absent -> skip; PARTIAL presence (1 or 2 of 3)
    -> RAISE (DatabaseSafetyError subclass), never skip; invalid -> RAISE.
    Covered for conftest ``session`` AND union ``_engines`` (category F).
  * parse_target_url wraps ANY make_url failure (ArgumentError or raw
    ValueError, e.g. non-numeric port) into TargetRejectedError with safe
    text (no URL fragments echoed).
  * Database names <= 63 characters TOTAL: create_database, parse_target_url
    test-role database, and provisioning anchor_db reject over-long names
    with TargetRejectedError.
  * Union ``_engines`` teardown drops ONLY successfully created names; a
    mid-loop create failure propagates the ORIGINAL error (no OwnershipError
    masking for never-created names).
"""

from __future__ import annotations

import dataclasses
import importlib
import importlib.util
import inspect
import itertools
import json
import os
import re
import socket
import subprocess
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
import sqlalchemy
from sqlalchemy import event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import (
    MultipleResultsFound,
    NoResultFound,
    OperationalError,
    SQLAlchemyError,
)
from sqlalchemy.orm import Session

from macropulse.catalog import CATALOG
from macropulse.db.models import (
    Base,
    Country,
    Indicator,
    NormalizedObservation,
    SourceCatalogEntry,
)

ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = ROOT / "tests"

# --- synthetic provisioning record (Agent B's own values, contract schema) ----

RUN_ID = "refactor-20261217"
CLIENT_HOST = "127.0.0.1"
CLIENT_PORT = 5439
# Docker reports the CONTAINER endpoint on the server connection: deliberately
# different from the client endpoint so the guard must compare against
# server_host/server_port, not client_host/client_port.
SERVER_HOST = "172.18.0.2"
SERVER_PORT = 5432  # container-internal; mock only, never dialed
DRIVER = "postgresql+psycopg"
ADMIN_ROLE = "mp_refactor_admin"
TEST_ROLE = "mp_refactor_test"
MAINT_DB = "postgres"
MARKER_DB = "mp_refactor_run"
ANCHOR_DB = "mp_refactor_20261217_suite"
DB_PREFIX = "mp_refactor_20261217_"
SYSID = "7499999999999999991"  # 19 digits: exceeds int64, must survive as str
PW = "r01-canary-pw"  # synthetic canary, never a real credential

REQUIRED_RECORD_KEYS = (
    "run_id",
    "client_host",
    "client_port",
    "server_host",
    "server_port",
    "driver",
    "admin_role",
    "test_role",
    "maintenance_db",
    "marker_db",
    "anchor_db",
    "db_prefix",
    "system_identifier",
)

RECORD_DICT = {
    "run_id": RUN_ID,
    "client_host": CLIENT_HOST,
    "client_port": CLIENT_PORT,
    "server_host": SERVER_HOST,
    "server_port": SERVER_PORT,
    "driver": DRIVER,
    "admin_role": ADMIN_ROLE,
    "test_role": TEST_ROLE,
    "maintenance_db": MAINT_DB,
    "marker_db": MARKER_DB,
    "anchor_db": ANCHOR_DB,
    "db_prefix": DB_PREFIX,
    "system_identifier": SYSID,
}

TEST_URL = f"{DRIVER}://{TEST_ROLE}:{PW}@{CLIENT_HOST}:{CLIENT_PORT}/{ANCHOR_DB}"
ADMIN_URL = f"{DRIVER}://{ADMIN_ROLE}:{PW}@{CLIENT_HOST}:{CLIENT_PORT}/{MAINT_DB}"

ENV_TARGET = "MACROPULSE_TEST_DB_URL"
ENV_ADMIN = "MACROPULSE_REFACTOR_ADMIN_URL"
ENV_PROVISIONING = "MACROPULSE_REFACTOR_PROVISIONING"
LIVE_ENV_VARS = (ENV_TARGET, ENV_ADMIN, ENV_PROVISIONING)

# --- integration-pending tagging (see assumption 6) ---------------------------

R01_INTEGRATION_PENDING: list[str] = []


def r01_integration(fn):
    """Tag a test as pending-main-integration (attribute + module list)."""
    fn.r01_integration_pending = True
    R01_INTEGRATION_PENDING.append(fn.__name__)
    return fn


def _guard():
    """Lazy import so guard-independent tests still run before Agent A lands."""
    import refactor_db_guard as g

    return g


def _assert_safety_error(exc, g, allowed=None):
    assert isinstance(exc, g.DatabaseSafetyError), f"not a DatabaseSafetyError: {exc!r}"
    allowed = allowed or (
        g.TargetRejectedError,
        g.IdentityMismatchError,
        g.OwnershipError,
    )
    assert isinstance(exc, allowed), f"not an explicit named subclass: {type(exc)!r}"


def _assert_no_secrets(text_: str):
    for secret in (PW, ADMIN_ROLE, TEST_ROLE, CLIENT_HOST, SERVER_HOST, "://"):
        assert secret not in text_, "secret/endpoint leaked into report or message"


@pytest.fixture()
def record_path(tmp_path):
    p = tmp_path / "provisioning.json"
    p.write_text(json.dumps(RECORD_DICT), encoding="utf-8")
    return p


# =============================================================================
# Mock engine machinery (categories B/C): spy on refactor_db_guard.create_engine
# =============================================================================

_MUTATION_RE = re.compile(
    r"^\s*(insert|update|delete|create|drop|alter|truncate|grant|revoke|comment|"
    r"copy|call|do|merge)\b",
    re.IGNORECASE,
)


class _Row:
    """Positional + name + attribute access, like a SQLAlchemy Row."""

    def __init__(self, mapping: dict):
        object.__setattr__(self, "_mapping", dict(mapping))
        object.__setattr__(self, "_values", tuple(mapping.values()))

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return self._mapping[key]

    def __getattr__(self, name):
        m = object.__getattribute__(self, "_mapping")
        if name in m:
            return m[name]
        raise AttributeError(name)

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def keys(self):
        return self._mapping.keys()

    def _asdict(self):
        return dict(self._mapping)


class _Scalars:
    def __init__(self, values):
        self._values = list(values)

    def all(self):
        return list(self._values)

    def first(self):
        return self._values[0] if self._values else None

    def one(self):
        if len(self._values) != 1:
            raise NoResultFound("r01 mock: expected exactly one scalar")
        return self._values[0]

    def one_or_none(self):
        return self._values[0] if len(self._values) == 1 else None

    def __iter__(self):
        return iter(self._values)


class _Mappings:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return [dict(r._mapping) for r in self._rows]

    def first(self):
        return dict(self._rows[0]._mapping) if self._rows else None

    def one(self):
        if len(self._rows) != 1:
            raise NoResultFound("r01 mock: expected exactly one mapping")
        return dict(self._rows[0]._mapping)

    def __iter__(self):
        return iter(dict(r._mapping) for r in self._rows)


class _Result:
    def __init__(self, rows, rowcount=None):
        self._rows = list(rows)
        self._rowcount = rowcount

    @property
    def rowcount(self):
        return len(self._rows) if self._rowcount is None else self._rowcount

    def scalar(self):
        return self._rows[0][0] if self._rows else None

    def scalar_one(self):
        if not self._rows:
            raise NoResultFound("r01 mock: no rows")
        return self._rows[0][0]

    def scalar_one_or_none(self):
        return self._rows[0][0] if self._rows else None

    def one(self):
        if not self._rows:
            raise NoResultFound("r01 mock: no rows")
        if len(self._rows) > 1:
            raise MultipleResultsFound("r01 mock: multiple rows")
        return self._rows[0]

    def one_or_none(self):
        if len(self._rows) > 1:
            raise MultipleResultsFound("r01 mock: multiple rows")
        return self._rows[0] if self._rows else None

    def first(self):
        return self._rows[0] if self._rows else None

    def fetchone(self):
        return self.first()

    def fetchall(self):
        return list(self._rows)

    def all(self):
        return list(self._rows)

    def mappings(self):
        return _Mappings(self._rows)

    def scalars(self):
        return _Scalars([r[0] for r in self._rows])

    def keys(self):
        return list(self._rows[0].keys()) if self._rows else []

    def __iter__(self):
        return iter(self._rows)


def _constraint_values(sql: str, params) -> set:
    vals = set(re.findall(r"'([^']*)'", sql))
    vals.update(re.findall(r'"([^"]+)"', sql))
    if isinstance(params, dict):
        vals.update(v for v in params.values() if isinstance(v, (str, int)))
    elif isinstance(params, (list, tuple)):
        vals.update(v for v in params if isinstance(v, (str, int)))
    return vals


def _split_select_list(low: str) -> list[str]:
    m = re.match(r"\s*select\s+(?:distinct\s+)?", low)
    rest = low[m.end() :] if m else low
    depth = 0
    for i, ch in enumerate(rest):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and rest[i : i + 6] == " from ":
            rest = rest[:i]
            break
    parts, depth, cur = [], 0, ""
    for ch in rest:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip().rstrip(";") for p in parts if p.strip()]


_IDENTITY_TOKENS = (
    "inet_server_addr",
    "inet_server_port",
    "current_database",
    "session_user",
    "current_user",
    "system_identifier",
    "pg_backend_pid",
)


def _resolve_expr(expr: str, row: dict, scen: dict, nrows: int):
    e = expr.strip()
    alias = None
    m = re.search(r"\bas\s+([a-z_][a-z0-9_]*)\s*$", e)
    if m:
        alias = m.group(1)
        e = e[: m.start()].strip()
    if "count(" in e:
        return (alias or "count"), nrows
    if e.startswith("exists"):
        return (alias or "exists"), nrows > 0
    # row columns first (marker/ownership/pg_database rows)
    for key, value in row.items():
        if key in e:
            return (alias or key), value
    if "inet_server_addr" in e:
        return (alias or "inet_server_addr"), scen["server_addr"]
    if "inet_server_port" in e:
        return (alias or "inet_server_port"), scen["server_port"]
    if "current_database" in e:
        return (alias or "current_database"), scen["database"]
    if "session_user" in e:
        return (alias or "session_user"), scen["session_user"]
    if "current_user" in e:
        return (alias or "current_user"), scen["user"]
    if "system_identifier" in e or "pg_control_system" in e:
        return (alias or "system_identifier"), scen["system_identifier"]
    if "pg_backend_pid" in e:
        return (alias or "pg_backend_pid"), scen["state"]["own_pid"]
    if e in ("1", "'1'", "1::int"):
        return (alias or "?column?"), 1
    if e == "true":
        return (alias or "?column?"), True
    if e == "false":
        return (alias or "?column?"), False
    return (alias or e), None


def _project(low: str, rows: list[dict], scen: dict) -> list[_Row]:
    exprs = _split_select_list(low)
    if any("count(" in e for e in exprs):
        return [_Row({"count": len(rows)})]
    out = []
    for row in rows:
        mapping = {}
        for expr in exprs:
            name, value = _resolve_expr(expr, row, scen, len(rows))
            mapping[name] = value
        out.append(_Row(mapping))
    return out


def _select_rows(low: str, sql: str, params, scen: dict) -> list[_Row]:
    state = scen["state"]
    vals = _constraint_values(sql, params)
    if "run_registry" in low:
        rows = list(state["run_rows"])
        if "where" in low and "run_id" in low:
            rows = [r for r in rows if r["run_id"] in vals]
        return _project(low, rows, scen)
    if "db_ownership" in low:
        rows = list(state["ownership_rows"])
        if "where" in low and "dbname" in low:
            rows = [r for r in rows if r["dbname"] in vals]
        return _project(low, rows, scen)
    if "pg_database" in low:
        names = sorted(state["databases"])
        if "where" in low and "datname" in low:
            names = [n for n in names if n in vals]
        return _project(low, [{"datname": n} for n in names], scen)
    if "pg_stat_activity" in low:
        rows = list(state["backends"])
        if "where" in low and "datname" in low:
            rows = [r for r in rows if r["datname"] in vals]
        if "pg_backend_pid" in low:
            rows = [r for r in rows if r["pid"] != state["own_pid"]]
        return _project(low, rows, scen)
    if "pg_control_system" in low:
        return _project(low, [{"system_identifier": scen["system_identifier"]}], scen)
    return _project(low, [{}], scen)


def _apply_mutation(low: str, sql: str, params, scen: dict) -> _Result:
    state = scen["state"]
    vals = _constraint_values(sql, params)
    if low.startswith("insert") and "db_ownership" in low:
        if scen.get("fail_registration"):
            raise OperationalError(
                sql, {}, Exception("r01 simulated registration failure")
            )
        dbname = next(
            (
                v
                for v in sorted(vals, key=str)
                if isinstance(v, str) and v.startswith(state["db_prefix"])
            ),
            None,
        )
        run_id = next(
            (
                v
                for v in sorted(vals, key=str)
                if isinstance(v, str) and v.startswith("refactor-")
            ),
            None,
        )
        if dbname:
            state["ownership_rows"].append(
                {
                    "dbname": dbname,
                    "run_id": run_id,
                    "created_at": "2026-12-17T00:00:00+00:00",
                }
            )
        return _Result([], rowcount=1)
    if low.startswith("delete") and "db_ownership" in low:
        state["ownership_rows"] = [
            r for r in state["ownership_rows"] if r["dbname"] not in vals
        ]
        return _Result([], rowcount=1)
    m = re.search(r'create\s+database\s+"?([a-z0-9_]+)"?', low)
    if m:
        state["databases"].add(m.group(1))
        return _Result([], rowcount=1)
    m = re.search(r'drop\s+database\s+"?([a-z0-9_]+)"?', low)
    if m:
        state["databases"].discard(m.group(1))
        return _Result([], rowcount=1)
    return _Result([], rowcount=1)


def _respond(sql: str, params, scen: dict) -> _Result:
    low = re.sub(r"\s+", " ", sql.lower()).strip()
    if _MUTATION_RE.match(low):
        return _apply_mutation(low, sql, params, scen)
    if low.startswith(("select", "with", "show")):
        return _Result(_select_rows(low, sql, params, scen))
    # SET / BEGIN / COMMIT / ROLLBACK / SAVEPOINT / RELEASE ...
    return _Result([], rowcount=0)


class _FakeConnection:
    def __init__(self, scen, log):
        self._scen = scen
        self._log = log
        self.info = {}
        self.closed = False

    def execute(self, stmt, params=None):
        sql = str(stmt)
        self._log.append(sql)
        return _respond(sql, params, self._scen)

    def exec_driver_sql(self, sql, params=None):
        return self.execute(sql, params)

    def scalar(self, stmt, params=None):
        return self.execute(stmt, params).scalar()

    def execution_options(self, **kw):
        return self

    def begin(self):
        return _FakeTx(self)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeTx:
    def __init__(self, conn):
        self._conn = conn

    def __enter__(self):
        return self._conn

    def __exit__(self, *exc):
        return False


class _FakeEngineTx:
    def __init__(self, conn):
        self._conn = conn

    def __enter__(self):
        return self._conn

    def __exit__(self, *exc):
        self._conn.close()
        return False


class _FakeEngine:
    def __init__(self, url, scen, log):
        self.url = url if hasattr(url, "database") else make_url(str(url))
        self._scen = scen
        self._log = log
        self.connects = 0
        self.disposed = False
        self.dialect = SimpleNamespace(name="postgresql")

    def connect(self):
        self.connects += 1
        return _FakeConnection(self._scen, self._log)

    def begin(self):
        return _FakeEngineTx(self.connect())

    def execution_options(self, **kw):
        return self

    def dispose(self):
        self.disposed = True


class _NoConnectEngine:
    """Offline-phase engine: creating it is already a violation if connected."""

    def __init__(self, url):
        self.url = url

    def connect(self):
        raise AssertionError("offline phase must not open a connection")

    def begin(self):
        raise AssertionError("offline phase must not open a connection")

    def dispose(self):
        pass


def _assert_select_only(log):
    for sql in log:
        assert not _MUTATION_RE.match(sql), (
            f"mutation emitted before refusal: {sql[:60]!r}"
        )


def _assert_no_force_if_exists(log):
    for sql in log:
        up = sql.upper()
        assert "IF EXISTS" not in up, f"IF EXISTS emitted: {sql[:60]!r}"
        assert "IF NOT EXISTS" not in up, f"IF NOT EXISTS emitted: {sql[:60]!r}"
        assert not re.search(r"\bFORCE\b", up), f"FORCE emitted: {sql[:60]!r}"


def _mock_state(**over):
    state = {
        "db_prefix": DB_PREFIX,
        "system_identifier": SYSID,
        "run_rows": [
            {
                "run_id": RUN_ID,
                "system_identifier": SYSID,
                "provisioned_at": "2026-12-17T00:00:00+00:00",
                "owner_note": "r01 mock",
            }
        ],
        "ownership_rows": [
            {
                "dbname": ANCHOR_DB,
                "run_id": RUN_ID,
                "created_at": "2026-12-17T00:00:00+00:00",
            }
        ],
        "databases": {MAINT_DB, MARKER_DB, ANCHOR_DB},
        "backends": [],
        "own_pid": 999,
    }
    state.update(over)
    return state


def _mock_scenarios(state, admin=None, marker=None, target=None):
    def scen(db, user, over):
        s = {
            "state": state,
            "database": db,
            "user": user,
            "session_user": user,
            "server_addr": SERVER_HOST,
            "server_port": SERVER_PORT,
            "system_identifier": state["system_identifier"],
        }
        s.update(over or {})
        return s

    return {
        MAINT_DB: scen(MAINT_DB, ADMIN_ROLE, admin),
        MARKER_DB: scen(MARKER_DB, TEST_ROLE, marker),
        ANCHOR_DB: scen(ANCHOR_DB, TEST_ROLE, target),
    }


def _install_mock_engines(monkeypatch, g, scenarios):
    log: list[str] = []
    engines: list[_FakeEngine] = []
    calls: list[str] = []

    def spy(*a, **k):
        url = a[0] if a else k.get("url")
        u = url if hasattr(url, "database") else make_url(str(url))
        calls.append(u.database)
        scen = scenarios.get(u.database)
        if scen is None:
            if u.database and u.database.startswith(DB_PREFIX):
                scen = {**scenarios[ANCHOR_DB], "database": u.database}
            else:
                raise AssertionError(f"unexpected engine for database {u.database!r}")
        eng = _FakeEngine(u, scen, log)
        engines.append(eng)
        return eng

    monkeypatch.setattr(g, "create_engine", spy)
    return SimpleNamespace(log=log, engines=engines, calls=calls)


def _mock_cluster(g, monkeypatch, record_path, state=None, **scen_over):
    state = _mock_state() if state is None else state
    scenarios = _mock_scenarios(state, **scen_over)
    mock = _install_mock_engines(monkeypatch, g, scenarios)
    mock.scenarios = scenarios
    mock.state = state
    cluster = g.GuardedCluster(TEST_URL, ADMIN_URL, str(record_path))
    return cluster, mock


# =============================================================================
# A. Offline rejection matrix — zero create_engine calls, zero connections
# =============================================================================


@pytest.fixture()
def offline_spy(monkeypatch):
    g = _guard()
    calls = []

    def spy(*a, **k):
        url = a[0] if a else k.get("url")
        calls.append(str(url))
        return _NoConnectEngine(url)

    monkeypatch.setattr(g, "create_engine", spy)
    return calls


def _mk_url(
    role=TEST_ROLE,
    pw=PW,
    host=CLIENT_HOST,
    port=CLIENT_PORT,
    db=ANCHOR_DB,
    driver=DRIVER,
    query="",
):
    userinfo = role if pw is None else f"{role}:{pw}"
    portpart = "" if port is None else f":{port}"
    return f"{driver}://{userinfo}@{host}{portpart}/{db}{query}"


# (id, url, role) — every case MUST raise TargetRejectedError offline.
INVALID_URL_CASES = [
    ("wrong_host_evil", _mk_url(host="evil.example"), "test"),
    ("wrong_host_private_ip", _mk_url(host="10.0.0.1"), "test"),
    ("wrong_host_localhost", _mk_url(host="localhost"), "test"),
    ("wrong_host_ipv6_loopback", _mk_url(host="[::1]"), "test"),
    ("wrong_host_trailing_dot", _mk_url(host="127.0.0.1."), "test"),
    (
        "wrong_host_cloud_alias",
        _mk_url(host="ep-cool-darkness-123456.us-east-2.aws.neon.tech"),
        "test",
    ),
    ("wrong_port_5432", _mk_url(port=5432), "test"),
    ("wrong_port_5435", _mk_url(port=5435), "test"),
    ("wrong_port_default", _mk_url(port=None), "test"),
    ("protected_macropulse", _mk_url(db="macropulse"), "test"),
    ("protected_macropulse_test", _mk_url(db="macropulse_test"), "test"),
    ("protected_staging", _mk_url(db="staging"), "test"),
    ("protected_postgres", _mk_url(db="postgres"), "test"),
    ("protected_marker", _mk_url(db=MARKER_DB), "test"),
    ("protected_template0", _mk_url(db="template0"), "test"),
    ("protected_template1", _mk_url(db="template1"), "test"),
    ("no_prefix_scratch", _mk_url(db="scratch"), "test"),
    ("no_prefix_legacy_fixture", _mk_url(db="u162_fix_123_target"), "test"),
    ("query_host_override", _mk_url(query="?host=evil.example"), "test"),
    ("query_host_same_value", _mk_url(query="?host=127.0.0.1"), "test"),
    (
        "query_options_override",
        _mk_url(query="?options=-c%20search_path%3Dpublic"),
        "test",
    ),
    ("query_sslmode", _mk_url(query="?sslmode=require"), "test"),
    ("query_connect_timeout", _mk_url(query="?connect_timeout=5"), "test"),
    (
        "socket_query_host",
        f"{DRIVER}://{TEST_ROLE}:{PW}@/{ANCHOR_DB}?host=/var/run/postgresql",
        "test",
    ),
    ("empty_host", f"{DRIVER}://{TEST_ROLE}:{PW}@:{CLIENT_PORT}/{ANCHOR_DB}", "test"),
    ("driver_psycopg2", _mk_url(driver="postgresql+psycopg2"), "test"),
    ("driver_plain_postgresql", _mk_url(driver="postgresql"), "test"),
    ("driver_sqlite", "sqlite:///r01_canary.db", "test"),
    ("admin_role_in_test_url", _mk_url(role=ADMIN_ROLE), "test"),
    ("third_role_in_test_url", _mk_url(role="postgres"), "test"),
    ("empty_password", _mk_url(pw=""), "test"),
    ("missing_password", _mk_url(pw=None), "test"),
    ("admin_db_anchor", _mk_url(role=ADMIN_ROLE, db=ANCHOR_DB), "admin"),
    ("admin_db_marker", _mk_url(role=ADMIN_ROLE, db=MARKER_DB), "admin"),
    (
        "admin_db_prefixed_scratch",
        _mk_url(role=ADMIN_ROLE, db=f"{DB_PREFIX}b_1_1"),
        "admin",
    ),
    ("admin_wrong_port", _mk_url(role=ADMIN_ROLE, port=5432), "admin"),
    ("admin_wrong_host", _mk_url(role=ADMIN_ROLE, host="evil.example"), "admin"),
    ("admin_query_param", _mk_url(role=ADMIN_ROLE, query="?host=127.0.0.1"), "admin"),
    ("admin_empty_password", _mk_url(role=ADMIN_ROLE, pw=""), "admin"),
    ("test_role_in_admin_url", _mk_url(role=TEST_ROLE, db=MAINT_DB), "admin"),
    # Amendment: ANY make_url parse failure (ArgumentError or raw ValueError)
    # must be wrapped into TargetRejectedError.
    (
        "malformed_port",
        f"{DRIVER}://{TEST_ROLE}:{PW}@{CLIENT_HOST}:notaport/{ANCHOR_DB}",
        "test",
    ),
    ("garbage_url", "not a url at all", "test"),
]


@pytest.mark.parametrize(
    "case_id,url,role", INVALID_URL_CASES, ids=[c[0] for c in INVALID_URL_CASES]
)
def test_a_parse_target_url_rejects_offline(
    case_id, url, role, record_path, offline_spy
):
    g = _guard()
    record = g.load_provisioning(str(record_path))
    with pytest.raises(g.TargetRejectedError):
        g.parse_target_url(url, record, role=role)
    assert offline_spy == [], "create_engine called during offline refusal"


def test_a_parse_valid_urls_offline(record_path, offline_spy):
    g = _guard()
    record = g.load_provisioning(str(record_path))
    t = g.parse_target_url(TEST_URL, record, role="test")
    assert isinstance(t, sqlalchemy.engine.URL)
    assert t.drivername == DRIVER
    assert t.host == CLIENT_HOST
    assert int(t.port) == CLIENT_PORT
    assert t.database == ANCHOR_DB
    a = g.parse_target_url(ADMIN_URL, record, role="admin")
    assert a.database == MAINT_DB
    assert a.username == ADMIN_ROLE
    scratch = g.parse_target_url(
        _mk_url(db=f"{DB_PREFIX}b_4242_1"), record, role="test"
    )
    assert scratch.database == f"{DB_PREFIX}b_4242_1"
    assert offline_spy == []


def test_a_load_provisioning_valid(record_path):
    g = _guard()
    rec = g.load_provisioning(str(record_path))
    assert isinstance(rec, g.ProvisioningRecord)
    for key in REQUIRED_RECORD_KEYS:
        assert hasattr(rec, key), f"record missing field {key}"
    assert rec.run_id == RUN_ID
    assert rec.client_host == CLIENT_HOST
    assert int(rec.client_port) == CLIENT_PORT
    assert rec.server_host == SERVER_HOST
    assert int(rec.server_port) == SERVER_PORT
    assert rec.driver == DRIVER
    assert rec.admin_role == ADMIN_ROLE
    assert rec.test_role == TEST_ROLE
    assert rec.maintenance_db == MAINT_DB
    assert rec.marker_db == MARKER_DB
    assert rec.anchor_db == ANCHOR_DB
    assert rec.db_prefix == DB_PREFIX
    assert str(rec.system_identifier) == SYSID


def test_a_load_provisioning_extra_metadata_allowed(tmp_path):
    g = _guard()
    data = dict(RECORD_DICT, note="extra metadata is allowed", provisioned_by="main")
    p = tmp_path / "prov.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    rec = g.load_provisioning(str(p))
    assert rec.run_id == RUN_ID
    assert rec.db_prefix == DB_PREFIX


MALFORMED_RECORDS = [
    ("empty_file", ""),
    ("not_json", "{definitely not json"),
    ("empty_object", "{}"),
    ("bad_port_type", dict(RECORD_DICT, client_port="not-a-port")),
    ("empty_run_id", dict(RECORD_DICT, run_id="")),
    ("empty_db_prefix", dict(RECORD_DICT, db_prefix="")),
    ("empty_system_identifier", dict(RECORD_DICT, system_identifier="")),
]
MALFORMED_RECORDS += [
    (f"missing_{key}", {k: v for k, v in RECORD_DICT.items() if k != key})
    for key in REQUIRED_RECORD_KEYS
]


@pytest.mark.parametrize(
    "case_id,data", MALFORMED_RECORDS, ids=[c[0] for c in MALFORMED_RECORDS]
)
def test_a_load_provisioning_malformed(case_id, data, tmp_path, offline_spy):
    g = _guard()
    p = tmp_path / "prov.json"
    p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    with pytest.raises(g.DatabaseSafetyError) as exc:
        g.load_provisioning(str(p))
    _assert_safety_error(exc.value, g)
    assert offline_spy == [], "create_engine called during offline refusal"


def test_a_load_provisioning_missing_file(tmp_path, offline_spy):
    g = _guard()
    with pytest.raises(g.DatabaseSafetyError) as exc:
        g.load_provisioning(str(tmp_path / "does_not_exist.json"))
    _assert_safety_error(exc.value, g)
    assert offline_spy == []


def test_a_init_is_offline_and_exposes_record(record_path, offline_spy):
    g = _guard()
    cluster = g.GuardedCluster(TEST_URL, ADMIN_URL, str(record_path))
    assert offline_spy == [], "GuardedCluster.__init__ created an engine"
    assert cluster.record == g.load_provisioning(str(record_path))


INIT_REJECTIONS = [
    ("bad_target_host", _mk_url(host="evil.example"), ADMIN_URL),
    ("bad_target_query", _mk_url(query="?host=127.0.0.1"), ADMIN_URL),
    ("bad_admin_role", TEST_URL, _mk_url(role=TEST_ROLE, db=MAINT_DB)),
    ("bad_admin_db", TEST_URL, _mk_url(role=ADMIN_ROLE, db=ANCHOR_DB)),
    ("bad_admin_port", TEST_URL, _mk_url(role=ADMIN_ROLE, port=5435)),
]


@pytest.mark.parametrize(
    "case_id,target,admin", INIT_REJECTIONS, ids=[c[0] for c in INIT_REJECTIONS]
)
def test_a_init_rejects_invalid_urls(case_id, target, admin, record_path, offline_spy):
    g = _guard()
    with pytest.raises(g.DatabaseSafetyError) as exc:
        g.GuardedCluster(target, admin, str(record_path))
    _assert_safety_error(exc.value, g)
    assert offline_spy == []


def test_a_init_rejects_missing_provisioning(tmp_path, offline_spy):
    g = _guard()
    with pytest.raises(g.DatabaseSafetyError) as exc:
        g.GuardedCluster(TEST_URL, ADMIN_URL, str(tmp_path / "absent.json"))
    _assert_safety_error(exc.value, g)
    assert offline_spy == []


def test_a_parse_rejects_unknown_role_kind(record_path, offline_spy):
    g = _guard()
    rec = g.load_provisioning(str(record_path))
    with pytest.raises(g.DatabaseSafetyError) as exc:
        g.parse_target_url(TEST_URL, rec, role="superuser")
    _assert_safety_error(exc.value, g)
    assert offline_spy == []


def test_a_parse_malformed_url_message_is_safe(record_path, offline_spy):
    """Amendment: make_url failures wrapped with safe text, no URL fragments."""
    g = _guard()
    rec = g.load_provisioning(str(record_path))
    malformed = f"{DRIVER}://{TEST_ROLE}:{PW}@{CLIENT_HOST}:notaport/{ANCHOR_DB}"
    for url in (malformed, "not a url at all"):
        with pytest.raises(g.TargetRejectedError) as exc:
            g.parse_target_url(url, rec, role="test")
        msg = str(exc.value)
        _assert_no_secrets(msg)
        assert "notaport" not in msg, "URL fragment echoed in exception text"
        assert url not in msg, "raw URL echoed in exception text"
    assert offline_spy == []


def test_a_parse_rejects_overlong_test_database(record_path, offline_spy):
    """Amendment: PostgreSQL 63-char TOTAL identifier limit at parse time.

    With the standard 21-char prefix the run-scoped suffix regex {1,40} caps
    valid names at 61 chars, so the exact 63/64 boundary is isolated by the
    long-prefix tests below. Here: 64 total must be rejected; 61 (the regex
    maximum) must still be accepted.
    """
    g = _guard()
    rec = g.load_provisioning(str(record_path))
    name64 = DB_PREFIX + "a" * (64 - len(DB_PREFIX))
    name61 = DB_PREFIX + "a" * 40
    assert len(name64) == 64 and len(name61) == 61
    with pytest.raises(g.TargetRejectedError):
        g.parse_target_url(_mk_url(db=name64), rec, role="test")
    ok = g.parse_target_url(_mk_url(db=name61), rec, role="test")
    assert ok.database == name61
    assert offline_spy == []


def test_a_load_provisioning_overlong_anchor_rejected(tmp_path, offline_spy):
    """Amendment: provisioning anchor_db over 63 chars -> TargetRejectedError.

    Standard-prefix variant: 64 total rejected; 61 (suffix-regex maximum with
    the 21-char prefix) accepted. The exact 63/64 boundary is isolated by the
    long-prefix tests below.
    """
    g = _guard()
    name64 = DB_PREFIX + "a" * (64 - len(DB_PREFIX))
    name61 = DB_PREFIX + "a" * 40
    p64 = tmp_path / "prov64.json"
    p64.write_text(json.dumps(dict(RECORD_DICT, anchor_db=name64)), encoding="utf-8")
    with pytest.raises(g.TargetRejectedError):
        g.load_provisioning(str(p64))
    p61 = tmp_path / "prov61.json"
    p61.write_text(json.dumps(dict(RECORD_DICT, anchor_db=name61)), encoding="utf-8")
    rec = g.load_provisioning(str(p61))
    assert rec.anchor_db == name61
    assert offline_spy == []


# --- amendment: 63-char TOTAL limit, isolated with a ~50-char synthetic prefix.
# With a long prefix, a 64-char name still matches the create suffix regex
# [a-z0-9_]{1,40}, so ONLY the total-length check can reject it.
LONG_PREFIX = DB_PREFIX + "l" * 29  # 50 chars
LONG_RECORD_DICT = dict(
    RECORD_DICT, db_prefix=LONG_PREFIX, anchor_db=LONG_PREFIX + "anchor"
)


@pytest.fixture()
def long_record_path(tmp_path):
    p = tmp_path / "long_prov.json"
    p.write_text(json.dumps(LONG_RECORD_DICT), encoding="utf-8")
    return p


def test_a_load_provisioning_long_prefix_overlong_anchor(
    long_record_path, tmp_path, offline_spy
):
    g = _guard()
    name64 = LONG_PREFIX + "a" * 14
    assert len(name64) == 64
    p = tmp_path / "prov64.json"
    p.write_text(json.dumps(dict(LONG_RECORD_DICT, anchor_db=name64)), encoding="utf-8")
    with pytest.raises(g.TargetRejectedError):
        g.load_provisioning(str(p))
    rec = g.load_provisioning(str(long_record_path))  # 56-char anchor is legal
    assert rec.anchor_db == LONG_PREFIX + "anchor"
    assert offline_spy == []


def test_a_parse_long_prefix_overlong_database(long_record_path, offline_spy):
    g = _guard()
    rec = g.load_provisioning(str(long_record_path))
    name64 = LONG_PREFIX + "a" * 14  # 14-char suffix: matches [a-z0-9_]{1,40}
    name63 = LONG_PREFIX + "a" * 13
    assert len(name64) == 64 and len(name63) == 63
    with pytest.raises(g.TargetRejectedError):
        g.parse_target_url(_mk_url(db=name64), rec, role="test")
    ok = g.parse_target_url(_mk_url(db=name63), rec, role="test")
    assert ok.database == name63
    assert offline_spy == []


def test_a_create_long_prefix_overlong_name_zero_engines(long_record_path, offline_spy):
    # PENDING-A-FIX (2026-12-17): the guard currently runs verify() — creating
    # an admin engine — before the name-length check. The addendum requires
    # over-long create names to be refused with ZERO engines. Kept exactly as
    # designed; must pass once Agent A validates the name before any engine.
    g = _guard()
    cluster = g.GuardedCluster(
        _mk_url(db=LONG_RECORD_DICT["anchor_db"]),
        _mk_url(role=ADMIN_ROLE, db=MAINT_DB),
        str(long_record_path),
    )
    name64 = LONG_PREFIX + "a" * 14
    with pytest.raises(g.TargetRejectedError):
        cluster.create_database(name64)
    assert offline_spy == [], "over-long name must be refused before ANY engine"


@pytest.fixture()
def synthetic_env(monkeypatch, record_path):
    monkeypatch.setenv(ENV_TARGET, TEST_URL)
    monkeypatch.setenv(ENV_ADMIN, ADMIN_URL)
    monkeypatch.setenv(ENV_PROVISIONING, str(record_path))
    # Cloud defaults must NEVER be read or used as a fallback.
    monkeypatch.setenv(
        "NEON_DATABASE_URL",
        "postgresql+psycopg://canary:canary@canary.invalid:9999/canary",
    )
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://canary:canary@canary.invalid:9999/canary",
    )
    monkeypatch.setenv("FRED_API_KEY", "r01-canary-fred-key")
    return record_path


def test_a_from_env_valid_is_offline(synthetic_env, offline_spy):
    g = _guard()
    cluster = g.GuardedCluster.from_env()
    assert offline_spy == [], "from_env created an engine during construction"
    assert cluster.record.db_prefix == DB_PREFIX
    assert cluster.record.run_id == RUN_ID


def test_a_from_env_all_absent_raises(monkeypatch, offline_spy):
    g = _guard()
    for var in LIVE_ENV_VARS + ("NEON_DATABASE_URL", "DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(g.DatabaseSafetyError) as exc:
        g.GuardedCluster.from_env()
    _assert_safety_error(exc.value, g)
    assert offline_spy == []


def test_a_from_env_no_cloud_fallback(monkeypatch, offline_spy):
    g = _guard()
    for var in LIVE_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv(
        "NEON_DATABASE_URL",
        "postgresql+psycopg://canary:canary@canary.invalid:9999/canary",
    )
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://canary:canary@canary.invalid:9999/canary",
    )
    with pytest.raises(g.DatabaseSafetyError) as exc:
        g.GuardedCluster.from_env()
    _assert_safety_error(exc.value, g)
    assert offline_spy == [], "cloud env fallback must never create an engine"


@pytest.mark.parametrize("missing", LIVE_ENV_VARS)
def test_a_from_env_partial_env_raises(
    missing, synthetic_env, monkeypatch, offline_spy
):
    g = _guard()
    monkeypatch.delenv(missing)
    with pytest.raises(g.DatabaseSafetyError) as exc:
        g.GuardedCluster.from_env()
    _assert_safety_error(exc.value, g)
    assert offline_spy == []


def test_a_from_env_invalid_target_raises(synthetic_env, monkeypatch, offline_spy):
    g = _guard()
    monkeypatch.setenv(ENV_TARGET, _mk_url(host="evil.example"))
    with pytest.raises(g.TargetRejectedError):
        g.GuardedCluster.from_env()
    assert offline_spy == []


def test_a_from_env_invalid_admin_raises(synthetic_env, monkeypatch, offline_spy):
    g = _guard()
    monkeypatch.setenv(ENV_ADMIN, _mk_url(role=TEST_ROLE, db=MAINT_DB))
    with pytest.raises(g.TargetRejectedError):
        g.GuardedCluster.from_env()
    assert offline_spy == []


def test_a_api_surface():
    g = _guard()
    assert issubclass(g.DatabaseSafetyError, RuntimeError)
    for sub in (g.TargetRejectedError, g.IdentityMismatchError, g.OwnershipError):
        assert issubclass(sub, g.DatabaseSafetyError)
    assert g.ENV_TARGET_URL == ENV_TARGET
    assert g.ENV_ADMIN_URL == ENV_ADMIN
    assert g.ENV_PROVISIONING == ENV_PROVISIONING
    assert isinstance(g.PROTECTED_DB_NAMES, frozenset)
    assert g.PROTECTED_DB_NAMES == frozenset(
        {
            "macropulse",
            "macropulse_test",
            "staging",
            "postgres",
            "template0",
            "template1",
            "mp_refactor_run",
        }
    )
    assert dataclasses.is_dataclass(g.ProvisioningRecord)
    fields = {f.name for f in dataclasses.fields(g.ProvisioningRecord)}
    assert fields == set(REQUIRED_RECORD_KEYS)
    sig = inspect.signature(g.parse_target_url)
    assert sig.parameters["role"].kind is inspect.Parameter.KEYWORD_ONLY
    assert callable(g.isolated_session)
    assert isinstance(inspect.getattr_static(g.GuardedCluster, "from_env"), classmethod)
    for meth in (
        "verify",
        "target_engine",
        "create_database",
        "drop_database",
        "owned_databases",
        "database_digest",
    ):
        assert callable(getattr(g.GuardedCluster, meth)), f"missing method {meth}"
    assert isinstance(inspect.getattr_static(g.GuardedCluster, "record"), property)


def test_a_provisioning_record_is_frozen(record_path):
    g = _guard()
    rec = g.load_provisioning(str(record_path))
    with pytest.raises(dataclasses.FrozenInstanceError):
        rec.run_id = "other-run"


# --- import purity probes (subprocess: fresh interpreter, tripwire sockets) ----

_PROBE_COMMON = r"""
import json, os, socket, sys
result = {"error": None, "engine_calls": 0, "net_attempts": 0,
          "base_imported": False, "streamlit_imported": False, "leak_attrs": []}
try:
    import sqlalchemy
    calls = []
    real_ce = sqlalchemy.create_engine
    def spy(*a, **k):
        calls.append(1)
        return real_ce(*a, **k)
    sqlalchemy.create_engine = spy
    attempts = []
    def gai(*a, **k):
        attempts.append(1); raise socket.gaierror("blocked by r01 probe")
    def connect(self, addr):
        attempts.append(1); raise OSError("blocked by r01 probe")
    def cc(*a, **k):
        attempts.append(1); raise OSError("blocked by r01 probe")
    socket.getaddrinfo = gai
    socket.socket.connect = connect
    socket.create_connection = cc
    CANARY_KEYS = ("MACROPULSE_TEST_DB_URL", "MACROPULSE_REFACTOR_ADMIN_URL",
                   "MACROPULSE_REFACTOR_PROVISIONING", "NEON_DATABASE_URL",
                   "DATABASE_URL", "FRED_API_KEY")
    canaries = [os.environ[k] for k in CANARY_KEYS if os.environ.get(k)]
"""

_GUARD_PROBE_SCRIPT = (
    _PROBE_COMMON
    + r"""
    import refactor_db_guard as g
    result["leak_attrs"] = [k for k, v in vars(g).items()
                            if isinstance(v, str) and any(c in v for c in canaries)]
    result["engine_calls"] = len(calls)
    result["net_attempts"] = len(attempts)
    result["base_imported"] = "macropulse.db.base" in sys.modules
    result["streamlit_imported"] = "streamlit" in sys.modules
except BaseException as e:
    result["error"] = type(e).__name__ + ": " + str(e)
print(json.dumps(result))
"""
)

_CANARY_KEYS = (
    ENV_TARGET,
    ENV_ADMIN,
    ENV_PROVISIONING,
    "NEON_DATABASE_URL",
    "DATABASE_URL",
    "FRED_API_KEY",
)


def _probe_env():
    env = os.environ.copy()
    for key in _CANARY_KEYS:
        env[key] = f"r01-canary-{key.lower()}"
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src"), str(TESTS_DIR)])
    return env


def _run_probe(script, *args):
    proc = subprocess.run(
        [sys.executable, "-c", script, *args],
        env=_probe_env(),
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, f"probe crashed: {proc.stderr[-400:]}"
    data = json.loads(proc.stdout.strip().splitlines()[-1])
    assert data["error"] is None, f"probe error: {data['error']}"
    return data


def test_a_guard_import_purity():
    data = _run_probe(_GUARD_PROBE_SCRIPT)
    assert data["engine_calls"] == 0, "guard created an engine at import time"
    assert data["net_attempts"] == 0, "guard attempted a connection at import time"
    assert data["base_imported"] is False, "guard imported macropulse.db.base"
    assert data["streamlit_imported"] is False, "guard imported streamlit/app code"
    assert data["leak_attrs"] == [], "guard resolved env values at import time"


# =============================================================================
# B. Instrumented live-identity negatives (mock engines; NO real wrong targets)
# =============================================================================

SCRATCH = f"{DB_PREFIX}b_777_1"

ADMIN_MISMATCHES = [
    ("server_addr", {"server_addr": "10.9.9.9"}),
    ("server_port", {"server_port": 9999}),
    ("current_database", {"database": "otherdb"}),
    ("current_user", {"user": TEST_ROLE}),
    ("session_user", {"session_user": "someone_else"}),
    ("system_identifier", {"system_identifier": "1111111111111111111"}),
]


@pytest.mark.parametrize(
    "case_id,over", ADMIN_MISMATCHES, ids=[c[0] for c in ADMIN_MISMATCHES]
)
def test_b_admin_identity_mismatch(case_id, over, record_path, monkeypatch):
    g = _guard()
    cluster, mock = _mock_cluster(g, monkeypatch, record_path, admin=over)
    with pytest.raises(g.IdentityMismatchError) as exc:
        cluster.verify()
    _assert_no_secrets(str(exc.value))
    _assert_select_only(mock.log)


def test_b_marker_run_row_missing(record_path, monkeypatch):
    g = _guard()
    state = _mock_state(run_rows=[])
    cluster, mock = _mock_cluster(g, monkeypatch, record_path, state=state)
    with pytest.raises(g.IdentityMismatchError) as exc:
        cluster.verify()
    _assert_no_secrets(str(exc.value))
    _assert_select_only(mock.log)


def test_b_marker_run_id_stale(record_path, monkeypatch):
    g = _guard()
    state = _mock_state(
        run_rows=[
            {
                "run_id": "refactor-19000101",
                "system_identifier": SYSID,
                "provisioned_at": "2026-01-01T00:00:00+00:00",
                "owner_note": "stale",
            }
        ]
    )
    cluster, mock = _mock_cluster(g, monkeypatch, record_path, state=state)
    with pytest.raises(g.IdentityMismatchError) as exc:
        cluster.verify()
    _assert_no_secrets(str(exc.value))
    _assert_select_only(mock.log)


def test_b_marker_system_identifier_stale(record_path, monkeypatch):
    g = _guard()
    state = _mock_state(
        run_rows=[
            {
                "run_id": RUN_ID,
                "system_identifier": "1111111111111111111",
                "provisioned_at": "2026-01-01T00:00:00+00:00",
                "owner_note": "stale cluster",
            }
        ]
    )
    cluster, mock = _mock_cluster(g, monkeypatch, record_path, state=state)
    with pytest.raises(g.IdentityMismatchError) as exc:
        cluster.verify()
    _assert_no_secrets(str(exc.value))
    _assert_select_only(mock.log)


TARGET_MISMATCHES = [
    ("current_database", {"database": "macropulse"}),
    ("current_user", {"user": ADMIN_ROLE}),
    ("session_user", {"session_user": ADMIN_ROLE}),
    ("server_addr", {"server_addr": "10.9.9.9"}),
    ("server_port", {"server_port": 9999}),
]


@pytest.mark.parametrize(
    "case_id,over", TARGET_MISMATCHES, ids=[c[0] for c in TARGET_MISMATCHES]
)
def test_b_target_identity_mismatch(case_id, over, record_path, monkeypatch):
    g = _guard()
    cluster, mock = _mock_cluster(g, monkeypatch, record_path, target=over)
    with pytest.raises(g.IdentityMismatchError) as exc:
        cluster.verify()
    _assert_no_secrets(str(exc.value))
    _assert_select_only(mock.log)


def test_b_verify_happy_report_is_boolean_and_secret_free(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _mock_cluster(g, monkeypatch, record_path)
    report = cluster.verify()
    assert isinstance(report, dict) and report
    assert all(isinstance(v, bool) for v in report.values()), "boolean-only report"
    assert all(v is True for v in report.values())
    _assert_no_secrets(json.dumps(report))
    _assert_select_only(mock.log)
    assert mock.calls, "verify() must actually connect (admin/marker/target)"


def test_b_create_requires_passed_verify(record_path, monkeypatch):
    """Contract: create_database "requires a passed verify() on the instance".

    Ambiguity resolution (behavioral, guard never read): the guard may either
    refuse without a prior caller verify(), or run the full verify protocol
    internally before mutating. The safety invariant tested here: NO mutation
    without passed identity verification, and bad identity refuses with zero
    mutations.
    """
    g = _guard()
    # Bad identity: create without prior verify must refuse before mutating.
    cluster, mock = _mock_cluster(
        g,
        monkeypatch,
        record_path,
        admin={"system_identifier": "1111111111111111111"},
    )
    with pytest.raises(g.IdentityMismatchError):
        cluster.create_database(SCRATCH)
    _assert_select_only(mock.log)
    # Good identity: either explicit refusal, or verify-before-mutate.
    cluster2, mock2 = _mock_cluster(g, monkeypatch, record_path)
    try:
        cluster2.create_database(SCRATCH)
    except g.DatabaseSafetyError:
        _assert_select_only(mock2.log)
    else:
        first_mut = next(
            (i for i, s in enumerate(mock2.log) if _MUTATION_RE.match(s)), None
        )
        assert first_mut is not None, "create reported success without any DDL"
        prior = mock2.log[:first_mut]
        prior_low = " ".join(prior).lower()
        identity_reads = [s for s in prior if "inet_server_addr" in s.lower()]
        assert len(identity_reads) >= 2, (
            "admin AND target identity reads must precede any mutation"
        )
        assert "pg_control_system" in prior_low or "system_identifier" in prior_low
        assert "run_registry" in prior_low, "marker run row read must precede mutation"


def test_b_mutation_refused_after_failed_verify(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _mock_cluster(
        g,
        monkeypatch,
        record_path,
        admin={"system_identifier": "1111111111111111111"},
    )
    with pytest.raises(g.IdentityMismatchError):
        cluster.verify()
    with pytest.raises(g.DatabaseSafetyError):
        cluster.create_database(SCRATCH)
    with pytest.raises(g.DatabaseSafetyError):
        cluster.drop_database(ANCHOR_DB)
    _assert_select_only(mock.log)


# =============================================================================
# C. Ownership / teardown negatives + guarded DDL shape (mock engines)
# =============================================================================


def _verified(g, monkeypatch, record_path, state=None, **over):
    cluster, mock = _mock_cluster(g, monkeypatch, record_path, state=state, **over)
    report = cluster.verify()
    assert report and all(v is True for v in report.values())
    return cluster, mock


def _registered_state():
    state = _mock_state()
    state["databases"].add(SCRATCH)
    state["ownership_rows"].append(
        {"dbname": SCRATCH, "run_id": RUN_ID, "created_at": "2026-12-17T00:00:00+00:00"}
    )
    return state


def test_c_drop_unregistered_name(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path)
    with pytest.raises(g.OwnershipError):
        cluster.drop_database(f"{DB_PREFIX}b_777_9")
    _assert_select_only(mock.log)
    _assert_no_force_if_exists(mock.log)


def test_c_drop_name_owned_by_other_run(record_path, monkeypatch):
    g = _guard()
    state = _mock_state()
    state["databases"].add(SCRATCH)
    state["ownership_rows"].append(
        {
            "dbname": SCRATCH,
            "run_id": "refactor-19000101",
            "created_at": "2026-01-01T00:00:00+00:00",
        }
    )
    cluster, mock = _verified(g, monkeypatch, record_path, state=state)
    with pytest.raises((g.OwnershipError, g.IdentityMismatchError)):
        cluster.drop_database(SCRATCH)
    _assert_select_only(mock.log)
    _assert_no_force_if_exists(mock.log)


def test_c_drop_protected_name(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path)
    with pytest.raises(g.DatabaseSafetyError) as exc:
        cluster.drop_database("macropulse")
    _assert_safety_error(exc.value, g)
    _assert_select_only(mock.log)


def test_c_create_preexisting_name(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path)
    with pytest.raises(g.DatabaseSafetyError) as exc:
        cluster.create_database(ANCHOR_DB)
    _assert_safety_error(exc.value, g)
    assert not any(re.search(r"create\s+database", s, re.IGNORECASE) for s in mock.log)


INVALID_NAMES = [
    ("no_prefix", "scratch"),
    ("protected", "macropulse"),
    ("marker", MARKER_DB),
    ("uppercase_suffix", f"{DB_PREFIX}B_1"),
    ("hyphen_suffix", f"{DB_PREFIX}b-1"),
    ("empty_suffix", DB_PREFIX),
    ("too_long_suffix", DB_PREFIX + "a" * 41),
    ("injection", f'{DB_PREFIX}x"; DROP DATABASE "postgres"; --'),
]


@pytest.mark.parametrize(
    "case_id,name", INVALID_NAMES, ids=[c[0] for c in INVALID_NAMES]
)
def test_c_create_invalid_name(case_id, name, record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path)
    with pytest.raises(g.DatabaseSafetyError) as exc:
        cluster.create_database(name)
    _assert_safety_error(exc.value, g)
    assert not any(
        re.search(r"(create|drop)\s+database", s, re.IGNORECASE) for s in mock.log
    )


def test_c_create_overlong_name_rejected(record_path, monkeypatch):
    """Amendment: 64-char TOTAL name -> TargetRejectedError, zero mutations."""
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path)
    name64 = DB_PREFIX + "a" * (64 - len(DB_PREFIX))
    assert len(name64) == 64
    with pytest.raises(g.TargetRejectedError):
        cluster.create_database(name64)
    assert not any(
        re.search(r"(create|drop)\s+database", s, re.IGNORECASE) for s in mock.log
    )


def test_c_drop_with_other_backend(record_path, monkeypatch):
    g = _guard()
    state = _registered_state()
    state["backends"] = [
        {
            "pid": 4242,
            "datname": SCRATCH,
            "usename": TEST_ROLE,
            "application_name": "other-session",
            "state": "idle",
            "backend_start": "2026-12-17T00:00:00+00:00",
            "query": "SELECT 1",
        }
    ]
    cluster, mock = _verified(g, monkeypatch, record_path, state=state)
    with pytest.raises((g.OwnershipError, g.IdentityMismatchError)):
        cluster.drop_database(SCRATCH)
    _assert_select_only(mock.log)
    _assert_no_force_if_exists(mock.log)


def test_c_drop_revalidates_admin_identity(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path, state=_registered_state())
    # Identity drifts AFTER the initial verify passed.
    mock.scenarios[MAINT_DB]["system_identifier"] = "1111111111111111111"
    with pytest.raises(g.IdentityMismatchError):
        cluster.drop_database(SCRATCH)
    _assert_select_only(mock.log)


def test_c_create_happy_sql_shape(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path)
    cluster.create_database(SCRATCH)
    creates = [s for s in mock.log if re.search(r"create\s+database", s, re.IGNORECASE)]
    assert len(creates) == 1
    sql = creates[0]
    assert f'"{SCRATCH}"' in sql, "identifier must be safely quoted"
    assert re.search(rf'owner\s+"?{TEST_ROLE}"?', sql, re.IGNORECASE), (
        "OWNER must be the test role"
    )
    assert SCRATCH in mock.state["databases"]
    assert any(
        r["dbname"] == SCRATCH and r["run_id"] == RUN_ID
        for r in mock.state["ownership_rows"]
    ), "ownership row must be registered"
    inserts = [
        i
        for i, s in enumerate(mock.log)
        if re.search(r'insert\s+into\s+"?db_ownership"?', s, re.IGNORECASE)
    ]
    assert inserts and inserts[0] > mock.log.index(sql), "register AFTER create"
    _assert_no_force_if_exists(mock.log)


def test_c_drop_happy_order_and_sql(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path, state=_registered_state())
    cluster.drop_database(SCRATCH)
    deletes = [
        i
        for i, s in enumerate(mock.log)
        if re.search(r'delete\s+from\s+"?db_ownership"?', s, re.IGNORECASE)
    ]
    drops = [
        i
        for i, s in enumerate(mock.log)
        if re.search(r"drop\s+database", s, re.IGNORECASE)
    ]
    assert len(drops) == 1
    assert f'"{SCRATCH}"' in mock.log[drops[0]]
    assert deletes and deletes[0] > drops[0], (
        "release ownership only AFTER successful DROP"
    )
    assert SCRATCH not in mock.state["databases"]
    assert not any(r["dbname"] == SCRATCH for r in mock.state["ownership_rows"])
    _assert_no_force_if_exists(mock.log)


def test_c_registration_failure_removes_db_and_propagates(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(
        g, monkeypatch, record_path, marker={"fail_registration": True}
    )
    with pytest.raises((SQLAlchemyError, g.DatabaseSafetyError)):
        cluster.create_database(SCRATCH)
    creates = [
        i
        for i, s in enumerate(mock.log)
        if re.search(r"create\s+database", s, re.IGNORECASE)
    ]
    drops = [
        i
        for i, s in enumerate(mock.log)
        if re.search(r"drop\s+database", s, re.IGNORECASE)
    ]
    assert creates and drops, "failed registration must trigger guarded teardown"
    assert drops[-1] > creates[-1]
    assert f'"{SCRATCH}"' in mock.log[drops[-1]]
    assert SCRATCH not in mock.state["databases"], "just-created DB must be removed"
    _assert_no_force_if_exists(mock.log)


# =============================================================================
# D/E. Live disposable cluster — skip ONLY when all three env vars are absent
# =============================================================================


def _live_env_all_absent():
    return not any(os.environ.get(v) for v in LIVE_ENV_VARS)


@pytest.fixture()
def live_cluster():
    if _live_env_all_absent():
        pytest.skip("disposable-cluster env absent (all three vars unset)")
    g = _guard()
    # Partial or invalid env must RAISE (fail closed), never skip.
    return g.GuardedCluster.from_env()


def _seed_orm(s):
    """Deterministic SYNTHETIC-labeled seed: values, periods, provenance,
    missing reasons — including a NULL-value row and distinct release/retrieval
    times. Same insert order on every run so surrogate ids reproduce."""
    ind = next(i for i in CATALOG if i.indicator_id == "gdp_real_growth")
    s.add(Country(iso3="USA", name="United States", rationale="r01 synthetic seed"))
    s.add(
        Indicator(
            indicator_id=ind.indicator_id,
            name=ind.name,
            module=ind.module,
            unit=ind.unit,
            frequency=ind.frequency,
            seasonal_adjustment=ind.seasonal_adjustment,
            fallback_status=ind.fallback_status,
            comparability_notes=ind.comparability_notes,
            limitations=ind.limitations,
        )
    )
    s.flush()
    src = SourceCatalogEntry(
        system="world_bank",
        code="NY.GDP.MKTP.KD.ZG",
        role="primary",
        verified="confirmed",
        coverage="r01 synthetic seed",
        indicator_id=ind.indicator_id,
    )
    s.add(src)
    s.flush()
    base = {
        "indicator_id": ind.indicator_id,
        "country_iso3": "USA",
        "unit": ind.unit,
        "frequency": ind.frequency,
        "seasonal_adjustment": ind.seasonal_adjustment,
        "source_id": src.id,
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
    }
    rows = [
        {
            "period": date(2020, 1, 1),
            "value": Decimal("2.16"),
            "release_time": datetime(2026, 9, 10, 12, 0, tzinfo=UTC),
            "retrieval_time": datetime(2026, 9, 11, 13, 30, tzinfo=UTC),
            "vintage": date(2026, 9, 10),
            "missing_reason": None,
        },
        {
            "period": date(2021, 1, 1),
            "value": None,
            "release_time": datetime(2026, 10, 1, 6, 0, tzinfo=UTC),
            "retrieval_time": datetime(2026, 10, 2, 7, 15, tzinfo=UTC),
            "vintage": date(2026, 9, 10),
            "missing_reason": "wb_missing_value",
        },
        {
            "period": date(2022, 1, 1),
            "value": Decimal("0.00"),
            "release_time": datetime(2026, 11, 1, 8, 0, tzinfo=UTC),
            "retrieval_time": datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
            "vintage": date(2026, 9, 10),
            "missing_reason": None,
        },
        {
            "period": date(2023, 1, 1),
            "value": Decimal("-1.25"),
            "release_time": datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
            "retrieval_time": datetime(2026, 12, 2, 11, 0, tzinfo=UTC),
            "vintage": date(2026, 9, 10),
            "missing_reason": None,
        },
        {
            "period": date(2020, 1, 1),
            "value": Decimal("2.95"),
            "release_time": datetime(2026, 10, 11, 12, 0, tzinfo=UTC),
            "retrieval_time": datetime(2026, 10, 12, 13, 0, tzinfo=UTC),
            "vintage": date(2026, 10, 11),
            "missing_reason": None,
        },
    ]
    for r in rows:
        assert r["release_time"] != r["retrieval_time"]
        s.add(NormalizedObservation(**base, **r))
    s.commit()


def test_d_verify_all_true_and_secret_free(live_cluster):
    cluster = live_cluster
    report = cluster.verify()
    assert isinstance(report, dict) and report
    assert all(isinstance(v, bool) for v in report.values()), "boolean-only report"
    assert all(v is True for v in report.values()), f"identity checks failed: {report}"
    rec = cluster.record
    dump = json.dumps(report)
    for secret in (
        rec.admin_role,
        rec.test_role,
        rec.client_host,
        rec.server_host,
        "://",
        os.environ[ENV_TARGET],
    ):
        assert secret not in dump, "report must not leak endpoints/roles/URLs"


def test_d_loss_rebuild_rehearsal(live_cluster):
    cluster = live_cluster
    assert all(cluster.verify().values())
    prefix = cluster.record.db_prefix
    name = f"{prefix}b_{os.getpid()}_1"
    assert re.fullmatch(rf"{re.escape(prefix)}[a-z0-9_]{{1,40}}", name)
    created = []
    engines = []
    try:
        cluster.create_database(name)
        created.append(name)
        assert name in cluster.owned_databases()
        eng1 = cluster.target_engine(name)
        engines.append(eng1)
        Base.metadata.create_all(eng1)
        d0 = cluster.database_digest(eng1)
        assert set(d0) == {"schema_sha256", "rows_sha256", "row_counts"}
        assert d0["row_counts"].get("normalized_observations", 0) == 0
        with Session(eng1) as s:
            _seed_orm(s)
        d1 = cluster.database_digest(eng1)
        assert re.fullmatch(r"[0-9a-f]{64}", d1["schema_sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", d1["rows_sha256"])
        assert d1["rows_sha256"] != d0["rows_sha256"], "digest must reflect rows"
        counts = d1["row_counts"]
        assert counts["countries"] == 1
        assert counts["indicators"] == 1
        assert counts["source_catalog"] == 1
        assert counts["normalized_observations"] == 5
        eng1.dispose()
        cluster.drop_database(name)
        created.remove(name)
        assert name not in cluster.owned_databases()

        # Rebuild + identical reseed: BOTH digests must reproduce exactly.
        cluster.create_database(name)
        created.append(name)
        eng2 = cluster.target_engine(name)
        engines.append(eng2)
        Base.metadata.create_all(eng2)
        with Session(eng2) as s:
            _seed_orm(s)
        d2 = cluster.database_digest(eng2)
        assert d2["schema_sha256"] == d1["schema_sha256"]
        assert d2["rows_sha256"] == d1["rows_sha256"], (
            "identical reseed must reproduce the row digest (loss/rebuild rehearsal)"
        )
        assert d2["row_counts"] == d1["row_counts"]

        # Sensitivity: values, missing reasons, provenance times, periods —
        # each single-field change must move rows_sha256, not schema/counts.
        probes = [
            (
                "value",
                (
                    "UPDATE normalized_observations SET value = 2.17 "
                    "WHERE period = '2020-01-01' AND vintage = '2026-09-10'"
                ),
            ),
            (
                "missing_reason",
                (
                    "UPDATE normalized_observations SET missing_reason = 'wb_revised' "
                    "WHERE value IS NULL"
                ),
            ),
            (
                "retrieval_time",
                (
                    "UPDATE normalized_observations "
                    "SET retrieval_time = retrieval_time + interval '1 day' "
                    "WHERE period = '2021-01-01'"
                ),
            ),
            (
                "period",
                (
                    "UPDATE normalized_observations SET period = '2024-01-01' "
                    "WHERE period = '2022-01-01'"
                ),
            ),
        ]
        prev = d2
        for label, sql in probes:
            with eng2.begin() as conn:
                conn.execute(text(sql))
            cur = cluster.database_digest(eng2)
            assert cur["rows_sha256"] != prev["rows_sha256"], (
                f"row digest insensitive to {label} (counts alone are not enough)"
            )
            assert cur["schema_sha256"] == prev["schema_sha256"]
            assert cur["row_counts"] == prev["row_counts"]
            prev = cur
    finally:
        for eng in engines:
            eng.dispose()
        for nm in created:
            if nm in cluster.owned_databases():
                cluster.drop_database(nm)


def test_d_target_engine_allowlist_and_url(live_cluster):
    g = _guard()
    cluster = live_cluster
    rec = cluster.record
    for bad in (
        "macropulse",
        "macropulse_test",
        "postgres",
        "staging",
        "scratch",
        rec.marker_db,
    ):
        with pytest.raises(g.DatabaseSafetyError):
            cluster.target_engine(bad)
    eng = cluster.target_engine(rec.anchor_db)
    try:
        assert eng.url.database == rec.anchor_db
        assert eng.url.host == rec.client_host
        assert int(eng.url.port) == int(rec.client_port)
        assert eng.url.drivername == "postgresql+psycopg"
        with eng.connect() as conn:
            assert conn.execute(text("SELECT 1")).scalar() == 1
    finally:
        eng.dispose()


def test_d_owned_databases_scope(live_cluster):
    cluster = live_cluster
    owned = cluster.owned_databases()
    assert isinstance(owned, list)
    assert all(isinstance(n, str) for n in owned)
    prefix = cluster.record.db_prefix
    assert all(n.startswith(prefix) for n in owned), "ownership is run-scoped"
    assert cluster.record.anchor_db in owned
    assert cluster.record.marker_db not in owned
    for protected in ("macropulse", "macropulse_test", "postgres", "staging"):
        assert protected not in owned


@pytest.mark.parametrize(
    "name", ["scratch", "macropulse", MARKER_DB, f"{DB_PREFIX}BAD"]
)
def test_d_live_create_invalid_name(name, live_cluster):
    g = _guard()
    with pytest.raises(g.DatabaseSafetyError) as exc:
        live_cluster.create_database(name)
    _assert_safety_error(exc.value, g)
    assert name not in live_cluster.owned_databases()


def test_d_live_drop_unregistered_name(live_cluster):
    g = _guard()
    name = f"{live_cluster.record.db_prefix}b_{os.getpid()}_never"
    with pytest.raises(g.DatabaseSafetyError) as exc:
        live_cluster.drop_database(name)
    _assert_safety_error(exc.value, g)


# =============================================================================
# E. Transaction isolation via isolated_session (live disposable scratch DB)
# =============================================================================


@pytest.fixture()
def iso_engine(live_cluster):
    cluster = live_cluster
    assert all(cluster.verify().values())
    name = f"{cluster.record.db_prefix}b_{os.getpid()}_e"
    cluster.create_database(name)
    eng = None
    try:
        eng = cluster.target_engine(name)
        Base.metadata.create_all(eng)
        yield eng
    finally:
        if eng is not None:
            eng.dispose()
        cluster.drop_database(name)


def _country(iso3):
    return Country(
        iso3=iso3, name=f"R01 {iso3} Synthetic Land", rationale="r01 synthetic"
    )


def test_e_inner_commit_rolled_back_on_exit(iso_engine):
    g = _guard()
    with g.isolated_session(iso_engine) as s:
        s.add(_country("R01"))
        s.commit()  # inner commit: savepoint release only
        assert s.get(Country, "R01") is not None
        with iso_engine.connect() as other:
            n = other.execute(
                text("SELECT count(*) FROM countries WHERE iso3 = 'R01'")
            ).scalar()
        assert n == 0, "inner commit leaked to another connection"
    with Session(iso_engine) as fresh:
        assert fresh.get(Country, "R01") is None, "outer exit must roll back"


def test_e_explicit_rollback(iso_engine):
    g = _guard()
    with g.isolated_session(iso_engine) as s:
        s.add(_country("R02"))
        s.flush()
        s.rollback()
        assert s.get(Country, "R02") is None
        s.add(_country("R03"))
        s.flush()
    with Session(iso_engine) as fresh:
        assert fresh.get(Country, "R02") is None
        assert fresh.get(Country, "R03") is None


def test_e_failed_setup_reraises_and_leaves_clean(iso_engine):
    g = _guard()
    with (
        pytest.raises(ValueError, match="r01 boom"),
        g.isolated_session(iso_engine) as s,
    ):
        s.add(_country("R04"))
        s.flush()
        raise ValueError("r01 boom")
    with Session(iso_engine) as fresh:
        assert fresh.get(Country, "R04") is None, "failed setup must leave DB clean"


def test_e_interrupted_cleanup_safe(iso_engine):
    g = _guard()
    with (
        pytest.raises(ValueError, match="r01 interrupt"),
        g.isolated_session(iso_engine) as s,
    ):
        s.add(_country("R05"))
        s.flush()
        s.close()  # interrupted cleanup: session already closed in the body
        raise ValueError("r01 interrupt")
    with Session(iso_engine) as fresh:
        assert fresh.get(Country, "R05") is None


def test_e_fresh_session_normal_commit_persists(iso_engine):
    with Session(iso_engine) as s:
        s.add(_country("R06"))
        s.commit()
    with Session(iso_engine) as s2:
        assert s2.get(Country, "R06") is not None, (
            "outside isolated_session a normal commit must persist"
        )


# =============================================================================
# F. Integration black-box (main-owned conftest / union fixture contract)
#
# Safety: in-process fixture drives block EVERY socket except 127.0.0.1:5439
# and block any CREATE/DROP DATABASE that is not guard-shaped, so driving the
# LEGACY conftest can never mutate anything (its first DDL is blocked and the
# test fails as "pending main integration").
# =============================================================================


def _load_conftest_copy():
    """Private module copy — never mutates the conftest pytest itself loaded."""
    path = TESTS_DIR / "conftest.py"
    spec = importlib.util.spec_from_file_location("r01_conftest_probe", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["r01_conftest_probe"] = mod
    spec.loader.exec_module(mod)
    return mod


def _fixture_body(mod, name):
    fn = getattr(mod, name)
    return getattr(fn, "__wrapped__", fn)


def _block_all_sockets(monkeypatch):
    attempts = []

    def gai(*a, **k):
        attempts.append(a[:2])
        raise socket.gaierror("blocked by r01 test")

    def connect(self, addr):
        attempts.append(addr)
        raise OSError("blocked by r01 test")

    def cc(*a, **k):
        attempts.append(a[:1])
        raise OSError("blocked by r01 test")

    monkeypatch.setattr(socket, "getaddrinfo", gai)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket, "create_connection", cc)
    return attempts


def _allow_only_disposable_cluster(monkeypatch):
    attempts = []
    real_gai = socket.getaddrinfo
    real_connect = socket.socket.connect
    real_cc = socket.create_connection

    def ok(host, port):
        try:
            return host == "127.0.0.1" and int(port) == 5439
        except (TypeError, ValueError):
            return False

    def gai(host, port, *a, **k):
        if ok(host, port):
            return real_gai(host, port, *a, **k)
        attempts.append((host, port))
        raise socket.gaierror("blocked by r01 test")

    def connect(self, addr):
        if isinstance(addr, tuple) and len(addr) >= 2 and ok(addr[0], addr[1]):
            return real_connect(self, addr)
        attempts.append(addr)
        raise OSError("blocked by r01 test")

    def cc(address, *a, **k):
        if (
            isinstance(address, tuple)
            and len(address) >= 2
            and ok(address[0], address[1])
        ):
            return real_cc(address, *a, **k)
        attempts.append(address)
        raise OSError("blocked by r01 test")

    monkeypatch.setattr(socket, "getaddrinfo", gai)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket, "create_connection", cc)
    return attempts


def _counting_engine_spy(monkeypatch):
    calls = []
    real_ce = sqlalchemy.create_engine

    def spy(*a, **k):
        calls.append(1)
        return real_ce(*a, **k)

    monkeypatch.setattr(sqlalchemy, "create_engine", spy)
    try:
        g = importlib.import_module("refactor_db_guard")
        monkeypatch.setattr(g, "create_engine", spy)
    except ImportError:
        pass
    return calls


@r01_integration
def test_f_conftest_env_absent_skips_without_connecting(monkeypatch):
    for var in LIVE_ENV_VARS + ("NEON_DATABASE_URL", "DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    attempts = _block_all_sockets(monkeypatch)
    calls = _counting_engine_spy(monkeypatch)
    mod = _load_conftest_copy()
    gen = _fixture_body(mod, "session")()
    with pytest.raises(pytest.skip.Exception):
        next(gen)
    assert calls == [], "env-absent skip must happen BEFORE any engine creation"
    assert attempts == [], "env-absent skip must happen BEFORE any connection attempt"


@r01_integration
def test_f_conftest_invalid_target_raises_never_skips(monkeypatch, tmp_path):
    g = _guard()
    rec_path = tmp_path / "prov.json"
    rec_path.write_text(json.dumps(RECORD_DICT), encoding="utf-8")
    monkeypatch.setenv(ENV_TARGET, _mk_url(host="evil.example"))
    monkeypatch.setenv(ENV_ADMIN, ADMIN_URL)
    monkeypatch.setenv(ENV_PROVISIONING, str(rec_path))
    attempts = _block_all_sockets(monkeypatch)
    calls = _counting_engine_spy(monkeypatch)
    mod = _load_conftest_copy()
    gen = _fixture_body(mod, "session")()
    with pytest.raises((g.DatabaseSafetyError, pytest.skip.Exception)) as exc:
        next(gen)
    assert isinstance(exc.value, g.DatabaseSafetyError), (
        "present-but-invalid config must RAISE (fail closed), never skip"
    )
    assert calls == [], "invalid config must be refused offline (zero engines)"
    assert attempts == [], "invalid config must be refused offline (zero connections)"


@r01_integration
def test_f_conftest_run_scoped_names_and_guarded_teardown(live_cluster, monkeypatch):
    g = _guard()
    prefix = live_cluster.record.db_prefix
    anchor = live_cluster.record.anchor_db
    marker = live_cluster.record.marker_db
    attempts = _allow_only_disposable_cluster(monkeypatch)

    real_ce = sqlalchemy.create_engine
    protected_up = {n.upper() for n in g.PROTECTED_DB_NAMES}

    def ddl_guard(conn, cursor, statement, parameters, context, executemany):
        up = re.sub(r"\s+", " ", statement.upper())
        m = re.search(
            r"\b(CREATE|DROP)\s+DATABASE\s+(IF\s+NOT\s+EXISTS\s+|IF\s+EXISTS\s+)?"
            r'"?([A-Z0-9_]+)"?',
            up,
        )
        if m:
            _kind, if_clause, name = m.groups()
            if (
                if_clause
                or not name.startswith(prefix.upper())
                or name in (anchor.upper(), marker.upper())
                or name in protected_up
            ):
                raise RuntimeError("r01 test safety net blocked unsafe legacy DDL")
        if re.search(r"\bDATABASE\b", up) and re.search(r"\bFORCE\b", up):
            raise RuntimeError("r01 test safety net blocked FORCE")

    def safe_ce(*a, **k):
        eng = real_ce(*a, **k)
        event.listen(eng, "before_cursor_execute", ddl_guard)
        return eng

    monkeypatch.setattr(sqlalchemy, "create_engine", safe_ce)
    monkeypatch.setattr(g, "create_engine", safe_ce)

    drop_calls = []
    real_drop = g.GuardedCluster.drop_database

    def drop_spy(self, name, **kwargs):
        drop_calls.append(name)
        return real_drop(self, name, **kwargs)

    monkeypatch.setattr(g.GuardedCluster, "drop_database", drop_spy)

    mod = _load_conftest_copy()
    body = _fixture_body(mod, "session")
    names = []
    gens = []
    errors = []
    try:
        for _ in range(2):
            gen = body()
            gens.append(gen)
            s = next(gen)
            db = s.get_bind().url.database
            assert re.fullmatch(rf"{re.escape(prefix)}suite_{os.getpid()}_\d+", db), (
                "per-test DB must be a fresh run-scoped name"
            )
            assert db != anchor, "per-test DB must not be the anchor itself"
            assert s.execute(text("SELECT 1")).scalar() == 1
            names.append(db)
        assert names[0] != names[1], "each test must get a NEW run-scoped database"
    finally:
        for gen in gens:
            try:
                gen.close()
            except BaseException as e:  # noqa: BLE001 - collected, re-raised below
                errors.append(e)
        owned = live_cluster.owned_databases()
        for nm in names:
            if nm in owned:
                try:
                    live_cluster.drop_database(nm, drain_timeout=2.0)
                except Exception as e:  # noqa: BLE001 - collected, re-raised below
                    errors.append(e)
    if errors:
        raise errors[0]
    assert set(names) <= set(drop_calls), (
        "teardown must drop via GuardedCluster.drop_database"
    )
    owned_after = live_cluster.owned_databases()
    assert all(nm not in owned_after for nm in names), "teardown must remove the DBs"
    assert attempts == [], "only 127.0.0.1:5439 may ever be dialed"


def _executable_source(src: str) -> str:
    """Source with docstrings and comments blanked out.

    The contract forbids dangerous DDL in fixture BEHAVIOR, not documentation
    mentions of the removed legacy patterns. SQL string literals inside calls
    are preserved, so legacy code still fails these scans.
    """
    import ast
    import io
    import tokenize

    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    for node in ast.walk(tree):
        if isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            body = getattr(node, "body", [])
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                for i in range(body[0].lineno - 1, body[0].end_lineno):
                    lines[i] = "\n"
    code = "".join(lines)
    toks = [
        t
        for t in tokenize.generate_tokens(io.StringIO(code).readline)
        if t.type != tokenize.COMMENT
    ]
    return tokenize.untokenize(toks)


@r01_integration
def test_f_union_fixture_source_contract():
    src = _executable_source(
        (TESTS_DIR / "test_u16_2_union_reconcile.py").read_text(encoding="utf-8")
    )
    assert "DEFAULT_DATABASE_URL" not in src, (
        "union fixture must not derive URLs from DEFAULT_DATABASE_URL"
    )
    assert not re.search(r"DROP\s+DATABASE\s+IF\s+EXISTS", src, re.IGNORECASE)
    assert not re.search(r"WITH\s*\(\s*FORCE\s*\)", src, re.IGNORECASE)
    assert ("refactor_db_guard" in src) or ("GuardedCluster" in src), (
        "union fixture must use the shared guard"
    )
    assert "u162_" in src, "run-scoped union names {db_prefix}u162_{pid}_* must remain"


@r01_integration
def test_f_conftest_source_contract():
    src = _executable_source((TESTS_DIR / "conftest.py").read_text(encoding="utf-8"))
    assert not re.search(r"DROP\s+DATABASE\s+IF\s+EXISTS", src, re.IGNORECASE)
    assert not re.search(r"WITH\s*\(\s*FORCE\s*\)", src, re.IGNORECASE)
    assert ("refactor_db_guard" in src) or ("GuardedCluster" in src), (
        "conftest must use the shared guard"
    )
    assert re.search(r"def\s+seeded\s*\(", src), "seeded fixture must remain"


_CONFTEST_PROBE_SCRIPT = (
    _PROBE_COMMON
    + r"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("r01_conftest_probe", sys.argv[1])
    mod = importlib.util.module_from_spec(spec)
    sys.modules["r01_conftest_probe"] = mod
    spec.loader.exec_module(mod)
    result["leak_attrs"] = [k for k, v in vars(mod).items()
                            if isinstance(v, str) and any(c in v for c in canaries)]
    result["engine_calls"] = len(calls)
    result["net_attempts"] = len(attempts)
    result["has_session"] = hasattr(mod, "session")
    result["has_seeded"] = hasattr(mod, "seeded")
except BaseException as e:
    result["error"] = type(e).__name__ + ": " + str(e)
print(json.dumps(result))
"""
)


@r01_integration
def test_f_conftest_import_purity():
    data = _run_probe(_CONFTEST_PROBE_SCRIPT, str(TESTS_DIR / "conftest.py"))
    assert data["engine_calls"] == 0, "conftest created an engine at import time"
    assert data["net_attempts"] == 0, "conftest attempted a connection at import time"
    assert data["leak_attrs"] == [], "conftest resolved env/URLs at import time"
    assert data.get("has_session") and data.get("has_seeded")


# --- amendment: PARTIAL env presence must RAISE (never skip), fail closed -----

_PARTIAL_COMBOS = [
    combo for k in (1, 2) for combo in itertools.combinations(LIVE_ENV_VARS, k)
]
_PARTIAL_IDS = [
    "+".join(v.replace("MACROPULSE_", "").replace("REFACTOR_", "") for v in c)
    for c in _PARTIAL_COMBOS
]


def _set_partial_env(monkeypatch, combo, record_path):
    values = {
        ENV_TARGET: TEST_URL,
        ENV_ADMIN: ADMIN_URL,
        ENV_PROVISIONING: str(record_path),
    }
    for var in LIVE_ENV_VARS:
        if var in combo:
            monkeypatch.setenv(var, values[var])
        else:
            monkeypatch.delenv(var, raising=False)
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)


def _load_union_copy():
    path = TESTS_DIR / "test_u16_2_union_reconcile.py"
    spec = importlib.util.spec_from_file_location("r01_union_probe", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["r01_union_probe"] = mod
    spec.loader.exec_module(mod)
    return mod


@r01_integration
@pytest.mark.parametrize("combo", _PARTIAL_COMBOS, ids=_PARTIAL_IDS)
def test_f_conftest_partial_env_raises_never_skips(combo, monkeypatch, tmp_path):
    g = _guard()
    rec_path = tmp_path / "prov.json"
    rec_path.write_text(json.dumps(RECORD_DICT), encoding="utf-8")
    _set_partial_env(monkeypatch, combo, rec_path)
    attempts = _block_all_sockets(monkeypatch)
    calls = _counting_engine_spy(monkeypatch)
    mod = _load_conftest_copy()
    gen = _fixture_body(mod, "session")()
    with pytest.raises((g.DatabaseSafetyError, pytest.skip.Exception)) as exc:
        next(gen)
    assert isinstance(exc.value, g.DatabaseSafetyError), (
        "PARTIAL env presence must RAISE (fail closed), never skip"
    )
    assert calls == [], "partial env must be refused offline (zero engines)"
    assert attempts == [], "partial env must be refused offline (zero connections)"


@r01_integration
def test_f_union_env_absent_skips_without_connecting(monkeypatch):
    for var in LIVE_ENV_VARS + ("NEON_DATABASE_URL", "DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    attempts = _block_all_sockets(monkeypatch)
    calls = _counting_engine_spy(monkeypatch)
    mod = _load_union_copy()
    gen = _fixture_body(mod, "_engines")()
    with pytest.raises(pytest.skip.Exception):
        next(gen)
    assert calls == [], "env-absent skip must happen BEFORE any engine creation"
    assert attempts == [], "env-absent skip must happen BEFORE any connection attempt"


@r01_integration
@pytest.mark.parametrize("combo", _PARTIAL_COMBOS, ids=_PARTIAL_IDS)
def test_f_union_partial_env_raises_never_skips(combo, monkeypatch, tmp_path):
    g = _guard()
    rec_path = tmp_path / "prov.json"
    rec_path.write_text(json.dumps(RECORD_DICT), encoding="utf-8")
    _set_partial_env(monkeypatch, combo, rec_path)
    attempts = _block_all_sockets(monkeypatch)
    calls = _counting_engine_spy(monkeypatch)
    mod = _load_union_copy()
    gen = _fixture_body(mod, "_engines")()
    with pytest.raises((g.DatabaseSafetyError, pytest.skip.Exception)) as exc:
        next(gen)
    assert isinstance(exc.value, g.DatabaseSafetyError), (
        "PARTIAL env presence must RAISE (fail closed), never skip"
    )
    assert calls == [], "partial env must be refused offline (zero engines)"
    assert attempts == [], "partial env must be refused offline (zero connections)"


@r01_integration
def test_f_union_midloop_create_failure_propagates_original_and_drops_only_created(
    live_cluster, monkeypatch
):
    """Amendment: mid-loop create failure propagates the ORIGINAL error;
    teardown drops ONLY successfully created names (no OwnershipError masking
    for never-created names). Instrumented via a sentinel create failure."""
    g = _guard()
    prefix = live_cluster.record.db_prefix
    anchor = live_cluster.record.anchor_db
    marker = live_cluster.record.marker_db
    attempts = _allow_only_disposable_cluster(monkeypatch)

    real_ce = sqlalchemy.create_engine
    protected_up = {n.upper() for n in g.PROTECTED_DB_NAMES}

    def ddl_guard(conn, cursor, statement, parameters, context, executemany):
        up = re.sub(r"\s+", " ", statement.upper())
        m = re.search(
            r"\b(CREATE|DROP)\s+DATABASE\s+(IF\s+NOT\s+EXISTS\s+|IF\s+EXISTS\s+)?"
            r'"?([A-Z0-9_]+)"?',
            up,
        )
        if m:
            _kind, if_clause, name = m.groups()
            if (
                if_clause
                or not name.startswith(prefix.upper())
                or name in (anchor.upper(), marker.upper())
                or name in protected_up
            ):
                raise RuntimeError("r01 test safety net blocked unsafe DDL")
        if re.search(r"\bDATABASE\b", up) and re.search(r"\bFORCE\b", up):
            raise RuntimeError("r01 test safety net blocked FORCE")

    def safe_ce(*a, **k):
        eng = real_ce(*a, **k)
        event.listen(eng, "before_cursor_execute", ddl_guard)
        return eng

    monkeypatch.setattr(sqlalchemy, "create_engine", safe_ce)
    monkeypatch.setattr(g, "create_engine", safe_ce)

    create_calls = []
    drop_calls = []
    sentinel = RuntimeError("r01 sentinel mid-loop create failure")
    real_create = g.GuardedCluster.create_database
    real_drop = g.GuardedCluster.drop_database

    def create_spy(self, name):
        create_calls.append(name)
        if len(create_calls) == 2:
            raise sentinel
        return real_create(self, name)

    def drop_spy(self, name, **kwargs):
        drop_calls.append(name)
        return real_drop(self, name, **kwargs)

    monkeypatch.setattr(g.GuardedCluster, "create_database", create_spy)
    monkeypatch.setattr(g.GuardedCluster, "drop_database", drop_spy)

    mod = _load_union_copy()
    gen = _fixture_body(mod, "_engines")()
    try:
        with pytest.raises(RuntimeError) as exc:
            next(gen)
        assert exc.value is sentinel, (
            "original create error must propagate, not a teardown refusal"
        )
        assert len(create_calls) >= 2
        assert drop_calls == create_calls[:1], (
            "teardown must drop ONLY successfully created names"
        )
        assert create_calls[0] not in live_cluster.owned_databases()
        assert attempts == [], "only 127.0.0.1:5439 may ever be dialed"
    finally:
        for nm in create_calls[:1]:
            if nm in live_cluster.owned_databases():
                real_drop(live_cluster, nm, drain_timeout=2.0)


def test_failed_drop_keeps_ownership(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path, state=_registered_state())
    execute = _FakeConnection.execute

    def fail_drop(self, stmt, params=None):
        if str(stmt).startswith("DROP DATABASE"):
            raise SQLAlchemyError("simulated DDL failure")
        return execute(self, stmt, params)

    monkeypatch.setattr(_FakeConnection, "execute", fail_drop)
    with pytest.raises(SQLAlchemyError):
        cluster.drop_database(SCRATCH)
    with pytest.raises(g.OwnershipError):
        cluster.reconcile_absent(SCRATCH)
    assert SCRATCH in mock.state["databases"]
    assert any(r["dbname"] == SCRATCH for r in mock.state["ownership_rows"])


def test_reconcile_post_drop_interruption(record_path, monkeypatch):
    g = _guard()
    cluster, mock = _verified(g, monkeypatch, record_path, state=_registered_state())
    with monkeypatch.context() as patch:

        def interrupt(*args):
            raise SQLAlchemyError("interrupted marker write")

        patch.setattr(g.GuardedCluster, "_release", interrupt)
        with pytest.raises(SQLAlchemyError):
            cluster.drop_database(SCRATCH)
    assert SCRATCH not in mock.state["databases"]
    cluster.reconcile_absent(SCRATCH)
    assert not any(r["dbname"] == SCRATCH for r in mock.state["ownership_rows"])
    assert sum("DROP DATABASE" in stmt for stmt in mock.log) == 1


def test_drop_refreshes_activity_snapshot_during_drain(record_path, monkeypatch):
    """A closed backend stays visible until the read transaction ends."""
    g = _guard()
    state = _registered_state()
    state["backends"] = [{"pid": 4242, "datname": SCRATCH}]
    cluster, mock = _verified(g, monkeypatch, record_path, state=state)
    snapshots = []

    def refresh(self):
        snapshots.append(self)
        mock.state["backends"].clear()

    monkeypatch.setattr(_FakeConnection, "rollback", refresh)
    cluster.drop_database(SCRATCH, drain_timeout=2.0)
    assert len(snapshots) == 1
    assert SCRATCH not in mock.state["databases"]
    assert not any(r["dbname"] == SCRATCH for r in mock.state["ownership_rows"])
    _assert_no_force_if_exists(mock.log)
