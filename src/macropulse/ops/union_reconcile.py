"""U16.2 insert-only union merge (evidence/U16.1/sync-plan.md sections 4-5).

Identity = (indicator_id, country_iso3, period, vintage, logical source); exact str(Decimal)
comparison; NULL missingness distinct; same value -> skip, differing non-None
values -> quarantine (inserted nowhere), None vs value is missingness. Writes:
INSERT-only, ONE transaction, ON CONFLICT DO NOTHING; never UPDATE/DELETE, no
DDL/calendar rows/invented dates; aware timestamps verbatim; ONE immutable
batch manifest on success (unique batch_key; re-run uses a NEW key, inserts 0).
Reads are READ ONLY; import needs no Streamlit, env vars or connections.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from operator import attrgetter

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from macropulse.catalog import CATALOG
from macropulse.selection import Source as SourceRef


@dataclass(frozen=True)
class IdentityKey:
    indicator_id: str
    country_iso3: str
    period: date
    vintage: date
    source: SourceRef | None = None  # only legacy, four-field requests may omit it


@dataclass(frozen=True)
class Conflict:
    key: IdentityKey
    values: dict[str, str | None]


@dataclass(frozen=True)
class UnionPlan:
    inserts: dict[str, list[IdentityKey]]
    skips: dict[str, int]
    conflicts: list[Conflict]
    missing_differences: list[IdentityKey]


@dataclass(frozen=True)
class Manifest:
    batch_key: str
    inserted: int
    skipped: int
    payload_sha256: str
    keys: list[IdentityKey]


_SEQ_TABLES = ("normalized_observations", "source_catalog", "vintage_import_batches")
_CHUNK = 500
_KEY_FIELDS = ("indicator_id", "country_iso3", "period", "vintage")
_order = attrgetter(*_KEY_FIELDS, "source")

_CATALOG_META = {
    SourceRef(s.system, s.code, role): (i.indicator_id, s.verified, s.coverage)
    for i in CATALOG
    for role, s in (("primary", i.primary_source), ("fallback", i.fallback_source))
    if s is not None
}

_REFS_SQL = text("SELECT id, system, code, role FROM source_catalog ORDER BY id")
_IDENTITY_SQL = text(
    "SELECT indicator_id, country_iso3, period, vintage, source_id, value FROM normalized_observations "
    "ORDER BY indicator_id, country_iso3, period, vintage, source_id"
)
_SOURCE_FETCH = text(
    "SELECT indicator_id, country_iso3, period, vintage, source_id, value, unit, frequency, "
    "seasonal_adjustment, release_time, retrieval_time, evidence_label, quality_grade, missing_reason "
    "FROM normalized_observations WHERE (indicator_id, country_iso3, period, vintage) IN :keys "
    "ORDER BY indicator_id, country_iso3, period, vintage, source_id"
).bindparams(bindparam("keys", expanding=True))
_OBS_MULTI_HEAD = (
    "INSERT INTO normalized_observations (indicator_id, country_iso3, period, value, unit, frequency, "
    "seasonal_adjustment, source_id, release_time, retrieval_time, vintage, evidence_label, "
    "quality_grade, missing_reason) VALUES "
)
_OBS_ROW = (
    "(%s, %s, CAST(%s AS date), CAST(%s AS numeric), %s, CAST(%s AS frequency), "
    "CAST(%s AS seasonal_adjustment), %s, CAST(%s AS timestamptz), CAST(%s AS timestamptz), "
    "CAST(%s AS date), CAST(%s AS evidence_label), %s, %s)"
)
_OBS_MULTI_TAIL = (
    " ON CONFLICT ON CONSTRAINT uq_observation_identity DO NOTHING "
    "RETURNING indicator_id, country_iso3, period, vintage, source_id"
)
_BATCH_INSERT = text(
    "INSERT INTO vintage_import_batches (batch_key, indicator_id, country_iso3, source_system, "
    "source_code, vintage_start, vintage_end, started_at, finished_at, status, n_vintages_fetched, "
    "n_points_fetched, n_rows_inserted, n_rows_skipped_duplicate, n_raw_archived, "
    "n_release_calendar_entries, manifest, notes) VALUES (:batch_key, :indicator_id, :country_iso3, "
    ":source_system, :source_code, CAST(:vintage_start AS date), CAST(:vintage_end AS date), "
    "CAST(:started_at AS timestamptz), CAST(:finished_at AS timestamptz), 'succeeded', :n_vintages, "
    ":n_points, :n_inserted, :n_skipped, 0, 0, CAST(:manifest AS json), :notes)"
)
_CATALOG_INSERT = text(
    "INSERT INTO source_catalog (system, code, role, verified, coverage, indicator_id) VALUES "
    "(:system, :code, :role, CAST(:verified AS verification_status), :coverage, :indicator_id) RETURNING id"
)
_BATCH_EXISTS = text("SELECT 1 FROM vintage_import_batches WHERE batch_key = :k")
_SEQ_SQL = text("SELECT pg_get_serial_sequence(:t, 'id')")
_ORPHAN_SQL = text(
    "SELECT count(*) FROM normalized_observations n LEFT JOIN source_catalog s ON s.id = n.source_id WHERE s.id IS NULL"
)
_READ_ONLY = text("SET TRANSACTION READ ONLY")


def _key_record(k: IdentityKey) -> dict[str, str]:
    iso = [d.isoformat() for d in (k.period, k.vintage)]
    return dict(zip(_KEY_FIELDS, (k.indicator_id, k.country_iso3, *iso), strict=True))


def _chains(keys: Iterable[IdentityKey]) -> dict[tuple, set[date]]:
    out: dict[tuple, set[date]] = {}
    for k in keys:
        out.setdefault((k.indicator_id, k.country_iso3, k.period, k.source), set()).add(
            k.vintage
        )
    return out


def load_source_refs(eng: Engine) -> dict[int, SourceRef]:
    """Read-only source_catalog id -> logical ref map."""
    with eng.connect() as conn:
        conn.execute(_READ_ONLY)
        rows = conn.execute(_REFS_SQL).all()
    return {r.id: SourceRef(r.system, r.code, r.role) for r in rows}


def load_identity_map(eng: Engine) -> dict[IdentityKey, tuple[int, str | None]]:
    """Physical IDs are local to a database. Only logical identities cross it."""
    with eng.connect() as conn:
        conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        refs = {
            r.id: SourceRef(r.system, r.code, r.role) for r in conn.execute(_REFS_SQL)
        }
        rows = conn.execute(_IDENTITY_SQL).all()
    out: dict[IdentityKey, tuple[int, str | None]] = {}
    for r in rows:
        key = IdentityKey(
            r.indicator_id, r.country_iso3, r.period, r.vintage, refs[r.source_id]
        )
        out[key] = (r.source_id, None if r.value is None else str(r.value))
    return out


def plan_union(
    maps: dict[str, dict[IdentityKey, tuple[int, str | None]]],
    refs: dict[str, dict[int, SourceRef]],
) -> UnionPlan:
    """Pure, value-based classification (no I/O; refs = caller provenance bundle).
    inserts[label] = union keys missing there minus quarantined conflicts;
    skips[label] = keys present; differing non-None values -> Conflict."""
    for label, records in maps.items():
        for key, (sid, _) in records.items():
            if key.source != refs[label][sid]:
                raise ValueError("Unresolved or inconsistent source in union plan")
    missing = []
    universe = set().union(*maps.values())
    ordered = sorted(universe, key=_order)
    conflicts: list[Conflict] = []
    quarantined: set[IdentityKey] = set()
    for key in ordered:
        present = {lab: m[key][1] for lab, m in maps.items() if key in m}
        vals = {v for v in present.values() if v is not None}
        if len(present) >= 2 and len(vals) >= 2:
            conflicts.append(Conflict(key=key, values=present))
            quarantined.add(key)
        elif vals and None in present.values():
            missing.append(key)
            quarantined.add(key)
    inserts: dict[str, list[IdentityKey]] = {}
    skips: dict[str, int] = {}
    for lab, m in maps.items():
        inserts[lab] = [k for k in ordered if k not in m and k not in quarantined]
        skips[lab] = sum(1 for k in universe if k in m)
    return UnionPlan(
        inserts=inserts, skips=skips, conflicts=conflicts, missing_differences=missing
    )


def remap_sources(
    target_eng: Engine, needed_refs: set[SourceRef]
) -> dict[SourceRef, int]:
    """Logical refs -> target source_catalog ids, ONE transaction: existing rows
    reused verbatim (never updated); missing rows inserted with locked S02
    catalog metadata (NOT NULL columns); unknown refs refused, never invented."""
    out: dict[SourceRef, int] = {}
    with target_eng.begin() as conn:
        rows = conn.execute(_REFS_SQL).all()
        existing = {SourceRef(r.system, r.code, r.role): r.id for r in rows}
        for ref in sorted(needed_refs, key=lambda r: (r.system, r.code, r.role)):
            if ref in existing:
                out[ref] = existing[ref]
                continue
            meta = _CATALOG_META.get(ref)
            if meta is None:
                raise ValueError(f"source ref {ref} not in the locked S02 catalog")
            params = {"system": ref.system, "code": ref.code, "role": ref.role}
            params.update(verified=meta[1], coverage=meta[2], indicator_id=meta[0])
            out[ref] = conn.execute(_CATALOG_INSERT, params).scalar_one()
    return out


def _fetch_rows(conn, keys):
    for start in range(0, len(keys), _CHUNK):
        yield from conn.execute(_SOURCE_FETCH, {"keys": keys[start : start + _CHUNK]})


def manifest_digest(entries, version=1):
    """Keep the original four-field checksum readable for historical batches."""
    if version == 1:
        data = "\n".join(
            "\x1f".join([r[f] for f in _KEY_FIELDS] + [r["value"] or "NULL"])
            for r in entries
        )
    elif version == 2:
        fields = (*_KEY_FIELDS, "system", "code", "role", "value")
        data = json.dumps(
            [[r[f] for f in fields] for r in entries], separators=(",", ":")
        )
    else:
        raise ValueError("Unsupported union manifest version")
    return hashlib.sha256(data.encode()).hexdigest()


def read_union_manifest(
    entry: dict, target: dict[IdentityKey, tuple[int, str | None]]
) -> Manifest:
    """Verify against the target. Four-field entries require a unique match."""
    version = entry.get("format_version", 1)
    rows = entry.get("inserted_keys")
    if type(version) is not int or version not in (1, 2) or not isinstance(rows, list):
        raise ValueError("Invalid union manifest format")
    legacy = {}
    if version == 1:
        for key in target:
            legacy.setdefault(tuple(getattr(key, f) for f in _KEY_FIELDS), []).append(
                key
            )
    keys = []
    try:
        digest = manifest_digest(rows, version)
        if digest != entry["payload_sha256"] or len(rows) != entry["inserted"]:
            raise ValueError("Union manifest digest or count mismatch")
        for row in rows:
            fields = (
                row["indicator_id"],
                row["country_iso3"],
                date.fromisoformat(row["period"]),
                date.fromisoformat(row["vintage"]),
            )
            if version == 1:
                candidates = legacy.get(fields, [])
                if len(candidates) != 1:
                    raise ValueError("Ambiguous or missing legacy union identity")
                key = candidates[0]
            else:
                key = IdentityKey(
                    *fields, SourceRef(row["system"], row["code"], row["role"])
                )
            sid, value = target[key]
            if (
                row["value"] != value
                or row.get("source_id", sid) != sid
                or any(
                    f in row and row[f] != getattr(key.source, f)
                    for f in SourceRef._fields
                )
            ):
                raise ValueError("Target differs from recorded union entry")
            keys.append(key)
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate union identity")
        return Manifest(entry["batch_key"], len(keys), entry["skipped"], digest, keys)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed or missing union identity") from exc


def apply_inserts(
    eng: Engine,
    source_eng: Engine,
    keys: list[IdentityKey],
    ref_map: dict[SourceRef, int],
    batch_key: str,
    fail_after: int | None = None,
    *,
    expected: dict[IdentityKey, tuple[int, str | None]] | None = None,
) -> Manifest:
    """INSERT-only copy of ``keys`` from source_eng, ONE transaction: source_id
    remaps via ref_map, values/timestamps verbatim, existing identities skip.
    Rows go in chunked multi-row INSERT ... ON CONFLICT DO NOTHING RETURNING
    (one round trip per chunk; per-row executes are latency-bound on remote
    links). Success writes ONE immutable manifest (inserted identities +
    payload sha256; Manifest.keys = INSERTED identities, in sorted key order).
    ``fail_after`` raises RuntimeError once >= N rows are inserted -> full
    rollback (drill; skips do not count). Re-run with a NEW batch_key (e.g.
    '<key>-rerun') inserts 0. Missing keys, unmapped refs or a used batch_key
    raise before any committed write."""
    if not batch_key or not batch_key.strip():
        raise ValueError("batch_key must be non-empty")
    uniq = list(set(keys))
    found = {}
    requested = {tuple(getattr(k, f) for f in _KEY_FIELDS) for k in uniq}
    candidates = {}
    with source_eng.connect() as conn:
        conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        src_refs = {
            r.id: SourceRef(r.system, r.code, r.role) for r in conn.execute(_REFS_SQL)
        }
        for r in _fetch_rows(conn, sorted(requested)):
            base = (r.indicator_id, r.country_iso3, r.period, r.vintage)
            candidates.setdefault(base, {})[src_refs[r.source_id]] = r
    for key in uniq:
        options = candidates.get(
            (key.indicator_id, key.country_iso3, key.period, key.vintage), {}
        )
        ref = key.source
        if ref is None:
            if len(options) > 1:
                raise ValueError("Ambiguous legacy union identity")
            ref = next(iter(options), None)
        if ref not in options:
            raise ValueError("identity absent from source")
        if ref not in ref_map:
            raise ValueError(f"ref {ref} missing from ref_map")
        full = IdentityKey(
            key.indicator_id, key.country_iso3, key.period, key.vintage, ref
        )
        record = options[ref]
        value = None if record.value is None else str(record.value)
        if expected is not None and (
            full not in expected or value != expected[full][1]
        ):
            raise ValueError("Source value changed since union planning")
        found[full] = record
    uniq = sorted(found, key=_order)
    started = datetime.now(UTC)
    inserted: list[IdentityKey] = []
    entries: list[dict] = []
    skipped = 0
    with eng.begin() as conn:
        if conn.execute(_BATCH_EXISTS, {"k": batch_key}).first() is not None:
            raise ValueError(f"batch_key {batch_key!r} already used; use a NEW key")
        if fail_after == 0:
            raise RuntimeError("fail_after drill: 0 rows permitted")
        target_refs = {
            r.id: SourceRef(r.system, r.code, r.role) for r in conn.execute(_REFS_SQL)
        }
        if any(target_refs.get(ref_map[k.source]) != k.source for k in uniq):
            raise ValueError("Target source mapping has changed")
        born: set[IdentityKey] = set()
        for i in range(0, len(uniq), _CHUNK):
            chunk = uniq[i : i + _CHUNK]
            flat: list = []
            for key in chunk:
                r = found[key]
                flat.extend(
                    (
                        key.indicator_id,
                        key.country_iso3,
                        key.period,
                        None if r.value is None else str(r.value),
                        r.unit,
                        r.frequency,
                        r.seasonal_adjustment,
                        ref_map[src_refs[r.source_id]],
                        r.release_time,
                        r.retrieval_time,
                        key.vintage,
                        r.evidence_label,
                        r.quality_grade,
                        r.missing_reason,
                    )
                )
            sql = _OBS_MULTI_HEAD + ", ".join([_OBS_ROW] * len(chunk)) + _OBS_MULTI_TAIL
            ret = conn.exec_driver_sql(sql, tuple(flat)).fetchall()
            chunk_born = {IdentityKey(*row[:4], target_refs[row[4]]) for row in ret}
            # A concurrent insert may have won the unique constraint.
            if len(chunk_born) != len(chunk):
                remaining = set(chunk) - chunk_born
                for prior in _fetch_rows(
                    conn,
                    [
                        (k.indicator_id, k.country_iso3, k.period, k.vintage)
                        for k in remaining
                    ],
                ):
                    k = IdentityKey(
                        prior.indicator_id,
                        prior.country_iso3,
                        prior.period,
                        prior.vintage,
                        target_refs[prior.source_id],
                    )
                    if k in remaining:
                        if (
                            prior.value is not None
                            and found[k].value is not None
                            and prior.value != found[k].value
                        ):
                            raise ValueError("Target value conflicts with union input")
                        remaining.remove(k)
                if remaining:
                    raise ValueError("Missing target row during union verification")
            born |= chunk_born
            skipped += len(chunk) - len(chunk_born)
            if fail_after is not None and len(born) >= fail_after:
                raise RuntimeError(f"fail_after drill: rollback after {fail_after}")
        for key in uniq:
            if key not in born:
                continue
            inserted.append(key)
            r = found[key]
            ref = src_refs[r.source_id]
            value = None if r.value is None else str(r.value)
            rec = _key_record(key)
            rec.update(value=value, source_id=ref_map[ref])
            rec.update(system=ref.system, code=ref.code, role=ref.role)
            entries.append(rec)
        sha = manifest_digest(entries, 2)
        inds = {k.indicator_id for k in uniq}
        ctys = {k.country_iso3 for k in uniq}
        srefs = {src_refs[r.source_id] for r in found.values()}
        vintages = [k.vintage for k in uniq] or [started.date()]
        bp = {"batch_key": batch_key, "n_inserted": len(inserted), "n_skipped": skipped}
        bp["indicator_id"] = next(iter(inds)) if len(inds) == 1 else "union"
        bp["country_iso3"] = next(iter(ctys)) if len(ctys) == 1 else "ALL"
        bp["source_system"] = next(iter(srefs)).system if len(srefs) == 1 else "union"
        bp["source_code"] = next(iter(srefs)).code if len(srefs) == 1 else "union"
        bp.update(vintage_start=min(vintages), vintage_end=max(vintages))
        bp.update(started_at=started, finished_at=datetime.now(UTC))
        bp.update(n_vintages=len({k.vintage for k in uniq}), n_points=len(found))
        entry = {"batch_key": batch_key, "inserted": len(inserted), "skipped": skipped}
        entry.update(format_version=2, payload_sha256=sha, inserted_keys=entries)
        bp["manifest"] = json.dumps([entry])
        bp["notes"] = "U16.2 insert-only union copy; no fetch, no calendar writes."
        conn.execute(_BATCH_INSERT, bp)
    return Manifest(batch_key, len(inserted), skipped, sha, inserted)


def verify_union(
    eng: Engine, input_maps: dict[str, dict[IdentityKey, tuple[int, str | None]]]
) -> dict[str, bool]:
    """Read-only exact-string checks: zero loss both directions, no unresolved
    conflicts, sequences ready (last_value >= max(id)), no orphan source_ids,
    vintage sets per (indicator, country, period) equal the input union."""
    target = load_identity_map(eng)
    union: set[IdentityKey] = set().union(*input_maps.values())
    inputs_ok = all(
        k in target and target[k][1] == m[k][1] for m in input_maps.values() for k in m
    )
    conflicts_ok = all(
        tv == iv[1]
        for k, (_, tv) in target.items()
        for m in input_maps.values()
        if (iv := m.get(k)) is not None and iv[1] is not None
    )
    with eng.connect() as conn:
        conn.execute(_READ_ONLY)
        seq_ok = True
        for table in _SEQ_TABLES:
            seq = conn.execute(_SEQ_SQL, {"t": f"public.{table}"}).scalar_one()
            max_id = conn.execute(text(f"SELECT max(id) FROM {table}")).scalar_one()
            if seq is None:
                seq_ok = False
                continue
            lv = conn.execute(text(f"SELECT last_value FROM {seq}")).scalar_one()
            if max_id is not None and lv < max_id:
                seq_ok = False
        orphans = conn.execute(_ORPHAN_SQL).scalar_one()
    checks = {
        "inputs_present_in_target": inputs_ok,
        "target_within_union": set(target) <= union,
        "no_unresolved_conflicts": conflicts_ok,
        "sequences_ready": seq_ok,
        "no_orphan_sources": orphans == 0,
        "vintage_chains_preserved": _chains(target) == _chains(union),
    }
    checks["all_passed"] = all(checks.values())
    return checks
