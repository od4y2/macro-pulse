"""Synthetic releases only. No upstream access, accounts or browser history."""

import gzip
import sqlite3
from contextlib import closing

import pytest

from web import annual_baseline as history
from web.dataset import encoded
from web.frozen import edition
from web.server import dispatch
from web.tests.test_snapshot import GDP, sample


@pytest.fixture
def releases(tmp_path, monkeypatch):
    path = tmp_path / "updates.sqlite3"
    seed = tmp_path / "batch.json"
    monkeypatch.setattr(history, "DIRECTORY", tmp_path / "daily")
    monkeypatch.setattr(history, "CACHE", seed)
    rows = [sample(iso, 2023, 2) for iso in ["CHN", "USA", "BRA"]]
    payload = {
        "schema": 2,
        "revision": None,
        "retrieved": "2026-02-01T12:00:00Z",
        "indicators": [GDP, dict(GDP, indicator_id="unemployment_rate", name="Unemployment", unit="percent")],
        "countries": [{"iso3": iso, "name": iso} for iso in ("CHN", "USA", "BRA")],
        "rows": rows,
    }
    frozen = edition(payload)
    key = frozen.batch.batch_id
    seed.write_bytes(encoded({"batch_id": key, "payload": payload}))
    versions = [frozen]
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE editions(seq INTEGER PRIMARY KEY, seed TEXT, batch TEXT UNIQUE, payload BLOB)")
        for i in range(1, 4):
            rows = rows + [sample(iso, 2023 + i, i) for iso in ("CHN", "USA")]
            update = edition(dict(payload, retrieved=f"2026-02-0{i+1}T12:00:00Z", rows=rows))
            update.batch.source_batch = key
            versions.append(update)
            db.execute("INSERT INTO editions(seed,batch,payload) VALUES(?,?,?)", (
                key, update.batch.batch_id, gzip.compress(encoded(update.payload))
            ))
        yield db, versions
    history._project.cache_clear()


def baseline(store):
    code, result = dispatch(store, "annual-baseline", {}, store.batch.batch_id)
    assert code == 200 and result["batch_id"] == store.batch.batch_id
    return result


def test_seed_first_and_prior_only(releases):
    db, versions = releases
    db.commit()
    assert baseline(versions[0])["status"] == "missing"
    for i in (1, 3):
        result = baseline(versions[i])
        assert result["status"] == "verified"
        prior = result["previous"]
        assert prior["batch_id"] == versions[i - 1].batch.batch_id
        assert [c["iso"] for c in prior["economies"]] == ["CHN", "USA"]
        assert prior["economies"][0]["cards"][0]["latest"]["period"] == f"{2022+i}-01-01"
        assert baseline(versions[i]) == result
    assert dispatch(versions[3], "annual-baseline", {}, versions[2].batch.batch_id)[0] == 409
    with pytest.raises(ValueError):
        dispatch(versions[3], "annual-baseline", {"seq": "1"}, versions[3].batch.batch_id)


@pytest.mark.parametrize("statement,status", [
    ("DELETE FROM editions WHERE seq=2", "missing"),
    ("UPDATE editions SET seed='unrelated' WHERE seq=2", "missing"),
    ("UPDATE editions SET batch='wrong' WHERE seq=2", "unverified"),
    ("UPDATE editions SET payload=x'00' WHERE seq=2", "unverified"),
])
def test_never_substitute_a_seed_or_older_batch(releases, statement, status):
    db, versions = releases
    db.execute(statement)
    db.commit()
    result = baseline(versions[3])
    assert result["status"] == status and result["previous"] is None


def test_same_source_also_requires_contiguous_lineage(releases):
    db, versions = releases
    db.commit()
    versions[3].batch.rows[0]["value"] = -1
    assert baseline(versions[3])["status"] == "unverified"
