# R05 Research Engine Parity — acceptance evidence (audit A3 / A3-companion / E2 / E3)

RUN refactor-20261217 · branch codex/macropulse-refactor-20261217 ·
BASE 809d8ba (U16.7) · PREV fb5c2b6 (R04). All outcomes below are MEASURED
on the unchanged final candidate (main 5 files + analysis/__init__.py +
Agent A 5 files + Agent B tests/test_r05_research_parity.py). No score is
self-assigned; final independent scoring is R10's separate job.

## 1. Acceptance criteria → verdict

| Criterion (R05 prompt) | Verdict | Proof |
|---|---|---|
| No duplicate fitting / no divergent projection | MET | ONE `compute_pair_research` per request+revision; builders attach `FeatureResult.computation`; case chart consumes it; lab routes through the same entry. `test_unified_one_fit_per_phillips_case` (tests/test_r05_research_parity.py:2161, monkeypatch counts fit calls == 1), `test_unified_one_fit_per_rates_case` (:2177), `test_unified_gdp_and_vintage_cases_do_not_fit` (:2190). Dashboard source contains NO `build_pair_sample(` / `fit_sample(` call (committed-wiring identity check). |
| Independent numeric parity (golden) | MET | B's 105 legacy golden tests + 29 unified parity tests, contract-only (B never read A's implementation). `test_unified_compute_pair_research_matches_legacy` (:2072, parametrized over presets), `test_unified_compute_pair_research_overrides_match_legacy` (:2096), `test_unified_phillips_case_lab_reconciliation` (:2218). |
| Explicit policy differences (E2) | MET | Named `partial_observed` / `complete_12`; `test_policy_11_of_12_rejected_by_complete_averaged_by_partial` (:3176), `test_unified_rates_lab_partial_vs_case_complete_differ` (:2315), `test_policy_constants_exact` (:2939). |
| Reproducible sample (E3) | MET | `sample_identity` = SHA-256 canonical JSON; `test_manifest_sample_identity_deterministic_tamper_evident` (:3325), `test_manifest_recomputed_identity_equals_sample_id` (:3481), `test_manifest_tampered_row_changes_identity` (:3490), `test_manifest_shuffled_input_same_identity` (:3574). |
| Legacy CSV schema + precision unchanged | MET | `test_legacy_pair_csv_header_exact_21_columns` (:845), `test_legacy_pair_export_csv_golden_bytes` (:850), `test_legacy_regression_csv_header_exact_15_columns` (:914), `test_legacy_regression_csv_golden_perfect_fit_and_window` (:919), full-precision repr (:893), QUOTE_MINIMAL (:907). |
| Cold import / dependency direction | MET | `test_unified_purity_analysis_research` (:2672), `test_unified_purity_analysis_aggregation` (:2676), `test_boundary_result_no_runtime_analysis_import` (:3615), `test_boundary_views_no_function_level_analysis_imports` (:3643); main cold-import identity check ALL PASS. |

## 2. A3 — one computation, consumed everywhere

Architecture: pairing + regression cores MOVED verbatim from views into
`analysis/research.py` (pure; imports only metrics.transforms / catalog /
analysis.vintage + stdlib). `views/pairing.py` and `views/regression.py`
are compatibility re-export layers with OBJECT IDENTITY preserved
(`test_unified_reexport_object_identity` :2454; main check:
`p.build_pair_sample is ar.build_pair_sample`, `p.PAIR_PRESETS is ar.PAIR_PRESETS`,
`p._resolve_latest is ar._resolve_latest`, `rg.fit_sample is ar.fit_sample`).
Display shaping (assembly MISSING/_fmt_value) stays in views
(`test_boundary_views_keep_display_shaping` :3594).

- `features/research_cases.py` phillips/rates builders call
  `compute_pair_research` ONCE via `request_from_preset`; the duplicated
  complete-year filter in the rates builder was REMOVED (the engine does the
  complete_12 pre-filter). `computation` attached through `_assemble`.
- `app/dashboard.py` `_render_research_case` chart consumes
  `result.computation` (no rebuild); the frequency-incompat info path uses an
  identity-only request. GDP base / vintage period+cutoff read from the
  builder-resolved headline (single parameter source).
- Lab builds ONE `ResearchRequest` → `compute_pair_research`; CSV texts
  captured once; fit never recomputed (`test_unified_one_fit_per_*`).
- `MISSING_TEXT="missing"` in analysis equals `views.assembly.MISSING`
  (`test_unified_missing_text_and_status_notes` :2496) — note strings byte-identical.

A3-companion (typed contract + back-edge): frozen `ResearchRequest` /
`PairResearch`; registry `FeatureLoader`/`FeatureFallback` runtime-checkable
Protocols (`test_unified_registry_protocols_satisfied` :2601,
`test_unified_registry_descriptor_identity_and_guards` :2618);
`FeatureResult.computation` (compare=False, repr=False) + defensive deepcopy
(`test_unified_feature_result_defensive_copy` :2525,
`test_unified_feature_result_computation_semantics` :2572). The computation
back-edge to views.pairing/regression is REMOVED. RESIDUAL (declared):
formatting imports (labels/naming/overview/replay/revisions/vintage_archive/
indexing) remain in research_cases by design; the rates coverage WARNING path
still calls `views.annual_comparison` (see §3 parity pin); container TYPES
remain list/dict for protected-pin compatibility (mutation isolated by copy).

## 3. E2 — shared named-policy annual kernel + availability

`analysis/aggregation.py`: `POLICY_PARTIAL_OBSERVED="partial_observed"`,
`POLICY_COMPLETE_12="complete_12"`, `EXPECTED_MONTHS=12`; frozen `AnnualMean`
(expected/observed months, constituents, missing months, vintage,
evidence/quality, `latest_verified_availability`). `views/annual_comparison.py`
`complete_year_means` is a thin delegation to `annual_means(policy=complete_12)`;
the engine pre-filter calls the SAME kernel.

- Kernel↔views parity (C#2 pin): `test_unified_kernel_views_complete_year_parity`
  (:2704), `test_unified_aggregate_annual_mean_delegates_kernel` (:2680).
- Engine↔views fact parity (C#2 pin): `test_unified_rates_case_complete_12_reconciliation`
  (:2238), `test_unified_rates_engine_facts_match_views_coverage` (:2278) —
  the engine `IncompleteYear` facts match `annual_incompatible_coverage` and the
  pre-filter row-set equals the legacy rates-builder filter. The two projections
  cannot fork.
- Availability rule: `latest_verified_availability` = MAX constituent
  release_time IFF ALL observed members known, else None + reason; never
  retrieval-substituted; first month never represents the year
  (`test_policy_availability_max_all_known_not_first_month` :3062,
  `test_policy_availability_unknown_release_never_retrieval` :3075).
- Legacy semantics preserved: newer-NULL-supersedes
  (`test_policy_newer_null_supersedes_observed` :3131,
  `test_legacy_complete_year_newer_null_supersedes_observed` :691),
  max-(period,vintage) winner (:702), partial projection byte-identical
  (`test_legacy_aggregate_partial_observed_exact_dict` :493,
  `test_policy_aggregate_annual_rows_keeps_legacy_duplicates` :3162).
- NEW guard (stricter, resolve_monthly path ONLY): conflicting duplicate month
  (same country/period/vintage, distinct values) → ValueError
  (`test_policy_conflicting_duplicate_month_rejected` :3103); exact duplicates
  collapse (:3120). `aggregate_annual_rows` keeps legacy duplicate handling
  verbatim for byte parity (:3162). Impossible under uq_observation_identity
  for served data; defensive for synthetic/adversarial inputs.

## 4. E3 — manifest correlates the exports (legacy CSVs unchanged)

`research_manifest` / `manifest_json` / `canonical_json` / `sample_identity`
in analysis.research; `views/regression.research_export_manifest` wrapper
(sha256 of the EXACT passed CSV texts, else null; separate from code_sha).
Lab "Download research manifest (JSON)" (key research-lab-manifest-export,
filename macropulse-manifest-{x}-{y}.json); case charts show a Sample ID caption.

- Canonical JSON: sorted keys, ensure_ascii=False, allow_nan=False, compact
  separators (`test_manifest_canonical_json_sorted_compact_utf8` :3281,
  rejects non-finite :3291); exact float round-trip (:3312, :3512).
- Identity = SHA-256(parameters + ordered row identities/values); deterministic,
  shuffle-invariant, tamper-evident (:3319, :3325, :3574, :3490).
- Manifest records both indicator IDs, units, sources, transformations,
  aggregation, lag, range, snapshot, exclusions, algorithm version
  `r05-research-v1`, expected/actual periods, constituents, availability
  (`test_manifest_key_set_and_unknowns_null` :3355, `test_manifest_fit_and_indicators`
  :3386, `test_manifest_parameters_and_annual_policy` :3401).
- Identity recipe (C#3 pin): manifest parameters minus annual_policy re-hashed
  == sample_identity (`test_manifest_identity_recipe_parameters_minus_policy`
  :3422); empty sample still records units/frequency
  (`test_manifest_empty_sample_records_units_frequency` :3439).
- Reconstruction: `test_manifest_reconstruct_pairs_csv` (:3455),
  `test_manifest_reconstruct_regression_csv` (:3466),
  `test_manifest_recomputed_identity_equals_sample_id` (:3481).
- CSV hashes separate from code_sha (`test_manifest_csv_sha_separate_from_code_sha`
  :3559); windows shape/order (:3536); deterministic JSON (:3501).
- request_from_preset semantics (C#4 pin): aggregation=None → preset default,
  explicit overrides, annual_policy default None = lab partial bridge
  (`test_unified_request_from_preset_defaults_and_overrides` :2342).

## 5. Declared intentional delta (C#1) — vintage head wiring

Contract §3.5 mandates the case chart consume the builder-resolved headline
(single parameter source). DELTA vs baseline: `app/dashboard.py:1155,1160`
reads `head["period"]`/`head["cutoff"]` (builder resolves a default period from
the revised→confirmed→marks pool, research_cases.py:740–749) instead of the
widget `params.get`. Consequence: with NO period widget the three-point chart
now RENDERS (baseline skipped it), and an absent/unparseable cutoff caption
shows "—" (baseline showed the raw widget string). This is the A3 fix
(summary and chart consume the same resolved result), NOT a regression.
Pinned: `test_unified_vintage_builder_period_resolution` (:2830),
`test_unified_vintage_builder_cutoff_none` (:2872),
`test_unified_vintage_dashboard_single_vintage_no_period_widget` (:2907,
AppTest). The existing u165 harness fixture is multi-vintage so it did not
exercise this; the new single-vintage pin covers it. GDP base eligibility
guard unchanged (dashboard:1129–1131).

## 6. Measured gate outcomes (unchanged final candidate)

- Focused protected (main independent): tests/test_pairing + test_regression +
  test_u16_annual_comparison + test_u16_5_research_cases + test_u16_3_features +
  test_u16_3_market_adapter + test_r04_snapshot → **464 passed, exit 0, 28.54s**.
- Lab/timeline/profile (main independent): test_research_lab + test_regression_lab +
  test_u16_7_releases_timeline + test_u16_7_timeline_ui + test_u16_6_country_profile +
  test_u16_6_profile_ui → **189 passed, exit 0, 43.12s** (releases_timeline 103
  = 89 domain + 14 AppTest preserved; lab AppTests compatible with the additive
  manifest button + Sample ID caption + head wiring).
- B parity file (main independent): tests/test_r05_research_parity.py →
  **185 passed, exit 0, 1.93s** (legacy 105, unified 29, policy 18, manifest 19,
  boundary 3). B's own 12 expectation/fixture errors self-repaired (1 attempt
  each; B's test bugs, NOT product failures).
- **FULL pytest (MANDATORY, ONCE): 3263 passed, exit 0, 280.41s, 1 pre-existing
  StarletteDeprecationWarning** (= 3078 R04 + 185 B; ZERO regressions; NO repair).
- Post-suite leak scan: owned anchor-only [mp_refactor_20261217_suite],
  leaked_non_anchor=[]; verify_cluster 16/16 ALL_TRUE.
- CLI smoke: exit 0, ok/database.
- ruff check + format: all 11 changed files clean.
- Browser smoke (disposable clone mp_refactor_20261217_r05smoke, head
  c3d4e5f6a7b8 unchanged, generation 49809; API :8002 pid 15957 / dash :8132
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

## 7. Browser flake record (honest; NOT a parity failure)

The FIRST combined 7-scenario run aborted at u07-research-lab: `setPairWindow`
(scripts/smoke_browser.js:3319) timed out waiting for
`getByLabel('Y window end (inclusive)')` during the reversed-window→reset step
(:3530); the catch (:7469) stopped the loop so u08/u12/u165/u167 never ran
(sessions_reported 2). Diagnosis: NO server-side exception (dashboard log
clean); the Y-window selectboxes render unconditionally (dashboard:3020–3025,
before the reversed branch :3060). An ISOLATED u07 rerun PASSED (exit 0, 70.73s,
all steps incl. reversed-window-honest-state+reset). The SECOND combined run
PASSED 7/7 (exit 0, 329.6s). Conclusion: a TRANSIENT virtualized-dropdown
timing flake under multi-session load — the harness's known static-wait
fragility (audit T3, deferred to R08; no harness rewrite permitted in R05).
NOT a reproducible product regression; ZERO product repairs were needed.
Fingerprint "u07-setPairWindow-Y-window-end-timeout-combined" resolved by rerun.

## 8. Residuals / risks (carried to handoff)

- Compatibility re-export layers still need maintenance (A3 residual, accepted).
- FeatureResult container TYPES remain list/dict (deepcopy isolates mutation;
  type-level immutability not enforced — protected pins require list equality).
- Engine moves for indexing/replay/revisions/vintage_archive DEFERRED; their
  formatting imports in research_cases remain. The rates coverage warning path
  still uses views.annual_comparison (kernel-shared, pinned §3).
- assembly.py legacy selector residual (E4, protected file).
- Manifest requires upstream data retention for full reconstruction (E3 residual).
- The new duplicate-month guard is stricter on resolve_monthly only; legacy
  aggregate_annual_rows byte parity preserved.
- T3 browser static-wait fragility (the §7 flake) remains until R08.