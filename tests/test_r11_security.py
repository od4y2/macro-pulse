"""R11: synthetic probes only. Never use a developer's database or API keys."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from macropulse.ops.logging_setup import log_event, setup_logging

ROOT = Path(__file__).resolve().parents[1]
SCANNER = ROOT / "scripts" / "scan_secrets.py"


def test_log_surfaces(tmp_path, monkeypatch, capsys):
    first, second, unknown = (uuid4().hex for _ in range(3))
    monkeypatch.setenv("LLM_API_KEY", first)
    monkeypatch.setenv("FRED_API_KEY", second)
    dest = tmp_path / "log"
    logger = setup_logging(dest)
    try:
        log_event(
            logger,
            "warning",
            "series_retry",
            detail=[
                ValueError(f"failed: {first} end"),
                dict.fromkeys(["api-Key"], unknown),
            ],
            nested={first: unknown, second: 2, "[REDACTED]": "keep"},
            extra=dict.fromkeys(["db_password", "Authorization"], unknown),
            run_id=7,
            token_count=24,
            note="benign",
        )
        raw = dest.read_text()
        output = raw + capsys.readouterr().err
        assert not any(s in output for s in (first, second, unknown))
        row = json.loads(raw)
        assert row["run_id"] == 7 and row["token_count"] == 24
        assert row["note"] == "benign"
        assert len(row["nested"]) == 3
        assert row["nested"]["[REDACTED]"] == "keep"
        assert row["detail"] == ["[REDACTED]", {"api-Key": "[REDACTED]"}]
    finally:
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.chdir(tmp_path)
    git("init", "-q")
    git("config", "user.name", "Local")
    git("config", "user.email", "local@example.invalid")
    git("config", "commit.gpgsign", "false")
    git("config", "core.hooksPath", str(tmp_path / "empty"))
    return tmp_path / "sample.txt"


def git(*args):
    subprocess.run(["git", *args], check=True, capture_output=True)


def check(expected, *args, forbidden=""):
    result = subprocess.run(
        [sys.executable, "-I", str(SCANNER), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if forbidden:
        assert forbidden not in result.stdout + result.stderr
    assert result.returncode == expected
    return result.stdout


@pytest.mark.parametrize(
    "pattern",
    [
        "postgresql+psycopg://sample:<placeholder>@localhost/db",
        "sample:<placeholder>@example.invalid",
        "Traceback\\nAuthorization: Bearer <placeholder>",
        "db_password:" + chr(10) + "  '<placeholder>'",
        '{"api_key": "<placeholder>"}',
        "POSTGRES_PASSWORD=<placeholder>",
        "https://example.invalid/?access_token=<placeholder>",
        "-----BEGIN " + "PRIVATE KEY-----\\n<placeholder>\\n",
    ],
)
def test_index_not_worktree(repo, pattern):
    value = uuid4().hex
    data = pattern.replace("<placeholder>", value + "%40x")
    repo.write_text(data)
    git("add", repo.name)
    repo.write_text("safe")
    assert "sample.txt" in check(1, "--staged", forbidden=value)
    git("add", repo.name)
    repo.write_text(data)
    check(0, "--staged")
    check(1, "--file", repo.name, forbidden=value)


def test_deleted_history_and_new_duplicate(repo):
    value = uuid4().hex
    line = "password=" + value + "\n"
    repo.write_text(line)
    git("add", repo.name)
    git("commit", "-qm", "baseline")
    repo.write_text("note\n" + line)
    git("add", repo.name)
    assert "existing=1" in check(0, "--staged", forbidden=value)
    repo.write_text(line * 2)
    git("add", repo.name)
    check(1, "--staged", forbidden=value)
    repo.write_text(line.replace(value, uuid4().hex))
    git("add", repo.name)
    check(1, "--staged")
    git("rm", "-qf", repo.name)
    git("commit", "-qm", "remove")
    check(0, "--tree", "HEAD")
    check(1, "--history", forbidden=value)


def test_template_and_errors(repo):
    repo.write_text(
        "password=" + "$" + "{LOCAL_PASS}\napi_key=<redacted>\npassword=***\n"
    )
    check(0, "--file", repo.name)
    check(2, "--file", "not-present")
    check(2, "--tree", "missing-ref")
    repo.write_bytes(b"\0token")
    check(2, "--file", repo.name)


def test_real_hook_blocks_index_leak(repo):
    scripts = repo.parent / "scripts"
    hooks = scripts / "hooks"
    hooks.mkdir(parents=True)
    shutil.copy(SCANNER, scripts)
    shutil.copy(SCANNER.parent / "hooks" / "pre-commit", hooks)
    git("config", "core.hooksPath", str(hooks))
    value = uuid4().hex
    repo.write_text("password=" + value)
    git("add", repo.name)
    repo.write_text("safe")
    result = subprocess.run(
        ["git", "commit", "-qm", "reject"], capture_output=True, check=False
    )
    assert value.encode() not in result.stdout + result.stderr
    assert result.returncode != 0 and b"findings=1" in result.stderr
    git("add", repo.name)
    git("commit", "-qm", "safe")


def test_rename_cannot_import_an_existing_secret(repo):
    value = uuid4().hex
    repo.write_text("password=" + value)
    git("add", repo.name)
    git("commit", "-qm", "baseline")
    git("mv", repo.name, "renamed.txt")
    check(1, "--staged", forbidden=value)


def test_binary_and_unreadable_staged_text_fail_closed(repo):
    for data in (bytes([0, 42]), bytes([255, 254])):
        repo.write_bytes(data)
        git("add", repo.name)
        check(2, "--staged")


def test_filename_and_staged_multiline(repo):
    path = repo.with_name("name with spaces.txt")
    value = uuid4().hex
    path.write_text("password:" + chr(10) + "  " + value)
    git("add", path.name)
    report = check(1, "--staged", forbidden=value)
    assert json.loads(report.splitlines()[0])["line"] == 2
