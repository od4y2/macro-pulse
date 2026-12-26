"""U16.2 main-owned staging union driver (disposable targets only).

Phases:
  restore-verify  compare a disposable Neon restore against the Neon original
                  (read-only on both) using the U16.1 collectors.
  union           build the insert-only union on the disposable staging DB
                  (Neon restore + two additive migrations), with mid-batch
                  failure drill, clean rerun (0 inserts), verify_union,
                  vintage-chain and DDL comparison against the local original.

Originals are opened read-only by the reconciliation module; the only writes
go to the disposable --staging-url / --restore-url targets. No secrets printed.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import re
import sys

from sqlalchemy import create_engine, text

from macropulse.db.base import audit_target
from macropulse.ops import union_reconcile as ur

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence" / "U16.2"
spec = importlib.util.spec_from_file_location(
    "u16_1_audit", ROOT / "scripts" / "u16_1_parity_audit.py"
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

DDL_SQL = {
    "columns": """
        SELECT table_name, column_name, data_type, is_nullable, column_default, identity_generation
        FROM information_schema.columns WHERE table_schema='public'
        ORDER BY table_name, ordinal_position""",
    "fks": """
        SELECT conrelid::regclass::text, confrelid::regclass::text, pg_get_constraintdef(oid)
        FROM pg_constraint WHERE contype='f' ORDER BY 1, 3""",
    "indexes": "SELECT tablename, indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY 1, 2",
    "enums": """
        SELECT t.typname, e.enumlabel FROM pg_type t JOIN pg_enum e ON e.enumtypid=t.oid
        ORDER BY t.typname, e.enumsortorder""",
    "sequences": "SELECT sequencename FROM pg_sequences WHERE schemaname='public' ORDER BY 1",
}


def ddl_snapshot(url: str) -> dict:
    eng = create_engine(url)
    try:
        with eng.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            return {
                k: [list(map(str, r)) for r in c.execute(text(q))]
                for k, q in DDL_SQL.items()
            }
    finally:
        eng.dispose()


def _cols(eng, table: str) -> list[tuple[str, str, str]]:
    with eng.connect() as c:
        c.execute(text("SET TRANSACTION READ ONLY"))
        rows = c.execute(
            text(
                "SELECT column_name, data_type, udt_name FROM information_schema.columns "
                "WHERE table_schema='public' AND table_name=:t ORDER BY ordinal_position"
            ),
            {"t": table},
        ).all()
    return [(r[0], r[1], r[2]) for r in rows if r[0] != "id"]


def copy_rows(
    src,
    dst,
    table: str,
    conflict: str | None = None,
    transform=None,
    extra: str | None = None,
    text_cols: tuple[str, ...] = (),
):
    """Insert-only row copy src->dst (ids regenerated). transform(dict) may
    remap FKs or return None to skip; ``extra`` appends raw SQL select items
    exposed to transform as d['_extra']; ``text_cols`` are selected as ::text
    so json payloads survive verbatim (stable md5 dedupe on rerun)."""
    cols = _cols(dst, table)
    names = [c[0] for c in cols]
    sel = ", ".join(f"{n}::text" if n in text_cols else n for n in names) + (
        f", {extra}" if extra else ""
    )
    with src.connect() as s:
        s.execute(text("SET TRANSACTION READ ONLY"))
        rows = s.execute(text(f"SELECT {sel} FROM {table} ORDER BY 1")).all()
    params = []
    for r in rows:
        d = dict(zip(names, r[: len(names)], strict=True))
        if extra:
            d["_extra"] = r[len(names) :]
        if transform:
            d = transform(d)
        else:
            d.pop("_extra", None)
        if d is None:
            continue
        d.pop("_extra", None)
        for name, dt, _udt in cols:
            if dt == "json" and not isinstance(d[name], str):
                d[name] = json.dumps(d[name])
            if dt == "USER-DEFINED" and d[name] is not None:
                d[name] = str(d[name])
        params.append(d)
    vals = ", ".join(
        f"CAST(:{n} AS {udt})"
        if dt == "USER-DEFINED"
        else f"CAST(:{n} AS json)"
        if dt == "json"
        else f":{n}"
        for n, dt, udt in cols
    )
    sql = f"INSERT INTO {table} ({', '.join(names)}) VALUES ({vals})"
    if conflict:
        sql += f" ON CONFLICT {conflict} DO NOTHING"
    inserted = 0
    with dst.begin() as d:
        for i in range(0, len(params), 500):
            chunk = params[i : i + 500]
            if chunk:
                inserted += d.execute(text(sql), chunk).rowcount
    return inserted, len(params)


def keyset(eng, table: str, cols: tuple[str, ...]) -> set:
    with eng.connect() as c:
        c.execute(text("SET TRANSACTION READ ONLY"))
        return {
            tuple(r) for r in c.execute(text(f"SELECT {', '.join(cols)} FROM {table}"))
        }


def phase_aux(engines: dict, refs: dict, ref_map: dict, report: dict) -> None:
    lo, ne, st = engines["local"], engines["neon"], engines["staging"]
    aux: dict = {}
    aux["indicators_inserted"], _ = copy_rows(
        lo, st, "indicators", conflict="(indicator_id)"
    )
    aux["countries_inserted"], _ = copy_rows(lo, st, "countries", conflict="(iso3)")
    aux["release_calendar_inserted"], aux["release_calendar_local_rows"] = copy_rows(
        lo, st, "release_calendar", conflict="ON CONSTRAINT uq_release_unique"
    )
    with st.connect() as c:
        raw_existing = {
            tuple(r)
            for r in c.execute(
                text(
                    "SELECT source_id, country_iso3, indicator_id, period, md5(payload::text) FROM raw_observations"
                )
            )
        }
    src_refs_local = refs["local"]

    def raw_transform(d):
        ref = src_refs_local[d["source_id"]]
        sid = ref_map[ref]
        key = (sid, d["country_iso3"], d["indicator_id"], d["period"], d["_extra"][0])
        if key in raw_existing:
            return None
        raw_existing.add(key)
        d["source_id"] = sid
        return d

    aux["raw_inserted"], aux["raw_local_rows"] = copy_rows(
        lo,
        st,
        "raw_observations",
        transform=raw_transform,
        extra="md5(payload::text)",
        text_cols=("payload",),
    )
    aux["derived_inserted"], aux["derived_local_rows"] = copy_rows(
        lo, st, "derived_metrics", conflict="ON CONSTRAINT uq_metric_identity"
    )
    mkey = ("metric_key", "country_iso3", "period")
    with lo.connect() as c:
        local_mid = {
            r[0]: tuple(r[1:])
            for r in c.execute(
                text("SELECT id, metric_key, country_iso3, period FROM derived_metrics")
            )
        }
    with st.connect() as c:
        st_mid = {
            tuple(r[1:]): r[0]
            for r in c.execute(
                text("SELECT id, metric_key, country_iso3, period FROM derived_metrics")
            )
        }

    def mv_transform(d):
        key = local_mid.get(d["metric_id"])
        if key is None or key not in st_mid:
            return None
        d["metric_id"] = st_mid[key]
        return d

    aux["metric_versions_inserted"], _ = copy_rows(
        lo,
        st,
        "metric_versions",
        conflict="ON CONSTRAINT uq_metric_version",
        transform=mv_transform,
    )
    with st.connect() as c:
        batch_existing = {
            r[0]
            for r in c.execute(text("SELECT batch_key FROM vintage_import_batches"))
        }
    aux["batches_inserted"], aux["batches_local_rows"] = copy_rows(
        lo,
        st,
        "vintage_import_batches",
        transform=lambda d: None if d["batch_key"] in batch_existing else d,
    )
    contain = {}
    for t, cols in (
        (
            "release_calendar",
            ("source_system", "country_iso3", "indicator_id", "reference_period"),
        ),
        ("derived_metrics", mkey),
        ("indicators", ("indicator_id",)),
    ):
        s_l, s_n, s_s = keyset(lo, t, cols), keyset(ne, t, cols), keyset(st, t, cols)
        contain[t] = {
            "local_subset": s_l <= s_s,
            "neon_subset": s_n <= s_s,
            "staging_n": len(s_s),
        }
    aux["containment"] = contain
    aux["not_unioned"] = {
        "tables": [
            "briefing_runs",
            "briefing_claims",
            "refresh_runs",
            "data_quality_flags",
        ],
        "reason": "event/AI-evidence logs need observation-id remap design; Neon briefing base retained; "
        "AI generation stays disabled in smoke; disclosed limitation, no invented rows.",
    }
    report["aux"] = aux


def phase_restore_verify(restore_url: str) -> int:
    restore_url = audit_target("restore", restore_url)
    neon_url = audit_target("unpooled", os.getenv("NEON_DATABASE_URL_UNPOOLED"))
    snaps = {}
    for label, url in (("neon_original", neon_url), ("restore", restore_url)):
        eng = audit._connect(url, label)
        try:
            snaps[label] = audit.collect(eng, label)
        finally:
            eng.dispose()
    checks = {}
    for field in ("alembic", "total_n", "preserved_md5", "tables"):
        checks[field] = snaps["neon_original"][field] == snaps["restore"][field]
    checks["keys_equal"] = snaps["neon_original"]["keys"] == snaps["restore"]["keys"]
    payload = {
        "phase": "restore-verify",
        "checks": checks,
        "restore_total": snaps["restore"]["total_n"],
        "restore_md5": snaps["restore"]["preserved_md5"],
        "restore_alembic": snaps["restore"]["alembic"],
        "all_passed": all(checks.values()),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "restore-verify.json").write_text(
        json.dumps(payload, indent=1, sort_keys=True) + "\n"
    )
    print(json.dumps({k: v for k, v in payload.items() if k != "checks"} | checks))
    return 0 if payload["all_passed"] else 1


def phase_union(staging_url: str, label: str = "staging") -> int:
    staging_url = audit_target("staging", staging_url)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", label):
        raise SystemExit("REFUSED: invalid evidence label")
    local_url = audit_target("local", os.getenv("DATABASE_URL"))
    neon_url = audit_target("unpooled", os.getenv("NEON_DATABASE_URL_UNPOOLED"))
    OUT.mkdir(parents=True, exist_ok=True)
    engines = {
        "local": create_engine(local_url),
        "neon": create_engine(neon_url),
        "staging": create_engine(staging_url),
    }
    maps = {lab: ur.load_identity_map(engines[lab]) for lab in ("local", "neon")}
    refs = {lab: ur.load_source_refs(engines[lab]) for lab in ("local", "neon")}
    # This historical auxiliary copier cannot transfer raw foreign keys or
    # publication history across databases. Stop before the first write.
    for engine in engines.values():
        with engine.connect() as connection:
            if connection.scalar(
                text("SELECT to_regclass('raw_responses') IS NOT NULL")
            ):
                raise RuntimeError(
                    "Legacy staging copy cannot migrate shared response archives"
                )
    plan = ur.plan_union(maps, refs)
    report: dict = {
        "phase": "union",
        "conflicts": len(plan.conflicts),
        "inserts_from_local": len(plan.inserts["neon"]),
        "inserts_from_neon": len(plan.inserts["local"]),
        "skips": plan.skips,
    }
    if plan.conflicts:
        report["aborted"] = "conflicting keys present; no insert performed"
        report["conflict_sample"] = [
            {
                "key": list(
                    map(
                        str,
                        (
                            c.key.indicator_id,
                            c.key.country_iso3,
                            c.key.period,
                            c.key.vintage,
                            *c.key.source,
                        ),
                    )
                ),
                "values": c.values,
            }
            for c in plan.conflicts[:10]
        ]
        (OUT / f"{label}-union.json").write_text(
            json.dumps(report, indent=1, sort_keys=True) + "\n"
        )
        print("ABORT conflicts:", len(plan.conflicts))
        return 2
    keys = plan.inserts["neon"]  # staging base = Neon snapshot; missing = local-only
    shared = set(maps["local"]) & set(maps["neon"])
    ref_mismatch = [
        k
        for k in shared
        if refs["local"][maps["local"][k][0]] != refs["neon"][maps["neon"][k][0]]
    ]
    none_vs_value = [
        k
        for k in shared
        if (maps["local"][k][1] is None) != (maps["neon"][k][1] is None)
    ]
    report["guards"] = {
        "shared_keys": len(shared),
        "cross_store_ref_mismatch": len(ref_mismatch),
        "none_vs_value_shared": len(none_vs_value),
    }
    if ref_mismatch or none_vs_value:
        report["aborted"] = (
            "shared-identity source/missingness mismatch; no insert performed"
        )
        (OUT / f"{label}-union.json").write_text(
            json.dumps(report, indent=1, sort_keys=True, default=str) + "\n"
        )
        print("ABORT guards:", report["guards"])
        return 2
    # dimensions first: local-only indicators are FK prerequisites
    ind_n, _ = copy_rows(
        engines["local"], engines["staging"], "indicators", conflict="(indicator_id)"
    )
    cty_n, _ = copy_rows(
        engines["local"], engines["staging"], "countries", conflict="(iso3)"
    )
    report["dims_inserted"] = {"indicators": ind_n, "countries": cty_n}
    needed = set(refs["local"].values())
    ref_map = ur.remap_sources(engines["staging"], needed)
    report["refs_remapped"] = len(ref_map)

    def scalar(sql: str, **params) -> int:
        with engines["staging"].connect() as c:
            return c.execute(text(sql), params).scalar_one()

    base_n = scalar("SELECT count(*) FROM normalized_observations")
    drill_key = "u16-2-drill-20261217a"
    report["drill"] = {"rolled_back": False, "manifest_absent": False}
    try:
        ur.apply_inserts(
            engines["staging"],
            engines["local"],
            keys[:200],
            ref_map,
            drill_key,
            fail_after=100,
            expected=maps["local"],
        )
        report["drill"]["raised"] = "FAIL: no exception"
    except RuntimeError as e:
        after = scalar("SELECT count(*) FROM normalized_observations")
        manifest_rows = scalar(
            "SELECT count(*) FROM vintage_import_batches WHERE batch_key=:k",
            k=drill_key,
        )
        report["drill"] = {
            "raised": str(e),
            "rows_before": base_n,
            "rows_after": after,
            "rolled_back": after == base_n,
            "manifest_absent": manifest_rows == 0,
        }
    man = ur.apply_inserts(
        engines["staging"],
        engines["local"],
        keys,
        ref_map,
        "u16-2-union-20261217a",
        expected=maps["local"],
    )
    report["apply"] = {
        "inserted": man.inserted,
        "skipped": man.skipped,
        "payload_sha256": man.payload_sha256,
    }
    rerun = ur.apply_inserts(
        engines["staging"],
        engines["local"],
        keys,
        ref_map,
        "u16-2-union-20261217a-rerun",
        expected=maps["local"],
    )
    report["rerun"] = {"inserted": rerun.inserted, "skipped": rerun.skipped}
    checks = ur.verify_union(engines["staging"], maps)
    report["verify_union"] = checks
    total = scalar("SELECT count(*) FROM normalized_observations")
    report["staging_total"] = total
    report["union_expected"] = len(set(maps["local"]) | set(maps["neon"]))
    phase_aux(engines, refs, ref_map, report)
    rerun_report: dict = {}
    phase_aux(engines, refs, ref_map, rerun_report)
    report["aux_rerun_inserts"] = {
        k: v for k, v in rerun_report["aux"].items() if k.endswith("_inserted")
    }
    with engines["staging"].connect() as c:
        c.execute(text("SET TRANSACTION READ ONLY"))
        seq_rows = c.execute(
            text(
                "SELECT sequencename, last_value FROM pg_sequences "
                "WHERE schemaname='public' ORDER BY 1"
            )
        ).all()
        seqs = [
            (name, lv, c.execute(text(f"SELECT is_called FROM {name}")).scalar_one())
            for name, lv in seq_rows
        ]
    report["sequences"] = [
        [str(r[0]), None if r[1] is None else int(r[1]), bool(r[2])] for r in seqs
    ]
    chains = {}
    for lab in ("local", "neon", "staging"):
        with engines[lab].connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            rows = c.execute(
                text(
                    "SELECT period, vintage, value FROM normalized_observations "
                    "WHERE indicator_id='gdp_real_level_usa' AND country_iso3='USA' ORDER BY period, vintage"
                )
            ).all()
        chains[lab] = [
            [str(r[0]), str(r[1]), None if r[2] is None else str(r[2])] for r in rows
        ]
    report["gdpc1_chains"] = {
        "local_eq_staging": chains["local"] == chains["staging"],
        "neon_subset_of_staging": all(r in chains["staging"] for r in chains["neon"]),
        "n_local": len(chains["local"]),
        "n_neon": len(chains["neon"]),
        "n_staging": len(chains["staging"]),
    }
    ddl_local, ddl_staging = ddl_snapshot(local_url), ddl_snapshot(staging_url)
    report["ddl_equal_to_local"] = {k: ddl_local[k] == ddl_staging[k] for k in DDL_SQL}
    with engines["staging"].connect() as c:
        c.execute(text("SET TRANSACTION READ ONLY"))
        sep = c.execute(
            text(
                "SELECT period, vintage, value FROM normalized_observations "
                "WHERE country_iso3='USA' AND indicator_id='policy_rate' "
                "AND period >= DATE '2026-09-01' AND period < DATE '2026-10-01' "
                "ORDER BY period, vintage"
            )
        ).all()
    report["usa_sep_2026_rows"] = [
        [str(r[0]), str(r[1]), None if r[2] is None else str(r[2])] for r in sep
    ]
    report["all_passed"] = (
        report["drill"].get("rolled_back")
        and report["drill"].get("manifest_absent")
        and man.inserted == len(keys)
        and rerun.inserted == 0
        and checks["all_passed"]
        and total == report["union_expected"]
        and report["gdpc1_chains"]["local_eq_staging"]
        and report["gdpc1_chains"]["neon_subset_of_staging"]
        and all(report["ddl_equal_to_local"].values())
        and all(
            v["local_subset"] and v["neon_subset"]
            for v in report["aux"]["containment"].values()
        )
        and all(v == 0 for v in report["aux_rerun_inserts"].values())
        and all(s[2] for s in report["sequences"] if s[1] is not None and s[1] > 0)
    )
    (OUT / f"{label}-union.json").write_text(
        json.dumps(report, indent=1, sort_keys=True, default=str) + "\n"
    )
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "conflicts",
                    "inserts_from_local",
                    "drill",
                    "apply",
                    "rerun",
                    "staging_total",
                    "union_expected",
                    "verify_union",
                    "gdpc1_chains",
                    "ddl_equal_to_local",
                    "all_passed",
                )
            },
            default=str,
        )
    )
    for e in engines.values():
        e.dispose()
    return 0 if report["all_passed"] else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["restore-verify", "union"])
    ap.add_argument("--restore-url")
    ap.add_argument("--staging-url")
    ap.add_argument("--label", default="staging")
    args = ap.parse_args()
    if args.phase == "restore-verify":
        if args.staging_url is not None:
            ap.error("staging target cannot be used for restore verification")
        return phase_restore_verify(
            args.restore_url
            if args.restore_url is not None
            else os.getenv("MACROPULSE_RESTORE_URL")
        )
    if args.restore_url is not None:
        ap.error("restore target cannot be used for union")
    return phase_union(
        args.staging_url
        if args.staging_url is not None
        else os.getenv("MACROPULSE_STAGING_URL"),
        args.label,
    )


if __name__ == "__main__":
    sys.exit(main())
