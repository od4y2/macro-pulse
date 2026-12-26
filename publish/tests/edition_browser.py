"""Exercise the uploaded assets against a loopback-only, model-free service."""

import os
import socket
import subprocess
import sys
from pathlib import Path
from threading import Thread

import uvicorn


def main():
    spec = Path(__file__).resolve().with_name("edition.cjs")
    bundle = Path(sys.argv[1]).resolve(strict=True)
    cases = sys.argv[2:] or ["source", "rotation", "idle", "return", "quiet"]
    os.chdir(bundle)
    sys.path[:0] = [str(bundle), str(bundle / "src")]
    for name in ("FRED_API_KEY", "MP_CLOCK_TOKEN", "MACROPULSE_BRIEFING_API_KEY", "RAILWAY_PUBLIC_DOMAIN"):
        os.environ.pop(name, None)
    os.environ.update(MP_PUBLIC_HOST="macro.example.org", MP_ENABLE_AI="0")
    from publish.hosted import hosted

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        app = hosted(port)
        assert not app.state.readiness["ai"]
        assert app.state.readiness["release"] == (bundle / "web/.cache/release").read_text().strip()
        config = uvicorn.Config(app, access_log=False, log_level="warning", proxy_headers=False)
        server = uvicorn.Server(config)
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            subprocess.run(["node", str(spec), str(port), *cases], check=True)
        finally:
            server.should_exit = True
            thread.join(timeout=4)


if __name__ == "__main__":
    main()
