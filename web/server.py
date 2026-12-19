"""Serve only the compiled workspace and its allowlisted loopback views."""

from __future__ import annotations

import argparse
import mimetypes
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from web import comparison, dailybrief, labor, research, review
from web.daily_reader import DIRECTORY, EditionMissing, read_issue
from web.dataset import ROOT, DatasetRevisionConflict, QueryServiceError, Store, encoded

SITE = ROOT / ".cache" / "site"

VIEWS = {
    "briefing": dailybrief.handle,
    "research": research.handle,
    "labor": labor.handle,
    "provenance": research.handle,
    "country": comparison.handle,
    "comparison": comparison.handle,
}


def dispatch(store, view, params, batch_id):
    if view == "health":
        return 200, {"app": "macropulse-workspace", "schema": 2}
    if view == "daily":
        return 200, read_issue(DIRECTORY, params.get("edition", ""))
    if view == "overview":
        batch, warning = store.read(params.get("refresh") == "1")
        return 200, batch.overview(params.get("metric", "gdp_real_growth"), warning)
    if view not in VIEWS:
        return 404, {"error": "Unknown workspace view."}
    batch, warning = store.read()
    expected = ("saved." if warning else "") + batch.batch_id
    if expected != batch_id or (warning and view == "briefing"):
        return 409, {"error": "This batch has expired. Refresh data to continue."}
    result = VIEWS[view](batch, {**params, "view": view})
    if batch is not store.batch or warning != store.warning:
        return 409, {
            "error": "Data changed during the request. Refresh data to continue."
        }
    return 200, result


class WorkspaceRequest:
    """Shared local request policy for the standalone and combined sites."""
    def reply(
        self, status, body, kind="application/json; charset=utf-8", attachment=None
    ):
        if not isinstance(body, bytes):
            body = encoded(body)
        headers = {
            "Content-Type": kind,
            "Content-Length": str(len(body)),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        }
        if attachment:
            headers["Content-Disposition"] = f'attachment; filename="Daily-{attachment}.html"'
        self.respond(status, body, headers)

    def review_request(self, host, query):
        if (
            self.headers.get("Origin") != "http://" + host
            or self.headers.get("X-MacroPulse-Intent") != "review"
            or self.headers.get("Content-Type") != "application/octet-stream"
            or self.headers.get("Transfer-Encoding")
            or len(self.headers.get_all("Content-Length", [])) != 1
        ):
            return self.reply(403, {})
        length = int(self.headers["Content-Length"])
        boundary = int(self.headers.get("X-MacroPulse-Split", length))
        if query not in ("", "report=1") or not 0 < boundary <= length:
            return self.reply(400, {})
        if max(boundary, length - boundary) > review.LIMIT:
            return self.reply(413, {})
        raw = self.read_upload(length)
        if len(raw) != length:
            return self.reply(400, {})
        try:
            result = review.inspect(
                raw[:boundary], raw[boundary:] or None, report=bool(query)
            )
            payload = encoded(result)
        except (
            ValueError,
            TypeError,
            ArithmeticError,
            KeyError,
            AttributeError,
            IndexError,
        ):
            return self.reply(
                422, {"error": "Invalid or incompatible research archive."}
            )
        return self.reply(200, payload)

    def handle_request(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if (
            self.headers.get("Host") != host
            or (
                self.path.startswith("/api/")
                and self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")
            )
            or self.headers.get("Origin", "http://" + host) != "http://" + host
        ):
            return self.reply(403, {})
        url = urlsplit(self.path)
        path = url.path
        if path == "/api/review":
            if self.command != "POST":
                return self.reply(405, {})
            return self.review_request(host, url.query)
        if (self.command == "POST") != (path == "/api/briefing"):
            return self.reply(405, {})
        if not path.startswith("/api/"):
            if path == "/":
                path = "/index.html"
            if not re.fullmatch(
                r"/(index\.html|[\w-]+\.svg|assets/[\w.-]+\.(?:js|css|woff2|svg))", path
            ):
                return self.reply(404, {})
            file = SITE / path[1:]
            if not file.is_file() or not file.resolve().is_relative_to(SITE):
                return self.reply(404, {})
            return self.reply(
                200,
                file.read_bytes(),
                mimetypes.guess_type(path)[0] or "application/octet-stream",
            )
        if len(url.query) > 4096:
            return self.reply(400, {})
        fields = parse_qs(url.query, keep_blank_values=True, max_num_fields=40)
        if any(len(v) != 1 for v in fields.values()):
            return self.reply(400, {})
        params = {k: v[0] for k, v in fields.items()}
        if path in ("/api/daily", "/api/daily/download"):
            edition = params.get("edition", "")
            if (edition or path.endswith("/download")) and not re.fullmatch(
                r"\d{4}-\d\d-\d\d-\d{6}-[a-f0-9]{6}", edition
            ):
                return self.reply(400, {})
            if path.endswith("/download"):
                content = read_issue(DIRECTORY, edition, True)
                return self.reply(
                    200, content.encode(), "text/html; charset=utf-8", edition
                )
        if self.command == "POST" and (
            self.headers.get("Origin") != "http://" + host
            or self.headers.get("X-MacroPulse-Intent") != "preview"
            or self.headers.get("Content-Length", "0") != "0"
        ):
            return self.reply(403, {})
        status, result = dispatch(
            self.server.store, path[5:], params, self.headers.get("X-MacroPulse-Batch")
        )
        self.reply(status, result)

    def do_GET(self):
        try:
            self.handle_request()
        except (ConnectionResetError, BrokenPipeError):
            pass
        except EditionMissing:
            self.reply(404, {"error": "Edition unavailable."})
        except DatasetRevisionConflict:
            self.reply(
                409,
                {
                    "error": "Dataset changed during retrieval. Retry the complete request."
                },
            )
        except (ValueError, KeyError, TypeError, OverflowError):
            self.reply(
                422, {"error": "Check the selection and the available observations."}
            )
        except (QueryServiceError, OSError):
            self.reply(
                503,
                {"error": "Data unavailable. Check the local service on port 8001."},
            )
        except Exception as exc:  # noqa: BLE001 - mask unexpected failures at HTTP boundary
            print("View failed", type(exc).__name__, file=sys.stderr)
            self.reply(500, {"error": "This view could not be prepared."})

    do_POST = do_GET


class Handler(WorkspaceRequest, BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, status, body, headers):
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def read_upload(self, length):
        self.connection.settimeout(30)
        return self.rfile.read(length)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5174)
    parser.add_argument("--candidate", action="store_true")
    args = parser.parse_args()
    if args.candidate:
        SITE = ROOT / ".cache" / "candidate"
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.store = (
            Store(ROOT / ".cache" / "candidate-batch.json")
            if args.candidate
            else Store()
        )
        print(f"MacroPulse · http://127.0.0.1:{args.port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
