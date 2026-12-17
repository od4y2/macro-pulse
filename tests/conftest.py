"""Shared pytest fixtures: guarded disposable test databases (R01, T1).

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
Each test gets a fresh run-scoped database created and dropped through the
guard (identity + ownership revalidated; no IF EXISTS, no FORCE).
"""

from __future__ import annotations

import itertools
import os

import pytest
from refactor_db_guard import (
    ENV_ADMIN_URL,
    ENV_PROVISIONING,
    ENV_TARGET_URL,
    GuardedCluster,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from macropulse.db.models import Base

_DB_COUNTER = itertools.count(1)
_GUARD_ENV_KEYS = (ENV_TARGET_URL, ENV_ADMIN_URL, ENV_PROVISIONING)


def _guard_env_absent() -> bool:
    """True only when ALL THREE guard vars are absent (skip is then safe)."""
    return not any(os.environ.get(k) for k in _GUARD_ENV_KEYS)


@pytest.fixture()
def session():
    """A session on a fresh run-scoped disposable database (guarded).

    Skips only when all guard vars are absent or the configured cluster is
    unreachable; PARTIAL presence, invalid configuration or a server-identity
    mismatch RAISES (never skips, never writes).
    """
    if _guard_env_absent():
        pytest.skip("guarded disposable cluster not configured (R01)")
    # Partial presence or invalid config: from_env RAISES (fail closed).
    cluster = GuardedCluster.from_env()
    try:
        cluster.verify()
    except (OSError, SQLAlchemyError):
        pytest.skip("disposable refactor cluster not reachable")

    name = f"{cluster.record.db_prefix}suite_{os.getpid()}_{next(_DB_COUNTER)}"
    cluster.create_database(name)
    engine = cluster.target_engine(name)
    try:
        Base.metadata.create_all(engine)
        factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        s = factory()
        try:
            yield s
        finally:
            s.close()
    finally:
        engine.dispose()
        # drain_timeout tolerates the transient server-side backend reaping
        # after dispose(); the guard still refuses if backends persist (no force).
        cluster.drop_database(name, drain_timeout=2.0)


@pytest.fixture()
def seeded(session):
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
