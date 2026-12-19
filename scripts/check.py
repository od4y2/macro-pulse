"""Local checks. Run with the project interpreter and optional --full."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full",
        action="store_true",
        help="Include all tests on a temporary local Docker database",
    )
    args = parser.parse_args()
    env = os.environ.copy()
    for key in (
        "NEON_DATABASE_URL",
        "DATABASE_URL",
        "MACROPULSE_TEST_DB_URL",
        "FRED_API_KEY",
        "MACROPULSE_API_URL",
    ):
        env.pop(key, None)
    for key in list(env):
        if key.startswith("LLM_"):
            del env[key]
    env["PYTHONPATH"] = str(ROOT / "src")
    checks = [
        ["ruff", "check", "src", "app", "tests", "scripts", "alembic", "web"],
        [
            "pytest",
            "-q",
            *(
                ["--postgres", "tests", "web/tests"]
                if args.full
                else ["tests/test_architecture.py"]
            ),
        ],
    ]
    for check in checks:
        rc = subprocess.run(
            [sys.executable, "-m", *check], cwd=ROOT, env=env, check=False
        ).returncode
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
