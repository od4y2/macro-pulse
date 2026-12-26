"""Synthetic work/bundle pairs only. No npm, production build or browser."""

import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from artifacts import CSV, CSV_NOTICE, MARKER, SITE, inspect_build

from publish.prepare import RUNTIME, release_id


def write(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def fixture(root):
    source, build = root / "source", root / "build"
    work, bundle = build / "work", build / "bundle"
    deps = {"dependencies": {CSV: "1.2.3"}}
    lock = {"": deps, "node_modules/" + CSV: {"version": "1.2.3", "integrity": "test"}}
    batch = json.dumps({"batch_id": "a" * 64})
    pins = {
        "shared": {"web/tools/research_pdf.cjs": sha("printer")},
        "snapshot": {"web/.cache/batch.json": sha(batch)},
        "batch_id": "a" * 64,
    }
    write(source, "inputs.json", json.dumps(pins))
    inputs = {
        "web/package.json": json.dumps(deps),
        "web/package-lock.json": json.dumps({"packages": lock}),
        "web/tsconfig.json": "{}",
        "web/vite.workspace.mjs": "",
        "web/index.html": "source",
        "web/src/initialTheme.js": "theme",
        "web/src/initialOverview.js": "overview",
    }
    runtime = {
        "web/brief_readings.json": "{}",
        "web/insights_wdi.json": "{}",
        "web/server.py": "pass",
        "src/macropulse/analysis/model.py": "pass",
    }
    for name, text in (inputs | runtime).items():
        write(source, name, text)
        write(work, name, text)
    write(work, "web/tools/research_pdf.cjs", "printer")
    write(work, "web/node_modules/@vanillaes/csv/LICENSE", "CSV license")
    public = {
        "index.html": '<script src="/assets/startup-1.js"></script>',
        "assets/startup-1.js": "theme & overview",
        "a/chunk.js": "first",
        "b/chunk.js": "second",
        "assets/csv-license.txt": "CSV license",
    }
    output = {
        **runtime,
        **{SITE + name: text for name, text in public.items()},
        **{"publish/" + name: "" for name in RUNTIME},
        "Dockerfile": "",
        "requirements.txt": "",
        "web/.cache/batch.json": batch,
    }
    output[MARKER] = release_id({name: sha(text) for name, text in output.items()})
    for name, text in output.items():
        write(work, name, text)
        write(bundle, name, text)
    write(
        build,
        "files.json",
        json.dumps({name: sha(text) for name, text in output.items()}),
    )
    return source, build, public


class ArtifactAudit(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def test_same_basename_is_counted_per_full_path(self):
        source, build, public = fixture(self.root)
        report = inspect_build(source, build)
        self.assertEqual(report["issues"], [])
        self.assertEqual(set(report["files"]), set(public))
        self.assertEqual(report["files"]["b/chunk.js"]["sha256"], sha("second"))
        self.assertEqual(report["files"]["a/chunk.js"]["bytes"], 5)
        total = sum(
            len(gzip.compress(text.encode(), 9, mtime=0)) for text in public.values()
        )
        self.assertEqual(report["static_gzip_bytes"], total)

    def test_reports_each_boundary_despite_other_errors(self):
        source, build, _ = fixture(self.root)
        bundle = build / "bundle"
        write(source, "web/handlers/daily.py", "pass")
        write(source, "web/package.json", json.dumps({"dependencies": {CSV: "9.9.9"}}))
        write(bundle, "web/server.py", "changed")
        write(bundle, SITE + "node_modules/dev/index.js", "dev")
        (bundle / CSV_NOTICE).unlink()
        (bundle / SITE / "assets/startup-1.js").unlink()
        issues = inspect_build(source, build)["issues"]
        errors = {(i["kind"], i["path"]) for i in issues if i["severity"] == "error"}
        self.assertTrue(
            {
                ("staging", "web/handlers/daily.py"),
                ("missing", "web/handlers/daily.py"),
                ("lock", "web/package-lock.json"),
                ("manifest", "files.json"),
                ("release", MARKER),
                ("bundle", "web/server.py"),
                ("development", SITE + "node_modules/dev/index.js"),
                ("license", CSV_NOTICE),
                ("startup", SITE + "index.html"),
            }.issubset(errors),
            errors,
        )

    def test_no_build_is_not_a_zero_byte_pass(self):
        with self.assertRaises(ValueError):
            inspect_build(self.root, self.root / "absent")
