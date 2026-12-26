"""One Shanghai-day budget for all anonymous visitors and both Qwen actions."""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path

import httpx

from macropulse.briefing.llm import HttpLlmSource, LLMSettings
from web.briefing_ai import _select
from web.brief_analysis import interpret
from web.briefing_key import validate

SHANGHAI = timezone(timedelta(hours=8))
DAILY_LIMIT = 10
MODEL = "qwen4-max"
FAILED = {"state": "failed", "reason": "provider"}


class BoundedTransport(httpx.BaseTransport):
    """No redirects or retry. Don't buffer arbitrary provider responses."""

    def __init__(self):
        self.transport = httpx.HTTPTransport(retries=0, trust_env=False)

    def handle_request(self, request):
        deadline = time.monotonic() + 30
        response = self.transport.handle_request(request)
        try:
            if response.status_code != 200:
                return httpx.Response(response.status_code, content=b"")
            data = bytearray()
            for chunk in response.iter_bytes(chunk_size=8192):
                if time.monotonic() > deadline:
                    raise httpx.ReadTimeout("Provider time limit")
                if len(data) + len(chunk) > 131072:
                    raise httpx.ReadError("Provider size limit")
                data.extend(chunk)
            return httpx.Response(200, content=bytes(data))
        finally:
            response.close()

    def close(self):
        self.transport.close()


class PublicAI:
    """Reserve before dispatch. A crash, timeout or refusal still uses a slot.

    Only computed public references and validated answers reach this database.
    One Railway service with one persistent volume, shared by every worker.
    """

    def __init__(self, path: Path, key: str):
        self.path = path
        self._key = validate(key)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS requests (
                day TEXT NOT NULL, report TEXT NOT NULL, started INTEGER NOT NULL,
                result TEXT, PRIMARY KEY(day, report))""")
            db.execute("CREATE INDEX IF NOT EXISTS answers ON requests(report,day)")
            db.execute("""CREATE TABLE IF NOT EXISTS economies (
                day TEXT NOT NULL, country TEXT NOT NULL, PRIMARY KEY(day, country))""")
        path.chmod(0o600)

    def _open(self):
        # A lost mount must never quietly create a fresh allowance.
        return sqlite3.connect(self.path.resolve().as_uri() + "?mode=rw", uri=True, timeout=3)

    def _reserve(self, report, generate, country):
        now = datetime.now(SHANGHAI)
        day, started = now.date().isoformat(), int(now.timestamp())
        with closing(self._open()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT day,started,result FROM requests WHERE report=? ORDER BY day DESC LIMIT 1",
                (report,),
            ).fetchone()
            if old:
                if old[2]:
                    result = json.loads(old[2])
                    if result["state"] == "completed" or old[0] == day:
                        return None, result
                elif started - old[1] <= 60:
                    return None, {"state": "busy"}
                elif old[0] == day:
                    return None, FAILED
            used = db.execute("SELECT count(*) FROM requests WHERE day=?", (day,)).fetchone()[0]
            if used >= DAILY_LIMIT or db.execute(
                "SELECT 1 FROM economies WHERE day=? AND country=?", (day, country)
            ).fetchone():
                return None, {"state": "limit"}
            if not generate:
                return None, {"state": "ready"}
            db.execute("INSERT INTO requests VALUES (?,?,?,NULL)", (day, report, started))
            db.execute("INSERT INTO economies VALUES (?,?)", (day, country))
            return day, None

    def _request(self, audit, analysis):
        source = HttpLlmSource(
            LLMSettings(
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                model=MODEL,
                api_key=self._key,
                extra_body={"enable_thinking": False, "max_completion_tokens": 768 if analysis else 256},
                timeout_seconds=30,
            ),
            transport=BoundedTransport(),
        )
        return interpret(analysis, source) if analysis else _select(audit, source)

    def status(self, audit, *, generate=False, analysis=None):
        # report_id is reconstructed by the server, never taken from the request.
        report = f"{MODEL}/v1/{audit['report_id']}"
        try:
            country = (analysis or audit)["country"]
            day, existing = self._reserve(report, generate, country)
            if day is None:
                return existing
            try:
                result = self._request(audit, analysis)
            except Exception:
                # Never expose prompts, response bodies, credentials or provider errors.
                result = FAILED
            with closing(self._open()) as db, db:
                db.execute(
                    "UPDATE requests SET result=? WHERE day=? AND report=? AND result IS NULL",
                    (json.dumps(result), day, report),
                )
            return result
        except (OSError, sqlite3.Error, ValueError, KeyError):
            return FAILED
