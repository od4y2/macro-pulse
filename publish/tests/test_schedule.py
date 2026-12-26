"""Exercise a real staged app with synthetic updates and no network or model calls."""

import json
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient
from web.frozen import frozen

from macropulse.connectors.base import FetchedPoint, FetchedSeries
from publish import hosted
from publish import observations as source
from publish.schedule import SH, Schedule, runner, seed_daily
from web import brief_topics

BASE = "https://macro.example.org"
NOW = datetime(2026, 12, 23, 8, tzinfo=SH)
TOKEN = "unit-test-clock-only-" * 2


def replay(target, rows, change=False):
    observations = []
    for period, old in sorted(rows.items()):
        value = old["value"]
        if change and value is not None and period.startswith("2025"):
            value += 0.002
        observations.append(
            FetchedPoint(
                date.fromisoformat(period), value, old["missing_reason"], NOW.date()
            )
        )
    body = json.dumps(
        [
            {},
            [
                {
                    "indicator": {"id": target.code},
                    "countryiso3code": target.country_iso3,
                }
            ],
        ]
    )
    return FetchedSeries(
        target.system,
        target.code,
        target.country_iso3,
        "real",
        NOW,
        tuple(observations),
        body,
    )


def test_collect_retry_publish_restart(tmp_path, monkeypatch):
    now = NOW - timedelta(minutes=1)
    seed_daily(tmp_path / "daily", Path("logs/daily"))
    work = SimpleNamespace(store=frozen())
    original = work.store.batch.batch_id
    panel = source.panel(work.store.payload)
    assert len(panel) == 132
    changed = next(
        t
        for t in panel
        if t.indicator_id == "gdp_real_growth" and t.country_iso3 == "USA"
    )
    gap = next(t for t in panel if t.indicator_id == "policy_rate")
    calls = []

    def feed(t, key):
        calls.append(t)
        if t == gap and now < NOW + timedelta(hours=2):
            raise OSError("provider request failed with private fields")
        return replay(t, panel[t], t == changed)

    monkeypatch.setattr(source, "collect", feed)
    monkeypatch.setattr(runner, "refresh", lambda *args, **kwargs: "current")
    clock = Schedule(work, tmp_path, TOKEN, "", clock=lambda: now)
    clock.run()
    assert not calls
    now = NOW
    clock.run()
    assert clock.info.get("errors") == {"policy_rate/USA": "OSError"}, clock.info
    assert len(calls) == 132 and clock.info["checked"] == 131
    assert clock.info["added"] == 1 and "private" not in json.dumps(
        clock.public_status()
    )
    assert "errors" not in clock.public_status()
    batch = work.store.batch
    assert batch.batch_id != original

    def read(iso):
        return brief_topics.handle(batch, {"view": "brief-topics", "country": iso})[
            "topics"
        ][0]

    assert "reading" in read("CHN")["growth"] and "reading" not in read("USA")["growth"]
    work.store = frozen()
    clock = Schedule(work, tmp_path, TOKEN, "", clock=lambda: now)
    assert work.store.batch.batch_id == batch.batch_id
    now += timedelta(minutes=59)
    clock.run()
    assert len(calls) == 132
    for i in (1, 2, 3):
        now = NOW + timedelta(hours=i)
        clock.run()
    assert calls[132:] == [gap, gap]
    assert clock.info["state"] == "complete"
    assert work.store.batch.batch_id == batch.batch_id
    now = NOW + timedelta(days=1)
    monkeypatch.setattr(
        source, "collect", lambda *args: (_ for _ in ()).throw(OSError())
    )
    clock.run()
    assert clock.info["state"] == "failed" and clock.info["pending"] == 132
    assert work.store.batch.batch_id == batch.batch_id


def test_reject_wrong_inputs():
    samples = source.panel(frozen().payload)
    t = next(
        x
        for x in samples
        if x.indicator_id == "unemployment_rate" and x.country_iso3 == "CHN"
    )
    good = replay(t, samples[t])
    for bad in (
        replace(good, evidence_label="mocked"),
        replace(good, points=good.points[:5]),
        replace(good, raw_payload=good.raw_payload.replace("CHN", "GBR")),
        replace(good, country_iso3="USA"),
    ):
        with pytest.raises(ValueError):
            source.validated_rows(t, samples[t], bad)
    with pytest.raises(ValueError, match="FRED"):
        source.collect(next(t for t in samples if t.system == "fred"), "")
    assert not source.additions(
        samples, {t: source.validated_rows(t, samples[t], replay(t, samples[t], True))}
    )


def test_clock_auth_and_classic(tmp_path, monkeypatch):
    monkeypatch.setenv("MP_PUBLIC_HOST", BASE[8:])
    monkeypatch.delenv("RAILWAY_PUBLIC_DOMAIN", raising=False)
    monkeypatch.setenv("MP_ENABLE_AI", "0")
    monkeypatch.delenv("MP_CLOCK_TOKEN", raising=False)
    app = hosted.hosted(5405)
    work = app.state.workspace
    clock = app.state.schedule = Schedule(work, tmp_path, TOKEN, "")
    monkeypatch.setattr(clock, "kick", lambda: "accepted")
    with TestClient(app, base_url=BASE, client=("127.0.0.1", 4040)) as client:
        endpoint = "/internal/collect"
        headers = {"X-MP-Clock": TOKEN}
        assert client.get(endpoint, headers=headers).status_code == 404
        assert client.post(endpoint).status_code == 404
        assert client.post(endpoint, headers={"X-MP-Clock": "no"}).status_code == 404
        assert (
            client.post(endpoint, headers=headers | {"Origin": BASE}).status_code == 404
        )
        assert client.post(endpoint, headers=headers, content=b"x").status_code == 404
        assert client.post(endpoint, headers=headers).status_code == 202
        status = client.get("/ready").json()
        assert status["updates"]["retry_minutes"] == 60
        assert status["seed"] == status["batch"]
        assert TOKEN not in str(status)
        classic = {"Host": "127.0.0.1:5405"}
        prev = client.get("/frozen/dataset-revision", headers=classic).json()[
            "revision"
        ]
        from web.frozen import edition

        work.store = edition(dict(work.store.payload, retrieved=NOW.isoformat()))
        assert client.get("/ready").json()["batch"] == work.store.batch.batch_id[:12]
        assert (
            client.get(
                "/frozen/observations",
                headers=classic | {"X-Dataset-Revision-Pin": prev},
            ).status_code
            == 409
        )
        assert (
            client.get(
                "/api/labor?country=CHN&year=2023",
                headers={"X-MacroPulse-Batch": clock.seed},
            ).status_code
            == 409
        )


def test_explicit_historical_withdrawal_preserves_prior_vintage():
    samples = source.panel(frozen().payload)
    target = next(
        t
        for t in samples
        if t.indicator_id == "tertiary_enrollment" and t.country_iso3 == "USA"
    )
    rows = samples[target]
    actual = replay(target, rows)
    point = next(p for p in actual.points if p.period.year == 1998)
    assert point.value is not None
    blank = replace(point, value=None, missing_reason="wb_missing_value")
    sample = replace(
        actual, points=tuple(blank if p == point else p for p in actual.points)
    )
    raw = json.loads(sample.raw_payload)
    raw[1][0]["date"] = "1998"
    with pytest.raises(ValueError, match="Lost prior coverage"):
        source.validated_rows(
            target, rows, replace(sample, raw_payload=json.dumps(raw))
        )
    raw[1][0]["value"] = None
    revision = source.validated_rows(
        target, rows, replace(sample, raw_payload=json.dumps(raw))
    )
    assert len(revision) == 1 and revision[0]["vintage"] > rows["1998-01-01"]["vintage"]
    assert revision[0]["value"] is None and rows["1998-01-01"]["value"] == point.value
