"""Read-only 4.4 export screen. Stop your own local 5458 preview before running."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


class Export(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/transfer" or self.headers.get("Host") != "127.0.0.1:5458":
            self.send_error(404)
            return
        body = Path(__file__).with_suffix(".html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 5458), Export) as server:
        print("http://127.0.0.1:5458/transfer · Stop with Control+C")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
