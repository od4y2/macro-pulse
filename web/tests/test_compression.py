import gzip
from types import SimpleNamespace

import pytest
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.testclient import TestClient

from web import server
from web.combined import workspace
from web.dataset import encoded


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "SITE", tmp_path)
    (tmp_path / "assets").mkdir()
    app = Starlette(routes=[Route("/{path:path}", workspace, methods=["GET", "POST"])])
    app.state.workspace = SimpleNamespace(server_port=5190, store=None)
    with TestClient(app, base_url="http://127.0.0.1:5190") as client:
        client.headers.pop("Accept-Encoding", None)
        yield client


@pytest.mark.parametrize(
    "accept,expected",
    [
        ([], "identity"),
        ([""], "identity"),
        (["br, gzip, deflate"], "gzip"),
        (["br", "GZip; Q=0.7"], "gzip"),
        (["*"], "gzip"),
        (["*;q=0, gzip"], "gzip"),
        (["gzip;q=0, *"], "identity"),
        (["gzip;q=0.000"], "identity"),
        (["gzip;q=bogus"], "identity"),
        (["gzip;q=0.2, identity;q=0.5"], "identity"),
        (["gzip;q=0.3, identity;q=0"], "gzip"),
        (["br, *;q=0, identity"], "identity"),
        (["gzip;q=0, identity;q=0"], None),
        (["br, *;q=0"], None),
    ],
)
def test_overview_encoding(client, monkeypatch, accept, expected):
    data = {"economies": ["经济体"] * 200}
    monkeypatch.setattr(server, "dispatch", lambda *_: (200, data))
    response = client.get(
        "/api/overview?metric=gdp_real_growth",
        headers=[("Accept-Encoding", value) for value in accept],
    )
    assert response.headers["Vary"] == "Accept-Encoding"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.status_code == (200 if expected else 406)
    raw = encoded(data) if expected else b""
    assert response.content == raw
    if expected == "gzip":
        assert response.headers["Content-Encoding"] == "gzip"
        raw = gzip.compress(raw, compresslevel=3, mtime=0)
    else:
        assert "Content-Encoding" not in response.headers
    assert int(response.headers["Content-Length"]) == len(raw)


@pytest.mark.parametrize(
    "name,size,compressed",
    [
        ("app.js", 1001, True),
        ("app.css", 1001, True),
        ("app.js", 1000, False),
        ("logo.svg", 2000, False),
        ("font.woff2", 2000, False),
    ],
)
def test_static_assets(client, tmp_path, name, size, compressed):
    body = b"x" * size
    (tmp_path / "assets" / name).write_bytes(body)
    response = client.get(
        "/assets/" + name + "?v=1", headers={"Accept-Encoding": "gzip"}
    )
    assert response.status_code == 200
    assert response.content == body
    assert response.headers.get("Content-Encoding") == ("gzip" if compressed else None)
    assert ("Vary" in response.headers) == compressed
    assert (int(response.headers["Content-Length"]) < size) == compressed


def test_no_compression_for_errors_other_views_or_downloads(client, monkeypatch):
    client.headers["Accept-Encoding"] = "gzip"
    data = {"value": "x" * 2000}
    monkeypatch.setattr(server, "dispatch", lambda *_: (200, data))
    monkeypatch.setattr(server, "read_issue", lambda *_: data["value"])
    other = client.get("/api/research")
    preview = client.post(
        "/api/briefing",
        headers={"Origin": "http://127.0.0.1:5190", "X-MacroPulse-Intent": "preview"},
    )
    download = client.get("/api/daily/download?edition=2026-12-19-122714-40c8d6")
    assert other.content == preview.content == encoded(data)
    assert download.content == data["value"].encode()
    assert "attachment" in download.headers["Content-Disposition"]
    monkeypatch.setattr(server, "dispatch", lambda *_: (409, data))
    error = client.get("/api/overview")
    assert error.status_code == 409
    for response in (other, preview, download, error):
        assert "Content-Encoding" not in response.headers
        assert "Vary" not in response.headers
