"""Offline F08 checks. No live API, Daily task, or provider required."""

import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from macropulse.analysis.research import canonical_json
from macropulse.report.case_export import digest
from web import dailybrief

KEY = "gdp_real_growth"
PARAMS = {"country": "USA", "view": "briefing"}


def _row(year, value):
    return {
        "country_iso3": "USA",
        "indicator_id": KEY,
        "period": f"{year}-01-01",
        "value": value,
        "vintage": "2026-01-25",
        "release_time": "2026-01-25T13:30:00Z",
        "source": {"system": "world_bank", "code": "NY.GDP.MKTP.KD.ZG"},
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "evidence_label": "real",
        "quality_grade": "official",
        "missing_reason": None,
    }


@pytest.fixture
def batch(monkeypatch):
    # Control wall time without depending on the date of the workstation.
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 1, 25, 14, 1, tzinfo=UTC)

    monkeypatch.setattr(dailybrief, "datetime", Clock)
    return SimpleNamespace(
        rows=[
            _row(2024, 2.0),
            _row(2025, 2.400000000000001),
            {**_row(2025, 9.5), "vintage": "2026-01-24"},
            {**_row(2025, 75.3), "country_iso3": "JPN"},
        ],
        meta={
            KEY: {
                "name": "Real GDP growth",
                "unit": "percent_per_year",
                "frequency": "annual",
            }
        },
        countries={"USA": "United States", "JPN": "Japan"},
        retrieved="2026-01-25T14:00:00+00:00",
        batch_id="test-batch",
        revision="test-revision",
    )


def test_preview_validates_vintages_and_preserves_export(batch):
    initial = deepcopy(batch)
    preview = dailybrief.handle(batch, PARAMS)
    assert initial == batch
    assert preview["available"] and preview["batch"] == batch.batch_id
    audit = json.loads(preview["evidence"])
    assert canonical_json(audit) == preview["evidence"]
    assert audit.pop("report_id") == digest(audit)
    assert audit["status"] == "preview" and audit["source"] == "deterministic-template"
    assert [o["value"] for o in audit["observations"]] == [2.0, 2.400000000000001]
    change = next(c for c in audit["claims"] if "difference" in c)
    assert change["difference"] == "0.400000000000001"
    assert len(change["observation_ids"]) == 2
    batch.revision = "another-revision"
    other = json.loads(dailybrief.handle(batch, PARAMS)["evidence"])
    assert other["sample_id"] != audit["sample_id"]


@pytest.mark.parametrize("age", [dailybrief.TTL, dailybrief.TTL + 1, -60])
def test_stale_or_future_retrieval_is_blocked(batch, age):
    batch.retrieved = (
        dailybrief.datetime.now(UTC) - timedelta(seconds=age)
    ).isoformat()
    with pytest.raises(ValueError, match="Refresh"):
        dailybrief.handle(batch, PARAMS)


def test_unverified_and_missing_observations_excluded(batch):
    batch.rows = [
        {**_row(2024, 678.9), "evidence_label": "synthetic"},
        {**_row(2025, None), "missing_reason": "series_gap"},
    ]
    assert dailybrief.handle(batch, PARAMS) == {"available": False}
    batch.rows[1] = _row(2025, 2.3)
    preview = dailybrief.handle(batch, PARAMS)
    assert "678.9" not in preview["evidence"]
    audit = json.loads(preview["evidence"])
    assert len(audit["claims"]) == 1 and audit["claims"][0]["transform"] == "level"


def test_tampered_claim_is_never_shown(batch, monkeypatch):
    build = dailybrief.template

    def tamper(evidence):
        result = build(evidence)
        result["claims"][0]["claim_text"] = "Invented result"
        return result

    monkeypatch.setattr(dailybrief, "template", tamper)
    with pytest.raises(ValueError):
        dailybrief.handle(batch, PARAMS)


def test_frozen_replay_preserves_original_cutoff_and_blocks_future(batch):
    batch.frozen = True
    batch.retrieved = "2026-01-25T13:40:00+00:00"
    preview = dailybrief.handle(batch, PARAMS)
    audit = json.loads(preview["evidence"])
    assert audit["cutoff"] == "2026-01-25"
    assert audit["source"] == "deterministic-template"
    batch.retrieved = "2026-01-26T00:00:00+00:00"
    with pytest.raises(ValueError, match="Refresh"):
        dailybrief.handle(batch, PARAMS)
