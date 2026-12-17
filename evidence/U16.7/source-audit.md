# U16.7 · Releases and Economic Timeline — source audit (role C, main)

Read-only audit over EXISTING stored data on both isolated DBs. NO live provider call,
NO new scheduled fetch, NO production write. Credentials substituted inline, never printed.
Cross-checked against the documented FRED release-53 official dates
(`evidence/U14/import-receipt.txt`: GDPC1 pilot, 638 rows, 15 release_calendar entries).

## Confirmed-release reality (both DBs identical)

| DB | GDPC1 rows | confirmed (release_time <> retrieval_time) | release_calendar entries |
| --- | --- | --- | --- |
| local docker :5432/macropulse | 638 | 638 | 15 |
| staging union :5435/staging | 638 | 638 | 15 |

Confirmed official release dates exist ONLY for `gdp_real_level_usa` (FRED GDPC1, release 53).
Every GDPC1 row has `release_time = vintage date` (CONFIRMED, DATE precision, midnight UTC) and
`retrieval_time = 2026-12-16` (the single ingestion instant) — so release <> retrieval for all 638.
The staging union INCLUDES the GDPC1 pilot → the targeted browser smoke runs on **staging** (preferred).

## Retrieval-proxy series are archive-only (replay-exclusion scenario)

| Series (USA) | rows | confirmed | verdict |
| --- | --- | --- | --- |
| gdp_real_growth | 66 | 0 | ARCHIVE-ONLY (release_time == retrieval_time → ingestion proxy) |
| cpi_inflation | 97 | 0 | ARCHIVE-ONLY (proxy) |
| unemployment_rate | 66 | 0 | ARCHIVE-ONLY (proxy) |

These series MUST NOT enter historical replay (no confirmed publication date). The honest
real-data state for them is `archive_state = unavailable` in `replay_at_cutoff`; the timeline
labels their stored updates as "stored update", NEVER as a publication date.

## GDPC1 2024Q1 — the canonical three-cutoff quarter (31 vintages, 6 distinct values)

All retrieval = 2026-12-16; release = vintage date (CONFIRMED). `release_calendar` for
reference_period 2024-01-01 lists the official actual_release **2024-04-25** (matches the
first confirmed release below).

| release (confirmed, UTC date) | value (billions chained 2017 USD SAAR) | meaning |
| --- | --- | --- |
| 2024-04-25 | 22768.866 | advance estimate — FIRST confirmed release |
| 2024-05-30 | 22749.846 | second estimate — VERIFIED revision, delta **−19.020** |
| 2024-06-27 / 07-25 / 08-29 | 22758.752 | third estimate + repeats |
| 2024-09-26 … 2025-08-28 | 23053.545 | annual + repeats |
| 2025-09-25 … 2026-08-26 | 23082.119 | annual + repeats |
| 2026-09-30 / 10-29 / 11-25 | 23115.975 | latest annual + repeats |

### Three cutoffs (via `three_timepoints`, reused UNCHANGED)
- **before_release = 2024-04-24** (first_release − 1 day): no confirmed release ≤ cutoff →
  `unavailable`. The 22768.866 advance is NOT visible (NO look-ahead).
- **after_first_release = 2024-04-25**: selection = **22768.866** (advance, first confirmed).
- **after_revision = 2024-05-30**: first LATER confirmed release with a DIFFERENT value →
  selection = **22749.846**, delta = 22749.846 − 22768.866 = **−19.020** (exact).

These are the browser-smoke u167 pins. `display_value` rounds half-up to 2 dp (−19.02);
the exact Decimal delta is −19.020; browser reconcile tolerance ±0.0051. The revision is
VERIFIED iff both releases exist AND delta is not None (both hold here).

## Date-kind separation (display AND ordering)
Four distinct kinds, never conflated: observation period (2024-01-01) / confirmed publication
(2024-04-25, 2024-05-30, …) / stored vintage (the vintage date) / retrieval time (2026-12-16).
Ordering uses confirmed publication when present, else stored vintage; retrieval time NEVER
promotes an event to a publication. Repeated ingestion (same identity, same value) dedups
latest-wins; `timestamp_conflict` flags uncertain order, never silently reorders.

## Boundary / timezone conventions (pinned by existing engines)
- Cutoff = UTC DAY inclusive: `release.astimezone(UTC).date() <= cutoff`.
- Confirmed ONLY when `release_time != retrieval_time` as UTC instants; equal-even-different-
  offsets = ingestion proxy → excluded AND reported, never a publication.
- Duplicate snapshot identity → latest confirmed wins (order-independent).
- Confirmed releases are DATE precision; the as-of alignment policy (market sessions) rejects
  unknown precision and never imputes a non-trading date — isolated from this annual macro logic.

No live provider call was made. No production write. No credentials printed. Audit read-only.
