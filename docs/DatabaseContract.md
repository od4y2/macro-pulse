# Database and API Contract (locked in S03, 2026-08-19)

Machine-readable sources of truth: `src/macropulse/db/models.py` (schema) and
`src/macropulse/api/schemas.py` (API contract). Alembic migration
`bcc78be651f0` implements the schema on PostgreSQL 16 (docker-compose);
`c9af6b543047` adds the S17 `refresh_runs` table; `f2a9c4e71b38` adds the U14
`vintage_import_batches` table; `b7e3f1a9c2d4` adds the U15 `bis` value to the
`source_system` enum (see the dated notes below).
The S13 FastAPI service must implement the API contract below without
changing response shapes; changes require a new decision entry.

## 0.1.8 additions

The following changes extend the original contract. Existing API payloads keep their shapes. Query clients may pin the `X-Dataset-Revision` returned by health and data reads with `X-Dataset-Revision-Pin`. A mismatch returns HTTP 409 before any page data. Public briefing generation also validates the pin.

| Migration | Database behavior |
| --- | --- |
| `ae410001` | `derived_metrics.published` defaults to true for existing rows. `metric_publications` appends point transitions with independent evidence snapshots. Only published, versioned points count in the metrics API. |
| `ae410002` | `refresh_lease` stores a monotonic epoch and database-clock expiry across refresh commits. |
| `ae410003` | `dataset_generation` stores a namespace and transactionally updated counter. Statement triggers cover countries, indicators, sources, normalized data, calendar, metrics and versions. Preserve the singleton during cleanup. Rotate its namespace when restoring a database. |
| `ae410004` | `raw_responses` stores one response per nonempty retrieval. New `raw_observations.response_id` references the response, with point metadata in `payload`. Legacy JSON stays intact. Read `RawObservation.payload` for either representation. |
| `ae410005` | `generation_reservations` tracks offline simulation units by trusted principal and request key. The default public service creates no reservations. |

Row import manifests with `format_version=2` carry the response ID and a digest. Legacy entries carry inline bodies. Union manifests are separate and use `inserted_keys` with logical source, country, indicator, period and vintage. Only the row import format is accepted by the rollback helper. Preserve both formats on application rollback.

## Data flow (locked)

```text
Connector (S04/S05) --writes--> raw_observations + raw_responses (immutable)
    |
    v
Normalization pipeline (S06) --writes--> normalized_observations
    |                                        |
    v                                        v
Release calendar (S07)              data_quality_flags (S07)
    |
    v
Derived metric engine (S08-S12) --writes--> derived_metrics + metric_versions + metric_publications
    |
    v
FastAPI query service (S13) --reads only--> Streamlit (S14) / AI briefing (S16)
```

Connectors persist provider responses and raw points. The normalization
pipeline writes normalized data. Metric derivation and publication record
values, definitions and publication history. Data queries are read-only.
Briefing requests record adjudicated claims and evidence references.
The offline simulator also reserves units. Refresh workers acquire a
database lease and maintain the `refresh_runs` audit trail.

## Tables

| Table | Purpose | Key constraints |
|---|---|---|
| countries | locked S01 panel | PK iso3 |
| indicators | locked S02 catalog | PK indicator_id; enum frequency, seasonal_adjustment |
| source_catalog | primary/fallback sources per indicator | unique (system, code, role); enum source_system, verification_status |
| release_calendar | scheduled/actual releases per series | unique (system, country, indicator, reference_period) |
| raw_responses | immutable provider response | Original text, SHA-256 and retrieval time |
| raw_observations | immutable point and metadata | Source FK, nullable value, shared response FK or legacy inline payload |
| normalized_observations | governed observations | unique (indicator, country, period, vintage, source); enum evidence_label; CHECK value NULL requires missing_reason |
| derived_metrics | computed metrics | Unique (metric_key, country, period), formula, input IDs and publication flag |
| metric_publications | point publication history | Independent snapshot with status, source evidence and timestamp |
| refresh_lease | shared refresh ownership | Epoch and expiry in the database |
| dataset_generation | data read consistency | Singleton namespace and generation counter |
| generation_reservations | offline simulator reservations | Unique (principal, request_key) with digest, units and state |
| metric_versions | definition history per metric | unique (metric_id, version) |
| data_quality_flags | explicit quality/missingness flags | FK normalized_observation |
| briefing_runs | one row per AI briefing attempt | model + prompt_version recorded |
| briefing_claims | atomic claims with evidence refs | FK briefing_run; validated flag |
| refresh_runs | one row per scheduled-refresh cycle (S17) | append-only lifecycle; outcomes JSON with closed reason vocabulary |
| vintage_import_batches | one immutable row per deliberate ALFRED vintage-chain import (U14) | unique batch_key; per-vintage manifest JSON with payload sha256 + inserted row ids; status running/succeeded/failed |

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
