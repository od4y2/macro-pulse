"""Isolation checks for the test harness. Only the final test uses PostgreSQL."""

from unittest.mock import Mock

import disposable_postgres as pg
import pytest
from sqlalchemy import select

from macropulse.db.models import Country


@pytest.fixture()
def local_environment(monkeypatch):
    monkeypatch.delenv("MACROPULSE_TEST_DB_URL", raising=False)
    monkeypatch.delenv("PGSERVICE", raising=False)
    monkeypatch.setenv("DOCKER_HOST", "unix:///test/docker.sock")


@pytest.mark.parametrize(
    ("key", "value", "reason"),
    [
        (
            "MACROPULSE_TEST_DB_URL",
            "postgresql://localhost/dev",
            "MACROPULSE_TEST_DB_URL",
        ),
        ("PGSERVICE", "other-cluster", "PGSERVICE"),
        ("DOCKER_HOST", "tcp://remote.invalid:2376", "local Docker socket"),
    ],
)
def test_refuse_overrides_before_docker(
    local_environment, monkeypatch, key, value, reason
):
    docker = Mock(side_effect=AssertionError("Docker must not be contacted"))
    monkeypatch.setattr(pg, "_docker", docker)
    monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError, match=reason), pg.disposable_databases():
        pytest.fail("unsafe override was accepted")
    docker.assert_not_called()


@pytest.mark.parametrize("field", [0, 1, 2], ids=["database", "user", "cluster"])
def test_connection_identity_rechecked_after_reconnect(monkeypatch, field):
    listeners = {}

    def capture_listener(engine, event):
        return lambda fn: listeners.setdefault(event, fn)

    monkeypatch.setattr(pg, "create_engine", Mock())
    monkeypatch.setattr(pg.event, "listens_for", capture_listener)
    pg._engine(5432, "worker", "synthetic", "test_main")
    verify = listeners["connect"]
    connection = Mock()
    identity = ["test_main", "worker", "worker"]
    connection.execute.return_value.fetchone.return_value = tuple(identity)
    verify(connection, None)
    identity[field] = "unrelated"
    connection.execute.return_value.fetchone.return_value = tuple(identity)
    with pytest.raises(RuntimeError, match="unrelated PostgreSQL cluster"):
        verify(connection, None)
    assert connection.rollback.call_count == 2


@pytest.mark.parametrize("bad_port", [True, False], ids=["port", "schema"])
def test_stop_exact_container_on_setup_error(local_environment, monkeypatch, bad_port):
    calls = []

    def fake_docker(*args, **kwargs):
        assert args[:2] == ("--host", "unix:///test/docker.sock")
        calls.append(args[2:])
        if args[2] == "run":
            return "fixture-container"
        if args[2] == "port":
            return "0.0.0.0:55432" if bad_port else "127.0.0.1:55432"
        return ""

    engine = Mock()
    monkeypatch.setattr(pg, "_docker", fake_docker)
    monkeypatch.setattr(pg, "_engine", engine)
    monkeypatch.setattr(
        pg.Base.metadata, "create_all", Mock(side_effect=RuntimeError("schema error"))
    )
    reason = "loopback" if bad_port else "schema error"
    with pytest.raises(RuntimeError, match=reason), pg.disposable_databases():
        pytest.fail("broken setup reached application code")
    assert calls[-1] == ("stop", "--timeout", "5", "fixture-container")
    if bad_port:
        engine.assert_not_called()
    else:
        engine.return_value.dispose.assert_called_once_with()


def test_postgres_nested_commits_stay_private_and_teardown_rolls_back(
    postgres_engines, request
):
    markers = select(Country.iso3).where(Country.iso3.in_(["ZZ1", "ZZ2", "ZZ3"]))

    def assert_private():
        with postgres_engines["test_main"].connect() as observer:
            assert not observer.scalars(markers).all()

    # Register first so the session fixture tears down before this last check.
    request.addfinalizer(assert_private)
    db = request.getfixturevalue("session")
    db.add(Country(iso3="ZZ1", name="first", rationale="synthetic"))
    db.commit()
    db.add(Country(iso3="ZZ2", name="discarded", rationale="synthetic"))
    db.flush()
    db.rollback()
    with db.begin_nested():
        db.add(Country(iso3="ZZ3", name="nested", rationale="synthetic"))
    db.commit()
    assert set(db.scalars(markers)) == {"ZZ1", "ZZ3"}
    assert_private()
