"""Small synthetic inputs only. No network, jobs or stored credentials."""

import json
from unittest.mock import Mock

import pytest

from web.snapshot import (
    LegacyRevisionUnavailable,
    QueryServiceError,
    build,
    save,
)

GDP = {
    "indicator_id": "gdp_real_growth",
    "name": "Real GDP growth",
    "unit": "percent_per_year",
    "frequency": "annual",
    "seasonal_adjustment": "not_seasonally_adjusted",
    "module": "growth",
}


def sample(iso, year, value):
    return {
        **GDP,
        "country_iso3": iso,
        "period": f"{year}-01-01",
        "value": value,
        "source": {
            "system": "world_bank",
            "code": "NY.GDP.MKTP.KD.ZG",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic",
        },
        "vintage": "2026-01-25",
        "retrieval_time": "2026-01-25T14:00:00Z",
        "release_time": None,
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": "wb_missing_value" if value is None else None,
    }


@pytest.fixture
def client():
    c = Mock()
    c.health.return_value = {"status": "ok"}
    c.dataset_revision.return_value = {"revision": "fixture:1"}
    c.countries.return_value = [
        {"iso3": "USA", "name": "United States"},
        {"iso3": "BRA", "name": "Brazil"},
    ]
    c.indicators.return_value = [GDP]
    c.observations.return_value = [
        sample("USA", 2023, 3.9),
        sample("USA", 2024, 4.1),
        sample("USA", 2025, None),
        sample("BRA", 2023, 4),
        sample("BRA", 2024, 3),
        sample("BRA", 2025, 6),
    ]
    return c


def test_pin_and_common_period(client):
    result = build(client)
    assert result["revision"] == "fixture:1"
    for read in [client.indicators, client.countries, client.observations]:
        assert read.call_args.kwargs["revision"] == "fixture:1"
    assert client.observations.call_args.kwargs["latest_vintage"] is True
    a, b = [e["cards"][0] for e in result["economies"]]
    assert a["change"]["change_display"] == "+0.2 pp"
    assert a["points"][-1]["value"] is None
    assert a["latest"]["evidence_label"] == "synthetic"
    assert b["points"][1]["change"]["change_display"] == "-1 pp"
    assert b["change"]["change_display"] == "+3 pp"


def test_conflict_aborts(client):
    client.dataset_revision.side_effect = [
        {"revision": "fixture:1"},
        {"revision": "fixture:2"},
    ]
    with pytest.raises(ValueError, match="changed"):
        build(client)


def test_only_explicit_legacy_response_allows_unpinned(client):
    client.dataset_revision.side_effect = LegacyRevisionUnavailable("404")
    assert build(client)["revision"] is None
    with pytest.raises(LegacyRevisionUnavailable):
        build(client, previously_pinned=True)
    client.dataset_revision.side_effect = QueryServiceError("offline")
    with pytest.raises(QueryServiceError):
        build(client)


def test_invalid_batches_are_rejected(client):
    client.observations.return_value = []
    with pytest.raises(ValueError):
        build(client)
    client.observations.return_value = [sample("XXX", 2024, 1)]
    with pytest.raises(ValueError):
        build(client)


def test_failed_write_keeps_previous_file(tmp_path):
    target = tmp_path / "overview.json"
    save({"schema": 1}, target)
    with pytest.raises(ValueError):
        save({"value": float("nan")}, target)
    assert json.loads(target.read_text()) == {"schema": 1}
    assert not list(tmp_path.glob("*.tmp"))
