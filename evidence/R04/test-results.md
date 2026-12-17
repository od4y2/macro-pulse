# R04 test results (measured; private raw logs under ~/.macropulse/refactor/refactor-20261217/)

Runner: run_pytest.py (guarded disposable PG via tests/conftest.py R01 fixture;
NEON/DATABASE/FRED env popped; import-identity preflight; wrapper prints pytest
"exit:" — always read it). venv ~/venvs/mp-dev (3.13.14).

## Runs (final candidate)

| Run | Scope | Result | Log |
|---|---|---|---|
| focused server (dev) | main server mechanism tests | 98 passed 9.70s exit 0 | r04_focused_server.log |
| verify A+B | 9 files: client/fetch/vintage/pairing/indexing/r04_snapshot + amendments | 610 passed 41.15s exit 0 | r04_verify_ab.log |
| E4 amendments | test_pairing + test_indexing + test_u15_gdp_levels | 286 passed 0.38s exit 0 | r04_e4_green2.log |
| protected dashboard | test_overview + test_reliability + test_integration_journey | 91 passed 27.03s exit 0 | r04_dashboard_protected.log |
| **FULL suite** | entire tests/ (mandatory R04) | **3078 passed, 1 warning, 285.77s, exit 0** (attempt 1) | r04_full1.log |
| migration matrix | r04_migration_test.py (private, real PG) | 114/114 ALL_TRUE | r04_migration.log |
| server probe | r04_server_probe.py (private, real PG, 2 DBs) | 57/57 ALL_TRUE | (probe output) |

Delta vs R03 full (2928) = +150 = tests/test_r04_snapshot.py exactly.
Without the guarded env, B's file runs 67 passed + 83 skipped (real-PG subset
skips loudly; never silently). No test removed or weakened.

## Agent B suite inventory — tests/test_r04_snapshot.py (150 collected)

Client / MockTransport (zero egress), 24:
test_r04_pin_header_on_every_page_including_first (×4 routes),
test_r04_no_revision_sends_no_pin_header (×4),
test_r04_same_count_swap_between_pages_pinned_409,
test_r04_same_count_swap_between_series_pinned_409,
test_r04_swap_pin_ignored_r02_drift_still_rejects,
test_r04_swap_without_pin_r02_drift_rejects,
test_r04_409_on_page_one_never_retried, test_r04_409_mid_read_never_retried,
test_r04_conflict_is_query_service_error_subclass_and_catchable,
test_r04_conflict_message_stable_and_bounded,
test_r04_r02_rules_still_enforced_with_revision_set (×kinds),
test_r04_dataset_revision_method, test_r04_diagnostics_method,
test_r04_two_clients_fail_loudly_then_converge,
test_r04_refresh_mid_export_no_mixed_old_new_rows.

Shared selector (E4), 34:
test_r04_exact_duplicates_collapse, test_r04_conflicting_equal_vintage_values_raise,
test_r04_ambiguous_source_raises, test_r04_multi_source_value_conflict_closed_vocabulary,
test_r04_mixed_units_raise_before_max_vintage, test_r04_malformed_rows_named (×fields/modes),
test_r04_unparseable_vintage_deterministic (×vintages), test_r04_conflict_error_is_value_error,
test_r04_availability_filter_precedes_max_vintage,
test_r04_as_of_end_of_day_utc_boundary (×boundaries),
test_r04_unknown_release_never_retrieval_substituted (×releases),
test_r04_no_as_of_unknown_release_still_eligible,
test_r04_explicit_source_filter_precedes_max_vintage,
test_r04_unnamed_source_rows (×variants), test_r04_served_record_travels_untouched,
test_r04_groups_resolve_independently, test_r04_empty_input,
test_r04_shuffle_invariant_malformed,
test_r04_pairing_indexing_delegate_to_shared_selector (×modules) — each ×2 selectors.

Cache (scoped invalidation), 9:
test_r04_cache_ttl_and_data_version_pins, test_r04_revision_is_cache_key_dimension,
test_r04_revision_none_is_stable_key_dimension, test_r04_as_of_is_key_only_dimension,
test_r04_source_is_key_only_dimension, test_r04_no_cross_key_clear_observations,
test_r04_no_cross_key_clear_countries, test_r04_failures_never_cached_with_revision,
test_r04_vintage_mode_validation_preserved_with_revision.

Real-PG mechanism (guarded disposable; SHIPPED DDL constants imported from the
migration module), 64:
test_r04_shipped_table_set_and_trigger_coverage (pg_trigger: 10 tables × 4 events),
test_r04_seed_row_single_generation_zero,
test_r04_trigger_bumps_generation_in_writer_txn (10 tables × 4 ops = 40),
test_r04_statement_level_multi_row_insert_bumps_once,
test_r04_rolled_back_write_does_not_bump (×3),
test_r04_concurrent_writers_monotonic_no_lost_increments,
test_r04_operational_tables_do_not_bump (4 tables × 4 ops = 16),
test_r04_restored_namespace_differs_at_equal_generation (second disposable DB, OID).

Real-PG API + client end-to-end, 19:
test_r04_old_client_no_pin_200_identical_shapes (×4 paths),
test_r04_stale_pin_409_conflict_shape (×4),
test_r04_dataset_revision_endpoint_shape,
test_r04_diagnostics_endpoint_matches_service_sentinel,
test_r04_health_unchanged,
test_r04_409_before_any_count_or_rows_query (×4; instrumented — count/rows NEVER queried on mismatch),
test_r04_rr_snapshot_count_rows_cannot_tear,
test_r04_real_pg_mid_read_swap_pinned_409,
test_r04_real_pg_two_clients_fail_loudly_then_converge,
test_r04_real_pg_no_pin_drift_still_rejects.

## Seven declared protected-test amendments (contract §7C; stricter, not weaker)

1. test_pairing.py::test_duplicate_equal_vintage_first_seen_wins →
   test_duplicate_equal_vintage_conflict_rejected (both orders raise conflicting_values).
2. test_indexing.py::test_bases_duplicate_equal_vintage_first_wins →
   test_bases_duplicate_equal_vintage_conflict_rejected (both orders raise).
3. test_u15_gdp_levels.py::test_coverage_duplicate_equal_vintage_first_wins →
   test_coverage_duplicate_equal_vintage_conflict_rejected (both orders raise).
4. test_indexing.py::test_indexing_builders_do_not_mutate_inputs — export fixture
   vintage → 2026-01-26 (assertions unchanged).
5. test_u15_gdp_levels.py::test_csv_identity_with_engine_export — export → 2026-12-17.
6. test_u15_gdp_levels.py::test_gdp_levels_outputs_reproducible — export → 2026-12-17.
7. test_u15_gdp_levels.py::test_gdp_levels_builders_do_not_mutate_inputs — export →
   2026-12-17 AND real_pin → 2026-12-18 (three-way overlap resolves by max vintage).

Plus main's pin extension: test_db_models.py expected table set 14→15
(dataset_generation), `==` assertion UNCHANGED (R03 precedent).

## Migration matrix (r04_migration_test.py, 114 checks ALL_TRUE)

PREV_HEAD a1b2c3d4e5f6 → R04_HEAD c3d4e5f6a7b8 on two fresh disposable DBs:
upgrade from PREV; non-generation schema additive-only (digest); generation
publication (types/nullables/PK/default); trigger coverage via pg_trigger
(10 tables, tgtype&60==60, statement-level, AFTER); all-tables column names;
idempotent re-upgrade (schema_sha256); single head/chain; downgrade -1 exact
reversal (digest==pre + triggers/function removed); re-upgrade after downgrade
(schema_sha256 + row_counts; rows_sha256 excluded only for the non-deterministic
seed updated_at); functional bumps AFTER the pristine cycle (insert/update/
delete/truncate bump; briefing_runs no-bump); namespace OID distinct;
concurrent dual upgrade converges.