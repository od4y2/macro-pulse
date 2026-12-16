"""U16.1 Cloud Data Parity Audit — READ-ONLY local-vs-Neon comparison (MAIN only).

Strictly read-only: every connection is opened with the server-side GUC
``default_transaction_read_only=on`` (plus a statement timeout), and the script
asserts ``transaction_read_only`` is on inside each session before querying.
It performs NO writes, imports, migrations, deletes or DDL of any kind, on
either database. No credential, connection string, host, user or password is
printed or written to evidence — only booleans, counts, public series codes,
periods, vintages and value fingerprints.

Local target: the docker PostgreSQL dev DB (loopback asserted, db macropulse).
Cloud target: the NEON_DATABASE_URL configured in .env.local (parsed manually;
the venv has no python-dotenv). The value is never echoed.

Writes evidence/U16.1/parity.json + parity.md. Exit 0 on a completed comparison
(the comparison itself is the deliverable; differences are FINDINGS, not errors).
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_SRC = _REPO / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from macropulse.db.base import DEFAULT_DATABASE_URL

_EVID = _REPO / "evidence" / "U16.1"
_LOOPBACK = {"localhost", "127.0.0.1", "::1"}
_RDONLY = {"options": "-c default_transaction_read_only=on -c statement_timeout=120000"}
_PRESERVED_FILTER = "indicator_id NOT IN ('gdp_real_level','policy_rate_international')"
_MD5 = (
    "SELECT md5(string_agg(id::text || ':' || coalesce(value::text,'NULL'), "
    "',' ORDER BY id)) FROM normalized_observations"
)


def _env_values() -> dict[str, str]:
    """Parse .env.local WITHOUT printing or logging any value."""
    out: dict[str, str] = {}
    p = _REPO / ".env.local"
    if not p.exists():
        return out
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _connect(url: str, label: str):
    # Never echo driver error text: psycopg embeds host/IP in its messages.
    try:
        eng = create_engine(url, future=True, pool_pre_ping=True, connect_args=_RDONLY)
        with eng.connect() as c:
            ro = c.execute(
                text("SELECT current_setting('transaction_read_only')")
            ).scalar_one()
            if ro != "on":
                raise SystemExit(f"REFUSED: {label} session is not read-only")
            ver = c.execute(text("SELECT version()")).scalar_one()
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 - sanitize: class only, never host/URL
        raise SystemExit(
            f"REFUSED: {label} connection failed ({type(e).__name__}); see Neon pooler GUC limits"
        ) from None
    print(f"{label}: read-only session confirmed; server={ver.split(',')[0]}")
    return eng


def _rows(c, sql: str, **params):
    from psycopg import errors
    from sqlalchemy.exc import ProgrammingError

    try:
        return [dict(r) for r in c.execute(text(sql), params).mappings().all()]
    except ProgrammingError as e:
        if not isinstance(e.orig, (errors.UndefinedTable, errors.UndefinedColumn)):
            raise
        # An absent relation/column on an older schema IS a finding; the
        # side-by-side table inventory records it. Never mask other errors.
        c.rollback()
        return []


def _scalar(c, sql: str, default=None, **params):
    try:
        return c.execute(text(sql), params).scalar_one()
    except Exception:  # noqa: BLE001 - missing table on an older schema is a finding
        c.rollback()  # clear the aborted transaction so later queries still run
        return default


def collect(eng, label: str) -> dict:
    d: dict = {"label": label}
    with eng.connect() as c:
        d["alembic"] = _scalar(c, "SELECT version_num FROM alembic_version", "ABSENT")
        d["tables"] = {
            r["table_name"]: _scalar(c, f'SELECT count(*) FROM "{r["table_name"]}"', -1)
            for r in _rows(
                c,
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY 1",
            )
        }
        d["enums"] = {
            r["typname"]: sorted(x for x in (r["labels"] or "").split(",") if x)
            for r in _rows(
                c,
                "SELECT t.typname, string_agg(e.enumlabel, ',' ORDER BY e.enumsortorder) labels "
                "FROM pg_type t JOIN pg_enum e ON e.enumtypid=t.oid "
                "WHERE t.typname IN ('source_system','frequency','evidence_label',"
                "'verification_status','seasonal_adjustment') GROUP BY 1 ORDER BY 1",
            )
        }
        d["indicators"] = _rows(
            c, "SELECT indicator_id, name, frequency, unit FROM indicators ORDER BY 1"
        )
        d["countries"] = [
            r["iso3"] for r in _rows(c, "SELECT iso3 FROM countries ORDER BY 1")
        ]
        d["source_catalog"] = _rows(
            c,
            "SELECT system, code, role, verified, indicator_id FROM source_catalog ORDER BY indicator_id, system, code",
        )
        d["norm_per_indicator"] = _rows(
            c,
            "SELECT indicator_id, count(*) n, count(*) FILTER (WHERE value IS NULL) nulls,"
            " min(period) pmin, max(period) pmax, count(DISTINCT vintage) vintages,"
            " min(vintage) vmin, max(vintage) vmax, count(DISTINCT country_iso3) countries,"
            " max(retrieval_time) rmax FROM normalized_observations GROUP BY 1 ORDER BY 1",
        )
        d["norm_per_country"] = _rows(
            c,
            "SELECT indicator_id, country_iso3, count(*) n, max(period) pmax,"
            " count(*) FILTER (WHERE value IS NOT NULL) observed"
            " FROM normalized_observations GROUP BY 1,2 ORDER BY 1,2",
        )
        d["raw_per_indicator"] = _rows(
            c,
            "SELECT indicator_id, count(*) n FROM raw_observations GROUP BY 1 ORDER BY 1",
        )
        d["release_calendar"] = _rows(
            c,
            "SELECT indicator_id, count(*) n, count(actual_release) confirmed,"
            " min(reference_period) pmin, max(reference_period) pmax"
            " FROM release_calendar GROUP BY 1 ORDER BY 1",
        )
        d["refresh_runs"] = _rows(
            c,
            "SELECT status, count(*) n, max(started_at) last_start, max(finished_at) last_finish"
            " FROM refresh_runs GROUP BY 1 ORDER BY 1",
        )
        d["vintage_batches"] = _rows(
            c,
            "SELECT batch_key, indicator_id, country_iso3, source_system, source_code,"
            " observation_start, observation_end, vintage_start, vintage_end, status,"
            " n_vintages_fetched, n_points_fetched, n_rows_inserted, n_rows_skipped_duplicate,"
            " n_raw_archived, n_release_calendar_entries,"
            " jsonb_array_length(manifest::jsonb) manifest_entries"
            " FROM vintage_import_batches ORDER BY id",
        )
        d["gdpc1_chains"] = _rows(
            c,
            "SELECT period, count(*) n_vintages, array_agg(vintage ORDER BY vintage) vintages"
            " FROM normalized_observations WHERE indicator_id='gdp_real_level_usa'"
            " GROUP BY period HAVING count(*)>1 ORDER BY period",
        )
        d["gdpc1_vintages"] = _rows(
            c,
            "SELECT vintage, count(*) n FROM normalized_observations"
            " WHERE indicator_id='gdp_real_level_usa' GROUP BY 1 ORDER BY 1",
        )
        d["gdpc1_release_map"] = _rows(
            c,
            "SELECT reference_period, scheduled_release, actual_release FROM release_calendar"
            " WHERE indicator_id='gdp_real_level_usa' ORDER BY reference_period",
        )
        d["usa_policy_2026"] = _rows(
            c,
            "SELECT DISTINCT ON (period) period, value, vintage FROM normalized_observations"
            " WHERE indicator_id='policy_rate' AND country_iso3='USA'"
            " AND period >= DATE '2026-01-01' AND period < DATE '2027-01-01'"
            " ORDER BY period, vintage DESC",
        )
        d["usa_policy_latest"] = _rows(
            c,
            "SELECT DISTINCT ON (period) period, value, vintage FROM normalized_observations"
            " WHERE indicator_id='policy_rate' AND country_iso3='USA'"
            " ORDER BY period DESC, vintage DESC LIMIT 3",
        )
        kn = _rows(
            c,
            "SELECT indicator_id FROM source_catalog WHERE code='NY.GDP.MKTP.KN' LIMIT 1",
        )
        d["kn_indicator"] = kn[0]["indicator_id"] if kn else None
        if d["kn_indicator"]:
            d["kn_per_country"] = _rows(
                c,
                "SELECT country_iso3, count(*) n, count(*) FILTER (WHERE value IS NOT NULL) observed,"
                " min(period) pmin, max(period) pmax FROM normalized_observations"
                " WHERE indicator_id=:i GROUP BY 1 ORDER BY 1",
                i=d["kn_indicator"],
            )
            d["kn_usa_chn_common_positive_years"] = _scalar(
                c,
                "WITH r AS (SELECT DISTINCT ON (country_iso3, period) country_iso3, period, value"
                " FROM normalized_observations WHERE indicator_id=:i AND country_iso3 IN ('USA','CHN')"
                " ORDER BY country_iso3, period, vintage DESC),"
                " y AS (SELECT country_iso3, substring(period::text,1,4)::int yr, bool_and(value>0) ok"
                " FROM r WHERE value IS NOT NULL GROUP BY 1,2)"
                " SELECT count(*) FROM (SELECT yr FROM y WHERE ok GROUP BY yr HAVING count(*)=2) t",
                i=d["kn_indicator"],
            )
        d["bis_per_country"] = _rows(
            c,
            "SELECT country_iso3, count(*) n, min(period) pmin, max(period) pmax"
            " FROM normalized_observations WHERE indicator_id='policy_rate_international'"
            " GROUP BY 1 ORDER BY 1",
        )
        d["revision_delta"] = _rows(
            c,
            "WITH v AS (SELECT indicator_id, country_iso3, period, vintage, value,"
            " lag(value) OVER (PARTITION BY indicator_id, country_iso3, period ORDER BY vintage) prev"
            " FROM normalized_observations)"
            " SELECT indicator_id, count(*) FILTER (WHERE prev IS NOT NULL) revised_points,"
            " count(*) FILTER (WHERE prev IS NOT NULL AND value IS DISTINCT FROM prev) value_changed,"
            " count(*) FILTER (WHERE prev IS NOT NULL AND value IS NOT DISTINCT FROM prev) republished_same"
            " FROM v GROUP BY 1 HAVING count(*) FILTER (WHERE prev IS NOT NULL) > 0 ORDER BY 1",
        )
        d["derived_metric_keys"] = _rows(
            c,
            "SELECT metric_key, count(*) n FROM derived_metrics GROUP BY 1 ORDER BY 2 DESC LIMIT 12",
        )
        d["briefing_runs_summary"] = _rows(
            c,
            "SELECT status, model, count(*) n, max(created_at) last_run FROM briefing_runs"
            " GROUP BY 1,2 ORDER BY 3 DESC",
        )
        d["refresh_recent"] = _rows(
            c,
            "SELECT id, trigger, status, series_total, series_failed, started_at, finished_at"
            " FROM refresh_runs ORDER BY id DESC LIMIT 4",
        )
        d["preserved_n"] = _scalar(
            c, f"SELECT count(*) FROM normalized_observations WHERE {_PRESERVED_FILTER}"
        )
        d["preserved_md5"] = _scalar(c, f"{_MD5} WHERE {_PRESERVED_FILTER}")
        d["total_n"] = _scalar(c, "SELECT count(*) FROM normalized_observations")
        d["keys"] = {
            (
                r["indicator_id"],
                r["country_iso3"],
                r["period"].isoformat(),
                r["vintage"].isoformat(),
            ): (None if r["value"] is None else str(r["value"]))
            for r in _rows(
                c,
                "SELECT indicator_id, country_iso3, period, vintage, value FROM normalized_observations",
            )
        }
    return d


def _iso(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


def _clean(o, path="$", seen=None, cycles=None):
    """JSON-safe copy: Decimal->float, dates->iso, sets->sorted; report cycles."""
    from decimal import Decimal

    seen = {} if seen is None else seen
    cycles = [] if cycles is None else cycles
    if isinstance(o, (dict, list, tuple)):
        if id(o) in seen:
            cycles.append(path)
            return "<circular>"
        seen = {**seen, id(o): path}
        if isinstance(o, dict):
            return {
                str(k): _clean(v, f"{path}.{k}", seen, cycles) for k, v in o.items()
            }
        return [_clean(v, f"{path}[{i}]", seen, cycles) for i, v in enumerate(o)]
    if isinstance(o, (set, frozenset)):
        return sorted(_clean(v, path, seen, cycles) for v in o)
    if isinstance(o, Decimal):
        return float(o)
    if hasattr(o, "isoformat"):
        return o.isoformat()
    return o


def main() -> int:
    env = _env_values()
    neon_url = env.get("NEON_DATABASE_URL") or ""
    print(
        f"neon_url_configured={bool(neon_url)} neon_branch_var_present={'NEON_BRANCH' in env}"
    )
    if not neon_url:
        raise SystemExit("REFUSED: no NEON_DATABASE_URL configured; cannot compare")
    nu = make_url(neon_url)
    print(
        f"neon scheme={nu.drivername} ssl={'sslmode' in (nu.query or {})} pooler_host_suffix_ok={str(nu.host).endswith('neon.tech')}"
    )
    # The Neon POOLER rejects statement_timeout in startup options; the audit
    # therefore uses the configured UNPOOLED endpoint of the SAME database
    # (direct connection supports the read-only GUC). Identity is asserted by
    # database name + endpoint prefix, never by printing either URL.
    unpooled = env.get("NEON_DATABASE_URL_UNPOOLED") or ""
    if unpooled:
        uu = make_url(unpooled)
        same_db = uu.database == nu.database
        same_endpoint = str(uu.host).replace("-pooler", "") == str(nu.host).replace(
            "-pooler", ""
        )
        print(f"unooled_endpoint_same_db={same_db} same_endpoint={same_endpoint}")
        if not (same_db and same_endpoint):
            raise SystemExit(
                "REFUSED: unpooled endpoint does not match the configured Neon database"
            )
        neon_url = unpooled
    else:
        _RDONLY["options"] = "-c default_transaction_read_only=on"
    for k in ("NEON_DATABASE_URL", "DATABASE_URL", "FRED_API_KEY"):
        os.environ.pop(k, None)
    lu = make_url(DEFAULT_DATABASE_URL)
    if lu.host not in _LOOPBACK or lu.database != "macropulse":
        raise SystemExit("REFUSED: local default is not the loopback dev DB")
    print(f"local target confirmed loopback db={lu.database}")

    local_eng = _connect(DEFAULT_DATABASE_URL, "LOCAL")
    neon_eng = _connect(neon_url, "NEON")
    try:
        local = collect(local_eng, "LOCAL")
        neon = collect(neon_eng, "NEON")
    finally:
        local_eng.dispose()
        neon_eng.dispose()

    lk, nk = local.pop("keys"), neon.pop("keys")
    neon_only = sorted(set(nk) - set(lk))
    local_only = sorted(set(lk) - set(nk))
    value_diff = sorted(k for k in set(lk) & set(nk) if lk[k] != nk[k])
    diff = {
        "neon_only_keys": len(neon_only),
        "local_only_keys": len(local_only),
        "common_keys_with_different_value": len(value_diff),
        "neon_only_sample": [list(k) for k in neon_only[:25]],
        "local_only_sample": [list(k) for k in local_only[:25]],
        "value_diff_sample": [list(k) + [lk[k], nk[k]] for k in value_diff[:25]],
        "neon_only_by_indicator": dict(
            sorted(
                defaultdict(
                    int,
                    {
                        i: sum(1 for k in neon_only if k[0] == i)
                        for i in {k[0] for k in neon_only}
                    },
                ).items()
            )
        ),
        "local_only_by_indicator": dict(
            sorted(
                defaultdict(
                    int,
                    {
                        i: sum(1 for k in local_only if k[0] == i)
                        for i in {k[0] for k in local_only}
                    },
                ).items()
            )
        ),
    }

    _EVID.mkdir(parents=True, exist_ok=True)
    payload = {"local": local, "neon": neon, "key_diff": diff}
    cycles: list[str] = []
    clean = _clean(payload, cycles=cycles)
    if cycles:
        print(f"WARNING circular containers replaced at: {cycles}")
    (_EVID / "parity.json").write_text(json.dumps(clean, indent=1))

    li = {r["indicator_id"]: r for r in local["norm_per_indicator"]}
    ni = {r["indicator_id"]: r for r in neon["norm_per_indicator"]}
    lines = [
        "# U16.1 parity audit — LOCAL docker PG vs configured Neon (READ-ONLY)",
        "",
        "Both sessions opened with `default_transaction_read_only=on` and asserted",
        "`transaction_read_only = on` before any query. No writes/imports/migrations.",
        "No credential, host, user or connection string is reproduced.",
        "",
        "## Schema / migrations",
        "",
        f"- alembic: LOCAL `{local['alembic']}` · NEON `{neon['alembic']}`",
        f"- table count: LOCAL {len(local['tables'])} · NEON {len(neon['tables'])}",
        f"- tables only LOCAL: {sorted(set(local['tables']) - set(neon['tables']))}",
        f"- tables only NEON: {sorted(set(neon['tables']) - set(local['tables']))}",
        f"- source_system enum: LOCAL {local['enums'].get('source_system')} · NEON {neon['enums'].get('source_system')}",
        "",
        "## Row counts per table",
        "",
        "| table | LOCAL | NEON |",
        "| --- | --- | --- |",
    ]
    for t in sorted(set(local["tables"]) | set(neon["tables"])):
        lines.append(
            f"| {t} | {local['tables'].get(t, 'ABSENT')} | {neon['tables'].get(t, 'ABSENT')} |"
        )
    lines += [
        "",
        "## Indicator coverage (normalized_observations)",
        "",
        "| indicator | L rows | N rows | L countries | N countries | L period range | N period range | L vintages | N vintages | L nulls | N nulls |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for i in sorted(set(li) | set(ni)):
        a, b = li.get(i), ni.get(i)
        fmt = lambda r, k: "-" if r is None else r[k]
        lines.append(
            f"| {i} | {fmt(a, 'n')} | {fmt(b, 'n')} | {fmt(a, 'countries')} | {fmt(b, 'countries')} |"
            f" {fmt(a, 'pmin')}..{fmt(a, 'pmax')} | {fmt(b, 'pmin')}..{fmt(b, 'pmax')} |"
            f" {fmt(a, 'vintages')} | {fmt(b, 'vintages')} | {fmt(a, 'nulls')} | {fmt(b, 'nulls')} |"
        )
    lines += [
        "",
        "## Anchors / totals",
        "",
        f"- preserved set: LOCAL {local['preserved_n']} / {local['preserved_md5']} · NEON {neon['preserved_n']} / {neon['preserved_md5']}",
        f"- normalized total: LOCAL {local['total_n']} · NEON {neon['total_n']}",
        "",
        "## Key-set difference (indicator, country, period, vintage)",
        "",
        f"- NEON-only keys: {diff['neon_only_keys']} · LOCAL-only keys: {diff['local_only_keys']} · same key different value: {diff['common_keys_with_different_value']}",
        f"- NEON-only by indicator: {diff['neon_only_by_indicator']}",
        f"- LOCAL-only by indicator: {diff['local_only_by_indicator']}",
        "",
        "## USA policy rate 2026 (max-vintage resolved)",
        "",
        f"- LOCAL months: {len(local['usa_policy_2026'])} {[r['period'].isoformat() for r in local['usa_policy_2026']]}",
        f"- NEON months: {len(neon['usa_policy_2026'])} {[r['period'].isoformat() for r in neon['usa_policy_2026']]}",
        f"- LOCAL latest: {[(r['period'].isoformat(), r['vintage'].isoformat()) for r in local['usa_policy_latest']]}",
        f"- NEON latest: {[(r['period'].isoformat(), r['vintage'].isoformat()) for r in neon['usa_policy_latest']]}",
        "",
        "## GDPC1 revision chains / replay readiness",
        "",
        f"- LOCAL gdp_real_level_usa revision periods (>1 vintage): {len(local['gdpc1_chains'])}; distinct vintages {len(local['gdpc1_vintages'])}",
        f"- NEON gdp_real_level_usa revision periods (>1 vintage): {len(neon['gdpc1_chains'])}; distinct vintages {len(neon['gdpc1_vintages'])}",
        f"- LOCAL confirmed release mappings: {sum(1 for r in local['gdpc1_release_map'] if r['actual_release'])}/{len(local['gdpc1_release_map'])}",
        f"- NEON confirmed release mappings: {sum(1 for r in neon['gdpc1_release_map'] if r['actual_release'])}/{len(neon['gdpc1_release_map'])}",
        f"- LOCAL vintage batches: {[(b['batch_key'], b['status'], b['n_rows_inserted']) for b in local['vintage_batches']]}",
        f"- NEON vintage batches: {[(b['batch_key'], b['status'], b['n_rows_inserted']) for b in neon['vintage_batches']]}",
        "",
        "## WB NY.GDP.MKTP.KN / indexed eligibility / BIS",
        "",
        f"- KN indicator: LOCAL {local['kn_indicator']} · NEON {neon['kn_indicator']}",
        f"- KN USA+CHN common positive years: LOCAL {local.get('kn_usa_chn_common_positive_years')} · NEON {neon.get('kn_usa_chn_common_positive_years')}",
        f"- KN countries LOCAL: {[(r['country_iso3'], r['n']) for r in local.get('kn_per_country', [])]}",
        f"- KN countries NEON: {[(r['country_iso3'], r['n']) for r in neon.get('kn_per_country', [])]}",
        f"- BIS countries LOCAL: {[(r['country_iso3'], r['n']) for r in local['bis_per_country']]}",
        f"- BIS countries NEON: {[(r['country_iso3'], r['n']) for r in neon['bis_per_country']]}",
        "",
        "## Refresh runs (scheduled sync activity)",
        "",
        f"- LOCAL: {local['refresh_runs']}",
        f"- NEON: {neon['refresh_runs']}",
        "",
        "## Release calendar",
        "",
        f"- LOCAL: {local['release_calendar']}",
        f"- NEON: {neon['release_calendar']}",
        "",
        "## Revision deltas within each store (consecutive vintages, same identity period)",
        "",
        f"- LOCAL: {local['revision_delta']}",
        f"- NEON: {neon['revision_delta']}",
        "",
        "## Cloud-only / local-only operational activity",
        "",
        f"- derived_metrics keys LOCAL: {local['derived_metric_keys']}",
        f"- derived_metrics keys NEON: {neon['derived_metric_keys']}",
        f"- briefing_runs LOCAL: {local['briefing_runs_summary']}",
        f"- briefing_runs NEON: {neon['briefing_runs_summary']}",
        f"- recent refresh_runs LOCAL: {local['refresh_recent']}",
        f"- recent refresh_runs NEON: {neon['refresh_recent']}",
        "",
    ]
    (_EVID / "parity.md").write_text("\n".join(lines))
    print("\n".join(lines[:14]))
    print(
        f"neon_only={diff['neon_only_keys']} local_only={diff['local_only_keys']} value_diff={diff['common_keys_with_different_value']}"
    )
    print(
        f"USA policy 2026 months LOCAL={len(local['usa_policy_2026'])} NEON={len(neon['usa_policy_2026'])}"
    )
    print(f"indicators LOCAL={len(local['indicators'])} NEON={len(neon['indicators'])}")
    print(f"evidence written: {_EVID}/parity.md + parity.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
