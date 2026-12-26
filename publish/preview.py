"""Start the pinned release or an isolated, newly built candidate on loopback."""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from threading import Thread
from urllib.request import ProxyHandler, build_opener

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from publish.release import verify
from publish.sources import CURRENT, OUT, digest


def checked_work(source=None):
    pinned = source is not None or Path.cwd() == CURRENT
    source = source or CURRENT
    target = json.loads((source / "release.json").read_text())
    if pinned and not target.get("build"):
        raise SystemExit(f"No verified local build for {source.name}")
    folder = (OUT / target["build"]).resolve() if pinned else Path.cwd().parent
    _, release, files = verify(folder)
    if pinned and release != target["release"]:
        raise SystemExit(f"Local release differs from {source.name}/release.json")
    work = folder / "work"
    manifest = json.loads((source / "inputs.json").read_text())
    batch = "web/.cache/batch.json"
    if source != CURRENT and files.get(batch) != manifest["snapshot"][batch]:
        raise SystemExit("Local snapshot differs from the pinned edition")
    shared = manifest["shared"]
    files["web/tools/research_pdf.cjs"] = shared["web/tools/research_pdf.cjs"]
    for name, expected in files.items():
        if digest(work / name) != expected:
            raise SystemExit("Preview differs from the verified release: " + name)
    return work, release, target["port"] if pinned else 5441


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source", type=Path, help="Product directory with release and snapshot pins"
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--serve", action="store_true")
    action.add_argument("--check", action="store_true")
    args = parser.parse_args()
    work, release, port = checked_work(args.source)
    url = f"http://127.0.0.1:{port}/"
    index = (work / "web/.cache/site/index.html").read_bytes()
    opener = build_opener(ProxyHandler({}))

    def ready():
        pid = subprocess.run(
            ["/usr/sbin/lsof", "-nP", f"-tiTCP:{port}", "-sTCP:LISTEN"],
            capture_output=True,
            check=False,
            text=True,
        ).stdout.strip()
        if not pid.isdecimal():
            return False
        cwd = subprocess.run(
            ["/usr/sbin/lsof", "-a", "-p", pid, "-d", "cwd", "-Fn"],
            capture_output=True,
            check=False,
            text=True,
        ).stdout.splitlines()
        if "n" + str(work) not in cwd:
            return False
        try:
            with opener.open(url, timeout=2) as response:
                if response.read(len(index) + 1) != index:
                    return False
            with opener.open(url + "frozen/health", timeout=2) as response:
                return json.load(response).get("data_mode") == "frozen"
        except (OSError, ValueError):
            return False

    product = args.source.name if args.source else "MacroPulse 4.0"
    print(f"{product}  {release}  {url}", flush=True)
    if ready():
        if not args.serve and not args.check:
            subprocess.run(["/usr/bin/open", url], check=True)
        return
    if args.check:
        raise SystemExit("The verified preview is not running.")

    def launch_browser():
        for _ in range(60):
            time.sleep(0.5)
            if ready():
                subprocess.run(["/usr/bin/open", url], check=True)
                return

    os.chdir(work)
    sys.path[:0] = [str(work), str(work / "src")]
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    import uvicorn
    from web.preview4 import preview

    app = preview(port)
    if not args.serve:
        Thread(target=launch_browser, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
