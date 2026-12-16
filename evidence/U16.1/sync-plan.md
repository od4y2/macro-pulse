# U16.1 — PROPOSED synchronization plan (NOT EXECUTED; awaits authorization)

Status: PROPOSAL ONLY. No step below has been run. No database write, import,
migration, delete, deployment, configuration change or Git operation was
performed by the audit. Read-only measurements: `parity.md` / `parity.json`.

## 0. Measured starting position (why a merge, not a copy)

- Common ancestor: `refresh_runs` ids 1–4 are byte-identical (same microsecond
  timestamps) in both stores → both descend from the same 2026-09-10 state.
- LOCAL-only: 7645 observation identities = exactly the U14/U15 deliberate
  imports (`gdp_real_level_usa` 638, `gdp_real_level` 660,
  `policy_rate_international` 6347) + 42 `vintage_import_batches` manifests +
  15 confirmed `release_calendar` mappings + 4 extra briefing runs.
- NEON-only: 294 observation identities = the 2026-10-11 cloud scheduled
  refresh: `policy_rate` 2026-09 (vintage 2026-10-01), `cpi_inflation` 281
  revised historical points (ALL 281 value-changed), `neet_rate` 12 (7 value
  revisions + 5 previously-missing periods now observed); plus 2 refresh runs,
  3525 `derived_metrics`/`metric_versions` rows of the `robust_z5` family, and
  4 later fallback briefing runs (last 2026-11-29).
- Shared identities: 0 value conflicts (`common_keys_with_different_value=0`).
- Schema: Neon alembic `c9af6b543047` (S17) is a direct ANCESTOR of local
  `b7e3f1a9c2d4` (chain bcc78be651f0 → c9af6b543047 → f2a9c4e71b38 →
  b7e3f1a9c2d4). Neon lacks the U14 table and the U15 `bis` enum value only.
- Therefore NEITHER store is a superset. A one-way copy in either direction
  would destroy verified data. The plan is a bidirectional, insert-only,
  identity-keyed MERGE with schema upgrade, rehearsed on a disposable copy.

## 1. Isolated staging target (never write production first)

Preferred: a **Neon branch** created from the current Neon head (copy-on-write,
instant, disposable) — schema upgrades and the merge run there first.
Fallback if branching is unavailable/unapproved: an isolated LOCAL staging
database restored from a fresh read-only `pg_dump` of Neon (new container or
new DB name, e.g. `macropulse_staging_u161`), never the dev DB in place.
The dev DB and production Neon remain untouched until a separately authorized
cutover step.

## 2. Backup and rollback

1. Read-only `pg_dump` of Neon (custom format) + sha256 recorded; read-only
   `pg_dump` of local dev + sha256; retain the existing U15 snapshot
   `/tmp/u15_pre_import_20261216a.dump` (sha256 4b57c148…).
2. On staging: record pre-merge counts/md5 anchors per table (the audit
   already provides them) as the rollback reference.
3. Rollback = drop/restore the staging branch or staging DB from the dumps;
   production cutover (if later authorized) only via Neon branch swap or
   restore-from-dump, never in-place destructive edits.
4. Every merge batch writes an immutable manifest (batch_key, inserted
   identities, payload sha256) mirroring `vintage_import_batches` semantics so
   any batch can be reversed exactly on an isolated copy first (rehearsal).

## 3. Schema compatibility step (staging only)

`alembic upgrade head` on staging: c9af6b543047 → f2a9c4e71b38 (creates
`vintage_import_batches`) → b7e3f1a9c2d4 (adds `bis` to `source_system`).
Both migrations are additive (new table / new enum value); verify on staging
that existing Neon rows, enums and the 3525 `robust_z5` derived metrics survive
byte-identical (md5 anchors before/after). No destructive migration exists in
the chain; if any step requires rewriting existing rows, STOP and re-authorize.
After ANY cutover that adds the `bis` enum value, restart BOTH services (API
and dashboard) so the Python-side enum reloads — the U15 enum-restart lesson
(docs/DatabaseContract.md:87-90: stale processes raise LookupError 'bis' → 500).

## 4. Incremental, idempotent, insert-only merge

Identity key = `uq_observation_identity` (indicator_id, country_iso3, period,
vintage, source_id). Because `source_id` differs between stores (separate
`source_catalog` sequences), map by (system, code, role) from `source_catalog`
rather than by raw id; insert missing catalog entries first (15 vs 12).
- Pass A (local → staging): the 7645 U14/U15 identities + their raw archives +
  42 batch manifests + 15 release_calendar rows. Skip-on-conflict (never
  update): re-running inserts 0 rows (idempotency proven by a second run).
- Pass B (Neon → staging): already present; then local dev receives the 294
  Neon-only identities + 2 refresh runs + the `robust_z5` derived metrics in a
  later authorized local-refresh step, so BOTH stores converge to the union.
- Raw archives union BOTH directions, append-only, deduped by payload sha256:
  local lacks Neon's 2026-10-11 second per-series archives (and the recovery
  re-fetch archives; Neon raw 16517 vs local panel raw 660/series); Neon lacks
  the U14/U15 archives (GDPC1 1306, KN 1320, BIS 12694). Never rewrite raw.
- Preserve newer cloud observations verbatim: 2026-09 policy rate, the 281 cpi
  revisions and 12 neet rows keep their Neon vintage (2026-10-11) and values;
  older vintages are retained, never overwritten (revision history is data).
- `derived_metrics`/`metric_versions`: union by (metric_key, country, period)
  and (metric_id, version); keep BOTH the `robust_z` (9) and `robust_z5` (3525)
  families; recompute nothing silently.
- `briefing_runs`/`briefing_claims`: append-only union by run identity
  (created_at, model, prompt_version); never regenerate briefings (no paid
  calls); claims keep their original evidence_refs (id remap required if
  observation ids differ — remap via identity key, recorded in the manifest).
- `refresh_runs`: union by (started_at, trigger) — ids 1–4 already identical.

## 5. Conflict resolution rules

- Same identity, same value → skip (idempotent).
- Same identity, different value → QUARANTINE: insert neither, record both in
  a conflict manifest for human decision. (Measured today: 0 such cases.)
- Same (indicator, country, period), different vintage → keep BOTH; resolution
  for display stays max-vintage (existing contract); revision explorers show
  the chain. Never collapse vintages.
- Missing-value rows: a newly observed value at a NEW vintage never deletes or
  edits the older NULL row (missing stays named in history).
- Future-value leakage guard: refuse any row whose release_time/vintage
  precedes its observation period availability per the U14 contract; refuse
  rows with release_time inferred from retrieval_time.

## 6. Post-sync verification (staging, then each target)

1. Counts/anchors: union expectations — normalized 15771+294=16065; preserved
   set md5 recomputed and pinned as a NEW anchor (the old f1690d11… anchor is
   local-pre-merge only); indicators 15; source_system enum includes bis;
   vintage_import_batches 42; release_calendar 15 confirmed.
2. Idempotency: re-run both passes → 0 inserts, 0 updates.
3. Rollback rehearsal on an isolated disposable copy using the batch manifests.
4. `python -m macropulse.smoke`, FULL pytest, ruff, focused U14/U15/U16 suites.
5. Read-only acceptance re-run (`scripts/u16_acceptance.py` against the merged
   store; its 2026 8/12 pin becomes 9/12 — the acceptance pins must be updated
   in the SAME authorized commit, never silently).
6. Browser smoke 19 sessions at 1440×900 and 390×844 against an API pointed at
   staging; confirm 15 indicators, international rates, GDP levels + indexed
   USA/CHN base, GDPC1 revision chain + replay, and the 9/12→ named partial
   2026 (now 9/12, missing Oct–Dec) on the merged store.
7. Restart both services after cutover (bis enum reload), re-run /health and
   the CLI smoke against the merged store before browser acceptance.
8. Only after explicit authorization — publishing local data to Neon is a
   PUBLISH action, separate from local-write permission (00_START.md:25);
   reverting code would NOT undo a data publish (checkpoint SKILL.md:10):
   production cutover (Neon branch swap or approved write), then cloud
   redeploy decision, then Git checkpoint commit +
   annotated tag on innovationlab-upgrade with remote verification. Each phase
   gets its own checkpoint; no merge into main, no deploy without approval.

## 7. Operational policy to prevent re-divergence (decision required)

Choose ONE writer for scheduled refreshes (recommend: cloud ops owns Neon;
local dev becomes a read-only replica refreshed from Neon dumps, and deliberate
historical imports are proposed as manifests applied to Neon via the same
staging rehearsal). Until decided, every refresh widens the gap (Neon already
ran 2026-10-11 and fallback briefings through 2026-11-29).

## 8. Open decisions for the user

- Canonical store and cutover direction; Neon-branch vs local-staging choice.
- Whether the cloud testing site should point at the merged Neon (requires
  Streamlit Cloud secrets access — currently NOT VERIFIED which DB it uses).
- Fate of divergent briefing history and `robust_z5` metrics (union proposed).
- Whether to update the U16 acceptance pins (8/12 → 9/12) in the same commit.
- Single-writer refresh policy and schedule ownership.