"""Check a downloaded archive without API, database or external model calls."""

import json
from pathlib import Path
from zipfile import ZipFile

import pytest
import test_r12_trace as sample

from macropulse.views.regression import research_archive

# Plain pytest omits the project root. Limit the path change to these imports.
with pytest.MonkeyPatch.context() as _paths:
    _paths.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    from scripts.verify_research import InvalidArchive, compare, verify


def archive(path: Path, *, first_value=1.0):
    x, y = sample.sample_inputs()
    x[0]["value"] = first_value
    path.write_bytes(research_archive(*sample.exports(x, y)))
    return path


def test_recompute_and_compare(tmp_path):
    a = verify(archive(tmp_path / "a.zip"))
    b = verify(archive(tmp_path / "b.zip", first_value=0.25))
    assert a.fit.slope == 2 and a.summary()["pairs"] == 3
    assert a.summary()["exclusions"] == 1
    assert compare(a, a)["same_run"]
    diff = compare(a, b)
    assert not diff["same_sample"] and not diff["same_csv"]
    assert diff["pairs"] == {
        "added": 0,
        "removed": 0,
        "values_changed": 1,
        "metadata_only": 0,
    }


@pytest.mark.parametrize(
    "change",
    [
        "csv",
        "fit",
        "hash",
        "exclude",
        "window",
        "id",
        "dates",
        "extra",
        "bad",
        "privacy",
        "params",
    ],
)
def test_modified_bundle(tmp_path, change):
    path = archive(tmp_path / "input.zip")
    with ZipFile(path) as z:
        files = {k: z.read(k) for k in z.namelist()}
    m = json.loads(files["manifest.json"])
    if change == "csv":
        files["pairs.csv"] += b"\n"
    if change == "fit":
        m["fit"]["slope"] = 5
    if change == "hash":
        m["csv_sha256"]["regression"] = "bad"
    if change == "exclude":
        m["exclusions"] = []
    if change == "window":
        m["windows"][0]["fit"]["n"] = 123
    if change == "id":
        m["sample_id"] = "wrong"
    if change == "dates":
        m["matched_y_periods"] = []
    if change == "params":
        m["parameters"]["lag_steps"] = 7
    if change == "extra":
        files["../extra"] = b""
    if change == "privacy":
        m["rows"][0]["private-untrusted-marker"] = "ignored"
    files["manifest.json"] = json.dumps(
        m, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    if change == "bad":
        files["manifest.json"] = b"["
    with ZipFile(path, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    with pytest.raises(InvalidArchive) as failure:
        verify(path)
    assert "private-untrusted-marker" not in str(failure.value)
    assert list(tmp_path.iterdir()) == [path]


def test_changes_in_scope_do_not_look_like_revisions(tmp_path):
    from dataclasses import replace

    a = verify(archive(tmp_path / "before.zip"))
    b = replace(a, snapshot=None, annual_policy="complete_12")
    diff = compare(a, b)
    assert diff["same_snapshot"] is None
    assert diff["incompatible_fields"] == ["annual_policy"]
    assert "pairs" not in diff
    x, y = sample.sample_inputs()
    x[0]["vintage"] = "2026-02-01"
    x[1]["value"] = None
    x[3]["value"] = 4.0
    x[3]["missing_reason"] = None
    later = tmp_path / "later.zip"
    later.write_bytes(research_archive(*sample.exports(x, y)))
    assert compare(a, verify(later))["pairs"] == {
        "added": 1,
        "removed": 1,
        "metadata_only": 1,
        "values_changed": 0,
    }


def test_reject_large_archive_before_parsing(tmp_path, monkeypatch):
    from scripts import verify_research

    monkeypatch.setattr(verify_research, "_MAX_BYTES", 8)
    with pytest.raises(InvalidArchive, match="limit"):
        verify(archive(tmp_path / "export.zip"))
