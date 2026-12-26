"""Single-process public site. Only the authenticated clock can schedule a read."""
from __future__ import annotations

import asyncio
import os
import re
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import uvicorn
from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import JSONResponse, Response


def host_name():
    name = os.getenv("RAILWAY_PUBLIC_DOMAIN") or os.getenv("MP_PUBLIC_HOST", "")
    if (len(name) > 253 or not re.fullmatch(
        r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", name
    )):
        raise ValueError("Set MP_PUBLIC_HOST to the public DNS name, without scheme or path.")
    return name


# Per process, independent of forwarded addresses. The two model actions
# share a budget, as do all static assets, including the Classic dashboard.
_LIMITS = {
    "socket": (50, 12),
    "review": (25, 1),
    "ai": (60, 3),
    "static": (9000, 384),
    "api": (1200, 12),
    "page": (4800, 48),
}
_SPECIAL_GROUPS = {
    "/api/review": "review",
    "/api/briefing/ai": "ai",
    "/api/brief-topics/analysis": "ai",
}


def _group(socket, method, path):
    if socket:
        return "socket"
    if method == "GET" and path.startswith(("/classic/static/", "/assets/")):
        return "static"
    if path.startswith("/api/"):
        return _SPECIAL_GROUPS.get(path, "api")
    return "page"


def _post_error(path, headers):
    # Check the counts in one pass and never select just the first value.
    for name, count in Counter(headers.keys()).items():
        if count > 1 and (
            name.startswith("x-macropulse-")
            or name in {"content-length", "content-type", "sec-fetch-site"}
        ):
            return 400
    if "transfer-encoding" in headers or not path.startswith("/api/"):
        return 403
    if path in {"/api/personal", "/api/review"}:
        if headers.getlist("x-macropulse-processing") != ["memory-only"]:
            return 403
    elif headers.get("content-length", "0") != "0":
        return 403
    return None


class PublicOrigin:
    """Validate the public origin before streaming bodies and mounting Streamlit."""

    def __init__(self, app, *, port, origin):
        self.app, self.origin = app, origin
        self.compressed = GZipMiddleware(app, minimum_size=2048, compresslevel=3)
        self.static_slots = asyncio.Semaphore(16)
        self.host = origin.removeprefix("https://")
        self.internal = f"127.0.0.1:{port}"
        self.minute, self.calls, self.active = 0, Counter(), Counter()

    def _request_error(self, headers, path, socket, method):
        origins = headers.getlist("origin")
        if headers.getlist("host") != [self.host] or origins not in ([], [self.origin]):
            return 403
        if (socket or method == "POST") and not origins:
            return 403
        if path.startswith("/api/") or socket:
            sites = headers.getlist("sec-fetch-site")
            if sites and sites[0] not in {"same-origin", "none"}:
                return 403
            if len(sites) > 1 or (method != "POST" and len(headers.getlist("x-macropulse-batch")) > 1):
                return 400
        if path.startswith("/classic/") and "upload_file" in path:
            return 404  # No uploader in the classic dashboard.
        if method == "POST":
            return _post_error(path, headers)
        return None

    @contextmanager
    def _slot(self, group):
        # No suspension between checking and reserving. A minute boundary
        # resets the rate counter only. In-flight work still occupies a slot.
        minute = int(time.monotonic() // 60)
        if self.minute != minute:
            self.minute = minute
            self.calls.clear()
        rate, parallel = _LIMITS[group]
        if self.calls[group] >= rate or self.active[group] >= parallel:
            yield False
            return
        self.calls[group] += 1
        self.active[group] += 1
        try:
            yield True
        finally:
            self.active[group] -= 1

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            return await self.app(scope, receive, send)
        h, path = Headers(scope=scope), scope["path"]
        socket = scope["type"] == "websocket"
        method = scope.get("method")
        hosts = h.getlist("host")
        async def reject(code=403):
            if socket:
                return await send({"type": "websocket.close", "code": 1008})
            return await Response(status_code=code, headers={"Cache-Control": "no-store"})(
                scope, receive, send
            )
        # This port is not proxy-aware. Only the local classic client reads the
        # compatibility API. A public proxy forwarding a forged Host cannot.
        if path.startswith("/frozen/"):
            if (hosts == [self.internal] and (scope.get("client") or ("",))[0] == "127.0.0.1"
                    and method == "GET" and "origin" not in h):
                return await self.app(scope, receive, send)
            return await reject(404)
        if path == "/ready" and method == "GET" and hosts in (
            [self.host], ["healthcheck.railway.app"], [self.internal]
        ):
            state = scope["app"].state
            status = state.readiness.copy()
            if getattr(state, "schedule", None):
                status["batch"] = state.workspace.store.batch.batch_id[:12]
                status["seed"] = state.schedule.seed[:12]
                status["updates"] = state.schedule.public_status()
            return await JSONResponse(
                status, headers={"Cache-Control": "no-store"}
            )(scope, receive, send)
        if path == "/internal/collect":
            clock = getattr(scope["app"].state, "schedule", None)
            if (not clock or method != "POST" or hosts != [self.host] or "origin" in h
                    or scope.get("query_string") or h.getlist("content-length") != ["0"]
                    or "transfer-encoding" in h
                    or len(h.getlist("x-mp-clock")) != 1 or not clock.authorized(h["x-mp-clock"])):
                return await reject(404)
            return await JSONResponse({"status": clock.kick()}, 202, headers={
                "Cache-Control": "no-store"
            })(scope, receive, send)
        error = self._request_error(h, path, socket, method)
        if error:
            return await reject(error)
        group = _group(socket, method, path)
        with self._slot(group) as admitted:
            if not admitted:
                return await reject(429)
            await self._serve(scope, receive, send, group)

    async def _serve(self, scope, receive, send, group):
        method, path = scope.get("method"), scope["path"]

        async def secure(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Strict-Transport-Security"] = "max-age=86400"
                headers["Referrer-Policy"] = "no-referrer"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                if (message["status"] == 200 and method == "GET"
                        and re.fullmatch(r"/assets/[\w.-]+-[\w-]{8}\.(?:js|css|woff2)", path)):
                    headers["Cache-Control"] = "public, max-age=31536000, immutable"
            await send(message)
        if group == "static":
            async with self.static_slots:
                return await self.app({**scope, "scheme": "https"}, receive, secure)
        compress = method == "GET" and path.startswith("/api/") and path not in {
            "/api/overview", "/api/brief-topics"
        }
        handler = self.compressed if compress else self.app
        scheme = "wss" if group == "socket" else "https"
        await handler({**scope, "scheme": scheme}, receive, secure)


def is_mounted(path):
    if path.is_mount():
        return True
    # Bind mounts can share the parent's device number.
    info = Path("/proc/self/mountinfo")
    return info.is_file() and any(
        row.split()[4] == str(path) for row in info.read_text().splitlines()
    )


def hosted(port):
    from web.preview4 import preview
    origin = "https://" + host_name()
    mount = Path("/var/lib/mp4")
    token = os.environ.pop("MP_CLOCK_TOKEN", "")
    fred = os.environ.pop("FRED_API_KEY", "")
    daily = None
    if token:
        if os.getenv("RAILWAY_VOLUME_MOUNT_PATH") != str(mount) or not is_mounted(mount):
            raise RuntimeError("Collection requires persistent storage")
        from publish.schedule import Schedule, seed_daily
        daily = seed_daily(mount / "daily", Path(__file__).resolve().parents[1] / "logs/daily")
    app = preview(port, origin=origin, daily=daily)
    work = app.state.workspace
    from web.server import DIRECTORY, SITE
    if not (SITE / "index.html").is_file() or not (DIRECTORY / "index.html").is_file():
        raise RuntimeError("Missing workspace or Daily archive")
    key = os.environ.pop("MACROPULSE_BRIEFING_API_KEY", "")
    if os.getenv("MP_ENABLE_AI") == "1":
        from publish.allowance import PublicAI
        if os.getenv("RAILWAY_VOLUME_MOUNT_PATH") != str(mount) or not is_mounted(mount):
            raise RuntimeError("Paid calls require a persistent volume mounted at /var/lib/mp4")
        work.briefing_ai = PublicAI(mount / "allowance.sqlite3", key)
    app.state.readiness = {
        "status": "ok", "mode": "snapshot", "batch": work.store.batch.batch_id[:12],
        "ai": hasattr(work, "briefing_ai"), "release": (SITE.parent / "release").read_text().strip(),
    }
    if token:
        app.state.schedule = Schedule(work, mount, token, fred)
    return app


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    uvicorn.run(hosted(port), host="0.0.0.0", port=port, access_log=False,
                proxy_headers=False, server_header=False, timeout_keep_alive=8,
                ws_max_size=2**20, limit_concurrency=512)
