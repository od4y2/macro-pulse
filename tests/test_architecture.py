"""Static dependency rules for the application, run as part of ordinary pytest."""

import ast
import tomllib
from graphlib import CycleError, TopologicalSorter
from importlib.util import resolve_name
from itertools import pairwise
from pathlib import Path

import pytest

from macropulse import __version__

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "macropulse"


def imports(tree, package):
    """Include nested, relative, aliased and from-package imports."""
    pending = [tree]
    while pending:
        node = pending.pop()
        if isinstance(node, ast.If) and (
            isinstance(node.test, ast.Name)
            and node.test.id == "TYPE_CHECKING"
            or isinstance(node.test, ast.Attribute)
            and node.test.attr == "TYPE_CHECKING"
            and isinstance(node.test.value, ast.Name)
            and node.test.value.id == "typing"
        ):
            pending.extend(node.orelse)
            continue
        pending.extend(ast.iter_child_nodes(node))
        if (
            isinstance(node, ast.Call)
            and ast.unparse(node.func)
            in {"__import__", "import_module", "importlib.import_module"}
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            yield node.lineno, resolve_name(node.args[0].value, package)
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            name = resolve_name("." * node.level + (node.module or ""), package)
            for alias in node.names:
                yield node.lineno, f"{name}.{alias.name}"


def belongs_to(name, *modules):
    return any(name == module or name.startswith(module + ".") for module in modules)


def check_module_graph(files):
    """Resolve imports down to modules, including initializers of outside packages."""
    modules = {
        str(path.with_suffix("")).replace("/", ".").removesuffix(".__init__"): path
        for path in files
    }
    edges = {}
    graph = TopologicalSorter()
    for module, path in modules.items():
        package = module if path.stem == "__init__" else module.rpartition(".")[0]
        for line, name in imports(ast.parse(files[path]), package):
            while name and name not in modules:
                name = name.rpartition(".")[0]
            target = name
            while target:
                if target != module and (
                    target == name or not module.startswith(target + ".")
                ):
                    graph.add(module, target)
                    edges[module, target] = f"{path}:{line}"
                target = target.rpartition(".")[0]
    try:
        graph.prepare()
    except CycleError as exc:
        cycle = exc.args[1]
        trace = " -> ".join(edges[x, y] for x, y in pairwise(cycle))
        raise AssertionError(f"Runtime import cycle {trace}") from exc


def test_module_graph_distinguishes_type_only_and_runtime_imports():
    a = Path("pkg/a.py")
    b = Path("pkg/b.py")
    files = {a: "from . import b", b: "if TYPE_CHECKING:\n    from .a import Value"}
    check_module_graph(files)
    with pytest.raises(AssertionError, match=r"pkg/b.py:2"):
        check_module_graph({**files, b: "def f():\n    from .a import Value"})
    with pytest.raises(AssertionError, match=r"pkg/b.py:1"):
        check_module_graph({**files, b: 'importlib.import_module("pkg.a")'})
    with pytest.raises(AssertionError, match="__init__"):
        check_module_graph(
            {
                a: "import other.b",
                Path("other/b.py"): "",
                Path("other/__init__.py"): "from pkg import a",
            }
        )


def test_layer_dependencies():
    graph = TopologicalSorter()
    errors = []
    for path in sorted(SRC.rglob("*.py")):
        module = ".".join(path.relative_to(SRC).with_suffix("").parts)
        package = f"macropulse.{module}".rpartition(".")[0]
        layer = module.split(".")[0]
        for line, name in imports(ast.parse(path.read_text()), package):
            root, _, rest = name.partition(".")
            dependency = rest.split(".")[0]
            if root == "app":
                errors.append((module, line, name))
            if root == "macropulse" and dependency != layer:
                graph.add(layer, dependency)
                if dependency == "dashboard":
                    errors.append((module, line, name))
            # I/O belongs to adapters. A page can fetch served observations,
            # but must not construct a DB engine or invoke a provider.
            if layer in {"dashboard", "features", "views"}:
                if root in {"sqlalchemy", "psycopg", "fastapi", "requests"} or (
                    root == "macropulse"
                    and dependency in {"db", "api", "connectors", "pipeline"}
                ):
                    errors.append((module, line, name))
                if root == "httpx" and module != "views.client":
                    errors.append((module, line, name))
                if belongs_to(name, "macropulse.ops") and not (
                    module == "dashboard.provenance"
                    and name == "macropulse.ops.db_sentinel.configured_sentinel"
                ):
                    errors.append((module, line, name))
                if layer == "features" and belongs_to(
                    name,
                    "macropulse.views.fetch",
                    "macropulse.views.client",
                    "macropulse.views.charts",
                ):
                    errors.append((module, line, name))
            if (
                root == "streamlit"
                and layer not in {"dashboard", "cloud_runtime"}
                and module != "views.fetch"
            ):
                errors.append((module, line, name))
            if root == "plotly" and module != "views.charts":
                errors.append((module, line, name))
    assert not errors, f"Unexpected dependencies (module, line, import): {errors}"
    graph.prepare()  # CycleError includes the offending package path.
    check_module_graph(
        {p.relative_to(SRC.parent): p.read_text() for p in SRC.rglob("*.py")}
    )


def test_dashboard_entry_point_delegates_page_rendering():
    shell = ast.parse((ROOT / "app/dashboard.py").read_text())
    forbidden = (
        "macropulse.db",
        "macropulse.connectors",
        "macropulse.api",
        "macropulse.ops",
        "sqlalchemy",
        "psycopg",
    )
    for line, name in imports(shell, "app"):
        assert not belongs_to(name, *forbidden), (line, name)
    for node in ast.walk(shell):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in {
                "tabs",
                "plotly_chart",
                "dataframe",
                "generate_briefing",
            }, node.lineno


def test_package_version_matches_cloud_wheel_key():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["version"] == __version__
    assert (
        f"# macropulse {__version__}"
        in (ROOT / "requirements.txt").read_text().splitlines()
    )
