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
    data = {"economies": ["经济体"] * 200, "batch_id": "b" * 64, "cached": False}
    monkeypatch.setattr(server, "dispatch", lambda *_: (200, data))
    response = client.get(
        "/api/overview?metric=gdp_real_growth",
        headers=[("Accept-Encoding", value) for value in accept],
    )
    assert response.headers["X-MacroPulse-Batch"] == data["batch_id"]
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


def test_compressed_shell_stays_fresh_and_preserves_the_script_policy(client, tmp_path):
    for color in ("navy", "teal"):
        body = ("<style>" + f".label{{color:{color}}}" * 120 + "</style>").encode()
        (tmp_path / "index.html").write_bytes(body)
        response = client.get("/", headers={"Accept-Encoding": "gzip"})
        assert response.content == body
        assert response.headers["Content-Encoding"] == "gzip"
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["Content-Security-Policy"].startswith("default-src 'self';")
    for name in ("preact", "csv", "other"):
        path = f"assets/{name}-license.txt"
        (tmp_path / path).write_text("license")
        assert client.get("/" + path).status_code == (404 if name == "other" else 200)


def test_browser_reuses_only_versioned_workspace_code(client, tmp_path):
    versioned = ["assets/Compare-a1B_2345.js", "assets/style-aA_1234-.css"]
    for path in [*versioned, "index.html", "assets/main.js", "assets/styles.css"]:
        (tmp_path / path).write_bytes(b"x" * 1024)
        response = client.get("/" + path)
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == (
            "private, max-age=86400, immutable" if path in versioned else "no-store"
        )
    rejected = client.get("/" + versioned[0], headers={"Accept-Encoding": "*;q=0"})
    assert rejected.status_code == 406
    assert rejected.headers["Cache-Control"] == "no-store"


def test_frozen_overview_is_keyed_by_bytes_not_metric_or_batch(client):
    data = {"series": [1] * 2000}
    batch = SimpleNamespace(
        frozen=True,
        overview=lambda metric, warning: {
            **data,
            "frozen": True,
            "batch_id": "a" * 64,
            "cached": False,
        },
    )
    client.app.state.workspace.store = SimpleNamespace(
        batch=batch, read=lambda refresh: (batch, "")
    )
    client.headers["Accept-Encoding"] = "gzip"
    url = "/api/overview?metric=gdp_real_growth"
    first = client.get(url)
    hits = server._compressed_public_bytes.cache_info().hits
    assert client.get(url).content == first.content
    assert server._compressed_public_bytes.cache_info().hits == hits + 1
    data["series"][0] = 7
    updated = client.get(url + "&refresh=1")
    assert updated.json()["series"][0] == 7
    assert updated.headers["Cache-Control"] == "no-store"
    assert updated.headers["X-MacroPulse-Batch"] == "a" * 64


@pytest.mark.parametrize("view", ["labor", "research"])
def test_frozen_study_is_compressed_after_validation_without_reuse(
    client, monkeypatch, view
):
    batch = SimpleNamespace(frozen=True, batch_id="a" * 64)
    client.app.state.workspace.store = SimpleNamespace(
        batch=batch, warning="", read=lambda: (batch, "")
    )
    data = {"points": [1] * 2000}
    monkeypatch.setitem(server.VIEWS, view, lambda *_: data)
    url = "/api/" + view
    client.headers["Accept-Encoding"] = "gzip"
    assert client.get(url).status_code == 409
    client.headers["X-MacroPulse-Batch"] = batch.batch_id
    before = server._compressed_public_bytes.cache_info()
    response = client.get(url)
    assert response.headers["Content-Encoding"] == "gzip"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json() == data
    assert server._compressed_public_bytes.cache_info() == before
    client.headers["Accept-Encoding"] = "identity"
    assert "Content-Encoding" not in client.get(url).headers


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


def test_only_the_public_csv_notice_is_exposed(client, tmp_path):
    for name in ("csv-license.txt", "other.txt"):
        (tmp_path / "assets" / name).write_text("test notice")
    assert client.get("/assets/csv-license.txt").text == "test notice"
    assert client.get("/assets/other.txt").status_code == 404


def test_ambiguous_batch_never_reaches_dispatch(client):
    headers = [("X-MacroPulse-Batch", "one"), ("x-macropulse-batch", "two")]
    assert client.get("/api/research", headers=headers).status_code == 400


def test_prepared_variant_uses_exact_public_response(client, monkeypatch):
    # No external codec needed here. This exercises the actual selector used
    # with the preview's precomputed, separately round-tripped br entries.
    data = {"series": [1] * 1200, "frozen": True, "batch_id": "b" * 64, "cached": False}
    monkeypatch.setattr(server, "dispatch", lambda *_: (200, data))
    client.app.state.workspace.brotli = {encoded(data): b"sentinel"}
    client.headers["Accept-Encoding"] = "br;q=0, gzip"
    response = client.get("/api/overview")
    assert response.headers["Content-Encoding"] == "gzip"
    assert response.json() == data
    data["series"][0] = 7
    client.headers["Accept-Encoding"] = "br, gzip"
    response = client.get("/api/overview?refresh=1")
    assert response.headers["Content-Encoding"] == "gzip"
    assert response.json() == data
