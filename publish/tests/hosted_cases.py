"""Release-only suite, invoked by check.sh. All paid dispatches are mocked."""

import json
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
from starlette.testclient import TestClient

from publish import allowance, hosted

KEY = "sk-" + "test" * 6
HOST = "https://macro.example.org"


def test_snapshot_without_ai(monkeypatch):
    """Run directly from the upload directory, without private files or a model."""
    root = Path.cwd()
    assert Path(hosted.__file__).resolve().is_relative_to(root)
    batch = json.loads((root / "web/.cache/batch.json").read_bytes())["batch_id"]
    release = (root / "web/.cache/release").read_text().strip()
    monkeypatch.setenv("MP_PUBLIC_HOST", HOST[8:])
    monkeypatch.setenv("MP_ENABLE_AI", "0")
    monkeypatch.delenv("RAILWAY_PUBLIC_DOMAIN", raising=False)
    monkeypatch.delenv("MACROPULSE_BRIEFING_API_KEY", raising=False)
    headers = {"Origin": HOST, "Sec-Fetch-Site": "same-origin"}
    with TestClient(hosted.hosted(5488), base_url=HOST, headers=headers) as client:
        assert client.get("/ready").json() == {
            "status": "ok",
            "mode": "snapshot",
            "ai": False,
            "batch": batch[:12],
            "release": release,
        }
        page = client.get("/")
        assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', page.text)
        assert any(path.endswith(".js") for path in assets)
        for asset in assets:
            assert (
                client.get(asset).content
                == (root / "web/.cache/site" / asset[1:]).read_bytes()
            )
        assert client.get("/api/overview").json()["batch_id"] == batch
        client.headers["X-MacroPulse-Batch"] = batch
        brief = client.post(
            "/api/briefing?country=USA", headers={"X-MacroPulse-Intent": "preview"}
        ).json()
        assert brief["available"] and brief["batch"] == batch and "ai" not in brief
        topics = client.get("/api/brief-topics?country=CHN").json()
        assert [len(t) for t in topics["topics"]] == [8, 8]
        assert not topics.get("can_interpret")


def test_global_allowance_across_workers_failures_and_restarts(tmp_path, monkeypatch):
    db = tmp_path / "ledger"
    clients = [allowance.PublicAI(db, KEY) for _ in range(3)]
    answer = {"state": "completed", "focus": ["ok"]}
    calls = Mock(return_value=answer)
    monkeypatch.setattr(allowance.PublicAI, "_request", calls)

    def ask(i):
        return clients[i % 3].status(
            {"report_id": str(i), "country": str(i)},
            generate=True,
            analysis={"country": str(i)} if i % 2 else None,
        )

    assert clients[0].status({"report_id": "0", "country": "0"}) == {"state": "ready"}
    calls.assert_not_called()
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(ask, [0, 0, 0, 0, 0, 0] + list(range(1, 21))))
    assert all(result["state"] in {"completed", "limit", "busy"} for result in results)
    assert calls.call_count == 10
    assert sum(r["state"] == "limit" for r in results) == 11
    rebooted = allowance.PublicAI(db, KEY)
    assert rebooted.status({"report_id": "0", "country": "0"}, generate=True) == answer
    assert rebooted.status({"report_id": "new", "country": "new"}, generate=True) == {
        "state": "limit"
    }
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE requests SET day='2001-01-01'")
    assert ask(0) == answer
    calls.side_effect = RuntimeError(KEY)
    assert ask(30) == allowance.FAILED
    assert ask(30) == allowance.FAILED
    assert calls.call_count == 11
    db.rename(tmp_path / "missing")
    assert ask(31) == allowance.FAILED
    assert calls.call_count == 11


def test_all_ten_economies_have_a_slot(tmp_path, monkeypatch):
    db = tmp_path / "ledger"
    client = allowance.PublicAI(db, KEY)
    calls = Mock(return_value={"state": "completed", "focus": ["verified"]})
    monkeypatch.setattr(allowance.PublicAI, "_request", calls)
    countries = ["CHN", "USA", "JPN", "DEU", "GBR", "BRA", "KOR", "IND", "MEX", "ZAF"]
    first = {"report_id": "feature", "country": "CHN"}
    assert client.status(first, generate=True)["state"] == "completed"
    assert client.status(
        {"report_id": "topic"}, generate=True, analysis={"country": "CHN"}
    ) == {"state": "limit"}
    for iso in countries[1:]:
        assert (
            client.status({"report_id": iso}, generate=True, analysis={"country": iso})[
                "state"
            ]
            == "completed"
        )
    assert calls.call_count == 10
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE requests SET day='2001-01-01'")
        conn.execute("UPDATE economies SET day='2001-01-01'")
    assert client.status(first, generate=True)["state"] == "completed"
    assert (
        client.status(
            {"report_id": "topic"}, generate=True, analysis={"country": "CHN"}
        )["state"]
        == "completed"
    )
    assert calls.call_count == 11


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("site")
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("MP_PUBLIC_HOST", HOST[8:])
    monkeypatch.delenv("RAILWAY_PUBLIC_DOMAIN", raising=False)
    monkeypatch.delenv("MP_ENABLE_AI", raising=False)
    monkeypatch.delenv("MACROPULSE_BRIEFING_API_KEY", raising=False)
    app = hosted.hosted(5488)
    app.state.workspace.briefing_ai = allowance.PublicAI(tmp_path / "ledger", KEY)
    with TestClient(
        app, base_url=HOST, headers={"Origin": HOST, "Sec-Fetch-Site": "same-origin"}
    ) as client:
        yield client
    monkeypatch.undo()


def test_railway_domain_and_asset_cache(site, monkeypatch):
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", "production.example.org")
    monkeypatch.setenv("MP_PUBLIC_HOST", "undefined")
    assert hosted.host_name() == "production.example.org"
    assert hosted.is_mounted(Path("/"))
    page = site.get("/")
    assert page.headers["cache-control"] == "no-store"
    asset = re.search(r'src="(/assets/index-[\w-]+\.js)"', page.text)[1]
    assert "immutable" in site.get(asset).headers["cache-control"]
    batch = site.get("/api/overview").json()["batch_id"]
    study = site.get("/api/research?country=USA", headers={"X-MacroPulse-Batch": batch})
    assert study.headers["content-encoding"] == "gzip"
    assert study.headers["cache-control"] == "no-store" and study.json()["fit"]["n"] > 1


def test_public_routes_and_consent(site):
    assert site.get("/ready").json()["mode"] == "snapshot"
    assert site.get("/frozen/observations").status_code == 404
    assert site.get("/", headers={"host": "wrong.invalid"}).status_code == 403
    assert (
        site.get("/classic/", headers={"Origin": "https://wrong.invalid"}).status_code
        == 403
    )
    assert site.get("/").headers["referrer-policy"] == "no-referrer"
    batch = site.get("/api/overview").json()["batch_id"]
    headers = {"X-MacroPulse-Batch": batch, "X-MacroPulse-Intent": "calculate"}
    payload = {
        "csv": "iso,year,frequency,unit,wage,cpi,jobs\nSYN,2020,annual,%,5,3,1",
        "x": "wage",
        "y": "real",
        "z": "jobs",
        "lag": 0,
        "window": 3,
        "start": 2020,
        "end": 2020,
        "change": False,
    }
    assert site.post("/api/personal", headers=headers, json=payload).status_code == 403
    headers["X-MacroPulse-Processing"] = "memory-only"
    result = site.post("/api/personal", headers=headers, json=payload)
    assert result.json()["data"]["2020"]["real"] == pytest.approx(
        100 * (1.05 / 1.03 - 1)
    )
    assert site.get("/api/daily").status_code == 200
    assert (
        site.get(
            "/api/research?country=USA", headers={"X-MacroPulse-Batch": batch}
        ).json()["fit"]["n"]
        > 1
    )


def test_public_ai_is_click_only_and_bound_to_approved_snapshot(site, monkeypatch):
    from web.tests.test_brief_analysis import ANSWER

    from web.tests.test_briefing_ai import VALID

    calls = []

    def mock(self, request):
        calls.append(request)
        content = json.loads(request.content)["messages"][1]["content"]
        answer = json.dumps(ANSWER) if content.startswith("{") else VALID
        return httpx.Response(200, json={"choices": [{"message": {"content": answer}}]})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", mock)
    batch = site.get("/api/overview").json()["batch_id"]
    site.headers["X-MacroPulse-Batch"] = batch
    preview = site.post(
        "/api/briefing?country=USA", headers={"X-MacroPulse-Intent": "preview"}
    ).json()
    assert preview["ai"]["state"] == "ready"
    topics = site.get("/api/brief-topics?country=CHN").json()
    assert topics["can_interpret"] and not calls
    for intent, path, ref in [
        (
            "generate-once",
            "/api/briefing/ai?country=USA",
            json.loads(preview["evidence"])["report_id"],
        ),
        (
            "interpret-once",
            "/api/brief-topics/analysis?country=CHN&topic=growth&lang=en",
            topics["topics"][1]["growth"]["input_id"],
        ),
    ]:
        headers = {"X-MacroPulse-Intent": intent, "X-MacroPulse-Report": ref}
        assert site.post(path + "&prompt=custom", headers=headers).status_code == 403
        assert (
            site.post(
                path, headers=headers | {"Origin": "https://wrong.invalid"}
            ).status_code
            == 403
        )
        assert (
            site.post(
                path, headers=headers | {"X-MacroPulse-Report": "other"}
            ).status_code
            == 409
        )
        r = site.post(path, headers=headers)
        assert (
            r.status_code == 200
            and KEY not in r.text
            and r.json()["ai"]["state"] == "completed"
        )
        assert site.post(path, headers=headers).json() == r.json()
    assert len(calls) == 2 and all(
        c.url.host == "dashscope.aliyuncs.com" for c in calls
    )
    assert all(
        KEY not in c.content.decode() and "custom" not in c.content.decode()
        for c in calls
    )


def test_repeated_request_headers_do_not_reach_the_workspace(site):
    for name, value in (("Sec-Fetch-Site", "same-origin"), ("X-MacroPulse-Batch", "a")):
        headers = [(name, value), (name.lower(), "other")]
        assert site.get("/api/health", headers=headers).status_code == 400
    headers = [("X-MacroPulse-Intent", "review"), ("X-MacroPulse-Intent", "calculate")]
    assert site.post("/api/review", headers=headers).status_code == 400


def test_review_slot_survives_rollover_and_releases_on_error(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    from starlette.responses import Response

    clock = Mock(return_value=60)
    monkeypatch.setattr(hosted, "time", SimpleNamespace(monotonic=clock))
    statuses = []

    async def send(message):
        if message["type"] == "http.response.start":
            statuses.append(message["status"])

    async def exercise():
        started = asyncio.Event()
        finish = asyncio.Event()

        async def app(scope, receive, send):
            if not scope.get("wait"):
                return await Response(status_code=204)(scope, receive, send)
            started.set()
            await finish.wait()
            raise RuntimeError("interrupted review")

        gate = hosted.PublicOrigin(app, port=5488, origin=HOST)
        request = {
            "type": "http",
            "method": "POST",
            "path": "/api/review",
            "headers": [
                (b"host", HOST[8:].encode()),
                (b"origin", HOST.encode()),
                (b"x-macropulse-processing", b"memory-only"),
            ],
        }
        first = asyncio.create_task(gate({**request, "wait": True}, None, send))
        await asyncio.wait_for(started.wait(), timeout=2)
        clock.return_value = 120
        await gate(request, None, send)
        finish.set()
        with pytest.raises(RuntimeError, match="interrupted review"):
            await first
        await gate(request, None, send)
        assert statuses == [429, 204]
        assert gate.active["review"] == 0
        assert gate.calls["review"] == 1

    asyncio.run(exercise())
