"""Build a private release from one reviewed MP4 tree. Never upload the checkout."""

import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from publish.sources import CURRENT, HERE, OUT, ROOT, copy, digest, materialize

RUNTIME = (
    "__init__.py", "hosted.py", "allowance.py", "printing.py", "start.py",
    "schedule.py", "observations.py",
)
# Reviewed candidate locks must not replace the shared 3.2/4.0 installation.
CSV_WORKSPACE_LOCK = "731aa0e3fd7637373b8e4c59d3cb15614b972db5682774729e8d2dc224c49e81"
MP42_WORKSPACE_LOCK = "66668704c636054000093585b184bccc0904bbe5978a95ba9a3a50a12fd105b7"
MP44_WORKSPACE_LOCK = "8f447925262bfa9922487b8abd28775c38ab234bc4b12f2cfa0b28b89d01b5cb"
SENSITIVE = re.compile(
    rb"(?:sk-(?:ws-)?[a-zA-Z0-9_.~-]{18,}|postgres(?:ql)?(?:\+psycopg)?://[^\s/]+:[^\s/]+@|-----BEGIN [A-Z ]*PRIVATE KEY-----|/Users/[^/ ]+/|gh[pousr]_[A-Za-z0-9]{30,})"
)


def frontend_dependencies(web):
    lock = digest(web / "package-lock.json")
    if lock == digest(ROOT / "web/package-lock.json"):
        (web / "node_modules").symlink_to(ROOT / "web/node_modules", target_is_directory=True)
        return
    if lock not in (CSV_WORKSPACE_LOCK, MP42_WORKSPACE_LOCK, MP44_WORKSPACE_LOCK):
        raise ValueError("Workspace dependency lock has changed")
    # The staging directory is new. ci checks the manifest against the lock
    # and verifies the integrity of packages fetched from cache or registry.
    subprocess.run(
        ["npm", "ci", "--ignore-scripts", "--prefer-offline", "--no-fund", "--no-audit"],
        cwd=web,
        check=True,
    )


def assemble(work, source, data, *, production=False):
    current = (source / "inputs.json").is_file()
    if current:
        materialize(work, source, data, production=production)
        (work / "Start-MP4.command").symlink_to(source / "Start-MP4.command")
    else:
        if production or source == CURRENT or not (source / "web/src/App.tsx").is_file():
            raise ValueError("Missing 4.0 input manifest or unrecognized source")
        from publish import legacy

        legacy.prepare(work, source)

    for name in RUNTIME:
        copy(HERE / name, work / "publish" / name)
    for name in ("Dockerfile", "requirements.txt"):
        copy(HERE / name, work / name)
    if digest(HERE / "package-lock.json") != digest(OUT / "package-lock.json"):
        raise ValueError("Minifier dependency lock has changed")
    frontend_dependencies(work / "web")
    return work


def fingerprint(folder):
    result = {}
    for f in sorted(folder.rglob("*")):
        if f.is_symlink():
            raise ValueError("Linked file in bundle")
        if not f.is_file():
            continue
        rel = str(f.relative_to(folder))
        if SENSITIVE.search(f.read_bytes()) or ".env" in rel:
            raise ValueError("Review sensitive pattern in " + rel)
        result[rel] = digest(f)
    return result


def release_id(files):
    # The marker records the ID and cannot participate in its own hash.
    contents = {k: v for k, v in files.items() if k != "web/.cache/release"}
    return hashlib.sha256(json.dumps(contents, sort_keys=True).encode()).hexdigest()[
        :16
    ]


def package(work):
    root = work.parent
    stage = root / "bundle"
    stage.mkdir()
    for pattern in (
        "publish/*.py",
        "src/macropulse/**/*.py",
        "app/*.py",
        "app/brand/*.svg",
        "web/*.py",
        "web/src/*.json",
        "web/.cache/site/**/*",
        "logs/daily/*",
        "scripts/*.py",
        "web/.cache/batch.json",
        "web/brief_readings.json",
        "web/insights_wdi.json",
        ".streamlit/config.toml",
        "Dockerfile",
        "requirements.txt",
    ):
        for f in work.glob(pattern):
            if f.is_file() and f.suffix not in (".orig", ".rej"):
                copy(f, stage / f.relative_to(work))
    files = fingerprint(stage)
    release = release_id(files)
    (stage / "web/.cache/release").write_text(release)
    (work / "web/.cache/release").write_text(release)
    files["web/.cache/release"] = digest(stage / "web/.cache/release")
    (root / "files.json").write_text(json.dumps(files, indent=2))
    size = sum(
        len(gzip.compress(p.read_bytes(), compresslevel=9, mtime=0))
        for p in (stage / "web/.cache/site").rglob("*")
        if p.is_file()
    )
    print("release", release, "files", len(files), "static gzip", size, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path)
    parser.add_argument(
        "--production", action="store_true",
        help="Use production.json and the seed and readings from a previous cloud bundle",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=None,
        help="Root containing only the pinned snapshot inputs read by this build",
    )
    parser.add_argument(
        "--save-source",
        type=Path,
        help="Restore legacy pre-integration source from historical patches",
    )
    opt = parser.parse_args()
    if opt.source is None:
        opt.source = ROOT / "MacroPulse4_7_Inquiry" if opt.production or not CURRENT.exists() else CURRENT
    if opt.production and os.environ.get("MP_OFFLINE_SHELL") == "1":
        parser.error("Unset MP_OFFLINE_SHELL for the hosted build")
    if opt.production and (opt.save_source or not opt.data):
        parser.error("--production requires --data pointing to the unpacked cloud bundle")
    OUT.mkdir(parents=True, exist_ok=True)
    if opt.save_source:
        folder = opt.save_source.resolve()
        if folder.parent != OUT or opt.source != CURRENT:
            parser.error("Save a fresh integrated tree under logs/mp4/online/")
        folder.mkdir()
        from publish import legacy

        legacy.materialize(folder, None)
        print(folder, flush=True)
        raise SystemExit()
    directory = Path(tempfile.mkdtemp(prefix="build-", dir=OUT))
    print(directory, flush=True)
    data = opt.data
    if data is None:
        data = OUT / "source"
        manifest = opt.source / "inputs.json"
        if manifest.is_file():
            batch_id = json.loads(manifest.read_bytes())["batch_id"]
            if not re.fullmatch(r"[0-9a-f]{64}", batch_id):
                parser.error("Invalid snapshot batch")
            archived = OUT / "snapshots" / batch_id
            if archived.is_dir():
                data = archived
    work = assemble(directory / "work", opt.source.resolve(), data.resolve(), production=opt.production)
    if opt.production:
        version = json.loads((opt.source / "production.json").read_bytes())["version"]
        if not re.fullmatch(r"\d+\.\d+", version):
            parser.error("Invalid product version")
        (directory / "version").write_text(version)
    subprocess.run(["npm", "run", "build"], cwd=work / "web", check=True)
    package(work)
