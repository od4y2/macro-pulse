"""Reconstruct the original flat, pre-integration source for rollback only."""

import json
import re
import subprocess
from pathlib import Path

from publish.sources import MP, OUT, ROOT, copy, digest

HERE = Path(__file__).resolve().parent


def edition(name):
    return json.loads((ROOT / "evidence/MP4" / name / "source.json").read_text())


def historical_file(candidate, name, expected):
    # The 5427 preview has moved on to the CSV edition. The original flat
    # handoff can supply a previous file only when its recorded hash matches.
    for root in (MP / candidate / "work", OUT / "source"):
        path = root / name
        if path.is_file() and path.resolve() == path and digest(path) == expected:
            return path
    raise ValueError(f"Missing verified {candidate} file: {name}")


def verified_inputs():
    # followup is common to the exploration and briefing candidates. Only
    # layer the explicitly reviewed delta: unrelated parallel edits stay out.
    base, charts, briefs = map(edition, ("followup", "explore", "brief-analysis"))
    if any(
        len({d[k] for d in (base, charts, briefs)}) != 1
        for k in ("base", "manifest", "batch_id", "package-lock")
    ):
        raise ValueError("Candidates do not share the same baseline")
    latest = json.loads((ROOT / "evidence/MP4/explore/country-tabs.json").read_text())
    for name, change in latest["changes"].items():
        previous = charts["changes"].get(name)
        before = previous["after"] if previous else digest(MP / "followup/work" / name)
        if before != change["before"]:
            raise ValueError("Country navigation baseline changed: " + name)
        charts["changes"][name] = change
    selected = {}
    for name, manifest in (("explore", charts), ("brief-analysis", briefs)):
        for file, entry in manifest["changes"].items():
            if file == "Start-MP4.command":
                continue
            if entry == base["changes"].get(file):
                continue
            src = historical_file(name, file, entry["after"])
            if file in selected and digest(selected[file]) != entry["after"]:
                raise ValueError(f"Overlapping or unreviewed change: {file}")
            selected[file] = src
    for file, entry in base["changes"].items():
        if file != "Start-MP4.command" and file not in selected:
            selected[file] = historical_file("followup", file, entry["after"])
    return selected


def materialize(work, source):
    # The first release combines the three independent, versioned handoffs.
    # Future releases can take a single integrated tree with --source.
    src = source or MP / "followup/work"
    inputs = {} if source else verified_inputs()

    def take(name):
        copy(inputs.get(name, src / name), work / name)

    for pattern in (
        "web/*.py",
        "web/src/*",
        "web/tests/*",
        "web/public/*.svg",
        "app/*.py",
        "app/brand/*.svg",
        "src/macropulse/**/*.py",
    ):
        for f in (src).glob(pattern):
            if f.is_file() and f.suffix in {
                ".py",
                ".tsx",
                ".ts",
                ".js",
                ".cjs",
                ".mjs",
                ".json",
                ".svg",
                ".css",
                ".webp",
                ".txt",
            }:
                take(str(f.relative_to(src)))
    for name in inputs:
        if not (work / name).exists():
            take(name)
    for name in (
        "scripts/verify_research.py",
        "scripts/research_report.py",
        ".streamlit/config.toml",
        "web/brief_readings.json",
        "web/insights_wdi.json",
        "web/.cache/batch.json",
        "web/vite.workspace.mjs",
        "web/package.json",
        "web/package-lock.json",
        "web/tsconfig.json",
        "web/index.html",
    ):
        take(name)
    for f in (src / "logs/daily").iterdir():
        if re.fullmatch(
            r"(?:\d{4}-\d\d-\d\d-\d{6}-[a-f0-9]{6}\.(?:html|json)|index\.html|last-check\.json)",
            f.name,
        ):
            take(str(f.relative_to(src)))
    for check in (
        "web/src/ChangeFinder.tsx",
        "web/src/CountryProfile.tsx",
        "web/tests/check_research_matrix.mjs",
        "web/brief_analysis.py",
        "web/tests/check_brief_edition.py",
    ):
        if not (work / check).is_file():
            raise ValueError("Incomplete MP4 tree: " + check)
    return work


def prepare(work, source):
    materialize(work, source)
    subprocess.run(
        ["patch", "-p1", "-F", "0", "-f", "-i", str(HERE / "hosted.patch")],
        cwd=work,
        check=True,
    )
    with (work / "web/src/terminal.css").open("a") as css:
        css.write("\n" + (HERE / "footer.css").read_text())
