"""Shared pytest fixtures: guarded disposable test databases (R01, T1; R08).

The legacy implicit ``database_url()`` fallback, string slicing and
fixed-name ``DROP DATABASE IF EXISTS macropulse_test`` startup are replaced
by the run-scoped fail-closed guard (``tests/refactor_db_guard.py``) against
an independently provisioned disposable cluster. Configuration is explicit:
``MACROPULSE_TEST_DB_URL`` + ``MACROPULSE_REFACTOR_ADMIN_URL`` +
``MACROPULSE_REFACTOR_PROVISIONING``. When ALL THREE guard variables are
absent, DB-backed tests skip so unit tests stay runnable without Docker;
PARTIAL presence or present-but-invalid configuration RAISES before any
connection (fail closed, never a silent skip — a typo'd gated run must not
go green by skipping all DB coverage). No env resolution or connection
happens at import/collection time.

R08 (T1) reuse: tests whose work is purely transactional ORM share ONE
guarded database per pytest worker (``_worker_db``); each test joins it
through ``refactor_db_guard.isolated_session`` — an outer transaction with
SQLAlchemy savepoints (``join_transaction_mode="create_savepoint"``), so
``session.commit()`` releases a savepoint and NOTHING ever commits to the
database; teardown always rolls back. Modules that open extra
sessions/engines on the session's bind, run DDL/migrations, need REAL
commits across connections or issue transaction-control statements such as
``SET TRANSACTION ISOLATION LEVEL`` (``DEDICATED_DB_MODULES``) keep the R01
fresh-database-per-test path; ``real_session`` exposes that path explicitly.
PostgreSQL sequences are nontransactional and are NOT reset between reused
tests — no test may assume absolute id values. Every create/drop still goes
through the guard (identity + ownership revalidated; no IF EXISTS, no FORCE).
"""

from __future__ import annotations

import itertools
import os
from contextlib import ExitStack, contextmanager

import pytest
from refactor_db_guard import (
    ENV_ADMIN_URL,
    ENV_PROVISIONING,
    ENV_TARGET_URL,
    GuardedCluster,
    isolated_session,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from macropulse.db.models import Base

_DB_COUNTER = itertools.count(1)
_GUARD_ENV_KEYS = (ENV_TARGET_URL, ENV_ADMIN_URL, ENV_PROVISIONING)

# Modules whose tests need REAL commits, separate clients/engines on the
# session's bind, DDL/migrations or nontransactional transaction-control
# statements — they keep a dedicated fresh guarded database per test (R01
# behavior). Classification evidence: R08 timings.md. test_api_service drives
# the real API, whose requests open a REPEATABLE READ snapshot via raw
# ``SET TRANSACTION`` (api/snapshot.py begin_snapshot) as the FIRST statement;
# inside the reuse path's already-open outer transaction PostgreSQL raises
# psycopg.errors.ActiveSqlTransaction (R08 AFTER-subset repair evidence).
DEDICATED_DB_MODULES = frozenset(
    {"test_r03_paid_boundary", "test_r04_snapshot", "test_api_service"}
)


def _guard_env_absent() -> bool:
    """True only when ALL THREE guard vars are absent (skip is then safe)."""
    return not any(os.environ.get(k) for k in _GUARD_ENV_KEYS)


def is_dedicated_module(module_name: str) -> bool:
    """True when tests in this module need a dedicated fresh database."""
    return module_name.rsplit(".", 1)[-1] in DEDICATED_DB_MODULES


def _verified_cluster() -> GuardedCluster:
    """from_env + verify with the R01 skip/fail-closed semantics."""
    # Partial presence or invalid config: from_env RAISES (fail closed).
    cluster = GuardedCluster.from_env()
    try:
        cluster.verify()
    except (OSError, SQLAlchemyError):
        pytest.skip("disposable refactor cluster not reachable")
    return cluster


@contextmanager
def _guarded_engine(cluster, name):
    """Register cleanup only after creation, before engine setup can fail."""
    with ExitStack() as cleanup:
        cluster.create_database(name)
        cleanup.callback(cluster.drop_database, name, drain_timeout=2.0)
        engine = cluster.target_engine(name)
        cleanup.callback(engine.dispose)
        Base.metadata.create_all(engine)
        yield engine


def _fresh_db_session():
    """R01 path: fresh guarded database, real commits, dropped on exit."""
    cluster = _verified_cluster()
    name = f"{cluster.record.db_prefix}suite_{os.getpid()}_{next(_DB_COUNTER)}"
    with _guarded_engine(cluster, name) as engine:
        factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        s = factory()
        try:
            yield s
        finally:
            s.close()


@pytest.fixture(scope="session")
def _worker_db():
    """ONE guarded disposable database per pytest worker (R08, T1).

    Created once with the schema installed once; eligible tests join it via
    isolated_session (outer transaction + savepoints, always rolled back).
    """
    if _guard_env_absent():
        pytest.skip("guarded disposable cluster not configured (R01)")
    cluster = _verified_cluster()
    # DISTINCT ``worker_`` stem (NOT the transient ``suite_{pid}_{n}`` namespace
    # used by _fresh_db_session): the worker DB lives for the whole session, so
    # it must never collide with a fresh per-test DB — including the private
    # conftest copy the R01 safety probes exec (its own counter restarts at 1
    # under the SAME pid). Sharing the suite_ namespace made the full-suite
    # R01 run-scoped-names probe hit OwnershipError "database already exists".
    name = f"{cluster.record.db_prefix}worker_{os.getpid()}"
    with _guarded_engine(cluster, name) as engine:
        yield cluster, engine, name


def _direct_call_session():
    """Zero-argument direct-invocation surface (the historical R01 session()).

    test_r04_snapshot.py's ``second_session`` fixture and the R01 safety
    probes drive ``session.__wrapped__()`` with NO arguments; that surface
    always means a FRESH dedicated guarded database per invocation (R01
    behavior: run-scoped name, real commits, guarded drop on close).
    """
    if _guard_env_absent():
        pytest.skip("guarded disposable cluster not configured (R01)")
    yield from _fresh_db_session()


@pytest.fixture()
def session(request):
    """A session on a guarded disposable database.

    Default (eligible modules): the reused per-worker database; the test's
    work lives in an outer transaction with savepoints and is ALWAYS rolled
    back on teardown. DEDICATED_DB_MODULES: a fresh database per test with
    real commits (R01). Skips only when all guard vars are absent or the
    configured cluster is unreachable; PARTIAL presence, invalid config or
    a server-identity mismatch RAISES (never skips, never writes).
    """
    if _guard_env_absent():
        pytest.skip("guarded disposable cluster not configured (R01)")
    module_name = getattr(getattr(request.node, "module", None), "__name__", "")
    if is_dedicated_module(module_name):
        yield from _fresh_db_session()
        return
    _, engine, _ = request.getfixturevalue("_worker_db")
    with isolated_session(engine) as s:
        yield s


# ``request`` MUST stay a required parameter: pytest only injects fixture
# arguments without defaults (getfuncargnames), so a ``request=None`` default
# would silently route EVERY test to the dedicated path (measured in R08
# repair #2: 263 per-test creates). The pre-R08 zero-argument direct-call
# surface is preserved by pointing the fixture wrapper's introspection
# attribute at the dedicated-path generator; pytest executes fixtures via
# FixtureFunctionDefinition._fixture_function, never via __wrapped__.
session.__wrapped__ = _direct_call_session


@pytest.fixture()
def real_session():
    """A session on a FRESH dedicated guarded database (real commits).

    For tests that must observe committed data across connections or need
    nontransactional effects; always isolated from the reused worker DB.
    """
    if _guard_env_absent():
        pytest.skip("guarded disposable cluster not configured (R01)")
    yield from _fresh_db_session()


@pytest.fixture()
def seeded(session):
    return _seed_reference(session)


def _seed_reference(session):
    """Seed the minimal FK parents: USA, gdp_real_growth, one WB source.

    Shared by S06/S07 persistence tests (test_normalize.py,
    test_vintage_control.py).
    """
    from macropulse.catalog import CATALOG
    from macropulse.db.models import Country, Indicator, SourceCatalogEntry

    ind = next(i for i in CATALOG if i.indicator_id == "gdp_real_growth")
    session.add(Country(iso3="USA", name="United States", rationale="test"))
    session.add(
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
    session.flush()
    source = SourceCatalogEntry(
        system="world_bank",
        code="NY.GDP.MKTP.KD.ZG",
        role="primary",
        verified="confirmed",
        coverage="test",
        indicator_id=ind.indicator_id,
    )
    session.add(source)
    session.commit()
    return source
