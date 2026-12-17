# R03 checks matrix (S1/S2 — AI Security and Cost Control)

RUN refactor-20261217 · branch codex/macropulse-refactor-20261217 (NON-DEPLOYING) ·
BASE 809d8ba (U16.7) · PREV f010bfb99dd0c56e1bf265d17dab739669311c1d (verified R02 tag peeled).
Interpreter ~/venvs/mp-dev/bin/python 3.13.14; import identity pinned to
`<worktree>/src/macropulse/__init__.py` on every run; guarded env sourced privately
(0600, never printed); NEON/DATABASE/FRED unset in runners. Raw logs stay private
outside the repo; this file carries only sanitized structured results.

## Database safety (T1 guard inherited from R01, re-verified for R03)

- Disposable cluster `mp-refactor-20261217-pg` (postgres:16-alpine), published ONLY on
  127.0.0.1:5439; roles mp_refactor_admin / mp_refactor_test; marker DB mp_refactor_run;
  anchor mp_refactor_20261217_suite; db_prefix mp_refactor_20261217_.
- `verify_cluster.py` 16/16 ALL_TRUE at R03 entry (before any DB operation);
  post-suite re-verification + ownership leak check recorded in test-results.md.
- Pre-existing :5432 dev / :5433/:5434 restore / :5435 staging clusters and Neon
  UNTOUCHED (no schema change, no destructive op, no credential change).
- All R03 ledger/concurrency tests run on real PostgreSQL in run-scoped guarded
  DBs (advisory xact locks + UNIQUE are cross-process; in-memory acceptance is
  forbidden by ARCHITECTURE_TARGET line 18).

## Additive migration matrix (disposable DB ONLY; private r03_migration_test.py)

88 checks ALL_TRUE in 4.13s on two fresh run-scoped DBs (created + dropped by the
guarded lifecycle; cleanup of positively identified run-created resources only):

- Revision identity: single head `a1b2c3d4e5f6`; chain
  `bcc78be651f0 → c9af6b543047 → f2a9c4e71b38 → b7e3f1a9c2d4 → a1b2c3d4e5f6`.
- Additive-only: non-ledger schema (columns/types/nullables/defaults + indexes +
  table list) byte-identical before/after `upgrade head`; no existing table altered.
- Publication consistency: ledger column set, per-column compiled PostgreSQL type +
  nullable, PK(id), UNIQUE(principal,idempotency_key), FK briefing_run_id →
  briefing_runs.id (BigInteger, explicitly typed in the model), 3 indexes
  (utc_day / principal+utc_day / status), reserved_at server default now().
- All 14 tables: model column names == migrated column names.
- Idempotency: re-`upgrade head` is a no-op with identical digest.
- Recovery/old-code compat: `downgrade -1` restores the pre-R03 digest EXACTLY
  (schema+rows); re-upgrade reproduces the post digest. Pre-R03 code never reads
  the ledger, so both directions are safe for the old code path.
- Concurrency: two simultaneous `upgrade head` from empty on a second fresh DB —
  transactional DDL, one winner, clean convergence to the identical digest.
- NOT applied to any pre-existing environment (separate explicit authorization
  required). Reason/compatibility/locking/upgrade/recovery documented in
  docs/DatabaseContract.md (dated R03 note) + docs/decisions.md.

## Negatives-first (before any migration operation)

Private negatives-first run: 29 passed, 13 deselected, 8.28s — the S1/S2 guard
rejections (deny-by-default, unknown policy, quota/concurrency/conflict/pending,
sanitized error surface) demonstrated red-on-legacy / green-on-fix BEFORE the
additive migration was exercised. Zero real paid requests: `httpx.MockTransport`
only; the real `HttpLlmSource` network path is never exercised against a provider.

## Focused / integrated verification (main independent verify of A+B claims)

- Integrated focused: 276 passed, 0 failed, 28.66s (protected briefing/API/client
  suites + B's 36 new black-box tests + main's guard/ledger integration).
- Agent A diff (llm.py / generate.py / logging_setup.py) and Agent B diff
  (tests/test_r03_paid_boundary.py, 36 tests) read in full by main; ruff re-run;
  tests re-run. No assertion weakened; B's held-row no-op assertions untouched.
- Full-suite attempt 1 exposed ONE fingerprint (table-set-pin-missing-ledger);
  repaired ONCE (attempt 1 of max 2) — see test-results.md for both attempts.

## Lint gate (final candidate)

`ruff check` + `ruff format --check` clean on ALL 13 owned Python files:
app/dashboard.py; src/macropulse/api/briefing.py; api/main.py;
briefing/__init__.py; briefing/generate.py; briefing/llm.py; briefing/guard.py;
db/models.py; ops/logging_setup.py; views/client.py; tests/test_db_models.py;
tests/test_r03_paid_boundary.py; alembic/versions/a1b2c3d4e5f6_r03_paid_ledger.py.
Repo-wide pre-existing findings outside R03 paths remain documented exclusions
(R01/R02 convention; unrelated files never "fixed").

## Ownership leak scan (pre-checkpoint)

`git status --porcelain`: 12 modified + 4 untracked paths, ALL within the frozen
contract §0 ownership (main / A / B disjoint sets + evidence/R03/). Zero foreign
paths. HEAD == PREV f010bfb before staging.

## CLI smoke

`python -m macropulse.smoke` exit 0: `{'status': 'ok', 'data_mode': 'database'}`
(read-only SELECT 1 against the local dev default; import identity worktree).

## Browser-service identity (changed journey requires worktree services)

R02 services were started WITHOUT --reload → still served pre-R03 modules.
Private start_r03_services.py: positively identified the OWN R02 pids
(57616 uvicorn :8002 / 57617 streamlit :8132 — cmdline + cwd=worktree verified)
→ SIGTERM → ports released → R03 import identity verified under the EXACT
service env BEFORE start:

- llm.__file__ under worktree; LLM_TIMEOUT_MAX == 250.0; guard TTL == 900;
- client.generate_briefing has idempotency_key; BRIEFING_TIMEOUT == 300.0;
- R02 preserved: _get_all identity_keys + routes list_metrics versions.any;
- dashboard source mints uuid4().hex per click;
- PaidPolicy.from_env().enabled is False (deny-by-default).

NEW owned services: API :8002 pid 12130 / dash :8132 pid 12131;
cwd/PYTHONPATH=worktree/src; read-only benign local staging :5435 data;
/health ok/database. ALL LLM_* and MACROPULSE_PAID_* env stripped → the real
paid path can only serve the OFFLINE deterministic fallback (no egress).
Pre-existing :8000/:8001/:8130/:8131 (ORIGINAL repo src) left untouched.

## Zero-paid / secret-safety proof (S1/S2)

- Zero real paid requests in R03: B's tests use httpx.MockTransport; the service
  env has no LLM_* / MACROPULSE_PAID_* (paid disabled, _DisabledLlmSource).
  The browser u11-briefing journey is INSPECT-ONLY (Generate visible, never
  clicked; briefingRequests=0; briefingGenerationTriggered=false) → the browser
  smoke is fully read-only with zero briefing POSTs. The offline deterministic
  fallback POST journey is exercised by the full suite's API tests (disposable
  DBs) and by the committed-state smoke (ONE app-level briefing_runs append to
  local staging, U-series precedent; the disabled path returns before any
  ledger construction, api/briefing.py:355–359, so staging needs no ledger
  table and none is written there).
- S2 external surface: stable error class + `corr=<uuid4hex>` correlation token
  only — never the endpoint URL, response body, or key; API HTTP errors carry
  only allowlisted {error_code, correlation_id}; ops/logging_setup.py redacts
  secret-shaped VALUES (password|secret|token|api_key|apikey assignment families,
  Bearer/sk- tokens, URL userinfo, registered call-time secrets) and truncates
  over-long payloads while preserving benign fields.
- Secret scan over the staged patch: REAL_SECRET_HARD_FAIL=0 (recorded at
  checkpoint; real cluster passwords parsed privately, never printed).

## Agent C read-only review — disposition of all 7 findings

| # | Sev | Finding | Disposition |
|---|-----|---------|-------------|
| C#1 | HIGH | crash-orphaned reserved slots never freed | FIXED (partial): STALE_RESERVATION_SECONDS=900 TTL sweep reserved→pending_reconcile at reserve time; full reconciliation worker DEFERRED R08 |
| C#2 | HIGH | timeout nesting could exceed client budget | FIXED: LLM_TIMEOUT_MAX 600→250; httpx.Timeout(connect=10, read=timeout, write=10, pool=5) → nominal worst case 275s < client 300s (~25s margin); per-read slow-drip residual DEFERRED R08 (documented in AIBriefing.md) |
| C#3 | MED | finalize-from-pending_reconcile / release prose | release stores the result document; finalize-from-pending_reconcile REVERTED (frozen contract §6 + B's held-row safety assertions win; reconciliation is R08) |
| C#4 | MED | client-supplied idempotency key unbounded | FIXED: server-mint when absent; len>128 → 422 |
| C#5 | MED | redaction missed api_key families | FIXED: api_key=/apikey=/FRED_API_KEY assignment redaction added |
| C#6 | MED | factory-present path should still guard | REVERTED: factory-present ALWAYS offline-bypasses (frozen §7.3 test-only seam; production factory=None takes the real guarded path) |
| C#7 | LOW | cost rounding / negative env / finalize race | FIXED: integer ceiling minor-unit cost; negative env values rejected→default; FOR UPDATE row lock finalize-once; `from exc` cause kept internal |

## Gate order (frozen contract §10) — status

main independent verify ✓ → negatives-first ✓ → migration disposable test ✓ →
FULL pytest ✓ (attempt 1 failed ONE fingerprint → repair 1/2 → attempt 2 exit 0:
2928 passed; test-results.md) → leak scan ✓ → CLI ✓ → ruff ✓ → browser 5/5 ✓
(browser-summary.md) → secret scan (checkpoint) → 18-step Git checkpoint →
committed-state smoke → receipt → ONE Chinese summary.