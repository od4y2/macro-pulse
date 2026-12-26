"""U16.2 independent live-case expectations computed straight from staging SQL.

Read-only on the disposable staging DB; no app code under test is imported
(except the catalog and connection guard). Writes sanitized expected
values to evidence/U16.2/live-case-expected.json for comparison against the
rendered app/API results (smoke requirement 5: independent reproduction).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
from decimal import Decimal

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from macropulse.catalog import CATALOG
from macropulse.db.base import audit_target

OUT = pathlib.Path(__file__).resolve().parents[1] / "evidence" / "U16.2"


def rows(c, sql, **p):
    return c.execute(text(sql), p).all()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.getenv("MACROPULSE_STAGING_URL"))
    args = ap.parse_args()
    eng = create_engine(audit_target("staging", args.url), poolclass=NullPool)
    out: dict = {}
    with eng.connect() as c:
        c.execute(text("SET TRANSACTION READ ONLY"))
        rev = rows(
            c,
            "SELECT period, vintage, value FROM normalized_observations "
            "WHERE indicator_id='gdp_real_level_usa' AND country_iso3='USA' "
            "ORDER BY period, vintage",
        )
        by_period: dict = {}
        for p, v, val in rev:
            by_period.setdefault(p, []).append((v, val))
        multi = {
            p: vs
            for p, vs in by_period.items()
            if len(vs) >= 2 and len({str(x[1]) for x in vs}) >= 2
        }
        pick = max(multi) if multi else None
        out["gdpc1_revision"] = {
            "period": str(pick),
            "chain": [
                [str(v), None if val is None else str(val)] for v, val in multi[pick]
            ]
            if pick
            else [],
            "two_distinct_values": len({str(x[1]) for x in multi[pick]}) >= 2
            if pick
            else False,
            "calendar": [
                [str(r[0]), str(r[1]), None if r[2] is None else str(r[2])]
                for r in rows(
                    c,
                    "SELECT reference_period, scheduled_release, actual_release FROM release_calendar "
                    "WHERE indicator_id='gdp_real_level_usa' AND country_iso3='USA' AND reference_period=:p",
                    p=pick,
                )
            ]
            if pick
            else [],
        }
        levels = {}
        for ctry in ("USA", "CHN"):
            levels[ctry] = {
                str(r[0]): r[1]
                for r in rows(
                    c,
                    "SELECT period, value FROM normalized_observations "
                    "WHERE indicator_id='gdp_real_level' AND country_iso3=:k AND frequency='annual' "
                    "ORDER BY period",
                    k=ctry,
                )
            }
        common = sorted(set(levels["USA"]) & set(levels["CHN"]))
        base = common[0] if common else None
        out["usa_chn_base100"] = {
            "common_years": len(common),
            "ge_ten": len(common) >= 10,
            "base_year": base,
            "usa": [
                [y, str(Decimal(levels["USA"][y]) / Decimal(levels["USA"][base]) * 100)]
                for y in common
            ],
            "chn": [
                [y, str(Decimal(levels["CHN"][y]) / Decimal(levels["CHN"][base]) * 100)]
                for y in common
            ],
        }
        pol = {}
        for ctry in ("CHN", "BRA"):
            pol[ctry] = [
                [str(r[0]), None if r[1] is None else str(r[1])]
                for r in rows(
                    c,
                    "SELECT period, value FROM normalized_observations "
                    "WHERE indicator_id='policy_rate_international' AND country_iso3=:k "
                    "ORDER BY period DESC LIMIT 12",
                    k=ctry,
                )
            ]
        defs = {
            i.indicator_id: {
                "name": i.name,
                "unit": i.unit,
                "comparability_notes": i.comparability_notes,
                "limitations": i.limitations,
            }
            for i in CATALOG
            if i.indicator_id
            in ("policy_rate_international", "policy_rate", "gdp_real_level")
        }
        out["non_us_policy"] = {"series": pol, "definitions": defs}
        out["usa_sep_2026"] = [
            [str(r[0]), str(r[1]), None if r[2] is None else str(r[2])]
            for r in rows(
                c,
                "SELECT period, vintage, value FROM normalized_observations "
                "WHERE indicator_id='policy_rate' AND country_iso3='USA' "
                "AND period >= DATE '2026-09-01' AND period < DATE '2026-10-01' ORDER BY vintage",
            )
        ]
        fy = [
            r[0]
            for r in rows(
                c,
                "SELECT value FROM normalized_observations WHERE indicator_id='policy_rate' "
                "AND country_iso3='USA' AND period >= DATE '2025-01-01' AND period < DATE '2026-01-01' "
                "AND value IS NOT NULL ORDER BY period",
            )
        ]
        out["usa_2025_full_year_mean"] = {
            "n": len(fy),
            "mean": str(sum(fy, Decimal(0)) / len(fy)) if fy else None,
        }
        out["missingness"] = {
            "null_values_by_indicator": [
                [r[0], r[1]]
                for r in rows(
                    c,
                    "SELECT indicator_id, count(*) FROM normalized_observations WHERE value IS NULL "
                    "GROUP BY indicator_id ORDER BY 1",
                )
            ],
            "usa_policy_month_gaps_2025_2026": rows(
                c,
                "SELECT count(*) FROM normalized_observations WHERE indicator_id='policy_rate' "
                "AND country_iso3='USA' AND period >= DATE '2025-01-01' AND period < DATE '2027-01-01'",
            )[0][0],
        }
        xs = list(range(len(common)))
        ys = [
            float(Decimal(levels["CHN"][y]) / Decimal(levels["CHN"][base]) * 100)
            for y in common
        ]
        n = len(xs)
        mx, my = sum(xs) / n, sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs)
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
        slope = sxy / sxx
        intercept = my - slope * mx
        ss_res = sum(
            (y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys, strict=True)
        )
        ss_tot = sum((y - my) ** 2 for y in ys)
        out["regression_chn_on_year_index"] = {
            "slope": slope,
            "intercept": intercept,
            "r2": 1 - ss_res / ss_tot if ss_tot else None,
        }
    eng.dispose()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "live-case-expected.json").write_text(
        json.dumps(out, indent=1, sort_keys=True, default=str) + "\n"
    )
    print(
        json.dumps(
            {
                "gdpc1_period": out["gdpc1_revision"]["period"],
                "two_values": out["gdpc1_revision"]["two_distinct_values"],
                "common_years": out["usa_chn_base100"]["common_years"],
                "sep2026_rows": len(out["usa_sep_2026"]),
                "mean_2025": out["usa_2025_full_year_mean"]["mean"],
                "r2": out["regression_chn_on_year_index"]["r2"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
