from unittest.mock import Mock

import httpx
import pytest

from web.dataset import (
    DatasetRevisionConflict,
    LegacyRevisionUnavailable,
    QueryServiceClient,
    QueryServiceError,
    Store,
)
from web.server import dispatch
from web.tests.test_snapshot import sample


def test_store(client, tmp_path):
    path = tmp_path / "saved"
    store = Store(path, client)
    data, warning = store.read()
    assert not warning and data.revision == "fixture:1"
    assert client.observations.call_args.kwargs == {"revision": "fixture:1"}
    assert (
        data.overview("gdp_real_growth")["economies"][1]["cards"][0]["points"][1][
            "change"
        ]["change_display"]
        == "-1 pp"
    )
    assert store.read()[0] is data
    assert client.observations.call_count == 1
    store.expires = 0
    client.dataset_revision.side_effect = LegacyRevisionUnavailable()
    old, warning = store.read()
    assert old is data and "conflict" in warning
    client.health.side_effect = QueryServiceError("offline")
    copy, warning = Store(path, client).read()
    assert warning and copy.batch_id == data.batch_id
    assert dispatch(store, "overview", {}, "")[1]["cached"]
    path.write_text("{}")
    with pytest.raises(QueryServiceError):
        Store(path, client).read()


def test_conflicting_refresh_or_missing_source(client, tmp_path):
    store = Store(tmp_path / "cache", client)
    client.dataset_revision.side_effect = [
        {"revision": "fixture:1"},
        {"revision": "fixture:2"},
    ]
    with pytest.raises(DatasetRevisionConflict):
        store.read()
    client.dataset_revision.side_effect = None
    client.observations.return_value = [{**sample("USA", 2021, 1), "source": {}}]
    with pytest.raises(ValueError):
        store.read()
    assert not store.path.exists()


@pytest.mark.parametrize("rotation", ["other-tab", "expired", "other-instance"])
def test_old_batch_requires_one_new_overview(client, tmp_path, monkeypatch, rotation):
    """A clock jump and a second tab must have the same read-only outcome."""
    from web import dataset, server

    clock = Mock(return_value=1.0)
    monkeypatch.setattr(dataset, "time", Mock(monotonic=clock))
    handler = Mock(return_value={"available": True})
    monkeypatch.setitem(server.VIEWS, "country", handler)
    store = Store(tmp_path / "original", client)
    original = store.read()[0]
    clock.return_value += 1
    client.dataset_revision.return_value = {"revision": "fixture:2"}
    if rotation == "expired":
        clock.return_value += dataset.TTL
    elif rotation == "other-instance":
        store = Store(tmp_path / "another", client)
    else:
        store.read(refresh=True)
    assert dispatch(store, "country", {}, original.batch_id)[0] == 409
    handler.assert_not_called()
    overview = dispatch(store, "overview", {}, None)[1]
    assert overview["revision"] == "fixture:2" and not overview["cached"]
    assert dispatch(store, "country", {}, overview["batch_id"])[0] == 200
    handler.assert_called_once()
    assert client.observations.call_count == 2


def test_duplicate_page():
    def repeat(req):
        return httpx.Response(
            200,
            json=[{"iso3": "USA", "name": "United States"}],
            headers={"X-Total-Count": "2"},
        )

    with pytest.raises(QueryServiceError):
        QueryServiceClient(
            transport=httpx.MockTransport(repeat), page_size=1
        ).countries()


def test_token_guard(client, tmp_path, monkeypatch):
    from web import server

    handler = Mock(return_value={"ok": True})
    monkeypatch.setitem(server.VIEWS, "briefing", handler)
    store = Store(tmp_path / "saved", client)
    data, _ = store.read()
    assert dispatch(store, "briefing", {}, "stale")[0] == 409
    handler.assert_not_called()
    assert dispatch(store, "briefing", {}, data.batch_id)[0] == 200
    client.health.side_effect = QueryServiceError("offline")
    store.expires = 0
    assert dispatch(store, "briefing", {}, data.batch_id)[0] == 409
    handler.assert_called_once()


pytest_plugins = ["web.tests.test_snapshot"]


def test_degradation_requires_acknowledged_warning(client, tmp_path, monkeypatch):
    from web import server

    handler = Mock(return_value={"available": True})
    monkeypatch.setitem(server.VIEWS, "country", handler)
    store = Store(tmp_path / "saved", client)
    data, _ = store.read()
    store.expires = 0
    client.health.side_effect = QueryServiceError("offline")
    assert dispatch(store, "country", {}, data.batch_id)[0] == 409
    handler.assert_not_called()
    overview = dispatch(store, "overview", {}, None)[1]
    assert overview["cached"] and overview["warning"]
    key = "saved." + data.batch_id
    assert dispatch(store, "country", {}, key)[0] == 200
    assert dispatch(store, "briefing", {}, key)[0] == 409


def test_local_paging_closes_one_connection_and_keeps_revision_checks(monkeypatch):
    from macropulse.views import client as wire

    real_client = httpx.Client
    sessions, offsets = [], []
    conflict = False

    def page(req):
        offset = int(req.url.params["offset"])
        offsets.append(offset)
        assert req.headers["X-Dataset-Revision-Pin"] == "fixture:1"
        return httpx.Response(
            200,
            json=[{"iso3": ["USA", "CHN"][offset]}],
            headers={
                "X-Dataset-Revision": "fixture:2" if conflict and offset else "fixture:1",
                "X-Total-Count": "2",
            },
        )

    def create(**kwargs):
        assert kwargs["trust_env"] is False
        session = real_client(transport=httpx.MockTransport(page), **kwargs)
        sessions.append(session)
        return session

    monkeypatch.setattr(wire.httpx, "Client", create)
    client = QueryServiceClient(page_size=1)
    assert len(client.countries(revision="fixture:1")) == 2
    assert len(sessions) == 1 and sessions[0].is_closed
    conflict = True
    with pytest.raises(DatasetRevisionConflict):
        client.countries(revision="fixture:1")
    assert offsets == [0, 1, 0, 1]
    assert len(sessions) == 2 and sessions[1].is_closed


@pytest.mark.parametrize("values", [[3, 2, None], [3, None, 1], [None, None, None]])
def test_summary_retains_gaps_and_missing_reasons(client, tmp_path, values):
    from web.dataset import summary

    rows = [
        {**sample("USA", 2020 + i, value), "missing_reason": "gap" if value is None else None}
        for i, value in enumerate(values)
    ]
    client.observations.return_value = list(reversed(rows))
    if not any(values):
        client.observations.return_value.append(sample("BRA", 2020, 1))
    batch, _ = Store(tmp_path / "test", client).read()
    target = next(e for e in batch.economies if e["iso"] == "USA")["cards"][0]
    expected = summary(rows, batch.meta["gdp_real_growth"])
    assert {k: target[k] for k in expected} == expected
    assert [p["value"] for p in target["points"]] == values
