import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from web.combined import LocalOrigin
from web.dataset import DatasetRevisionConflict, LegacyRevisionUnavailable, load


def test_classic_and_upload_boundary():
    async def forbidden(*args):
        pytest.fail("unexpected request passed to mounted service")

    client = TestClient(LocalOrigin(forbidden, 5190), base_url="http://127.0.0.1:5190")
    for headers in [
        {"Host": "other.invalid"},
        {"Origin": "http://127.0.0.1:5188"},
        {"Sec-Fetch-Site": "cross-site"},
    ]:
        assert client.get("/classic/", headers=headers).status_code == 403
        assert client.post("/api/review", headers=headers).status_code == 403
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect(
                "ws://127.0.0.1:5190/classic/_stcore/stream", headers=headers
            ),
        ):
            pytest.fail("unexpected connection")


def test_strict_legacy():
    from unittest.mock import Mock

    client = Mock(legacy_allowed=False)
    client.health.return_value = {"status": "ok"}
    client.dataset_revision.side_effect = LegacyRevisionUnavailable()
    with pytest.raises(DatasetRevisionConflict):
        load(client)
    client.observations.assert_not_called()


@pytest.mark.parametrize(
    ("lengths", "parts", "expected"),
    [
        (["1", "3"], [], 400),
        (["11"], [], 413),
        (["3"], [b"AB", b"CD"], 400),
        (["3"], [b"AB", None], 400),
        (["3"], [b"AB", b"C", b""], b"ABC"),
    ],
)
def test_upload_stops_at_first_invalid_chunk(lengths, parts, expected):
    import asyncio

    from starlette.requests import Request
    from web.combined import _upload

    async def receive():
        # Any extra read after rejection would exhaust this synthetic stream.
        part = parts.pop(0)
        if part is None:
            return {"type": "http.disconnect"}
        return {"type": "http.request", "body": part, "more_body": bool(part)}

    headers = [(b"content-length", value.encode()) for value in lengths]
    request = Request({"type": "http", "headers": headers}, receive)
    result = asyncio.run(_upload(request, 10))
    assert not parts
    if isinstance(expected, int):
        assert result.status_code == expected
    else:
        assert result == expected
