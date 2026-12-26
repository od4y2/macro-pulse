"""Install the clock credential over stdin on the two existing production services."""

import argparse
import re
import secrets
import subprocess
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from publish.release import CLI, OUT, PROJECT, ROOT, SERVICE, free_only

CLOCK = "5b0bd993-d600-452b-9b75-ee39bb39120d"


def variable(service, name, value):
    result = subprocess.run(
        [
            CLI,
            "variable",
            "set",
            "--project",
            PROJECT,
            "--environment",
            "production",
            "--service",
            service,
            "--skip-deploys",
            "--stdin",
            name,
        ],
        cwd=OUT,
        input=value,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=90,
        check=False,
    )
    if result.returncode:
        raise SystemExit("Unable to provision " + name)
    print(name, "configured on", "site" if service == SERVICE else "clock", flush=True)


def fred_key():
    with (ROOT / ".env.local").open("rb") as source:
        for line in source:
            if line.startswith(b"FRED_API_KEY="):
                value = line.partition(b"=")[2].strip().strip(b"\"'")
                if re.fullmatch(rb"[a-z0-9]{32}", value):
                    return value
    raise SystemExit("No usable FRED_API_KEY in local project configuration")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--pair", action="store_true")
    action.add_argument("--fred", action="store_true")
    options = parser.parse_args()
    free_only()
    if options.pair:
        token = secrets.token_urlsafe(36).encode("ascii")
        variable(CLOCK, "MP_CLOCK_TOKEN", token)
        variable(SERVICE, "MP_CLOCK_TOKEN", token)
    else:
        variable(SERVICE, "FRED_API_KEY", fred_key())
