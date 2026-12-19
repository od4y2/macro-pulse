"""Check the analysis facade in fresh interpreters, independent of pytest imports."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "first", ["", "aggregation", "research", "vintage", "publication"]
)
def test_analysis_cold_imports(first: str) -> None:
    src = Path(__file__).resolve().parents[1] / "src"
    script = """
import importlib
import sys

first = sys.argv[1]
sys.path.insert(0, sys.argv[2])
prefix = "macropulse.analysis"
if first:
    importlib.import_module(f"{prefix}.{first}")
import macropulse.analysis as package

loaded = {m for m in sys.modules if m.startswith(prefix + ".")}
if not first:
    assert not loaded, loaded
elif first != "research":
    assert prefix + ".research" not in loaded, loaded
assert set(package.__all__) <= set(dir(package))
assert not hasattr(package, "missing_export")
assert loaded == {m for m in sys.modules if m.startswith(prefix + ".")}

from macropulse.analysis import *
assert len(package.__all__) == 22
for child in ("aggregation", "research", "vintage", "publication"):
    assert getattr(package, child) is importlib.import_module(f"{prefix}.{child}")
"""
    subprocess.run([sys.executable, "-c", script, first, str(src)], check=True)


def test_analysis_exports_match_type_stub() -> None:
    from importlib import import_module

    import macropulse.analysis as package

    initializer = Path(package.__file__)
    stub = ast.parse(initializer.with_suffix(".pyi").read_text())
    declared = {
        item.name: node.module
        for node in stub.body
        if isinstance(node, ast.ImportFrom)
        for item in node.names
    }
    assert set(declared) == set(package.__all__)
    for name, owner in declared.items():
        module = import_module(f"{package.__name__}.{owner}")
        assert getattr(package, name) is getattr(module, name)


def test_analysis_initializer_has_no_static_child_imports() -> None:
    import macropulse.analysis as package

    tree = ast.parse(Path(package.__file__).read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert not node.level
            assert not (node.module or "").startswith(package.__name__)
        elif isinstance(node, ast.Import):
            assert not any(
                item.name.startswith(package.__name__) for item in node.names
            )
