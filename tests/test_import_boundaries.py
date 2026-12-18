"""Central AST import-boundary checks for view modules (R08, T2).

Consolidates the identical source-substring restrictions previously
duplicated across test_pairing_views.py, test_regression_views.py and
test_revision_views.py (seven functions; the equivalence matrix in
evidence/R08/timings.md maps every displaced assertion to its successor
here). ``ast.walk`` over Import/ImportFrom is strictly stronger than the
old ``"import streamlit" not in inspect.getsource(mod)`` substring checks:

- catches aliases (``import streamlit as st``),
- catches from-imports (``from plotly.graph_objects import Figure``) that
  the substring test missed,
- catches imports nested inside functions/classes,
- never false-positives on comments/docstrings mentioning the phrase.

Per-component accessibility, fallback-order and integration checks remain
in their own view test files; only the shared import restriction lives here.
"""

from __future__ import annotations

import ast
import importlib
import inspect

import pytest


def _roots_from_source(source: str, package: str) -> set[str]:
    """Top-level package names imported anywhere in ``source``.

    Handles Import aliases, ImportFrom (absolute and relative, resolved
    against ``package``) and nested imports via ast.walk. Comments and
    string literals are invisible to the AST.
    """
    roots: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".") if package else []
                base = parts[: len(parts) - (node.level - 1)]
                full = ".".join([*base, node.module]) if node.module else ".".join(base)
            else:
                full = node.module or ""
            if full:
                roots.add(full.split(".")[0])
    return roots


def _imported_roots(module) -> set[str]:
    """Imported roots of a live module (source parsed, not substring)."""
    return _roots_from_source(inspect.getsource(module), module.__package__ or "")


_COMPONENT_ROOTS = frozenset({"streamlit", "plotly"})

# Exact per-module boundaries preserved from the displaced substring tests:
# charts renders via plotly (streamlit forbidden); summary/labels/regression
# are pure computation/text engines (both component roots forbidden).
_BOUNDARIES = [
    ("macropulse.views.charts", frozenset({"streamlit"})),
    ("macropulse.views.summary", _COMPONENT_ROOTS),
    ("macropulse.views.labels", _COMPONENT_ROOTS),
    ("macropulse.views.regression", _COMPONENT_ROOTS),
]


@pytest.mark.parametrize(
    ("module_name", "forbidden"),
    _BOUNDARIES,
    ids=["charts", "summary", "labels", "regression"],
)
def test_view_module_import_boundaries(
    module_name: str, forbidden: frozenset[str]
) -> None:
    module = importlib.import_module(module_name)
    violations = _imported_roots(module) & forbidden
    assert not violations, (
        f"{module_name} imports forbidden component roots {sorted(violations)}"
    )


def test_ast_checker_catches_aliases_nested_and_from_imports() -> None:
    # Synthetic evasion cases the old substring checks missed (R08 T2).
    src = (
        "import streamlit as st\n"
        "def f():\n"
        "    from plotly.graph_objects import Figure\n"
        "    import streamlit\n"
        "class C:\n"
        "    from plotly import express\n"
    )
    assert {"streamlit", "plotly"} <= _roots_from_source(src, "synthetic")


def test_ast_checker_ignores_comments_and_strings() -> None:
    src = (
        '"""Mentions import streamlit and import plotly in prose."""\n'
        "# import streamlit\n"
        'NOTE = "import plotly"\n'
    )
    assert not ({"streamlit", "plotly"} & _roots_from_source(src, "synthetic"))


def test_ast_checker_resolves_relative_imports() -> None:
    src = "from . import labels\nfrom ..core import normalize\n"
    assert _roots_from_source(src, "macropulse.views") == {"macropulse"}


def test_charts_plotly_positive_control() -> None:
    # The walker is not vacuous: charts legitimately renders via plotly.
    assert "plotly" in _imported_roots(
        importlib.import_module("macropulse.views.charts")
    )


def test_research_does_not_import_its_reexporting_package() -> None:
    """Keep the package facade downstream of research, preserving public identities."""
    import macropulse.analysis as facade
    from macropulse.analysis import research

    assert facade.compute_pair_research is research.compute_pair_research
    assert facade.ResearchRequest is research.ResearchRequest
    package = facade.__name__
    for node in ast.walk(ast.parse(inspect.getsource(research))):
        if isinstance(node, ast.Import):
            assert package not in {name.name for name in node.names}
        elif isinstance(node, ast.ImportFrom):
            target = importlib.util.resolve_name(
                "." * node.level + (node.module or ""), package
            )
            assert target != package
            assert not (
                target == "macropulse"
                and any(name.name == "analysis" for name in node.names)
            )
