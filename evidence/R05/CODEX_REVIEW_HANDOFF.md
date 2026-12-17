# R05 CODEX Review Handoff — RUN refactor-20261217 (MODE B, R01–R05)

STATUS: FINALIZED before the R05 checkpoint commit. All gates measured green
on the unchanged final candidate (see §9 and evidence/R05/parity.md). This
file is committed with R05; the R05 commit SHA itself is recorded in the
private receipt and the unit summary (no self-referential commit).

## 1. Identity

- Original audit SHA: `a15316cbdecbfdf3a305ef935ab80180ccd804df` (U16.6).
  Historic scores 70/65/63 are diagnostic objectives only; final independent
  scoring is R10's job (separate, not self-scored here).
- Execution baseline (BASE): `809d8ba369dbc51396affc506c9e72c962c2954a` (U16.7).
- Worktree: `/Users/henryliu/Developer/macro-pulse-refactor-20261217`
- Branch: `codex/macropulse-refactor-20261217` (NON-DEPLOYING; never pushed to
  main / innovationlab-upgrade; no deployment triggers).
- RUN: `refactor-20261217`. Authorization: MODE B master execution
  authorization (R01→R05 sequential, auto-proceed, STOP after R05 —
  mandatory architecture review stop; no R06–R10, no U-series resume).
- Protected refs (verified unmoved at every checkpoint):
  main `0d2fbbe9ec3394231bb990376dfd5d8136d10adb`;
  innovationlab-upgrade `809d8ba369dbc51396affc506c9e72c962c2954a`.

## 2. R01–R05 checkpoint map (commit / annotated tag object / peeled)

| Unit | Commit SHA | Tag | Tag object | Peeled == commit |
|---|---|---|---|---|
| R01 Database Safety | `b5917c924d25926ffff517636b37da73d9936065` | macropulse/refactor-20261217/R01 | (see receipt) | verified remote |
| R02 Data Integrity & Pagination | `f010bfb99dd0c56e1bf265d17dab739669311c1d` | macropulse/refactor-20261217/R02 | (see receipt) | verified remote |
| R03 AI Security & Cost Control | `aaf50a9f256247f31fb8a97512ae16434f0f580a` | macropulse/refactor-20261217/R03 | (see receipt) | verified remote |
| R04 Snapshot & Cache Consistency | `fb5c2b6827891a9ae23e1b41c76f8f9fb7f49ae9` | macropulse/refactor-20261217/R04 | `5a52445ac5b45d927289903a8b900a63ab91c205` | verified remote |
| R05 Unified Research Engine | [recorded in receipt + summary after commit — no self-reference] | macropulse/refactor-20261217/R05 | [recorded in receipt] | [verified at checkpoint] |

PREV chain: BASE 809d8ba → R01 b5917c9 → R02 f010bfb → R03 aaf50a9 →
R04 fb5c2b6 → R05 (this commit). PREV(R05) = `fb5c2b6827891a9ae23e1b41c76f8f9fb7f49ae9`.
Rollback target for R05 = R04 fb5c2b6 (code rollback only; DB recovery is a
separate procedure — no automatic DB restore was performed or authorized).
R04 tree `1ac883758f9bb6cc3bd6db30237dd9b0a32576c5`.

## 3. Finding resolution matrix (audit crosswalk A1–A6 / E1–E4 / T1–T3 / S1–S2)

Statuses: RESOLVED / PARTIALLY RESOLVED / DEFERRED / UNRESOLVED / NOT APPLICABLE.
Line numbers below belong to the audit SHA unless marked "current".

| ID | Sev | Finding (audit) | Owner unit | Status | Evidence / residuals |
|---|---|---|---|---|---|
| A1 | P1 | Pagination silent truncation (client.py:146–184 empty-before-total; routes.py:230–242 independent snapshots) | R02 (+R04 residual) | RESOLVED | R02: `_get_all` pins announced total, rejects early-empty/drift/duplicates/oversize/overrun; whole-batch discard; routes `/metrics` count==served. evidence/R02/pagination-matrix.md; negatives-first proof OLD silently truncates / NEW raises. Same-total content swap residual closed by R04 revision pin (409 before count/rows). |
| A2 | P2 | Page orchestration concentrated in dashboard.py (six top tabs, ~700-line comparison branch, cross-page writes) | R06 | DEFERRED | Out of MODE B scope (R06–R10 not authorized). dashboard.py remains monolithic; R05 added wiring only, no decomposition. |
| A3 | P2 | Same case computed twice (research_cases.py:340–379 vs dashboard.py:969–983, plus lab :2898); parameter mapping scattered | R05 | RESOLVED | One `compute_pair_research` per request+revision; builders attach `FeatureResult.computation`; case chart consumes it (no rebuild); lab routes through the same entry. evidence/R05/parity.md (measured; §2–§4). |
| A3-companion | P2 | Weak feature contract + back-edge to views (registry loader `object`; result.py mutable containers; research_cases.py:38–50 imports views research/naming logic) | R05 | RESOLVED | Typed frozen `ResearchRequest`/`PairResearch`; registry `FeatureLoader`/`FeatureFallback` runtime-checkable Protocols; `computation` field (compare=False, repr=False) + defensive deepcopy of containers; pairing/regression cores moved to `analysis/research.py` (pure), views keep compatibility re-exports with object identity; computation back-edge removed (formatting imports remain by design; the rates coverage warning path shares the ONE kernel, parity-pinned per C#2). Container TYPE residual: list/dict preserved for pin compatibility → PARTIALLY RESOLVED aspect documented below. |
| A4 | P2 | Cache granularity vs research revision (fetch.py TTL+schema key; global data-cache clears; mixed batches) | R04 | RESOLVED | `dataset_generation` table + triggers on 10 dataset tables; revision `namespace:generation` (PG dbname.OID); `X-Dataset-Revision-Pin` → 409 `dataset_revision_conflict` BEFORE count/rows; RR first-statement; revision primary cache-key dimension; 18-site threading; scoped `_clear_read_cache`; whole-batch discard + "Start fresh run". evidence/R04/snapshot-races.md; 114/114 migration matrix. Residuals: old generations not retained (drift detection, not history); C#7 TRUNCATE contention + C#10 deadlock retry owner → R08; C#8 namespace discriminates LOGICAL restores only; C#9 generation-0 guarantee PG-only (SQLite). |
| A4-companion | P2 | Diagnostics bypass query service (dashboard make_engine expander, no click gate, separate config) | R04 | RESOLVED | Service-side GET /diagnostics (service's OWN engine, sanitized); UI click-gated "Load service diagnostic"; make_engine/build_sentinel imports removed from dashboard; GET /dataset-revision added. Residual: sentinel harness click note → R08. |
| A5 | P2 | Provider addition needs dual dispatch (ops/refresh.py:165–190; connectors/base.py:47 missing BIS) | R07 | DEFERRED | Out of MODE B scope. |
| A6 | P2 | Observation identity limited to macro panel (no instrument/venue dimension) | R09 | DEFERRED | Out of MODE B scope. Extension resistance, not current macro data corruption. |
| E1 | P1 (pre-intraday) | Release-date vs tradable-time (replay.py UTC-day truncation; pre-market cutoff reuse would look ahead) | R09 | DEFERRED | U16.7 synthetic session alignment exists; real publication sources + intraday availability boundary NOT verified. Day-end definitions preserved unchanged in R01–R05. |
| E2 | P2 | Annual-mean policy + metadata (pairing partial subset inherits first-row metadata, no release-time rebuild; annual_comparison complete-12) | R05 | RESOLVED | Shared `analysis/aggregation.py` kernel; policies explicitly named `partial_observed` / `complete_12`; AnnualMean facts: expected/observed months, constituents, missing months, vintage, evidence/quality, `latest_verified_availability` = MAX constituent release_time iff ALL observed known else None + reason (never retrieval-substituted; first month never represents the year); conflicting duplicate months rejected on the resolve_monthly path. Legacy partial projection byte-identical. evidence/R05/parity.md (measured; §2–§4). |
| E3 | P2 | Exports cannot be reliably correlated (fit CSV vs sample CSV share no sample identity; no indicator IDs in pairs CSV) | R05 | RESOLVED | Legacy CSV schemas + precision UNCHANGED (21-col pairs, 15-col regression); additive canonical-JSON manifest: normalized parameters, ordered row identities+values, both indicator IDs, units, sources, transformations, aggregation, lag, range, snapshot, exclusions, algorithm version; `sample_identity` = SHA-256 of canonical sample+parameters (shared ID); code SHA and CSV hashes separate; deterministic (no clock). Lab "Download research manifest (JSON)" button; case charts show Sample ID caption. evidence/R05/parity.md (measured; §2–§4). |
| E4 | P2 | Same-version conflict depends on order (pairing first-wins; indexing separate selector) | R04 | RESOLVED | Shared `analysis/vintage.resolve_latest`: eligibility source→availability→units BEFORE max vintage; SAME-SERIES partition by indicator_id; exact duplicates collapse; closed conflict vocabulary; shuffle-invariant; pairing/indexing thin delegations (signatures unchanged). 7 declared stricter protected-test amendments (first-wins → conflicting_values both orders; kitchen-sink fixtures distinct vintages). Residuals: assembly.py legacy selector (protected file); source priority needs researcher confirmation. |
| T1 | P1 | Test DB target inconsistency + repeated reinit (conftest fixed-name DROP on env-derived host) | R01 → R08 | PARTIALLY RESOLVED | R01 closed the destructive-target risk: fail-closed `tests/refactor_db_guard.py` (13-check live identity, run-scoped allowlist, ownership registry gates create AND drop, no FORCE/terminate, isolated_session savepoints); conftest+union rewired (env absent→skip, partial/invalid→RAISE); negative proofs: wrong targets → ZERO writes. C review: "sound-with-notes". Per crosswalk T1 STILL hands off to R08 (per-worker DBs, per-test transaction rollback, initialization-count reduction NOT done; per-test create/drop remains on the verified disposable cluster). Residual notes: digest cross-type collisions, release-before-DROP orphan window, same-credential marker spoofing. |
| T2 | P3 | Duplicated source-text assertions in tests (inspect.getsource substring checks) | R08 | DEFERRED | Out of MODE B scope. R05 added NO source-text assertions beyond existing pins; B's parity tests are numeric/behavioral. |
| T3 | P2 | Browser static waits + path overlap (104 waitForTimeout call sites) | R08 | DEFERRED | Out of MODE B scope. R05 reused scripts/smoke_browser.js UNCHANGED (protected; R08's rewrite job). |
| S1 | P1 | Paid-call boundary + timeout budget (no auth/quota/idempotency; server 600s cap > client 300s) | R03 | RESOLVED | Deny-by-default principal; durable `briefing_paid_ledger` (advisory xact locks, UNIQUE(principal,idempotency_key), concurrent-slot + daily minor-unit caps, reserve-commits-before-egress, FOR UPDATE finalize-once, unknown timeout → hold_for_reconcile never auto-resend, 900s TTL sweep, idempotent replay of stored result); client idempotency key + retries=0 on paid POST; LLM_TIMEOUT_MAX 600→250 (nominal 275s < 300s). 88-check disposable migration matrix. Residuals → R08: reconciliation worker + per-read slow-drip timeout; unknown bills need manual reconciliation; perimeter policy separately verified. |
| S2 | P1 | Upstream details leak into responses/logs (endpoint/exception/response-prefix in errors) | R03 | RESOLVED | External errors allowlisted {error_code, correlation_id} only; llm.py stable error class + corr=<uuid4hex>; logging_setup value-based redaction (secret families, Bearer/sk-, URL userinfo, registered call-time secrets) + truncation. KEY_MARKER canary tests: zero echoes in logs/API/UI/persistence. Residual: external log platforms out of verification scope. |

Secondary observations (crosswalk §"Secondary"): R05 verified the package
cycle / reverse display dependency for the research path (see §5 below);
R06/R07/R08/R10 items remain deferred. tests/test_u16_2_union_reconcile.py
independent DDL covered by R01. No Pydantic validator or business validation
was removed to reduce counts.

## 4. R05 actual changes (files; all other paths UNCHANGED)

Main-owned:
- `src/macropulse/features/result.py` — `computation: PairResearch | None`
  field (TYPE_CHECKING import; default None; compare=False, repr=False →
  equality semantics unchanged); `__post_init__` defensive deepcopy of the
  seven mutable containers (values/units/provenance/dates/warnings/
  exclusions/parameters). Container types preserved (list/dict) for
  protected-pin compatibility.
- `src/macropulse/features/registry.py` — `FeatureLoader` / `FeatureFallback`
  runtime_checkable Protocols `(rows, *args, **kwargs)`; Descriptor.loader/
  fallback typed; registration guards unchanged; `__all__` extended.
- `src/macropulse/features/research_cases.py` — phillips/rates builders call
  `compute_pair_research` ONCE via `request_from_preset` (rates passes
  `annual_policy=complete_12`; the duplicated complete-year filter removed);
  `computation` attached through `_assemble`; presets/frequency helpers now
  from `analysis.research` (computation back-edge resolved); labels/naming/
  overview/replay/revisions/vintage_archive/indexing formatting imports
  remain (presentation-only; engine moves DEFERRED). GDP/vintage builders
  unchanged (computation=None).
- `app/dashboard.py` (repo root) — case chart consumes `result.computation`
  (no sample/fit rebuild; identity-only request for the frequency-incompat
  info path); NEW Sample ID caption; GDP base / vintage period+cutoff read
  from builder-resolved headline (single parameter source); lab builds ONE
  `ResearchRequest` → `compute_pair_research`; CSV texts captured once;
  NEW manifest download (key `research-lab-manifest-export`, filename
  `macropulse-manifest-{x}-{y}.json`); `_code_sha()` lazy `git rev-parse`
  (None on OSError/SubprocessError); snapshot=DATASET_REVISION (R04).
- `docs/FeatureExtension.md` — dependency-direction diagram, envelope
  hardening, unified-engine section.
- `src/macropulse/analysis/__init__.py` — additive re-exports DONE (vintage +
  aggregation + research public surface; ruff clean; cold-import identity
  verified; no exact `__all__` pin or package-level name caller existed).
- State docs + evidence/R05 (contract.md, parity.md, this handoff).

Agent A (implementation; assigned files ONLY):
- `src/macropulse/analysis/research.py` (NEW) — moved pairing+regression
  cores verbatim (structures/signatures/vocabulary identical);
  `MISSING_TEXT="missing"` (equals views.assembly.MISSING; pinned by B);
  `ALGORITHM_VERSION="r05-research-v1"`; frozen `ResearchRequest` /
  `PairResearch` / `AggregationFact` / `IncompleteYear` / `AnnualPolicyFacts`;
  `request_from_preset`; `compute_pair_research` (validate → complete_12
  pre-filter exactly as the legacy rates builder → build_pair_sample →
  fit_sample ONCE → facts); `canonical_json` / `sample_identity` /
  `research_manifest` / `manifest_json`.
- `src/macropulse/analysis/aggregation.py` (NEW) — named policies
  `partial_observed` / `complete_12`; `EXPECTED_MONTHS=12`; frozen
  `AnnualMean` rich facts; `resolve_monthly` (exact legacy semantics incl.
  newer-NULL-supersedes + NEW conflicting-duplicate-month ValueError guard
  ONLY on this path); `annual_means` kernel (both policies);
  `aggregate_annual_rows` byte-identical legacy partial projection (legacy
  duplicate handling preserved verbatim).
- `src/macropulse/views/pairing.py` — compatibility re-exports (object
  identity preserved incl. `_resolve_latest`, `PAIR_PRESETS`,
  `preset_for_key`); display shaping stays (assembly imports).
- `src/macropulse/views/regression.py` — compatibility re-exports (incl.
  private `_betacf/_betai/_STATUS_NOTES/_PERFECT_FIT_NOTE/_BETA_*`);
  `_REGRESSION_CSV_HEADER` 15 cols + `regression_export_csv` byte-identical;
  NEW `research_export_manifest` wrapper (sha256 of passed CSV texts, else
  null; delegates to engine manifest).
- `src/macropulse/views/annual_comparison.py` — delegates to the shared
  kernel; pinned entry dicts byte-identical; display helpers stay.

Agent B (independent verification; assigned file ONLY):
- `tests/test_r05_research_parity.py` (NEW) — adversarial golden fixtures
  (gaps, zero/negative bases, 11/12 months, ties, constant X, tiny samples,
  shuffled input, precision-sensitive values); one-fit-per-case; legacy
  reader + manifest reconstruction; Phillips case ↔ lab reconciliation;
  policy-difference assertions; re-export identity pins. **185 tests**
  (legacy 105, unified 29, policy 18, manifest 19, boundary 3), all green
  (main independent rerun exit 0); coordinator pins 1–6 added (IDs in
  parity.md §1–§5). B self-repaired 12 of its own expectation/fixture errors
  (1 attempt each; test bugs, NOT product failures).

Agent C: read-only review (no writes). 5 findings dispositioned: C#1 MED
  vintage head-wiring delta → DECLARED intentional (contract §3.5) + pinned
  (parity.md §5); C#2 MED rates coverage dual projection → kernel-shared,
  parity pinned (parity.md §3); C#3 LOW manifest identity projection → recipe
  pin added; C#4 LOW request_from_preset None=default → semantics pin added;
  C#5 LOW duplicate-month guard untripped → ValueError fixture added. C also
  verified no-issue: dependency direction acyclic, re-export identity, purity
  pins, FeatureResult equality, GDP base guard, Sample ID caption (count-of-4
  safe), manifest key scoping, CSV-once, canonical_json determinism.

Dependency updates: NONE (pyproject.toml / requirements unchanged; no new
runtime dependency; stdlib hashlib/json/copy/functools/subprocess only).

## 5. Dependency direction / package cycle (R05 verification scope)

Audit static cycle: views/__init__ → views.labels → views.regression →
views (pairing). R05 moved the research ENGINE below views:
`analysis/research.py` imports only lower layers (metrics.transforms,
catalog, analysis.vintage) + stdlib; `analysis/aggregation.py` likewise.
views.pairing/regression re-export FROM analysis (direction inverted for
the engine); display shaping (assembly MISSING/_fmt_value) stays in views.
features.research_cases no longer imports views.pairing/regression for
computation (formatting imports remain). Cold-import verification: CONFIRMED — start_r05_services.py
R05_IMPORT_IDENTITY_OK + main cold-import identity check ALL PASS + B's
test_unified_purity_analysis_research/aggregation + test_boundary_* green. The residual views package cycle (labels ↔ regression
re-export path) is unchanged in structure; regression now imports
analysis.research (lower layer) + views.pairing (annotations only) —
the audit's "reduce package re-exports / verify cold import" note is
addressed for the research path; full package-cycle cleanup is R06/R10
scope. No runtime import failure observed (confirmed across the 3263-test full
suite + 7/7 browser smoke).

## 6. Schema / migrations / recovery

- R05: NO schema changes (prompt explicit). No new migration files.
  alembic head UNCHANGED at `c3d4e5f6a7b8` (R04).
- Migration chain: bcc78be651f0 → c9af6b543047 → f2a9c4e71b38 →
  b7e3f1a9c2d4 → a1b2c3d4e5f6 (R03, briefing_paid_ledger) → c3d4e5f6a7b8
  (R04, dataset_generation + triggers). R03/R04 migrations were developed
  and tested ONLY inside verified disposable DBs (88-check and 114-check
  matrices incl. exact downgrade reversal); NEVER applied to any
  pre-existing environment.
- Staging DB ("staging", 127.0.0.1:5435) head remains `b7e3f1a9c2d4`;
  NEVER migrated, NEVER written. Pre-existing :5432 dev / :5433/:5434
  restores / Neon: UNTOUCHED throughout R01–R05. No credential changes.
- Disposable cluster `mp-refactor-20261217-pg` (127.0.0.1:5439 ONLY):
  R01 13-check identity protocol before ANY destructive op; ownership
  registry gates create/drop; run-scoped name allowlist; protected-name
  frozenset; negative proofs (wrong host/port/name/role → ZERO writes).
- R05 browser smoke uses a disposable migrated CLONE of staging
  (`mp_refactor_20261217_r05smoke`; staging copied READ-ONLY in FK order,
  counts verified equal; operational tables skipped); clone DROPPED after
  smokes via the guard; leak scan re-verified anchor-only.
- Recovery: code rollback = git revert/checkout to PREV tag (separate from
  DB recovery). NO automatic DB restore performed or authorized. R01
  recovery rehearsals ran inside disposable DBs only.

## 7. API / CSV / snapshot compatibility

- API wire shapes: S03 schemas.py UNCHANGED in R05 (and R02–R04 except
  additive R04 headers/routes). R04 additions are backward-compatible:
  old clients without the pin header never receive 409; X-Dataset-Revision
  emitted on all four list routes; GET /dataset-revision + /diagnostics
  additive. R05 adds NO route and NO schema change.
- Legacy CSVs: pairs export 21-column header + regression export 15-column
  header, precision, ordering, None→empty, \r\n QUOTE_MINIMAL — all
  byte-identical (B's golden parity tests:
  `test_legacy_pair_csv_header_exact_21_columns` :845,
  `test_legacy_pair_export_csv_golden_bytes` :850,
  `test_legacy_regression_csv_header_exact_15_columns` :914,
  `test_legacy_regression_csv_golden_perfect_fit_and_window` :919). Harness-pinned
  filenames unchanged (js:3403/3701/4074/4396/7159). Manifest is ADDITIVE
  (new filename prefix `macropulse-manifest-`, no collision with the
  prefix-filtered export spies in tests/test_research_lab.py:363–376 /
  tests/test_regression_lab.py:253).
- Snapshot guarantees (R04, preserved): per-run DATASET_REVISION acquired
  after health (404-tolerant → None unpinned legacy run); threaded into all
  18 fetch sites; pin mismatch → whole-batch discard + "Start fresh run";
  RR snapshot per request (PG first statement); revision = primary batch
  cache-key dimension. R05 manifest records `snapshot` + `code_sha`
  (separate from CSV hashes); deterministic, no clock reads; unknown → null.
- Reproducibility: `sample_identity` = SHA-256 over canonical JSON of
  normalized parameters + ordered row identities/values (sorted keys,
  ensure_ascii=False, allow_nan=False, compact separators). Same
  request+revision → same ID; parameter change → different ID (B tests
  `test_manifest_sample_identity_deterministic_tamper_evident` :3325,
  `test_manifest_recomputed_identity_equals_sample_id` :3481,
  `test_manifest_tampered_row_changes_identity` :3490,
  `test_manifest_shuffled_input_same_identity` :3574). Manifest enables
  reconstructing the export correlation
  (both indicator IDs, units, sources, transformations, aggregation, lag,
  range, exclusions, algorithm version `r05-research-v1`). Upstream data
  retention still required (audit E3 residual).

## 8. AI safeguards / economics

- ZERO real paid requests in R01–R05 (R03 offline mocked providers only;
  service env strips LLM_*/MACROPULSE_PAID_*/NEON/FRED; briefing generation
  disabled in smokes — briefingGenerationTriggered=false / briefingRequests=0
  verified per unit). R03 deny-by-default principal + durable ledger intact;
  R05 touches no briefing path.
- No live provider imports; no production config changes; no secret
  exposure (per-unit secret scan REAL_SECRET_HARD_FAIL=0; redaction
  families from R03 active).
- Economics preserved: transform BEFORE exact-calendar pairing; lag sign/
  units/missingness/exclusions/precision unchanged; descriptive OLS
  caveats (no causation), undefined estimates labeled+suppressed (None,
  never fabricated), no interval when df<1; complete_12 vs partial_observed
  policies explicitly named and never silently interchangeable; synthetic
  fixtures labeled evidence_label="synthetic" and isolated; annual
  availability never inferred from the first month or retrieval time.
- U16.7 preservation: releases_timeline.py + 89 domain + 14 AppTest = 103
  regression tests never weakened; stable cutoff radio labels; four date
  kinds; no look-ahead; archive-only proxies; history==chart==CSV; TSTX
  16:00Z close semantics; market extension points; widget identities/
  navigation/defaults/mobile/a11y; app-wide standalone SUMMARY_PREAMBLE
  caption count stays exactly FOUR (R05 additions are Sample ID / export
  revision captions, not SUMMARY_PREAMBLE).

## 9. Gates / performance / coverage (MEASURED on the unchanged final candidate)

All values below are measured, not estimated. Full detail + test IDs in
evidence/R05/parity.md §6.

- Focused protected (main independent rerun): test_pairing + test_regression +
  test_u16_annual_comparison + test_u16_5_research_cases + test_u16_3_features +
  test_u16_3_market_adapter + test_r04_snapshot → **464 passed, exit 0, 28.54s**.
- Lab/timeline/profile (main independent rerun): test_research_lab +
  test_regression_lab + test_u16_7_releases_timeline + test_u16_7_timeline_ui +
  test_u16_6_country_profile + test_u16_6_profile_ui → **189 passed, exit 0,
  43.12s** (releases_timeline 103 = 89 domain + 14 AppTest preserved).
- B parity file (main independent rerun): tests/test_r05_research_parity.py →
  **185 passed, exit 0, 1.93s** (legacy 105, unified 29, policy 18, manifest 19,
  boundary 3). B self-repaired 12 of its OWN expectation/fixture errors
  (1 attempt each; test bugs, NOT product failures).
- **FULL pytest (MANDATORY, ONCE): 3263 passed, exit 0, 280.41s** (= 3078 R04 +
  185 B; ZERO regressions; NO product repair; 1 pre-existing
  StarletteDeprecationWarning). No second full suite on the committed state.
- Leak scan (post-suite): owned anchor-only [mp_refactor_20261217_suite],
  leaked_non_anchor=[]; verify_cluster **16/16 ALL_TRUE**.
- CLI smoke: exit 0, ok/database.
- ruff check + format: all 11 changed files clean.
- Browser smoke (disposable clone mp_refactor_20261217_r05smoke; head
  c3d4e5f6a7b8 unchanged; generation 49809; API :8002 pid 15957 / dash :8132
  pid 15958): **7/7 executed PASS, exit 0, 329.6s, sessions_reported 7==7**,
  report passed:true, briefingGenerationTriggered:false (ZERO paid), zero
  console/page/request errors, ZERO captures (NO_CAPTURE=1), desktop 1440×900 +
  mobile 390×844 no overflow. Scenarios: cold-1, warm-switch, u07-research-lab,
  u08-regression, u165-research-cases, u12-integration, u167-releases-timeline.
  Numerical pins: Phillips 34/34, lag1 33/33 cache-neutral, Okun 34/34, policy
  annual-mean 65/65, FI cross-section 10/10 @2024-01-01; u12 shared GDP
  2.16138195623856 matchesApi:true; u167 exact revision delta 19.020,
  history==chart==CSV, four date kinds, no look-ahead, archive-only proxy
  (identical to R02–R04 → U16.7 preserved).
- Browser flake record (honest): FIRST combined run aborted at u07 setPairWindow
  (smoke_browser.js:3319 Y-window-end timeout during reversed-window reset;
  catch :7469 stopped the loop → sessions_reported 2). NO server-side exception;
  isolated u07 rerun PASSED (70.73s); SECOND combined run PASSED 7/7. Transient
  virtualized-dropdown timing flake (harness T3 static-wait fragility → R08;
  no harness rewrite permitted in R05). ZERO product repairs (0/2 used).
  parity.md §7.
- Secret scan (staged diff, REAL_SECRET_HARD_FAIL=0), committed-state smoke
  (health + ONE changed journey, NO second full suite), and remote push/tag
  verification are recorded in the private receipt at/after the checkpoint
  (they cannot precede the commit they verify; no self-referential claim).
- Timing ledger: entry 12:46:09Z; agents spawned in ONE message 13:02:52Z —
  A 1049.4s (26912 tokens, 72 uses), B 3046.2s (35525 tokens, 154 uses),
  C 770.7s (25869 tokens, 101 uses); summed parallel agent time ≈ 4866.3s.
  Critical-path bottleneck = B (longest agent, 3046.2s); main implemented its
  5 files + integration concurrently, then ran the gates after B landed.
  Final wall-clock entry→close recorded in the receipt/summary.
- C review findings disposition: 5 findings, all dispositioned (§4); no
  unresolved mandatory gate.

## 10. Remaining debt / new risks / limitations

Carried deferrals (owner → unit):
- R08: T1 fixture architecture (per-worker DBs, transaction rollback,
  initialization counts); T2 AST-based source assertions; T3 browser
  event-waits + path overlap (smoke_browser.js rewrite); S1 reconciliation
  worker + slow-drip per-read timeout residual; R04 C#7 TRUNCATE contention
  + C#10 deadlock retry owner; sentinel harness click note.
- R06: A2 dashboard decomposition (top-level tab orchestration, state
  transitions, cross-page writes).
- R07: A5 provider target→FetchedSeries adapters.
- R09: A6 instrument/series identity design proof; E1 real publication
  sources + intraday availability (production intraday mode NOT authorized).
- R10: independent re-audit + scoring (70/65/63 are objectives only).

R05-specific residuals / new risks:
- DECLARED INTENTIONAL user-visible delta (C#1, contract §3.5 — NOT a
  regression): the vintage case chart now reads period/cutoff from the
  builder-resolved headline (app/dashboard.py:1155,1160; research_cases.py:740–
  749 revised→confirmed→marks pool) instead of widget params. With NO period
  widget the three-point chart now RENDERS (baseline skipped it); an
  absent/unparseable cutoff caption shows "—" (baseline showed the raw widget
  string). This is the A3 single-parameter-source fix (summary and chart
  consume the same resolved result). Pinned:
  test_unified_vintage_builder_period_resolution :2830,
  test_unified_vintage_builder_cutoff_none :2872,
  test_unified_vintage_dashboard_single_vintage_no_period_widget :2907
  (AppTest). GDP base eligibility guard unchanged (dashboard:1129–1131).
  parity.md §5.
- Compatibility layers (views.pairing/regression re-exports) still need
  maintenance (audit A3 residual, accepted).
- FeatureResult containers remain list/dict TYPES (defensive deepcopy
  isolates mutation, but type-level immutability not enforced — protected
  pins require `result.values == cards` list equality). PARTIALLY RESOLVED
  aspect of A3-companion.
- Engine moves for indexing/replay/revisions/vintage_archive DEFERRED
  (R05 scope = research pairing/regression/annual path only); their
  formatting imports in research_cases remain.
- assembly.py legacy selector residual (E4; protected file).
- Old dataset generations not retained (R04): drift detection, not history.
- C#8: revision namespace discriminates LOGICAL restores only (physical
  restore / Neon branch with same dbname+OID not distinguished).
- C#9: generation-0 / bump guarantees are PG-only (SQLite test paths).
- briefing_claims FK Integer-in-model vs BigInteger-in-initial-migration
  (pre-existing debt, untouched; schema change out of R05 scope).
- Source priority for multi-source latest groups needs researcher
  confirmation (E4 residual; staging has ZERO such groups, verified).
- Manifest requires upstream data retention for full reconstruction (E3
  residual, accepted by design).
- New duplicate-month guard is STRICTER on the resolve_monthly path only
  (conflicting same country/period/vintage values → ValueError); legacy
  aggregate_annual_rows duplicate handling preserved verbatim for byte
  parity. Impossible under uq_observation_identity for served data;
  defensive path for synthetic/adversarial inputs.

## 11. Next actions (post-R05)

1. MANDATORY ARCHITECTURE REVIEW STOP (master authorization): no R06–R10,
   no U-series resume, no deploy, no main merge without new authorization.
2. Independent review of this handoff + evidence/R01..R05 (Codex review);
   R10 performs final independent scoring separately.
3. If R06+ authorized later: respect DEPENDENCY_MAP strict serial order
   (R06→R07→R08→R09→R10); T1 permanent closure in R08 (depends R07).
4. Keep disposable cluster anchor-only; pre-existing environments and
   protected refs remain untouched; tags are immutable (never
   overwrite/delete/force-push).