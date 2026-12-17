# Query Service (S13)

The FastAPI query service exposes the normalized database through the
S03-pinned response contract (`src/macropulse/api/schemas.py`,
implemented unchanged). Provenance travels with every value: an
observation is never served as a bare number.

Run locally (Docker Postgres up, `PYTHONPATH=src`):

```bash
.venv/bin/python -m uvicorn macropulse.api.main:app --port 8000
```

Interactive docs at `/docs` (FastAPI auto-generated).

## Layout

| File | Role |
|---|---|
| `src/macropulse/api/main.py` | `create_app()` factory, `/health` |
| `src/macropulse/api/deps.py` | per-request DB session dependency (`get_session`, `DbSession`) |
| `src/macropulse/api/routes.py` | data endpoints (R04: snapshot-guarded) |
| `src/macropulse/api/snapshot.py` | R04 dataset-revision pin/409 guard, `/dataset-revision`, `/diagnostics` |
| `src/macropulse/api/methodology.py` | methodology endpoints |
| `src/macropulse/api/briefing.py` | briefing generation + audit-read endpoints |
| `src/macropulse/api/schemas.py` | S03-pinned response shapes (unchanged) |

The session factory is injected at `create_app(session_factory=...)` and
stored on `app.state`; tests bind the service to the dedicated test
database through `app.dependency_overrides[get_session]`. The briefing
endpoints additionally accept an injectable LLM prose source via
`create_app(llm_source_factory=...)` (tests supply a fake; production
builds `HttpLlmSource` from the environment at call time — see
docs/AIBriefing.md).

## Pagination (all list endpoints)

- `limit` — page size, default 50, max 500 (`422` outside `[1, 500]`)
- `offset` — rows skipped, default 0, `422` if negative
- `X-Total-Count` response header — unpaginated count of the filtered set
- Ordering is deterministic (e.g. observations by indicator, country,
  period, vintage, id), so paging is stable

### Client completeness contract (R02/A1)

`QueryServiceClient._get_all` (`src/macropulse/views/client.py`) returns a
**complete verified list or a typed `QueryServiceError`** — never a silent
partial result. The legacy loop broke on an empty page *before* consulting
the announced total, so a first page of 100 rows announcing 101 followed by
an empty page silently returned 100 (audit A1). The contract now:

- parses **one nonnegative integer** from `X-Total-Count` on **page one**
  and pins it as `expected_total`; every subsequent page must carry the
  **same** count (a missing or changed count is count drift → error);
- advances `offset` by the **actual page length** until it equals
  `expected_total` exactly; the returned length always equals the total;
- **zero total + empty first page succeeds** (`[]` — a legitimate empty
  result, distinct from a failed retrieval);
- rejects an **early empty / nonprogress** page (`len == 0` while
  `offset < total`), an **oversized** page (`len > page_size`), an
  **overrun** (`offset > total`, error message contains `more rows`), and a
  **malformed body** (non-list JSON / decode error);
- rejects **duplicate row identities** within or across pages (even when
  the non-identity values changed), discarding the whole accumulator. The
  identity tuples are: `/countries` → `(iso3)`; `/indicators` →
  `(indicator_id)`; `/observations` → `(indicator_id, country_iso3,
  period, vintage, source.system, source.code, source.role)`; `/metrics` →
  `(metric_key, country_iso3, period)`. Identity tracking is best-effort:
  a row that is not a dict, or a dict missing an identity key, is counted
  but not collision-checked (this keeps synthetic mechanics fixtures
  working; real first-party rows always carry full identities);
- **fails closed** on a missing `X-Total-Count` for a non-empty first-party
  first page. The one accepted legacy exception is an **empty** first page
  with no header, an explicitly isolated **unverified** path returning `[]`
  (empty, so it carries no research data); a headerless non-empty read is
  never cached or used for research.

Because `st.cache_data` stores no exceptions, only complete verified lists
reach the dashboard cache and any export (`src/macropulse/views/fetch.py`).

### Snapshot consistency (R04/A4·E4) — `X-Dataset-Revision`

R04 closes the two R02-era limitations: the routes now **emit**
`X-Dataset-Revision`, and a same-total content replacement within one schema
version **is** detected.

- **Dataset generation.** An additive single-row side table
  `dataset_generation` (`id=1`, `generation BigInteger`, `updated_at`) is
  bumped by a statement-level `AFTER INSERT/UPDATE/DELETE/TRUNCATE` trigger on
  each of the **ten dataset tables** (countries, indicators, source_catalog,
  release_calendar, raw_observations, normalized_observations,
  derived_metrics, metric_versions, data_quality_flags,
  vintage_import_batches), inside the **same writer transaction**. The four
  operational audit tables (refresh_runs, briefing_runs, briefing_claims,
  briefing_paid_ledger) do **not** bump — a briefing POST changes no research
  row. Migration `c3d4e5f6a7b8` (additive; tested only in disposable DBs).
- **Revision string.** `revision = f"{namespace}:{generation}"`. On
  PostgreSQL `namespace = f"{current_database()}.{oid}"` (the `pg_database`
  OID), so a **logical** restore into a new database yields a new namespace;
  other dialects use the dialect name. A missing seed row reads as
  generation 0. This is drift **detection**, not permanent history (old
  generations are not retained). *Limitation:* a **physical** restore / Neon
  branch that preserves the same dbname+OID does not change the namespace
  (generation still advances on write, so drift is still detected).
- **Per-request snapshot.** Every list request runs
  `SET TRANSACTION ISOLATION LEVEL REPEATABLE READ` as its first statement
  (PostgreSQL), so the generation, `X-Total-Count` and the rows are read in
  **one** repeatable-read transaction — no per-request count/offset race.
- **Request pin / 409.** A client may send `X-Dataset-Revision-Pin: <rev>`.
  If it differs from the service's current revision the service answers
  **`409`** with `{"error_code": "dataset_revision_conflict",
  "pinned_revision": <pin>, "current_revision": <rev>}` **before** any
  count/rows query. The `409` (and every list response) carries
  `X-Dataset-Revision: <current>`. The client maps `409` →
  `DatasetRevisionConflict` (a `QueryServiceError` subclass, never retried)
  and discards the whole batch.
- **Old clients unchanged.** No pin header → never `409`; the extra response
  header is ignored; wire shapes, filters, ordering, pagination and
  `X-Total-Count` are identical. The R02 client response-pin verification
  (read `X-Dataset-Revision` from page one; reject change/disappearance/
  appearance mid-read) is unchanged and now actually exercised.
- **Dashboard.** Acquires the revision once per run (`GET /dataset-revision`)
  after the health gate and pins it on every list read; a service without the
  endpoint degrades to an unpinned legacy run. A mid-run conflict discards the
  batch with an explicit "Start fresh run" recovery. Retry paths use scoped
  per-function `.clear()` (never a global cache clear). The branch-identity
  diagnostic is service-side and click-gated (`GET /diagnostics`); the
  dashboard builds no UI database engine.

## Endpoints

### `GET /health`
`{status, data_mode}`. `status="degraded"` with
`data_mode="database-unreachable"` when the backing database cannot be
reached. `data_mode` says where data lives, not what it contains —
per-row provenance is the only honest content claim.

### `GET /countries`
Panel countries (iso3, name, rationale).

### `GET /indicators`
Catalog indicators. Filter: `module` (closed vocabulary — invalid values
fail `422`, they do not silently match nothing).

### `GET /observations`
Normalized observations, one row per (indicator, country, period,
vintage, source). Every response row carries the full S03 provenance
contract: value (`null` + `missing_reason` when missing — never imputed),
unit, frequency, seasonal adjustment, source (system/code/role/verified/
coverage), release and retrieval times, vintage, evidence label, quality
grade.

Filters:

| Parameter | Meaning |
|---|---|
| `indicator_id`, `country_iso3` | exact match |
| `period_start`, `period_end` | inclusive period bounds |
| `vintage` | exact vintage |
| `evidence_label` | closed S01 vocabulary (`422` otherwise) |
| `quality_grade` | closed S07 vocabulary (`422` otherwise) |
| `missing` | `true`: value IS NULL; `false`: value present |
| `latest_vintage` | keep only the newest vintage per (indicator, country, period, source) **among rows matching the other filters** — filters restrict which vintages compete, they are not applied after the fact |

### `GET /metrics`
Derived metrics with `formula_ref` and the **latest recorded version**.
Filters: `metric_key`, `country_iso3`, `period_start`, `period_end`.
A derived row with no recorded `metric_versions` row is skipped rather
than served with an invented version (sanctioned write paths always
record one). **R02/A1:** that exclusion is applied to the query itself, so
`X-Total-Count` equals the number of rows actually served (versioned rows
only) and pagination offsets stay stable — a strict paginating client can
always reach the exact announced total.

### `GET /dataset-revision`
R04. The service's current dataset revision:
`{"revision": str, "namespace": str, "generation": int}` (plain dict;
`schemas.py` unchanged). Own repeatable-read transaction; also emits
`X-Dataset-Revision`. Acquired once per dashboard run before the first fetch.

### `GET /diagnostics`
R04. The service's **own** sanitized identity + sentinel:
`{"source": "query-service", "revision": str, "sentinel": {...}}`. The
sentinel is `build_sentinel(engine)` against the service's own bound engine
(the unchanged `ops/db_sentinel` allowlist: alias/branch/host_tail/dbname +
optional alembic_head/normalized_observations/preserved_md5). When the engine
cannot be resolved or the database is unreachable, `sentinel` is omitted and a
`note` names the reason. No client-supplied URL/engine/target — the service
exposes only its own allowlisted identity; no secrets. Snapshot-guarded (a pin
mismatch answers `409`). The dashboard renders this behind an explicit
"Load service diagnostic" button (no UI engine, no connection on render).

### `GET /methodology/formulas`
The implemented formula registry (`FORMULAS`), sorted; optional `name`
filter. This is the code-level source of truth a `formula_ref`
resolves to.

### `GET /methodology/metrics/{metric_key}`
Definitions actually recorded in `metric_versions` for that key, newest
version first — the per-metric audit trail. `404` when the key has no
recorded definitions (an unknown key must not read as "no methodology").

### `POST /briefing`
Generate a structured briefing for **one country** on demand (S16
pipeline + LLM prose source; see docs/AIBriefing.md). Request body:

```json
{"country_iso3": "USA"}
```

- `422` when the iso3 is not exactly 3 characters (schema validation) or
  when the facts contract rejects the rows (e.g. duplicate latest
  vintages) — the contract failure is loud, never silently deduped
- `404` when the country is unknown to the panel

The endpoint reads the country's latest-vintage observations, commits
the read transaction **before** any LLM call (the session is not held
across it), builds/adjudicates claims, and either serves the LLM draft
(only after it passes every gate) or the deterministic template. It
**always returns `200` with a document** once the country exists —
LLM failure is not an HTTP error; it is a fallback:

```json
{
  "id": 12, "created_at": "...", "model": "gpt-...", "prompt_version": "llm-v3",
  "status": "completed", "claims": [{"claim_text": "...", "evidence_refs": [...], "validated": true}],
  "country_iso3": "USA", "prose": "# MacroPulse briefing — United States (USA)\n\nScope: ...\n\n## Headlines\n...",
  "used_llm": true, "warning": null
}
```

On fallback: `status="fallback"`, `model="deterministic-template"`,
`prompt_version="s16-v1"`, `used_llm=false`, and `warning` names the
reason from the closed vocabulary (`llm_not_configured`,
`llm_transport_error`, `llm_response_error`, `banned_phrase`,
`fabricated_number`, `frame_conflict`, `empty_llm_prose`,
`no_validated_statements`).
Every attempt appends a `briefing_runs` row (append-only audit); the
response `id` is that row. `evidence_refs` are full fact references
(indicator, country, period, vintage, source system/code) — provenance
travels with the prose too.

### `GET /briefing/{run_id}`
Read a persisted run back: `{id, created_at, model, prompt_version,
status, claims[]}` — the audit record (claims with validated flags and
evidence refs). The generated `prose` is **not persisted**, so it is
not served here; it exists only in the POST response. `404` for an
unknown run id.

## Conventions carried from the governance contract

- No hidden missingness: `value: null` requires `missing_reason` on the
  row (DB CHECK `ck_missing_requires_reason`), and both are served.
- Closed vocabularies (`evidence_label`, `quality_grade`, `module`) are
  validated at the API boundary, so an invalid filter is a loud `422`,
  never a silent empty result that looks like "no data".
- No composite indices, no causal claims, no investment advice — the
  service serves observations and recorded definitions, nothing more.
