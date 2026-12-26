"""One durable hourly guard for Daily and the published macro panel."""

from __future__ import annotations

import gzip
import hashlib
import json
import secrets
import shutil
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from macropulse.daily import archive, runner
from macropulse.daily.china import SH
from publish import observations as data

COLLECTION_ERRORS = (
    ArithmeticError,
    LookupError,
    OSError,
    RuntimeError,
    TypeError,
    ValueError,
    sqlite3.Error,
    httpx.HTTPError,
)

# All files here are on the application's private volume. No user or AI records.
SCHEMA = """
CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS series(
  name TEXT PRIMARY KEY, day TEXT NOT NULL, received TEXT NOT NULL,
  digest TEXT NOT NULL, payload BLOB NOT NULL, paired BLOB);
CREATE TABLE IF NOT EXISTS editions(
  seq INTEGER PRIMARY KEY, seed TEXT NOT NULL, batch TEXT UNIQUE NOT NULL, payload BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS attempts(
  hour TEXT PRIMARY KEY, result TEXT NOT NULL);
"""


def seed_daily(folder: Path, seed: Path):
    """Set up the original issue history before the reader imports its directory."""
    folder.mkdir(exist_ok=True, parents=True)
    if not (folder / "index.html").exists():
        for path in sorted(seed.iterdir(), key=lambda f: f.name == "index.html"):
            if path.is_file() and path.suffix in {".json", ".html"}:
                archive.atomic(folder / path.name, path.read_text(encoding="utf8"))
    if not archive.latest(folder):
        raise ValueError("No valid Daily archive")
    return folder


def stamp(now):
    return now.astimezone(UTC).isoformat()


def target_name(target):
    return target.indicator_id + "/" + target.country_iso3


def state(db, key, default=None):
    row = db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def remember(db, key, value):
    db.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (key, json.dumps(value)))


def _reason(error):
    # Never persist provider bodies, query parameters or credential-bearing URLs in logs.
    if isinstance(error, ValueError) and str(error) in {
        "Missing FRED credential",
        "Invalid series identity or coverage",
        "Lost prior coverage",
        "World Bank response mismatch",
        "Invalid observation",
        "Conflicting or older vintage",
    }:
        return str(error)
    return type(error).__name__


class Schedule:
    def __init__(
        self, workspace, folder, token, key, *, clock=lambda: datetime.now(SH)
    ):
        if len(token) < 32 or not token.isascii():
            raise ValueError("Invalid scheduler configuration")
        self.workspace, self.folder = workspace, folder
        self._token, self._key = token.encode(), key
        self.clock = clock
        self.path = folder / "updates.sqlite3"
        self.lock = threading.Lock()
        self.seed = workspace.store.batch.batch_id
        self.targets = data.plan_series()
        self.info = {"state": "waiting"}
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript(SCHEMA)
            self.info = state(db, "info", self.info)
            self.restore(db)

    def authorized(self, proof):
        return secrets.compare_digest(proof.encode("latin1"), self._token)

    def restore(self, db):
        from web.frozen import edition

        for batch, body in db.execute(
            "SELECT batch,payload FROM editions WHERE seed=? ORDER BY seq DESC",
            (self.seed,),
        ):
            try:
                saved = edition(json.loads(gzip.decompress(body)), batch)
                saved.batch.source_batch = self.seed
                self.workspace.store = saved
                return
            except (ValueError, KeyError, OSError, TypeError):
                self.info = {"state": "restore_failed"}

    def kick(self):
        if not self.lock.acquire(blocking=False):
            return "busy"
        try:
            threading.Thread(
                target=self._execute, name="mp4-collection", daemon=True
            ).start()
        except BaseException:
            self.lock.release()
            raise
        return "accepted"

    def _execute(self):
        try:
            self.run()
        except COLLECTION_ERRORS as exc:
            self.info = {**self.info, "state": "failed", "error": _reason(exc)}
            print("Collection stopped", _reason(exc), flush=True)
        finally:
            self.lock.release()

    def run(self):
        now = self.clock().astimezone(SH)
        hour = now.strftime("%Y-%m-%dT%H")
        day = (now - timedelta(hours=8)).date().isoformat()
        with closing(sqlite3.connect(self.path, timeout=4)) as db:
            # One writer per hour even after a process restart. No transaction held on HTTP.
            with db:
                db.execute("BEGIN IMMEDIATE")
                if now.hour < 8 and state(db, "day") != day:
                    return
                if hour <= state(db, "hour", ""):
                    return
                remember(db, "hour", hour)
                remember(db, "day", day)
            result = {"day": day, "hour": hour, "state": "running"}
            self.info = result.copy()
            try:
                runner.refresh(self.folder / "daily", scheduled=True, clock=self.clock)
                report = runner.check_status(self.folder / "daily")
                result["daily"] = {
                    "latest": report["latest"],
                    "retries": report["recovery_count"],
                    "complete": report["coverage_complete"],
                    "last_check": report["last_check"],
                    "pending": [
                        k for k, v in report["sources"].items() if v in ("失败", "部分")
                    ],
                }
            except COLLECTION_ERRORS as exc:
                result["daily"] = {"error": _reason(exc)}
            try:
                self.update_panel(db, day, result)
            except COLLECTION_ERRORS as exc:
                result.update(state="failed", error=_reason(exc))
            with db:
                remember(db, "info", result)
                db.execute(
                    "INSERT INTO attempts VALUES(?,?)", (hour, json.dumps(result))
                )
            self.info = result
            print("Collection", json.dumps(result), flush=True)

    def update_panel(self, db, day, result):
        done = dict(db.execute("SELECT name,paired FROM series WHERE day=?", (day,)))
        todo = [t for t in self.targets if target_name(t) not in done]
        result.update(total=len(self.targets), checked=len(done), attempted=len(todo))
        if not todo:
            result.update(state="complete", last_check=state(db, "last_check"))
            return
        if shutil.disk_usage(self.folder).free < 24 * 1024 * 1024:
            raise OSError("Keep disk space for service operations")
        payload = self.workspace.store.payload
        current = data.panel(payload)
        ready = {
            t: json.loads(gzip.decompress(done[target_name(t)]))
            for t in self.targets
            if done.get(target_name(t))
        }

        def fetch(t):
            try:
                series = data.collect(t, self._key)
                rows = data.validated_rows(t, current[t], series)
                raw = series.raw_payload.encode()
                return (
                    rows,
                    (
                        target_name(t),
                        day,
                        stamp(series.retrieval_time),
                        hashlib.sha256(raw).hexdigest(),
                        gzip.compress(raw, 3),
                        gzip.compress(json.dumps(rows).encode(), 3)
                        if t.indicator_id in data.JOBS
                        else None,
                    ),
                    None,
                )
            except COLLECTION_ERRORS as exc:
                return [], None, _reason(exc)

        saved, failures = [], {}
        with ThreadPoolExecutor(max_workers=3) as pool:
            for target, (rows, record, error) in zip(
                todo, pool.map(fetch, todo), strict=True
            ):
                if error:
                    failures[target_name(target)] = error
                else:
                    ready[target] = rows
                    saved.append(record)
        delta = data.additions(current, ready)
        checked = stamp(self.clock())
        updated = data.build(payload, delta, checked, self.seed)
        # Commit the validated batch with its raw evidence and completion markers.
        with db:
            db.executemany("INSERT OR REPLACE INTO series VALUES(?,?,?,?,?,?)", saved)
            if updated:
                data_blob = json.dumps(
                    updated.payload, ensure_ascii=False, allow_nan=False
                ).encode()
                db.execute(
                    "INSERT INTO editions(seed,batch,payload) VALUES(?,?,?)",
                    (self.seed, updated.batch.batch_id, gzip.compress(data_blob, 3)),
                )
                # Every current payload includes the entire observation revision chain.
                db.execute(
                    "DELETE FROM editions WHERE seq NOT IN (SELECT seq FROM editions ORDER BY seq DESC LIMIT 3)"
                )
            remember(db, "last_check", checked)
        if updated:
            self.workspace.store = updated
        result.update(
            state="complete"
            if not failures
            else "partial"
            if ready or done
            else "failed",
            checked=len(done) + len(saved),
            added=len(delta),
            last_check=checked,
            pending=len(failures),
            errors=failures,
        )

    def public_status(self):
        report = {k: v for k, v in self.info.items() if k not in ("errors", "error")}
        report["schedule"] = "08:00 Asia/Shanghai"
        report["retry_minutes"] = 60
        return report
