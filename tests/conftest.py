"""Shared fixtures. PostgreSQL integration runs never use application databases."""

from __future__ import annotations

import pytest
from disposable_postgres import disposable_databases
from sqlalchemy.orm import Session


def pytest_addoption(parser):
    parser.addoption(
        "--postgres",
        action="store_true",
        help="Run integration tests on a fresh local Docker postgres:16-alpine container.",
    )


@pytest.fixture(scope="session")
def postgres_engines(pytestconfig):
    if not pytestconfig.getoption("--postgres"):
        pytest.skip("use --postgres to run with disposable Docker PostgreSQL")
    with disposable_databases() as engines:
        yield engines


@pytest.fixture()
def session(postgres_engines):
    """Isolate tests even when the application commits or rolls back internally."""
    with postgres_engines["test_main"].connect() as connection:
        outer = connection.begin()
        try:
            with Session(
                bind=connection,
                join_transaction_mode="create_savepoint",
                autoflush=False,
                expire_on_commit=False,
            ) as db:
                yield db
        finally:
            outer.rollback()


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
