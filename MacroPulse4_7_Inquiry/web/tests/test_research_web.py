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
from web import review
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


def test_cross_country_pair_uses_only_assigned_series_and_exact_years(batch):
    # The fixture already has US CPI. It must not substitute for missing
    # Chinese observations or contaminate the two-series admission record.
    for year, value in [(2018, 4), (2019, None), (2020, 1), (2021, 2), (2022, 3)]:
        batch.rows.append(dict(row("cpi_inflation", year, value), country_iso3="CHN"))
        for month, rate in [(1, 1), (2, None), (3, year - 2016)]:
            batch.rows.append(
                dict(
                    row("policy_rate", year, rate),
                    period=f"{year}-{month:02d}-01",
                    source={"system": "fred", "code": "FEDFUNDS", "role": "primary"},
                )
            )
    plan = {
        "country": "CHN",
        "x": "cpi_inflation",
        "yCountry": "USA",
        "y": "policy_rate",
    }
    assert "notice" in study(batch, **plan)
    result = study(batch, **plan, annual="1", other="1", common="1")
    assert {(r["subject"], r["indicator_id"]) for r in result["admission"]} == {
        ("CHN", "cpi_inflation"),
        ("USA", "policy_rate"),
    }
    assert [
        (p["y_period"][:4], p["x_value"], p["y_value"], p["y_aggregation_n"])
        for p in result["points"]
    ] == [
        ("2018", 4, 1.5, 2),
        ("2020", 1, 2.5, 2),
        ("2021", 2, 3, 2),
        ("2022", 3, 3.5, 2),
    ]
    assert result["excluded"][0]["country_iso3"] == "CHN"
    assert result["excluded"][0]["reason"] == "x_missing"
    assert {r["n"] for r in result["inference"]["table"]} == {2}
    assert result["evidence"]["all"]["aggregation"][0]["members"][0]["country"] == "USA"
    files = result["downloads"]
    pairs = list(csv.DictReader(io.StringIO(files["pairs.csv"])))
    assert {(p["x_country_iso3"], p["y_country_iso3"]) for p in pairs} == {
        ("CHN", "USA")
    }
    checked = review.inspect(base64.b64decode(files["research.zip"]), report=True)
    assert checked["run"]["sample_id"] == result["sampleId"]
    assert checked["run"]["definition"]["y_country_iso3"] == "USA"
    assert "X CHN / Y USA" in checked["html"]
    reverse = study(
        batch,
        x="policy_rate",
        yCountry="CHN",
        y="cpi_inflation",
        annual="1",
        start="2020-01-01",
        end="2022-12-31",
        tx="pp_change",
        ty="pp_change",
    )
    assert [(p["x_value"], p["y_value"]) for p in reverse["points"]] == [
        (0.5, 1),
        (0.5, 1),
    ]
    assert reverse["points"][0]["x_aggregation_n"] == 2
    assert reverse["sampleId"] != result["sampleId"]


def test_cross_country_guards_and_sample_identity(batch):
    plan = {"x": "unemployment_rate", "y": "cpi_inflation", "yCountry": "CHN"}
    for invalid in [
        {"mode": "cross_section"},
        {"peers": "USA"},
        {"yCountry": "USA"},
        {"yCountry": "XYZ"},
        {"yCountry": ""},
        {"y": "policy_rate"},
        {"y": plan["x"]},
    ]:
        with pytest.raises(ValueError):
            study(batch, **(plan | invalid))
    assert "notice" in study(batch, **(plan | {"x": "gdp_real_level"}))
    assert not study(batch, **plan)["points"]
    batch.rows.extend(
        [
            dict(r, country_iso3="CHN")
            for r in batch.rows
            if r["indicator_id"] == "cpi_inflation"
        ]
    )
    dual, single = study(batch, **plan), study(batch)
    assert dual["fit"] == single["fit"]
    assert dual["sampleId"] != single["sampleId"]
    assert "stability" not in dual
    assert (
        "pairs"
        not in review.inspect(
            *[base64.b64decode(r["downloads"]["research.zip"]) for r in (dual, single)]
        )["comparison"]
    )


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
