# U16.2 Neon child staging integration (requirement 4)

## Branch identity and write scope
- Child: `macropulse-u16-2-staging` = `br-icy-night-b5mplcsr`, created
  2026-12-16T17:14:02Z under explicit owner authorization, non-default.
- Parent: `br-green-leaf-b5prdn7n` (production) — **never written**.
- Project `blue-rice-74949654`; role `neondb_owner`, db `neondb`;
  host tail `-2.aws.neon.tech` (neon-child-verify.json).
- Writes went ONLY to the child branch. Local original (:5432) and Neon
  production were opened read-only (`SET TRANSACTION READ ONLY` /
  read-only sessions). No other branch touched; free allowance only.

## Snapshot and migration path
- neon-child-verify.json: child snapshot equals parent anchors —
  alembic `c9af6b543047`, normalized 8420, preserved md5
  `e0598b21333af5062a36ecbf6aaf8af6`, table counts — all true.
- `alembic upgrade head` on the child applied exactly the two additive
  migrations f2a9c4e71b38 → b7e3f1a9c2d4 (local head). Post-union DDL
  equals the local original head (columns/fks/indexes/enums/sequences).

## Transport incident, root cause and fix (recorded honestly)
- The first child run used the module's original per-row INSERT loop:
  7645 round trips × ~150 ms Neon RTT ≈ 19 min. It was progressing, but
  was misdiagnosed as a pipeline desync and the client was terminated.
  Atomic rollback verified afterwards: child still 8420 normalized /
  16517 raw / 0 union batches, no idle-in-transaction sessions. No data
  loss, no partial commit, originals untouched.
- Fix (main-owned; worker A's public API unchanged): chunked multi-row
  `INSERT … VALUES … ON CONFLICT ON CONSTRAINT uq_observation_identity
  DO NOTHING RETURNING` — one round trip per 500 rows. Manifest, payload
  sha256, skip counting and `fail_after` rollback semantics preserved.
- Proof: worker B's 10 invariant tests re-run **10 passed**; full
  end-to-end rehearsal on a fresh disposable container `u162-mechanics`
  (:5436, Neon snapshot + migrations) → `mechanics-union.json`
  all_passed true with **identical** payload sha256 `c2d0ca1c…`.
  Rehearsal container removed afterwards; evidence retained.
- Bandwidth probes on the child: session-TEMP COPY 5 MB in 2.2 s
  (~2.2 MB/s ingress); `executemany` pipeline mode through the Neon
  proxy 500 rows in 1.82 s (the aux-copy mechanism). The ~11 KB/s
  throttle observed in U16.2 backups was egress-only.

## Final child union result (neon-child-union.json, all_passed true)
- conflicts 0; guards: shared keys 8126, cross-store ref mismatch 0,
  none-vs-value 0.
- drill: `fail_after` raised after 100, rows 8420 → 8420, full rollback,
  manifest absent.
- apply: inserted 7645, skipped 0, payload sha256
  `c2d0ca1cca93fce14c9e86642115acc6f51d740fc2199c45f4695ea372b4cd9e`
  (byte-identical to the local staging union manifest).
- rerun with a NEW batch key: inserted 0, skipped 7645 (idempotent).
- verify_union: all six checks true — including BOTH directions
  (`inputs_present_in_target` covers the local AND Neon identity maps;
  `target_within_union`), vintage chains preserved, sequences ready,
  no orphan sources, no unresolved conflicts.
- total 16065 = union expected (8420 Neon base + 7645 local-only).
- aux: raw +10060, vintage_import_batches +42, release_calendar +15;
  containment local ⊆ child and Neon ⊆ child all true; aux rerun
  inserts all 0.
- GDPC1 chains: 638 rows, local == child; Neon ⊆ child.
- USA Sep-2026 policy preserved: (2026-09-01, vintage 2026-10-01, 3.75).

## Both-direction reconciliation
- Neon-only 294 identities (2026-10-11 S20 refresh) remain in the child
  (they are its base); local-only 7645 inserted; shared 8126 verified
  value-identical with matching source refs. Zero conflicts, zero loss.

## Disclosed limitation (not unioned)
`briefing_runs`, `briefing_claims`, `refresh_runs`, `data_quality_flags`:
event/AI-evidence logs need an observation-id remap design; the Neon
briefing base is retained verbatim; AI generation stays disabled in
smoke. No invented rows.

## Test-site identity and owner gate
- Pre-switch read-only probe (test-site-pre-switch.md): the public test
  app renders USA policy 3.75 @ 2026-09-01 — the Neon-only S20 value —
  so the site is value-level consistent with Neon production; sentinel
  absent (pre-U16.2 code). Branch identity is not directly exposed.
- The test-app DATABASE_URL switch remains **owner-only / PAUSED**
  (owner-handoff.md). Post-switch expectations: Sep 3.75 retained,
  local-only series appear, sentinel shows normalized count 16065,
  alembic head b7e3f1a9c2d4, dbname neondb + Neon host tail. Alias/branch
  are optional operator labels (cloud defaults `local-dev`/`""` unless the
  owner sets MACROPULSE_DB_ALIAS / MACROPULSE_NEON_BRANCH).
