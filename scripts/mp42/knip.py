"""Report unused symbols with Knip. Never delete based on graph reachability alone."""

import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATEGORIES = ("exports", "types", "dependencies", "unlisted", "unresolved")


def scan(web: Path):
    package = HERE / "node_modules/knip"
    installed = json.loads((package / "package.json").read_bytes())
    locked = json.loads((HERE / "package-lock.json").read_bytes())
    if installed["version"] != locked["packages"]["node_modules/knip"]["version"]:
        raise ValueError("Knip version differs from the developer lock")
    result = subprocess.run(
        [
            "node",
            str(package / "bin/knip.js"),
            "--config",
            str(HERE / "knip.json"),
            "--include",
            ",".join(CATEGORIES),
            "--reporter",
            "json",
            "--no-progress",
            "--no-gitignore",
            "--no-config-hints",
            "--no-exit-code",
        ],
        cwd=web,
        capture_output=True,
        text=True,
        check=True,
    )
    rows = json.loads(result.stdout)["issues"]
    return [
        {
            "severity": "review",
            "path": "src/web/" + row["file"],
            "kind": "knip-" + key,
            "detail": item["name"],
            "line": item.get("line"),
        }
        for row in rows
        for key in CATEGORIES
        for item in row.get(key, [])
    ]
