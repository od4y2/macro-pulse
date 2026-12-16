# U16.1 parity audit — LOCAL docker PG vs configured Neon (READ-ONLY)

Both sessions opened with `default_transaction_read_only=on` and asserted
`transaction_read_only = on` before any query. No writes/imports/migrations.
No credential, host, user or connection string is reproduced.

## Schema / migrations

- alembic: LOCAL `b7e3f1a9c2d4` · NEON `c9af6b543047`
- table count: LOCAL 14 · NEON 13
- tables only LOCAL: ['vintage_import_batches']
- tables only NEON: []
- source_system enum: LOCAL ['bis', 'fred', 'ilostat', 'world_bank'] · NEON ['fred', 'ilostat', 'world_bank']

## Row counts per table

| table | LOCAL | NEON |
| --- | --- | --- |
| alembic_version | 1 | 1 |
| briefing_claims | 7058 | 5532 |
| briefing_runs | 20 | 16 |
| countries | 10 | 10 |
| data_quality_flags | 0 | 0 |
| derived_metrics | 9 | 3534 |
| indicators | 15 | 12 |
| metric_versions | 9 | 3534 |
| normalized_observations | 15771 | 8420 |
| raw_observations | 23446 | 16517 |
| refresh_runs | 4 | 6 |
| release_calendar | 15 | 0 |
| source_catalog | 15 | 12 |
| vintage_import_batches | 42 | ABSENT |

## Indicator coverage (normalized_observations)

| indicator | L rows | N rows | L countries | N countries | L period range | N period range | L vintages | N vintages | L nulls | N nulls |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| account_ownership_pct | 660 | 660 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 1 | 610 | 610 |
| cpi_inflation | 660 | 941 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 2 | 49 | 49 |
| digital_payments_made_pct | 660 | 660 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 1 | 625 | 625 |
| gdp_real_growth | 660 | 660 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 2 | 2 | 10 | 10 |
| gdp_real_level | 660 | - | 10 | - | 1960-01-01..2025-01-01 | -..- | 1 | - | 0 | - |
| gdp_real_level_usa | 638 | - | 1 | - | 1947-01-01..2026-07-01 | -..- | 43 | - | 0 | - |
| health_expenditure_pct_gdp | 660 | 660 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 1 | 417 | 417 |
| internet_users_pct | 660 | 660 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 1 | 311 | 311 |
| mobile_subscriptions_per100 | 660 | 660 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 1 | 136 | 136 |
| neet_rate | 660 | 672 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 2 | 449 | 449 |
| policy_rate | 866 | 867 | 1 | 1 | 1954-07-01..2026-08-01 | 1954-07-01..2026-09-01 | 1 | 2 | 0 | 0 |
| policy_rate_international | 6347 | - | 10 | - | 1946-01-01..2026-11-01 | -..- | 1 | - | 0 | - |
| tertiary_enrollment | 660 | 660 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 1 | 393 | 393 |
| unemployment_rate | 660 | 660 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 1 | 310 | 310 |
| youth_unemployment_rate | 660 | 660 | 10 | 10 | 1960-01-01..2025-01-01 | 1960-01-01..2025-01-01 | 1 | 1 | 310 | 310 |

## Anchors / totals

- preserved set: LOCAL 8764 / f1690d1101d2ca5321f290d0af022137 · NEON 8420 / e0598b21333af5062a36ecbf6aaf8af6
- normalized total: LOCAL 15771 · NEON 8420

## Key-set difference (indicator, country, period, vintage)

- NEON-only keys: 294 · LOCAL-only keys: 7645 · same key different value: 0
- NEON-only by indicator: {'cpi_inflation': 281, 'neet_rate': 12, 'policy_rate': 1}
- LOCAL-only by indicator: {'gdp_real_level': 660, 'gdp_real_level_usa': 638, 'policy_rate_international': 6347}

## USA policy rate 2026 (max-vintage resolved)

- LOCAL months: 8 ['2026-01-01', '2026-02-01', '2026-03-01', '2026-04-01', '2026-05-01', '2026-06-01', '2026-07-01', '2026-08-01']
- NEON months: 9 ['2026-01-01', '2026-02-01', '2026-03-01', '2026-04-01', '2026-05-01', '2026-06-01', '2026-07-01', '2026-08-01', '2026-09-01']
- LOCAL latest: [('2026-08-01', '2026-09-01'), ('2026-07-01', '2026-09-01'), ('2026-06-01', '2026-09-01')]
- NEON latest: [('2026-09-01', '2026-10-01'), ('2026-08-01', '2026-09-01'), ('2026-07-01', '2026-09-01')]

## GDPC1 revision chains / replay readiness

- LOCAL gdp_real_level_usa revision periods (>1 vintage): 15; distinct vintages 43
- NEON gdp_real_level_usa revision periods (>1 vintage): 0; distinct vintages 0
- LOCAL confirmed release mappings: 15/15
- NEON confirmed release mappings: 0/0
- LOCAL vintage batches: [('u14-gdpc1-20261216a', 'succeeded', 638), ('u14-gdpc1-20261216a-rerun', 'succeeded', 0), ('u15-gdp_real_level-USA-20261216a', 'succeeded', 66), ('u15-gdp_real_level-CHN-20261216a', 'succeeded', 66), ('u15-gdp_real_level-JPN-20261216a', 'succeeded', 66), ('u15-gdp_real_level-DEU-20261216a', 'succeeded', 66), ('u15-gdp_real_level-GBR-20261216a', 'succeeded', 66), ('u15-gdp_real_level-IND-20261216a', 'succeeded', 66), ('u15-gdp_real_level-BRA-20261216a', 'succeeded', 66), ('u15-gdp_real_level-KOR-20261216a', 'succeeded', 66), ('u15-gdp_real_level-ZAF-20261216a', 'succeeded', 66), ('u15-gdp_real_level-MEX-20261216a', 'succeeded', 66), ('u15-policy_rate_international-USA-20261216a', 'succeeded', 869), ('u15-policy_rate_international-CHN-20261216a', 'succeeded', 371), ('u15-policy_rate_international-JPN-20261216a', 'succeeded', 855), ('u15-policy_rate_international-DEU-20261216a', 'succeeded', 606), ('u15-policy_rate_international-GBR-20261216a', 'succeeded', 971), ('u15-policy_rate_international-IND-20261216a', 'succeeded', 969), ('u15-policy_rate_international-BRA-20261216a', 'succeeded', 486), ('u15-policy_rate_international-KOR-20261216a', 'succeeded', 331), ('u15-policy_rate_international-ZAF-20261216a', 'succeeded', 552), ('u15-policy_rate_international-MEX-20261216a', 'succeeded', 337), ('u15-gdp_real_level-USA-20261216b', 'succeeded', 0), ('u15-gdp_real_level-CHN-20261216b', 'succeeded', 0), ('u15-gdp_real_level-JPN-20261216b', 'succeeded', 0), ('u15-gdp_real_level-DEU-20261216b', 'succeeded', 0), ('u15-gdp_real_level-GBR-20261216b', 'succeeded', 0), ('u15-gdp_real_level-IND-20261216b', 'succeeded', 0), ('u15-gdp_real_level-BRA-20261216b', 'succeeded', 0), ('u15-gdp_real_level-KOR-20261216b', 'succeeded', 0), ('u15-gdp_real_level-ZAF-20261216b', 'succeeded', 0), ('u15-gdp_real_level-MEX-20261216b', 'succeeded', 0), ('u15-policy_rate_international-USA-20261216b', 'succeeded', 0), ('u15-policy_rate_international-CHN-20261216b', 'succeeded', 0), ('u15-policy_rate_international-JPN-20261216b', 'succeeded', 0), ('u15-policy_rate_international-DEU-20261216b', 'succeeded', 0), ('u15-policy_rate_international-GBR-20261216b', 'succeeded', 0), ('u15-policy_rate_international-IND-20261216b', 'succeeded', 0), ('u15-policy_rate_international-BRA-20261216b', 'succeeded', 0), ('u15-policy_rate_international-KOR-20261216b', 'succeeded', 0), ('u15-policy_rate_international-ZAF-20261216b', 'succeeded', 0), ('u15-policy_rate_international-MEX-20261216b', 'succeeded', 0)]
- NEON vintage batches: []

## WB NY.GDP.MKTP.KN / indexed eligibility / BIS

- KN indicator: LOCAL gdp_real_level · NEON None
- KN USA+CHN common positive years: LOCAL 66 · NEON None
- KN countries LOCAL: [('BRA', 66), ('CHN', 66), ('DEU', 66), ('GBR', 66), ('IND', 66), ('JPN', 66), ('KOR', 66), ('MEX', 66), ('USA', 66), ('ZAF', 66)]
- KN countries NEON: []
- BIS countries LOCAL: [('BRA', 486), ('CHN', 371), ('DEU', 606), ('GBR', 971), ('IND', 969), ('JPN', 855), ('KOR', 331), ('MEX', 337), ('USA', 869), ('ZAF', 552)]
- BIS countries NEON: []

## Refresh runs (scheduled sync activity)

- LOCAL: [{'status': 'failed', 'n': 2, 'last_start': datetime.datetime(2026, 9, 10, 7, 4, 7, 584209, tzinfo=datetime.timezone.utc), 'last_finish': datetime.datetime(2026, 9, 10, 7, 4, 25, 782764, tzinfo=datetime.timezone.utc)}, {'status': 'partial', 'n': 1, 'last_start': datetime.datetime(2026, 9, 10, 6, 55, 33, 863692, tzinfo=datetime.timezone.utc), 'last_finish': datetime.datetime(2026, 9, 10, 7, 2, 7, 292060, tzinfo=datetime.timezone.utc)}, {'status': 'succeeded', 'n': 1, 'last_start': datetime.datetime(2026, 9, 10, 7, 5, 1, 75644, tzinfo=datetime.timezone.utc), 'last_finish': datetime.datetime(2026, 9, 10, 7, 5, 8, 394854, tzinfo=datetime.timezone.utc)}]
- NEON: [{'status': 'failed', 'n': 2, 'last_start': datetime.datetime(2026, 9, 10, 7, 4, 7, 584209, tzinfo=zoneinfo.ZoneInfo(key='GMT')), 'last_finish': datetime.datetime(2026, 9, 10, 7, 4, 25, 782764, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}, {'status': 'partial', 'n': 2, 'last_start': datetime.datetime(2026, 10, 11, 15, 42, 38, 540717, tzinfo=zoneinfo.ZoneInfo(key='GMT')), 'last_finish': datetime.datetime(2026, 10, 11, 16, 58, 21, 51309, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}, {'status': 'succeeded', 'n': 2, 'last_start': datetime.datetime(2026, 10, 11, 17, 0, 38, 116815, tzinfo=zoneinfo.ZoneInfo(key='GMT')), 'last_finish': datetime.datetime(2026, 10, 11, 17, 1, 12, 2129, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}]

## Release calendar

- LOCAL: [{'indicator_id': 'gdp_real_level_usa', 'n': 15, 'confirmed': 15, 'pmin': datetime.date(2023, 1, 1), 'pmax': datetime.date(2026, 7, 1)}]
- NEON: []

## Revision deltas within each store (consecutive vintages, same identity period)

- LOCAL: [{'indicator_id': 'gdp_real_level_usa', 'revised_points': 319, 'value_changed': 56, 'republished_same': 263}]
- NEON: [{'indicator_id': 'cpi_inflation', 'revised_points': 281, 'value_changed': 281, 'republished_same': 0}, {'indicator_id': 'neet_rate', 'revised_points': 7, 'value_changed': 7, 'republished_same': 0}]

## Cloud-only / local-only operational activity

- derived_metrics keys LOCAL: [{'metric_key': 'gdp_real_growth.robust_z', 'n': 9}]
- derived_metrics keys NEON: [{'metric_key': 'policy_rate.robust_z5', 'n': 755}, {'metric_key': 'gdp_real_growth.robust_z5', 'n': 630}, {'metric_key': 'cpi_inflation.robust_z5', 'n': 591}, {'metric_key': 'mobile_subscriptions_per100.robust_z5', 'n': 360}, {'metric_key': 'youth_unemployment_rate.robust_z5', 'n': 330}, {'metric_key': 'internet_users_pct.robust_z5', 'n': 329}, {'metric_key': 'unemployment_rate.robust_z5', 'n': 329}, {'metric_key': 'tertiary_enrollment.robust_z5', 'n': 125}, {'metric_key': 'neet_rate.robust_z5', 'n': 76}, {'metric_key': 'gdp_real_growth.robust_z', 'n': 9}]
- briefing_runs LOCAL: [{'status': 'fallback', 'model': 'deterministic-template', 'n': 9, 'last_run': datetime.datetime(2026, 10, 29, 7, 3, 4, 859882, tzinfo=datetime.timezone.utc)}, {'status': 'completed', 'model': 'qwen3.8-max', 'n': 9, 'last_run': datetime.datetime(2026, 11, 1, 15, 27, 22, 123270, tzinfo=datetime.timezone.utc)}, {'status': 'completed', 'model': 'deterministic-template', 'n': 2, 'last_run': datetime.datetime(2026, 9, 3, 6, 39, 40, 483290, tzinfo=datetime.timezone.utc)}]
- briefing_runs NEON: [{'status': 'fallback', 'model': 'deterministic-template', 'n': 9, 'last_run': datetime.datetime(2026, 11, 29, 4, 15, 3, 338335, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}, {'status': 'completed', 'model': 'qwen3.8-max', 'n': 5, 'last_run': datetime.datetime(2026, 11, 1, 10, 9, 40, 619131, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}, {'status': 'completed', 'model': 'deterministic-template', 'n': 2, 'last_run': datetime.datetime(2026, 9, 3, 6, 39, 40, 483290, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}]
- recent refresh_runs LOCAL: [{'id': 4, 'trigger': 'recovery', 'status': 'succeeded', 'series_total': 1, 'series_failed': 0, 'started_at': datetime.datetime(2026, 9, 10, 7, 5, 1, 75644, tzinfo=datetime.timezone.utc), 'finished_at': datetime.datetime(2026, 9, 10, 7, 5, 8, 394854, tzinfo=datetime.timezone.utc)}, {'id': 3, 'trigger': 'recovery', 'status': 'failed', 'series_total': 1, 'series_failed': 1, 'started_at': datetime.datetime(2026, 9, 10, 7, 4, 7, 584209, tzinfo=datetime.timezone.utc), 'finished_at': datetime.datetime(2026, 9, 10, 7, 4, 25, 782764, tzinfo=datetime.timezone.utc)}, {'id': 2, 'trigger': 'recovery', 'status': 'failed', 'series_total': 1, 'series_failed': 1, 'started_at': datetime.datetime(2026, 9, 10, 7, 2, 37, 985507, tzinfo=datetime.timezone.utc), 'finished_at': datetime.datetime(2026, 9, 10, 7, 2, 56, 176990, tzinfo=datetime.timezone.utc)}, {'id': 1, 'trigger': 'manual', 'status': 'partial', 'series_total': 111, 'series_failed': 1, 'started_at': datetime.datetime(2026, 9, 10, 6, 55, 33, 863692, tzinfo=datetime.timezone.utc), 'finished_at': datetime.datetime(2026, 9, 10, 7, 2, 7, 292060, tzinfo=datetime.timezone.utc)}]
- recent refresh_runs NEON: [{'id': 6, 'trigger': 'recovery', 'status': 'succeeded', 'series_total': 8, 'series_failed': 0, 'started_at': datetime.datetime(2026, 10, 11, 17, 0, 38, 116815, tzinfo=zoneinfo.ZoneInfo(key='GMT')), 'finished_at': datetime.datetime(2026, 10, 11, 17, 1, 12, 2129, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}, {'id': 5, 'trigger': 'manual', 'status': 'partial', 'series_total': 111, 'series_failed': 4, 'started_at': datetime.datetime(2026, 10, 11, 15, 42, 38, 540717, tzinfo=zoneinfo.ZoneInfo(key='GMT')), 'finished_at': datetime.datetime(2026, 10, 11, 16, 58, 21, 51309, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}, {'id': 4, 'trigger': 'recovery', 'status': 'succeeded', 'series_total': 1, 'series_failed': 0, 'started_at': datetime.datetime(2026, 9, 10, 7, 5, 1, 75644, tzinfo=zoneinfo.ZoneInfo(key='GMT')), 'finished_at': datetime.datetime(2026, 9, 10, 7, 5, 8, 394854, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}, {'id': 3, 'trigger': 'recovery', 'status': 'failed', 'series_total': 1, 'series_failed': 1, 'started_at': datetime.datetime(2026, 9, 10, 7, 4, 7, 584209, tzinfo=zoneinfo.ZoneInfo(key='GMT')), 'finished_at': datetime.datetime(2026, 9, 10, 7, 4, 25, 782764, tzinfo=zoneinfo.ZoneInfo(key='GMT'))}]
