"""Synthetic offline checks of F07 projections against the unchanged Python engines."""

import base64
import csv
import io
import json
import zipfile
from types import SimpleNamespace

import pytest

from macropulse.analysis import research as lab
from macropulse.views.pairing import pair_export_csv
from web.research import CASES, CAT, handle


def row(key, year, value, vintage="2025-02-01", release=None):
    stamp = vintage + "T10:00:00Z"
    return {
        "country_iso3": "USA",
        "indicator_id": key,
        "value": value,
        "period": f"{year}-01-01",
        "vintage": vintage,
        "release_time": release or stamp,
        "retrieval_time": stamp,
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "unit": CAT[key].unit,
        "frequency": CAT[key].frequency,
        "missing_reason": "absent" if value is None else None,
        "source": {
            "system": "world_bank",
            "code": CAT[key].primary_source.code,
            "role": "primary",
        },
    }


@pytest.fixture
def batch():
    return SimpleNamespace(
        rows=[
            r
            for i in range(30)
            for r in (
                row("unemployment_rate", 1995 + i, 1 + i % 7),
                row("cpi_inflation", 1995 + i, None if i == 12 else 2 + i % 5),
            )
        ],
        countries={"USA": "United States", "CHN": "China"},
        meta={
            k: {
                "name": c.name,
                "unit": c.unit,
                "frequency": c.frequency,
                "indicator_id": k,
            }
            for k, c in CAT.items()
        },
        revision="mock",
        retrieved="2025-03-01T12:00:00Z",
        batch_id="test",
    )


def study(batch, **p):
    return json.loads(
        json.dumps(
            handle(batch, {"country": "USA", "view": "research", **p}), allow_nan=False
        )
    )


def test_match_and_download(batch):
    out = study(batch, other="1", common="1")
    run = lab.compute_pair_research(
        lab.request_from_preset("phillips", country_order=["USA"]),
        batch.rows[::2],
        batch.rows[1::2],
    )
    assert out["sampleId"] == lab.sample_identity(run.sample)
    assert out["fit"]["slope"] == run.fit.slope
    assert out["fit"]["n"] == 29
    assert out["excluded"][0]["y_period"] == "2007-01-01"
    assert out["stability"]["windows"] and len(out["windows"]) == 3
    assert len({r["n"] for r in out["inference"]["table"]}) == 1
    files = out["downloads"]
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(files["research.zip"]))) as z:
        assert z.read("pairs.csv").decode() == pair_export_csv(run.sample)
        assert json.loads(z.read("manifest.json"))["sample_id"] == out["sampleId"]
        assert z.read("regression.csv").decode() == files["regression.csv"]
    assert study(batch, lag="1")["sampleId"] != out["sampleId"]


def test_guardrails(batch):
    assert "notice" in study(batch, x="policy_rate")
    assert "notice" in study(batch, x="gdp_real_level", tx="pp_change")
    assert "notice" in study(batch, start="2020-01-01", end="1995-01-01")
    assert "notice" in study(batch, mode="cross_section", y="gdp_real_level")
    assert study(batch, bandwidth="45")["inference"]["notice"]
    assert study(batch, start="2020-01-01")["fit"]["n"] == 5
    assert study(batch, country="CHN")["fit"]["n"] == 0
    for preset in lab.PAIR_PRESETS:
        study(
            batch,
            x=preset["x_indicator"],
            y=preset["y_indicator"],
            mode=preset["mode"],
            annual="1",
        )
    with pytest.raises(ValueError):
        study(batch, lag="-1")


def test_case_catalog_does_not_run_a_pair_study(batch, monkeypatch):
    def unexpected(*args):
        pytest.fail("Opening the case library must not run the pair model")

    monkeypatch.setattr("web.research._study", unexpected)
    result = handle(batch, {"view": "research", "catalog": "cases", "country": "USA"})
    assert [item["id"] for item in result["cases"]] == [c.id for c in CASES.ordered()]
    assert all(item["title"] and item["question"] for item in result["cases"])
    assert "points" not in result


@pytest.mark.parametrize("key", CASES.ids())
def test_case(batch, key):
    report = study(batch, case=key)
    assert json.loads(report["json"])["report_id"] == report["id"]
    assert report["html"]


def test_release_and_archive_are_separate(batch):
    q = {"country": "USA", "metric": "cpi_inflation", "view": "provenance"}
    result = handle(batch, q)
    assert result["state"] == "unavailable"
    assert result["nStored"] == 30 and result["nReplay"] == 0
    batch.rows = [
        row("cpi_inflation", 2024, 1, "2025-02-11", "2025-02-10T06:00:00Z"),
        row("cpi_inflation", 2024, 3, "2025-03-11", "2025-03-10T06:00:00Z"),
    ]
    out = json.loads(json.dumps(handle(batch, {**q, "cutoff": "2025-02-10"})))
    assert out["nStored"] == 0 and out["nReplay"] == 1
    assert len(out["comparison"]) == 3
    assert len(list(csv.DictReader(io.StringIO(out["downloads"]["replay.csv"])))) == 1
