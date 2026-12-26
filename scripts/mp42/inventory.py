"""Physical roots map to stable logical ids. Keep old trees out of the product totals."""

import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import knip

HERE = Path(__file__).resolve().parent
SKIP = {
    "logs",
    "data",
    "dist",
    "node_modules",
    "build",
    "coverage",
    "__pycache__",
    "venv",
    "output",
    "evidence",
}
CODE = {
    ".py",
    ".pyi",
    ".ts",
    ".js",
    ".tsx",
    ".jsx",
    ".mjs",
    ".cjs",
    ".mts",
    ".cts",
    ".css",
    ".swift",
    ".command",
    ".html",
    ".sh",
    ".sql",
    ".ps1",
    ".zsh",
}
ASSETS = {".json", ".webp", ".png", ".jpg", ".jpeg", ".svg", ".woff", ".woff2", ".txt"}
FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
BRANCH = (
    ast.If,
    ast.IfExp,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.ExceptHandler,
    ast.match_case,
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inputs_digest(rows):
    return sha(
        json.dumps({k: v["sha"] for k, v in rows.items()}, sort_keys=True).encode()
    )


def fail(exc):
    raise exc


def paths(base, product, exclude=None):
    for parent, dirs, names in base.walk(on_error=fail):
        dirs[:] = sorted(
            d
            for d in dirs
            if d not in SKIP
            and not d.startswith(".")
            and not d.endswith(".egg-info")
            and parent / d != exclude
        )
        for folder in dirs:
            if (parent / folder).is_symlink():
                raise ValueError(f"Linked directory: {parent / folder}")
        for name in sorted(names):
            path = parent / name
            if name.startswith(
                (".", "setup_claude_", "setup_opencode_", "Configure-OpenCode-")
            ) or name in {
                "secrets.toml",
                "credentials.json",
            }:
                continue
            if not (
                path.suffix in CODE
                or name
                in {
                    "Dockerfile",
                    "pyproject.toml",
                    "requirements.txt",
                    "package.json",
                    "package-lock.json",
                    "tsconfig.json",
                }
                or "hooks" in path.parts
                or (
                    product
                    and path.relative_to(base).as_posix()
                    in {
                        "inputs.json",
                        "release.json",
                        "web/brief_readings.json",
                        "web/insights_wdi.json",
                    }
                )
                or (product and path.suffix == ".svg" and parent == base / "web/public")
                or (
                    product
                    and path.suffix in ASSETS
                    and path.is_relative_to(base / "web/src")
                )
            ):
                continue
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"Expected regular source: {path}")
            yield (
                ("src/" if product else "root/") + path.relative_to(base).as_posix(),
                path,
            )


def python_function(fn):
    count = chain = 0
    stack = list(ast.iter_child_nodes(fn))
    while stack:
        node = stack.pop()
        if isinstance(node, (*FUNCTION, ast.Lambda, ast.ClassDef)):
            continue
        stack.extend(ast.iter_child_nodes(node))
        count += isinstance(node, BRANCH)
        depth = 0
        while isinstance(node, (ast.If, ast.IfExp)):
            depth += 1
            if isinstance(node, ast.IfExp):
                node = node.orelse
            elif len(node.orelse) == 1:
                node = node.orelse[0]
            else:
                break
        chain = max(chain, depth)
    row = {"name": fn.name, "line": fn.lineno, "branches": count, "chain": chain}
    if len(fn.body) >= 3 and fn.end_lineno - fn.lineno >= 5:
        row["body"] = sha(ast.dump(ast.Module(fn.body, [])).encode())
    return row


def scope(name):
    if name.startswith(("root/web/", "root/MacroPulse4/")):
        return "historical"
    if "/tests/" in name:
        return "tests"
    if name.startswith("src/web/"):
        return "web"
    if name.startswith(("root/src/macropulse/", "src/src/macropulse/")):
        return "engine"
    return "other"


def collect(files, cached):
    rows = {}
    for name, path in files.items():
        raw = path.read_bytes()
        digest = sha(raw)
        if cached.get(name, {}).get("sha") == digest:
            rows[name] = cached[name]
            continue
        row = {
            "sha": digest,
            "size": len(raw),
            "lines": len(raw.splitlines()),
            "scope": scope(name),
        }
        if path.suffix in {".py", ".pyi"}:
            tree = ast.parse(raw, filename=name)
            row["functions"] = [
                python_function(n) for n in ast.walk(tree) if isinstance(n, FUNCTION)
            ]
        rows[name] = row
    return rows


def scan_inputs(root, src):
    web = src / "web"
    for name in (
        "web/src/main.tsx",
        "web/vite.workspace.mjs",
        "web/supplement.py",
        "inputs.json",
    ):
        if not (src / name).is_file():
            raise ValueError("Missing required product input: " + name)
    for base in (root, src):
        if not (base / "src/macropulse").is_dir() or base == base.parent:
            raise ValueError(f"Invalid source root: {base}")
    if root == src or root.is_relative_to(src):
        raise ValueError("Project and product roots must be distinct")
    compiler = root / "web/node_modules/typescript"
    version = json.loads((compiler / "package.json").read_bytes())["version"]
    lock = json.loads((web / "package-lock.json").read_bytes())["packages"]
    if lock["node_modules/typescript"]["version"] != version:
        raise ValueError("TypeScript version must match the product lock")
    rules = {
        name: sha((HERE / name).read_bytes())
        for name in (
            "scan.cjs",
            "inventory.py",
            "knip.py",
            "knip.json",
            "package-lock.json",
        )
    }
    rules.update(
        python=sys.version.split()[0],
        typescript=version,
        node=subprocess.check_output(["node", "--version"], text=True).strip(),
    )
    return compiler, rules


def frontend(compiler, files, rows, unchanged, dependencies):
    payload = {
        "typescript": str(compiler),
        "files": {k: str(v) for k, v in files.items()},
        "cache": {k: rows[k] for k in unchanged if "imports" in rows[k]},
    }
    data = json.loads(
        subprocess.run(
            ["node", str(HERE / "scan.cjs")],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    for name, entry in data["files"].items():
        if name.endswith(".py"):
            entry.pop("functions", None)
        rows[name].update(entry)
    issues = data["issues"]
    for name, row in rows.items():
        if name.startswith("src/web/src/"):
            for pkg in sorted(set(row.get("packages", [])) - dependencies.keys()):
                issues.append(
                    {
                        "path": name,
                        "severity": "error",
                        "kind": "non-runtime-package",
                        "detail": pkg,
                    }
                )
    return issues


def analyze(root, src, previous):
    compiler, rules = scan_inputs(root, src)
    web = src / "web"
    files = dict(paths(root, False, src))
    files.update(paths(src, True))
    cache = previous.get("files", {}) if previous.get("rules") == rules else {}
    rows = collect(files, cache)
    unchanged = {k for k in rows if rows[k] is cache.get(k)}
    dependencies = json.loads((web / "package.json").read_bytes())["dependencies"]
    issues = frontend(compiler, files, rows, unchanged, dependencies)
    changes = (rows.keys() | cache.keys()) - unchanged
    if any(k.startswith("src/web/") for k in changes):
        records = knip.scan(web)
    else:
        records = previous["knip"]
    return {
        "files": rows,
        "rules": rules,
        "reporting_rules": {
            name: sha((HERE / name).read_bytes())
            for name in ("check.py", "artifacts.py")
        },
        "knip": records,
        "issues": issues + records,
        "reused": len(unchanged),
        "inputs": inputs_digest(rows),
    }
