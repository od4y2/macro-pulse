"""Regression tests for the pure controls-based briefing evidence boundary."""

import re
from copy import deepcopy

import pytest

from macropulse.report.case_export import digest
from macropulse.views.briefing_evidence import build_evidence, checked_claims
from macropulse.views.briefing_output import evidence_export, resolve, template
from macropulse.views.briefing_view import briefing_preview, claim_calculation

COUNTRY = "USA"
CUTOFF = "2026-01-25"
REVISION = "test-revision"
INDICATOR = "gdp_real_growth"
UNIT = "percent_per_year"
VALUE = 2.400000000000001
METADATA = {INDICATOR: {"name": "Real GDP growth", "unit": UNIT, "frequency": "annual"}}
REF_KEYS = {
    "indicator_id",
    "country_iso3",
    "period",
    "vintage",
    "source_system",
    "source_code",
}


def observation(period, value):
    return {
        "indicator_id": INDICATOR,
        "country_iso3": COUNTRY,
        "period": period,
        "value": value,
        "unit": UNIT,
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": {
            "system": "world_bank",
            "code": "NY.GDP.MKTP.KD.ZG",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "fixture coverage description",
        },
        "release_time": "2026-01-25T13:30:00Z",
        "retrieval_time": "2026-01-25T14:00:00Z",
        "vintage": "2026-01-25",
        "evidence_label": "real",
        "quality_grade": "official",
        "missing_reason": None,
    }


@pytest.fixture
def rows():
    return [observation("2024-01-01", 2.1), observation("2025-01-01", VALUE)]


def evidence_for(rows, *, country=COUNTRY, cutoff=CUTOFF, revision=REVISION):
    return build_evidence(rows, country, cutoff, revision, METADATA)


def test_evidence_canonical_hash_binds_selection_and_full_precision(rows):
    evidence = evidence_for(rows)
    assert evidence_for(rows[::-1]) == evidence
    assert re.fullmatch(r"[a-f0-9]{64}", evidence["data_hash"])
    assert (evidence["country"], evidence["cutoff"], evidence["snapshot"]) == (
        COUNTRY,
        CUTOFF,
        digest(REVISION),
    )
    assert evidence_for(rows, cutoff="2026-01-26")["data_hash"] != evidence["data_hash"]
    assert evidence_for(rows, revision="other")["data_hash"] != evidence["data_hash"]
    assert evidence_for(rows, revision=None)["snapshot"] is None
    assert (
        evidence_for([], country="BRA")["data_hash"]
        != evidence_for([], country=COUNTRY)["data_hash"]
    )
    revised = [rows[0], {**rows[1], "value": 2.400000000000002}]
    assert evidence_for(revised)["data_hash"] != evidence["data_hash"]
    retimed = [rows[0], {**rows[1], "release_time": "2026-01-25T13:30:01Z"}]
    assert evidence_for(retimed)["data_hash"] != evidence["data_hash"]


def test_claims_have_wire_shape_and_resolve_to_exact_observations(rows):
    evidence = evidence_for(rows)
    claims = evidence["claims"]
    assert len(evidence["observations"]) == 2
    assert sorted(len(c["evidence_refs"]) for c in claims) == [1, 2]
    assert checked_claims(claims, evidence) == claims

    observations = {o["observation_id"]: o for o in evidence["observations"]}
    for claim in claims:
        assert set(claim) == {"claim_text", "validated", "evidence_refs"}
        assert claim["validated"] is True
        assert str(VALUE) in claim["claim_text"]
        assert claim["evidence_refs"][-1]["period"] == "2025-01-01"
        for ref in claim["evidence_refs"]:
            assert set(ref) == REF_KEYS
            obs = observations[digest(ref)]
            assert ref == {k: obs[k] for k in REF_KEYS}
            row = next(r for r in rows if r["period"] == ref["period"])
            assert ref == {
                "indicator_id": INDICATOR,
                "country_iso3": COUNTRY,
                "period": row["period"],
                "vintage": row["vintage"],
                "source_system": "world_bank",
                "source_code": "NY.GDP.MKTP.KD.ZG",
            }
            assert {
                k: obs[k] for k in ("value", "unit", "frequency", "release_time")
            } == {k: row[k] for k in ("value", "unit", "frequency", "release_time")}


def test_claims_do_not_bridge_missing_periods(rows):
    evidence = evidence_for([{**rows[0], "period": "2023-01-01"}, rows[1]])
    assert [len(c["evidence_refs"]) for c in evidence["claims"]] == [1]


@pytest.mark.parametrize(
    "override",
    [{"evidence_label": "synthetic"}, {"value": None, "missing_reason": "series_gap"}],
)
def test_missing_or_nonreal_observation_cannot_validate_claim(rows, override):
    claims = evidence_for(rows)["claims"]
    incomplete = evidence_for([rows[0], {**rows[1], **override}])
    assert [o["period"] for o in incomplete["observations"]] == ["2024-01-01"]
    assert [len(c["evidence_refs"]) for c in incomplete["claims"]] == [1]
    with pytest.raises(ValueError):
        checked_claims(claims, incomplete)


@pytest.mark.parametrize(
    "old,new",
    [(str(VALUE), "99.0"), ("up from", "down from"), (UNIT, "billions_of_usd")],
)
def test_claims_reject_wrong_value_direction_or_unit(rows, old, new):
    evidence = evidence_for(rows)
    change = next(c for c in evidence["claims"] if len(c["evidence_refs"]) == 2)
    assert old in change["claim_text"]
    edited = {**change, "claim_text": change["claim_text"].replace(old, new)}
    with pytest.raises(ValueError):
        checked_claims([edited], evidence)


@pytest.mark.parametrize(
    "override",
    [
        {"country_iso3": "BRA"},
        {"vintage": "2026-01-24"},
        {"period": "2027-01-01"},
        {"source_code": "NY.GDP.MKTP.CD"},
    ],
)
def test_claims_reject_unavailable_refs(rows, override):
    evidence = evidence_for(rows)
    level = deepcopy(
        next(c for c in evidence["claims"] if len(c["evidence_refs"]) == 1)
    )
    level["evidence_refs"][0].update(override)
    with pytest.raises(ValueError):
        checked_claims([level], evidence)


def test_claims_reject_injected_prose_and_malformed_validation_flag(rows):
    evidence = evidence_for(rows)
    claim = evidence["claims"][0]
    with pytest.raises(ValueError):
        checked_claims(
            [{**claim, "claim_text": claim["claim_text"] + " because policy changed"}],
            evidence,
        )
    with pytest.raises(ValueError):
        checked_claims([{**claim, "validated": "true"}], evidence)


def test_claims_reject_evidence_mutated_after_fingerprinting(rows):
    evidence = evidence_for(rows)
    evidence["observations"][0]["release_time"] = "2026-01-26T00:00:00Z"
    with pytest.raises(ValueError):
        checked_claims(evidence["claims"], evidence)


@pytest.mark.parametrize(
    "override",
    [
        {"period": "2027-01-01"},
        {"period": "2025-99-01"},
        {"vintage": "2026-01-26"},
        {"release_time": "2026-01-26T00:00:00Z"},
        {"value": float("nan")},
        {"value": True},
    ],
)
def test_evidence_rejects_future_and_malformed_real_rows(rows, override):
    with pytest.raises(ValueError):
        evidence_for([rows[0], {**rows[1], **override}])


def test_evidence_rejects_source_injection(rows):
    rows[1]["source"]["code"] = "NY.GDP.MKTP.KD.ZG](https://example.org)"
    with pytest.raises(ValueError):
        evidence_for(rows)


def test_selection_requires_exact_digest_and_only_attested_lines(rows):
    pack = evidence_for(rows)
    raw = {
        "country_iso3": COUNTRY,
        "id": 4,
        "claims": pack["claims"],
        "prose": "\n".join(c["claim_text"] for c in pack["claims"]),
        "used_llm": True,
        "status": "completed",
    }
    assert resolve(raw, pack)["status"] == "fallback"
    raw["data_hash"] = pack["data_hash"]
    assert resolve(raw, pack)["used_llm"]
    for invalid in (
        {"prose": raw["prose"] + " because of policy"},
        {"used_llm": "true"},
        {"country_iso3": "BRA"},
        {"data_hash": "stale"},
    ):
        fallback = resolve({**raw, **invalid}, pack)
        assert fallback["status"] == "fallback" and not fallback["used_llm"]
        assert fallback["claims"] == pack["claims"]


def test_download_keeps_exact_endpoints_and_rejects_stale_rows(rows):
    pack = evidence_for(rows)
    output = evidence_export(template(pack), pack)
    change = next(i for i in output["claims"] if "difference" in i)
    assert change["formula"] == f"{VALUE} - 2.1"
    assert change["difference"] == "0.300000000000001"
    assert change["delta_display"] == "+0.3 pp"
    assert claim_calculation(2.1, VALUE, UNIT)["formula"] == change["formula"]
    assert output.pop("report_id") == digest(output)
    rows[-1]["value"] = 22
    with pytest.raises(ValueError):
        evidence_export(template(pack), evidence_for(rows))


def test_service_audit_count_never_promotes_excluded_evidence():
    result = {
        "status": "completed",
        "country_iso3": "USA",
        "service_validated": 2,
        "claims": [{"validated": False}, {"validated": True}],
    }
    preview = briefing_preview(result, "USA")
    assert "Service audit" in preview["summary_line"]
    assert "2 validated" in preview["summary_line"]
    assert "Local checks retained 1" in preview["summary_line"]
    assert preview["n_validated"] == 1
    result["claims"][1]["validated"] = False
    assert briefing_preview(result, "USA") is None
