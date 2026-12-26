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

### Pagination and version consistency

The service sends `X-Total-Count` for each page. The client checks the
total, page size, row identities and data revision before returning a list.
An unbound read can restart from page one once after a revision conflict.
A pinned request must be restarted by its caller. The application does
not retry briefing requests. A legacy server with no version permits
exploratory reads only. Enable `MACROPULSE_ALLOW_LEGACY_API=1` only for
older servers without pagination counts.

The health endpoint returns `X-Dataset-Revision`. The dashboard uses that
token for its safe-read cache. The web workspace reads `/dataset-revision`
before and after loading a batch. Each list request can send the token
in `X-Dataset-Revision-Pin`. The service checks it before serving rows and
returns HTTP 409 on conflict. The token changes with writes to the seven
tables listed in `src/macropulse/db/revision.py`. It detects drift and
cannot reconstruct earlier releases. Rotate the dataset namespace on
restore. See [DatabaseContract.md](DatabaseContract.md).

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

Only published rows with a version are counted and returned. Supports
`metric_key`, `country_iso3`, `period_start` and `period_end` filters.
The response carries the latest recorded version and formula reference.

### `GET /dataset-revision`

Returns `revision`, `namespace` and `generation` as a single snapshot with a
matching `X-Dataset-Revision` header. Treat the namespace as opaque.

### `GET /diagnostics`
R04. The service's **own** sanitized identity + sentinel:
`{"source": "query-service", "revision": str, "sentinel": {...}}`. The
sentinel is `build_sentinel(engine)` against the service's own bound engine
(the unchanged `ops/db_sentinel` allowlist: alias/branch/host_tail/dbname +
optional alembic_head/normalized_observations/preserved_md5). When the engine
cannot be resolved or the database is unreachable, `sentinel` is omitted and a
`note` names the reason. No client-supplied URL/engine/target — the service
exposes only its own allowlisted identity; no secrets. Snapshot-guarded (a pin
mismatch answers `409`). The separate local database diagnostic in
Streamlit refers to that process's configured database.

### `GET /methodology/formulas`
The implemented formula registry (`FORMULAS`), sorted; optional `name`
filter. This is the code-level source of truth a `formula_ref`
resolves to.

### `GET /methodology/metrics/{metric_key}`
Definitions actually recorded in `metric_versions` for that key, newest
version first — the per-metric audit trail. `404` when the key has no
recorded definitions (an unknown key must not read as "no methodology").

### `POST /briefing`

Submit `{"country_iso3":"USA"}` to request the free, deterministic
template. An unrecognized country returns 404. An invalid country code or
ambiguous evidence returns 422. A stale pin returns 409. The service
records the accepted facts and rejected claims with their references.
A model key alone cannot enable paid generation. See the
[briefing contract](AIBriefing.md) for the offline simulator.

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
