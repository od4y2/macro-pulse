"""One- and two-file offline verification against the native Python exports."""

import json
from base64 import b64decode
from io import BytesIO
from zipfile import ZipFile

import pytest

from web import review
from web.tests.test_research_web import study

pytest_plugins = ["web.tests.test_research_web"]


def package(data, **settings):
    return b64decode(study(data, **settings)["downloads"]["research.zip"])


def test_verified_report_and_identity(batch):
    raw = package(batch)
    manifest = json.loads(ZipFile(BytesIO(raw)).read("manifest.json"))
    result = review.inspect(raw, report=True)
    summary = result["run"]
    assert summary["pairs"] == 29
    assert summary["slope"] == study(batch)["fit"]["slope"]
    for key in ("sample_id", "research_run_id"):
        assert summary[key] == manifest[key]
        assert summary[key] in result["html"]
    assert "default-src 'none'" in result["html"]
    assert "不能推断因果" in result["html"]
    assert "<script" not in result["html"]
    assert review.inspect(raw, raw)["comparison"]["same_run"]


def test_compare_and_refuse_incompatible(batch):
    raw = package(batch)
    batch.rows[0]["value"] += 1
    other = package(batch, start="1995-01-01", end="2023-01-01")
    diff = review.inspect(raw, other)["comparison"]
    assert not diff["same_sample"]
    assert diff["pairs"]["values_changed"] == 1
    assert diff["pairs"]["removed"] == 1
    diff = review.inspect(raw, package(batch, lag="1"))["comparison"]
    assert "lag_steps" in diff["incompatible_fields"]
    assert "pairs" not in diff


def test_reject_modified_or_incomplete(batch, monkeypatch):
    raw = package(batch)
    broken = BytesIO()
    with ZipFile(BytesIO(raw)) as src, ZipFile(broken, "w") as dst:
        for key in src.namelist():
            dst.writestr(
                key, src.read(key) + (b"!" if key == "regression.csv" else b"")
            )
    for payload in (broken.getvalue(), raw[:40], b"", b"invalid"):
        with pytest.raises(ValueError):
            review.inspect(raw, payload)
        with pytest.raises(ValueError):
            review.inspect(payload, report=True)
    with pytest.raises(ValueError):
        review.inspect(raw, raw, report=True)
    monkeypatch.setattr(review, "LIMIT", len(raw) - 1)
    with pytest.raises(ValueError):
        review.inspect(raw)
