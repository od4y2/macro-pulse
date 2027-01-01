"""Isolated desktop briefing tests. All credentials, observations and HTTP are fixtures."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from macropulse.briefing.llm import HttpLlmSource
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.testclient import TestClient
from web import briefing_ai, briefing_key
from web.combined import LocalOrigin, workspace
from web.tests import test_dailybrief_web

preview_batch = test_dailybrief_web.batch

ORIGIN = "http://127.0.0.1:5190"
PREVIEW = "/api/briefing?country=USA"
GENERATE = "/api/briefing/ai?country=USA"
KEY = "sk-" + "example" * 4
WORKSPACE_KEY = "sk-ws-H." + "test_example-9" * 4 + ".another-segment"
REF = "[change:gdp_real_growth]"
VALID = f"## Overview\n{REF}\n## Statements\n{REF}"


def test_key_is_private_and_rejects_plan_or_mixed_settings(tmp_path):
    path = tmp_path / "private"
    briefing_key.save_key(path, KEY)
    assert path.stat().st_mode & 0o777 == 0o600
    for bad in ("", "sk-sp-" + "x" * 24, KEY + "\nEXTRA=1"):
        with pytest.raises(ValueError):
            briefing_key.save_key(path, bad)
    assert briefing_key.load_key(path) == KEY
    path.chmod(0o644)
    with pytest.raises(ValueError):
        briefing_key.load_key(path)
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(OSError):
        briefing_key.load_key(link)


def test_setup_retries_without_echo_and_preserves_workspace_key(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "private"
    monkeypatch.setattr(briefing_key, "KEY_FILE", path)
    monkeypatch.setattr(briefing_key.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    attempts = [
        "sk-sp-" + "fake" * 7,
        "~/Developer/macro-pulse/Configure-Briefing.command",
        "sk-ws-H.secret****masked",
        "skws",
        WORKSPACE_KEY,
    ]
    monkeypatch.setattr(briefing_key.getpass, "getpass", Mock(side_effect=attempts))
    assert briefing_key.main() == 0
    out = capsys.readouterr().out
    for hint in ("编程套餐密钥", "启动命令", "已被遮挡", "以 sk- 开头", "已保存"):
        assert hint in out
    assert all(value not in out for value in attempts)
    assert briefing_key.load_key(path) == WORKSPACE_KEY


@pytest.fixture
def desktop(preview_batch, monkeypatch, tmp_path):
    # The old developer key and arbitrary base URL must be ignored.
    monkeypatch.setenv("LLM_API_KEY", "sk-sp-" + "x" * 32)
    monkeypatch.setenv("LLM_BASE_URL", "https://untrusted.invalid")
    path = tmp_path / "dedicated"
    ai = briefing_ai.BriefingAI(path)
    store = SimpleNamespace(batch=preview_batch, warning="")
    store.read = lambda: (store.batch, store.warning)
    app = Starlette(routes=[Route("/{path:path}", workspace, methods=["GET", "POST"])])
    app.add_middleware(LocalOrigin, port=5190)
    app.state.workspace = SimpleNamespace(server_port=5190, store=store, briefing_ai=ai)
    supplier = Mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": VALID}}]}
        )
    )
    monkeypatch.setattr(
        briefing_ai,
        "HttpLlmSource",
        lambda settings: HttpLlmSource(
            settings, transport=httpx.MockTransport(supplier)
        ),
    )
    with TestClient(
        app,
        base_url=ORIGIN,
        headers={
            "Origin": ORIGIN,
            "Sec-Fetch-Site": "same-origin",
            "X-MacroPulse-Intent": "preview",
            "X-MacroPulse-Batch": preview_batch.batch_id,
        },
    ) as client:
        yield client, store, ai, supplier


def authorize(client):
    preview = client.post(PREVIEW).json()
    audit = json.loads(preview["evidence"])
    client.headers.update(
        {
            "X-MacroPulse-Intent": "generate-once",
            "X-MacroPulse-Report": audit["report_id"],
        }
    )
    return audit


@pytest.mark.parametrize("key", [KEY, WORKSPACE_KEY])
def test_only_explicit_request_uses_provider(desktop, key):
    client, _, ai, supplier = desktop
    assert client.post(PREVIEW).json()["ai"]["state"] == "unconfigured"
    ai.key_file.write_text(briefing_key.FIELD + "sk-sp-" + "x" * 32)
    ai.key_file.chmod(0o600)
    assert client.post(PREVIEW).json()["ai"]["state"] == "invalid"
    briefing_key.save_key(ai.key_file, key)
    assert client.post(PREVIEW).json()["ai"] == {"state": "ready"}
    audit = authorize(client)
    supplier.assert_not_called()
    with ai._lock:
        assert client.post(GENERATE).json()["ai"]["state"] == "busy"
    supplier.assert_not_called()
    result = client.post(GENERATE)
    assert key not in result.text
    focus = next(c["claim_id"] for c in audit["claims"] if "difference" in c)
    assert result.json()["ai"] == {"state": "completed", "focus": [focus]}
    assert client.post(GENERATE).json() == result.json()
    preview = client.post(PREVIEW, headers={"X-MacroPulse-Intent": "preview"}).json()
    assert preview["ai"] == result.json()["ai"]
    assert json.loads(preview["evidence"]) == audit
    supplier.assert_called_once()
    request = supplier.call_args.args[0]
    assert (
        str(request.url)
        == "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
    )
    assert request.headers["Authorization"] == f"Bearer {key}"
    body = json.loads(request.content)
    assert body["model"] == "qwen4-max" and body["enable_thinking"] is False
    assert body["max_completion_tokens"] == 256
    assert REF in body["messages"][1]["content"]
    for value in (key, "sk-sp-", "JPN", "75.3", "observation_id", "report_id"):
        assert value not in request.content.decode()


def test_reject_unbound_or_stale_requests(desktop):
    client, store, ai, supplier = desktop
    briefing_key.save_key(ai.key_file, KEY)
    assert client.get(GENERATE).status_code == 405
    assert client.post(GENERATE).status_code == 403
    authorize(client)
    assert client.post(GENERATE, content=b"custom prompt").status_code == 403
    assert client.post(GENERATE + "&prompt=x").status_code == 403
    for name, value in (
        ("Origin", "http://untrusted.invalid"),
        ("Sec-Fetch-Site", "same-site"),
        ("X-MacroPulse-Intent", "preview"),
        ("X-MacroPulse-Batch", "stale"),
        ("X-MacroPulse-Report", "other"),
    ):
        assert client.post(GENERATE, headers={name: value}).status_code in (403, 409)
    assert client.post(GENERATE.replace("USA", "JPN")).status_code == 409
    store.warning = "stale"
    assert client.post(GENERATE).status_code == 409
    supplier.assert_not_called()


@pytest.mark.parametrize("reason", ["auth", "timeout", "validation", "provider"])
def test_no_reply_leak_or_automatic_retry(desktop, reason):
    client, _, ai, supplier = desktop
    briefing_key.save_key(ai.key_file, KEY)
    authorize(client)
    if reason == "auth":
        supplier.return_value = httpx.Response(401, text=KEY)
    elif reason == "timeout":
        supplier.side_effect = httpx.ReadTimeout(KEY)
    elif reason == "provider":
        supplier.return_value = httpx.Response(500, text=KEY)
    else:
        supplier.return_value = httpx.Response(
            200, json={"choices": [{"message": {"content": VALID + "\n" + KEY}}]}
        )
    for _ in range(2):
        result = client.post(GENERATE)
        assert result.json()["ai"] == {"state": "failed", "reason": reason}
        assert KEY not in result.text
    supplier.assert_called_once()


@pytest.mark.parametrize(
    "first,second",
    [
        ("abc", "abc"),
        ("abcd", "abcd"),
        ("ab", "ba"),
        ("ab", "a"),
        ("a", ""),
        ("", "a"),
        ("aa", "aa"),
        ("e", "e"),
        ("a", "a!"),
    ],
)
def test_focus_contract(first, second):
    claims = [{"indicator": i, "claim_id": i, "claim": i} for i in "abcd"]

    def lines(ids):
        return "\n".join(f"[level:{i}]" if i != "!" else "extra" for i in ids)

    source = Mock()
    source.generate.return_value = (
        f"## Overview\n{lines(first)}\n## Statements\n{lines(second)}"
    )
    result = briefing_ai._select({"country": "USA", "claims": claims}, source)
    if first == second == "abc":
        assert result == {"state": "completed", "focus": list(first)}
    else:
        assert result == {"state": "failed", "reason": "validation"}


def test_batch_removed_during_generation_discards_response(desktop, monkeypatch):
    client, store, ai, supplier = desktop
    authorize(client)

    def rotate(*args, **kwargs):
        store.batch = None
        return {"state": "completed"}

    monkeypatch.setattr(ai, "status", rotate)
    response = client.post(GENERATE)
    assert response.status_code == 409 and response.json() == {}
    supplier.assert_not_called()
