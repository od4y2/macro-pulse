"""U16 real-data acceptance verification (MAIN only, READ-ONLY on the local DB).

U16 is a presentation unit: it writes NOTHING to the database. This script
verifies the U16 acceptance criteria against the ACTUAL served observations,
DB-direct (independent of the API/browser path), and proves the data is
untouched:

  SAFE   - the preserved set (every indicator except the two U15 series) is
           byte-identical to the accepted anchor (8764 / f1690d11...); the
           full normalized store is still 15771 rows; the live API total
           matches the local DB (LOCAL confirmed).
  ANNUAL - the NEW common-annual basis (views.annual_comparison) on REAL USA
           policy_rate data: the latest 12-complete-month year and its mean
           match an independent SQL max-vintage resolution + hand sum/12;
           the partial current year is NAMED (8/12, missing Sep..Dec), never
           partial-averaged; adding an economy with no complete year empties
           the intersection with the explicit recovery message.
  MIXED  - cpi_inflation latest-available dates genuinely differ across
           economies (USA vs the rest) and mixed_latest_dates_message names
           each economy's own date.
  SURVEY - BRA account_ownership_pct still has exactly the 5 observed waves
           (the 0/0/4 bridge case the browser session re-verifies visually).

Writes evidence/U16/acceptance.md. No credential, DB URL or raw payload is
printed. Read-only: nothing is written to the database.
"""

from __future__ import annotations

import os
import sys
from contextlib import closing
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import httpx
from sqlalchemy import text
from sqlalchemy.engine import make_url

from macropulse.db.base import database_url, make_engine, make_session_factory
from macropulse.views.annual_comparison import (
    annual_coverage_note,
    annual_incompatible_coverage,
    common_annual_bars,
    common_complete_years,
    complete_year_means,
    latest_common_complete_year,
    mixed_latest_dates_message,
    no_common_annual_message,
)

_LOOPBACK = {"localhost", "127.0.0.1", "::1"}
_PRESERVED_FILTER = "indicator_id NOT IN ('gdp_real_level','policy_rate_international')"
_PRESERVED_ROWS = 8764
_PRESERVED_MD5 = "f1690d1101d2ca5321f290d0af022137"
_TOTAL_ROWS = 15771
_MD5 = (
    "SELECT md5(string_agg(id::text || ':' || coalesce(value::text,'NULL'), "
    "',' ORDER BY id)) FROM normalized_observations"
)
_EVID = _REPO_ROOT / "evidence" / "U16"
_API = os.environ.get("MACROPULSE_API_URL", "http://127.0.0.1:8000")


def _assert_local() -> None:
    u = make_url(database_url())
    if u.host is not None and u.host not in _LOOPBACK:
        raise SystemExit(f"REFUSED: non-local DB host {u.host!r}")
    if u.database != "macropulse":
        raise SystemExit(f"REFUSED: unexpected database {u.database!r}")
    print(f"local DB target confirmed: host={u.host or 'unix-socket'} db={u.database}")


def _obs_dicts(session, indicator_id: str, country: str | None = None) -> list[dict]:
    sql = (
        "SELECT country_iso3, period, value, vintage, unit, frequency, "
        "evidence_label, quality_grade FROM normalized_observations "
        "WHERE indicator_id=:i"
    )
    params: dict = {"i": indicator_id}
    if country is not None:
        sql += " AND country_iso3=:c"
        params["c"] = country
    rows = session.execute(text(sql), params).mappings().all()
    return [
        {
            "country_iso3": r["country_iso3"],
            "period": r["period"].isoformat(),
            "value": None if r["value"] is None else float(r["value"]),
            "vintage": r["vintage"].isoformat(),
            "unit": r["unit"],
            "frequency": r["frequency"],
            "evidence_label": r["evidence_label"],
            "quality_grade": r["quality_grade"],
        }
        for r in rows
    ]


def main() -> int:
    os.environ.pop("NEON_DATABASE_URL", None)
    os.environ.pop("DATABASE_URL", None)
    _assert_local()
    engine = make_engine(database_url())
    factory = make_session_factory(engine)
    checks: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    try:
        with closing(factory()) as session:
            # --- SAFE: preserved store + total + API parity -------------------
            preserved_n = session.execute(
                text(
                    "SELECT count(*) FROM normalized_observations "
                    f"WHERE {_PRESERVED_FILTER}"
                )
            ).scalar_one()
            preserved_md5 = session.execute(
                text(f"{_MD5} WHERE {_PRESERVED_FILTER}")
            ).scalar_one()
            record(
                "preserved_store_unchanged",
                preserved_n == _PRESERVED_ROWS and preserved_md5 == _PRESERVED_MD5,
                f"rows={preserved_n} md5={preserved_md5} (anchor {_PRESERVED_ROWS}/{_PRESERVED_MD5})",
            )
            total_n = session.execute(
                text("SELECT count(*) FROM normalized_observations")
            ).scalar_one()
            record(
                "normalized_total_unchanged",
                total_n == _TOTAL_ROWS,
                f"rows={total_n} (anchor {_TOTAL_ROWS}); U16 wrote NOTHING to the DB",
            )
            with httpx.Client(timeout=30) as client:
                r = client.get(f"{_API}/observations", params={"limit": 1})
                api_total = int(r.headers.get("X-Total-Count", "-1"))
            record(
                "api_total_matches_local_db",
                r.status_code == 200 and api_total == total_n,
                f"API X-Total-Count={api_total} == local DB {total_n} (LOCAL confirmed)",
            )

            # --- ANNUAL: SQL-independent complete-year mean (USA policy_rate) -
            sql_years = (
                session.execute(
                    text(
                        "WITH resolved AS ("
                        "  SELECT DISTINCT ON (period) period, value, vintage"
                        "  FROM normalized_observations"
                        "  WHERE indicator_id='policy_rate' AND country_iso3='USA'"
                        "    AND frequency='monthly'"
                        "  ORDER BY period, vintage DESC"
                        ") "
                        "SELECT substring(period::text,1,4)::int AS yr,"
                        "  count(*) FILTER (WHERE value IS NOT NULL) AS observed,"
                        "  avg(value) FILTER (WHERE value IS NOT NULL) AS mean"
                        " FROM resolved GROUP BY yr ORDER BY yr"
                    )
                )
                .mappings()
                .all()
            )
            sql_complete = {
                int(r["yr"]): float(r["mean"]) for r in sql_years if r["observed"] == 12
            }
            sql_latest = max(sql_complete) if sql_complete else None
            usa_rows = _obs_dicts(session, "policy_rate", "USA")
            means = complete_year_means(usa_rows, ["USA"])["USA"]
            module_latest = latest_common_complete_year(usa_rows, ["USA"])
            same_years = set(means) == set(sql_complete)
            same_means = all(
                abs(means[y]["mean"] - sql_complete[y]) < 1e-12 for y in sql_complete
            )
            record(
                "annual_complete_years_match_sql",
                same_years and module_latest == sql_latest,
                f"module years={sorted(means)} latest={module_latest}; "
                f"SQL latest={sql_latest} ({len(sql_complete)} complete years)",
            )
            record(
                "annual_mean_matches_sql",
                same_means and sql_latest is not None,
                f"latest common complete year {sql_latest}: "
                f"module mean={means[sql_latest]['mean']!r} "
                f"SQL avg={sql_complete[sql_latest]!r} (12 observed month-end values)",
            )
            bars = common_annual_bars(usa_rows, ["USA"], sql_latest)
            record(
                "annual_bar_entry_matches_mean",
                len(bars) == 1
                and bars[0]["period"] == str(sql_latest)
                and abs(bars[0]["value"] - sql_complete[sql_latest]) < 1e-12
                and bars[0]["country"] == "USA",
                f"bar country={bars[0]['country']} period={bars[0]['period']} "
                f"value={bars[0]['value']!r} unit={bars[0]['unit']}",
            )
            coverage = annual_incompatible_coverage(usa_rows, ["USA"])
            partial = {c["year"]: c for c in coverage}
            note = annual_coverage_note(coverage)
            record(
                "partial_year_named_never_averaged",
                2026 in partial
                and partial[2026]["observed_months"] == 8
                and partial[2026]["missing_months"] == (9, 10, 11, 12)
                and "USA 2026 — 8/12 months observed, missing Sep, Oct, Nov, Dec"
                in note
                and 2026 not in means,
                f"2026: {partial.get(2026, {}).get('observed_months')}/12 observed, "
                f"missing {partial.get(2026, {}).get('missing_months')}; "
                "excluded from the annual basis (never partial-averaged)",
            )
            no_common = no_common_annual_message(usa_rows, ["USA", "BRA"])
            record(
                "no_common_annual_explicit",
                common_complete_years(usa_rows, ["USA", "BRA"]) == []
                and "No common complete annual year." in no_common
                and "BRA: none" in no_common,
                "USA+BRA: intersection empty; message names each economy's "
                "latest complete year (BRA: none) - never a mixed-year comparison",
            )

            # --- MIXED: cpi latest-available dates differ ---------------------
            cpi_rows = _obs_dicts(session, "cpi_inflation")
            latest: dict[str, dict] = {}
            for o in cpi_rows:
                if o["value"] is None:
                    continue
                cur = latest.get(o["country_iso3"])
                if cur is None or (o["period"], o["vintage"]) > (
                    cur["period"],
                    cur["vintage"],
                ):
                    latest[o["country_iso3"]] = o
            entries = [
                {"country": c, "period": latest[c]["period"]} for c in sorted(latest)
            ]
            msg = mixed_latest_dates_message(entries)
            usa_date = latest.get("USA", {}).get("period")
            others = {e["period"] for e in entries if e["country"] != "USA"}
            record(
                "cpi_mixed_latest_dates_named",
                msg is not None
                and usa_date == "2024-01-01"
                and others == {"2025-01-01"}
                and f"USA {usa_date}" in msg
                and "not a common-period comparison" in msg,
                f"USA latest={usa_date}; other economies={sorted(others)}; "
                "notice names each economy's own date",
            )

            # --- SURVEY: BRA account_ownership 5 observed waves ---------------
            waves = (
                session.execute(
                    text(
                        "SELECT DISTINCT period FROM normalized_observations"
                        " WHERE indicator_id='account_ownership_pct'"
                        "   AND country_iso3='BRA' AND value IS NOT NULL"
                        " ORDER BY period"
                    )
                )
                .scalars()
                .all()
            )
            wave_years = [p.year for p in waves]
            record(
                "bra_survey_five_observed_waves",
                wave_years == [2011, 2014, 2017, 2021, 2024],
                f"observed waves={wave_years} (the 0/0/4 gap-bridge case; "
                "browser session re-verifies markers/bridges per display mode)",
            )
    finally:
        engine.dispose()

    passed = sum(1 for _, ok, _ in checks if ok)
    lines = [
        "# U16 real-data acceptance (DB-direct, read-only, measured 2026-12-16)",
        "",
        f"**{passed}/{len(checks)} PASS.** U16 is a presentation unit: NOTHING was",
        "written to the database; the preserved store and total are byte-identical",
        "to the U15 accepted anchors. The common-annual basis was verified against",
        "an INDEPENDENT SQL max-vintage resolution on real USA policy_rate data.",
        "",
        "| Check | Result | Detail |",
        "| --- | --- | --- |",
    ]
    for name, ok, detail in checks:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    lines += [
        "",
        "No credential, DB URL or raw provider payload is recorded here. The live",
        "browser session (evidence/U16/browser/) independently re-derives the annual",
        "mean from the API and checks the rendered bar, mixed-date notice, coverage",
        "note, Brazil 0/0/4 bridges and byte-identical exports.",
        "",
    ]
    _EVID.mkdir(parents=True, exist_ok=True)
    (_EVID / "acceptance.md").write_text("\n".join(lines))
    print(f"\n{passed}/{len(checks)} checks passed; evidence/U16/acceptance.md written")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
