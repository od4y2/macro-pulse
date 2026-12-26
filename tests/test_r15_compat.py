"""Consumer-side contracts, independent of the package export map and stub."""

import subprocess
import sys
from pathlib import Path


def test_analysis_consumer_contract():
    code = """
import importlib
import sys
import pickle
import macropulse.analysis as a
owners = {
    'research': 'ALGORITHM_VERSION ANNUAL_POLICY_COMPLETE AggregationFact IncompleteYear AnnualPolicyFacts PairResearch ResearchRequest canonical_json compute_pair_research manifest_json request_from_preset research_manifest sample_identity',
    'aggregation': 'EXPECTED_MONTHS POLICY_COMPLETE_12 POLICY_PARTIAL_OBSERVED AnnualMean aggregate_annual_rows annual_means resolve_monthly',
    'vintage': 'VintageConflictError resolve_latest',
}
expected = {key:owner for owner,names in owners.items() for key in names.split()}
assert not any(k.startswith(a.__name__+'.') for k in sys.modules)
assert sorted(expected)==sorted(a.__all__)
assert set(dir(a)) == set(vars(a)) | set(expected) | set(owners) | {'publication'}
assert not any(k.startswith(a.__name__+'.') for k in sys.modules)
v = importlib.import_module(a.__name__+'.vintage')
original = v.resolve_latest
v.resolve_latest = object()
assert a.resolve_latest is v.resolve_latest
v.resolve_latest = original
assert a.resolve_latest is not original
del a.resolve_latest
assert a.resolve_latest is original
ns = {}
exec('from macropulse.analysis import *',ns)
assert {k for k in ns if not k.startswith('_')}==set(expected)
for key,owner in expected.items():
    value = getattr(importlib.import_module(a.__name__+'.'+owner),key)
    assert ns[key] is vars(a)[key] is value
    if callable(value):
        assert pickle.loads(pickle.dumps(value)) is value
assert a.publication is importlib.import_module(a.__name__+'.publication')
assert importlib.reload(a).resolve_latest is original
"""
    source = Path(__file__).resolve().parents[1] / "src"
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"import sys; sys.path.insert(0,{str(source)!r})\n" + code,
        ],
        check=True,
    )


def test_dashboard_refuses_stale_package(monkeypatch):
    import runpy

    import pytest
    import streamlit as st

    import macropulse

    errors = []
    monkeypatch.setattr(macropulse, "__version__", "0.1.9")
    monkeypatch.setattr(st, "error", errors.append)
    monkeypatch.setattr(st, "stop", lambda: sys.exit(1))
    with pytest.raises(SystemExit):
        runpy.run_path(str(Path(__file__).resolve().parents[1] / "app/dashboard.py"))
    assert len(errors) == 1 and "0.1.11" in errors[0]
