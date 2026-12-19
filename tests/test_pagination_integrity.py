"""Pagination regressions using synthetic rows and an offline HTTP transport."""

from datetime import date

import httpx
import pytest
from fastapi import Response

from macropulse.api.routes import list_metrics
from macropulse.db.models import DerivedMetric, MetricVersion
from macropulse.views.client import QueryServiceClient, QueryServiceError


def _page(rows: list, total: int | str | None = None) -> httpx.Response:
    headers = {} if total is None else {"X-Total-Count": str(total)}
    return httpx.Response(200, json=rows, headers=headers)


def _client(*pages: httpx.Response, page_size: int = 2) -> QueryServiceClient:
    replies = iter(pages)
    return QueryServiceClient(
        "http://test",
        transport=httpx.MockTransport(lambda request: next(replies)),
        page_size=page_size,
    )


USA = {"iso3": "USA"}
ZAF = {"iso3": "ZAF"}


def test_early_empty_page_fails_instead_of_returning_cached_partial_data():
    client = _client(_page([USA, ZAF], 3), _page([], 3))
    with pytest.raises(QueryServiceError, match="empty page"):
        client.countries()


@pytest.mark.parametrize("new_count", [None, 2, 4])
def test_count_must_stay_consistent(new_count):
    client = _client(_page([USA, ZAF], 3), _page([], new_count))
    with pytest.raises(QueryServiceError, match="X-Total-Count changed"):
        client.countries()


@pytest.mark.parametrize("raw", ["", "bad", "-1", "1.5", "1_000"])
def test_invalid_count_raises_service_error(raw):
    with pytest.raises(QueryServiceError, match="invalid X-Total-Count"):
        _client(_page([], raw)).countries()


@pytest.mark.parametrize(
    "page",
    [
        httpx.Response(200, content=b"malformed"),
        httpx.Response(200, json={"error": "bad page"}),
        _page([{"iso3": []}]),
        _page([USA, ZAF, {"iso3": "CHN"}], 3),
    ],
)
def test_invalid_page_raises_service_error(page):
    with pytest.raises(QueryServiceError):
        _client(page).countries()


def test_headerless_fallback_stops_at_short_page(monkeypatch):
    monkeypatch.setenv("MACROPULSE_ALLOW_LEGACY_API", "1")
    countries = [USA, ZAF, {"iso3": "CHN"}]
    client = _client(_page(countries[:2]), _page(countries[2:]))
    assert client.countries() == countries


@pytest.mark.parametrize("total", [None, 4])
def test_repeated_identity_across_pages_is_an_error_even_if_data_changed(
    total, monkeypatch
):
    monkeypatch.setenv("MACROPULSE_ALLOW_LEGACY_API", "1")
    client = _client(_page([USA, ZAF], total), _page([{**ZAF, "name": "new"}], total))
    with pytest.raises(QueryServiceError, match="duplicate"):
        client.countries()


def test_observation_identity_preserves_sources_roles_and_vintages():
    source = {"system": "synthetic", "code": "sample", "role": "primary"}
    original = {
        "indicator_id": "sample",
        "country_iso3": "USA",
        "period": "2024-01-01",
        "vintage": "2025-01-01",
        "source": source,
    }
    rows = [
        original,
        {**original, "vintage": "2025-02-01"},
        {**original, "source": {**source, "code": "other"}},
        {**original, "source": {**source, "role": "fallback"}},
    ]
    assert _client(_page(rows[:2], 4), _page(rows[2:], 4)).observations() == rows
    with pytest.raises(QueryServiceError, match="duplicate"):
        _client(_page([original, original], 2)).observations()


def test_metrics_exclude_hidden_and_versionless_before_count_and_offset(
    session, seeded
):
    for year in (2020, 2021, 2022, 2023):
        metric = DerivedMetric(
            metric_key="synthetic",
            published=year != 2020,
            country_iso3="USA",
            period=date(year, 1, 1),
            value=1,
            formula_ref="synthetic",
            inputs={},
        )
        if year != 2021:
            metric.versions.append(MetricVersion(version="v1", definition="synthetic"))
        session.add(metric)
    session.flush()

    for offset, expected in enumerate(([2022], [2023], [])):
        response = Response()
        page = list_metrics(session, response, limit=1, offset=offset)
        assert response.headers["X-Total-Count"] == "2"
        assert [row.period.year for row in page] == expected


def test_revision_drift_restarts_unbound_pages_once_and_rejects_pinned_batch():
    pins = []

    def handler(request):
        pins.append(request.headers.get("X-Dataset-Revision-Pin"))
        revision, row = next(replies)
        return httpx.Response(
            200,
            json=[row],
            headers={"X-Dataset-Revision": revision, "X-Total-Count": "2"},
        )

    replies = iter(
        [("a", USA), ("b", ZAF), ("b", {"iso3": "BRA"}), ("b", ZAF), ("c", USA)]
    )
    client = QueryServiceClient(
        "http://test", transport=httpx.MockTransport(handler), page_size=1
    )
    assert client.countries() == [{"iso3": "BRA"}, ZAF]
    with pytest.raises(QueryServiceError, match="Dataset changed"):
        client.countries()
    assert pins == [None, "a", None, "b", "b"]


def test_count_and_page_share_snapshot_across_commit(postgres_engines):
    from fastapi.testclient import TestClient
    from sqlalchemy import event, text
    from sqlalchemy.orm import sessionmaker

    from macropulse.api.main import create_app

    engine = postgres_engines["test_main"]
    client = TestClient(create_app(session_factory=sessionmaker(engine)))

    def insert_after_count(conn, cursor, statement, *_):
        if "count(" in statement and "countries" in statement:
            with engine.begin() as writer:
                writer.execute(
                    text("INSERT INTO countries VALUES ('TST','Fixture','synthetic')")
                )

    before = client.get("/health").headers["X-Dataset-Revision"]
    event.listen(engine, "after_cursor_execute", insert_after_count)
    try:
        page = client.get("/countries")
    finally:
        event.remove(engine, "after_cursor_execute", insert_after_count)
        with engine.begin() as writer:
            writer.execute(text("DELETE FROM countries WHERE iso3='TST'"))
    assert int(page.headers["X-Total-Count"]) == len(page.json()) == 0
    assert page.headers["X-Dataset-Revision"] == before
    assert (
        client.get("/countries", headers={"X-Dataset-Revision-Pin": before}).status_code
        == 409
    )
