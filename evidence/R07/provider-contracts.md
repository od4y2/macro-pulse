# R07 — Provider Contracts (unit R07, audit finding A5)

RUN refactor-20261217 · MODE B+ overnight (R06→R07→R08) · branch codex/macropulse-refactor-20261217 · REMOTE origin
PREV = `4b728b6fe0fc783fa9235bed6b646d080761866c` (verified R06 tag-peeled) · execution day 2026-12-17 (UTC)
Checkpoint refs (commit SHA / annotated tag object / remote verification) are recorded in the private post-push receipt `R07/receipt.md`; this file is committed BEFORE the push and carries no remote claim.

## 1. Finding and fix

A5 (P2): `ops/refresh.py` dispatched providers in TWO places — `default_connector_factory` (constructor if-chain, former lines 163–177) and `_do_fetch` (fetch-method if-chain, former lines 180–190). Adding a provider required editing both; `connectors/base.py:47` `FetchedSeries.system` comment omitted `"bis"`.

Fix: ONE explicit binding table in NEW `src/macropulse/connectors/adapters.py`:

- `FetchTarget` — structural `Protocol` (`system` / `code` / `country_iso3`); `ops.refresh.SeriesTarget` satisfies it, so adapters/connectors never import `ops` (no cycle; verified no connector imports ops).
- `ProviderBinding(NamedTuple)` — `factory: Callable[[], Any]` (lazy constructor) + `fetch: Callable[[Any, FetchTarget], FetchedSeries]` (adapter dispatch).
- `PROVIDER_BINDINGS: dict[str, ProviderBinding]` keyed by the EXACT existing source-system identifiers: `world_bank`, `fred`, `ilostat`, `bis`. Static and explicit — no dynamic plugin discovery, no entry points.
- `binding_for(system)` — unknown systems raise `ValueError(f"unknown source system {system!r}")` (message identical to the former both-place refusal).
- `register_binding(system, binding)` — test seam for a fifth source; registration alone never approves a new PERSISTED source (catalog/schema governance still required).
- `connector_for(system)` = `binding_for(system).factory()`; `fetch_via_binding(connector, target)` = `binding_for(target.system).fetch(connector, target)`.
- `refresh.default_connector_factory` and `refresh._do_fetch` are now THIN delegations via module attribute (late binding), preserving names, signatures, and the public import surface.

## 2. Provider argument contract (measured)

| system | adapter call (positional, kwargs empty) | factory |
|---|---|---|
| world_bank | `connector.fetch_indicator(target.code, target.country_iso3)` | `WorldBankConnector()` |
| fred | `connector.fetch_series(target.code, target.country_iso3)` | `FredConnector()` |
| ilostat | `connector.fetch_dataflow(target.code, target.country_iso3)` | `IlostatConnector()` |
| bis | `connector.fetch_policy_rate(target.country_iso3)` — code IGNORED; NOT `bis.fetch_dataflow()` (the no-arg SDMX metadata accessor) | lazy `from macropulse.connectors.bis import BisConnector` inside `_bis_factory` (U15 laziness preserved) |

Provider-specific defaults (FRED country/realtime defaults, ILOSTAT sex/time defaults, BIS frequency "M" full history) stay inside the connectors' public methods — adapters pass only the frozen positional arguments. Verified by recording fakes in `test_fetch_via_binding_makes_exact_provider_call[4]` + `test_direct_adapter_matches_binding_dispatch[4]` and by the private 35-check offline sanity (args + direct-function parity per provider).

## 3. Preserved behavior (measured, not asserted from source)

- Payload pass-through: the adapter returns the connector's `FetchedSeries` as the SAME object; points (incl. `None` value + `missing_reason`), `sha256(raw_payload)`, system/series_id/country/evidence_label, tz-aware UTC `retrieval_time` unchanged (`test_adapter_preserves_payload_unchanged`).
- Retry classification stays in `connectors/base.py` (`RetryableFetchError` vs `ConnectorError`, `RETRYABLE_HTTP_STATUSES`); through the binding: transient → `attempts==2`, `sleeps==[1.0]` (base_delay, no real waiting); permanent → 1 call, no sleep, raises (`test_retryable_through_binding_retries_then_succeeds`, `test_permanent_through_binding_fails_on_first_attempt`).
- No duplicate writes after retry + idempotent re-run (guarded disposable `session`): retry-then-succeed refresh writes raw=3 / normalized=3 once; identical re-run adds 0 normalized rows (raw archive grows 3→6, append-only per locked S17) (`test_refresh_retry_writes_no_duplicates_and_rerun_is_idempotent`).
- Pinned-observation provenance trace (2021 NULL point): FetchedPoint → RawObservation (payload `series_id`/`raw_payload` sha256 match, `source.system=="world_bank"`, `source.code`, country, `retrieved_at==12:00Z` full timestamp, vintage isoformat, missing_reason, evidence_label) → NormalizedObservation (same identity/source_id, value None, missing_reason, vintage==point.vintage, retrieval/release at DAY granularity midnight-UTC per locked S06 `_as_utc`) (`test_pinned_observation_provenance_traces_end_to_end`). Release-vs-retrieval semantics unchanged.
- Unknown-system refusal at ALL five surfaces (binding_for / connector_for / fetch_via_binding / default_connector_factory / _do_fetch) BEFORE any provider call (`test_unknown_system_is_refused_everywhere`, recording connector shows zero calls).
- FRED no-API-key guard stays in `refresh_series` orchestration (`target.system=="fred" and not connector.live` → `no_api_key`); untouched by R07.
- Compatibility import surface preserved: `ops.snapshot_import` (`ConnectorFactory`, `SeriesTarget`, `_do_fetch`, `_latest_by_period`), `ops.release` (`SeriesTarget`, `plan_series`), `scripts/u14_import.py` / `scripts/u15_import.py` (`default_connector_factory`, `ensure_reference_data`, `plan_series`), `tests/test_ops.py` injection seam (`connector_factory=factory_returning(fake)`). `si._do_fetch is rf._do_fetch` verified under the service env.
- `base.py:47` comment now `"fred" | "world_bank" | "ilostat" | "bis"` (comment-only; no behavior change).

## 4. A5 acceptance proof — fifth source, one entry

`test_fifth_fake_binding_flows_through_same_table`: a fake fifth binding added via ONE `monkeypatch.setitem(PROVIDER_BINDINGS, "fake_provider", ...)` flows through `binding_for` / `connector_for` / `fetch_via_binding` AND the preserved `refresh.default_connector_factory` / `refresh._do_fetch` — with the four existing bindings' factory/fetch objects UNCHANGED and zero edits to any existing provider, adapter, or refresh macro. `test_register_binding_adds_and_overrides_one_entry` pins add/override semantics on a monkeypatched copy (original dict restored). All table mutations in tests are monkeypatch-restored; the shipped table is never permanently mutated.

## 5. Test inventory and measured outcomes

New file `tests/test_r07_provider_contract.py` (Agent B, black-box against the frozen contract; 13 test functions, **22 collected cases** — the agent's handoff said 25; actual collection governs):

1. `test_binding_table_covers_exactly_four_systems` (1)
2. `test_fetch_via_binding_makes_exact_provider_call` (4, parametrized)
3. `test_direct_adapter_matches_binding_dispatch` (4)
4. `test_adapter_preserves_payload_unchanged` (1)
5. `test_unknown_system_is_refused_everywhere` (1)
6. `test_fifth_fake_binding_flows_through_same_table` (1)
7. `test_register_binding_adds_and_overrides_one_entry` (1)
8. `test_connector_for_builds_the_real_connector` (4 — real constructors, offline-safe)
9. `test_refresh_delegates_thinly_to_adapters` (1 — late-bound spies)
10. `test_retryable_through_binding_retries_then_succeeds` (1)
11. `test_permanent_through_binding_fails_on_first_attempt` (1)
12. `test_refresh_retry_writes_no_duplicates_and_rerun_is_idempotent` (1, guarded DB)
13. `test_pinned_observation_provenance_traces_end_to_end` (1, guarded DB)

Measured runs (interpreter ~/venvs/mp-dev/bin/python 3.13, import identity pinned to worktree/src, guarded disposable-DB env private):

| run | scope | result |
|---|---|---|
| private offline sanity (35 checks) | lazy BIS, table shape, factories, args, payload hashes, refusal messages, fifth binding, delegation, retry, import surface | ALL_TRUE |
| r07_dev_ops | test_ops + test_u15_snapshot_import + test_release + test_u15_bis + 3 connector files | 157 passed, exit 0 (15.14s) |
| r07_dev_contracts | test_r07_provider_contract.py | 22 passed, exit 0 (1.98s); both DB tests RAN (not skipped) |
| **r07_full (ONE full pytest, final unchanged candidate)** | whole suite | **3326 passed** (3304 R06 + 22 new), 0 skipped / 0 xfail, exit 0, 258.31s, 1 pre-existing StarletteDeprecationWarning |
| ruff check+format | adapters.py, base.py, refresh.py, test_r07_provider_contract.py | All checks passed; files unchanged by format |

No existing test was deleted, weakened, or skipped; no source-text assertions were added (behavioral only). Zero product repairs were needed (0/2 budget used); the single repair was a private service-launcher `-c` syntax fix (compound statement after `;` needs a newline) — infrastructure only, candidate untouched.

## 6. Smoke (committed-candidate services, disposable clone)

- Clone `mp_refactor_20261217_r07smoke` on the guarded isolated :5439 cluster: identity 13/13, `alembic upgrade head` → **c3d4e5f6a7b8 UNCHANGED** (R07 makes NO schema change), 13 tables / 56831 rows copied READ-ONLY from staging :5435 (staging NEVER written/migrated; head b7e3f1a9c2d4 untouched), per-table counts verified, generation 49809, revision namespace `mp_refactor_20261217_r07smoke.885262`.
- Services: API :8002 pid 60223 / dash :8132 pid 60224, cwd=worktree, PYTHONPATH=worktree/src, DATABASE_URL=clone; ALL LLM_*/MACROPULSE_PAID_*/NEON/FRED env stripped. `R07_IMPORT_IDENTITY_OK` under the exact service env (adapters from worktree, exact four keys, BIS lazy at import, fifth-binding probe through refresh, unknown refusal, snapshot surface, PIN_HEADER). `/health` ok/database. Pre-existing :8000/:8001 (original repo) untouched.
- CLI smoke `python -m macropulse.smoke`: exit 0, ok/database (read-only).
- Browser FIVE scenarios, ONE harness run, `MACROPULSE_SMOKE_NO_CAPTURE=1`, `MACROPULSE_SMOKE_ONLY=cold-1,warm-switch,u15-gdp-rates,u14-gdpc1,u12-integration`, pins evidence/U16.2/staging-pins.json: **passed:true, sessions_reported 5==5**, 251.52s; per-session elapsed 18.99/22.47/56.41/68.01/73.83s with real step traces (cold-1 MOBILE 390×844 incl. mobile-viewport + all six tabs; warm-switch country-change; u12-integration full healthy journey incl. overview/overview-card API ground truth, comparison reconciliation, BRA three display modes, research lab, provenance honest-unavailable, briefing inspect-only; u14-gdpc1 confirmed-marks three-point exact delta + archive vintage + release-date precision; u15-gdp-rates GDP index base-1960 handpins + 10-economy coverage + rate 10-month-end raw/API identity + DEU gap/BIS-US distinct definitions). Desktop 1440×900 + mobile both covered. **0 consoleErrors / 0 pageErrors / 0 failedRequests** in every session. `briefingGenerationTriggered:false` → ZERO paid. ZERO capture files (harness gates every screenshot on NO_CAPTURE; report `shots` entries are planned-path metadata only — verified 0 png/jpg/webm/zip on disk).
- Committed-state smoke (post-checkpoint, private `r07_committed_smoke.py`): head/tree == tested candidate, worktree clean, service identity, health, revision + pinned reads, committed adapter-wiring identity (table four keys, exact adapter calls, BIS lazy factory, seam functions, refusal message, refresh delegation + NO surviving dual dispatch + preserved surface + FRED guard, base comment, snapshot_import surface, contract tests present). Result recorded in the private receipt.

## 7. Economic correctness

Provider-specific periods and release-vs-retrieval semantics are untouched: adapters pass through the connectors' own `FetchedSeries` (same object), persistence/normalization code is byte-identical to R06, and the pinned-observation DB test traces period/value/missing_reason/vintage/retrieval/release end-to-end under the locked S06 day-granularity rules. All test payloads are offline synthetic fixtures, explicitly labeled (series_id/raw_payload/error markers "R07 fixture", "fixture"; `make_series` WB-shaped fixture from test_ops) and isolated in the test layer. No source-catalog or live-data alteration; no real provider traffic; no paid calls.

## 8. Risks and limitations (for independent re-verification)

- A genuinely new PERSISTED source still requires catalog/schema governance — `register_binding` is a test seam, not an approval path (residual risk declared in AUDIT_CROSSWALK A5; unchanged).
- Dispatch is asserted POSITIONAL-ONLY (kwargs must be empty) per the frozen contract; a future provider needing keyword arguments must extend its adapter explicitly (intended strictness, not an accident).
- `register_binding` mutates the module-level dict in place; tests restore via monkeypatch. Production code never calls it.
- BIS laziness is verified behaviorally at import time in a fresh interpreter (private sanity + service identity check); a full-suite sys.modules-order test would be fragile and was deliberately NOT written.
- Agent B's handoff claimed 25 cases; actual collection is 22 (13 functions). Actual counts govern; no coverage gap — the case list in §5 is complete.
- The browser set exercises the READ path fed by the dispatch layer (imported data); the refresh WRITE path is covered by the guarded-DB tests, not by live provider traffic (forbidden).

### Suggested Codex spot-checks
1. `git show <R07 commit>` — confirm the diff touches ONLY adapters.py (new), refresh.py (imports + two delegations), base.py (comment), Architecture.md, the new test file, this evidence file, and the five state docs.
2. `refresh.py` — no surviving `if target.system ==` / `if system == "world_bank"` chains; `ConnectorFactory`/`SeriesTarget`/`_do_fetch`/`_latest_by_period`/`default_connector_factory` intact; FRED `no_api_key` guard unchanged.
3. `adapters.py` — four exact keys; BIS adapter calls `fetch_policy_rate(country)` only; `_bis_factory` lazy import; refusal message identical.
4. Re-run `tests/test_r07_provider_contract.py` + `tests/test_ops.py` + `tests/test_u15_snapshot_import.py` under the guarded env; expect 22 + 157-node green.
5. Fifth-binding proof: add one fake entry, observe both refresh surfaces dispatch through it with the four originals unchanged.

## 9. Timing and agents

R07 start 2026-12-17T17:29:00Z (preflight PASS) → gates complete ~17:52Z → checkpoint recorded in private receipt. Wall-clock ≈ 25–35 min (exact checkpoint time in receipt). ONE parallel test Agent B (~314s wall, 32343 tokens, 28 tool uses; black-box frozen contract; wrote ONLY the test file; ran nothing). Main owned implementation, ALL tests/Git/DB/services; no second agent (no critical-path saving). Full pytest 258.31s; browser 251.52s; dev nodes 15.14s + 1.98s.
