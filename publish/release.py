"""Publish a fingerprinted build to the existing, free MacroPulse service only."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from publish.prepare import fingerprint, release_id
from publish.sources import HERE, OUT, ROOT, digest

PROJECT = "c916f8ab-15a7-4896-a41e-e885b757def9"
WORKSPACE = "8fda1367-50ba-4f61-a22b-5996837e3e8f"
SERVICE = "28312c96-f871-4dc8-a1ae-078142de1ca7"
TARGET = ["--project", PROJECT, "--environment", "production", "--service", SERVICE]
CLI = str(OUT / "cli/railway")
READY = "https://macropulse-production-ccc51b9c.up.railway.app/ready"


def free_only():
    query = (
        '{workspace(workspaceId:"'
        + WORKSPACE
        + '"){plan customer{isTrialing trialDaysRemaining hasExhaustedFreePlan'
        " remainingUsageCreditBalance}}}"
    )
    raw = subprocess.check_output([CLI, "api", query, "--compact"], cwd=OUT)
    account = json.loads(raw)["data"]["workspace"]
    customer = account["customer"]
    trial = (
        account["plan"] == "HOBBY"
        and customer["isTrialing"] is True
        and customer["trialDaysRemaining"] > 0
        and float(customer["remainingUsageCreditBalance"]) > 0
    )
    if customer["hasExhaustedFreePlan"] or not (trial or account["plan"] == "FREE"):
        raise SystemExit("No active free hosting allowance. No deployment made.")


def set_dedicated_key():
    sys.path.insert(0, str(ROOT))
    from web.briefing_key import load_key

    value = load_key(ROOT / ".env.briefing.local")
    result = subprocess.run(
        [
            CLI,
            "variable",
            "set",
            *TARGET,
            "--skip-deploys",
            "--stdin",
            "MACROPULSE_BRIEFING_API_KEY",
        ],
        cwd=OUT,
        check=False,
        input=value.encode("ascii"),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=90,
    )
    if result.returncode:
        raise SystemExit("Railway could not save the briefing credential.")
    print("Briefing credential configured on the server.")


def verify(folder):
    if folder.parent != OUT or not folder.name.startswith("build-"):
        raise SystemExit("Expected a private build directory.")
    bundle = folder / "bundle"
    if bundle.is_symlink() or not bundle.is_dir():
        raise SystemExit("Missing bundle")
    files = fingerprint(bundle)
    if files != json.loads((folder / "files.json").read_text()):
        raise SystemExit("Release contents changed after staging")
    release = release_id(files)
    if (bundle / "web/.cache/release").read_text() != release:
        raise SystemExit("Release ID mismatch")
    return bundle, release, files


def product_version(bundle):
    marker = bundle.parent / "version"
    if not marker.exists():
        return "4.0"  # Historical cloud releases predate version markers.
    value = marker.read_text().strip()
    if not re.fullmatch(r"\d+\.\d+", value):
        raise SystemExit("Invalid product version")
    return value


def check_target(bundle, previous):
    """Never replace an unexpected release or strand revisions on the volume."""
    state = json.loads(subprocess.check_output(
        ["curl", "--fail", "--silent", "--show-error", "--max-time", "20", READY]
    ))
    seed = json.loads((bundle / "web/.cache/batch.json").read_bytes())["batch_id"][:12]
    if state.get("status") != "ok" or state.get("release") != previous:
        raise SystemExit("Production changed, inspect its release before uploading.")
    if state.get("seed", state.get("batch")) != seed:
        raise SystemExit("Production seed differs, review the revision history first.")
    print("Replacing", previous, "seed", seed, "active batch", state["batch"], flush=True)


def archive(bundle, release, files):
    """Portable Docker build context. Preserve dotfiles and omit work and tooling."""
    output = HERE / "restore" / f"MacroPulse-{product_version(bundle)}-{release}-cloud.zip"
    if not output.exists():
        output.parent.mkdir(exist_ok=True)
        with ZipFile(output, "x") as package:
            for name in sorted(files):
                item = ZipInfo(name)
                item.external_attr = 0o100644 << 16
                package.writestr(item, (bundle / name).read_bytes(), ZIP_DEFLATED, 9)
    with ZipFile(output) as package:
        if package.namelist() != sorted(files):
            raise SystemExit("Unexpected archive members")
        for name, expected in files.items():
            if hashlib.sha256(package.read(name)).hexdigest() != expected:
                raise SystemExit("Archive mismatch: " + name)
    print(output, len(files), "files", output.stat().st_size, "bytes")
    print("SHA256", digest(output))


def wait_for_release(bundle, release, timeout=240):
    expected_batch = json.loads((bundle / "web/.cache/batch.json").read_text())[
        "batch_id"
    ][:12]
    deadline = time.monotonic() + timeout
    while True:
        response = subprocess.run(
            ["curl", "--fail", "--silent", "--max-time", "15", READY],
            capture_output=True,
            check=False,
        )
        try:
            data = json.loads(response.stdout)
        except (ValueError, UnicodeDecodeError):
            data = {}
        if (
            response.returncode == 0
            and data.get("release") == release
            and data.get("status") == "ok"
            and (data.get("batch") == expected_batch or (
                data.get("updates") and data.get("seed") == expected_batch
            ))
        ):
            print(
                "Online",
                release,
                data["batch"],
                "AI enabled" if data.get("ai") else "AI off",
            )
            return
        if time.monotonic() >= deadline:
            raise SystemExit(
                "Release not confirmed. Inspect Railway deployment before proceeding."
            )
        time.sleep(6)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--previous", help="Expected release currently serving production")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--archive", action="store_true")
    action.add_argument("--check-online", action="store_true")
    action.add_argument("--configure-key", action="store_true")
    action.add_argument("--deploy", action="store_true")
    args = parser.parse_args()
    if args.deploy and not args.previous:
        parser.error("--deploy requires --previous with the verified online release ID")
    bundle, release, files = verify(args.directory.resolve())
    print("Verified", release, flush=True)
    if args.archive:
        archive(bundle, release, files)
    elif args.check_online:
        wait_for_release(bundle, release, timeout=0)
    elif not args.check:
        free_only()
        if args.configure_key:
            set_dedicated_key()
        else:
            check_target(bundle, args.previous)
            subprocess.run(
                [
                    CLI,
                    "up",
                    str(bundle),
                    "--path-as-root",
                    "--no-gitignore",
                    "--detach",
                    *TARGET,
                    "--message",
                    f"MacroPulse {product_version(bundle)} {release}",
                ],
                cwd=bundle,
                check=True,
            )
            wait_for_release(bundle, release)
