# U01 Data Map — local dev DB (real data only)

Source: local docker Postgres `macropulse` (container `macro-pulse-db-1`),
queried read-only via `docker exec … psql -U macropulse -d macropulse` on
2026-12-15. This is the store the dashboard serves during U01 smoke runs.
Neon production was NOT queried or touched. Alembic head: `c9af6b543047`.

## Indicators (12, all from the locked S02 catalog)

| indicator_id | module | unit | frequency | seasonal_adjustment |
|---|---|---|---|---|
| account_ownership_pct | digital-inclusion | percent_of_adults | annual | not_seasonally_adjusted |
| cpi_inflation | traditional-indicators | percent_per_year | annual | not_seasonally_adjusted |
| digital_payments_made_pct | payment-resilience-healthcare | percent_of_adults | annual | not_seasonally_adjusted |
| gdp_real_growth | traditional-indicators | percent_per_year | annual | varies |
| health_expenditure_pct_gdp | payment-resilience-healthcare | percent_of_gdp | annual | not_seasonally_adjusted |
| internet_users_pct | digital-inclusion | percent | annual | not_seasonally_adjusted |
| mobile_subscriptions_per100 | digital-inclusion | per_100_people | annual | not_seasonally_adjusted |
| neet_rate | labor-slack-youth | percent | annual | not_seasonally_adjusted |
| policy_rate | traditional-indicators | percent_per_annum | monthly | not_seasonally_adjusted |
| tertiary_enrollment | labor-slack-youth | percent_gross | annual | not_seasonally_adjusted |
| unemployment_rate | traditional-indicators | percent | annual | varies |
| youth_unemployment_rate | labor-slack-youth | percent | annual | varies |

## Countries (10, the locked S01 panel)

BRA Brazil · CHN China · DEU Germany · GBR United Kingdom · IND India ·
JPN Japan · KOR South Korea · MEX Mexico · USA United States · ZAF South Africa

## Coverage in normalized_observations (8,126 rows; all evidence_label = real)

| indicator_id | countries | first_period | last_period | vintages | rows | missing (value NULL) |
|---|---|---|---|---|---|---|
| account_ownership_pct | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 610 |
| cpi_inflation | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 49 |
| digital_payments_made_pct | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 625 |
| gdp_real_growth | 10 | 1960-01-01 | 2025-01-01 | 2 | 660 | 10 |
| health_expenditure_pct_gdp | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 417 |
| internet_users_pct | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 311 |
| mobile_subscriptions_per100 | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 136 |
| neet_rate | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 449 |
| policy_rate | 1 (USA, monthly FEDFUNDS) | 1954-07-01 | 2026-08-01 | 1 | 866 | 0 |
| tertiary_enrollment | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 393 |
| unemployment_rate | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 310 |
| youth_unemployment_rate | 10 | 1960-01-01 | 2025-01-01 | 1 | 660 | 310 |

Annual 10-country indicators span 66 periods × 10 countries = 660 rows each;
missing rows are explicit NULLs with missing_reason (schema check
`ck_missing_requires_reason`), never blanks or zeros.

## Vintages and revision coverage

- `gdp_real_growth` carries TWO vintages: `2026-09-01` (110 rows, periods
  2015-01-01…2025-01-01) and `2026-09-10` (550 rows, periods
  1960-01-01…2014-01-01). The two vintages cover DISJOINT period ranges:
  periods with >1 vintage = 0, i.e. the dev DB currently holds NO revision
  chains in normalized_observations (revised_series query → 0). All other
  indicators are single-vintage.
- Consequence for later units (e.g. U09 Revision Explorer): revision coverage
  in the local dev DB is limited to the gdp_real_growth vintage SPLIT above,
  not value revisions. The S07 PAYEMS revision-chain evidence lives in
  evidence/S07, not in this store. No data was created or altered to change
  this; recorded as observed.
- raw_observations: 8,126 rows, 12 indicators, all retrieved_at 2026-09-10
  (raw archive of the same pull).

## Other governed tables (observed counts)

- data_quality_flags: 0 rows
- release_calendar: 0 rows (consistent with the S07 decision to leave it unpopulated)
- derived_metrics: 9 rows, all `gdp_real_growth.robust_z`
- briefing_runs: 20 rows (append-only audit incl. the S16 run; NOT modified)
- source_catalog, countries, indicators, metric_versions: populated as above

## Governance notes

- All 8,126 normalized rows carry `evidence_label = real`; no synthetic or
  mocked rows exist in the governed store. Synthetic fixtures used by the test
  suite live only under tests/ (isolated `macropulse_test` DB, dropped/created
  per test by conftest) and never touch this store.
- Units, dates, metadata, quality flags and missingness were preserved as
  served; U01 changed no data row in any database.
