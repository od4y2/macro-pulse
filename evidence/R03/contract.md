# R03 frozen interface contract — AI Security and Cost Control (S1/S2)

FROZEN before parallel work. UNIT=R03. RUN=refactor-20261217.
PREV(R03)=f010bfb99dd0c56e1bf265d17dab739669311c1d (R02 verified tag peeled).
Baseline accepted base 809d8ba (U16.7). Mode B standing authorization.
This contract governs ownership, interfaces, invariants and the gate order.
No agent may edit outside its owned paths. Interfaces below are frozen;
deviations require main approval recorded in docs/decisions.md.

## 0. Ownership (disjoint writable paths; no concurrent same-file edits)

- **main**: `src/macropulse/db/models.py` (ledger model ONLY — additive),
  `alembic/versions/<new>_r03_paid_ledger.py` (NEW additive migration),
  `src/macropulse/briefing/guard.py` (NEW), `src/macropulse/briefing/__init__.py`
  (additive exports only), `src/macropulse/api/briefing.py`,
  `src/macropulse/api/main.py`, `src/macropulse/views/client.py`,
  `app/dashboard.py`, `docs/AIBriefing.md`, `docs/DatabaseContract.md`,
  `docs/decisions.md`, `docs/CoBuildLog.md`, `TASKS.md`, `STATUS.md`,
  `SESSION_STATE.md`, `evidence/R03/*`, Git, DB provisioning/migration testing,
  integration, final gates, Chinese summary.
- **Agent A**: `src/macropulse/briefing/llm.py`,
  `src/macropulse/briefing/generate.py`, `src/macropulse/ops/logging_setup.py` ONLY.
- **Agent B**: `tests/test_r03_paid_boundary.py` (NEW) ONLY.
- **Optional C**: read-only review of S1/S2 design + diffs. No writes. No nested delegation.

PROTECTED (immutable, must stay green — never weaken/remove/skip):
`tests/test_briefing_llm.py` (44), `tests/test_briefing_generate.py` (21),
`tests/test_api_briefing.py` (9), `tests/test_views.py` (43), `tests/test_ops.py`,
`tests/test_briefing.py`, `tests/test_cloud_runtime.py`, all R01/R02 tests,
`src/macropulse/api/schemas.py` (S03/S13 wire shapes), `briefing/run.py`,
`briefing/claims.py`, `briefing/facts.py`, `briefing/prose.py`,
existing alembic migrations, prompt packages, credentials, deployment config.

## 1. Audit findings

- **S1** (P1): paid-call boundary + timeout budget. No identity authorization,
  quota, or idempotency on the POST /briefing path; multiple submits bill
  independently. LLM read timeout default 240 s / cap 600 s vs client fixed
  300 s → client may time out while the server keeps completing (and billing).
- **S2** (P1): upstream detail enters the response. `llm.py` puts the endpoint
  URL, raw exception text, and `response.text[:200]` into exceptions;
  `generate.py` truncates into `warning`; `api/briefing.py` returns it. A gateway
  echoing sensitive fields can leak even truncated. External surface must be
  stable error code + correlation ID only; internal logs allowlisted/sanitized.

## 2. Frozen llm.py exception + timeout contract (Agent A)

Agent A modifies `HttpLlmSource.generate` and `LLMSettings`/constants. The
following protected assertions MUST still hold (verbatim from protected tests):

- `test_generate_http_error_status`: message contains `f"HTTP {status}"` for
  status in {401,429,500,503}; `TEST_KEY` NOT in message. The body echo
  (`response.text[:200]`, e.g. "upstream said no") MUST be REMOVED (S2).
- `test_generate_malformed_json`: message matches `"malformed JSON"`; the raw
  body (`response.text[:200]`) MUST be REMOVED.
- `test_generate_bad_response_shape`: message matches `"empty prose"`.
- `test_generate_transport_error`: message contains `"unreachable"`; `TEST_KEY`
  NOT in message. The endpoint URL and the raw `str(exc)` MUST be REMOVED (S2).
- `test_settings_timeout_accepts_bounds`: `LLM_TIMEOUT_MIN` and `LLM_TIMEOUT_MAX`
  are both accepted (tests reference the CONSTANTS, not literals).
- `test_settings_timeout_out_of_range`: raw in {"0","-5","601","nan","inf"} →
  `LLMConfigError` "out of range". (601 must remain out of range.)
- `test_http_source_uses_settings_timeout` / `..._explicit_timeout_wins`:
  `request.extensions["timeout"]["read"]` == the configured/explicit read value.
- `test_settings_from_env_*`: missing-var names-only, unsupported provider,
  128-char model, extra-body parsing — all unchanged.
- `test_generate_request_shape_and_happy_path`: POST path `/v1/chat/completions`,
  `Authorization: Bearer <key>`, body model/temperature/messages unchanged.

R03 changes A MUST make:
1. **Lower `LLM_TIMEOUT_MAX` from 600.0 to 270.0** (reject the unsafe 600 s path;
   leaves ≥30 s persistence/fallback margin under the client `BRIEFING_TIMEOUT`
   300 s). Keep `LLM_TIMEOUT_MIN=1.0`, default `LLM_TIMEOUT_SECONDS=240.0`.
   Update the module docstring/comments to the new budget. `600` now out of range.
2. **Sanitize every raised exception (S2)**: each `LLMTransportError`,
   `LLMResponseError` message carries ONLY a stable closed phrase + a correlation
   ID — never the URL, never `response.text`, never the raw upstream exception
   text, never the key. Preserve the stable phrases the protected tests match
   (`HTTP {status}`, `malformed JSON`, `empty prose`, `unreachable`). Append a
   correlation ID token `corr=<32-hex>` (uuid4().hex) generated per failure.
   `LLMConfigError` keeps naming missing VARIABLE NAMES only (unchanged).
3. **Bound transport waits (S1)**: replace the single scalar `timeout=` with an
   `httpx.Timeout(connect=10.0, read=<configured read>, write=30.0, pool=10.0)`
   so the READ window stays the configured value (protected tests assert read)
   while connect/write/pool are bounded. The total server LLM budget
   (read ≤270 + small transport waits) stays below the client 300 s with margin.
4. Keep `SecretStr`, call-time env reads, `extra_body` merge-under-fixed-keys,
   loopback proxy bypass, `_extract_content` shape gates — all unchanged.

A MAY add a module-level helper to mint correlation IDs and a closed error-code
mapping. A MUST NOT change the public `LlmSource` protocol, `HttpLlmSource`
constructor signature, `LLMSettings` fields, `build_prompt`/`build_system_prompt`,
`LLM_PROMPT_VERSION`, or `SUPPORTED_PROVIDERS`.

## 3. Frozen generate.py contract (Agent A)

Protected (`test_briefing_generate.py`) MUST stay green:
- `test_transport_error_falls_back`: injected `LLMTransportError("connection reset
  by peer")` → `warning.startswith("llm_transport_error:")` AND `"connection reset"
  in warning`. Therefore `_detail(exc)` MUST still quote `str(exc)` truncated.
- `test_warning_detail_is_truncated`: warning ends `"..."`, `len < 260`,
  `warning.split(":")[0] in FALLBACK_WARNINGS`.
- `test_every_fallback_warning_in_closed_vocabulary`: `FALLBACK_WARNINGS` is the
  EXACT 8-tuple — A MUST NOT add/remove reasons.
- `test_config_warning_names_variables_not_values`, `test_two_generations_append_
  two_runs`, `test_record_run_false_persists_nothing`, all gate tests — unchanged.

R03 reality: S2 sanitization happens at the llm.py SOURCE (real provider
exceptions carry only stable code + corr ID). `generate.py` keeps `_detail`
truncation as a defense-in-depth backstop (injected test exceptions still quote
their detail). A's generate.py change is MINIMAL: update the module docstring to
record the R03 sanitization boundary (real upstream detail never reaches `_detail`
because llm.py no longer puts it in exceptions); optionally add a comment noting
the correlation ID travels inside the sanitized exception detail. A MUST NOT
change `generate_briefing`'s signature, `BriefingOutcome` fields, the gate order,
`compose_document`, or `FALLBACK_WARNINGS`. The route (main) wraps the real paid
egress with the durable reservation; generate.py needs NO reservation hook.

## 4. Frozen logging_setup.py contract (Agent A)

Protected (`test_ops.py`) MUST stay green:
- `test_jsonl_logging_roundtrip`: `log_event` keeps `ts`,`level`,`event` plus
  benign fields verbatim (`run_id=7`, `trigger="manual"`, `level="warning"`).
- `test_log_event_serializes_non_json_fields_via_str`: `error=RuntimeError("boom")`
  → `"boom" in entry["error"]` (benign exception str preserved).

R03 change (S2): add VALUE-BASED secret redaction to `_json_record` so the generic
structured serializer applies the same sanitization policy as the briefing path:
redact secret-looking string values (Bearer tokens, `sk-`-style keys,
`password=`/`secret=`/`token=` assignments, URLs carrying userinfo credentials,
and any value equal to a configured `LLM_API_KEY`/`MACROPULSE_PAID_*` secret read
at call time) → replace with `"[REDACTED]"`; truncate over-long string values
(> 2000 chars) with a `"..."` suffix. MUST preserve benign short strings/numbers
(`"boom"`, `run_id`, `trigger`) and the `ts`/`level`/`event` keys. MUST NOT change
`log_event`/`setup_logging` signatures, `LOGGER_NAME`, the event vocabulary, or
the JSONL format. Redaction is additive defense-in-depth; it never drops a field
the protected tests assert.

## 5. Durable ledger (main — models.py + additive migration)

NEW additive side-table `briefing_paid_ledger` (main exclusively owns models.py +
the new migration; verified ONLY in the disposable cluster). Reusing reliable
storage: `briefing_runs` is append-only audit without principal/key/cost fields,
so a dedicated additive ledger is required for the cross-process reservation
guarantee (ARCHITECTURE_TARGET line 18; in-memory acceptance FORBIDDEN).

Columns (SQLAlchemy 2.0 Mapped style, matching house models):
- `id` BigInteger PK autoincrement
- `principal` String(64) not null
- `idempotency_key` String(128) not null
- `request_digest` String(64) not null  (sha256 hex of canonical digest)
- `country_iso3` String(3) not null
- `evidence_version` String(32) not null
- `model_policy` String(128) not null
- `status` String(20) not null default "reserved"
  (closed: reserved|completed|fallback|failed|pending_reconcile|released)
- `reserved_cost_minor` BigInteger not null  (worst-case, integer minor fractions)
- `actual_cost_minor` BigInteger nullable
- `input_tokens_bound` Integer not null
- `output_tokens_bound` Integer not null
- `correlation_id` String(64) not null
- `briefing_run_id` BigInteger nullable FK briefing_runs.id
- `result_prose` Text nullable        (stored for idempotent replay; no re-call)
- `result_status` String(16) nullable
- `result_model` String(128) nullable
- `result_warning` Text nullable
- `error_code` String(32) nullable    (closed stable code on failure)
- `utc_day` Date not null             (UTC day for daily caps)
- `reserved_at` DateTime(tz) not null server_default now()
- `finalized_at` DateTime(tz) nullable
Constraints: UNIQUE(principal, idempotency_key); INDEX(utc_day);
INDEX(principal, utc_day); INDEX(status). Additive only — no existing column/table
altered. Migration down_revision="b7e3f1a9c2d4" (current head). Migration tested
in disposable DB: upgrade head, idempotent re-upgrade, downgrade -1, revision
identity, table/constraint publication consistency.

## 6. guard.py public API (main — NEW src/macropulse/briefing/guard.py)

Server-held, deny-by-default. The trusted principal comes from SERVER config read
at call time — NEVER from raw client identity headers. The idempotency key is a
request-correlation token, not an identity.

- `PaidBoundaryError(RuntimeError)` base; subclasses:
  `PaidDisabledError` (no trusted principal/policy → paid path disabled),
  `PaidPolicyError` (unknown/unapproved model policy),
  `PaidQuotaError` (global or per-principal UTC daily cap would be exceeded),
  `PaidConcurrencyError` (concurrent slots full),
  `PaidConflictError` (same principal+key, different digest),
  `PaidPendingError` (same principal+key+digest still reserved/pending).
- `PaidPolicy` dataclass resolved from server env at call time (`from_env()`):
  `enabled` (MACROPULSE_PAID_ENABLED, default False — deny by default),
  `principal` (MACROPULSE_PAID_PRINCIPAL, default None),
  `max_concurrent` (MACROPULSE_PAID_MAX_CONCURRENT, default 2),
  `daily_cap_minor` (MACROPULSE_PAID_DAILY_CAP_MINOR, default 100000),
  `principal_daily_cap_minor` (MACROPULSE_PAID_PRINCIPAL_DAILY_CAP_MINOR, default 50000),
  `input_bound_tokens` (default 20000), `output_bound_tokens` (default 4000),
  `input_price_per_mtok_minor` (default 3000), `output_price_per_mtok_minor` (default 15000),
  `approved_policies` (MACROPULSE_PAID_APPROVED_POLICIES comma list; default empty →
  any resolved model policy is UNKNOWN → reject unless explicitly approved).
  `worst_case_cost_minor()` = ceil(input_bound*input_price/1e6 + output_bound*output_price/1e6)
  in integer minor fractions. `is_paid_enabled()` = enabled AND principal present.
- `canonical_digest(country_iso3, evidence_version, model_policy) -> str`
  (sha256 of canonical JSON with sorted keys).
- `Ledger(session_factory)`:
  - `reserve(policy, *, principal, idempotency_key, digest, country_iso3,
    evidence_version, model_policy, correlation_id) -> Reservation` —
    ONE transaction: pg_advisory_xact_lock (global day key + principal day key) →
    check concurrent slots (count status='reserved') < max_concurrent →
    check global UTC-day sum(reserved_cost_minor where status in
    reserved/completed/fallback/failed/pending_reconcile) + worst_case ≤ daily_cap →
    check per-principal day sum + worst_case ≤ principal_daily_cap →
    check UNIQUE(principal,key): existing same digest completed/fallback →
    return existing (idempotent replay); existing same digest reserved/pending →
    PaidPendingError; existing different digest → PaidConflictError →
    INSERT reservation row (status='reserved', reserved_cost_minor=worst_case,
    utc_day=today UTC) → COMMIT (closes txn BEFORE network). Unknown policy →
    PaidPolicyError before any insert. Disabled → PaidDisabledError.
  - `finalize(reservation, *, status, actual_cost_minor, briefing_run_id=None,
    result=None, error_code=None)` — finalize ONCE (idempotent guard: only a
    'reserved' row transitions; a second finalize is a no-op). Stores result
    prose/status/model/warning for replay. Separate txn.
  - `release(reservation)` — no egress happened (status='released', actual_cost=0).
  - `hold_for_reconcile(reservation, *, error_code, briefing_run_id=None)` —
    unknown timeout (status='pending_reconcile'); never resend blindly.
  - `lookup(principal, idempotency_key) -> row | None`.
- `Reservation` dataclass: id, principal, idempotency_key, digest, status,
  reserved_cost_minor, correlation_id, result fields.
- NO process-only counter fallback. All guarantees are durable PostgreSQL
  (advisory xact locks + unique constraint), cross-process.

## 7. api/briefing.py + api/main.py wiring (main)

- `create_app` gains optional `paid_policy_factory` / ledger wiring on app.state
  (injectable for tests; default resolves server env at call time). The existing
  `session_factory` / `llm_source_factory` injection is UNCHANGED (protected tests).
- POST /briefing flow (body shape UNCHANGED — `BriefingGenerateRequest`):
  1. Read optional `X-Idempotency-Key` header (request-correlation, not identity).
  2. Resolve country (404 unknown — unchanged), latest rows (unchanged).
  3. `factory = app.state.llm_source_factory`. If factory is NOT None → OFFLINE
     injected source (test/mock): NO paid reservation, NO principal requirement;
     call generate_briefing(llm_source=factory()) exactly as today. Absent
     idempotency key → no dedup (two POSTs → two runs, protected). This keeps
     every protected test_api_briefing test green.
  4. If factory is None → REAL paid path: resolve PaidPolicy from server config.
     If not is_paid_enabled() → paid DISABLED → pass a disabled source that yields
     the deterministic fallback (warning `llm_not_configured:`), NO egress, NO
     reservation. (Deny by default.)
  5. If paid enabled: resolve the real model policy (LLM_MODEL); compute digest
     (country, DATA_VERSION evidence_version, model_policy). If idempotency key
     present and ledger has a completed/fallback same-digest row → return the
     STORED result (no new generation, no egress). Same-digest pending → 409
     pending; different digest → 409 conflict. New key → `Ledger.reserve(...)`
     (txn commits before network), then generate_briefing with the real source,
     then finalize ONCE based on outcome:
       - used_llm True → finalize completed (actual cost from bounded estimate),
         store prose/run_id.
       - fallback warning llm_transport_error → hold_for_reconcile (unknown timeout).
       - fallback warning llm_response_error → finalize failed (conservative
         worst-case actual cost), store run_id.
       - fallback banned_phrase/fabricated_number/frame_conflict/empty_llm_prose →
         egress succeeded, prose rejected → finalize fallback (cost incurred),
         store prose/run_id.
       - fallback llm_not_configured/no_validated_statements → NO egress → release.
  6. External error surface ALLOWLISTED: stable error_code + correlation_id only
     (HTTPException detail never carries upstream URL/body/raw text). 409 for
     conflict/pending; 402/429 for quota/concurrency (stable codes); 403 for
     denied principal. The 200 fallback document path is unchanged in shape.
- GET /briefing/{run_id} and read-only history UNCHANGED (no ledger access).
- The ledger is touched ONLY on the real paid POST path; read paths never query it
  (so the read-only staging browser smoke needs no ledger table).

## 8. views/client.py + app/dashboard.py (main)

- `generate_briefing(country_iso3, *, idempotency_key: str | None = None)` —
  additive optional kwarg (protected `generate_briefing("USA")` still works, body
  `{"country_iso3":"USA"}` unchanged, read timeout BRIEFING_TIMEOUT, retries=0).
  When idempotency_key given, send `X-Idempotency-Key` header. NO automatic POST
  retry (retries=0 kept). `_request` gains an optional `headers` passthrough.
- `app/dashboard.py`: the Generate button handler mints ONE idempotency key per
  explicit click (`uuid4().hex`, stored in session_state keyed by the click intent)
  and passes it to generate_briefing. NO generation on rerender; the key is minted
  only inside the `if st.button(...)` branch. Read-only preview/history unchanged.
  The smoke harness never clicks Generate → zero POST (protected u11 invariant).

## 9. Agent B test contract (tests/test_r03_paid_boundary.py — NEW, black-box)

B designs adversarial fixtures INDEPENDENTLY from A's implementation (read this
contract + the public API, NOT A's source). Offline mock transport ONLY; zero real
paid egress; zero real credentials. DB-backed tests use the conftest `session`
fixture (guarded disposable PostgreSQL); concurrency opens extra sessions on
`session.get_bind()` (real PostgreSQL advisory locks + unique constraint, NOT
in-memory). Synthetic fixtures labeled `evidence_label="synthetic"` where they are
observations; fictional secret markers (e.g. `sk-MARKER-...`, `Bearer MARKER`,
`https://user:MARKER@host`) injected into nested provider exceptions/responses.

Coverage (each a named test):
- concurrent same-key workers at quota → exactly ONE reservation/egress, others
  replay existing or get pending/conflict (real PG race, multiple connections).
- distinct keys at the daily cap → cap enforced transactionally (no over-spend).
- per-principal cap vs global cap boundary.
- concurrent slots full → PaidConcurrencyError, no egress.
- restart simulation: a 'reserved'/'pending_reconcile' row survives a new
  Ledger/session (durable, not process memory); reconcile holds, never resends.
- digest mismatch (same key, different country/evidence/model) → PaidConflictError.
- denied/disabled principal (no server principal/policy) → paid disabled, fallback,
  zero egress.
- unknown/unapproved model policy → PaidPolicyError, zero egress.
- read timeout / lost response → hold_for_reconcile, reservation NOT released,
  no blind resend.
- provider echo with fictional markers in nested exception/response → ZERO marker
  occurrences in API response, persisted ledger result_warning, ops log, and UI
  fields (assert marker absent everywhere; stable code + corr ID present).
- open briefing history WITHOUT generation → zero POST, zero egress.
- one simulated authorized send (mock transport) + ZERO real sends (count outbound
  at the transport boundary; assert exactly the simulated count).
- idempotent replay: same key+digest completed → stored result returned, no second
  egress; finalize-once (second finalize no-op).
- SecretStr preserved; key never in any exception/log/response.

B reports concise structured results (≤250 words). B never weakens assertions.

## 10. Invariants + gate order

- Zero real paid requests anywhere in R01–R05. Offline mocks only.
- U16.7 preserved: releases_timeline 89+14 tests, stable cutoff labels, four date
  kinds, no look-ahead, archive-only proxies, history==chart==CSV, TSTX 16:00Z,
  widget identities/navigation/defaults/mobile/a11y. R01/R02 suites stay green.
- S03 schema + S13 response shapes + legacy import paths preserved (additive only).
- Gate order: contract freeze → A+B parallel (+C read-only) → main implements
  guard/ledger/migration/api/client/dashboard/docs → main independent verify of
  A+B (read diffs + ruff + protected tests) → integrated focused (protected
  briefing/views/ops/api + R03) → negatives-first proof → migration disposable-DB
  test → Tier2 FULL pytest (MANDATORY R03) → ownership leak scan → CLI smoke →
  ruff owned → browser smoke 5 scenarios (cold-1,warm-switch,u11-briefing,
  u12-integration,asset-block; NO_CAPTURE=1; zero paid) → secret scan staged →
  18-step Git checkpoint (PREV=f010bfb, tag macropulse/refactor-20261217/R03) →
  committed-state smoke (NO second full suite) → receipt outside commit → ONE
  Chinese summary (22 items) → auto-proceed R04. STOP after R05.
- Tier1 focused during development; max 2 targeted repairs per identical failure
  fingerprint; full suite ONCE per unchanged final candidate.
