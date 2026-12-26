"""Inspect one existing MP4 work tree and bundle without executing either."""

import gzip
import json
import re
from pathlib import Path

from publish.prepare import RUNTIME, fingerprint, release_id
from publish.sources import digest

SITE = "web/.cache/site/"
MARKER = "web/.cache/release"
CSV = "@vanillaes/csv"
CSV_NOTICE = SITE + "assets/csv-license.txt"
DEV_DIRS = {"tests", "__tests__", "fixtures", "node_modules", "__pycache__"}
STARTUP = {"web/src/initialTheme.js", "web/src/initialOverview.js"}


def _file(base, name):
    rel = Path(name)
    path = base / rel
    if (
        rel.is_absolute()
        or ".." in rel.parts
        or ".env" in name
        or path.resolve() != path.absolute()
    ):
        raise ValueError(f"Unsafe or linked path: {name}")
    return path


def _object(data, name):
    if isinstance(data, dict):
        return data
    raise ValueError(f"Expected JSON object in {name}")


def _read_object(base, name):
    return _object(json.loads(_file(base, name).read_bytes()), name)


def _sources(source):
    """Include nested Python even if an older materializer overlooks it."""
    for folder in ("src/macropulse", "web"):
        for directory, dirs, names in _file(source, folder).walk():
            dirs[:] = [d for d in dirs if d not in DEV_DIRS and not d.startswith(".")]
            for name in names:
                path = directory / name
                if (
                    name.startswith(".")
                    or path.suffix != ".py"
                    and not (
                        path.is_relative_to(source / "web/src")
                        or path.is_relative_to(source / "web/public")
                        and path.suffix == ".svg"
                    )
                ):
                    continue
                yield path.relative_to(source).as_posix()
    for name in (
        "package.json",
        "package-lock.json",
        "tsconfig.json",
        "vite.workspace.mjs",
        "index.html",
        "brief_readings.json",
        "insights_wdi.json",
    ):
        yield "web/" + name


def _runtime_inputs(source, work, files, report):
    inputs = _read_object(source, "inputs.json")
    expected = {MARKER, "Dockerfile", "requirements.txt", "web/.cache/batch.json"}
    expected.update(f"publish/{name}" for name in RUNTIME)
    for group in ("snapshot", "shared"):
        pins = _object(inputs.get(group), f"inputs.json {group}")
        for name, sha in pins.items():
            path = _file(work, name)
            if not path.is_file() or digest(path) != sha:
                report("pin", name, "Pinned input missing or changed in work")
            # The local printer uses Node. Hosted rendering uses publish/printing.py.
            if name != "web/tools/research_pdf.cjs":
                expected.add(name)
    if not inputs.get("batch_id") or (
        _read_object(work, "web/.cache/batch.json").get("batch_id")
        != inputs["batch_id"]
    ):
        report("batch", "web/.cache/batch.json", "Unexpected snapshot batch")
    sources = set(_sources(source))
    for name in sorted(STARTUP - sources):
        report("startup", name, "Missing early script input")
    for name in sorted(sources):
        path, staged = _file(source, name), _file(work, name)
        if not staged.is_file() or digest(staged) != digest(path):
            report("staging", name, "Missing or different source in work")
        if (
            name.endswith(".py")
            or name.endswith(".json")
            and (
                name.startswith("web/src/")
                or name in {"web/brief_readings.json", "web/insights_wdi.json"}
            )
        ):
            expected.add(name)
    for path in _file(work, SITE).rglob("*"):
        if path.is_file():
            expected.add(path.relative_to(work).as_posix())
    for name in sorted(expected - files.keys()):
        report("missing", name, "Runtime input missing from bundle")
    for name, sha in files.items():
        path = _file(work, name)
        if name not in expected:
            report("unexpected", name, "Unexpected file in runtime bundle")
        elif not path.is_file() or digest(path) != sha:
            report("bundle", name, "Bundle differs from work")


def _dependencies(source, work, files, report):
    package = _read_object(source, "web/package.json")
    packages = _read_object(source, "web/package-lock.json").get("packages")
    lock = _object(packages, "package-lock.json packages")
    workspace = _object(lock.get(""), "package-lock.json workspace")
    for key in ("dependencies", "devDependencies"):
        deps = _object(package.get(key, {}), f"package.json {key}")
        if deps != workspace.get(key, {}):
            report("lock", "web/package-lock.json", f"{key} differ from package.json")
        for name, version in deps.items():
            entry = lock.get("node_modules/" + name)
            if not isinstance(entry, dict) or (
                entry.get("version") != version
                or not entry.get("integrity")
                or key == "dependencies"
                and entry.get("dev")
            ):
                report("lock", "web/package-lock.json", f"Check pinned package {name}")
    if CSV in package.get("dependencies", {}):
        notice = _file(work, f"web/node_modules/{CSV}/LICENSE")
        if CSV_NOTICE not in files:
            report("license", CSV_NOTICE, "Missing CSV license")
        elif not notice.is_file():
            report(
                "license",
                CSV_NOTICE,
                "Installed license unavailable for comparison",
                "review",
            )
        elif digest(notice) != files[CSV_NOTICE]:
            report("license", CSV_NOTICE, "CSV license differs from installed package")


def _assets(bundle, files, report):
    assets = {}
    for name, sha in files.items():
        if DEV_DIRS.intersection(Path(name).parts) or re.search(
            r"\.(test|spec)\.[cm]?[tj]sx?$", name
        ):
            report("development", name, "Development material in production")
        if not name.startswith(SITE):
            continue
        raw = (bundle / name).read_bytes()
        assets[name.removeprefix(SITE)] = {
            "sha256": sha,
            "bytes": len(raw),
            "gzip": len(gzip.compress(raw, compresslevel=9, mtime=0)),
        }
    if "index.html" not in assets:
        raise ValueError("Missing static site entry")
    html = (bundle / SITE / "index.html").read_text()
    startup = re.search(
        r'<script\b[^>]*\bsrc=["\']/([^"\']*startup[^"\']*\.js)["\']', html
    )
    if not startup or startup[1] not in assets:
        report("startup", SITE + "index.html", "Startup asset absent or not referenced")
    return assets


def inspect_build(source: Path, build: Path) -> dict:
    """Return an audit for a staged candidate. Asset paths are relative to site/."""
    work, bundle = _file(build, "work"), _file(build, "bundle")
    if not work.is_dir() or not bundle.is_dir():
        raise ValueError("Expected a build directory with work and bundle")
    manifest = _read_object(build, "files.json")
    files = fingerprint(bundle)
    release = release_id(files)
    issues = []

    def report(kind, path, detail, severity="error"):
        issues.append(
            {"severity": severity, "kind": kind, "path": path, "detail": detail}
        )

    if files != manifest:
        report(
            "manifest", "files.json", "Recorded file list or digests differ from bundle"
        )
    if MARKER not in files or (bundle / MARKER).read_text() != release:
        report("release", MARKER, "Bundle release ID mismatch")
    _runtime_inputs(source, work, files, report)
    _dependencies(source, work, files, report)
    assets = _assets(bundle, files, report)
    return {
        "release": release,
        "static_gzip_bytes": sum(item["gzip"] for item in assets.values()),
        "files": assets,
        "issues": issues,
    }
