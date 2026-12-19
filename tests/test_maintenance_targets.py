"""Verify target selection before any connection or change to a database."""

import runpy
from pathlib import Path

import pytest
import sqlalchemy
from alembic.config import Config
from sqlalchemy.engine import make_url

from alembic import context

ROOT = Path(__file__).resolve().parents[1]
LOCAL = "postgresql+psycopg://app:secret%25value@localhost:5432/dev"
REMOTE = "postgresql+psycopg://app:private@example.invalid:5432/prod"


@pytest.fixture
def target(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from rehearsal_target import rehearsal_url

    monkeypatch.setenv("DATABASE_URL", LOCAL)
    for key in ("PGHOSTADDR", "PGSERVICE", "NEON_DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)
    return rehearsal_url


@pytest.mark.parametrize("unit", ["u14", "u15"])
@pytest.mark.parametrize(
    ("mode", "suffix"), [("rollback", "restore"), ("refuse", "refuse")]
)
def test_rehearsal_unit_and_mode_are_bound(target, unit, mode, suffix, capsys):
    name = f"macropulse_{unit}_{suffix}"
    url = make_url(target(unit, mode, name))
    assert (url.host, url.port, url.database) == ("127.0.0.1", 5432, name)
    assert url.password == "secret%value"
    assert "secret" not in capsys.readouterr().out
    for other in (
        "dev",
        "macropulse",
        "macropulse_u14_restore",
        "macropulse_u15_refuse",
    ):
        if other != name:
            with pytest.raises(SystemExit, match="REFUSED"):
                target(unit, mode, other)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("DATABASE_URL", REMOTE),
        ("DATABASE_URL", LOCAL + "?host=example.invalid"),
        ("DATABASE_URL", LOCAL.replace("localhost:5432", "")),
        ("DATABASE_URL", LOCAL.replace(":5432", "")),
        ("DATABASE_URL", LOCAL.replace("/dev", "/macropulse_u15_refuse")),
        ("DATABASE_URL", "invalid:secret"),
        ("PGHOSTADDR", "192.0.2.1"),
        ("PGSERVICE", "unrelated"),
        ("NEON_DATABASE_URL", REMOTE),
    ],
)
def test_rehearsal_rejects_ambiguous_target(target, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(SystemExit, match="REFUSED") as refusal:
        target("u15", "refuse", "macropulse_u15_refuse")
    assert "secret" not in str(refusal.value)
    assert "private" not in str(refusal.value)


@pytest.mark.parametrize("database", [None, LOCAL, REMOTE])
def test_online_migration_target(monkeypatch, database):
    config = Config(str(ROOT / "alembic.ini"))
    monkeypatch.setattr(context, "config", config, raising=False)
    monkeypatch.setattr(context, "is_offline_mode", lambda: False)
    monkeypatch.setenv("DATABASE_URL", LOCAL)
    if database:
        monkeypatch.setenv("NEON_DATABASE_URL", database)
    else:
        monkeypatch.delenv("NEON_DATABASE_URL", raising=False)

    class BeforeConnect(Exception):
        pass

    def inspect_target(options, **kwargs):
        assert options["sqlalchemy.url"] == LOCAL
        raise BeforeConnect

    monkeypatch.setattr(sqlalchemy, "engine_from_config", inspect_target)
    if database == REMOTE:
        with pytest.raises(RuntimeError, match="Ambiguous migration target"):
            runpy.run_path(str(ROOT / "alembic/env.py"))
    else:
        with pytest.raises(BeforeConnect):
            runpy.run_path(str(ROOT / "alembic/env.py"))
