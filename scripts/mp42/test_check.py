import ast
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import check
import inventory


class IncrementalCheck(unittest.TestCase):
    def test_reject_missing_or_stale_baseline(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "base"
            files = {
                "src/web/src/main.tsx": {
                    "sha": "x",
                    "lines": 1,
                    "size": 1,
                    "scope": "web",
                }
            }
            inconsistent = json.dumps(
                {"schema": check.SCHEMA, "files": files, "inputs": "old"}
            )
            argv = [
                "check.py",
                "--root",
                ".",
                "--source",
                tmp,
                "--baseline",
                str(path),
                "--report",
                tmp + "/out",
            ]
            for payload in [b"[]", b"\x1f\x8b", inconsistent.encode()]:
                path.write_bytes(payload)
                with patch.object(sys, "argv", argv), redirect_stderr(io.StringIO()):
                    self.assertEqual(check.main(), 2)
                self.assertFalse((Path(tmp) / "out").exists())

    def test_prior_scope_and_nested_functions(self):
        node = ast.parse("""
async def parent(xs):
    def child():
        if xs:
            return 5
    async for item in xs:
        try:
            if item: pass
            elif child(): pass
            elif xs: pass
        except Exception: pass
""").body[0]
        self.assertEqual(
            inventory.python_function(node),
            {"branches": 5, "chain": 3, "name": "parent", "line": 2},
        )
        self.assertEqual(inventory.scope("root/web/a.py"), "historical")
        self.assertEqual(inventory.scope("src/web/tests/unit.py"), "tests")
        self.assertEqual(inventory.scope("root/src/macropulse/a.py"), "engine")

    def test_moved_and_growth(self):
        path = "src/web/src/old.ts"
        row = {"lines": 301, "size": 1200, "sha": "a"}
        (moved,) = check.changes({path: row}, {"src/web/src/new.ts": row})
        self.assertEqual(moved["moved_from"], path)
        self.assertEqual((moved["lines"], moved["bytes"]), (0, 0))
        moved = check.changes(
            {"src/web/a.py": row, "src/web/b.py": row},
            {"src/web/sub/a.py": row, "root/src/macropulse/b.py": row},
        )
        self.assertEqual(len({m["moved_from"] for m in moved}), 2)
        self.assertIn("nested-python", moved[1]["review"])
        self.assertIn("scope-change", moved[0]["review"])
        small = {"lines": 100, "size": 1200}
        self.assertEqual(
            check.growth(path, small, {"lines": 180, "size": 1201}), ["growth"]
        )
        self.assertEqual(check.growth(path, {}, {"lines": 300, "size": 16384}), [])
        self.assertEqual(check.growth(path, {}, row), ["size"])

    def test_cache_and_failures(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            product = root / "independent"
            web = product / "web"
            for folder in (
                root / "src/macropulse",
                product / "src/macropulse",
                web / "src",
            ):
                folder.mkdir(parents=True)
            args = SimpleNamespace(
                root=root, source=product, build=None, previous=None, baseline=None
            )
            with self.assertRaisesRegex(ValueError, "Missing required"):
                check.run(args)
            for path in ("inputs.json", "web/vite.workspace.mjs", "web/supplement.py"):
                (product / path).write_text("{}")
            ts = Path.cwd() / "web/node_modules/typescript"
            version = json.loads((ts / "package.json").read_bytes())["version"]
            (root / "web/node_modules").mkdir(parents=True)
            (root / "web/node_modules/typescript").symlink_to(
                ts, target_is_directory=True
            )
            (web / "package-lock.json").write_text(
                json.dumps(
                    {"packages": {"node_modules/typescript": {"version": version}}}
                )
            )
            (web / "package.json").write_text(
                '{"name":"demo","private":true,"dependencies":{},"devDependencies":{"tool":"1.2.0"}}'
            )
            (web / "src/main.tsx").write_text("import 'tool'")
            base = check.run(args)
            self.assertIn("non-runtime-package", {i["kind"] for i in base["issues"]})
            self.assertEqual(base["totals"]["web"]["files"], 5)
            self.assertIn("src/inputs.json", base["files"])
            args.baseline = root / "base.json.gz"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(check.output(base, args.baseline), 1)
                with self.assertRaises(FileExistsError):
                    check.output(base, args.baseline)
            (root / "src/macropulse/untracked.py").write_text("def f(): pass")
            (product / "release.json").write_text("{}")
            with patch.object(inventory.knip, "scan", side_effect=AssertionError):
                report = check.run(args)
            self.assertEqual(report["reused"], len(base["files"]))
            self.assertEqual(len(report["cumulative"]["changes"]), 2)
            self.assertFalse(report["cumulative"]["added_issues"])
            (web / "src/main.tsx").write_text("function go(){}")
            args.previous = root / "prev.json"
            with redirect_stdout(io.StringIO()):
                check.output(report, args.previous)
                latest = check.run(args)
            self.assertEqual(len(latest["recent"]["changes"]), 1)
            self.assertEqual(len(latest["cumulative"]["changes"]), 3)
            self.assertFalse(latest["issues"])
