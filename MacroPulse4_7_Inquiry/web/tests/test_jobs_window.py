"""Compare the opt-in local shortcut with the single-year API, without a server."""

from types import SimpleNamespace

import pytest
from starlette.datastructures import Headers

from web import labor, server
from web.tests.test_labor_web import batch


def local(data, *, saved=False, requested=True, public=False, pin=None, mode="adjacent"):
    warning = "saved" if saved else ""
    store = SimpleNamespace(batch=data, warning=warning, read=lambda: (data, warning))
    req = server.WorkspaceRequest()
    req.server = SimpleNamespace(store=store)
    headers = {"X-MacroPulse-Batch": pin or (("saved." if saved else "") + data.batch_id)}
    if requested:
        headers["X-MacroPulse-Jobs"] = mode
    req.headers = Headers(headers)
    replies = []
    req.reply = lambda status, body, **_: replies.append((status, body))
    req.read_view("/api/labor", {"country": "CHN", "year": "2025"}, None, not public)
    return replies[0]


def test_hosted_history_is_pinned_without_speculative_neighbors():
    data = batch()
    args = {"public": True, "mode": "history"}
    assert "timeline" not in local(data, **args)[1]
    data.frozen = True
    status, history = local(data, **args)
    assert status == 200 and "adjacent" not in history
    assert history["timeline"][9] == [2025, -1, -.5]
    assert history["levels"][10][1][0] == history["inputs"][1]["value"]
    assert local(data, pin="expired", **args)[0] == 409
    assert "timeline" not in local(data, saved=True, **args)[1]


def test_jobs_window_only_for_confirmed_frozen_home_requests():
    data = batch()
    single = labor.handle(data, {"country": "CHN", "year": "2025"})
    assert local(data) == (200, single)
    data.frozen = True
    assert local(data, saved=True) == local(data, public=True) == local(data, requested=False) == (200, single)
    assert local(data, pin="wrong")[0] == 409
    status, result = local(data)
    entries = result.pop("adjacent")
    history = result.pop("timeline")
    levels = result.pop("levels")
    assert len(levels) == 20
    assert levels[8] == [2023, "missing", "missing"]
    assert levels[10][1] == [5, "2026-03-05", "2026-03-05", "2026-03-05T09:00:00Z", "synthetic"]
    assert levels[10][2][0] == 11.5
    assert history[9] == [2025, -1, -.5]
    assert all(reason == "missing" for _, reason in history[:9] + history[10:])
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


def test_timeline_keeps_exact_signs_and_separates_invalid_intervals():
    data = batch((6, 6, 12, 11.9999999))
    data.frozen = True
    data.rows.extend(
        {**r, "period": f"{end}-01-01", "value": r["value"] + offset}
        for end in (2023, 2021, 2020)
        for r, offset in zip((data.rows[0], data.rows[2]), (1, -1), strict=True)
    )
    read = lambda: labor.handle(data, {"country":"CHN", "year":"2025"}, adjacent=True)["timeline"]
    assert read()[4:10] == [
        [2020,"missing"], [2021,0,0], [2022,"missing"], [2023,"missing"],
        [2024,-1,1], [2025,0,-.0000001]
    ]
    data.rows.append({**data.rows[4], "value": 4})
    assert read()[8] == [2024, "conflict"]


def test_separate_window_checks_and_selected_pair_admission():
    data = batch()
    data.frozen = True
    data.rows = [dict(data.rows[0], period=f"{year}-01-01", value=value, evidence_label="real")
                 for year, value in [(2022, 4.98), (2023, 4.67), (2024, 4.59)]]
    data.rows += [dict(data.rows[0], indicator_id=labor.YOUTH, period=f"{year}-01-01",
                       source={"system":"world_bank","code":"SL.UEM.1524.ZS"}, value=value)
                  for year, value in [(2022, 14.673), (2023, 15.562)]]

    def window():
        return labor.handle(data, {"country": "CHN", "year": "2023"}, adjacent=True)

    original = window()
    assert original["timeline"][9:11] == [[2023, -.31, .889], [2024, "missing"]]
    assert original["levels"][11][1][0] == 4.59
    assert original["levels"][11][2] == "missing"
    assert original["shareChecks"]["rows"] == [[2024, 65.83, 62.756, 64.91, 61.931]]
    assert original["changes"]["gap"] == 1.199
    data.rows[2]["value"] = 4.58
    assert "shareChecks" not in window()
    data.rows.append({**data.rows[0], "value": 4.97})
    invalid = window()
    assert invalid["timeline"][9] == [2023, "conflict"]
    assert invalid["levels"][9][1] == "conflict"
    assert invalid["levels"][9][2][0] == 14.673
    assert "changes" not in invalid
