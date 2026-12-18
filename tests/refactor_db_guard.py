"""R01 database safety guard (audit finding T1).

Offline URL/config refusal, live server-identity verification, run-scoped
ownership and guarded create/drop on the disposable refactor cluster only.
No app imports, no import-time side effects, no ``assert`` guards: every
refusal is an explicit exception with safe text (no URLs, hosts, roles or
credentials). ``create_engine`` is imported at module level so offline
purity is provable with a patchable spy.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from time import monotonic, sleep
from typing import Any
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session


class DatabaseSafetyError(RuntimeError):
    """Base refusal for any guarded database operation."""


class TargetRejectedError(DatabaseSafetyError):
    """Offline URL/config refusal; raised before any connection is opened."""


class IdentityMismatchError(DatabaseSafetyError):
    """Live server identity refusal."""


class OwnershipError(DatabaseSafetyError):
    """Ownership or teardown refusal."""


ENV_TARGET_URL = "MACROPULSE_TEST_DB_URL"
ENV_ADMIN_URL = "MACROPULSE_REFACTOR_ADMIN_URL"
ENV_PROVISIONING = "MACROPULSE_REFACTOR_PROVISIONING"

PROTECTED_DB_NAMES = frozenset(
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

_DRIVER = "postgresql+psycopg"
_IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_PREFIX_RE = re.compile(r"[a-z0-9_]+")
_DIGITS_RE = re.compile(r"[0-9]+")

_RECORD_KEYS = (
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
_RECORD_TEXT_KEYS = tuple(
    key
    for key in _RECORD_KEYS
    if key not in ("client_port", "server_port", "system_identifier")
)

_ADMIN_IDENTITY_SQL = (
    "SELECT inet_server_addr()::text, inet_server_port(), current_database(), "
    "current_user, session_user, "
    "(SELECT system_identifier FROM pg_control_system())"
)
_TARGET_IDENTITY_SQL = (
    "SELECT inet_server_addr()::text, inet_server_port(), current_database(), "
    "current_user, session_user"
)
_SCHEMA_SQL = (
    "SELECT table_name, column_name, ordinal_position, data_type, is_nullable, "
    "column_default FROM information_schema.columns "
    "WHERE table_schema = 'public' ORDER BY table_name, ordinal_position"
)
_TABLES_SQL = (
    "SELECT table_name FROM information_schema.tables "
    "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name"
)
_PRIMARY_KEY_SQL = (
    "SELECT kcu.column_name FROM information_schema.table_constraints AS tc "
    "JOIN information_schema.key_column_usage AS kcu "
    "ON kcu.constraint_name = tc.constraint_name "
    "AND kcu.table_schema = tc.table_schema AND kcu.table_name = tc.table_name "
    "WHERE tc.table_schema = 'public' AND tc.table_name = :table "
    "AND tc.constraint_type = 'PRIMARY KEY' ORDER BY kcu.ordinal_position"
)


@dataclass(frozen=True)
class ProvisioningRecord:
    """Non-secret identity of the disposable cluster (required record keys)."""

    run_id: str
    client_host: str
    client_port: int
    server_host: str
    server_port: int
    driver: str
    admin_role: str
    test_role: str
    maintenance_db: str
    marker_db: str
    anchor_db: str
    db_prefix: str
    system_identifier: str


def load_provisioning(path: str | Path) -> ProvisioningRecord:
    """Load and validate the provisioning record; offline, fail closed."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise TargetRejectedError(
            "provisioning record is missing or unreadable"
        ) from exc
    if not isinstance(raw, dict):
        raise TargetRejectedError("provisioning record must be a JSON object")
    missing = [key for key in _RECORD_KEYS if key not in raw]
    if missing:
        raise TargetRejectedError(
            "provisioning record missing required keys: " + ", ".join(missing)
        )
    for key in _RECORD_TEXT_KEYS:
        value = raw[key]
        if not isinstance(value, str) or not value:
            raise TargetRejectedError(
                f"provisioning field {key} must be non-empty text"
            )
    for key in ("client_port", "server_port"):
        value = raw[key]
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 1 <= value <= 65535
        ):
            raise TargetRejectedError(f"provisioning field {key} must be a valid port")
    sysid = raw["system_identifier"]
    if isinstance(sysid, bool) or not isinstance(sysid, (str, int)):
        raise TargetRejectedError("provisioning system_identifier must be text or int")
    sysid = str(sysid)
    if not _DIGITS_RE.fullmatch(sysid):
        raise TargetRejectedError("provisioning system_identifier must be numeric")
    if raw["driver"] != _DRIVER:
        raise TargetRejectedError("provisioning driver is not the supported driver")
    if raw["admin_role"] == raw["test_role"]:
        raise TargetRejectedError("provisioning admin and test roles must differ")
    for key in ("admin_role", "test_role", "maintenance_db", "marker_db", "anchor_db"):
        if not _IDENTIFIER_RE.fullmatch(raw[key]):
            raise TargetRejectedError(
                f"provisioning field {key} is not a safe identifier"
            )
    if not _PREFIX_RE.fullmatch(raw["db_prefix"]):
        raise TargetRejectedError(
            "provisioning db_prefix is not a safe identifier prefix"
        )
    record = ProvisioningRecord(
        run_id=raw["run_id"],
        client_host=raw["client_host"],
        client_port=raw["client_port"],
        server_host=raw["server_host"],
        server_port=raw["server_port"],
        driver=raw["driver"],
        admin_role=raw["admin_role"],
        test_role=raw["test_role"],
        maintenance_db=raw["maintenance_db"],
        marker_db=raw["marker_db"],
        anchor_db=raw["anchor_db"],
        db_prefix=raw["db_prefix"],
        system_identifier=sysid,
    )
    if len(record.anchor_db) > 63:
        raise TargetRejectedError(
            "database name exceeds the PostgreSQL identifier limit"
        )
    if record.anchor_db in PROTECTED_DB_NAMES or not _run_name_re(record).fullmatch(
        record.anchor_db
    ):
        raise TargetRejectedError("provisioning anchor_db is not run-scoped disposable")
    return record


def parse_target_url(url: str, record: ProvisioningRecord, *, role: str) -> URL:
    """Validate a cluster URL offline; exact endpoint, role pair and name."""
    if role not in ("test", "admin"):
        raise TargetRejectedError("unknown URL role kind")
    if not isinstance(url, str) or not url:
        raise TargetRejectedError("URL must be a non-empty string")
    try:
        parsed = make_url(url)
    except (ArgumentError, ValueError) as exc:
        raise TargetRejectedError("URL is not parseable") from exc
    if parsed.drivername != _DRIVER:
        raise TargetRejectedError("URL driver is not allowed")
    if parsed.host != record.client_host:
        raise TargetRejectedError("URL host is not the provisioned client endpoint")
    if parsed.port != record.client_port:
        raise TargetRejectedError("URL port is not the provisioned client endpoint")
    if parsed.query:
        raise TargetRejectedError("URL query parameters are forbidden")
    if not parsed.password:
        raise TargetRejectedError("URL password must be present")
    expected_role = record.test_role if role == "test" else record.admin_role
    if parsed.username != expected_role:
        raise TargetRejectedError("URL role does not match the URL kind")
    database = parsed.database
    if not database:
        raise TargetRejectedError("URL database must be present")
    if role == "admin":
        if database != record.maintenance_db:
            raise TargetRejectedError("admin URL database must be the maintenance DB")
    else:
        if len(database) > 63:
            raise TargetRejectedError(
                "database name exceeds the PostgreSQL identifier limit"
            )
        if database in PROTECTED_DB_NAMES or not _run_name_re(record).fullmatch(
            database
        ):
            raise TargetRejectedError("test URL database is not run-scoped disposable")
    return parsed


def _run_name_re(record: ProvisioningRecord) -> re.Pattern[str]:
    return re.compile(rf"^{re.escape(record.db_prefix)}[a-z0-9_]{{1,40}}$")


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _addr_host(value: object) -> str:
    """Canonical host text: inet may carry a /32 or /128 host mask."""
    return str(value).split("/", 1)[0]


def _require_identity(report: dict[str, bool]) -> None:
    failed = [key for key, value in report.items() if value is not True]
    if failed:
        raise IdentityMismatchError(
            "identity verification failed: " + ", ".join(failed)
        )


def _json_cell(value: Any) -> Any:
    """Stable JSON coercion: dates ISO, Decimal str, None stays distinct."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, UUID):
        return str(value)
    return str(value)


def _sha256(payload: Any) -> str:
    encoded = json.dumps(payload, separators=(",", ":"), default=_json_cell)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@contextmanager
def _internal_engine(url: URL) -> Iterator[Engine]:
    """Short-lived guard engine; always disposed so no idle backend lingers."""
    engine = create_engine(url, future=True)
    try:
        yield engine
    finally:
        engine.dispose()


class GuardedCluster:
    """Verified, ownership-tracked access to the disposable refactor cluster."""

    def __init__(self, target_url: str, admin_url: str, provisioning_path: str) -> None:
        self._record = load_provisioning(provisioning_path)
        self._target_url = parse_target_url(target_url, self._record, role="test")
        self._admin_url = parse_target_url(admin_url, self._record, role="admin")
        self._name_re = _run_name_re(self._record)
        self._verified = False

    @classmethod
    def from_env(cls) -> GuardedCluster:
        """Build from the three explicit env vars; absent or invalid raises."""
        values: dict[str, str] = {}
        for key in (ENV_TARGET_URL, ENV_ADMIN_URL, ENV_PROVISIONING):
            value = os.environ.get(key)
            if not value:
                raise TargetRejectedError(
                    "required guard environment configuration is absent or empty"
                )
            values[key] = value
        return cls(
            values[ENV_TARGET_URL], values[ENV_ADMIN_URL], values[ENV_PROVISIONING]
        )

    @property
    def record(self) -> ProvisioningRecord:
        return self._record

    def _marker_url(self) -> URL:
        return self._target_url.set(database=self._record.marker_db)

    def _check_name(self, name: str) -> None:
        if isinstance(name, str) and len(name) > 63:
            raise TargetRejectedError(
                "database name exceeds the PostgreSQL identifier limit"
            )
        if (
            not isinstance(name, str)
            or not self._name_re.fullmatch(name)
            or name in PROTECTED_DB_NAMES
        ):
            raise TargetRejectedError("database name is not run-scoped disposable")

    def _admin_identity(self) -> dict[str, bool]:
        with _internal_engine(self._admin_url) as engine, engine.connect() as conn:
            return self._connection_identity(conn)

    def _connection_identity(self, conn) -> dict[str, bool]:
        rec = self._record
        addr, port, database, current, session_user, sysid = conn.execute(
            text(_ADMIN_IDENTITY_SQL)
        ).one()
        return {
            "admin_server_addr": _addr_host(addr) == _addr_host(rec.server_host),
            "admin_server_port": port == rec.server_port,
            "admin_database": database == rec.maintenance_db,
            "admin_current_user": current == rec.admin_role,
            "admin_session_user": session_user == rec.admin_role,
            "admin_system_identifier": str(sysid) == rec.system_identifier,
        }

    def verify(self) -> dict[str, bool]:
        """SELECT-only identity protocol: admin, marker run row, target."""
        report = self._admin_identity()
        _require_identity(report)
        with (
            _internal_engine(self._marker_url()) as engine,
            engine.connect() as conn,
        ):
            row = conn.execute(
                text(
                    "SELECT run_id, system_identifier FROM run_registry "
                    "WHERE run_id = :run_id"
                ),
                {"run_id": self._record.run_id},
            ).one_or_none()
        report["marker_run_id"] = row is not None and row[0] == self._record.run_id
        report["marker_system_identifier"] = (
            row is not None and str(row[1]) == self._record.system_identifier
        )
        _require_identity(report)
        with _internal_engine(self._target_url) as engine, engine.connect() as conn:
            addr, port, database, current, session_user = conn.execute(
                text(_TARGET_IDENTITY_SQL)
            ).one()
        rec = self._record
        report["target_server_addr"] = _addr_host(addr) == _addr_host(rec.server_host)
        report["target_server_port"] = port == rec.server_port
        report["target_database"] = database == self._target_url.database
        report["target_current_user"] = current == rec.test_role
        report["target_session_user"] = session_user == rec.test_role
        _require_identity(report)
        self._verified = True
        return report

    def target_engine(self, database: str) -> Engine:
        """Engine for an allowlisted run-scoped DB; caller owns disposal."""
        self._check_name(database)
        return create_engine(self._target_url.set(database=database), future=True)

    def _register(self, name: str) -> None:
        with _internal_engine(self._marker_url()) as engine, engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO db_ownership (dbname, run_id, created_at) "
                    "VALUES (:name, :run_id, now())"
                ),
                {"name": name, "run_id": self._record.run_id},
            )

    def _check_ownership(self, name: str) -> None:
        with _internal_engine(self._marker_url()) as engine, engine.connect() as conn:
            row = conn.execute(
                text("SELECT run_id FROM db_ownership WHERE dbname = :name"),
                {"name": name},
            ).one_or_none()
        if row is None or row[0] != self._record.run_id:
            raise OwnershipError("database is not registered to this run")

    def _release(self, name: str) -> None:
        with _internal_engine(self._marker_url()) as engine, engine.begin() as conn:
            conn.execute(
                text(
                    "DELETE FROM db_ownership WHERE dbname = :name AND run_id = :run_id"
                ),
                {"name": name, "run_id": self._record.run_id},
            )

    def create_database(self, name: str) -> None:
        """Create a fresh run-scoped DB (test-role owner) and register it."""
        self._check_name(name)
        if not self._verified:
            self.verify()
        with _internal_engine(self._admin_url) as engine:
            with engine.connect() as conn:
                exists = conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :name"),
                    {"name": name},
                ).scalar()
            if exists is not None:
                raise OwnershipError("database already exists; refusing to recreate")
            with engine.connect() as conn:
                conn = conn.execution_options(isolation_level="AUTOCOMMIT")
                _require_identity(self._connection_identity(conn))
                conn.execute(
                    text(
                        f"CREATE DATABASE {_quote_ident(name)} "
                        f"OWNER {_quote_ident(self._record.test_role)}"
                    )
                )
        try:
            self._register(name)
        except Exception:
            self._guarded_drop(name, require_ownership=False)
            raise

    def _guarded_drop(
        self, name: str, *, require_ownership: bool, drain_timeout: float = 0.0
    ) -> None:
        _require_identity(self._admin_identity())
        if require_ownership:
            self._check_ownership(name)
        with _internal_engine(self._admin_url) as engine:
            with engine.connect() as conn:
                exists = conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :name"),
                    {"name": name},
                ).scalar()
                if exists is None:
                    raise OwnershipError(
                        "database does not exist; refusing blind teardown"
                    )
                others_sql = text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = :name AND pid <> pg_backend_pid()"
                )
                others = conn.execute(others_sql, {"name": name}).scalar()
                if others and drain_timeout > 0:
                    # Bounded NATURAL drain only: wait for the caller's already
                    # issued close to be reaped server-side; never force it.
                    deadline = monotonic() + drain_timeout
                    while others and monotonic() < deadline:
                        # PostgreSQL caches pg_stat_activity for the transaction.
                        # End this read-only snapshot before rechecking callers.
                        conn.rollback()
                        sleep(0.1)
                        others = conn.execute(others_sql, {"name": name}).scalar()
            if others:
                raise OwnershipError("other backends are connected; refusing teardown")
            with engine.connect() as conn:
                conn = conn.execution_options(isolation_level="AUTOCOMMIT")
                _require_identity(self._connection_identity(conn))
                conn.execute(text(f"DROP DATABASE {_quote_ident(name)}"))
            if require_ownership:
                self.reconcile_absent(name)

    def reconcile_absent(self, name: str) -> None:
        """Finalize interrupted cleanup only for an owned, confirmed absent DB."""
        self._check_name(name)
        self._check_ownership(name)
        with _internal_engine(self._admin_url) as engine, engine.connect() as conn:
            _require_identity(self._connection_identity(conn))
            if (
                conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :name"),
                    {"name": name},
                ).scalar()
                is not None
            ):
                raise OwnershipError("database still exists; retaining ownership")
            self._release(name)

    def drop_database(self, name: str, *, drain_timeout: float = 0.0) -> None:
        """Guarded teardown: identity + this-run ownership + no other backends.

        ``drain_timeout > 0`` polls briefly for a NATURAL backend drain after
        the caller's dispose; it never terminates or forces a disconnect.
        """
        self._check_name(name)
        self._guarded_drop(name, require_ownership=True, drain_timeout=drain_timeout)

    def owned_databases(self) -> list[str]:
        """Names registered to this run in the marker ownership table."""
        with _internal_engine(self._marker_url()) as engine, engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT dbname FROM db_ownership WHERE run_id = :run_id "
                    "ORDER BY dbname"
                ),
                {"run_id": self._record.run_id},
            ).scalars()
            return list(rows)

    def database_digest(self, engine: Engine) -> dict[str, Any]:
        """Stable schema/row fingerprints; caller keeps engine ownership."""
        with engine.connect() as conn:
            schema_rows = [tuple(row) for row in conn.execute(text(_SCHEMA_SQL))]
            tables = conn.execute(text(_TABLES_SQL)).scalars().all()
            row_counts: dict[str, int] = {}
            payload: list[Any] = []
            for table in tables:
                pk = (
                    conn.execute(text(_PRIMARY_KEY_SQL), {"table": table})
                    .scalars()
                    .all()
                )
                columns = pk or [row[1] for row in schema_rows if row[0] == table]
                order = ", ".join(_quote_ident(column) for column in columns)
                rows = conn.execute(
                    text(f"SELECT * FROM {_quote_ident(table)} ORDER BY {order}")
                ).all()
                row_counts[table] = len(rows)
                payload.append([table, [list(row) for row in rows]])
        schema = sorted(schema_rows, key=lambda row: (row[0], row[1], row[2]))
        return {
            "schema_sha256": _sha256(schema),
            "rows_sha256": _sha256(payload),
            "row_counts": row_counts,
        }


@contextmanager
def isolated_session(engine: Engine) -> Iterator[Session]:
    """Session whose work is ALWAYS rolled back on exit (commit = savepoint)."""
    connection = engine.connect()
    try:
        outer = connection.begin()
        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
            autoflush=False,
            expire_on_commit=False,
        )
        try:
            yield session
        finally:
            session.close()
            outer.rollback()
    finally:
        connection.close()
