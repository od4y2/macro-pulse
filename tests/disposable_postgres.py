"""One test-only Docker cluster per pytest worker. No application DSNs or DROP."""

from __future__ import annotations

import os
import re
import secrets
import subprocess
import time
from contextlib import ExitStack, contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, Engine

from macropulse.db.models import Base

IMAGE = "postgres:16-alpine"
DATABASES = ("test_main", "src_a", "src_b", "target")


def _docker(*args: str, **kwargs) -> str:
    return subprocess.run(
        ["docker", *args], check=True, text=True, stdout=subprocess.PIPE, **kwargs
    ).stdout.strip()


def _engine(port: int, role: str, password: str, database: str) -> Engine:
    url = URL.create(
        "postgresql+psycopg",
        username=role,
        password=password,
        host="127.0.0.1",
        port=port,
        database=database,
    )
    engine = create_engine(
        url, connect_args={"hostaddr": "127.0.0.1", "connect_timeout": 5}
    )

    @event.listens_for(engine, "connect")
    def verify_cluster(connection, _record):
        # Check every physical connection, including reconnects after a port reuse.
        identity = connection.execute(
            "SELECT current_database(), current_user, current_setting('cluster_name')"
        ).fetchone()
        connection.rollback()
        if identity != (database, role, role):
            raise RuntimeError("Refusing to use an unrelated PostgreSQL cluster")

    return engine


@contextmanager
def disposable_databases():
    """Create fully separate public schemas for the main and union tests."""
    if os.getenv("MACROPULSE_TEST_DB_URL"):
        raise RuntimeError(
            "Unset MACROPULSE_TEST_DB_URL. Tests only use disposable Docker databases."
        )
    if os.getenv("PGSERVICE"):
        raise RuntimeError("Unset PGSERVICE for the isolated PostgreSQL tests.")
    endpoint = os.getenv("DOCKER_HOST") or _docker(
        "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"
    )
    if not endpoint.startswith("unix://"):
        raise RuntimeError("PostgreSQL tests require a local Docker socket")
    role = "mp_test_" + secrets.token_hex(10)
    password = secrets.token_urlsafe(32)

    # Pin all operations to the checked socket and the returned container ID.
    def docker(*args, **kwargs):
        return _docker("--host", endpoint, *args, **kwargs)

    container = docker(
        "run",
        "--detach",
        "--rm",
        "--pull=never",
        "--tmpfs",
        "/var/lib/postgresql/data",
        "--publish",
        "127.0.0.1::5432",
        "--env",
        f"POSTGRES_USER={role}",
        "--env",
        "POSTGRES_PASSWORD",
        IMAGE,
        "-c",
        f"cluster_name={role}",
        env={**os.environ, "POSTGRES_PASSWORD": password},
    )
    engines = {}
    with ExitStack() as cleanup:
        cleanup.callback(docker, "stop", "--timeout", "5", container)
        address = docker("port", container, "5432/tcp")
        match = re.fullmatch(r"127\.0\.0\.1:(\d+)", address)
        if not match:
            raise RuntimeError("Expected one loopback port for disposable PostgreSQL")
        port = int(match[1])
        for _ in range(100):
            try:
                docker(
                    "exec", container, "pg_isready", "-q", "-h", "127.0.0.1", "-U", role
                )
                break
            except subprocess.CalledProcessError:
                time.sleep(0.2)
        else:
            raise RuntimeError("Disposable PostgreSQL did not become ready")
        for name in DATABASES:
            docker("exec", container, "createdb", "-U", role, name)
            engines[name] = _engine(port, role, password, name)
            cleanup.callback(engines[name].dispose)
            Base.metadata.create_all(engines[name])
        yield engines
