"""Analysis and highlight selection have separate contracts and no shared replies."""

import json
from copy import deepcopy
from datetime import UTC, datetime

import httpx
import pytest

from web import brief_reading, briefing_key
from web.brief_analysis import verify
from web.brief_core import GDP
from web.tests.test_briefing_ai import (  # noqa: F401
    KEY,
    desktop,
    preview_batch,
)
from web.tests.test_research_web import row

ANSWER = {
    "title": "Growth looks less secure for new entrants",
    "finding": "Expansion offers little comfort if hiring lags behind new applicants.",
    "limit": "An increase in participation could also put more people in the queue.",
    "watch": "Faster hiring with steady participation would weaken this reading.",
    "refs": ["S0"],
}
PAGE = "/api/brief-topics?country=USA"
ASK = "/api/brief-topics/analysis?country=USA&topic=growth&lang=en"


@pytest.mark.parametrize(
    "bad",
    [
        {"refs": []},
        {"refs": ["S0", "S0"]},
        {"refs": ["S2"]},
        {"refs": ["S0", "S2"]},
        {"title": "The figure is 4%"},
        {"title": "<a>Markup</a>"},
        {"watch": ""},
        {"limit": ANSWER["finding"]},
        {"status": "approved"},
        {"finding": "The rate will rise."},
        {"title": "语言混用未通过"},
        {"finding": "Buy stocks here"},
        {"watch": None},
    ],
)
def test_unverified_reading_is_discarded(bad):
    assert verify(json.dumps(ANSWER | bad), ["S0", "S1"], "en") is None


def test_opt_in_rebuilds_series_and_pins_one_interpretation(desktop):  # noqa: F811
    client, store, ai, supplier = desktop
    store.batch.rows = [
        {**row(GDP, yr, v, vintage="2026-01-21"), "evidence_label": "real"}
        for yr, v in ((2024, 2.5), (2025, 2.0))
    ]
    store.batch.retrieved = datetime.now(UTC).isoformat()
    briefing_key.save_key(ai.key_file, KEY)
    overview = client.get(PAGE).json()
    assert overview["can_interpret"]
    note = overview["topics"][1]["growth"]
    assert "reading" not in note
    headers = {
        "X-MacroPulse-Intent": "interpret-once",
        "X-MacroPulse-Report": note["input_id"],
    }
    assert client.get(ASK).status_code == 405
    assert client.post(ASK).status_code == 403
    assert client.post(ASK + "&prompt=hi", headers=headers).status_code == 403
    assert client.post(ASK, headers=headers, content=b"anything").status_code == 403
    assert (
        client.post(ASK.replace("growth", "prices"), headers=headers).status_code == 422
    )
    assert (
        client.post(ASK.replace("growth", "population"), headers=headers).status_code
        == 409
    )
    assert (
        client.post(
            ASK, headers=headers | {"X-MacroPulse-Batch": "saved.x"}
        ).status_code
        == 403
    )
    store.batch.frozen = True
    assert client.post(ASK, headers=headers).status_code == 403
    assert "can_interpret" not in client.get(PAGE).json()
    store.batch.frozen = False
    fresh = store.batch.retrieved
    store.batch.retrieved = "2025-12-21T00:00:00Z"
    assert client.post(ASK, headers=headers).status_code == 409
    store.batch.retrieved = fresh
    supplier.assert_not_called()
    supplier.return_value = httpx.Response(
        200, json={"choices": [{"message": {"content": json.dumps(ANSWER)}}]}
    )
    result = client.post(ASK, headers=headers).json()
    assert result["input_id"] == note["input_id"]
    assert result["ai"]["reading"]["title"] == ANSWER["title"]
    assert result["ai"]["refs"] == [0]
    assert client.post(ASK, headers=headers).json() == result
    supplier.assert_called_once()
    body = json.loads(supplier.call_args.args[0].content)
    system, prompt = body["messages"]
    assert "rival explanation" in system["content"]
    sent = json.loads(prompt["content"])
    assert set(sent) == {"language", "country", "topic", "series"}
    assert sent["series"][0]["values"] == note["series"][0]["points"]
    assert all(
        set(s) == {"id", "name", "unit", "calendar", "values"} for s in sent["series"]
    )
    assert note["input_id"] not in prompt["content"]


def test_only_matching_citations_can_reuse_a_reading():
    rows = [{"metric": "gdp_real_growth", "points": [["2024", 1.5], ["2025", 1.4]]}]
    ref = brief_reading.identity("USA", "growth", "x", [rows, rows])
    book = {"USA": {"growth": {"zh": {}, "en": ANSWER, "input_id": ref}}}
    for iso, batch, change in [
        ("USA", "x", False),
        ("USA", "y", False),
        ("USA", "x", True),
        ("GBR", "x", False),
    ]:
        topics = [{"growth": {"series": deepcopy(rows)}} for _ in range(2)]
        if change:
            topics[0]["growth"]["series"][0]["points"][0][1] += 1
        brief_reading.enrich(topics, iso, batch, book=book)
        assert ("reading" in topics[1]["growth"]) == (
            iso == "USA" and batch == "x" and not change
        )
        assert "comparison" not in topics[1]["growth"]
