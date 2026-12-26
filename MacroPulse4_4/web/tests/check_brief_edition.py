"""Read-only reconciliation of the delivered opinion pieces and the frozen series."""

import math

from web.brief_reading import edition
from web.frozen import frozen
from web.server import dispatch


def check():
    store = frozen()
    batch = store.batch
    assert set(edition()) == set(batch.countries)
    titles = set()
    empty = []
    for country in batch.countries:
        status, data = dispatch(store, "brief-topics", {"country": country}, batch.batch_id)
        assert status == 200 and data["batch"] == batch.batch_id and data["country"] == country
        zh, en = data["topics"]
        assert set(zh) == set(en) == set(edition()[country]) and len(zh) == 8
        for key, note in zh.items():
            if not note["series"]:
                empty.append((country, key))
            assert note["input_id"] == en[key]["input_id"]
            for a, b in zip(note["series"], en[key]["series"], strict=True):
                assert a["version"] == b["version"] and a["points"] == b["points"]
                assert a.get("metric", a.get("subject")) == b.get("metric", b.get("subject"))
                times = [period for period, _ in a["points"]]
                assert times == sorted(set(times)) and times
            for version in [note, en[key]]:
                item = version["reading"]
                assert item["title"] not in titles
                assert all(item[k].strip() for k in ("title", "finding", "limit", "watch"))
                assert not any("108.096" in line for line in item.values())
                titles.add(item["title"])
        growth = zh["growth"]
        table = growth["comparison"]
        assert table["rows"] == en["growth"]["comparison"]["rows"]
        assert table["years"] == ["2024", "2025"]
        for i, s in enumerate(growth["series"][:3]):
            series = dict(s["points"])
            left, right = [
                series[yr] if i == 0 else 100 * (series[yr] - series[str(int(yr) - 1)]) / series[str(int(yr) - 1)]
                for yr in table["years"]
            ]
            assert all(
                math.isclose(actual, target, abs_tol=1e-10)
                for actual, target in zip(table["rows"][i], [left, right, right-left], strict=True)
            )
        if country == "USA":
            total, population, average = (row[2] for row in table["rows"])
            assert round(population / total, 2) == 0.70
            assert [round(v, 2) for v in (total, population, average)] == [-0.63, -0.44, -0.18]
            assert not table["difference"]
            prices = zh["prices"]["series"][0]["points"]
            assert prices[-1][0] == "2024"
            assert round(100 * (math.prod(1 + v / 100 for _, v in prices[-3:]) - 1), 1) == 15.8
            assert dict(zh["rates"]["series"][0]["points"])["2026-09"] == 3.875
            assert "2021" in zh["structure"]["reading"]["limit"]
            assert zh["trade"]["series"][0]["points"][-1][0] == "2024"
        if country == "DEU":
            assert table["difference"] and "1998" in zh["rates"]["reading"]["title"]
        print(country, "8 bilingual readings", *[round(row[-1], 3) for row in table["rows"]])
        if country == "CHN":
            exports, imports = zh["trade"]["series"]
            assert exports["points"][-1] == ["2025", 9.120998]
            assert imports["points"][-1] == ["2025", 1.481857]
            assert all("IMF" in s["source"] for s in [exports, imports])
    assert not empty and len(titles) == 160
    print(batch.batch_id, "160 distinct headlines, gaps", empty)


if __name__ == "__main__":
    check()
