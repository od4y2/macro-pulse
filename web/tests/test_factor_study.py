"""One fixed annual panel. No live source or database."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from web.factors import C, G, U
from web.tests.test_research_web import row, study


def sample():
    return SimpleNamespace(
        rows=[
            r
            for i in range(25)
            for r in (
                row(G, 2000 + i, (i * 3) % 7 - 1),
                row(C, 2000 + i, 1 + i % 4 if i != 10 else None),
                row(U, 2000 + i, 5 + ((i * i) % 11) / 10),
            )
        ],
        countries={"USA": "United States"},
        revision=None,
        batch_id="common-test",
        retrieved="2025-03-01T12:00:00Z",
    )


def run(batch, **params):
    return study(batch, **{"factors": "1", "start": "2001", "end": "2024", **params})


def test_common_sample_both_models_and_evidence():
    data = sample()
    result = run(data)
    assert result["schema"] == "mp-factors-1"
    assert result["excluded"] == [{"year": 2010, "reasons": {"inflation": "missing"}}]
    assert result["rows"][0]["lag_growth"] == -1
    assert sum(g["n"] for g in result["groups"]) == 46
    assert all(r["publication"] is None for r in result["evidence"])
    for name, key in (("fit", "growth"), ("alternative", "lag_growth")):
        model = result[name]
        assert model["n"] == 23 and model["status"] == "ok"
        x = np.array([[1, r[key], r["inflation"]] for r in result["rows"]])
        y = np.array([r["delta"] for r in result["rows"]])
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        assert [t["estimate"] for t in model["terms"]] == pytest.approx(beta)
    data.rows.reverse()
    assert run(data) == result
    assert "NaN" not in json.dumps(result, allow_nan=False)


def test_no_bridge_over_missing_year_or_conflicting_vintage():
    data = sample()
    data.rows.append(row(U, 2015, 40))
    result = run(data)
    assert [v["year"] for v in result["excluded"]] == [2010, 2015, 2016]
    assert run(data, end="2008")["fit"]["status"] == "short"
    with pytest.raises(ValueError):
        run(data, factors="2")
    with pytest.raises(ValueError):
        run(data, lag="1")
