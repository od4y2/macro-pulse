"""R11-C connection contracts. No network or personal configuration."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import URL

from macropulse.db import base

ROOT = Path(__file__).resolve().parents[1]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for key in list(os.environ):
        if (
            key.startswith(
                ("NEON_", "PG", "MACROPULSE_STAGING_", "MACROPULSE_RESTORE_")
            )
            or key == "DATABASE_URL"
        ):
            monkeypatch.delenv(key)


def target(port=5435, database="staging", host="127.0.0.1", **query):
    return URL.create(
        "postgresql+psycopg", host=host, port=port, database=database, query=query
    ).render_as_string()


def test_selection(monkeypatch):
    monkeypatch.setattr(base, "create_engine", lambda url, **kw: url)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        base.make_engine()
    monkeypatch.setenv("DATABASE_URL", "ordinary")
    assert base.make_engine() == "ordinary"
    monkeypatch.setenv("NEON_DATABASE_URL", "managed")
    assert base.make_engine() == "managed"
    assert base.make_engine("explicit") == "explicit"
    monkeypatch.setenv("NEON_DATABASE_URL", "  ")
    assert base.make_engine() == "ordinary"
    with pytest.raises(RuntimeError):
        base.make_engine("   ")
    monkeypatch.setenv("DATABASE_URL", "  ")
    with pytest.raises(RuntimeError):
        base.database_url()


def test_no_config_import():
    code = """
import sqlalchemy
def fail(*a, **kw):
    raise AssertionError("engine at import")
sqlalchemy.create_engine = fail
from macropulse.api.main import app
assert app.openapi()["paths"]["/health"]
"""
    env = {"PYTHONPATH": str(ROOT / "src"), "PATH": os.environ["PATH"]}
    result = subprocess.run(
        [sys.executable, "-B", "-c", code], env=env, capture_output=True, check=False
    )
    assert result.returncode == 0


@pytest.mark.parametrize("mode", ["offline", "online"])
def test_migration_url(monkeypatch, mode):
    from contextlib import nullcontext

    from alembic.config import Config
    from sqlalchemy.engine import make_url

    from alembic import context

    original = URL.create(
        "postgresql+psycopg",
        "example",
        uuid4().hex + "@%:/#",
        host="localhost",
        database="example",
    )
    monkeypatch.setenv("DATABASE_URL", original.render_as_string(False))
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.setattr(
        context, "config", Config(str(ROOT / "alembic.ini")), raising=False
    )
    monkeypatch.setattr(context, "is_offline_mode", lambda: mode == "offline")
    monkeypatch.setattr(context, "configure", lambda **kwargs: None)
    monkeypatch.setattr(context, "begin_transaction", nullcontext)
    monkeypatch.setattr(context, "run_migrations", lambda: None)

    def fake_engine(section, **kwargs):
        assert make_url(section["sqlalchemy.url"]) == original
        return type("Stub", (), {"connect": staticmethod(nullcontext)})()

    monkeypatch.setattr("sqlalchemy.engine_from_config", fake_engine)
    import runpy

    runpy.run_path(str(ROOT / "alembic/env.py"))
    assert make_url(context.config.get_main_option("sqlalchemy.url")) == original


@pytest.mark.parametrize(
    "name,argv",
    [
        ("u16_2_live_cases", []),
        ("u16_2_staging_union", ["union"]),
        ("u16_2_staging_union", ["restore-verify"]),
    ],
)
def test_missing_targets_before_io(name, argv, monkeypatch, tmp_path):
    mod = script(name)
    monkeypatch.setattr(mod, "OUT", tmp_path)
    monkeypatch.setattr(sys, "argv", [name, *argv])

    def reject(*args, **kwargs):
        pytest.fail("unexpected engine or personal settings read")

    monkeypatch.setattr(mod, "create_engine", reject)
    if hasattr(mod, "audit"):
        monkeypatch.setattr(mod.audit, "_connect", reject)
        monkeypatch.setattr(mod.audit, "_env_values", reject)
    with pytest.raises(SystemExit):
        mod.main()


@pytest.mark.parametrize(
    "bad",
    [
        target(5432, "macropulse"),
        target(5433, "restore"),
        target(5435, "unknown"),
        target(host="example.invalid"),
        target(hostaddr="192.0.2.1"),
        target(service="other"),
        target(dbname="other"),
        "   ",
        "malformed",
    ],
)
def test_wrong_staging_refused(bad, monkeypatch):
    mod = script("u16_2_staging_union")
    monkeypatch.setattr(mod, "create_engine", lambda *a, **kw: pytest.fail("engine"))
    monkeypatch.setenv("DATABASE_URL", target(5432, "macropulse"))
    monkeypatch.setenv(
        "NEON_DATABASE_URL_UNPOOLED",
        target(5432, "example", "example.neon.tech", sslmode="require"),
    )
    with pytest.raises(SystemExit):
        mod.phase_union(bad)


def test_swapped_sources_and_driver_override(monkeypatch):
    mod = script("u16_2_staging_union")
    monkeypatch.setattr(mod, "create_engine", lambda *a, **kw: pytest.fail("engine"))
    local = target(5432, "macropulse")
    remote = target(5432, "example", "example.neon.tech", sslmode="require")
    for left, right in [
        (target(), remote),
        (remote, local),
        (local, local),
        (local, target()),
        (local, remote + "&host=localhost"),
    ]:
        monkeypatch.setenv("DATABASE_URL", left)
        monkeypatch.setenv("NEON_DATABASE_URL_UNPOOLED", right)
        with pytest.raises(SystemExit):
            mod.phase_union(target())
    monkeypatch.setenv("NEON_DATABASE_URL_UNPOOLED", remote)
    monkeypatch.setenv("PGHOSTADDR", "192.0.2.1")
    with pytest.raises(SystemExit):
        mod.phase_union(target())


def test_offline_sql_and_online_refusal():
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": str(ROOT / "src")}
    for args, expected in [
        (["upgrade", "head", "--sql"], b"CREATE TABLE"),
        (["current"], b"Set DATABASE_URL"),
    ]:
        run = subprocess.run(
            [sys.executable, "-B", "-m", "alembic", *args],
            env=env,
            cwd=ROOT,
            check=False,
            capture_output=True,
        )
        assert (run.returncode == 0) == ("--sql" in args)
        assert expected in run.stdout + run.stderr


def test_audit_configuration_is_process_only(monkeypatch, tmp_path):
    audit = script("u16_1_parity_audit")
    monkeypatch.setattr(audit, "_REPO", tmp_path)
    monkeypatch.setattr(audit, "_connect", lambda *args: pytest.fail("engine"))
    (tmp_path / ".env.local").write_text("DATABASE_URL=ignored")
    assert audit._env_values() == {}
    with pytest.raises(SystemExit):
        audit.main()
    monkeypatch.setenv("DATABASE_URL", target())
    assert audit._env_values() == {"DATABASE_URL": target()}
    with pytest.raises(SystemExit):
        audit.main()


def test_valid_routes_stop_at_factory(monkeypatch, tmp_path):
    union = script("u16_2_staging_union")
    live = script("u16_2_live_cases")
    monkeypatch.setattr(union, "OUT", tmp_path)
    local = target(5432, "macropulse")
    remote = target(5432, "example", "example.neon.tech", sslmode="require")
    restore = target(5433, "restore")
    monkeypatch.setenv("DATABASE_URL", local)
    monkeypatch.setenv("NEON_DATABASE_URL_UNPOOLED", remote)
    monkeypatch.setenv("MACROPULSE_STAGING_URL", target())
    seen = []

    class Stop(Exception):
        pass

    def record(url, *args):
        seen.append(url)
        if len(seen) == 3:
            raise Stop

    monkeypatch.setattr(union, "create_engine", record)
    monkeypatch.setattr(sys, "argv", ["union-script", "union"])
    with pytest.raises(Stop):
        union.main()
    assert seen == [local, remote, target()]

    def halt(url, *args, **kwargs):
        seen.append(url)
        raise Stop

    monkeypatch.setattr(live, "create_engine", halt)
    monkeypatch.setattr(sys, "argv", ["live"])
    with pytest.raises(Stop):
        live.main()
    assert seen[-1] == target()
    monkeypatch.setattr(union.audit, "_connect", halt)
    with pytest.raises(SystemExit):
        union.phase_restore_verify(target())
    with pytest.raises(Stop):
        union.phase_restore_verify(restore)
    assert seen[-1] == remote


@pytest.mark.parametrize(
    "bad",
    [
        target(5432, "db", "example.neon.tech"),
        target(5432, "db", "example-pooler.neon.tech", sslmode="require"),
        target(5432, "db", "other.invalid", sslmode="require"),
    ],
)
def test_unpooled_pin(bad):
    with pytest.raises(SystemExit):
        base.audit_target("unpooled", bad)


def test_live_read_on_guarded_copy(postgres_engines, monkeypatch, tmp_path):
    from sqlalchemy import text

    live = script("u16_2_live_cases")
    url = postgres_engines["test_main"].url
    # Substitute only the pinned port/name of the guard-owned disposable DB.
    monkeypatch.setitem(base._LOCAL_TARGETS, "staging", (url.port, url.database))
    monkeypatch.setenv("MACROPULSE_STAGING_URL", url.render_as_string(False))
    monkeypatch.setattr(sys, "argv", ["live"])
    monkeypatch.setattr(live, "OUT", tmp_path)

    class Verified(Exception):
        pass

    def verify(connection, *args, **kwargs):
        assert connection.scalar(text("SHOW transaction_read_only")) == "on"
        assert connection.scalar(text("SELECT current_database()")) == url.database
        raise Verified

    monkeypatch.setattr(live, "rows", verify)
    with pytest.raises(Verified):
        live.main()


def test_default_sessions_are_lazy_and_app_scoped(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from macropulse.api import main

    app = main.create_app()
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        app.state.session_factory()
    engines = []

    def create():
        engines.append(object())
        return engines[-1]

    monkeypatch.setattr(main, "make_engine", create)
    monkeypatch.setattr(main, "make_session_factory", lambda engine: object)
    with ThreadPoolExecutor(max_workers=4) as pool:
        sessions = list(pool.map(lambda _: app.state.session_factory(), range(16)))
    assert len(set(sessions)) == 16
    assert len(engines) == 1
    main.create_app().state.session_factory()
    assert len(engines) == 2
    injected = main.create_app(session_factory=object)
    assert injected.state.session_factory is object
    assert len(engines) == 2


def test_implicit_managed_port_rejects_driver_override(monkeypatch):
    remote = target(None, "example", "example.neon.tech", sslmode="require")
    assert base.audit_target("unpooled", remote) == remote
    monkeypatch.setenv("PGPORT", "5435")
    with pytest.raises(SystemExit):
        base.audit_target("unpooled", remote)


def test_default_diagnostics_uses_bound_engine(postgres_engines, monkeypatch):
    from fastapi.testclient import TestClient

    from macropulse.api import main

    engine = postgres_engines["test_main"]
    monkeypatch.setattr(main, "make_engine", lambda: engine)
    monkeypatch.setenv("MACROPULSE_DB_ALIAS", "guarded-copy")
    with TestClient(main.create_app()) as client:
        response = client.get("/diagnostics")
        assert response.status_code == 200
        assert "sentinel" in response.json()
        assert response.json()["sentinel"]["alias"] == "guarded-copy"
