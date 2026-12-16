# U16.2 parity recheck (read-only)

drift_free: True

| check | now | U16.1 | match |
|---|---|---|---|
| local_only_identities | 7645 | 7645 | True |
| neon_only_identities | 294 | 294 | True |
| shared_value_conflicts | 0 | 0 | True |
| local_alembic | b7e3f1a9c2d4 | b7e3f1a9c2d4 | True |
| local_normalized_total | 15771 | 15771 | True |
| local_preserved_md5 | f1690d1101d2ca5321f290d0af022137 | f1690d1101d2ca5321f290d0af022137 | True |
| local_tables | {'alembic_version': 1, 'briefing_claims': 7058, 'briefing_runs': 20, 'countries': 10, 'data_quality_flags': 0, 'derived_metrics': 9, 'indicators': 15, 'metric_versions': 9, 'normalized_observations': 15771, 'raw_observations': 23446, 'refresh_runs': 4, 'release_calendar': 15, 'source_catalog': 15, 'vintage_import_batches': 42} | {'alembic_version': 1, 'briefing_claims': 7058, 'briefing_runs': 20, 'countries': 10, 'data_quality_flags': 0, 'derived_metrics': 9, 'indicators': 15, 'metric_versions': 9, 'normalized_observations': 15771, 'raw_observations': 23446, 'refresh_runs': 4, 'release_calendar': 15, 'source_catalog': 15, 'vintage_import_batches': 42} | True |
| local_usa_policy_2026_months | 8 | 8 | True |
| neon_alembic | c9af6b543047 | c9af6b543047 | True |
| neon_normalized_total | 8420 | 8420 | True |
| neon_preserved_md5 | e0598b21333af5062a36ecbf6aaf8af6 | e0598b21333af5062a36ecbf6aaf8af6 | True |
| neon_tables | {'alembic_version': 1, 'briefing_claims': 5532, 'briefing_runs': 16, 'countries': 10, 'data_quality_flags': 0, 'derived_metrics': 3534, 'indicators': 12, 'metric_versions': 3534, 'normalized_observations': 8420, 'raw_observations': 16517, 'refresh_runs': 6, 'release_calendar': 0, 'source_catalog': 12} | {'alembic_version': 1, 'briefing_claims': 5532, 'briefing_runs': 16, 'countries': 10, 'data_quality_flags': 0, 'derived_metrics': 3534, 'indicators': 12, 'metric_versions': 3534, 'normalized_observations': 8420, 'raw_observations': 16517, 'refresh_runs': 6, 'release_calendar': 0, 'source_catalog': 12} | True |
| neon_usa_policy_2026_months | 9 | 9 | True |

key diff: neon_only=294 local_only=7645 conflicts=0
