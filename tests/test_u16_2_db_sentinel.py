"""U16.2 requirement 6: sanitized DB sentinel panel (focused tests).

Uses ONLY disposable databases: a per-test SQLite file under pytest's
``tmp_path`` (auto-removed, engine disposed in a finally) and monkeypatched
fake engines for the PostgreSQL-specific paths. No original/local/Neon
database is ever contacted, and every statement the sentinel runs is a
SELECT (asserted via a cursor-event capture).
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from macropulse.ops.db_sentinel import build_sentinel

_NEON_HOST = "ep-super-long-branch-host-123456.us-east-2.aws.neon.tech"
_PG_URL = (
    f"postgresql+psycopg://admin:SUPERSECRET-pw@{_NEON_HOST}:5432/macropulse_u16_2"
)
_HEAD = "f2a9c4e71b38"
_MD5 = "f1690d1101d2ca5321f290d0af022137"


# --- disposable SQLite fixture ------------------------------------------------


@pytest.fixture()
def sqlite_engine(tmp_path):
    """A throwaway file DB with the two sentinel tables; teardown guaranteed."""
    engine = create_engine(f"sqlite:///{tmp_path / 'sentinel_fixture.db'}", future=True)
    with engine.begin() as conn:
        conn.execute(
            text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        )
        conn.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": _HEAD})
        conn.execute(
            text(
                "CREATE TABLE normalized_observations "
                "(id INTEGER PRIMARY KEY, indicator_id TEXT, value REAL)"
            )
        )
        rows = [
            (1, "account_ownership_pct", 61.0),
            (2, "cpi_inflation", None),
            (3, "policy_rate", 4.5),
            (4, "gdp_real_level", 100.0),
            (5, "policy_rate_international", 3.0),
        ]
        for row_id, indicator, value in rows:
            conn.execute(
                text(
                    "INSERT INTO normalized_observations (id, indicator_id, value) "
                    "VALUES (:id, :i, :v)"
                ),
                {"id": row_id, "i": indicator, "v": value},
            )
    try:
        yield engine
    finally:
        engine.dispose()


# --- monkeypatched fake engine (PostgreSQL paths, no real connection) ---------


class _FakeResult:
    def __init__(self, value):
        self._value = value

    def scalar(self):
        return self._value


class _FakeConn:
    """Answers keyed by SQL prefix; an Exception value simulates a failure."""

    def __init__(self, answers):
        self._answers = answers
        self.executed: list[str] = []
        self.rollbacks = 0

    def execute(self, stmt):
        sql = str(stmt)
        self.executed.append(sql)
        for prefix, value in self._answers.items():
            if sql.startswith(prefix):
                if isinstance(value, Exception):
                    raise value
                return _FakeResult(value)
        raise OperationalError(sql, {}, Exception("relation does not exist"))

    def rollback(self):
        self.rollbacks += 1

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeEngine:
    def __init__(self, url, answers, dialect="postgresql"):
        self.url = make_url(url)
        self.dialect = SimpleNamespace(name=dialect)
        self.conn = _FakeConn(answers)

    def connect(self):
        return self.conn


def _pg_answers(head=_HEAD, count=15771, md5=_MD5):
    answers = {}
    if head is not None:
        answers["SELECT version_num"] = head
    if count is not None:
        answers["SELECT count(*)"] = count
    if md5 is not None:
        answers["SELECT md5("] = md5
    return answers


# --- SQLite fixture tests ------------------------------------------------------


def test_sqlite_defaults_counts_and_omitted_md5(sqlite_engine):
    sentinel = build_sentinel(sqlite_engine, env={})
    assert sentinel["alias"] == "local-dev"
    assert sentinel["branch"] == ""
    assert sentinel["host_tail"] == ""  # SQLite file: no host at all
    assert sentinel["dbname"].endswith("sentinel_fixture.db")
    assert sentinel["alembic_head"] == _HEAD
    assert sentinel["normalized_observations"] == 5
    # md5/string_agg are PostgreSQL-only: the fingerprint is OMITTED, not guessed.
    assert "preserved_md5" not in sentinel


def test_sqlite_env_labels_and_read_only(sqlite_engine):
    statements: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(sqlite_engine, "before_cursor_execute", capture)
    try:
        sentinel = build_sentinel(
            sqlite_engine,
            env={
                "MACROPULSE_DB_ALIAS": "u16-2-staging",
                "MACROPULSE_NEON_BRANCH": "macropulse-u16-2-staging",
            },
        )
    finally:
        event.remove(sqlite_engine, "before_cursor_execute", capture)
    assert sentinel["alias"] == "u16-2-staging"
    assert sentinel["branch"] == "macropulse-u16-2-staging"
    assert statements
    assert all(s.lstrip().upper().startswith("SELECT") for s in statements)
    # Nothing changed in the disposable DB.
    with sqlite_engine.connect() as conn:
        assert (
            conn.execute(text("SELECT count(*) FROM normalized_observations")).scalar()
            == 5
        )
        assert (
            conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            == _HEAD
        )


def test_sqlite_empty_db_omits_optional_fields(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'empty.db'}", future=True)
    try:
        sentinel = build_sentinel(engine, env={})
        assert sentinel["alias"] == "local-dev"
        assert "alembic_head" not in sentinel
        assert "normalized_observations" not in sentinel
        assert "preserved_md5" not in sentinel
    finally:
        engine.dispose()


# --- fake PostgreSQL engine tests ----------------------------------------------


def test_pg_full_sentinel_and_md5_definition():
    engine = _FakeEngine(_PG_URL, _pg_answers())
    sentinel = build_sentinel(engine, env={})
    assert sentinel == {
        "alias": "local-dev",
        "branch": "",
        "host_tail": _NEON_HOST[-12:],
        "dbname": "macropulse_u16_2",
        "alembic_head": _HEAD,
        "normalized_observations": 15771,
        "preserved_md5": _MD5,
    }
    md5_sql = next(s for s in engine.conn.executed if s.startswith("SELECT md5("))
    assert "gdp_real_level" in md5_sql and "policy_rate_international" in md5_sql
    assert "NOT IN" in md5_sql and "ORDER BY id" in md5_sql


def test_pg_no_secrets_ever():
    engine = _FakeEngine(_PG_URL, _pg_answers())
    dump = json.dumps(build_sentinel(engine, env={}))
    assert "SUPERSECRET-pw" not in dump
    assert "admin" not in dump
    assert _NEON_HOST not in dump
    assert "postgresql" not in dump and "://" not in dump
    assert len(engine.url.host) > 12  # the full host is genuinely longer
    sentinel = build_sentinel(engine, env={})
    assert sentinel["host_tail"] == _NEON_HOST[-12:]
    assert len(sentinel["host_tail"]) <= 12


def test_pg_missing_tables_omitted_and_connection_reusable():
    engine = _FakeEngine(_PG_URL, {})
    sentinel = build_sentinel(engine, env={})
    assert set(sentinel) == {"alias", "branch", "host_tail", "dbname"}
    # Each failed probe rolled back so the next probe could still run.
    assert engine.conn.rollbacks == 3
    assert len(engine.conn.executed) == 3


def test_pg_md5_failure_omits_only_fingerprint():
    answers = _pg_answers(md5=OperationalError("md5", {}, Exception("boom")))
    engine = _FakeEngine(_PG_URL, answers)
    sentinel = build_sentinel(engine, env={})
    assert sentinel["alembic_head"] == _HEAD
    assert sentinel["normalized_observations"] == 15771
    assert "preserved_md5" not in sentinel


def test_non_pg_dialect_never_runs_md5():
    engine = _FakeEngine(_PG_URL, _pg_answers(), dialect="sqlite")
    sentinel = build_sentinel(engine, env={})
    assert "preserved_md5" not in sentinel
    assert not any(s.startswith("SELECT md5(") for s in engine.conn.executed)


def test_env_defaults_to_os_environ(monkeypatch, sqlite_engine):
    monkeypatch.delenv("MACROPULSE_DB_ALIAS", raising=False)
    monkeypatch.delenv("MACROPULSE_NEON_BRANCH", raising=False)
    sentinel = build_sentinel(sqlite_engine)
    assert sentinel["alias"] == "local-dev"
    assert sentinel["branch"] == ""
    monkeypatch.setenv("MACROPULSE_DB_ALIAS", "website-prod")
    monkeypatch.setenv("MACROPULSE_NEON_BRANCH", "main")
    sentinel = build_sentinel(sqlite_engine)
    assert sentinel["alias"] == "website-prod"
    assert sentinel["branch"] == "main"
