"""Run with PYTHONPATH=src python -m macropulse.daily from the checkout."""

import argparse
import json
from pathlib import Path

from .runner import check_status, refresh


def main():
    parser = argparse.ArgumentParser(description="MacroPulse Daily")
    parser.add_argument("--directory", type=Path, default=Path("logs/daily"))
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--scheduled",
        action="store_true",
        help="check 08:00 Shanghai date before fetching",
    )
    action.add_argument("--status", action="store_true", help="read local status only")
    args = parser.parse_args()
    if args.status:
        print(json.dumps(check_status(args.directory), ensure_ascii=False))
        return 0
    try:
        result = refresh(args.directory, scheduled=args.scheduled)
    except BlockingIOError:
        print("A check is already running.")
        return 0
    if result != "current":
        print(result, json.dumps(check_status(args.directory), ensure_ascii=False))
    return 1 if result == "unavailable" else 0


if __name__ == "__main__":
    raise SystemExit(main())
