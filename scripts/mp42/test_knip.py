import tempfile
import unittest
from pathlib import Path

import knip


class KnipIntegration(unittest.TestCase):
    def test_dynamic_import_and_test_consumer(self):
        with tempfile.TemporaryDirectory() as folder:
            web = Path(folder)
            (web / "src").mkdir()
            (web / "tests").mkdir()
            (web / "package.json").write_text(
                '{"name":"isolated","private":true,"dependencies":{"unused-package":"1.0.0"}}'
            )
            (web / "src/main.tsx").write_text("import('./lazy.ts').then(m => m.show())")
            (web / "src/lazy.ts").write_text(
                "export function show(){}\nexport const unused=1, tested=2"
            )
            (web / "tests/unit.mjs").write_text(
                "import {tested} from '../src/lazy.ts'; console.log(tested)"
            )
            found = {(r["kind"], r["detail"]) for r in knip.scan(web)}
            self.assertEqual(
                found,
                {("knip-exports", "unused"), ("knip-dependencies", "unused-package")},
            )
