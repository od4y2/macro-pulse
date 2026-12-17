"""U16.2 union-reconcile invariant tests (worker B; MAIN integrates).

Pins the insert-only union contract of ``macropulse.ops.union_reconcile``
(worker A): identity dedupe, surrogate-collision remap by (system, code,
role), value-conflict quarantine, verbatim missing-release / NULL-value /
timestamptz copy, mid-batch rollback, zero loss, zero second-run inserts,
vintage-chain preservation and post-load sequence/orphan verification.

The union is built by applying each input's OWN non-quarantined keys from
that input (ON CONFLICT DO NOTHING dedupes shared identities), so the tests
are independent of the label orientation of ``plan_union().inserts``; plan
assertions pin only orientation-neutral invariants (each key planned at
most once, conflicts quarantined and excluded).

Fixture policy (R01, T1): three DISPOSABLE run-scoped databases (source A,
source B, target) on the independently provisioned refactor cluster, named
``<db_prefix>u162_<pid>_*`` and created/dropped ONLY through the fail-closed
guard (``tests/refactor_db_guard.py``): explicit configuration, verified
server identity, per-run ownership registry, no ``DROP IF EXISTS`` startup,
no ``WITH (FORCE)`` teardown. The dev ``macropulse`` database, staging, any
Neon endpoint and every pre-existing cluster are NEVER touched. Schema
follows the existing conftest pattern (metadata.create_all); ``release_time``
is relaxed to nullable in the fixtures ONLY so the required missing-release
case can prove no date is invented. The whole module skips cleanly while
worker A's module is absent, ALL THREE guard variables are absent, or the
configured cluster is unreachable; PARTIAL presence, an invalid
configuration or an identity mismatch RAISES (fail closed, never a silent
skip).
"""

from __future__ import annotations

import os
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from refactor_db_guard import (
    ENV_ADMIN_URL,
    ENV_PROVISIONING,
    ENV_TARGET_URL,
    DatabaseSafetyError,
    GuardedCluster,
)
from sqlalchemy import insert, select, text
from sqlalchemy.exc import SQLAlchemyError

from macropulse.catalog import CATALOG
from macropulse.db.models import (
    Base,
    Country,
    Indicator,
    NormalizedObservation,
    SourceCatalogEntry,
)

# Worker A owns the module; skip (do not fail) until it lands.
ur = pytest.importorskip(
    "macropulse.ops.union_reconcile",
    reason="worker A module not landed yet; MAIN reruns after integration",
)

GDP = "gdp_real_growth"
RATE = "policy_rate"
IND = {i.indicator_id: i for i in CATALOG if i.indicator_id in (GDP, RATE)}
WB_CODE = "NY.GDP.MKTP.KD.ZG"
FRED_CODE = "FEDFUNDS"
RET = datetime(2026, 9, 10, 12, 0, tzinfo=UTC)  # fixed; no clocks, no sleeps
V1 = date(2026, 9, 10)
V2 = date(2026, 10, 11)


@pytest.fixture(scope="session")
def _engines():
    """Three guarded run-scoped disposable databases (R01 fail-closed guard).

    ALL guard vars absent / unreachable cluster -> skip; PARTIAL presence,
    invalid configuration or identity mismatch -> RAISE before any write.
    Teardown revalidates identity + ownership, refuses forced disconnects
    and drops ONLY successfully created names (a mid-loop create failure
    must propagate its original error, not a teardown refusal).
    """
    if not any(
        os.environ.get(k) for k in (ENV_TARGET_URL, ENV_ADMIN_URL, ENV_PROVISIONING)
    ):
        pytest.skip("guarded disposable cluster not configured (R01)")
    # Partial presence or invalid config: from_env RAISES (fail closed).
    cluster = GuardedCluster.from_env()
    try:
        cluster.verify()
    except (OSError, SQLAlchemyError):
        pytest.skip("disposable refactor cluster not reachable")

    names = {
        label: f"{cluster.record.db_prefix}u162_{os.getpid()}_{label}"
        for label in ("src_a", "src_b", "target")
    }
    engines = {}
    created: list[str] = []
    try:
        for label, name in names.items():
            cluster.create_database(name)
            created.append(name)
            eng = cluster.target_engine(name)
            engines[label] = eng
            Base.metadata.create_all(eng)  # existing conftest schema pattern
            with eng.begin() as conn:
                # Fixture-only DDL: allow missing-release rows so the union
                # must copy NULL verbatim instead of inventing a date.
                conn.execute(
                    text(
                        "ALTER TABLE normalized_observations "
                        "ALTER COLUMN release_time DROP NOT NULL"
                    )
                )
        yield SimpleNamespace(**engines)
    finally:
        for eng in engines.values():
            eng.dispose()
        errors = []
        for name in created:
            try:
                cluster.drop_database(name, drain_timeout=2.0)
            except (DatabaseSafetyError, OSError, SQLAlchemyError) as exc:
                # refuse unsafe cleanup; report, never force
                errors.append(exc)
        if errors:
            raise errors[0]


@pytest.fixture()
def dbs(_engines):
    """Clean, parent-seeded fixture databases for every test (deterministic)."""
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    for eng in vars(_engines).values():
        with eng.begin() as conn:
            conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        with eng.begin() as conn:
            conn.execute(
                insert(Country).values(
                    iso3="USA", name="United States", rationale="u16.2 fixture"
                )
            )
            for ind in CATALOG:  # every catalog indicator: remap FKs resolve
                conn.execute(
                    insert(Indicator).values(
                        indicator_id=ind.indicator_id,
                        name=ind.name,
                        module=ind.module,
                        unit=ind.unit,
                        frequency=ind.frequency,
                        seasonal_adjustment=ind.seasonal_adjustment,
                        fallback_status=ind.fallback_status,
                        comparability_notes=ind.comparability_notes,
                        limitations=ind.limitations,
                    )
                )
    yield _engines


# --- helpers -------------------------------------------------------------------


def _add_source(eng, indicator_id: str, system: str, code: str, role="primary") -> int:
    with eng.begin() as conn:
        result = conn.execute(
            insert(SourceCatalogEntry).values(
                system=system,
                code=code,
                role=role,
                verified="confirmed",
                coverage="u16.2 fixture",
                indicator_id=indicator_id,
            )
        )
        return result.inserted_primary_key[0]


def _add_obs(
    eng,
    source_id: int,
    indicator_id: str,
    period: date,
    vintage: date,
    value_str: str | None,
    retrieval: datetime,
    release: datetime | None,
    missing_reason: str | None = None,
) -> None:
    ind = IND[indicator_id]
    with eng.begin() as conn:
        conn.execute(
            insert(NormalizedObservation).values(
                indicator_id=indicator_id,
                country_iso3="USA",
                period=period,
                value=None if value_str is None else Decimal(value_str),
                unit=ind.unit,
                frequency=ind.frequency,
                seasonal_adjustment=ind.seasonal_adjustment,
                source_id=source_id,
                release_time=release,
                retrieval_time=retrieval,
                vintage=vintage,
                evidence_label="real",
                quality_grade="ungraded",
                missing_reason=missing_reason,
            )
        )


def _obs(eng) -> list[dict]:
    t = NormalizedObservation.__table__
    with eng.connect() as conn:
        return [dict(r) for r in conn.execute(select(t).order_by(t.c.id)).mappings()]


def _rkey(row: dict) -> tuple:
    return (row["indicator_id"], row["country_iso3"], row["period"], row["vintage"])


def _index(eng) -> dict[tuple, dict]:
    return {_rkey(r): r for r in _obs(eng)}


def _key(indicator_id: str, period: date, vintage: date):
    return ur.IdentityKey(
        indicator_id=indicator_id,
        country_iso3="USA",
        period=period,
        vintage=vintage,
    )


def _maps_refs(dbs):
    maps = {
        "a": ur.load_identity_map(dbs.src_a),
        "b": ur.load_identity_map(dbs.src_b),
    }
    refs = {
        "a": ur.load_source_refs(dbs.src_a),
        "b": ur.load_source_refs(dbs.src_b),
    }
    return maps, refs


def _needed(maps, refs) -> set:
    return {refs[label][sid] for label, m in maps.items() for sid, _ in m.values()}


def _apply_union(dbs, maps, ref_map, prefix: str, exclude=frozenset()) -> dict:
    """Apply each input's own non-quarantined keys from that input's engine."""
    srcs = {"a": dbs.src_a, "b": dbs.src_b}
    out = {}
    for label, m in maps.items():
        keys = [k for k in m if k not in exclude]
        if keys:
            out[label] = ur.apply_inserts(
                dbs.target, srcs[label], keys, ref_map, f"{prefix}-{label}"
            )
    return out


def _all_keys(maps) -> dict:
    return {label: list(m) for label, m in maps.items()}


def _manifest_rows(eng, batch_key: str) -> int:
    """Count persisted manifest rows for a batch in ANY table carrying one."""
    total = 0
    with eng.connect() as conn:
        tables = (
            conn.execute(
                text(
                    "SELECT table_name FROM information_schema.columns "
                    "WHERE column_name = 'batch_key' AND table_schema = 'public'"
                )
            )
            .scalars()
            .all()
        )
        for t in tables:
            total += conn.execute(
                text(f'SELECT count(*) FROM "{t}" WHERE batch_key = :bk'),
                {"bk": batch_key},
            ).scalar_one()
    return total


def _named(checks: dict, *fragments: str) -> dict:
    return {k: v for k, v in checks.items() if any(f in k.lower() for f in fragments)}


def _flat_inserts(plan) -> list:
    return [k for keys in plan.inserts.values() for k in keys]


def _dup_identities(eng) -> int:
    with eng.connect() as conn:
        return conn.execute(
            text(
                "SELECT count(*) FROM (SELECT 1 FROM normalized_observations "
                "GROUP BY indicator_id, country_iso3, period, vintage, source_id "
                "HAVING count(*) > 1) d"
            )
        ).scalar_one()


# --- 1. duplicate identity within one input ------------------------------------


def test_duplicate_identity_inserts_once_then_zero(dbs):
    s1 = _add_source(dbs.src_a, GDP, "world_bank", WB_CODE, "primary")
    s2 = _add_source(dbs.src_a, GDP, "fred", "CLVMNACSCAB1GQDE", "fallback")
    k = _key(GDP, date(2020, 1, 1), V1)
    for sid in (s1, s2):  # two physical rows, ONE natural identity, same value
        _add_obs(dbs.src_a, sid, GDP, date(2020, 1, 1), V1, "2.16", RET, RET)

    maps, refs = _maps_refs(dbs)
    assert set(maps["a"]) == {k}  # load collapses the duplicate identity
    assert maps["a"][k][0] in (s1, s2)
    assert Decimal(maps["a"][k][1]) == Decimal("2.16")
    assert maps["b"] == {}

    plan = ur.plan_union(maps, refs)
    assert _flat_inserts(plan).count(k) == 1  # planned exactly once overall
    assert plan.conflicts == []

    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    m1 = ur.apply_inserts(
        dbs.target, dbs.src_a, list(maps["a"]), ref_map, "u162-t1-run1"
    )
    assert m1.inserted == 1
    assert m1.batch_key == "u162-t1-run1"
    assert len(m1.keys) == 1 and set(m1.keys) == {k}
    assert len(m1.payload_sha256) == 64
    assert len(_obs(dbs.target)) == 1
    assert _obs(dbs.target)[0]["value"] == Decimal("2.16")

    m2 = ur.apply_inserts(
        dbs.target, dbs.src_a, list(maps["a"]), ref_map, "u162-t1-run2"
    )
    assert m2.inserted == 0
    assert len(_obs(dbs.target)) == 1


# --- 2. surrogate collision across inputs --------------------------------------


def test_surrogate_collision_remaps_to_one_catalog_id(dbs):
    sa = _add_source(dbs.src_a, GDP, "world_bank", WB_CODE)
    _add_source(dbs.src_b, RATE, "fred", FRED_CODE)  # offset B's sequence
    sb = _add_source(dbs.src_b, GDP, "world_bank", WB_CODE)
    assert sa != sb  # different surrogates, same natural source identity
    k = _key(GDP, date(2021, 1, 1), V1)
    _add_obs(dbs.src_a, sa, GDP, date(2021, 1, 1), V1, "19.6", RET, RET)
    _add_obs(dbs.src_b, sb, GDP, date(2021, 1, 1), V1, "19.6", RET, RET)

    maps, refs = _maps_refs(dbs)
    assert refs["a"][sa] == refs["b"][sb]  # SourceRef equality ignores the id
    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    assert len(ref_map) == 1
    tid = ref_map[refs["a"][sa]]
    assert ref_map[refs["b"][sb]] == tid  # both inputs -> ONE target id
    with dbs.target.connect() as conn:
        rows = (
            conn.execute(
                select(SourceCatalogEntry.__table__).where(
                    SourceCatalogEntry.system == "world_bank",
                    SourceCatalogEntry.code == WB_CODE,
                    SourceCatalogEntry.role == "primary",
                )
            )
            .mappings()
            .all()
        )
    assert len(rows) == 1 and rows[0]["id"] == tid

    plan = ur.plan_union(maps, refs)
    assert plan.conflicts == []  # same value: skip, never a conflict
    assert _flat_inserts(plan).count(k) <= 1  # never planned twice
    _apply_union(dbs, maps, ref_map, "u162-t2")
    rows = _obs(dbs.target)
    assert len(rows) == 1
    assert rows[0]["source_id"] == tid
    assert rows[0]["value"] == Decimal("19.6")
    assert _dup_identities(dbs.target) == 0


# --- 3. value conflict is quarantined, never inserted --------------------------


def test_value_conflict_quarantined_and_reported(dbs):
    sa = _add_source(dbs.src_a, GDP, "world_bank", WB_CODE)
    sb = _add_source(dbs.src_b, GDP, "world_bank", WB_CODE)
    kc = _key(GDP, date(2020, 1, 1), V1)
    ka = _key(GDP, date(2021, 1, 1), V1)
    kb = _key(GDP, date(2022, 1, 1), V1)
    _add_obs(dbs.src_a, sa, GDP, date(2020, 1, 1), V1, "2.16", RET, RET)
    _add_obs(dbs.src_a, sa, GDP, date(2021, 1, 1), V1, "1.0", RET, RET)
    _add_obs(dbs.src_b, sb, GDP, date(2020, 1, 1), V1, "2.95", RET, RET)
    _add_obs(dbs.src_b, sb, GDP, date(2022, 1, 1), V1, "3.0", RET, RET)

    maps, refs = _maps_refs(dbs)
    plan = ur.plan_union(maps, refs)
    assert len(plan.conflicts) == 1
    conflict = plan.conflicts[0]
    assert conflict.key == kc
    vals = (
        conflict.values.values()
        if isinstance(conflict.values, dict)
        else conflict.values
    )
    assert {Decimal(v) for v in vals if v is not None} == {
        Decimal("2.16"),
        Decimal("2.95"),
    }
    assert kc not in _flat_inserts(plan)  # quarantined: never planned

    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    quarantined = {c.key for c in plan.conflicts}
    out = _apply_union(dbs, maps, ref_map, "u162-t3", exclude=quarantined)
    assert sum(m.inserted for m in out.values()) == 2
    assert set(_index(dbs.target)) == {
        (ka.indicator_id, ka.country_iso3, ka.period, ka.vintage),
        (kb.indicator_id, kb.country_iso3, kb.period, kb.vintage),
    }

    # A target value disagreeing with an input is an UNRESOLVED conflict.
    _add_obs(
        dbs.target,
        ref_map[refs["a"][sa]],
        GDP,
        date(2020, 1, 1),
        V1,
        "2.16",
        RET,
        RET,
    )
    checks = ur.verify_union(dbs.target, maps)
    assert checks and not all(checks.values())
    conflict_checks = _named(checks, "conflict")
    assert conflict_checks and not any(conflict_checks.values())


# --- 4. missing release copied verbatim, never invented ------------------------


def test_missing_release_copied_verbatim(dbs):
    sa = _add_source(dbs.src_a, GDP, "world_bank", WB_CODE)
    p1, p2 = date(2020, 1, 1), date(2021, 1, 1)
    _add_obs(dbs.src_a, sa, GDP, p1, V1, "2.16", RET, None)  # release NULL
    _add_obs(dbs.src_a, sa, GDP, p2, V1, "2.95", RET, RET)  # release==retrieval

    maps, refs = _maps_refs(dbs)
    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    _apply_union(dbs, maps, ref_map, "u162-t4")

    src = {r["period"]: r for r in _obs(dbs.src_a)}
    tgt = {r["period"]: r for r in _obs(dbs.target)}
    assert len(tgt) == 2
    assert tgt[p1]["release_time"] is None  # NULL stays NULL, no invented date
    assert tgt[p2]["release_time"] == tgt[p2]["retrieval_time"] == RET
    for p in (p1, p2):  # verbatim equality after copy, both provenance times
        assert tgt[p]["release_time"] == src[p]["release_time"]
        assert tgt[p]["retrieval_time"] == src[p]["retrieval_time"]
        if src[p]["release_time"] is not None:
            assert (
                tgt[p]["release_time"].isoformat() == src[p]["release_time"].isoformat()
            )
        assert (
            tgt[p]["retrieval_time"].isoformat() == src[p]["retrieval_time"].isoformat()
        )
    with dbs.target.connect() as conn:
        calendar = conn.execute(
            text("SELECT count(*) FROM release_calendar")
        ).scalar_one()
    assert calendar == 0  # no fabricated release-calendar entry either


# --- 5. NULL values: missingness, not conflict; history never updated ----------


def test_null_value_preserved_and_newer_vintage_added(dbs):
    sa = _add_source(dbs.src_a, GDP, "world_bank", WB_CODE)
    sb = _add_source(dbs.src_b, GDP, "world_bank", WB_CODE)
    p = date(2021, 1, 1)
    k_old = _key(GDP, p, V1)
    k_new = _key(GDP, p, V2)
    _add_obs(
        dbs.src_a, sa, GDP, p, V1, None, RET, RET, missing_reason="wb_missing_value"
    )
    maps, refs = _maps_refs(dbs)
    assert maps["a"][k_old][1] is None
    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    first = ur.apply_inserts(dbs.target, dbs.src_a, [k_old], ref_map, "u162-t5-old")
    assert first.inserted == 1

    # B observes the same identity (None vs value) AND a newer vintage.
    _add_obs(dbs.src_b, sb, GDP, p, V1, "4.2", RET, RET)
    _add_obs(dbs.src_b, sb, GDP, p, V2, "4.2", RET, RET)
    maps, refs = _maps_refs(dbs)
    plan = ur.plan_union(maps, refs)
    assert plan.conflicts == []  # None vs value is missingness, NOT conflict
    second = ur.apply_inserts(
        dbs.target, dbs.src_b, list(maps["b"]), ref_map, "u162-t5-new"
    )
    assert second.inserted == 1  # only the NEW vintage is born
    assert second.skipped == 1  # the existing NULL identity is skipped

    rows = _index(dbs.target)
    old = rows[(k_old.indicator_id, k_old.country_iso3, k_old.period, k_old.vintage)]
    assert old["value"] is None  # older NULL row NEVER updated
    assert old["missing_reason"] == "wb_missing_value"
    new = rows[(k_new.indicator_id, k_new.country_iso3, k_new.period, k_new.vintage)]
    assert new["value"] == Decimal("4.2")
    assert len([r for r in _obs(dbs.target) if r["period"] == p]) == 2


# --- 6. timestamptz with non-UTC offsets copied verbatim -----------------------


def test_non_utc_offsets_copied_verbatim(dbs):
    sa = _add_source(dbs.src_a, GDP, "world_bank", WB_CODE)
    edt = timezone(timedelta(hours=-4))
    npt = timezone(timedelta(hours=5, minutes=45))
    rel1 = datetime(2026, 9, 30, 8, 30, tzinfo=edt)
    ret1 = datetime(2026, 9, 30, 9, 15, tzinfo=edt)
    rel2 = datetime(2026, 10, 1, 6, 0, tzinfo=npt)
    ret2 = datetime(2026, 10, 1, 6, 30, tzinfo=npt)
    assert rel1.utcoffset() != timedelta(0) and rel2.utcoffset() != timedelta(0)
    p1, p2 = date(2020, 1, 1), date(2021, 1, 1)
    _add_obs(dbs.src_a, sa, GDP, p1, V1, "2.16", ret1, rel1)
    _add_obs(dbs.src_a, sa, GDP, p2, V1, "2.95", ret2, rel2)

    maps, refs = _maps_refs(dbs)
    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    _apply_union(dbs, maps, ref_map, "u162-t6")

    src = {r["period"]: r for r in _obs(dbs.src_a)}
    tgt = {r["period"]: r for r in _obs(dbs.target)}
    assert len(tgt) == 2
    for p, rel, ret in ((p1, rel1, ret1), (p2, rel2, ret2)):
        # same driver/session rendering on both sides: isoformat must match
        assert tgt[p]["release_time"].isoformat() == src[p]["release_time"].isoformat()
        assert (
            tgt[p]["retrieval_time"].isoformat() == src[p]["retrieval_time"].isoformat()
        )
        assert tgt[p]["release_time"] == rel  # instant preserved exactly
        assert tgt[p]["retrieval_time"] == ret
        assert tgt[p]["release_time"] != tgt[p]["retrieval_time"]


# --- 7. interrupted import: full rollback, no manifest, clean rerun ------------


def test_fail_after_rolls_back_everything_and_reruns_clean(dbs):
    sa = _add_source(dbs.src_a, GDP, "world_bank", WB_CODE)
    keys = []
    for i, year in enumerate(range(2016, 2021), start=1):
        p = date(year, 1, 1)
        _add_obs(dbs.src_a, sa, GDP, p, V1, f"{i}.0", RET, RET)
        keys.append(_key(GDP, p, V1))
    assert len(keys) == 5

    maps, refs = _maps_refs(dbs)
    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    with pytest.raises((RuntimeError, SQLAlchemyError)):
        ur.apply_inserts(
            dbs.target, dbs.src_a, keys, ref_map, "u162-t7-fail", fail_after=2
        )
    assert len(_obs(dbs.target)) == 0  # mid-transaction failure -> FULL rollback
    assert _manifest_rows(dbs.target, "u162-t7-fail") == 0  # no manifest row

    m = ur.apply_inserts(dbs.target, dbs.src_a, keys, ref_map, "u162-t7-rerun")
    assert m.inserted == 5
    assert m.skipped == 0
    assert len(m.keys) == 5 and set(m.keys) == set(keys)
    assert len(_obs(dbs.target)) == 5
    assert _manifest_rows(dbs.target, "u162-t7-rerun") >= 1


# --- 8. zero loss, set-union counts, zero second-run inserts -------------------


def test_union_zero_loss_and_second_run_inserts_zero(dbs):
    sa = _add_source(dbs.src_a, GDP, "world_bank", WB_CODE)
    sb = _add_source(dbs.src_b, GDP, "world_bank", WB_CODE)
    years_a = (2015, 2016, 2017)
    years_b = (2017, 2018, 2019)  # 2017 shared with the SAME value
    for i, year in enumerate(years_a, start=1):
        _add_obs(dbs.src_a, sa, GDP, date(year, 1, 1), V1, f"{i}.5", RET, RET)
    for i, year in enumerate(years_b, start=3):
        _add_obs(dbs.src_b, sb, GDP, date(year, 1, 1), V1, f"{i}.5", RET, RET)

    maps, refs = _maps_refs(dbs)
    union = set(maps["a"]) | set(maps["b"])
    assert len(maps["a"]) + len(maps["b"]) == 6  # naive sum is WRONG
    assert len(union) == 5  # set-union prediction
    plan = ur.plan_union(maps, refs)
    flat = _flat_inserts(plan)
    assert len(flat) == len(set(flat))  # no identity planned twice
    assert set(flat) <= union
    assert plan.conflicts == []

    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    _apply_union(dbs, maps, ref_map, "u162-t8")
    rows = _index(dbs.target)
    assert len(rows) == 5  # union, not the sum of totals
    for m in maps.values():  # zero loss: every input identity, exact value
        for k, (_, vstr) in m.items():
            row = rows[(k.indicator_id, k.country_iso3, k.period, k.vintage)]
            assert (row["value"] is None) == (vstr is None)
            if vstr is not None:
                assert row["value"] == Decimal(vstr)
    checks = ur.verify_union(dbs.target, maps)
    assert checks and all(checks.values())

    for label, keys in _all_keys(maps).items():  # re-apply ALL keys
        src = dbs.src_a if label == "a" else dbs.src_b
        m2 = ur.apply_inserts(dbs.target, src, keys, ref_map, f"u162-t8-rerun-{label}")
        assert m2.inserted == 0
        assert m2.skipped == len(keys)
    assert len(_obs(dbs.target)) == 5
    assert _dup_identities(dbs.target) == 0


# --- 9. vintage chains: both vintages survive ----------------------------------


def test_vintage_chain_keeps_both_vintages(dbs):
    sa = _add_source(dbs.src_a, RATE, "fred", FRED_CODE)
    sb = _add_source(dbs.src_b, RATE, "fred", FRED_CODE)
    p = date(2026, 8, 1)
    k1 = _key(RATE, p, V1)
    k2 = _key(RATE, p, V2)
    _add_obs(dbs.src_a, sa, RATE, p, V1, "3.63", RET, RET)
    _add_obs(dbs.src_b, sb, RATE, p, V2, "3.75", RET, RET)

    maps, refs = _maps_refs(dbs)
    plan = ur.plan_union(maps, refs)
    assert plan.conflicts == []  # different vintage is NOT a conflict
    assert set(_flat_inserts(plan)) == {k1, k2}
    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    _apply_union(dbs, maps, ref_map, "u162-t9")

    rows = [r for r in _obs(dbs.target) if r["period"] == p]
    assert len(rows) == 2  # target keeps BOTH vintages
    by_vintage = {r["vintage"]: r["value"] for r in rows}
    assert by_vintage == {V1: Decimal("3.63"), V2: Decimal("3.75")}
    checks = ur.verify_union(dbs.target, maps)
    assert checks and all(checks.values())
    chain_checks = _named(checks, "chain", "vintage")
    assert chain_checks and all(chain_checks.values())


# --- 10. sequence readiness + orphan checks after loads ------------------------


def test_verify_union_sequence_and_orphan_checks(dbs):
    sa = _add_source(dbs.src_a, GDP, "world_bank", WB_CODE)
    sb = _add_source(dbs.src_b, RATE, "fred", FRED_CODE)
    _add_obs(dbs.src_a, sa, GDP, date(2020, 1, 1), V1, "2.16", RET, RET)
    _add_obs(dbs.src_a, sa, GDP, date(2021, 1, 1), V1, "2.95", RET, RET)
    _add_obs(dbs.src_b, sb, RATE, date(2026, 8, 1), V1, "3.63", RET, RET)

    maps, refs = _maps_refs(dbs)
    ref_map = ur.remap_sources(dbs.target, _needed(maps, refs))
    assert len(ref_map) == 2
    _apply_union(dbs, maps, ref_map, "u162-t10")
    assert len(_obs(dbs.target)) == 3

    checks = ur.verify_union(dbs.target, maps)
    assert checks and all(checks.values())
    seq_checks = _named(checks, "seq")
    orphan_checks = _named(checks, "orphan")
    assert seq_checks and all(seq_checks.values())
    assert orphan_checks and all(orphan_checks.values())

    # Independent sequence probe: the catalog sequence must be ready for the
    # NEXT insert (no collision with any remapped id).
    new_id = _add_source(dbs.target, GDP, "world_bank", "U162.SEQ.PROBE")
    assert new_id > max(ref_map.values())
    # Independent orphan probes: every observation FK resolves.
    with dbs.target.connect() as conn:
        for parent, pcol, ccol in (
            ("source_catalog", "id", "source_id"),
            ("countries", "iso3", "country_iso3"),
            ("indicators", "indicator_id", "indicator_id"),
        ):
            orphans = conn.execute(
                text(
                    f"SELECT count(*) FROM normalized_observations n "
                    f"LEFT JOIN {parent} p ON n.{ccol} = p.{pcol} "
                    f"WHERE p.{pcol} IS NULL"
                )
            ).scalar_one()
            assert orphans == 0
