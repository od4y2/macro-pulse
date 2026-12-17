# Database and API Contract (locked in S03, 2026-08-19)

Machine-readable sources of truth: `src/macropulse/db/models.py` (schema) and
`src/macropulse/api/schemas.py` (API contract). Alembic migration
`bcc78be651f0` implements the schema on PostgreSQL 16 (docker-compose);
`c9af6b543047` adds the S17 `refresh_runs` table; `f2a9c4e71b38` adds the U14
`vintage_import_batches` table; `b7e3f1a9c2d4` adds the U15 `bis` value to the
`source_system` enum; `a1b2c3d4e5f6` adds the R03 `briefing_paid_ledger`
table; `c3d4e5f6a7b8` adds the R04 `dataset_generation` table (see the dated
notes below).
The S13 FastAPI service must implement the API contract below without
changing response shapes; changes require a new decision entry.

## Data flow (locked)

```text
Connector (S04/S05) --writes--> raw_observations (immutable, full payload)
    |
    v
Normalization pipeline (S06) --writes--> normalized_observations
    |                                        |
    v                                        v
Release calendar (S07)              data_quality_flags (S07)
    |
    v
Derived metric engine (S08-S12) --writes--> derived_metrics + metric_versions
    |
    v
FastAPI query service (S13) --reads only--> Streamlit (S14) / AI briefing (S16)
```

Module boundaries: connectors write raw only; the pipeline writes normalized
only; the metric engine reads normalized and writes derived + versions; the
API layer is read-only; AI briefings (S16) read validated facts and record
claims with evidence refs. The S17 refresh layer ORCHESTRATES connectors and
the S06 pipeline (writing raw + normalized through them) and additionally
writes its own `refresh_runs` audit rows — it adds no new observation tables
or paths.

## Tables (15)

| Table | Purpose | Key constraints |
|---|---|---|
| countries | locked S01 panel | PK iso3 |
| indicators | locked S02 catalog | PK indicator_id; enum frequency, seasonal_adjustment |
| source_catalog | primary/fallback sources per indicator | unique (system, code, role); enum source_system, verification_status |
| release_calendar | scheduled/actual releases per series | unique (system, country, indicator, reference_period) |
| raw_observations | immutable as-retrieved payloads | FK source; value nullable; full JSON payload |
| normalized_observations | governed observations | unique (indicator, country, period, vintage, source); enum evidence_label; CHECK value NULL requires missing_reason |
| derived_metrics | computed metrics | unique (metric_key, country, period); formula_ref + input ids recorded |
| metric_versions | definition history per metric | unique (metric_id, version) |
| data_quality_flags | explicit quality/missingness flags | FK normalized_observation |
| briefing_runs | one row per AI briefing attempt | model + prompt_version recorded |
| briefing_claims | atomic claims with evidence refs | FK briefing_run; validated flag |
| refresh_runs | one row per scheduled-refresh cycle (S17) | append-only lifecycle; outcomes JSON with closed reason vocabulary |
| vintage_import_batches | one immutable row per deliberate ALFRED vintage-chain import (U14) | unique batch_key; per-vintage manifest JSON with payload sha256 + inserted row ids; status running/succeeded/failed |
| briefing_paid_ledger | one durable reservation per authorized paid-generation attempt (R03) | unique (principal, idempotency_key); nullable FK briefing_runs; status reserved/completed/fallback/failed/pending_reconcile/released; integer minor-unit cost bounds; stored result document for idempotent replay |
| dataset_generation | monotonic committed dataset generation for snapshot revision binding (R04) | single row PK id=1; generation BigInteger NOT NULL default 0; updated_at timestamptz; statement-level AFTER INSERT/UPDATE/DELETE/TRUNCATE triggers on the ten dataset tables bump it in the writer txn; operational audit tables do not bump |

Dated note (S17, 2026-09-10): the twelfth table `refresh_runs` was added by
migration `c9af6b543047` — the operational audit layer. It breaks no S03
lock: observation identity, provenance fields, and evidence governance are
untouched (verified by the unchanged S03 model tests plus the S13 pin).

Dated note (U14, 2026-12-16): the thirteenth table `vintage_import_batches`
was added by additive migration `f2a9c4e71b38` — the immutable provenance
record for a deliberate multi-vintage ALFRED import (`ops/alfred_history.py`),
distinct from the scheduled refresh. It breaks no S03 lock: it adds no
observation table or path, alters no existing table, and writes normalized
rows only through the existing S06 pipeline under the unchanged
`uq_observation_identity` (skip-existing, never update/delete). The manifest
records per-vintage counts, payload sha256 and inserted row ids so
`rollback_import_batch` can remove exactly what a batch added (refusing
altered/missing data). The 12 S03/S17 core entities are unchanged.

Dated note (U15, 2026-12-16): additive migration `b7e3f1a9c2d4` adds the value
`bis` to the `source_system` enum (`ALTER TYPE source_system ADD VALUE 'bis'`),
the source system for the new international policy-rate pilot
(`policy_rate_international`, BIS WS_CBPOL). `SOURCE_SYSTEMS` in `catalog.py` is
now `("fred", "world_bank", "ilostat", "bis")`; `db/models.py` builds the column
type as `Enum(*SOURCE_SYSTEMS)`, so the ORM enum derives from the catalog. This
breaks no S03 lock: it adds no table, alters no existing column shape, and
changes no observation identity/provenance/evidence governance. The catalog
grows from 13 to 15 indicators (`gdp_real_level` — World Bank NY.GDP.MKTP.KN
annual constant-LCU levels, INDEX_ELIGIBLE; `policy_rate_international` — BIS
WS_CBPOL monthly percent_per_annum, INDEX_EXCLUSIONS). The 13 tables are
unchanged. U15 imports verified public observations into the ISOLATED LOCAL dev
DB only (7007 rows: 660 GDP + 6347 rates) through the existing S06 pipeline
under the unchanged `uq_observation_identity` (skip-existing, never
update/delete); the pre-existing 8764-row store stays byte-identical
(md5 `f1690d1101d2ca5321f290d0af022137`). A new `source_system` enum value is a
CODE change: long-running API/Streamlit processes must be restarted to rebuild
`Enum(*SOURCE_SYSTEMS)` / re-import the catalog (a stale process raises
`LookupError: 'bis' is not among the defined enum values` → HTTP 500).

Dated note (R03, 2026-12-17): the fourteenth table `briefing_paid_ledger`
was added by additive migration `a1b2c3d4e5f6` (chain `b7e3f1a9c2d4` →
`a1b2c3d4e5f6`, single head) — the durable paid-generation reservation
ledger closing audit finding S1 (no authorization/quota/idempotency on
`POST /briefing`). REASON: a cross-process guarantee that at most one
real paid LLM call happens per (principal, idempotency_key), within
concurrent-slot and global/per-principal UTC-day cost caps; an
in-memory-only acceptance is forbidden (ARCHITECTURE_TARGET).
COMPATIBILITY: additive only — no S03 observation/provenance column,
table, index or enum is altered (the non-ledger schema was verified
byte-identical before/after on the disposable cluster); the nullable
`briefing_run_id` FK references `briefing_runs.id` (BigInteger,
explicitly typed in the model to match the migration publication).
LOCKING: `pg_advisory_xact_lock` (global day key, then principal day
key — fixed order) serializes reservations; `UNIQUE(principal,
idempotency_key)` is the durable dedup backstop; finalize-once uses a
`FOR UPDATE` row lock; the reservation transaction COMMITS BEFORE any
network egress. UPGRADE: `alembic upgrade head` (transactional DDL);
re-upgrade is a no-op; two concurrent upgrades converge cleanly (one
winner). RECOVERY/ROLLBACK: `downgrade -1` drops the three indexes and
the table, restoring the pre-R03 schema exactly (digest-verified).
OLD-CODE COMPAT: pre-R03 code never reads the table, so both upgrade
and downgrade are safe for the old code path. Verified ONLY within the
run's guarded disposable cluster (88-check migration matrix ALL_TRUE:
revision identity, additive-only, idempotency, publication consistency
incl. types/nullables/PK/unique/FK/indexes, exact downgrade reversal,
concurrent-upgrade convergence); NOT applied to any pre-existing
environment (separate explicit authorization required). Known
pre-existing debt (untouched by R03, recorded for the R05 handoff):
`briefing_claims.briefing_run_id` is inferred Integer in the model while
the initial migration published BigInteger.

Dated note (R04, 2026-12-17): the fifteenth table `dataset_generation`
was added by additive migration `c3d4e5f6a7b8` (chain `a1b2c3d4e5f6` →
`c3d4e5f6a7b8`, single head) — the monotonic committed dataset generation
behind the query service's snapshot revision binding, closing audit
findings A4 (TTL/fixed-schema cache key did not lock a refresh batch; the
dashboard cleared the entire data cache) and E4 (same-version conflicts
resolved by arrival order). REASON: a cross-process guarantee that a
multi-page list read and its count come from ONE committed dataset
snapshot, and that a mid-read publication is detected (HTTP 409) rather
than served as a same-total content swap; an in-memory-only acceptance is
forbidden (ARCHITECTURE_TARGET). COMPATIBILITY: additive only — no S03
observation/provenance column, table, index or enum is altered (the
non-generation schema was verified byte-identical before/after on the
disposable cluster); the ten dataset tables gain statement-level AFTER
INSERT/UPDATE/DELETE/TRUNCATE triggers (triggers are not columns/indexes,
so the published column/index schema is unchanged); the four operational
audit tables (refresh_runs, briefing_runs, briefing_claims,
briefing_paid_ledger) do NOT bump. LOCKING: the trigger UPDATEs the single
generation row inside the writer transaction (row lock serializes
concurrent writers; generation is monotonic per committed transaction);
overlapping-row writers may deadlock (standard PG aborts one — retryable;
the retry owner is the R08 refresh worker, a documented residual).
UPGRADE: `alembic upgrade head` (transactional DDL); re-upgrade is a no-op;
two concurrent upgrades converge cleanly. RECOVERY/ROLLBACK: `downgrade -1`
drops the ten triggers, the function and the table, restoring the pre-R04
schema exactly (digest-verified). OLD-CODE COMPAT: pre-R04 code never reads
the table; readers tolerate a missing seed row as generation 0; old clients
send no pin header and never 409. The revision namespace is
`f"{dbname}.{pg_database OID}"` on PostgreSQL — a LOGICAL restore into a new
database yields a new namespace; a PHYSICAL restore / Neon branch preserving
dbname+OID does not (generation still advances on write, so drift is still
detected — documented limitation). SQLite/create_all test DBs get the bare
table (no triggers, no seed); the cross-process guarantee is PostgreSQL-only.
Verified ONLY within the run's guarded disposable cluster (114-check
migration matrix ALL_TRUE: revision identity/single head, additive-only,
idempotency, publication consistency incl. types/nullables/PK, trigger
coverage 10 tables × 4 events, functional bumps + operational no-bump,
exact downgrade reversal incl. trigger/function removal, namespace OID
distinction, concurrent-upgrade convergence); NOT applied to any
pre-existing environment (separate explicit authorization required).

Governance enforced at the schema level:

1. Every normalized observation carries all nine S01 provenance fields
   (period, release_time, retrieval_time, vintage, unit, frequency,
   seasonal_adjustment, source -> source_id, quality_grade) plus
   evidence_label from the locked five-label vocabulary.
2. A NULL value requires a missing_reason - missingness is never hidden.
3. Vintages are first-class: the same (indicator, country, period) can hold
   multiple vintages and sources without collision.
4. Raw payloads are immutable provenance; normalization never overwrites.

## Cloud deployment constraints (Vercel target)

- Connection strings come from `DATABASE_URL` only (no local assumptions).
- Engine pooling uses SQLAlchemy defaults so a managed provider's pooler
  (e.g., pgBouncer-style transaction pooling) can be injected via URL
  parameters.
- Migrations run via `alembic upgrade head` against the managed database;
  `alembic/env.py` prefers `DATABASE_URL` over `alembic.ini`.
- The schema uses no local-only extensions (no `uuid_ossp`, etc.).

## API contract (implemented in S13)

| Endpoint | Returns |
|---|---|
| `GET /health` | HealthOut: status, data_mode |
| `GET /countries` | list[CountryOut] |
| `GET /indicators` | list[IndicatorOut] |
| `GET /observations?indicator_id&country_iso3&from&to&vintage&evidence_label` | list[ObservationOut] - full provenance per row |
| `GET /metrics/{metric_key}?country_iso3&from&to` | list[MetricOut] with version |
| `GET /briefings/latest?country_iso3` | BriefingOut with claims + evidence refs |

Rules: ObservationOut forbids extra fields (`extra="forbid"`) so unlabelled
data cannot leak; `value: null` is valid output meaning missing; only the
five locked evidence labels are accepted.
