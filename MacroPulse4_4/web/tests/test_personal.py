from web.personal import calculate


def test_calendar_gaps_and_units():
    p = dict(
        csv="iso,year,frequency,unit,wage,cpi,jobs\nSYN,2020,annual,%,5,3,1\nSYN,2022,annual,%,5,-100,1",
        x="wage",
        y="real",
        z="jobs",
        lag=0,
        window=3,
        start=2020,
        end=2022,
        change=False,
    )
    result = calculate(p)
    assert result["data"][2022]["real"] is None
    assert result["excluded"] == [[2021, "wage", "pair"], [2022, "real", "pair"]]
    assert result["r"] is None and not result["rolling"]
    assert not calculate(dict(p, change=True))["points"]
    assert not calculate(dict(p, lag=1))["points"]
    assert (
        calculate(dict(p, csv=p["csv"].replace("2022", "2020")))["error"] == "duplicate"
    )
    for token in ["monthly,%", "annual,pp"]:
        assert (
            calculate(dict(p, csv=p["csv"].replace("annual,%", token)))["error"]
            == "annual %"
        )


def test_calendar_lag_and_common_sample():
    p = dict(
        csv="iso,year,frequency,unit,wage,cpi,jobs\n"
        + "\n".join(
            f"SYN,{2000 + i},annual,%,{5 + i % 5},{3 + i % 4},{'' if i == 5 else i % 7}"
            for i in range(19)
        ),
        start=2002,
        end=2018,
        lag=1,
        window=3,
        formula="spread",
        x="wage",
        y="spread",
        z="jobs",
        change=True,
    )
    result = calculate(p)
    assert result["data"][2000]["spread"] == 2
    assert result["points"][0] == [2002, 1, 0]
    assert result["rolling"][0][0] == 2004
    assert result["excluded"] == [[2005, "jobs", "OLS"], [2006, "jobs", "OLS"]]
    assert result["reasons"][2006] == [["jobs", 2005, "jobs"]]
    assert len(result["common"]) == result["model"]["n"] == 15
    assert result["model"]["status"] == "ok"
    assert [t["name"] for t in result["model"]["terms"]] == [
        "intercept",
        "wage",
        "jobs",
    ]
    real = calculate(dict(p, y="real", formula="real"))
    assert real["input"] == result["input"]
    assert round(real["data"][2000]["real"], 6) == 1.941748
    assert calculate(dict(p, formula="wage-cpi"))["error"] == "formula"
    assert calculate(dict(p, y="real"))["error"] == "variables"
    assert calculate(dict(p, lag=True))["error"] == "range"
    assert calculate(dict(p, csv=p["csv"].replace(",3,0", ",3,101")))["error"] == "jobs"


def test_inventory_retrieval_is_specific_to_each_revision():
    from types import SimpleNamespace
    import pytest
    from web.personal import inventory
    from web.tests.test_research_web import row

    key = "unemployment_rate"
    original = row(key, 2023, 5, release="2025-01-31")
    revised = dict(
        original,
        vintage="2025-02-02",
        value=6,
        first_collected=original["retrieval_time"],
        retrieval_time="2025-02-02T23:30:00-02:00",
    )
    batch = SimpleNamespace(
        rows=[original, revised, row(key, 2024, 4)],
        countries={"USA"},
        batch_id="local",
        meta={key: {"frequency": "annual", "unit": "percent"}},
    )

    def at(day):
        return inventory(batch, {"country": "USA", "day": day})[0]

    assert at("2025-02-02")["blocked"] == {"later": 1, "unknown": 1}
    assert at("2025-02-02")["last"]["value"] == 5
    assert at("2025-02-03")["last"]["value"] == 6
    assert at("")["count"] == 2
    with pytest.raises(ValueError):
        at("20250202")


def test_official_exact_year_join_and_configured_blend():
    from types import SimpleNamespace
    from web.personal import inventory
    from web.tests.test_research_web import row

    key = "cpi_inflation"
    batch = SimpleNamespace(
        batch_id="local",
        countries={"USA", "JPN"},
        rows=[
            row(key, 2020, 3),
            row(key, 2021, 4),
            row(key, 2021, None, vintage="2025-02-02"),
            dict(row(key, 2022, 9), country_iso3="JPN"),
            row("unemployment_rate", 2020, 8),
        ],
        meta={key: {"frequency": "annual", "unit": "percent_per_year"}},
    )
    p = dict(
        csv="iso,year,frequency,unit,wage,cpi,jobs\nUSA,2020,annual,%,5,,\nUSA,2021,annual,%,6,77,\nUSA,2022,annual,%,7,,",
        start=2020,
        end=2022,
        lag=0,
        window=3,
        change=False,
        x="wage",
        y="blend",
        z="jobs",
        formula="blend",
        a="jobs",
        b="cpi",
        weight=20,
        official=["cpi", "jobs"],
    )
    result = calculate(p, batch)
    assert result["common"] == [[2020, 5, 4, 8]]
    assert result["official"]["cpi"][2020]["code"] == "FP.CPI.TOTL.ZG"
    assert result["data"][2021]["cpi"] is None
    assert result["data"][2022]["cpi"] is None
    assert result["batch"] == "local"
    assert calculate(dict(p, a="cpi"), batch)["error"] == "formula"
    assert calculate(dict(p, weight=110), batch)["error"] == "formula"
    assert (
        calculate(dict(p, csv=p["csv"].replace("USA", "GBR")), batch)["error"]
        == "coverage"
    )
    assert inventory(batch, dict(country="USA", year="2021"))[0]["count"] == 0
