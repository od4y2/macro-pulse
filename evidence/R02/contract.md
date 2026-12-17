# R02 · Data Integrity and Pagination — FROZEN INTERFACE CONTRACT

RUN refactor-20261217 · UNIT R02 · TITLE "Data Integrity and Pagination" · AUDIT A1.
BRANCH codex/macropulse-refactor-20261217 (NON-DEPLOYING) · REMOTE origin.
BASE 809d8ba (U16.7) · **PREV(R02) = verified R01 tag peeled = b5917c924d25926ffff517636b37da73d9936065**.
Worktree /Users/henryliu/Developer/macro-pulse-refactor-20261217. No schema changes. No migration.

This contract is FROZEN before parallel implementation. Agent A implements
`client.py` against it; Agent B writes adversarial tests from it WITHOUT reading
A's implementation; main owns routes.py/fetch.py/QueryService.md + integration +
Git + final gates. Optional C read-only review. Disjoint writable paths; no
concurrent same-file edits; no nested spawning; main-only Git/DB provisioning.

## 0. Ownership / allowed writable paths (declare before edits)

- **main**: `src/macropulse/api/routes.py`, `src/macropulse/views/fetch.py`,
  `docs/QueryService.md`, `evidence/R02/*`, state docs (TASKS/STATUS/SESSION_STATE/
  docs/decisions/docs/CoBuildLog), Git, DB provisioning, final gates, Chinese summary.
- **Agent A**: `src/macropulse/views/client.py` ONLY.
- **Agent B**: `tests/test_r02_pagination.py` ONLY (new, independent regression).
- **Optional C**: read-only review of A1 (no writes).

PROTECTED (read-only, must stay GREEN, never modified): `tests/test_views.py`,
`tests/test_reliability.py`, `tests/test_api_service.py`, all other existing tests;
`src/macropulse/api/schemas.py` (S03 pin); public wire fields; S13 list shapes and
filtering semantics; legacy import paths; `src/macropulse/db/models.py`; alembic.
Focused baseline at PREV: test_views + test_reliability + test_api_service =
**103 passed, 9.17s** (run_pytest r02_baseline.log, import identity worktree/src).

## 1. Objective

`QueryServiceClient._get_all` returns a COMPLETE VERIFIED list or raises a typed
`QueryServiceError` (never a silent partial result, never a failure sentinel cached
as data). Audit A1: the legacy loop breaks on an empty page BEFORE consulting the
announced total (100 rows announced 101, next page empty → silently returns 100).

## 2. The four first-party lists and their identity keys (FROZEN)

| path | public method | identity tuple (in order) |
|---|---|---|
| `/countries` | `countries()` | `(iso3,)` |
| `/indicators` | `indicators(module=None)` | `(indicator_id,)` |
| `/observations` | `observations(...)` | `(indicator_id, country_iso3, period, vintage, source.system, source.code, source.role)` |
| `/metrics` | `metrics(...)` | `(metric_key, country_iso3, period)` |

Identity values are taken from the JSON dict (wire form: `period`/`vintage` are ISO
date STRINGS; `source` is a nested dict). Public method SIGNATURES and return types
(`list[dict]`) are UNCHANGED. `metrics()` has no dashboard caller today but is a
first-party route and MUST satisfy the same contract.

## 3. `_get_all` contract (Agent A — client.py)

Signature (frozen): `_get_all(self, path: str, params: dict[str, str], *, identity_keys: tuple = ()) -> list[dict]`.
The four public methods pass their `identity_keys` per §2. `identity_keys` entries
are either a `str` (top-level key) or a `tuple[str, ...]` (nested path, e.g.
`("source", "system")`). `_get_all` remains the single pagination owner.

### 3.1 Total-count protocol (X-Total-Count)
- Read `X-Total-Count` on **page one**; parse exactly ONE nonnegative integer.
  Reject (raise `QueryServiceError`) a missing-on-nonempty-first-page, malformed
  (non-integer / non-numeric), negative, or overflow value. `int()` of a huge
  digit string is allowed only if it parses; an unparseable value is malformed.
- Pin that integer as `expected_total`; require the header on EVERY subsequent
  page to EQUAL `expected_total`. A later page with a missing or different count
  → raise (count drift). Never re-derive the total from a later page.
- Advance `offset` by the ACTUAL `len(page)` each iteration until `offset ==
  expected_total` exactly. Keep `limit=self._page_size`, `offset` params, stable
  server tie-breakers and JSON shapes unchanged.
- **Zero total with empty first page SUCCEEDS** → return `[]` (legitimate empty,
  distinct from failed retrieval).
- **Early empty / nonprogress**: a page with `len(page) == 0` while
  `offset < expected_total` → raise (the A1 bug: never return a short list).
- **Overflow / more rows**: `offset > expected_total` after extending → raise with
  a message containing the substring `more rows` (PRESERVES
  `test_client_refuses_more_rows_than_announced` match="more rows").
- **Oversized page**: `len(page) > self._page_size` → raise.
- **Malformed body**: `response.json()` not a JSON list (decode error, dict,
  scalar) → raise. (A list whose elements are strings is NOT a malformed body —
  see §3.4 tolerance.)
- On success the returned list length MUST equal `expected_total`.

### 3.2 Missing-header / legacy headerless isolation
- First-party routes FAIL CLOSED on a missing `X-Total-Count` when the first page
  is NON-EMPTY (cannot verify completeness).
- **Accepted legacy headerless EMPTY case** (pinned by
  `test_client_stops_on_empty_page_without_total_header`): an EMPTY first page with
  NO header returns `[]`. This path is EXPLICITLY ISOLATED and documented as
  **unverified** (no total to verify against); it is empty so it carries no research
  data. Any future headerless NON-EMPTY caller must be isolated explicitly as
  unverified and MUST NOT be cached or used for research (no such caller exists in
  the codebase today; the four first-party methods always receive the header from
  the real API). Document this isolation in QueryService.md + pagination-matrix.md.

### 3.3 Identity tracking / collision rejection
- For each dict row, resolve the `identity_keys` tuple (§2). Track seen identities
  across ALL pages in a set. A repeated identity (collision) → raise
  `QueryServiceError` and DISCARD THE WHOLE ACCUMULATOR (no partial yield). Reject
  collisions EVEN IF the non-identity values changed (same key, different payload).
- **Best-effort tolerance (FROZEN, required by protected tests)**: a row that is
  NOT a dict, or a dict missing one/more identity keys, has NO extractable identity
  → it is accumulated and counted but NOT collision-checked. This keeps the
  synthetic mechanics tests green (`test_client_paginates_until_announced_total`
  serves string rows `["a","b","c"]`; `test_client_refuses_more_rows_than_announced`
  serves dicts without `iso3` and expects the `more rows` overflow error, NOT a
  malformed-row error). Real first-party API rows ALWAYS carry full identities, so
  the collision guarantee holds for all real data. This tolerance is DOCUMENTED,
  not silent (pagination-matrix.md limitation). B proves collision rejection with
  proper identity-bearing dict rows.
- Error messages are SANITIZED: name the path + violation class + counts/identity
  KEY NAMES; never dump raw row payloads or upstream response bodies into the
  message (no secret/detail leakage). The `more rows` substring is preserved.

### 3.4 X-Dataset-Revision reader (RESERVED for R04 — reader only in R02)
- Read `X-Dataset-Revision` on page one. IF present, pin it. On every subsequent
  page reject a CHANGE (different value) or DISAPPEARANCE (header absent) of a
  pinned revision → raise. If page one has no revision, no pin is established
  (R02 routes do NOT emit it); a later appearance is treated as inconsistency and
  rejected. Routes emission of X-Dataset-Revision is **R04's job — main MUST NOT
  add it in R02**.
- DO NOT claim the count detects same-size replacement. Document the limitation:
  within one schema version a same-total content swap is NOT detected by R02; the
  dataset-revision pin (R04) is the mechanism that will detect it.

### 3.5 Failure semantics
- ANY violation raises `QueryServiceError` (the existing typed error class; keep
  it). The whole accumulator is discarded — no partial list is returned, no
  failure sentinel is returned/cached. `st.cache_data` does not store exceptions,
  so a raising read re-executes next time (preserves `test_cache_never_stores_failures`).
- The bounded GET retry (`_request`, U02) is UNCHANGED: transport failures retried
  up to `self._retries`; non-200 / logical errors surfaced immediately; paid POST
  never retried. Pagination logical errors are NOT transport errors → not retried.
- A failed multi-page read followed by a healthy retry must succeed and the real
  fetch count must be observable (B counts handler invocations).

## 4. routes.py (main)

- All four endpoints ALREADY emit `X-Total-Count` (lines 143/159/230/273). Keep
  deterministic ordering + tie-breakers + limit/offset + S13 shapes UNCHANGED.
- **/metrics count-consistency fix (main)**: the announced total MUST equal the
  number of rows actually SERVED. Today `query.count()` counts ALL matching
  `DerivedMetric` rows but the served list SKIPS version-less rows (S13 decision),
  so count != served when out-of-contract version-less rows exist → the strict
  client could never reach the exact total. Fix: restrict BOTH the count and the
  rows query to `DerivedMetric` rows that HAVE at least one recorded version
  (e.g. `.filter(DerivedMetric.versions.any())`), so count == served and pagination
  offsets are stable. The Python `if version is None: continue` skip stays as a
  defensive no-op. This PRESERVES the S13 "skip version-less, never invent a
  version" semantics and the MetricOut shape; it only makes the count honest.
  `test_metrics_serve_latest_recorded_version` (1 versioned metric → count "1")
  stays green. Document in decisions.md + QueryService.md.
- The A1 per-request independent count/offset snapshot race (routes.py:230-242) is
  **DEFERRED to R04** (X-Dataset-Revision). R02 does NOT add snapshot pinning to
  routes. Document the remaining risk.
- NO schema change, NO new header emission (X-Dataset-Revision reserved for R04).

## 5. fetch.py (main)

- The cache contract already never caches failures (st.cache_data stores no
  exceptions) and never wraps paid generation. With the client now raising on any
  incomplete list, ONLY complete verified lists reach the cache (and hence export).
- main updates the module docstring/comments to document the R02 completeness
  guarantee + the missing-dataset-revision limitation (until R04) + the isolated
  unverified legacy headerless-empty path. No cache-key dimension change in R02
  (dataset revision is R04). Public fetch_* signatures UNCHANGED. No fetch_metrics
  added unless needed (no caller); keep minimal.

## 6. docs/QueryService.md (main)

Document the pagination contract: X-Total-Count parsed once from page one +
equality on every page; advance by actual length to exact total; zero-total empty
succeeds; early-empty/oversized/overflow/nonprogress/malformed rejected; identity
collision rejection per endpoint (the four key tuples); fail-closed missing header
on first-party nonempty pages; isolated unverified legacy headerless-empty;
X-Dataset-Revision reader reserved for R04 (routes do not emit it yet); the
same-size-replacement limitation; /metrics count now equals served (versioned)
rows. Preserve all existing endpoint documentation.

## 7. Agent B — tests/test_r02_pagination.py (independent, adversarial)

Black-box from THIS contract only; never read A's client.py implementation. Use
`httpx.MockTransport` (no live service/network/DB; synthetic fixtures labeled
`evidence_label="synthetic"` where observation-shaped, isolated, never written to
any governed store). Cover on ALL FOUR routes (countries/indicators/observations/
metrics) via the public methods:
- 100/101 then empty (the A1 truncation) → raises, NOT a 100-row partial.
- negative / changed / missing count (drift across pages) → raises.
- duplicate identity WITHIN a page and ACROSS pages (same key, changed values) →
  raises, whole accumulator discarded (no partial yield).
- malformed JSON / non-list body → raises.
- overrun (more rows than announced) → raises (match "more rows").
- oversized page (len > page_size) → raises.
- nonprogress / early empty before total → raises.
- exact multiple of page_size (e.g. total 1000, page 500 → 2 full pages, no extra
  empty fetch beyond total) → succeeds with exactly total rows.
- short continuation (last page shorter than page_size) → succeeds.
- empty dataset (total 0, empty first page) → succeeds [].
- zero-total empty first page succeeds; legitimate empty distinct from failure.
- X-Dataset-Revision: pinned from page one, change rejected, disappearance
  rejected; absent on page one → no pin (R02 routes emit none).
- failure followed by healthy retry succeeds; count REAL fetches (handler calls).
- compare selected table row count vs independently enumerated fixture keys.
- filtered source identities + null values survive every page unchanged (economic
  correctness): a multi-page observation read preserves source.system/code/role,
  value=None + missing_reason, vintage, period across pages.
- protected-behavior compatibility: string-row mechanics paginate to total;
  headerless EMPTY first page → []; dicts-without-identity overflow → "more rows".
Record test IDs + measured outcomes. Never weaken assertions; no live paid calls.

## 8. Verification gates (order; master testing tiers)

1. Negatives-first: B's adversarial suite green (Tier 1 focused).
2. A self-checks + main independent diff review of client.py vs contract.
3. main routes.py /metrics fix + fetch.py/QueryService.md docs; ruff owned files.
4. Protected focused regression: test_views + test_reliability + test_api_service
   (103 baseline) + B suite + any impacted client/fetch tests → green (Tier 1).
5. **FULL pytest ONCE on the final candidate (MANDATORY: _get_all changes → full
   suite per master impact rule)** with guarded disposable env, import identity
   pinned, --durations=20. Reuse valid evidence; no duplicate full suites.
6. Ownership leak check (anchor only). CLI smoke ok/database. Browser smoke
   SCENARIOS=cold-1,warm-switch,u03-coverage,u05-comparison,u12-integration,
   u167-releases-timeline (desktop+mobile, NO_CAPTURE=1, zero paid, verify all
   sessions executed). ruff check+format owned files. Secret scan staged diff
   REAL_SECRET_HARD_FAIL=0.
7. evidence/R02/pagination-matrix.md (test IDs, measured outcomes, risks,
   tolerances, missing-revision limitation) + checks/test-results/browser-summary/
   summary; state docs; Git checkpoint (PREV=b5917c9, tag macropulse/refactor-20261217/R02).
Max 2 targeted repair attempts per identical failure fingerprint. Stop at first
failed gate; preserve redacted counterexample in pagination-matrix.md.

## 9. Economic / data-integrity / authorization invariants (active)

Only complete verified lists reach cache/export; missing never zero-filled;
filtered source identities + nulls survive every page; synthetic fixtures labeled
+ isolated; no production/Neon modification; no credential change; no secret
exposure; no paid AI / live provider traffic; no schema migration; disposable
cluster (127.0.0.1:5439) only for any DB-touching test; pre-existing clusters
untouched. U16.7 features/tests preserved (releases_timeline 103 regression tests,
stable cutoff labels, four date kinds, archive-only proxies, history==chart==CSV,
TSTX 16:00Z, market extension points, widget identities/navigation/defaults/
mobile/a11y).
