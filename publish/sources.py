"""Materialize one editable MacroPulse tree in an isolated workspace."""

import hashlib
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MP = ROOT / "logs/mp4"
OUT = MP / "online"
CURRENT = ROOT / "MacroPulse4"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy(src, dst):
    if not src.is_file() or src.resolve() != src.absolute():
        raise ValueError(f"Missing or linked file: {src.name}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    dst.chmod(0o644)


def pinned(source, work, expected):
    for name, sha in expected.items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or (work / path).exists():
            raise ValueError("Invalid or overlapping input: " + name)
        copy(source / path, work / path)
        if digest(work / path) != sha:
            raise ValueError(
                "Input changed. Review before updating inputs.json: " + name
            )


def materialize(work, source, data, *, production=False):
    inputs = json.loads((source / "inputs.json").read_text())
    readings = "web/brief_readings.json"
    if production:
        # The volume indexes revisions by the original production batch.
        # Keep all other snapshot hashes, including the Daily archive.
        live = json.loads((source / "production.json").read_bytes())
        inputs["batch_id"] = live["batch_id"]
        inputs["snapshot"]["web/.cache/batch.json"] = live["batch_sha256"]
        pinned(data, work, {readings: live["readings_sha256"]})
        # The briefing identity includes the batch. Only the identity may
        # differ between the approved public and local texts.
        def articles(folder):
            book = json.loads((folder / readings).read_bytes())
            for topics in book.values():
                for item in topics.values():
                    del item["input_id"]
            return book

        if articles(source) != articles(work):
            raise ValueError("Review revised briefing text before publication")
    # Keep Classic, reports and shared Python code single-sourced. Only the 4.0
    # briefing transport is different and lives alongside the workspace.
    pinned(ROOT, work, inputs["shared"])
    for name in inputs["snapshot"]:
        if name != "web/.cache/batch.json" and not re.fullmatch(
            r"logs/daily/(?:\d{4}-\d\d-\d\d-\d{6}-[a-f0-9]{6}\.(html|json)|index\.html|last-check\.json)",
            name,
        ):
            raise ValueError("Unexpected public input: " + name)
    pinned(data, work, inputs["snapshot"])
    if (
        json.loads((work / "web/.cache/batch.json").read_bytes())["batch_id"]
        != inputs["batch_id"]
    ):
        raise ValueError("Unexpected snapshot batch")
    for pattern in (
        "src/macropulse/**/*.py",
        "web/*.py",
        "web/public/*.svg",
        "web/src/**/*",
        "web/tests/*",
        "web/package.json",
        "web/package-lock.json",
        "web/tsconfig.json",
        "web/vite.workspace.mjs",
        "web/packedText.mjs",
        "web/index.html",
        "web/brief_readings.json",
        "web/insights_wdi.json",
    ):
        for path in source.glob(pattern):
            if path.is_symlink():
                raise ValueError("Linked source: " + path.name)
            if not path.is_file() or path.name == ".DS_Store":
                continue
            if path.suffix not in {
                ".py",
                ".ts",
                ".tsx",
                ".css",
                ".js",
                ".cjs",
                ".mjs",
                ".swift",
                ".svg",
                ".json",
                ".html",
                ".webp",
                ".txt",
            }:
                raise ValueError("Unrecognized source: " + path.name)
            if production and path == source / readings:
                continue
            dest = work / path.relative_to(source)
            if dest.exists():
                raise ValueError("Multiple sources for " + str(dest.relative_to(work)))
            copy(path, dest)
    for name in (
        "web/src/app/App.tsx",
        "web/src/explore/ChangeFinder.tsx",
        "web/src/comparison/CountryProfile.tsx",
        "web/brief_analysis.py",
        "web/tests/check_research_matrix.mjs",
        "web/tests/check_brief_edition.py",
    ):
        if not (work / name).is_file():
            raise ValueError("Incomplete 4.0 workspace: " + name)
