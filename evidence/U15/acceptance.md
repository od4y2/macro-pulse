# U15 Real-Data Acceptance

Result: 10/10 checks PASS.

Read-only verification against the actual imported local observations using
the frozen U06 indexing engine (index math is not re-implemented here).

| Check | Result | Detail |
| --- | --- | --- |
| gdp_usa_chn_common_years_ge_10 | PASS | 66 eligible common base years (1960-01-01..2025-01-01) |
| gdp_both_equal_100_at_base | PASS | base=1960-01-01 USA=100.0 CHN=100.0 (raw USA=3715459348000.0 CHN=1116839236334.34) |
| gdp_index_matches_hand_computation | PASS | USA@1961-01-01: indexed=102.300000 hand=102.300000; CHN@1961-01-01: indexed=72.730000 hand=72.730000 |
| gdp_all_common_bases_equal_100 | PASS | 66 bases verified |
| gdp_same_base_csv_written | PASS | evidence/U15/acceptance-index-sample.csv (132 data rows, base=1960-01-01) |
| gdp_all_10_economies_mapped | PASS | 10/10 economies: ['BRA', 'CHN', 'DEU', 'GBR', 'IND', 'JPN', 'KOR', 'MEX', 'USA', 'ZAF'] |
| rate_ge_2_non_us_economies | PASS | 9 non-US economies with rates: ['BRA', 'CHN', 'DEU', 'GBR', 'IND', 'JPN', 'KOR', 'MEX', 'ZAF'] |
| rate_bis_source_confirmed | PASS | source_catalog bis/WS_CBPOL verified=confirmed |
| rate_monthly_percent_per_annum | PASS | [('monthly', 'percent_per_annum')] |
| preserved_set_unchanged | PASS | rows=8764 md5=f1690d1101d2ca5321f290d0af022137 (expected 8764/f1690d1101d2ca5321f290d0af022137) |

Coverage table: evidence/U15/gdp-coverage.md (World Bank constant-LCU levels).
Rate definitions: evidence/U15/rates-definitions.md (BIS WS_CBPOL, per-economy
instrument / convention / central bank / breaks / jurisdiction; never spliced).
Same-base indexed sample: evidence/U15/acceptance-index-sample.csv.

No credentials, DB URLs or raw payloads are recorded in this file.
