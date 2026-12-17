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
| `src/macropulse/api/routes.py` | data endpoints |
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

**Reserved for R04 — `X-Dataset-Revision`.** The client already reads and
pins `X-Dataset-Revision` from page one when the service supplies it, and
rejects a change or disappearance mid-read. The R02 routes do **not** emit
it yet, so the count alone does **not** detect a same-total content
replacement within one schema version; mid-read publication consistency
(the per-request independent count/offset snapshot race) is R04's job.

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
