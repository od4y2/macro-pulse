"""Use fixed WDI rates. Do not require a cache, network or database."""

from web import employment, factors, labor
from web.tests.test_factor_study import run, sample
from web.tests.test_labor_web import batch, result


def test_annual_country_join_and_fail_closed(monkeypatch):
    data = batch((9.633, 8.949, 18.361, 17.272))
    data.countries = {"USA": "United States"}
    for row in data.rows:
        row.update(
            country_iso3="USA",
            period=str(int(row["period"][:4]) - 14) + "-01-01",
            evidence_label="real",
        )
    params = {"country": "USA", "year": "2011"}
    saved = labor.handle(data, params)["insights"]
    assert saved["issue"] is None and saved["exceptions"] == [2011]
    assert saved["facts"]["p.2011"] == 63.232
    assert saved["candidates"] == []
    data.rows[1]["value"] = 8.94
    revised = labor.handle(data, params)["insights"]
    assert revised["issue"] == "revision" and revised["exceptions"] == []
    assert saved["facts"]["u.2011"] == 8.949

    def broken():
        raise OSError("offline")

    monkeypatch.setattr(employment, "supplement", broken)
    degraded = labor.handle(data, params)
    assert degraded["changes"]["headline"] == -0.693
    assert degraded["insights"]["issue"] == "unavailable"
    assert not any(k.startswith("p.") for k in degraded["insights"]["facts"])


def test_separate_synthetic_and_admitted_observations():
    assert result(batch())["insights"]["issue"] == "unverified"
    data = batch()
    data.rows[0]["population"] = "all_sexes_15_to_24"
    assert "insights" not in result(data)
    data = sample()
    synthetic = run(data, end="2018")["insights"]
    assert synthetic["issue"] == "unverified"
    assert 2010 not in synthetic["years"] and max(synthetic["years"]) == 2018
    assert not any(int(key[2:]) > 2018 for key in synthetic["facts"])
    assert "c.2010" not in synthetic["facts"]
    assert "u.2010" in synthetic["facts"]  # Necessary base for 2011 only.
    data.rows = [row for row in data.rows if row["indicator_id"] != factors.C]
    assert run(data)["insights"]["issue"] == "empty"
