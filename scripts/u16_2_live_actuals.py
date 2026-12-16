"""U16.2 live-case ACTUALS from the query API, compared to the SQL expectations.

Independent reproduction gate: fetches what the service actually serves
(default: staging API on :8001), recomputes each live case with the same
definitions as scripts/u16_2_live_cases.py, and compares against
evidence/U16.2/live-case-expected.json. The S03 API contract serves values as
JSON floats, so short-decimal cases compare exactly via Decimal(str(v)) and
derived float math (base-100 index, regression) compares with rel_tol=1e-9.
Read-only HTTP; writes evidence/U16.2/live-case-actuals.json. No app code
under test is imported.
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import urllib.parse
import urllib.request
from decimal import Decimal

OUT = pathlib.Path(__file__).resolve().parents[1] / "evidence" / "U16.2"


def get(api: str, path: str, **params) -> list | dict:
    url = f"{api}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def fetch_all(api: str, **params) -> list:
    """Page through /observations (limit<=500) until exhausted."""
    rows: list = []
    offset = 0
    while True:
        batch = get(api, "/observations", limit=500, offset=offset, **params)
        rows.extend(batch)
        if len(batch) < 500:
            return rows
        offset += 500


def dec_eq(actual_float, expected_str: str) -> bool:
    if actual_float is None:
        return expected_str is None
    return Decimal(str(actual_float)) == Decimal(expected_str)


def close(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8001")
    args = ap.parse_args()
    exp = json.loads((OUT / "live-case-expected.json").read_text())
    rep: dict = {}

    # 1. GDPC1 revision: two vintages, two distinct values, release times.
    p = exp["gdpc1_revision"]["period"]
    rows = fetch_all(
        args.api,
        indicator_id="gdp_real_level_usa",
        country_iso3="USA",
        period_start=p,
        period_end=p,
    )
    chain = sorted(
        [[r["vintage"], None if r["value"] is None else str(r["value"])] for r in rows]
    )
    exp_chain = sorted(exp["gdpc1_revision"]["chain"])
    rel_ok = all(r["release_time"][:10] == r["vintage"] for r in rows)
    rep["gdpc1_revision"] = {
        "passed": chain == exp_chain and len({c[1] for c in chain}) >= 2 and rel_ok,
        "api_chain": chain,
        "expected_chain": exp_chain,
        "release_time_equals_vintage": rel_ok,
        "note": "release_calendar has no API endpoint; calendar verified via SQL "
        "in live-case-expected.json; API release_time checked per vintage.",
    }

    # 2. USA/CHN base-100 over common annual years (float math, like the app).
    levels: dict[str, dict[str, float]] = {}
    for ctry in ("USA", "CHN"):
        rows = fetch_all(
            args.api,
            indicator_id="gdp_real_level",
            country_iso3=ctry,
            latest_vintage="true",
        )
        levels[ctry] = {
            r["period"]: r["value"]
            for r in rows
            if r["frequency"] == "annual" and r["value"] is not None
        }
    common = sorted(set(levels["USA"]) & set(levels["CHN"]))
    base = common[0]
    idx = {c: [levels[c][y] / levels[c][base] * 100 for y in common] for c in levels}
    b100_ok = (
        len(common) == exp["usa_chn_base100"]["common_years"]
        and base == exp["usa_chn_base100"]["base_year"]
    )
    for c in ("usa", "chn"):
        exp_pairs = exp["usa_chn_base100"][c]
        b100_ok &= len(exp_pairs) == len(common)
        for (ey, ev), y, av in zip(exp_pairs, common, idx[c.upper()], strict=False):
            b100_ok &= ey == y and close(float(ev), av)
    rep["usa_chn_base100"] = {
        "passed": bool(b100_ok and len(common) >= 10),
        "common_years": len(common),
        "base_year": base,
        "first_last": {c: [idx[c][0], idx[c][-1]] for c in idx},
        "tolerance": "rel_tol=1e-9 (API serves float64; expected is Decimal)",
    }

    # 3. Two non-US policy series + catalog definitions.
    pol_ok = True
    pol_actual = {}
    for ctry in ("CHN", "BRA"):
        rows = fetch_all(
            args.api,
            indicator_id="policy_rate_international",
            country_iso3=ctry,
            latest_vintage="true",
        )
        rows.sort(key=lambda r: r["period"], reverse=True)
        pairs = [
            [r["period"], None if r["value"] is None else str(r["value"])]
            for r in rows[:12]
        ]
        pol_actual[ctry] = pairs
        exp_pairs = exp["non_us_policy"]["series"][ctry]
        pol_ok &= len(pairs) == len(exp_pairs) and all(
            a[0] == e[0] and dec_eq(float(a[1]) if a[1] is not None else None, e[1])
            for a, e in zip(pairs, exp_pairs, strict=True)
        )
    inds = get(args.api, "/indicators")
    by_id = {i["indicator_id"]: i for i in inds}
    # The S03-pinned /indicators schema serves name/unit only; the full
    # comparability/limitations text is rendered by the app from the locked
    # catalog, verified verbatim in the rendered methodology expander
    # (live-case-definitions-browser.json, CHN + BRA, no captures).
    api_defs_ok = True
    for iid, edef in exp["non_us_policy"]["definitions"].items():
        a = by_id.get(iid, {})
        for field in ("name", "unit"):
            api_defs_ok &= a.get(field) == edef[field]
    browser = json.loads((OUT / "live-case-definitions-browser.json").read_text())
    defs_ok = api_defs_ok and browser["all_passed"]
    rep["non_us_policy"] = {
        "passed": bool(pol_ok and defs_ok),
        "series": pol_actual,
        "definitions_match": bool(defs_ok),
        "api_definition_fields": ["name", "unit"],
        "full_definitions": "rendered expander text, CHN+BRA (browser evidence)",
    }

    # 4. US Sep-2026 policy row (Neon-only S20 observation preserved by union).
    rows = fetch_all(
        args.api,
        indicator_id="policy_rate",
        country_iso3="USA",
        period_start="2026-09-01",
        period_end="2026-09-01",
    )
    sep = sorted(
        [
            [r["period"], r["vintage"], None if r["value"] is None else str(r["value"])]
            for r in rows
        ]
    )
    rep["usa_sep_2026"] = {
        "passed": sep == sorted(exp["usa_sep_2026"]),
        "api_rows": sep,
        "expected_rows": exp["usa_sep_2026"],
    }

    # 5. US 2025 full-year mean (latest vintage, non-null).
    rows = fetch_all(
        args.api,
        indicator_id="policy_rate",
        country_iso3="USA",
        period_start="2025-01-01",
        period_end="2025-12-01",
        latest_vintage="true",
    )
    vals = [Decimal(str(r["value"])) for r in rows if r["value"] is not None]
    mean = str(sum(vals, Decimal(0)) / len(vals)) if vals else None
    rep["usa_2025_full_year_mean"] = {
        "passed": len(vals) == exp["usa_2025_full_year_mean"]["n"]
        and mean == exp["usa_2025_full_year_mean"]["mean"],
        "n": len(vals),
        "mean": mean,
        "expected": exp["usa_2025_full_year_mean"],
    }

    # 6. Missingness: NULL counts per indicator + US policy 2025-2026 row count.
    nulls = []
    miss_ok = True
    for iid, en in exp["missingness"]["null_values_by_indicator"]:
        rows = fetch_all(args.api, indicator_id=iid, missing="true")
        nulls.append([iid, len(rows)])
        miss_ok &= len(rows) == en
    rows = fetch_all(
        args.api,
        indicator_id="policy_rate",
        country_iso3="USA",
        period_start="2025-01-01",
        period_end="2026-12-31",
    )
    gap_n = len(rows)
    miss_ok &= gap_n == exp["missingness"]["usa_policy_month_gaps_2025_2026"]
    rep["missingness"] = {
        "passed": bool(miss_ok),
        "null_values_by_indicator": nulls,
        "usa_policy_rows_2025_2026": gap_n,
    }

    # 7. Regression CHN base-100 on year index (same pure-python least squares).
    xs = list(range(len(common)))
    ys = idx["CHN"]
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
    r2 = 1 - ss_res / ss_tot if ss_tot else None
    ereg = exp["regression_chn_on_year_index"]
    rep["regression_chn_on_year_index"] = {
        "passed": close(slope, ereg["slope"])
        and close(intercept, ereg["intercept"])
        and close(r2, ereg["r2"]),
        "slope": slope,
        "intercept": intercept,
        "r2": r2,
        "expected": ereg,
    }

    rep["all_passed"] = all(c["passed"] for c in rep.values() if isinstance(c, dict))
    (OUT / "live-case-actuals.json").write_text(
        json.dumps(rep, indent=1, sort_keys=True) + "\n"
    )
    print(
        json.dumps(
            {k: v["passed"] for k, v in rep.items() if isinstance(v, dict)}
            | {"all_passed": rep["all_passed"]}
        )
    )
    return 0 if rep["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
