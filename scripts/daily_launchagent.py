"""Emit the local Daily launchd definition. No configuration is installed by this script."""

import plistlib
import sys
from pathlib import Path


def configuration(root: Path, interpreter: str) -> dict:
    folder = root / "logs" / "daily"
    return {
        "Label": "com.macropulse.daily",
        "ProgramArguments": [
            interpreter,
            "-B",
            "-E",
            "-s",
            "-m",
            "macropulse.daily",
            "--scheduled",
            "--directory",
            str(folder),
        ],
        "WorkingDirectory": str(root / "src"),
        "RunAtLoad": True,
        # The guard runs on the hour, including after wake. It checks in
        # Shanghai time and exits before network access if already up to date.
        "StartCalendarInterval": {"Minute": 0},
        "ProcessType": "Background",
        "Umask": 0o077,
        "StandardOutPath": str(folder / "scheduler.log"),
        "StandardErrorPath": str(folder / "scheduler-errors.log"),
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    if not (root / "src/macropulse/daily/__main__.py").is_file():
        raise SystemExit("Missing Daily module")
    sys.stdout.buffer.write(plistlib.dumps(configuration(root, sys.executable)))
