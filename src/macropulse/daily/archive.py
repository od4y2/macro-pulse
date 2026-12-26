"""Local edition journal. The last atomic HTML switch is the sole commit point."""

from __future__ import annotations

import json
import os
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

NAME = re.compile(r"\d{4}-\d\d-\d\d-\d{6}-[a-f0-9]{6}")
MARK = "<!-- MacroPulse Daily "


def reader_directory(project: Path) -> Path:
    """Prefer this checkout. Existing Daily worktrees may still publish next door."""
    local = project / "logs" / "daily"
    shared = project.parent / "macro-pulse-daily" / "logs" / "daily"
    return shared if not local.is_dir() and shared.is_dir() else local


@contextmanager
def exclusive(folder: Path):
    """macOS/Linux single writer. No stale PID lock after a crash."""
    import fcntl

    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (folder / ".daily.lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def atomic(path: Path, data: str):
    with NamedTemporaryFile("w", encoding="utf8", dir=path.parent, delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def read(folder: Path, key: str) -> dict:
    if not NAME.fullmatch(key):
        raise ValueError("invalid edition")
    return json.loads((folder / (key + ".json")).read_text(encoding="utf8"))


def latest(folder: Path) -> dict:
    pointer = folder / "index.html"
    if not pointer.exists():
        return {}
    with pointer.open(encoding="utf8") as file:
        line = file.readline(110).strip()
    if not line.startswith(MARK) or not line.endswith(" -->"):
        raise ValueError("unrecognized index, refusing to replace")
    return read(folder, line[len(MARK) : -4])


def publish(folder: Path, issue: dict, html: str, *, failed=False):
    key = issue["edition"]
    if not NAME.fullmatch(key):
        raise ValueError("invalid edition")
    if not failed:
        dest = folder / (key + ".json")
        page = folder / (key + ".html")
        if dest.exists() or page.exists():
            raise FileExistsError(key)
        atomic(dest, json.dumps(issue, ensure_ascii=False, allow_nan=False))
        atomic(page, html)
    elif latest(folder).get("edition") != key:
        raise ValueError("can only display last successful edition")
    atomic(folder / "index.html", MARK + key + " -->\n" + html)
