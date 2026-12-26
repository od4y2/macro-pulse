"""Synthetic R16-A design examples only. No storage, feeds or market registry."""

from copy import deepcopy
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from r09_market_fixture import A, B, load_rows
from test_r09_point_in_time import MON, panel


def example_rows():
    return [
        {
            "series_id": r.series.id,
            "source": r.series.source,
            "day": r.day,
            "value": r.value,
            "event": asdict(r.event),
            "evidence_label": "synthetic",
        }
        for r in panel()
    ]


def test_listing_identity_and_reuse():
    first = A.subject
    second = B.subject
    dual = replace(first, listing="eu", venue="third")
    euro = replace(A, subject=dual, currency="EUR", unit="EUR/share", id="quote-eu")
    renamed = replace(first, symbol="RENAME")
    assert first.instrument == euro.subject.instrument
    assert first.symbol == second.symbol and first.listing != second.listing
    assert first.listing == renamed.listing
    assert len({first.listing, second.listing, dual.listing, renamed.listing}) == 3


def test_synthetic_loader_contract():
    rows = example_rows()
    before = deepcopy(rows)
    result = load_rows(rows, cutoff=MON)
    assert {r["series"]: r["value"] for r in result.values} == {
        "px-a": "100",
        "px-b": "73",
        "fix": "1.25",
        "macro": "0",
    }
    assert load_rows([*reversed(rows), rows[0]], cutoff=MON) == result
    conflict = rows[0] | {"value": Decimal(101)}
    assert "px-a:ambiguous" in load_rows([*rows, conflict], cutoff=MON).exclusions
    for field in ("series_id", "source", "evidence_label"):
        with pytest.raises(ValueError):
            load_rows([*rows, rows[0] | {field: "unknown"}], cutoff=MON)
    assert rows == before


@pytest.mark.parametrize("micros,visible", [(-1, True), (0, True), (1, False)])
def test_synthetic_knowledge_boundary(micros, visible):
    row = example_rows()[0]
    row["event"]["known_at"] = datetime(2026, 3, 9, 20, tzinfo=UTC) + timedelta(
        microseconds=micros
    )
    assert bool(load_rows([row], cutoff=MON).values) == visible
