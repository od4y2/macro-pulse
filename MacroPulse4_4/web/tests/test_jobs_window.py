"""Compare the opt-in local shortcut with the single-year API, without a server."""

from types import SimpleNamespace

import pytest
from starlette.datastructures import Headers

from web import labor, server
from web.tests.test_labor_web import batch


def local(data, *, saved=False, requested=True, public=False, pin=None):
    warning = "saved" if saved else ""
    store = SimpleNamespace(batch=data, warning=warning, read=lambda: (data, warning))
    req = server.WorkspaceRequest()
    req.server = SimpleNamespace(store=store)
    headers = {"X-MacroPulse-Batch": pin or (("saved." if saved else "") + data.batch_id)}
    if requested:
        headers["X-MacroPulse-Jobs"] = "adjacent"
    req.headers = Headers(headers)
    replies = []
    req.reply = lambda status, body, **_: replies.append((status, body))
    req.read_view("/api/labor", {"country": "CHN", "year": "2025"}, None, not public)
    return replies[0]


def test_jobs_window_only_for_confirmed_frozen_home_requests():
    data = batch()
    single = labor.handle(data, {"country": "CHN", "year": "2025"})
    assert local(data) == (200, single)
    data.frozen = True
    assert local(data, saved=True) == local(data, public=True) == local(data, requested=False) == (200, single)
    assert local(data, pin="wrong")[0] == 409
    status, result = local(data)
    entries = result.pop("adjacent")
    assert status == 200 and result == single
    assert all(e["issues"] and "inputs" not in e for e in entries)


@pytest.mark.parametrize(("year", "neighbors"), [(1801, [1802]), (2025, [2024, 2026]), (2200, [2199])])
def test_jobs_window_uses_the_normal_audit_in_either_direction(year, neighbors):
    data = batch()
    data.frozen = True
    data.rows.extend(
        {**r, "period": f"{end}-01-01", "value": r["value"] + 2}
        for end in (2023, 2026)
        for r in (data.rows[0], data.rows[2])
    )
    result = labor.handle(data, {"country":"CHN", "year":str(year)}, adjacent=True)
    assert result["adjacent"] == [
        labor.handle(data, {"country":"CHN", "year":str(end)}) for end in neighbors
    ]


def test_jobs_window_discards_result_if_batch_rotates_while_building(monkeypatch):
    data = batch()
    data.frozen = True
    store = SimpleNamespace(batch=data, warning="", read=lambda: (data, ""))
    original = labor._result

    def rotate(*args):
        store.batch = batch()
        return original(*args)

    monkeypatch.setattr(labor, "_result", rotate)
    status, result = server.dispatch(store, "labor", {"country":"CHN", "year":"2025"}, data.batch_id, True)
    assert status == 409 and "adjacent" not in result
