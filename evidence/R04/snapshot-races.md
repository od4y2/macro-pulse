# R04 — Snapshot and Cache Consistency (audit A4 / E4)

RUN refactor-20261217 · MODE B · branch codex/macropulse-refactor-20261217 ·
BASE 809d8ba (U16.7) · PREV aaf50a9f (R03, remote-verified).
Frozen contract: evidence/R04/contract.md (incl. §7 integration amendments).

## Problem closed

- **A4** — the TTL(60s)+fixed-schema cache key did not lock a refresh batch;
  the dashboard cleared the ENTIRE data cache on retry; count and rows were
  read in independent per-request snapshots (a same-total content swap was
  undetectable).
- **E4** — pairing/indexing resolved same-version conflicts by arrival order
  (first-wins), so shuffled input could yield different served rows.

## Mechanism (server, main)

- Additive single-row `dataset_generation` (migration `c3d4e5f6a7b8`, chain
  `a1b2c3d4e5f6` → `c3d4e5f6a7b8`, single head). Statement-level
  AFTER INSERT/UPDATE/DELETE/TRUNCATE triggers on the **ten dataset tables**
  bump `generation` inside the writer transaction; the four operational audit
  tables do **not** bump.
- `api/snapshot.py`: `begin_snapshot` sets REPEATABLE READ as the request's
  first statement (PG); `read_revision` = `f"{namespace}:{generation}"`,
  namespace = `dbname.pg_database OID` (PG) / dialect name (other); missing
  seed row → generation 0. `guard` emits `X-Dataset-Revision` and answers
  **409** `dataset_revision_conflict` (with the current revision header)
  BEFORE any count/rows query on a `X-Dataset-Revision-Pin` mismatch.
- All four list routes call `guard` first; generation + count + rows share one
  RR transaction. `GET /dataset-revision` (acquisition) and `GET /diagnostics`
  (service-side sanitized identity, click-gated in the UI) added; `schemas.py`
  unchanged. Old clients (no pin) never 409; wire shapes identical.

## Mechanism (client + selector, Agent A; main integration)

- `client.py`: `DatasetRevisionConflict(QueryServiceError)`; 409 → it (never
  retried); `dataset_revision()`/`diagnostics()`; keyword-only `revision` on
  every list method, pinned on EVERY page (incl. page one). R02 response-pin
  verification unchanged.
- `fetch.py`: `revision` is the primary batch key; TTL(60)/DATA_VERSION stay
  secondary/schema dims; `source`/`as_of` key-only on fetch_observations;
  per-function `.clear()` seam (no global clear).
- `analysis/vintage.py`: THE shared `resolve_latest` selector. Eligibility
  (source → availability → units, C#5) BEFORE max vintage; same-series
  conflicts only (partition by `indicator_id`, main integration); exact
  duplicates collapse; `ambiguous_source`/`conflicting_values`/`mixed_units`/
  `malformed_row` closed vocabulary; shuffle-invariant; served dict untouched.
  `pairing._resolve_latest`/`indexing._resolve_latest` are thin delegations.

## Mechanism (dashboard, main)

- Per-run acquisition after the health gate, before the first fetch;
  **404-tolerant** (C#1): a service without `/dataset-revision` (incl. the
  protected AppTest mocks) → `DATASET_REVISION=None` → unpinned legacy run.
  Threaded into all **18** fetch sites (C#4 recount).
- `DatasetRevisionConflict` → discard the whole batch + "Start fresh run"
  (re-acquire + rerun); Overview keeps its scoped (no st.stop) variant.
- Both global clears replaced by scoped `_clear_read_cache()` (three read
  functions); "Retry once" labels/keys unchanged.
- Six exports stamp `st.session_state["export-revisions"]` + a "Dataset
  revision:" caption; filenames unchanged.
- Sentinel expander kept; "Load service diagnostic" button → `client.diagnostics()`;
  `make_engine`/`build_sentinel` imports REMOVED (no UI engine).

## Measured outcomes (all on the guarded disposable :5439 cluster)

| Gate | Result |
|---|---|
| Server mechanism probe (r04_server_probe.py, real PG, 2 DBs) | **57/57 ALL_TRUE** |
| Additive-migration matrix (r04_migration_test.py) | **114/114 ALL_TRUE** |
| Agent B adversarial suite (tests/test_r04_snapshot.py, guarded) | **150 passed** |
| Focused A+B+amendments (9 files) | **610 passed** |
| E4 selector + amended fixtures (pairing/indexing/u15) | **286 passed** |
| Protected dashboard AppTest (overview/reliability/integration) | **91 passed** |
| **FULL pytest (mandatory, final candidate)** | **3078 passed, exit 0, 285.77s** |
| Post-suite leak scan | owned_count 1 (anchor only), leaked_non_anchor [] |
| Cluster identity (verify_cluster.py) | **16/16 ALL_TRUE** |
| CLI smoke | passed (`{status: ok, data_mode: database}`) |
| ruff check + format (all owned files) | clean |
| Browser smoke (7 mandated scenarios, NO_CAPTURE) | **7/7, passed:true, 0 console/page/request errors, 0 paid** |

Full-suite delta vs R03 (2928) = +150 (Agent B's new file); no test removed or
weakened. The seven protected-test amendments (§7C) are renames + fixture
vintage shifts asserting STRICTER behavior (conflict rejection / max-vintage
resolution), count preserved.

## Browser scenarios (sessions_reported 7 == requested 7)

cold-1 · warm-switch · u09-revision · u10-replay · u14-gdpc1 · u12-integration ·
u167-releases-timeline. Each executed its full step list (desktop + mobile),
zero errors, briefing inspected-only (never generated). The smoke ran against
a DISPOSABLE migrated clone of the staging panel (r04_clone_staging.py:
13 tables / 56831 rows copied read-only, counts verified equal; staging never
written, never migrated).

## Risks / limitations / residuals (documented, not concealed)

- **C#8 physical restore**: namespace = dbname+OID discriminates a LOGICAL
  restore (new DB → new OID). A PHYSICAL restore / Neon branch preserving
  dbname+OID does not change the namespace; generation still advances on write
  so drift is still detected. Disclosed.
- **C#9 SQLite**: non-PG dialects have no triggers → generation stays 0
  (test-only convenience). The cross-process guarantee is PostgreSQL-only;
  in-memory acceptance is forbidden and not claimed.
- **C#7/C#10 locking**: concurrent writers serialize on the single generation
  row; overlapping-row writers may deadlock (PG aborts one — retryable). The
  retry OWNER is the R08 refresh worker; R04 documents the residual.
- **assembly.py** keeps its own legacy resolution (protected; E4 crosswalk
  scope is pairing + indexing) — R05/R08 handoff residual.
- **Sentinel harness session** (MACROPULSE_SMOKE_SENTINEL, default OFF, not in
  R04's scenarios) would need a click for the new button — R08 handoff note.
- **USER-VISIBLE CHANGE**: conflicting equal-version same-series records now
  raise a named `VintageConflictError` instead of silently taking first-seen.
  Staging has ZERO multi-source latest groups (read-only verified), so no
  served output changes; the rejection is a defensive guarantee.
- Migration NOT applied to any pre-existing environment (separate explicit
  authorization required); disposable-only.