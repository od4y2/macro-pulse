"""Serve only the compiled workspace and its allowlisted loopback views."""

from __future__ import annotations

import argparse
import gzip
import json
import mimetypes
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from web import comparison, dailybrief, labor, research, research_pdf, review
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


def _response_encoding(headers) -> str | None:
    """Select gzip or identity. Return None if neither is acceptable."""
    weights = {}
    for field in headers.get_all("Accept-Encoding", []):
        for item in field.lower().split(","):
            name, separator, params = item.partition(";")
            name = name.strip()
            if name not in ("gzip", "identity", "*"):
                continue
            weight = 1.0
            if separator:
                match = re.fullmatch(
                    r"q\s*=\s*(0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?)", params.strip()
                )
                weight = float(match[1]) if match else 0.0
            weights[name] = min(weights.get(name, 1.0), weight)

    # A specific coding overrides "*". Without an explicit preference, keep
    # identity as the fallback unless the client excludes it with "*;q=0".
    quality = weights.get("gzip", weights.get("*", 0.0))
    if quality > 0 and quality >= weights.get("identity", 0.0):
        return "gzip"
    if weights.get("identity", weights.get("*", 1.0)) > 0:
        return "identity"
    return None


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
        self,
        status,
        body,
        kind="application/json; charset=utf-8",
        attachment=None,
        *,
        extra_headers=None,
        compressible=False,
    ):
        if not isinstance(body, bytes):
            body = encoded(body)
        headers = {
            "Content-Type": kind,
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        }
        if attachment:
            headers["Content-Disposition"] = f'attachment; filename="Daily-{attachment}.html"'
        if extra_headers:
            headers.update(extra_headers)
        if compressible and status == 200 and self.command == "GET" and len(body) > 1000:
            headers["Vary"] = "Accept-Encoding"
            coding = _response_encoding(self.headers)
            if coding == "gzip":
                body = gzip.compress(body, compresslevel=3, mtime=0)
                headers["Content-Encoding"] = coding
            elif coding is None:
                status, body = 406, b""
        headers["Content-Length"] = str(len(body))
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
        views = self.headers.get_all("X-MacroPulse-View", ["all"])
        if len(views) != 1 or views[0] not in review.VIEWS or (not query and views[0] != "all"):
            return self.reply(400, {})
        if query not in ("", "report=1", "report=pdf") or not 0 < boundary <= length:
            return self.reply(400, {})
        if max(boundary, length - boundary) > review.LIMIT:
            return self.reply(413, {})
        raw = self.read_upload(length)
        if len(raw) != length:
            return self.reply(400, {})
        try:
            result = review.inspect(
                raw[:boundary], raw[boundary:] or None, report=bool(query), view=views[0]
            )
            if query == "report=pdf":
                pdf = research_pdf.render(result["html"])
                run = result["run"]
                run_id = run["research_run_id"]
                return self.reply(
                    200,
                    pdf,
                    "application/pdf",
                    extra_headers={
                        "Content-Disposition": f'attachment; filename="MacroPulse-{run_id[:12]}.pdf"',
                        "X-MacroPulse-Run": run_id,
                        "X-MacroPulse-Sample": run["sample_id"],
                        "X-MacroPulse-View": result["view"],
                    },
                )
            payload = encoded(result)
        except research_pdf.RenderError:
            return self.reply(503, {"error": "Local PDF renderer unavailable."})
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
        generate = path == "/api/briefing/ai"
        if (self.command == "POST") != (path == "/api/briefing" or generate):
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
                compressible=file.suffix in (".js", ".css"),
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
        ai = getattr(self.server, "briefing_ai", None)
        if self.command == "POST" and (
            self.headers.get_all("Origin") != ["http://" + host]
            or self.headers.get_all("X-MacroPulse-Intent") != [
                "generate-once" if generate else "preview"
            ]
            or self.headers.get_all("Content-Length", ["0"]) != ["0"]
            or self.headers.get_all("Transfer-Encoding")
        ):
            return self.reply(403, {})
        if generate and (
            ai is None
            or self.headers.get_all("Sec-Fetch-Site") != ["same-origin"]
            or len(self.headers.get_all("X-MacroPulse-Batch", [])) != 1
            or len(self.headers.get_all("X-MacroPulse-Report", [])) != 1
            or set(params) != {"country"}
        ):
            return self.reply(403, {})
        # Both actions rebuild the free preview against the current server batch.
        # Never accept provider configuration, prompts or claims from the browser.
        status, result = dispatch(
            self.server.store, "briefing" if generate else path[5:],
            params, self.headers.get("X-MacroPulse-Batch")
        )
        if ai is not None and self.command == "POST" and status == 200:
            if not result.get("available"):
                return self.reply(409 if generate else 200, result)
            audit = json.loads(result["evidence"])
            if generate:
                if self.headers["X-MacroPulse-Report"] != audit["report_id"]:
                    return self.reply(409, {})
                state = ai.status(audit, generate=True)
                store = self.server.store
                if store.warning or store.batch.batch_id != result["batch"]:
                    return self.reply(409, {})
                return self.reply(200, {
                    "country": result["country"], "batch": result["batch"],
                    "report_id": audit["report_id"], "ai": state,
                })
            result["ai"] = ai.status(audit)
        self.reply(status, result, compressible=path == "/api/overview")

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
