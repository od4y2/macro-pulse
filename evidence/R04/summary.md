# R04 unit summary — Snapshot and Cache Consistency (A4/E4)

RUN refactor-20261217 · MODE B architecture refactor track ·
branch codex/macropulse-refactor-20261217 (NON-DEPLOYING) ·
BASE 809d8ba (U16.7) · PREV aaf50a9f256247f31fb8a97512ae16434f0f580a (R03).

## Findings closed

- **A4** — TTL(60s)+fixed-schema cache key did not lock a refresh batch; the
  dashboard cleared the ENTIRE data cache on retry; count/rows read in
  independent snapshots (same-total content swap undetectable). Now: a
  committed dataset generation (additive single-row table + statement triggers
  on the ten dataset tables), revision = namespace:generation, REPEATABLE READ
  per request, X-Dataset-Revision-Pin on every page, 409
  dataset_revision_conflict BEFORE count/rows on drift, revision as the primary
  cache-key dimension, scoped per-function invalidation, per-run dashboard
  acquisition + whole-batch discard + "Start fresh run".
- **E4** — same-version conflicts resolved by arrival order (first-wins) in
  pairing/indexing. Now: ONE shared selector analysis/vintage.resolve_latest
  (eligibility source→availability→units BEFORE max vintage; same-series
  partition; exact duplicates collapse; ambiguous_source/conflicting_values/
  mixed_units/malformed_row closed vocabulary; shuffle-invariant; served record
  untouched). pairing/indexing are thin delegations; public signatures intact.
- **A4 companion** — the sentinel expander no longer builds a UI engine:
  click-gated "Load service diagnostic" → GET /diagnostics (service-side
  sanitized identity); make_engine/build_sentinel imports removed.

## Change set (ownership per frozen contract §0)

main: api/snapshot.py (NEW), api/routes.py, api/main.py, db/models.py
(DatasetGeneration, 15th table), alembic/versions/c3d4e5f6a7b8_r04_dataset_generation.py
(NEW additive; importable DDL constants), app/dashboard.py (18-site threading,
404-tolerant acquisition, conflict discard/fresh-run, scoped clears, export
revision captions, service diagnostic), tests/test_db_models.py (pin 14→15,
== preserved), tests/test_u15_gdp_levels.py + test_pairing.py + test_indexing.py
(7 declared amendments, §7C), docs/QueryService.md, docs/DatabaseContract.md,
state docs, evidence/R04/*.
Agent A: views/client.py, views/fetch.py, analysis/__init__.py (NEW),
analysis/vintage.py (NEW; main added the indicator partition), views/pairing.py,
views/indexing.py ONLY.
Agent B: tests/test_r04_snapshot.py ONLY (150 tests; MockTransport + guarded
real PG; imports the SHIPPED migration DDL constants).
Agent C: read-only A4/E4 design review (11 findings, all disposed — checks.md).
PROTECTED untouched: schemas.py, deps.py, briefing.py, methodology.py,
db_sentinel.py, refresh.py, assembly.py, revisions.py, replay.py,
releases_timeline.py (103 tests never weakened), smoke_browser.js, conftest.py.

## Gates (final candidate; details in checks.md / test-results.md / browser-summary.md)

focused server 98 passed · server probe 57/57 ALL_TRUE · A+B verify 610 passed
41.15s · E4 amendments 286 passed · protected dashboard 91 passed 27.03s ·
migration matrix 114/114 ALL_TRUE (disposable ONLY) · **FULL pytest attempt 1:
exit 0, 3078 passed 285.77s** (= 2928 R03 + 150 B; zero regressions; no repair
needed) · post-suite zero leaks (anchor only) · cluster 16/16 · CLI ok/database ·
ruff clean · browser 7/7 executed passed:true 373.4s zero errors zero paid ·
secret scan REAL_SECRET_HARD_FAIL=0 (staged patch, at checkpoint).

## Safety

ZERO real paid requests (MockTransport; service env strips LLM_*/
MACROPULSE_PAID_*; briefingGenerationTriggered=false). Disposable :5439 ONLY
for DB tests/migration/clone; pre-existing :5432/:5433/:5434/:5435 + Neon
UNTOUCHED — staging never written, never migrated; the browser smoke ran
against a disposable migrated CLONE (56831 rows copied read-only, counts
verified), dropped after the smokes. U16.7 fully preserved. S03/S13 wire shapes
intact (old clients never 409). Additive migration only; NOT applied to any
pre-existing environment (separate explicit authorization required).

## Timing (UTC; wall-clock; private log mtimes)

entry 11:19:23 → contract frozen 11:30 → agents spawned ~11:32 (C done ~11:42,
A ~11:51, B ~11:55; main server work concurrent) → server probe ~11:45 →
E4 amendments green 11:55 → A+B verify 11:56 → protected dashboard 12:02 →
migration matrix 12:07 → FULL suite ~12:08–12:13 (285.77s) → clone 12:17 →
services restarted 12:23 → browser 12:24:01–12:30:14 (373.4s) →
evidence/checkpoint 12:34–~12:50 (final times in the external receipt).
Critical-path bottleneck: the implementation/agent phase (~23 min) then the
serial mandatory gates (full suite 4.8 min + clone/service restart + browser
6.2 min). Token consumption not separately measurable in this session.

## Limitations / deferrals (recorded for the R05 handoff)

- C#8: namespace discriminates LOGICAL restores only; a PHYSICAL restore / Neon
  branch preserving dbname+OID keeps the namespace (generation still advances
  on write → drift still detected). Disclosed.
- C#9: SQLite/create_all test DBs have no triggers → generation 0; the
  cross-process guarantee is PostgreSQL-only (in-memory acceptance forbidden).
- C#7/C#10: TRUNCATE contention + overlapping-writer deadlock retry OWNER →
  R08 refresh worker (documented residual; no retry loop added in R04).
- assembly.py keeps its own legacy resolution (protected; E4 crosswalk scope is
  pairing + indexing) → R05/R08 residual.
- Sentinel harness session (default OFF) would need a click for the new button
  → R08 handoff note.
- USER-VISIBLE CHANGE: conflicting equal-version same-series records now raise
  VintageConflictError instead of silent first-wins; staging has ZERO
  multi-source latest groups, so no served output changes (defensive guarantee).
- Old generations are not retained (drift detection, not permanent history).

## Checkpoint

Tag macropulse/refactor-20261217/R04; rollback target aaf50a9f (R03); commit SHA
recorded in the external receipt + the Chinese summary (no self-referential
commit). Local results pending remote verification at checkpoint. NEXT: R05
(A3/E2/E3 unified research engine parity + CODEX_REVIEW_HANDOFF.md) per MODE B
auto-proceed; STOP after R05.