# R03 unit summary — AI Security and Cost Control (S1/S2)

RUN refactor-20261217 · MODE B architecture refactor track ·
branch codex/macropulse-refactor-20261217 (NON-DEPLOYING) ·
BASE 809d8ba (U16.7) · PREV f010bfb99dd0c56e1bf265d17dab739669311c1d (R02).

## Findings closed

- **S1** (paid boundary + timeout budget): POST /briefing now deny-by-default
  with a durable cross-process reservation ledger (authorization principal,
  atomic budget reservation, concurrent-slot + global/per-principal UTC-day
  caps, idempotency-key dedup + stored-document replay, commit-before-egress,
  finalize-once, unknown-outcome hold_for_reconcile, 900s TTL sweep) and a
  unified timeout budget inside the client's 300s (cap 250, nominal 275).
- **S2** (upstream detail in response): external surface = stable error class /
  allowlisted {error_code, correlation_id} + corr=<uuid4hex> only; value-based
  log redaction; no URL/body/key ever leaves the process.

## Change set (ownership per frozen contract §0)

main: briefing/guard.py (NEW), db/models.py (BriefingPaidLedger, explicit
BigInteger FK), alembic/versions/a1b2c3d4e5f6_r03_paid_ledger.py (NEW additive),
api/briefing.py, api/main.py, briefing/__init__.py, views/client.py
(idempotency_key + retries=0), app/dashboard.py (uuid4 per click),
tests/test_db_models.py (table-set pin 13→14, == preserved), docs + state docs.
Agent A: briefing/llm.py, briefing/generate.py, ops/logging_setup.py ONLY.
Agent B: tests/test_r03_paid_boundary.py ONLY (36 functions / 42 collected).
Agent C: read-only design review (7 findings, all disposed — checks.md table).

## Gates (final candidate; details in checks.md / test-results.md / browser-summary.md)

focused 276 passed 28.66s · negatives-first 29/13-deselected 8.28s (pre-migration) ·
migration matrix 88 ALL_TRUE 4.13s (disposable ONLY, never pre-existing) ·
full attempt 1: 1 failed/2927 passed (fingerprint table-set-pin-missing-ledger,
repaired 1/2) · affected rerun 13 passed · **full attempt 2: exit 0, 2928 passed
250.89s** (= 2886 R02 + 42, zero regressions) · post-suite zero leaks ·
cluster 16/16 · CLI ok/database · ruff 13 files clean · browser 5/5 PASS 154.32s
(u11 inspect-only zero paid; asset-block intentional fault; zero captures) ·
secret scan REAL_SECRET_HARD_FAIL=0 (staged patch, at checkpoint).

## Safety

ZERO real paid requests (MockTransport only; service env strips LLM_* /
MACROPULSE_PAID_*; browser made zero briefing POSTs). Disposable cluster only
for DB tests/migration; pre-existing :5432/:5433/:5434/:5435 + Neon untouched
(no schema change anywhere pre-existing). U16.7 fully preserved (103
releases_timeline regression tests never weakened). S03/S13 contracts intact;
the ledger is additive and read paths never query it.

## Timing (UTC, from private log mtimes; wall-clock)

entry/contract ~10:20 → agents+implementation ~10:20–10:45 → focused verify
10:46:34 → negatives-first 10:48:01 → migration matrix 10:50:32 → full attempt 1
10:55:15 (261.23s, exit 1) → repair+affected rerun 10:57:02 → docs/service
restart ~11:00 → full attempt 2 11:03:42 (252.45s, exit 0) → browser
11:04:22–11:06:56 (154.32s) → evidence/docs/checkpoint 11:07–~11:20.
Critical-path bottleneck: the two mandatory full-suite runs (~8.6 min serial)
plus the implementation/agent phase (~25 min, A/B/C concurrent with main).

## Limitations / deferrals (recorded for the R05 handoff)

- R08: full pending_reconcile reconciliation worker (TTL sweep is the partial
  mitigation); per-read slow-drip timeout residual (nominal budget only).
- Pre-existing debt untouched: briefing_claims.briefing_run_id Integer-in-model
  vs BigInteger-in-initial-migration.
- The ledger migration is NOT applied to any pre-existing environment
  (separate explicit authorization required).

## Checkpoint

Tag macropulse/refactor-20261217/R03; rollback target f010bfb (R02); commit SHA
recorded in the external receipt + the Chinese summary (no self-referential
commit). Local results pending remote verification at checkpoint. NEXT: R04
(A4/E4 snapshot/cache consistency + X-Dataset-Revision route emission) per
MODE B auto-proceed; STOP after R05.