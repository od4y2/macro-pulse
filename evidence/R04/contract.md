# R04 frozen interface contract — Snapshot and Cache Consistency (A4/E4)

RUN refactor-20261217 · MODE B · branch codex/macropulse-refactor-20261217 ·
BASE 809d8ba (U16.7) · PREV aaf50a9f256247f31fb8a97512ae16434f0f580a (R03,
remote-verified). Frozen BEFORE parallel work (UTC 2026-12-17T11:30Z).
Master authorization governs; ARCHITECTURE_TARGET line 18: additive side-table,
main exclusively owns new migration + models.py, disposable-DB-only verification,
in-memory acceptance FORBIDDEN for the cross-process guarantee.

## §0 Ownership (disjoint writable paths; no concurrent same-file edits)

- **main**: src/macropulse/api/routes.py, api/main.py, api/snapshot.py (NEW),
  db/models.py (additive DatasetGeneration), alembic/versions/c3d4e5f6a7b8_r04_dataset_generation.py (NEW),
  app/dashboard.py, docs/QueryService.md, docs/DatabaseContract.md (additive note),
  tests/test_db_models.py (table-set pin 14→15 extension — main integration duty,
  R03 precedent: the test's own S17/U14/R03 additive pattern, `==` assertion
  UNCHANGED, not a weakening), state docs (TASKS/STATUS/SESSION_STATE/decisions/
  CoBuildLog), evidence/R04/*, Git, DB provisioning, migration test, final gates.
- **Agent A**: src/macropulse/views/client.py, views/fetch.py,
  analysis/__init__.py (NEW), analysis/vintage.py (NEW), views/pairing.py,
  views/indexing.py. ONLY these.
- **Agent B**: tests/test_r04_snapshot.py (NEW). ONLY this.
- **Agent C**: read-only A4/E4 design review (no writes; justified — cross-process
  revision mechanism + selector semantics are high-risk).
- PROTECTED (read-only for everyone): api/schemas.py (S03 pins), api/deps.py,
  api/briefing.py, api/methodology.py, ops/db_sentinel.py, ops/refresh.py,
  views/assembly.py, views/revisions.py, views/replay.py, views/replay.py,
  features/releases_timeline.py (103 regression tests never weakened),
  scripts/smoke_browser.js (NO harness edits — R08's job), tests/conftest.py,
  all existing test files except the declared pin extension.

## §1 Server revision mechanism (main)

### dataset_generation table (additive, models.py)
- `dataset_generation`: id Integer PK (always 1), generation BigInteger NOT NULL
  default 0, updated_at DateTime(timezone=True) server_default now(). Single row.
- Migration c3d4e5f6a7b8 (down_revision a1b2c3d4e5f6 → single head): create table,
  seed (1, 0), PL/pgSQL function `bump_dataset_generation()` + statement-level
  AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE trigger on EACH of the 10 dataset
  tables: countries, indicators, source_catalog, release_calendar,
  raw_observations, normalized_observations, derived_metrics, metric_versions,
  data_quality_flags, vintage_import_batches.
- EXCLUDED (operational audit, NOT research data): refresh_runs, briefing_runs,
  briefing_claims, briefing_paid_ledger. A briefing POST must NOT bump the
  dataset generation (it changes no research row).
- Trigger body: UPDATE dataset_generation SET generation = generation + 1,
  updated_at = now() WHERE id = 1; RETURN NULL. Fires in the SAME writer
  transaction (statement triggers); deletes/truncation covered. Concurrent
  writers serialize on the single generation row (row lock); generation is
  monotonic per committed transaction. Overlapping-row writers may deadlock
  (standard PG resolution aborts one — retryable); documented residual.
- Migration module exposes importable constants for B's fixtures + migration
  test: `BUMP_FUNCTION_SQL`, `TRIGGER_TABLES` (tuple of the 10 names),
  `trigger_sql(table) -> str`, `SEED_ROW_SQL`. upgrade() uses them; downgrade
  drops triggers + function + table (exact reversal).
- SQLite/create_all test DBs: table exists via metadata, NO triggers, NO seed
  row; read_revision tolerates a missing row → generation 0. B's real-PG
  fixtures seed the row + execute the shipped DDL constants (tests the SHIPPED
  mechanism, not a re-implementation).

### api/snapshot.py (NEW, main)
- `namespace(db) -> str`: PostgreSQL → f"{current_database()}.{oid}" where oid =
  SELECT oid FROM pg_database WHERE datname = current_database() (a restored
  copy is a NEW database → new OID → new namespace). Other dialects → dialect
  name (e.g. "sqlite"). Computed inside the request transaction.
- `read_revision(db) -> tuple[str, int, str]`: (namespace, generation, revision)
  with revision = f"{namespace}:{generation}". Missing row → generation 0.
- `begin_snapshot(db)`: PostgreSQL → db.execute(text("SET TRANSACTION ISOLATION
  LEVEL REPEATABLE READ")) as the FIRST statement of the request transaction
  (Session autobegin emits nothing before it); other dialects → no-op (SQLite
  reads are snapshot-consistent within one connection).
- `guard(db, request, response) -> str`: begin_snapshot + read_revision + pin
  check + response.headers["X-Dataset-Revision"] = revision. Pin = request
  header **X-Dataset-Revision-Pin** (frozen name). If present and != current
  revision → HTTPException **409** with detail
  {"error_code": "dataset_revision_conflict", "pinned_revision": <pin>,
   "current_revision": <rev>} BEFORE any count/rows query. The 409 response also
  carries X-Dataset-Revision (current). Revision strings are non-secret.
- router (included by main.py):
  - GET **/dataset-revision** → {"revision": str, "namespace": str,
    "generation": int} (plain dict; schemas.py UNCHANGED). Own RR transaction.
  - GET **/diagnostics** → {"source": "query-service", "revision": str,
    "sentinel": {...}} where sentinel = build_sentinel(engine) against the
    service's OWN bound engine (engine resolved via session_factory.kw["bind"];
    when unavailable → "sentinel" omitted + "note" field). Sanitized allowlist =
    the unchanged ops/db_sentinel contract (alias/branch/host_tail/dbname +
    optional alembic_head/normalized_observations/preserved_md5). Authorization
    = the service exposes only its own sanitized identity; NO client-supplied
    URL/engine/target. No auth token (public read service; allowlist is the gate).
- routes.py: ALL FOUR list endpoints (/countries, /indicators, /observations,
  /metrics) call snapshot.guard(db, request, response) FIRST; generation, count
  and rows then read in ONE repeatable-read transaction per request. Response
  shapes, X-Total-Count semantics, filters, ordering, pagination UNCHANGED.
  /health, /methodology/*, /briefing* UNCHANGED (protected).
- Old clients: no pin header → never 409; the extra response header is ignored;
  wire shapes identical. Drift detection, NOT permanent history (old generations
  are not retained — documented).

## §2 Client + selector (Agent A)

### views/client.py
- NEW `DatasetRevisionConflict(QueryServiceError)` (subclass — existing
  `except QueryServiceError` callers keep working). `_request` maps HTTP 409 →
  DatasetRevisionConflict (stable message; the service body is the sanitized
  conflict JSON; excerpt ≤200 chars as today).
- NEW `dataset_revision() -> dict` (GET /dataset-revision) and
  `diagnostics() -> dict` (GET /diagnostics). Plain `_get`.
- `_get_all(..., *, identity_keys=(), revision: str | None = None)`: when
  revision is set, EVERY page request (including page one) carries header
  X-Dataset-Revision-Pin: <revision>. The R02 response-pin verification is
  UNCHANGED (read X-Dataset-Revision from page one; change/disappearance/
  appearance raises). Count pin, identity collision, early-empty, oversized,
  overrun, malformed-body rules UNCHANGED. Bounded GET retry UNCHANGED (a 409
  is a logical error, never retried).
- Public list methods countries/indicators/observations/metrics gain
  keyword-only `revision: str | None = None`, threaded to _get_all. Existing
  signatures/defaults/identity_keys UNCHANGED. generate_briefing/briefing_run/
  health UNCHANGED (R03 boundary preserved).

### views/fetch.py
- CACHE_TTL = 60 stays (secondary bound; revision is the primary batch key).
  DATA_VERSION = "s03-v1" stays (SCHEMA dimension, distinct from dataset
  identity — the three responsibilities service/schema/data are separate).
- All fetch functions gain keyword-only `revision: str | None = None` (explicit
  cache-key dimension). fetch_observations additionally gains keyword-only
  `source: tuple | None = None` and `as_of: str | None = None` as KEY-ONLY
  dimensions (raw served rows do not depend on them; the key separates scoped
  research reads conservatively — documented). Full key = api_url + revision +
  data_version + indicator_id + country_iso3 + vintage_mode + source + as_of.
- latest/all separation UNCHANGED (vintage_mode validation preserved). Failures
  never cached; paid generation never wrapped. Docstring: R04 closes the two
  documented limitations (route emission exists; same-total swap detected by
  the revision pin). Per-function `.clear()` is the scoped invalidation seam
  (dashboard uses it; NO global clear).

### analysis/vintage.py (NEW package analysis/, Agent A)
- `VintageConflictError(ValueError)` — closed reason vocabulary in the message:
  `ambiguous_source`, `conflicting_values`, `mixed_units`, `malformed_row`.
- `resolve_latest(observations: list[dict], *, source: tuple[str, str] | None =
  None, as_of: str | None = None) -> dict[tuple[str, str], dict]` — THE shared
  version selector (E4). Rules, in order:
  1. **Eligibility BEFORE max vintage**, in order source → availability →
     units (availability PRECEDES revision selection — review C#5): (a) explicit
     source filter keeps only rows whose source.system/code match; rows without
     source info are unnamed (identity None) and pass only when no explicit
     filter is set; (b) when as_of is given (ISO date), availability filter: a
     row's release_time must parse as ISO-8601 and be <= as_of end-of-day UTC; a
     MISSING/unparseable release_time → row EXCLUDED (unknown release is NEVER
     substituted by retrieval_time); a naive ISO release is read as UTC;
     (c) mixed `unit` strings → mixed_units raise, checked on the SURVIVING
     available members when as_of is given (an unreleased future vintage with a
     different unit cannot poison a valid historical read), on the source-
     filtered members when as_of is None.
  2. Max vintage per (country, period) on the ISO vintage string (strict >,
     the existing daily semantics preserved; no clock reads).
  3. Equal-max-vintage ties: FULL dict equality → exact duplicate collapsed to
     one (equality check FIRST); >1 distinct source identity at max vintage (no
     explicit filter) → ambiguous_source raise (the source choice is the prior
     question); otherwise differing value/provenance → conflicting_values raise.
     NEVER first-wins, NEVER silent source choice.
  4. **Shuffle-invariant**: deterministic internal ordering; any input
     permutation yields the identical result or the identical error.
  5. Rows missing country_iso3/period/vintage → malformed_row ValueError
     (structural validation FIRST, unconditional, precedes the filters).
  6. **SAME-SERIES partition (integration amendment, see §7)**: within each
     (country, period) the rows are partitioned by `indicator_id`; rules 1c–3
     run PER PARTITION (different indicators are different measurements, never
     conflicts). The per-indicator winners project back to the UNCHANGED
     (country, period) key deterministically (greatest under `_sort_key`:
     vintage → identity → canonical text), so multi-indicator input is
     order-independent and single-indicator input is byte-identical to before.
- pairing._resolve_latest and indexing._resolve_latest become thin delegations
  to resolve_latest (private names + existing call signatures preserved;
  protected public builder signatures UNCHANGED — no new required params).
  The served record travels untouched (every field preserved).
- latest/all separation preserved: the selector resolves LATEST only; "all"
  rows never pass through it (revisions/replay engines protected, consume raw
  all-vintage rows). assembly.py UNCHANGED (protected; its own resolution is a
  documented residual — E4 crosswalk scope is pairing + indexing).
- Real staging data has ZERO multi-source latest groups (verified read-only
  2026-12-17): the rejection paths are defensive; synthetic fixtures exercise
  them (labeled synthetic, isolated — economic requirement).

## §3 Dashboard (main)

- Per-run acquisition AFTER the health gate and BEFORE the first fetch:
  client.dataset_revision() → module-level `DATASET_REVISION` (re-acquired every
  Streamlit rerun = per run; NOT cached); threaded into ALL **18** fetch_* call
  sites (16 fetch_observations + fetch_countries + fetch_indicators — review C#4
  recount; the frozen "13" was an undercount). **C#1 404-tolerant acquisition
  (amendment, see §7)**: a QueryServiceError on dataset_revision() (e.g. the
  protected AppTest mocks that 404 any path other than
  /health,/countries,/indicators,/observations, or an older service without the
  endpoint) → `DATASET_REVISION = None` → an UNPINNED legacy run (the R02
  response-header verification still applies). Acquisition failure does NOT
  render _render_query_failure; only DATA-fetch failures do. A revision-
  supporting service whose revision changes mid-run still answers 409 → discard.
  Placing acquisition after health() preserves the full-outage journey's
  bounded-attempt pin (health st.stop precedes acquisition).
- DatasetRevisionConflict mid-run → discard the ENTIRE result, named error +
  explicit "Start fresh run" button (re-acquire + st.rerun). No stale render,
  no automatic retry loop, no partial cache. Routed through _render_query_failure
  (a QueryServiceError subclass) to a distinct _render_revision_conflict; the
  Overview tab keeps its scoped (no st.stop) variant so other tabs still render.
- Scoped invalidation replaces BOTH global clears (retry generic, retry-overview):
  a shared `_clear_read_cache()` clears ONLY the three read caches
  (fetch_countries/fetch_indicators/fetch_observations .clear()), never a global
  st.cache_data.clear(). Button labels/keys UNCHANGED ("Retry once",
  retry-overview/retry-health/retry-panel — protected tests
  test_integration_journey/test_reliability/test_overview pin them; they pin the
  labels/keys, NOT the clear mechanism).
- Export metadata: `_note_export_revision(key)` renders a "Dataset revision:"
  caption beside each of the 6 exports + records st.session_state
  ["export-revisions"][key]; download file_names UNCHANGED (harness pins exact
  names at js:3403/3701/4074/4396/7159).
- Sentinel: expander label "Database sentinel" KEPT; inside, an explicit button
  "Load service diagnostic" → client.diagnostics() → st.json + caption
  "Source: query service {API_URL}". make_engine/build_sentinel imports REMOVED
  from dashboard (NO UI engine ever). Failure → note naming only the error
  class. The optional MACROPULSE_SMOKE_SENTINEL harness session (default OFF,
  NOT in R04's scenarios) would need the click — R08 handoff note.
- Sidebar as_of stays a FRESHNESS cue (four-date separation preserved): NOT
  passed to fetch_observations in the dashboard (amendment — the key-only as_of
  dim in fetch.py is reserved for scoped research reads; the dashboard's as_of
  is a pure render-layer freshness label, so changing it costs no API request).
  Knowability filtering lives in the protected revisions/replay engines; the
  replay cutoff stays there.
- Harness cache-neutrality preserved: lag/window/cutoff/revisit/as_of changes do
  not change the revision/source fetch keys → zero extra /observations requests
  (js:3424/3692/4064/4367). /dataset-revision is a separate URL (not counted).

## §4 Tests (Agent B, tests/test_r04_snapshot.py ONLY)

Adversarial, black-box, independent of A/main implementation details (frozen
interfaces only). MockTransport for client tests (ZERO real egress); the guarded
disposable PG fixture (tests/conftest.py, R01) for real cross-process tests —
NO in-memory acceptance for the revision guarantee. Synthetic fixtures labeled
+ isolated. Required coverage (prompt §Tests):
- same-count content swap interleaved BETWEEN pages and BETWEEN series →
  revision pin rejects (409 / client drift error), whole batch discarded;
- refresh mid-export → no mixed old/new rows; retry two clients → both converge
  or both fail loudly; restored namespace → a second disposable DB yields a
  DIFFERENT namespace (OID), same generation value still distinct revision;
- shuffled tied vintages (exact duplicates collapse; conflicts raise;
  shuffle-invariant) + unknown dates (missing/unparseable release excluded,
  never retrieval-substituted; malformed vintage named);
- no cross-key clearing (scoped .clear() leaves other functions' entries);
  no silent source choice (ambiguous_source raise);
- 409 BEFORE data: instrument that count/rows are never queried on pin
  mismatch; generation+count+rows in ONE RR transaction (PG);
- trigger coverage: ALL 10 tables × INSERT/UPDATE/DELETE/TRUNCATE bump
  generation in the writer txn (rollback → no bump); concurrent writers →
  monotonic, no lost increments; operational tables (briefing_runs etc.) do
  NOT bump;
- old-client shapes unchanged (no pin header → 200, identical body);
  dashboard diagnostic matches the service identity; failed refresh cannot
  mix old/new rows; economic: availability filtering precedes revision
  selection; unknown release is not retrieval time.
- B imports the migration DDL constants (BUMP_FUNCTION_SQL/TRIGGER_TABLES/
  trigger_sql/SEED_ROW_SQL) to install the SHIPPED mechanism on fixture DBs.
  If main's modules are not yet written, B reports "awaiting integration" for
  the dependent subset instead of repairing product code.

## §5 Gates (frozen order; master testing rules override)

focused (main independent verify of A+B) → negatives-first (R01 guard matrix,
BEFORE any migration op) → migration disposable test (r04_migration_test.py:
chain/single head/idempotent/exact downgrade digest/publication/concurrent
upgrade/namespace) → FULL pytest (MANDATORY R04; once per unchanged final
candidate; max 2 repairs per fingerprint) → post-suite leak scan + cluster
verify → CLI smoke → ruff check+format (owned files) → browser 7 scenarios
(cold-1,warm-switch,u09-revision,u10-replay,u14-gdpc1,u12-integration,
u167-releases-timeline; NO_CAPTURE=1; desktop+mobile; zero paid; sessions
actually executed) → docs/evidence (snapshot-races.md with test IDs + measured
outcomes + risks) → secret scan staged patch → 18-step Git checkpoint
(tag macropulse/refactor-20261217/R04, PREV aaf50a9f) → committed-state smoke
(health + one changed journey, NO second full suite) → receipt outside repo →
ONE Chinese summary (22 items) → auto-proceed R05. STOP after R05.

## §6 Safety invariants (unchanged from master)

ZERO real paid requests; no live provider imports; disposable :5439 ONLY for
DB tests/migration; pre-existing :5432/:5433/:5434/:5435 + Neon UNTOUCHED (no
schema change anywhere pre-existing; staging reads remain read-only except
U-series-precedent app-level offline briefing appends if a journey needs them);
no secrets in responses/logs/evidence/Git; U16.7 fully preserved (103
releases_timeline tests never weakened); S03/S13 wire shapes intact; additive
migration only, tested in disposable DB, never applied to pre-existing envs.

## §7 Integration amendments + review dispositions (main, post-freeze)

Frozen interfaces were honored; the amendments below are main's declared
integration duties (correctness/compatibility), NOT weakenings. Each is recorded
with its rationale so the R05 handoff and independent scoring can audit them.

### A. C#1 — 404-tolerant revision acquisition (compatibility)
The protected AppTest mocks (test_reliability._panel_handler etc.) answer 404 for
any path other than /health,/countries,/indicators,/observations. A hard
acquisition failure would st.stop every protected dashboard journey. Resolution:
dataset_revision() failure → DATASET_REVISION=None → unpinned legacy run (R02
response-pin verification still active). Data-fetch failures still render
_render_query_failure; revision-supporting services still 409 on drift. Verified:
test_overview + test_reliability + test_integration_journey = 91 passed.

### B. Same-series indicator partition (selector correctness)
E4 conflicts are SAME-SERIES only. A's first selector grouped solely by
(country, period), so multi-indicator kitchen-sink fixtures raised cross-indicator
mixed_units. Main added `_resolve_partition` + partition-by-indicator_id within
each (country, period); winners project deterministically back to the unchanged
(country, period) key. Single-indicator production behavior is byte-identical;
multi-indicator input is now order-independent. (vintage.py §2 rule 6.)

### C. Seven declared protected-test amendments (E4 doctrine — stricter, not weaker)
The E4 crosswalk mandates shuffle-invariance ("乱序输入应得到同一结果或同一错误")
and the prompt mandates rejecting conflicting equal-version values. Three tests
genuinely pinned order-dependent FIRST-WINS on conflicting equal vintages — now
amended to expect `conflicting_values` under BOTH orders (renamed, comments cite
uq_observation_identity: such duplicates are impossible in the governed store, so
these are defensive paths only). Four kitchen-sink fixture tests overlapped
distinct fixtures at the SAME default vintage with different values; amended by
shifting one fixture's vintage newer so the overlap resolves by max vintage
(assertions UNCHANGED). All seven:
1. tests/test_pairing.py::test_duplicate_equal_vintage_first_seen_wins →
   test_duplicate_equal_vintage_conflict_rejected (both orders raise).
2. tests/test_indexing.py::test_bases_duplicate_equal_vintage_first_wins →
   test_bases_duplicate_equal_vintage_conflict_rejected (both orders raise).
3. tests/test_u15_gdp_levels.py::test_coverage_duplicate_equal_vintage_first_wins →
   test_coverage_duplicate_equal_vintage_conflict_rejected (both orders raise).
4. tests/test_indexing.py::test_indexing_builders_do_not_mutate_inputs — export
   fixture vintage shifted to 2026-01-26 (newer than the 2026-01-25 default).
5. tests/test_u15_gdp_levels.py::test_csv_identity_with_engine_export — export
   fixture vintage shifted to 2026-12-17.
6. tests/test_u15_gdp_levels.py::test_gdp_levels_outputs_reproducible — export
   fixture vintage shifted to 2026-12-17.
7. tests/test_u15_gdp_levels.py::test_gdp_levels_builders_do_not_mutate_inputs —
   export shifted to 2026-12-17 AND real_pin shifted to 2026-12-18 (three-way
   coverage<export<real_pin overlap at USA/CHN 1960 resolves by max vintage).
Verified: test_pairing + test_indexing + test_u15_gdp_levels = 286 passed.
USER-VISIBLE CHANGE: conflicting equal-version same-series records now raise a
named VintageConflictError instead of silently taking the first-seen row. Staging
has ZERO multi-source latest groups (read-only verified), so no served output
changes; the rejection is a defensive guarantee. Disclosed in the Chinese summary.

### D. C#4 — fetch-site recount
18 sites (16 fetch_observations + 2 catalog), not the frozen 13. All threaded.

### E. Review residuals (documented, deferred — NOT silently dropped)
- C#3 (409 must carry X-Dataset-Revision): RESOLVED — HTTPException headers param;
  probe-confirmed on all four lists.
- C#5 (availability before units): RESOLVED — A applied; §2 rule 1.
- C#6/C#11 (ambiguous_source reachable; malformed scan first; row.get avoids
  KeyError; vintage stays ISO-string strict >): RESOLVED — verified in vintage.py.
- C#7 (TRUNCATE lock semantics): TRUNCATE takes ACCESS EXCLUSIVE; the statement
  trigger bumps generation in the same txn. Concurrent TRUNCATE vs reader
  serializes on the lock; documented, no lost increment. Residual: heavy
  TRUNCATE contention is an operational concern (R08 refresh-worker scope).
- C#8 (physical restore / Neon branch preserves dbname+OID): the namespace claim
  (restored copy → new OID → new namespace) holds for a LOGICAL restore into a
  NEW database (B's second-DB test is logical). A PHYSICAL restore / Neon branch
  that preserves the same dbname+OID would NOT change the namespace — generation
  still advances on write, so drift is still detected, but the namespace is not a
  physical-restore discriminator. Documented limitation; disclosed in summary.
- C#9 (SQLite constant revision): non-PG dialects use the dialect name as
  namespace and have no triggers → generation stays 0 (test-only convenience).
  The cross-process guarantee is PostgreSQL-only (ARCHITECTURE_TARGET line 18);
  in-memory/SQLite acceptance is FORBIDDEN for the guarantee and is not claimed.
- C#10 (deadlock retry owner): overlapping-row writers may deadlock on the single
  generation row (standard PG aborts one — retryable). The retry OWNER is the
  refresh worker (R08); R04 documents the residual, does not add a retry loop.
  FK KEY SHARE vs catalog UPDATE interaction noted for R08.
- assembly.py keeps its own legacy resolution (protected; E4 crosswalk scope is
  pairing + indexing only) — documented residual, R05/R08 handoff.
