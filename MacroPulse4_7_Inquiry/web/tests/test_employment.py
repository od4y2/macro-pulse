"""Local arithmetic and edition checks, including the explicitly synthetic case."""

from decimal import Decimal

import pytest

from web import employment as jobs


def test_two_period_example_and_age_mismatch():
    synthetic = [
        {"growth": 1.8, "u": 5, "p": 65, "real_wages": 1.2},
        {"growth": 3.2, "u": 4.5, "p": 64, "real_wages": -0.3},
    ]
    population = jobs.POPULATION
    first, second = [
        jobs.employment_share(
            t["u"], t["p"], population=population, participation_population=population
        )
        for t in synthetic
    ]
    assert (first, second, second - first) == tuple(
        map(Decimal, ["61.75", "61.12", "-0.63"])
    )
    with pytest.raises(ValueError, match="population"):
        jobs.employment_share(
            5, 65, population=population, participation_population="all_sexes_15_to_24"
        )
    with pytest.raises(ValueError):
        jobs.employment_share(
            5, None, population=population, participation_population=population
        )


def test_wdi_triplets_and_country_isolation():
    series = jobs.supplement()["series"]
    assert len(series["u"]) == 10
    for country, rows in series["u"].items():
        facts = {"u." + year: value for year, value in rows.items()}
        result = jobs.evidence(country, facts, True)
        assert result["issue"] is None and len(result["facts"]) == len(facts) * 3
        assert len(facts) >= 35
    us = {"u.2010": 9.633, "u.2011": 8.949}
    current = jobs.evidence("USA", us, True)
    assert current["facts"]["e.2011"] == 57.574
    assert jobs.evidence("USA", us, False) == {"issue": "unverified"}
    assert jobs.evidence("CHN", us, True) == {"issue": "revision"}
    assert jobs.evidence("XXX", us, True) == {"issue": "missing"}
    assert jobs.evidence("USA", {"u.2030": 1}, True) == {"issue": "incomplete"}


def test_missing_conflicting_or_revised_input_preserves_original(monkeypatch):
    from copy import deepcopy

    source = deepcopy(jobs.supplement())
    monkeypatch.setattr(jobs, "supplement", lambda: source)
    us = {"u.2010": 9.633, "u.2011": 8.949}
    snapshot = jobs.evidence("USA", us, True)
    assert jobs.evidence("USA", {**us, "u.2011": 9}, True) == {"issue": "revision"}
    source["series"]["e"]["USA"]["2011"] += 1
    assert jobs.evidence("USA", us, True) == {"issue": "identity"}
    del source["series"]["p"]["USA"]["2011"]
    assert jobs.evidence("USA", us, True) == {"issue": "missing"}
    assert snapshot["facts"]["e.2011"] == 57.574
