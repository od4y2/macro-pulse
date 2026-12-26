"""Stored observations are retained even when admission blocks computation."""

import pytest
from web.admission import audit, audit_rows
from web.research import handle
from web.tests import test_research_web
from web.tests.test_labor_web import batch as labor_batch
from web.tests.test_labor_web import result as labor_result
from web.tests.test_research_web import row, study

research_batch = test_research_web.batch


def test_catalog_completes_legacy_evidence():
    record = audit(
        row("youth_unemployment_rate", 2024, 12.0, release="2025-01-31T00:00:00Z"),
        "immutable-batch",
    )
    assert record["admitted"] and record["publication_eligible"]
    assert record["source_url"].endswith("/SL.UEM.1524.ZS")
    assert record["publication_precision"] == "date"
    assert record["subject"] == "USA"
    assert record["population"] == "all_sexes_15_to_24"
    assert record["denominator"] == "labor_force"
    assert record["unit"] == "percent"
    assert record["price_basis"] == "not_applicable"
    assert record["frequency"] == "annual"
    assert "ILO-modeled" in record["coverage"]
    assert record["period"] == "2024-01-01"
    assert record["first_collected"] == "2025-02-01T10:00:00+00:00"
    assert record["batch_id"] == "immutable-batch"
    assert record["version"] == record["vintage"]
    assert record["revision_chain"] == ["2025-02-01"]


@pytest.mark.parametrize(
    ("patch", "reason"),
    [
        ({"source": {"system": "world_bank", "code": "SL.EMP.TOTL.SP.ZS"}}, "source"),
        ({"source": {"system": "world_bank", "code": "SL.TLF.CACT.ZS"}}, "source"),
        ({"source": {"system": "world_bank", "code": "synthetic"}}, "source"),
        ({"population": "employed_people"}, "population"),
        ({"denominator": "working_age_population"}, "denominator"),
        ({"concept": "employment_share"}, "concept"),
        ({"concept": "participation_rate"}, "concept"),
        ({"source_url": "missing"}, "source_url"),
        ({"vintage": "missing"}, "vintage"),
        ({"version_reconstructible": False}, "version"),
        ({"period": "2024-02-01"}, "period"),
        ({"retrieval_time": None}, "first_collected"),
        ({"country_iso3": None}, "coverage"),
        ({"unit": None}, "unit"),
        ({"batch_id": "another"}, "batch"),
    ],
)
def test_admission_blocks_incompatible_metadata(patch, reason):
    record = audit({**row("unemployment_rate", 2024, 5), **patch}, "batch")
    assert reason in record["reasons"]
    assert record["use_scope"] == "archive_only"
    assert not record["publication_eligible"]
    assert record["value"] == 5


def test_no_splice_of_monthly_survey_and_annual_model():
    modeled = row("unemployment_rate", 2023, 4)
    survey = {
        **row("unemployment_rate", 2024, 5),
        "frequency": "monthly",
        "source": {"system": "fred", "code": "UNRATE", "role": "fallback"},
    }
    assert audit(modeled, "batch")["admitted"]
    assert audit(survey, "batch")["admitted"]
    assert all(
        "incompatible_series" in r["reasons"]
        for r in audit_rows([modeled, survey], "batch")
    )


def test_revision_chain_is_rebuilt_from_batch():
    first = row("gdp_real_level_usa", 2024, 100)
    first["source"]["system"] = "fred"
    revised = {**first, "value": 102, "vintage": "2025-03-01"}
    records = audit_rows([revised, first], "batch")
    assert all(r["admitted"] for r in records)
    assert all(r["revision_chain"] == ["2025-02-01", "2025-03-01"] for r in records)
    conflicting = audit_rows([first, {**first, "value": 101}], "batch")
    assert all("revision_conflict" in r["reasons"] for r in conflicting)
    incomplete = audit_rows(
        [{**first, "revision_chain": ["2025-02-01", "2025-03-01"]}], "batch"
    )
    assert "incomplete_revision_chain" in incomplete[0]["reasons"]


def test_labor_refuses_relabelled_observation_and_retains_evidence():
    data = labor_batch()
    data.rows[0]["concept"] = "employment_share"
    result = labor_result(data)
    assert result["admission"][0]["use_scope"] == "archive_only"
    assert result["admission"][0]["value"] == 6
    assert "changes" not in result


def test_research_blocks_nominal_record_in_real_series(research_batch):
    batch = research_batch
    real = row("gdp_real_level", 2024, 100)
    batch.rows.append({**real, "price_basis": "nominal"})
    result = study(batch, x="gdp_real_level")
    assert "notice" in result and "downloads" not in result
    assert any("price_basis" in r["reasons"] for r in result["admission"])
    assert "notice" in study(batch, case="us_china_gdp")


def test_publication_unknown_allows_historical_pairing_and_blocks_replay(
    research_batch,
):
    batch = research_batch
    result = study(batch, lag="1")
    assert result["fit"]["n"] > 0
    assert result["publicationNotice"]
    assert all(r["use_scope"] == "description_only" for r in result["admission"])

    uncertain = row("cpi_inflation", 2024, 2, release="2025-01-01T00:00:00Z")
    uncertain["publication_precision"] = "unknown"
    batch.rows = [uncertain]
    result = handle(
        batch, {"country": "USA", "metric": "cpi_inflation", "view": "provenance"}
    )
    assert result["nStored"] == 1 and result["nReplay"] == 0
    assert result["admission"][0]["publication"] is None
    assert result["admission"][0]["reported_release_time"] == "2025-01-01T00:00:00Z"


def test_official_publication_day_is_distinct_from_local_collection(research_batch):
    data = research_batch
    data.rows = [row("cpi_inflation", 2024, 2, "2025-02-01", "2025-01-01T00:00:00Z")]
    result = handle(
        data,
        {
            "country": "USA",
            "metric": "cpi_inflation",
            "view": "provenance",
            "cutoff": "2025-01-01",
        },
    )
    assert result["nReplay"] == 1 and result["nStored"] == 0
    record = result["admission"][0]
    assert record["publication_precision"] == "date"
    assert (
        record["publication_eligible"] and not record["intraday_publication_eligible"]
    )
    assert record["published_by_cutoff"] is True
    assert record["collected_by_cutoff"] is False


def test_archive_only_keeps_multiple_revision_reasons_and_revokes_publication():
    source = row("unemployment_rate", 2024, 5, release="2025-01-31T10:00:00Z")
    assert audit(source, "batch")["intraday_publication_eligible"]
    declared = {**source, "revision_chain": ["2025-02-01", "2025-03-01"]}
    conflict = {**source, "value": 6}
    first, second = audit_rows([declared, conflict], "batch")
    assert first["reasons"] == ["revision_conflict", "incomplete_revision_chain"]
    assert second["reasons"] == ["revision_conflict"]
    for record in (first, second):
        assert record["use_scope"] == "archive_only"
        assert not record["admitted"]
        assert not record["publication_eligible"]
        assert not record["intraday_publication_eligible"]
        assert record["publication"] == "2025-01-31T10:00:00+00:00"
