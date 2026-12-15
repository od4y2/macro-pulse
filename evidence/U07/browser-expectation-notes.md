# U07 — browser API-identity expectation: independent re-derivation + float nuance

Main-owned prep (does not touch B's pairing.py / A's charts/labels/summary).
The browser session's gate-16 (in-browser API identity) expectation was
re-derived INDEPENDENTLY in JavaScript (`/tmp/u07_pairs_expect.js`, mirroring
contract.md `build_pair_sample`) and run against the live full-pagination API.
It reproduces EVERY Python real-data pin in `real-data-pins.txt` exactly:

- Phillips USA (unemployment level X / cpi level Y, k=0, annual): **34 pairs**,
  1991-01-01..2024-01-01; hand @2024-01-01 X=4.022 Y=2.94952520485207,
  x_vintage=y_vintage=2026-09-10.
- Okun USA (gdp_real_growth level X / unemployment pp_change Y, k=0, annual):
  **34 pairs**, 1992-01-01..2025-01-01; hand @2025-01-01 X=2.16138195623856
  Y(pp_change)=0.17600000000000016, x_vintage=2026-09-01.
- Policy USA (policy_rate monthly X / cpi_inflation annual Y): incompatible
  (monthly != annual); with annual_mean aggregation **65 pairs**,
  1960-01-01..2024-01-01; hand @2024-01-01 X(annual_mean)=5.1433333333333335
  n_months=12 x_vintage=2026-09-01 all_real=True Y=2.94952520485207;
  full-year @1960-01-01 X=3.2158333333333338 n=12 Y=1.45797598627791.
- Financial inclusion cross-section (internet X / account Y): latest common
  observed period **2024-01-01**, **10 pairs** (BRA CHN DEU GBR IND JPN KOR MEX
  USA ZAF), no exclusions; per-country X/Y match real-data-pins.txt exactly.

## Additional real-data lag pin (calendar-exact lag change, browser step)

Phillips USA at **lag 1** (annual step = 12 months): **33 pairs** (one fewer
than k=0). The earliest Y period 1991-01-01 LOSES its pair because X at
1990-01-01 is absent (x_no_record); the first surviving pair is Y=1992-01-01
paired with X=1991-01-01. This is the real-data analogue of the synthetic
Feb-removed/March-lag-1 test: a lag shifts by EXACT calendar keys, never by row
index, and a missing X period breaks the pair.

## Float nuance — annual-mean summation (IMPORTANT for gate 16)

The venv is **Python 3.13.14**. CPython 3.12+ builtin `sum()` over floats uses
compensated (exactly-rounded) summation, so `sum(vals)/len(vals)` ==
`math.fsum(vals)/len(vals)`. A NAIVE left-to-right JS `reduce((s,r)=>s+r,0)`
differs in the LAST BIT for some years:

- 1960 policy mean: Python `sum`/`fsum` = **3.2158333333333338**; naive JS
  reduce = 3.215833333333333; `statistics.mean` = 3.2158333333333333 (a third
  value — exact-Fraction-then-round).
- 2024 policy mean = **5.1433333333333335** agrees across naive JS, Python
  sum/fsum (the acceptance hand pin is order/algorithm-robust).

Resolution: the browser expectation uses an exactly-rounded `fsum` (Shewchuk)
mirror. Verified: JS-fsum vs Python `sum` (row-sorted contributors) matches
**bit-for-bit across ALL 73 policy years — 0 mismatches** (65 of which pair with
cpi). Contributor order is sorted by period (deterministic); Python `sum` is
order-insensitive here (compensated), so the match holds regardless.

INTEGRATION ACTION: when reviewing B's `aggregate_annual_mean`, confirm it uses
`sum(...)/len(...)` or `math.fsum(...)/len(...)` (both == the fsum mirror). If B
instead uses `statistics.mean`, the browser expectation must mirror THAT
(exact-Fraction) instead — align during contract review. B's AppTest pins use
the same Python computation as the dashboard, so they match the dashboard
exactly regardless; only the cross-language browser expectation needs the mirror.

## Reusable expectation primitives (verified, ready to inline into the u07 session)

`apiObs` (full pagination limit=500 + X-Total-Count + offset) · `latestByPeriod`
(max vintage per (country,period)) · `observedMap`/`transformMap` (level identity;
yoy over 12 months with zero_base guard; pp_change over one freq step) ·
`shiftMonths` (exact calendar, day clamped — mirrors transforms._shift_months) ·
`annualMean` (fsum of OBSERVED members, missing not counted/filled, count
disclosed, vintage=max contributor, all_real iff every contributor real) ·
`timeSeriesPairs` (x_period = shiftMonths(t, -k*step)) · cross-section latest
common observed period. The scatter point count read from the keyed plotly chart
(`.st-key-research-lab-chart .js-plotly-plot`, sum of marker-trace x lengths) must
equal the pairs-table row count and the pinned real-data pair count; the exact
CSV row count == point count is pinned by the AppTest `_download_spy`.
