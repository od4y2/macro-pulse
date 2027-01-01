"""Serve only the compiled workspace and its allowlisted loopback views."""

from __future__ import annotations

import argparse
import base64
import hashlib
import csv
import gzip
import json
import mimetypes
import re
import sys
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from starlette.datastructures import Headers

from web import (
    annual_baseline,
    brief_topics,
    briefing_requests,
    comparison,
    dailybrief,
    labor,
    personal,
    research,
    research_pdf,
    review,
)
from web.daily_reader import DIRECTORY, EditionMissing, read_issue
from web.dataset import ROOT, DatasetRevisionConflict, QueryServiceError, Store, encoded
from web.supplement import supplement

SITE = ROOT / ".cache" / "site"
PERSONAL_LIMIT = 65536


@lru_cache(maxsize=64)
def module_bytes(content):
    """Return an identity variant for clients without native Brotli support."""
    import subprocess
    try:
        import brotli
        return brotli.decompress(content)
    except ImportError:
        pass
    try:
        return subprocess.run(
            ["node", "-e", "process.stdout.write(require('node:zlib').brotliDecompressSync(require('fs').readFileSync(0)))"],
            input=content, capture_output=True, check=True, timeout=10,
        ).stdout
    except FileNotFoundError:
        # The same offline toolchain can also decode without Node on PATH.
        out = subprocess.run(
            ["/opt/homebrew/bin/brotli", "-dc"], input=content,
            capture_output=True, check=True, timeout=10,
        )
        return out.stdout

VIEWS = {
    "annual-baseline": annual_baseline.handle,
    "supplement": supplement,
    "inventory": personal.inventory,
    "briefing": dailybrief.handle,
    "brief-topics": brief_topics.handle,
    "research": research.handle,
    "labor": labor.handle,
    "provenance": research.handle,
    "country": comparison.handle,
    "comparison": comparison.handle,
}


@lru_cache(maxsize=32)
def _compressed_public_bytes(body: bytes) -> bytes:
    """Cache gzip by exact static bytes or public frozen overview bytes."""
    return gzip.compress(body, compresslevel=9, mtime=0)


def _response_encoding(headers, have_br=False) -> str | None:
    """Prefer a pre-encoded variant at equal quality. Respect explicit opt-outs."""
    weights = {}
    for field in headers.getlist("Accept-Encoding"):
        for item in field.lower().split(","):
            name, separator, params = item.partition(";")
            name = name.strip()
            if name not in ("gzip", "br", "identity", "*"):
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
    br = weights.get("br", 0.0)
    if have_br and br > 0 and br >= max(quality, weights.get("identity", 0.0)):
        return "br"
    if quality > 0 and quality >= weights.get("identity", 0.0):
        return "gzip"
    if weights.get("identity", weights.get("*", 1.0)) > 0:
        return "identity"
    return None


def dispatch(store, view, params, batch_id, jobs_window=False, *, jobs_history=False):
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
    if expected != batch_id or (warning and view in ("briefing", "annual-baseline")):
        return 409, {"error": "This batch has expired. Refresh data to continue."}
    if view == "labor" and (jobs_window or jobs_history) and not warning:
        result = labor.handle(batch, params, adjacent=jobs_window, history=jobs_history)
    else:
        result = VIEWS[view](batch, {**params, "view": view})
    if batch is not store.batch or warning != store.warning:
        return 409, {
            "error": "Data changed during the request. Refresh data to continue."
        }
    return 200, result


class WorkspaceRequest:
    """Origin checks, request dispatch and response policy for both serving modes."""

    @property
    def request_headers(self) -> Headers:
        # Starlette already preserves repeated headers. Adapt only the stdlib
        # loopback handler, whose HTTPMessage.items() also includes duplicates.
        if isinstance(self.headers, Headers):
            return self.headers
        return Headers(self.headers)

    def reply(
        self,
        status,
        body,
        kind="application/json; charset=utf-8",
        attachment=None,
        *,
        extra_headers=None,
        compressible=False,
        immutable=False,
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
        if kind.startswith("text/html") and immutable and body.startswith(b"<!doctype html>"):
            # Only the build-pinned, byte-identical bootstrap of the local shell.
            # Keep other inline scripts, handlers, data URLs and eval blocked.
            boot = re.search(rb'<script data-start="([A-Za-z0-9+/]{43}=)"[^>]*>(.*?)</script>', body, re.S)
            if boot and base64.b64encode(hashlib.sha256(boot[2]).digest()) == boot[1]:
                headers["Content-Security-Policy"] += "; script-src 'self' 'sha256-" + boot[1].decode("ascii") + "'"
        if attachment:
            headers["Content-Disposition"] = (
                f'attachment; filename="Daily-{attachment}.html"'
            )
        if extra_headers:
            headers.update(extra_headers)
        if (
            (compressible or immutable)
            and status == 200
            and self.command == "GET"
            and len(body) > 1000
        ):
            headers["Vary"] = "Accept-Encoding"
            variants = getattr(self.server, "brotli", None) if immutable else None
            compressed = variants.get(body) if variants else None
            coding = _response_encoding(self.request_headers, compressed is not None)
            if coding == "br":
                body = compressed
                headers["Content-Encoding"] = coding
            elif coding == "gzip":
                body = (
                    _compressed_public_bytes(body)
                    if immutable
                    else gzip.compress(body, compresslevel=3, mtime=0)
                )
                headers["Content-Encoding"] = coding
            elif coding is None:
                status, body = 406, b""
                headers["Cache-Control"] = "no-store"
        headers["Content-Length"] = str(len(body))
        self.respond(status, body, headers)

    def _upload_length(self, origin, intent, media_type):
        headers = self.request_headers
        if (
            headers.getlist("Origin") != [origin]
            or headers.getlist("X-MacroPulse-Intent") != [intent]
            or headers.getlist("Content-Type") != [media_type]
            or "Transfer-Encoding" in headers
            or len(headers.getlist("Content-Length")) != 1
        ):
            return None
        return int(headers["Content-Length"])

    def review_request(self, host, query, origin=None):
        length = self._upload_length(
            origin or "http://" + host, "review", "application/octet-stream"
        )
        if length is None:
            return self.reply(403, {})
        headers = self.request_headers
        splits = headers.getlist("X-MacroPulse-Split")
        views = headers.getlist("X-MacroPulse-View") or ["all"]
        if (
            len(splits) > 1
            or len(views) != 1
            or views[0] not in review.VIEWS
            or (not query and views[0] != "all")
            or query not in ("", "report=1", "report=pdf")
        ):
            return self.reply(400, {})
        boundary = int(splits[0]) if splits else length
        if not 0 < boundary <= length:
            return self.reply(400, {})
        if max(boundary, length - boundary) > review.LIMIT:
            return self.reply(413, {})
        raw = self.read_upload(length)
        if len(raw) != length:
            return self.reply(400, {})
        try:
            result = review.inspect(
                raw[:boundary],
                raw[boundary:] or None,
                report=bool(query),
                view=views[0],
            )
            if query == "report=pdf":
                if getattr(getattr(self, "server", None), "public_origin", None):
                    from publish.printing import render_pdf

                    pdf = render_pdf(result["html"])
                else:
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

    def personal_request(self, origin, query):
        if self.command != "POST" or query:
            return self.reply(403, {})
        length = self._upload_length(origin, "calculate", "application/json")
        if length is None:
            return self.reply(403, {})
        if not 0 < length <= PERSONAL_LIMIT:
            return self.reply(413, {})
        try:
            body = self.read_upload(length)
            if len(body) != length:
                return self.reply(400, {})
            request = json.loads(body)
            # Join only to the already-loaded snapshot. Never refresh or
            # forward a private request to the query service.
            if isinstance(request, dict) and request.get("official"):
                store = self.server.store
                batch = store.batch
                if not batch:
                    return self.reply(409, {})
                warning = store.warning
                expected = ("saved." if warning else "") + batch.batch_id
                if self.request_headers.getlist("X-MacroPulse-Batch") != [expected]:
                    return self.reply(409, {})
                result = personal.calculate(request, batch)
                if store.batch is not batch or store.warning != warning:
                    return self.reply(409, {})
                return self.reply(200, result)
            return self.reply(200, personal.calculate(request))
        except (csv.Error, RecursionError, ArithmeticError):
            return self.reply(422, {})

    def static_file(self, path):
        if path == "/":
            path = "/index.html"
        if not re.fullmatch(
            r"/(index\.html|[\w-]+\.svg|assets/(?:csv|preact)-license\.txt|assets/[\w.-]+\.(?:js|css|woff2|svg))", path
        ):
            return self.reply(404, {})
        file = SITE / path[1:]
        packed = file.suffix == ".js" and not file.is_file()
        if packed:
            file = file.with_suffix(".js.br")
        if not file.is_file() or not file.resolve().is_relative_to(SITE):
            return self.reply(404, {})
        # Only Vite content-addressed code may survive a navigation. The HTML
        # still selects the build on every visit. Data and exports stay no-store.
        hashed = re.fullmatch(r"/assets/[\w-]+-[a-zA-Z0-9_-]{8}\.(?:js|css)", path)
        cache = {"Cache-Control": "private, max-age=86400, immutable"}
        return self.reply(
            200,
            module_bytes(file.read_bytes()) if packed else file.read_bytes(),
            mimetypes.guess_type(path)[0] or "application/octet-stream",
            # The stylesheet travels with the HTML. Its compressed bytes may
            # be reused on the server. The browser still gets a fresh shell.
            immutable=packed or file.suffix in (".js", ".css", ".html"),
            extra_headers=cache if hashed else None,
        )

    def briefing_request(self, intent, params, ai, origin, public):
        headers = self.request_headers
        if not briefing_requests.allowed(intent, headers, params, origin, ai):
            return self.reply(403, {})
        # Rebuild the evidence from the pinned batch before contacting a provider.
        store = self.server.store
        interpret = intent == briefing_requests.INTERPRET
        status, report = dispatch(
            store,
            "brief-topics" if interpret else "briefing",
            {"country": params["country"]} if interpret else params,
            headers.get("X-MacroPulse-Batch"),
        )
        if status != 200:
            return self.reply(status, report)
        if interpret:
            result = briefing_requests.interpret(
                store, ai, headers, params, report, public=public
            )
        else:
            result = briefing_requests.briefing(
                store,
                ai,
                headers,
                report,
                generate=intent == briefing_requests.GENERATE,
            )
        return self.reply(*result)

    def handle_request(self):
        public = getattr(self.server, "public_origin", None)
        origin = public or f"http://127.0.0.1:{self.server.server_port}"
        host = urlsplit(origin).netloc
        headers = self.request_headers
        if (
            headers.getlist("Host") != [host]
            or headers.getlist("Origin") not in ([], [origin])
            or (
                self.path.startswith("/api/")
                and any(
                    site in ("cross-site", "same-site")
                    for site in headers.getlist("Sec-Fetch-Site")
                )
            )
        ):
            return self.reply(403, {})
        if len(headers.getlist("X-MacroPulse-Batch")) > 1:
            return self.reply(400, {})
        url = urlsplit(self.path)
        path = url.path
        if path == "/api/personal":
            return self.personal_request(origin, url.query)
        if path == "/api/review":
            if self.command != "POST":
                return self.reply(405, {})
            return self.review_request(host, url.query, origin)
        intent = briefing_requests.ACTIONS.get(path)
        if (self.command == "POST") != (intent is not None):
            return self.reply(405, {})
        if not path.startswith("/api/"):
            return self.static_file(path)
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
        local_frozen = (
            not public
            and getattr(getattr(self.server.store, "batch", None), "frozen", False)
            is True
        )
        if local_frozen:
            ai = None
        if intent:
            return self.briefing_request(intent, params, ai, origin, public)
        return self.read_view(path, params, ai, local_frozen)

    def read_view(self, path, params, ai, local_frozen):
        headers = self.request_headers
        jobs = headers.getlist("X-MacroPulse-Jobs")
        status, result = dispatch(
            self.server.store,
            path[5:],
            params,
            headers.get("X-MacroPulse-Batch"),
            local_frozen and jobs == ["adjacent"],
            jobs_history=jobs == ["history"],
        )
        # A first visit can start the public study as soon as the overview
        # headers arrive. The study endpoint still checks this exact batch.
        if (
            path == "/api/brief-topics"
            and status == 200
            and ai is not None
            and not self.server.store.warning
        ):
            result["can_interpret"] = True
        overview = path == "/api/overview"
        headers = None
        if overview and status == 200:
            pin = ("saved." if result["cached"] else "") + result["batch_id"]
            headers = {"X-MacroPulse-Batch": pin}
        # The hosted middleware already compresses study reads. Keep their
        # contents request-specific in both modes, including the batch check.
        study = local_frozen and path in (
            "/api/annual-baseline",
            "/api/labor",
            "/api/research",
            "/api/supplement",
        )
        frozen = overview and status == 200 and result.get("frozen") is True
        # Serialize the current result even on refresh. Only identical response
        # bytes may reuse a compressed representation, never just a batch ID.
        self.reply(
            status,
            result,
            compressible=overview or study or path == "/api/brief-topics",
            immutable=frozen,
            extra_headers=headers,
        )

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
