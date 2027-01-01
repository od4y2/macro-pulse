"""Replay only the reference observations, labelled synthetic, through /research."""
import csv
import io
import json
import math
import statistics
import sys
from pathlib import Path
from types import SimpleNamespace

from web.tests.test_research_web import CAT, row, study


def check(path):
    fixture = json.loads(path.read_text())
    gdp, unemployment = "gdp_real_growth", "unemployment_rate"
    series = fixture["series"]
    data = SimpleNamespace(
        batch_id="synthetic-" + fixture["release_seed"][:12],
        rows=[
            dict(row(key, int(y), v, vintage="2026-12-21"), country_iso3="DEU")
            for key in (gdp, unemployment)
            for y, v in series[key]["DEU"].items()
        ],
        countries={"DEU": "Germany"},
        meta={
            k: {"indicator_id": k, "unit": CAT[k].unit, "frequency": "annual"}
            for k in (gdp, unemployment)
        },
        revision="fixture",
        retrieved=fixture["retrieved"],
    )
    settings = dict(
        country="DEU", mode="time_series", lag="0",
        x=gdp, y=unemployment, tx="level", start="2016-01-01", end="2025-12-31"
    )
    u = series[unemployment]["DEU"]
    for delta in [True, False]:
        out = study(data, **settings, ty="pp_change" if delta else "level")
        assert "notice" not in out, out.get("notice")
        assert out["axes"][1] == ("change in pp" if delta else "%")
        pairs = list(csv.DictReader(io.StringIO(out["downloads"]["pairs.csv"])))
        assert len(pairs) == len(out["points"]) == 10
        for year, pair in enumerate(pairs, 2016):
            assert pair["y_period"] == pair["x_period"] == f"{year}-01-01"
            assert float(pair["x_value"]) == series[gdp]["DEU"][str(year)]
            prior = u[str(year-1)] if delta else 0
            assert abs(float(pair["y_value"]) - (u[str(year)] - prior)) < 1e-12
        r = statistics.correlation(
            [float(p["x_value"]) for p in pairs], [float(p["y_value"]) for p in pairs]
        )
        reference = fixture["checks"]["DEU_r_growth_" + ("delta_u" if delta else "u")]
        assert math.isclose(r, reference, abs_tol=1e-10)
        assert math.isclose(out["fit"]["pearson_r"], r, abs_tol=1e-10)
        print(data.batch_id, out["axes"], len(pairs), r, out["sampleId"])
    data.rows = [p for p in data.rows if not (
        p["indicator_id"] == unemployment and p["period"] == "2018-01-01"
    )]
    missing = study(data, **settings, ty="pp_change")
    assert [p["y_period"][:4] for p in missing["points"]] == [
        str(y) for y in range(2016, 2026) if y not in (2018, 2019)
    ]
    print("Missing 2018 unemployment removes 2018 and 2019 only.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
