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
