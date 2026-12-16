# U15 Import, Idempotency and Recovery Rehearsal

Main-agent only. All writes targeted the ISOLATED LOCAL development database
(loopback docker `macropulse`); production Neon was never read or written.
Recovery rehearsals ran on DISPOSABLE local copies, never on dev. No
credentials, DB URLs or raw payloads are recorded here.

## Pre-import safeguards
- Recovery snapshot taken BEFORE any write: `/tmp/u15_pre_import_20261216a.dump`
  (sha256 `4b57c1483437a4d7178f0808da08c47d412ff4c86dbbba32c1ac2ebdb8d2f11a`,
  pg_restore --list integrity verified). See recovery-snapshot.txt.
- Preserved baseline verified byte-identical to the U14 accepted anchor:
  8764 rows, md5 `f1690d1101d2ca5321f290d0af022137` (full store);
  8126 rows, md5 `3dfa76d23b54c559f3c30236b47c7472` (panel excl gdp_real_level_usa).
- Additive migration `b7e3f1a9c2d4` applied to the local DB (source_system enum
  gains `bis`; no row altered; preserved anchor re-verified unchanged after).

## Snapshot import (stamp 20261216a)
`scripts/u15_import.py --stamp 20261216a` — 20 immutable batches, per-series
isolation, frozen pipeline (fetch -> raw archive -> normalize with EXPLICIT
catalog frequency -> revision-diff -> persist -> manifest).

| Indicator | Economies | Rows inserted | Notes |
| --- | --- | --- | --- |
| gdp_real_level (WB NY.GDP.MKTP.KN, annual) | 10/10 | 660 | 66 years each, 1960-2025, 0 missing |
| policy_rate_international (BIS WS_CBPOL, monthly) | 10/10 | 6347 | month-end; DEU 606 (1948-07..1998-12); IND 969 (..2026-09); others ..2026-11 |

Total inserted: 7007. Full store 8764 -> 15771.
**Preserved set after import: 8764 / f1690d11... UNCHANGED=True.**

## Idempotency (stamp 20261216b, same-day re-run)
`scripts/u15_import.py --stamp 20261216b` — new immutable batch keys; the
revision-diff found every period unchanged: **total inserted this run = 0**
(all 7007 skipped). Normalized store stays 15771; preserved set unchanged.
The raw retrieval archive accumulates by design (unchanged re-observations are
archived in raw only); the governed normalized revision chain is idempotent.

## Recovery rehearsal (DISPOSABLE copies, never dev)
Post-import dev dumped to `/tmp/u15_post_import.dump` and restored into
disposable local databases.

### Rollback path — `macropulse_u15_restore`
`scripts/u15_rollback_rehearsal.py --mode rollback` over all 40 U15 batch keys
(20261216a + 20261216b). The generic `rollback_import_batch` removed EXACTLY the
manifest-recorded rows (normalized + raw + batch), verifying every recorded
identity/value/vintage/release_time before any delete.

Result after rollback:
```
full_rows=8764  full_md5=f1690d1101d2ca5321f290d0af022137
panel_rows=8126 panel_md5=3dfa76d23b54c559f3c30236b47c7472
release_calendar_rows=15  batches=2  u15_raw_rows=0  u15_normalized_rows=0
U14 ACCEPTED STATE RESTORED: True
```

### Refusal path — `macropulse_u15_refuse`
`--mode refuse`: one manifest-recorded observation value altered (+1.0), then
rollback attempted. Result: `PersistError: recorded observation ... differs from
the manifest (altered data is never deleted) - refusing rollback`;
**nothing deleted: True (rows 15771 -> 15771)**. Verification precedes any delete.

## Acceptance
`scripts/u15_acceptance.py` (read-only, frozen U06 engine): **10/10 PASS** —
see acceptance.md. USA+CHN 66 common years (>=10), both exactly 100.0 at base
1960, hand-computation matches, all 66 common bases == 100.0; 9 non-US
source-verified BIS rate series; monthly/percent_per_annum preserved; preserved
set byte-identical.

## Recovery points retained
- U14 Git tag `macropulse/r20261215a/U14` (ddc191d) — code rollback point.
- `/tmp/u15_pre_import_20261216a.dump` — pre-import DB recovery snapshot.
- Disposable rehearsal copies dropped after verification; dev DB retains the
  accepted U15 import (20 data batches + 20 idempotency no-op batches).
