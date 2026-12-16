# U15 contract — GDP Levels and International Rates (RUN r20261215a, innovationlab-upgrade)

Previous accepted checkpoint (verified before any edit): U14
`ddc191db915db87680aca7c2019b6d136e9e8ffe`, tag `macropulse/r20261215a/U14`
(tag object `05b6d022e7567c161551c1876a0af651657223f9`). HEAD == remote
`origin/innovationlab-upgrade` == U14 peeled tag. Working tree clean except the
three PRESERVED untracked post-push receipts (U12/U13/U14) — never staged.
Services up: API :8000 `{"status":"ok","data_mode":"database"}`, dashboard :8130 HTTP 200.

## 1. Objective (U15 prompt + plan §U15)

Enable indexed cross-country GDP paths and an international policy-rate pilot.
- World Bank **constant LCU** GDP levels (`NY.GDP.MKTP.KN`), rebased independently
  to a positive common year: `I(t) = 100 × GDP(t) / GDP(base)`. Growth and level
  IDs stay DISTINCT. Verify all 10 economy mappings.
- BIS `WS_CBPOL` international policy-rate pilot. Fetch **metadata before data**.
  Keep national instrument, area, breaks, aggregation, native frequency and
  provenance explicit. Never splice non-equivalent definitions silently.
- Legend states relative growth; **forbid comparing economy size across different
  local currencies**. Euro-area series label the applicable jurisdiction.
  Month-end and monthly-average are NEVER the same convention.

## 2. Acceptance (must all pass on REAL data; never report incomplete as passed)

1. Two GDP paths (USA + CHN) share **≥ 10 common annual years** and **both == 100.0
   exactly at the common base**. Index math is the UNCHANGED U06 engine.
2. **≥ 2 non-US** policy-rate series are **source-verified** with full definitions
   (instrument, target-vs-effective, time convention, central bank, breaks,
   source, jurisdiction).
3. A **coverage table** (10-economy GDP-level coverage + rate pilot coverage) with
   **gap reasons**, a **same-base sample CSV**, and **two real screenshots**
   (desktop 1440×900 + mobile 390×844).
4. Tests: USA/China, unavailable years, missing & invalid base, monthly mean vs
   end-period, switch countries, export, idempotency, recovery.
5. Every common gate after integration: focused, full pytest, ruff check+format,
   CLI smoke, browser desktop+mobile, real-data acceptance, secret scan.

## 3. Pinned design decisions

- **New indicator `gdp_real_level`** — WB `NY.GDP.MKTP.KN`, annual,
  unit `constant_local_currency`, NSA, direction `higher_is_better`,
  module `traditional-indicators`, `primary_source` system `world_bank`
  countries `None` (all 10; subagent A verifies each mapping/year span).
  **INDEX_ELIGIBLE** (appended 7th; the U06 engine already implements the plan's
  per-country fixed-base index — engine 0-diff). NOT a headline indicator.
  DISTINCT from `gdp_real_growth` (WB annual % growth) and `gdp_real_level_usa`
  (U14 FRED GDPC1 quarterly SAAR USD).
- **New indicator `policy_rate_international`** — BIS `WS_CBPOL` **monthly (M)**,
  unit `percent_per_annum`, NSA, direction `neutral`, module
  `traditional-indicators`, `primary_source` system `bis` countries `None`
  (all 10 present in WS_CBPOL — verified by main read-only coverage probe;
  subagent B source-verifies each definition). **INDEX_EXCLUSIONS** with the
  pinned policy reason (a policy rate can sit near zero; indexing implies
  meaningless relative growth of an instrument). NOT a headline indicator.
  DISTINCT from `policy_rate` (U04 FRED FEDFUNDS US-only effective rate).
- **`bis` added to `SOURCE_SYSTEMS`** (catalog) → flows into the `source_system`
  PostgreSQL enum. Additive alembic `ALTER TYPE source_system ADD VALUE 'bis'`
  (non-destructive; existing values untouched). `db/models.py` enum derives from
  `SOURCE_SYSTEMS` (no new table; 13 tables unchanged).
- **BIS per-country definitions live in the VIEW layer**
  (`views/international_rates.py` registry, source-verified from BIS
  COMPILATION/TITLE/SOURCE_REF attributes) + the raw payload. `NormalizedObservation`
  has NO per-country metadata column and the API/schemas are 0-diff — so NO schema
  change for definitions. The registry records: instrument name, target vs
  effective, time convention (end_of_period vs monthly_average), central bank,
  breaks, source, jurisdiction (euro-area label for DEU), native frequency.
- **Snapshot import** (current retrieval, NOT a vintage chain): a NEW main-only
  `scripts/u15_import.py` reusing the FROZEN pipeline (`persist_raw_series` →
  `normalize_series(frequency=explicit)` → `persist_normalized`) and the U14
  `VintageImportBatch` model + `rollback_import_batch` (manifest-verified, refuses
  altered data) for provenance/rollback. One batch per (indicator, country);
  vintage = retrieval date; `release_time` = the documented S06 retrieval proxy
  (snapshot semantics, same as existing WB indicators — NOT a claimed official
  release). NO `release_calendar` entries (no official release date evidenced).
  Idempotency via `uq_observation_identity`: same-day re-run skips all identities.
- **`ops/refresh.py`**: ADDITIVE bis connector wiring only
  (`default_connector_factory` + `_do_fetch` bis branch, lazy import). The
  revision-diff LOGIC is 0-diff. U15 data is imported deliberately by
  `scripts/u15_import.py`, not by running the scheduler (no automatic schedule).
- **FROZEN / 0-diff vs U14**: whole `api/` layer + pinned S03 schemas, S16 briefing
  engine logic, U10 replay engine, U09 revisions engine, `pipeline/normalize.py`,
  `views/indexing.py` math (only the registry constants extend), U04.1 three chart
  display modes. `HEADLINE_INDICATORS` stays the four.

## 4. DB import safeguards (directive §4 — main only)

Before ANY write: assert the target is the LOCAL docker DB (loopback host,
db `macropulse`, never Neon); create a `pg_dump` recovery snapshot in `/tmp`
(never committed); record the pre-import panel anchor (rows + md5) and assert it
is BYTE-IDENTICAL after import (existing observations/vintages preserved). Import
into isolated staging, verify counts/uniqueness/idempotency, complete provenance
(batch manifest + payload sha256). Rehearse rollback on an ISOLATED disposable
copy (dev never written). `.env.local` is git-ignored; the import loads ONLY
`FRED_API_KEY` if needed and forces DB URLs to the local default (WB/BIS are
keyless). No production write, no paid call, no credential change, no fabricated
data, no destructive migration, no deletion of existing observations.

## 5. Intended paths + NON-OVERLAPPING ownership (directive §3)

MAIN owns shared/coupling + integration + Git (only main runs imports/Git/final checks):
- `src/macropulse/catalog.py` (bis + 2 indicators)
- `src/macropulse/views/indexing.py` (registry: +1 exclusion, +1 eligible)
- `src/macropulse/views/naming.py` (UNIT_DISPLAY + SHORT_NAMES for 2 new)
- `src/macropulse/db/models.py` (enum derives from SOURCE_SYSTEMS; verify)
- `alembic/versions/*_u15_bis_source_system.py` (NEW additive migration)
- `src/macropulse/ops/refresh.py` (additive bis wiring; revision-diff 0-diff)
- `app/dashboard.py` (U15 presentation wiring)
- `scripts/u15_import.py`, `scripts/u15_acceptance.py` (NEW)
- count pins: `tests/test_indexing.py`, `tests/test_ops.py`,
  `tests/test_briefing_view.py`, `tests/test_db_models.py`, naming/labels pins
- `evidence/U15/*` (contract, design-notes, coverage, acceptance, gates, receipts)
- append-only `TASKS.md`, `STATUS.md`, `SESSION_STATE.md`, `docs/decisions.md`,
  `docs/CoBuildLog.md`, `docs/DatabaseContract.md`

SUBAGENT A — WB constant-LCU GDP levels data line (owns ONLY):
- `src/macropulse/views/gdp_levels.py` (NEW coverage/gap/base/CSV helpers + note)
- `tests/test_u15_gdp_levels.py` (NEW)
- `scripts/u15_gdp_probe.py` (NEW read-only WB KN all-10 coverage probe)
- `evidence/U15/gdp-coverage.md` + `gdp-coverage.csv` (sanitized)

SUBAGENT B — BIS international policy-rate data line (owns ONLY):
- `src/macropulse/connectors/bis.py` (NEW SDMX-JSON 2.0 connector, metadata-first)
- `src/macropulse/views/international_rates.py` (NEW per-country definitions registry)
- `tests/test_u15_bis.py`, `tests/test_u15_international_rates.py` (NEW)
- `scripts/u15_bis_probe.py` (NEW read-only BIS metadata+definition probe)
- `evidence/U15/rates-definitions.md` + `rates-coverage.csv` (sanitized)

A and B never edit shared files (catalog/indexing/naming/db/refresh/dashboard) or
each other's files; they IMPORT from catalog. Main never edits A/B's new modules
(reviews only). No duplicate scans: main's coverage probe pins WHICH economies;
A verifies GDP year-spans/mappings, B verifies rate definitions/conventions.

## 6. Checkpoint (after acceptance)

Commit subject EXACTLY `U15: GDP Levels and International Rates` + body +
`Co-Authored-By: Claude <noreply@anthropic.com>` (never `--no-verify`). Push
`origin innovationlab-upgrade` (fast-forward, no force). Annotated tag
`macropulse/r20261215a/U15`. Verify remote branch == HEAD == U15 peeled tag and
ALL 16 tags U01–U15 UNMOVED. Post-push receipt OUTSIDE the commit (untracked,
never staged). Retain U14 + the data snapshot as recovery points. Then auto-proceed
to U16; STOP after U16 (no U17, no merge to main, no deploy, iCloud repo preserved).
