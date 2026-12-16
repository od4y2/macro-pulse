# U16.2 backup integrity and restore proof (requirement 3)

All backups read-only; all restores into DISPOSABLE containers only.
Originals (local docker :5432, Neon production branch) never written.

## Local original
- Dump: `/tmp/u16_2_local_20261217a.dump` (pg_dump 16 via docker exec, -Fc
  --no-owner --no-privileges), 167,830,204 bytes.
- sha256: `b636dc029ac8c06d2f7f535e48d507d899a628059329d586ae0d6236d9d16dba`.
- Restore target: container `u162-restore-local` (postgres:16-alpine, :5434,
  db `restore`), pg_restore exit 0.
- Anchor: normalized_observations = **15771** (matches original).

## Neon original (production branch br-green-leaf-b5prdn7n)
- Single-stream pg_dump/COPY egresses at ~11 KB/s on the suspended free
  compute (cold TOAST); docker bulk streams stall. Measured 4-way parallel
  host COPY ≈ 176 KB/s aggregate → parallel chunked binary COPY chosen.
- Tool: `scripts/u16_2_neon_backup.py` (read-only asserted per session;
  per-table id-range chunks, 6-way semaphore; thread errors now fail the run).
- Output: `/tmp/u16_2_neon_backup/` — 13 tables, manifest.json with per-file
  sha256 and row counts; total 2521.3 s.
  Rows: normalized 8420, raw 16517, briefing_claims 5532, briefing_runs 16,
  derived_metrics 3534, metric_versions 3534, source_catalog 12,
  indicators 12, countries 10, refresh_runs 6, release_calendar 0,
  data_quality_flags 0, alembic_version 1.
- Incident: raw part3 (ids 6196–8260) stream died silently mid-backup
  (361 rows short). Detected by per-range count comparison against the
  original; re-copied as 4 parallel sub-streams, manifest sha updated,
  truncated file retained as `.truncated`. Loader/backup tooling hardened
  (exception propagation; id-less tables skipped for sequence reset).
- Schema DDL: `pg_dump --schema-only` via postgres:18-alpine container
  (small result sets pass; bulk does not) → `/tmp/u16_2_neon_schema.sql`
  (19,979 bytes, 13 CREATE TABLE).
- Restore target: container `u162-restore-neon` (postgres:18-alpine, :5433,
  db `restore`): schema SQL + `scripts/u16_2_load_copy.py` (binary COPY,
  FK triggers deferred, sequences reset) → load-ok, all 13 counts match.
- Restore proof (`staging-union.py restore-verify`, evidence
  restore-verify.json): alembic c9af6b543047, total 8420, preserved md5
  `e0598b21333af5062a36ecbf6aaf8af6`, table counts, and the FULL identity
  map (`keys_equal`) all equal the Neon original. **all_passed: true**.

## Disposable staging (union target)
- Container `u162-staging` (postgres:18-alpine, :5435, db `staging`):
  Neon schema + data restore, then `alembic upgrade head` applying exactly
  the two additive migrations f2a9c4e71b38 → b7e3f1a9c2d4 ( Neon was 2
  behind local head). DDL after upgrade equals the local original head
  (columns/defaults, FKs, indexes, enums, sequence names — staging-union.json
  ddl_equal_to_local all true).
- Union run evidence: staging-union.json (drill rollback, apply 7645,
  rerun 0, verify_union all true, total 16065, chains, aux containment).

## Retained prior backups
- `/tmp/u15_pre_import_20261216a.dump` (sha 4b57c148…) retained untouched.
- Invalid early Neon partial dump renamed `.invalid-partial` (not used).