"""Compare a MacroPulse source root and optional existing build to a frozen inventory."""

import argparse
import gzip
import json
import subprocess
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path

from inventory import CODE, analyze, inputs_digest, scope

SCHEMA = "mp42-quality-v1"
BUDGET = 517694


def read_report(path):
    raw = path.read_bytes()
    report = json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw)
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        raise ValueError(f"Invalid baseline: {path}")
    files = report.get("files")
    if (
        not isinstance(files, dict)
        or "src/web/src/main.tsx" not in files
        or not all(
            isinstance(row, dict) and {"lines", "size", "sha", "scope"} <= row.keys()
            for row in files.values()
        )
        or inputs_digest(files) != report.get("inputs")
    ):
        raise ValueError(f"Invalid baseline: {path}")
    return report


def summarize(rows):
    totals = defaultdict(Counter)
    hotspots, issues, python_bodies = [], [], {}
    for path, meta in rows.items():
        scope = meta["scope"]
        group = totals[scope]
        group["files"] += 1
        for f in meta.get("functions", []):
            group["functions"] += 1
            group["longest_chain"] = max(group["longest_chain"], f["chain"])
            if f["branches"] >= 25:
                group["high_branch"] += 1
                hotspots.append(dict(path=path, **f))
            if scope != "web":
                continue
            if f["chain"] > 5:
                issues.append(
                    {
                        "severity": "error",
                        "path": path,
                        "line": f["line"],
                        "kind": "long-chain",
                        "detail": f"{f['name']} ({f['chain']})",
                    }
                )
            if path.endswith(".py") and (body := f.get("body")):
                first = python_bodies.setdefault(body, (path, f["line"]))
                if first != (path, f["line"]):
                    issues.append(
                        {
                            "severity": "review",
                            "path": path,
                            "line": f["line"],
                            "kind": "duplicate-body",
                            "detail": f"{first[0]}:{first[1]}",
                        }
                    )
    return dict(totals), sorted(hotspots, key=lambda x: -x["branches"]), issues


def growth(path, before, after):
    if "/tests/" in path or not path.startswith(
        ("src/web/", "src/src/macropulse/", "root/src/macropulse/")
    ):
        return []
    suffix = Path(path).suffix
    ui = path.startswith("src/web/src/") and suffix in CODE and suffix != ".html"
    if not ui and suffix != ".py":
        return []
    reasons = []
    if after["lines"] > 300 or after["size"] > 16384:
        reasons.append("size")
    if before and (
        after["lines"] - before["lines"] >= 80 or after["size"] - before["size"] >= 4096
    ):
        reasons.append("growth")
    if path.startswith("src/web/") and suffix == ".py" and path.count("/") > 2:
        reasons.append("nested-python")
    return reasons


def changes(before, after):
    delta = []
    removed = defaultdict(list)
    for name in sorted(before.keys() - after.keys(), reverse=True):
        removed[before[name]["sha"]].append(name)
    for path in sorted(before.keys() | after.keys()):
        old, new = before.get(path, {}), after.get(path, {})
        if old.get("sha") == new.get("sha"):
            continue
        item = {
            "path": path,
            "lines": new.get("lines", 0) - old.get("lines", 0),
            "bytes": new.get("size", 0) - old.get("size", 0),
        }
        if not old and removed.get(new["sha"]):
            origin = removed[new["sha"]].pop()
            review = growth(path, new, new)
            if scope(path) != scope(origin):
                review.append("scope-change")
            item.update(moved_from=origin, lines=0, bytes=0, review=review)
        else:
            item["status"] = "removed" if not new else "changed" if old else "new"
            item["review"] = growth(path, old, new) if new else []
        delta.append(item)
    moved = {e.get("moved_from") for e in delta}
    return [e for e in delta if e["path"] not in moved]


def comparison(report, before):
    def key(issue):
        return issue["path"], issue["kind"], issue["detail"]

    known = {key(issue) for issue in before["issues"]}
    prior = {(f["path"], f["name"]): f["branches"] for f in before["hotspots"]}
    delta = {
        "changes": changes(before["files"], report["files"]),
        "added_issues": [i for i in report["issues"] if key(i) not in known],
        "rising": [
            f
            for f in report["hotspots"]
            if f["branches"] > prior.get((f["path"], f["name"]), 0)
        ],
    }
    a, b = before.get("build"), report.get("build")
    if a and b:
        delta["gzip_delta"] = b["static_gzip_bytes"] - a["static_gzip_bytes"]
        delta["asset_changes"] = {
            path: b["files"].get(path, {}).get("gzip", 0)
            - a["files"].get(path, {}).get("gzip", 0)
            for path in sorted(a["files"].keys() | b["files"].keys())
            if a["files"].get(path) != b["files"].get(path)
        }
    return delta


def run(args):
    baseline = read_report(args.baseline) if args.baseline else None
    previous = read_report(args.previous) if args.previous else baseline
    root, src = args.root.resolve(), args.source.resolve()
    report = analyze(root, src, previous or {})
    totals, hotspots, issues = summarize(report["files"])
    report.update(schema=SCHEMA, totals=totals, hotspots=hotspots, build=None)
    report["issues"].extend(issues)
    if args.build:
        sys.path.insert(0, str(root))
        from artifacts import inspect_build

        report["build"] = inspect_build(src, args.build.resolve())
        report["issues"].extend(report["build"].pop("issues"))
    if baseline:
        report["cumulative"] = comparison(report, baseline)
        if args.previous:
            report["recent"] = comparison(report, previous)
    return report


def output(report, path):
    raw = json.dumps(
        report, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    with path.open("xb") as handle:
        handle.write(
            gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw + b"\n"
        )
    web = report["totals"]["web"]
    print(
        f"{len(report['files'])} files ({report['reused']} unchanged). Web: {web['functions']} functions, "
        f"{web.get('high_branch', 0)} with >=25 branches, longest chain {web['longest_chain']}."
    )
    if build := report["build"]:
        size = build["static_gzip_bytes"]
        print(
            f"{build['release']} static gzip {size} B ({size - BUDGET:+} B vs budget)"
        )
    else:
        print("Build not inspected")
    for label in ("cumulative", "recent"):
        if change := report.get(label):
            print(
                label,
                len(change["changes"]),
                "files,",
                len(change["added_issues"]),
                "new issues",
            )
            for item in change["changes"]:
                print(
                    item.get("status", "moved"),
                    item["path"],
                    f"{item['lines']:+} lines",
                    f"{item['bytes']:+} B",
                    *item.get("review", []),
                )
    errors = [i for i in report["issues"] if i["severity"] == "error"]
    for i in errors:
        print(i["kind"], i["path"], i["detail"], file=sys.stderr)
    print(
        len(errors),
        "errors,",
        len(report["issues"]) - len(errors),
        "review signals.",
        path,
    )
    return int(bool(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--baseline", type=Path)
    group.add_argument(
        "--capture",
        action="store_true",
        help="Record a protected source for first comparison",
    )
    parser.add_argument(
        "--previous",
        type=Path,
        help="Additionally compare to the last incremental scan",
    )
    parser.add_argument(
        "--build", type=Path, help="Inspect an existing candidate without rebuilding"
    )
    parser.add_argument(
        "--report", required=True, type=Path, help="New .json or .json.gz file"
    )
    args = parser.parse_args()
    if args.previous and not args.baseline:
        parser.error("--previous requires --baseline")
    try:
        if args.report.exists():
            raise ValueError("Refusing to overwrite an existing report")
        return output(run(args), args.report)
    except (
        EOFError,
        zlib.error,
        ValueError,
        OSError,
        KeyError,
        TypeError,
        SyntaxError,
        subprocess.CalledProcessError,
    ) as exc:
        print(getattr(exc, "stderr", None) or str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
