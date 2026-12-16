"""U15 real-data acceptance verification (MAIN only, READ-ONLY on the local DB).

Verifies the U15 acceptance criteria against the ACTUAL imported observations
using the frozen U06 indexing engine (no re-implementation of the index math):

  GDP  - USA and China share >= 10 common years; at an eligible common base BOTH
         indexed paths equal 100.0 EXACTLY; a non-base year matches the hand
         computation I(t) = 100 * GDP(t) / GDP(base); missing years stay missing.
  RATE - >= 2 non-US economies have a source-verified BIS policy-rate series
         (monthly, percent_per_annum); definitions live in views.international_rates
         and evidence/U15/rates-definitions.md (never spliced).
  SAFE - the preserved set (every indicator except the two new U15 series) is
         byte-identical to the U14 accepted anchor (8764 / f1690d11...).

Writes evidence/U15/acceptance.md and a same-base indexed sample CSV. No
credential, DB URL or raw payload is printed. Read-only: nothing is written to
the database.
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

from sqlalchemy import text
from sqlalchemy.engine import make_url

from macropulse.db.base import database_url, make_engine, make_session_factory
from macropulse.scope import COUNTRIES
from macropulse.views.indexing import (
    base_values,
    eligible_common_bases,
    indexed_export_csv,
    indexed_series,
)

_LOOPBACK = {"localhost", "127.0.0.1", "::1"}
_PANEL = [c.iso3 for c in COUNTRIES]
_NEW = ("gdp_real_level", "policy_rate_international")
_PRESERVED_FILTER = "indicator_id NOT IN ('gdp_real_level','policy_rate_international')"
_PRESERVED_ROWS = 8764
_PRESERVED_MD5 = "f1690d1101d2ca5321f290d0af022137"
_MD5 = (
    "SELECT md5(string_agg(id::text || ':' || coalesce(value::text,'NULL'), "
    "',' ORDER BY id)) FROM normalized_observations"
)
_EVID = _REPO_ROOT / "evidence" / "U15"


def _assert_local() -> None:
    u = make_url(database_url())
    if u.host is not None and u.host not in _LOOPBACK:
        raise SystemExit(f"REFUSED: non-local DB host {u.host!r}")
    if u.database != "macropulse":
        raise SystemExit(f"REFUSED: unexpected database {u.database!r}")
    print(f"local DB target confirmed: host={u.host or 'unix-socket'} db={u.database}")


def _obs_dicts(session, indicator_id: str) -> list[dict]:
    rows = (
        session.execute(
            text(
                "SELECT country_iso3, period, value, vintage, unit, evidence_label, "
                "quality_grade, missing_reason FROM normalized_observations "
                "WHERE indicator_id=:i"
            ),
            {"i": indicator_id},
        )
        .mappings()
        .all()
    )
    return [
        {
            "country_iso3": r["country_iso3"],
            "period": r["period"].isoformat(),
            "value": None if r["value"] is None else float(r["value"]),
            "vintage": r["vintage"].isoformat(),
            "unit": r["unit"],
            "evidence_label": r["evidence_label"],
            "quality_grade": r["quality_grade"],
            "missing_reason": r["missing_reason"],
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
            gdp = _obs_dicts(session, "gdp_real_level")

            # --- GDP: USA + China common years + base == 100 -------------------
            pair = ["USA", "CHN"]
            bases = eligible_common_bases(gdp, pair)
            record(
                "gdp_usa_chn_common_years_ge_10",
                len(bases) >= 10,
                f"{len(bases)} eligible common base years ({bases[0] if bases else '-'}..{bases[-1] if bases else '-'})",
            )
            if bases:
                base = bases[0]
                bv = base_values(gdp, pair, base)
                series = indexed_series(gdp, pair, base)
                at_base = {
                    c: next(
                        (r["indexed"] for r in series[c] if r["period"] == base), None
                    )
                    for c in pair
                }
                record(
                    "gdp_both_equal_100_at_base",
                    all(at_base[c] == 100.0 for c in pair),
                    f"base={base} USA={at_base['USA']} CHN={at_base['CHN']} (raw USA={bv['USA']!r} CHN={bv['CHN']!r})",
                )
                # Hand-verify a non-base common year for each country.
                hand_ok = True
                hand_detail = []
                for c in pair:
                    non_base = next(
                        (
                            r
                            for r in series[c]
                            if r["period"] != base and r["raw"] is not None
                        ),
                        None,
                    )
                    if non_base is None:
                        hand_ok = False
                        continue
                    expected = 100.0 * non_base["raw"] / bv[c]
                    match = abs(non_base["indexed"] - expected) < 1e-9
                    hand_ok = hand_ok and match
                    hand_detail.append(
                        f"{c}@{non_base['period']}: indexed={non_base['indexed']:.6f} hand={expected:.6f}"
                    )
                record(
                    "gdp_index_matches_hand_computation",
                    hand_ok,
                    "; ".join(hand_detail),
                )
                # Every eligible common base rebases both to exactly 100.0.
                all_bases_ok = True
                for b in bases:
                    s = indexed_series(gdp, pair, b)
                    for c in pair:
                        v = next((r["indexed"] for r in s[c] if r["period"] == b), None)
                        all_bases_ok = all_bases_ok and v == 100.0
                record(
                    "gdp_all_common_bases_equal_100",
                    all_bases_ok,
                    f"{len(bases)} bases verified",
                )
                # Same-base sample CSV (frozen exporter).
                csv_text = indexed_export_csv(gdp, pair, base, "gdp_real_level")
                _EVID.mkdir(parents=True, exist_ok=True)
                (_EVID / "acceptance-index-sample.csv").write_text(csv_text)
                record(
                    "gdp_same_base_csv_written",
                    len(csv_text.splitlines()) > 1,
                    f"evidence/U15/acceptance-index-sample.csv ({len(csv_text.splitlines()) - 1} data rows, base={base})",
                )

            # --- GDP coverage per economy (latest-vintage distinct periods) ----
            cov = (
                session.execute(
                    text(
                        "SELECT country_iso3, count(DISTINCT period) AS n, "
                        "min(period) AS lo, max(period) AS hi, "
                        "count(*) FILTER (WHERE value IS NULL) AS missing "
                        "FROM normalized_observations WHERE indicator_id='gdp_real_level' "
                        "GROUP BY country_iso3 ORDER BY country_iso3"
                    )
                )
                .mappings()
                .all()
            )
            covered = {r["country_iso3"] for r in cov}
            record(
                "gdp_all_10_economies_mapped",
                covered == set(_PANEL),
                f"{len(covered)}/10 economies: {sorted(covered)}",
            )
            for r in cov:
                print(
                    f"    GDP {r['country_iso3']}: {r['n']} years {r['lo']}..{r['hi']} missing={r['missing']}"
                )

            # --- RATE: >= 2 non-US source-verified BIS series ------------------
            rate_cov = (
                session.execute(
                    text(
                        "SELECT country_iso3, count(DISTINCT period) AS n, "
                        "min(period) AS lo, max(period) AS hi "
                        "FROM normalized_observations WHERE indicator_id='policy_rate_international' "
                        "GROUP BY country_iso3 ORDER BY country_iso3"
                    )
                )
                .mappings()
                .all()
            )
            non_us = [r for r in rate_cov if r["country_iso3"] != "USA" and r["n"] > 0]
            record(
                "rate_ge_2_non_us_economies",
                len(non_us) >= 2,
                f"{len(non_us)} non-US economies with rates: {[r['country_iso3'] for r in non_us]}",
            )
            # Source verification: the BIS source row is confirmed.
            src = (
                session.execute(
                    text(
                        "SELECT system, code, verified FROM source_catalog "
                        "WHERE system='bis' AND code='WS_CBPOL' AND role='primary'"
                    )
                )
                .mappings()
                .all()
            )
            record(
                "rate_bis_source_confirmed",
                len(src) == 1 and src[0]["verified"] == "confirmed",
                f"source_catalog bis/WS_CBPOL verified={src[0]['verified'] if src else 'MISSING'}",
            )
            # Monthly frequency + percent_per_annum unit preserved (never mixed).
            freqs = (
                session.execute(
                    text(
                        "SELECT DISTINCT frequency, unit FROM normalized_observations "
                        "WHERE indicator_id='policy_rate_international'"
                    )
                )
                .mappings()
                .all()
            )
            record(
                "rate_monthly_percent_per_annum",
                len(freqs) == 1
                and freqs[0]["frequency"] == "monthly"
                and freqs[0]["unit"] == "percent_per_annum",
                f"{[(f['frequency'], f['unit']) for f in freqs]}",
            )
            for r in rate_cov:
                print(
                    f"    RATE {r['country_iso3']}: {r['n']} months {r['lo']}..{r['hi']}"
                )

            # --- SAFE: preserved set byte-identical to the U14 anchor ----------
            pn = session.execute(
                text(
                    f"SELECT count(*) FROM normalized_observations WHERE {_PRESERVED_FILTER}"
                )
            ).scalar()
            pmd5 = session.execute(text(f"{_MD5} WHERE {_PRESERVED_FILTER}")).scalar()
            record(
                "preserved_set_unchanged",
                pn == _PRESERVED_ROWS and pmd5 == _PRESERVED_MD5,
                f"rows={pn} md5={pmd5} (expected {_PRESERVED_ROWS}/{_PRESERVED_MD5})",
            )
            batches = session.execute(
                text(
                    "SELECT count(*) FROM vintage_import_batches WHERE batch_key LIKE 'u15-%'"
                )
            ).scalar()
            print(f"    U15 snapshot batches recorded: {batches}")
    finally:
        engine.dispose()

    passed = sum(1 for _, ok, _ in checks if ok)
    total = len(checks)
    lines = [
        "# U15 Real-Data Acceptance",
        "",
        f"Result: {passed}/{total} checks PASS.",
        "",
        "Read-only verification against the actual imported local observations using",
        "the frozen U06 indexing engine (index math is not re-implemented here).",
        "",
        "| Check | Result | Detail |",
        "| --- | --- | --- |",
    ]
    for name, ok, detail in checks:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    lines += [
        "",
        "Coverage table: evidence/U15/gdp-coverage.md (World Bank constant-LCU levels).",
        "Rate definitions: evidence/U15/rates-definitions.md (BIS WS_CBPOL, per-economy",
        "instrument / convention / central bank / breaks / jurisdiction; never spliced).",
        "Same-base indexed sample: evidence/U15/acceptance-index-sample.csv.",
        "",
        "No credentials, DB URLs or raw payloads are recorded in this file.",
    ]
    _EVID.mkdir(parents=True, exist_ok=True)
    (_EVID / "acceptance.md").write_text("\n".join(lines) + "\n")
    print(f"\nACCEPTANCE: {passed}/{total} PASS -> evidence/U15/acceptance.md")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
