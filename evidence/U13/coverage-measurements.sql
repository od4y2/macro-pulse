-- U13 coverage measurements (READ-ONLY; local docker DB via docker exec psql).
-- No credentials in this file. No writes anywhere.
-- Semantics reuse the product's views/assembly.py coverage_counts:
--   grid = union of served periods; source_no_data = row exists, value NULL;
--   no_record = grid period with no row. Plan denominators:
--   d1 = valid / grid_periods; d2 = valid / span_periods(first..last valid);
--   d3 = UNKNOWN (release_calendar empty; no survey publication schedule).

\echo '=== A. source_catalog columns ==='
SELECT column_name FROM information_schema.columns
WHERE table_name='source_catalog' ORDER BY ordinal_position;

\echo '=== B. panel totals + frozen-report validation (3620 / 8126) ==='
SELECT count(*) AS total_rows,
       count(value) AS valid_values,
       count(*) FILTER (WHERE value IS NULL) AS null_values,
       round(100.0*count(*) FILTER (WHERE value IS NULL)/count(*),2) AS null_pct
FROM normalized_observations;
SELECT missing_reason, count(*) FROM normalized_observations
WHERE value IS NULL GROUP BY 1 ORDER BY 2 DESC;
SELECT count(DISTINCT country_iso3) AS countries,
       count(DISTINCT indicator_id) AS indicators FROM normalized_observations;
SELECT vintage, count(*) FROM normalized_observations GROUP BY 1 ORDER BY 1;
SELECT count(*) AS release_calendar_rows FROM release_calendar;
SELECT count(*) AS rows_release_eq_retrieval FROM normalized_observations
WHERE release_time::date = retrieval_time::date;
-- revised series: same indicator+country+period with >1 distinct value across vintages
SELECT count(*) AS revised_series_periods FROM (
  SELECT indicator_id, country_iso3, period
  FROM normalized_observations WHERE value IS NOT NULL
  GROUP BY 1,2,3 HAVING count(DISTINCT value) > 1
) t;

\echo '=== C. per-indicator summary (all stored rows) ==='
SELECT n.indicator_id, s.system, n.frequency, n.unit,
       count(DISTINCT n.country_iso3) AS countries,
       count(*) AS rows, count(n.value) AS valid,
       count(*) FILTER (WHERE n.value IS NULL) AS source_null,
       min(n.period) AS pmin, max(n.period) AS pmax,
       min(n.period) FILTER (WHERE n.value IS NOT NULL) AS first_valid,
       max(n.period) FILTER (WHERE n.value IS NOT NULL) AS last_valid,
       count(DISTINCT n.vintage) AS vintages,
       max(n.retrieval_time) AS last_retrieval
FROM normalized_observations n JOIN source_catalog s ON s.id=n.source_id
GROUP BY 1,2,3,4 ORDER BY 1;

\echo '=== D. per indicator x country: grid, denominators, gap kinds ==='
WITH spans AS (
  SELECT indicator_id, country_iso3, frequency,
         min(period) AS pmin, max(period) AS pmax,
         count(*) AS rows, count(DISTINCT period) AS distinct_periods,
         count(value) AS valid,
         count(*) FILTER (WHERE value IS NULL) AS source_null,
         min(period) FILTER (WHERE value IS NOT NULL) AS first_valid,
         max(period) FILTER (WHERE value IS NOT NULL) AS last_valid
  FROM normalized_observations GROUP BY 1,2,3
), grid AS (
  SELECT *,
    CASE frequency
      WHEN 'annual' THEN (EXTRACT(YEAR FROM pmax)::int - EXTRACT(YEAR FROM pmin)::int + 1)
      WHEN 'monthly' THEN ((EXTRACT(YEAR FROM pmax)::int*12 + EXTRACT(MONTH FROM pmax)::int)
                         - (EXTRACT(YEAR FROM pmin)::int*12 + EXTRACT(MONTH FROM pmin)::int) + 1)
      WHEN 'quarterly' THEN ((EXTRACT(YEAR FROM pmax)::int*4 + EXTRACT(QUARTER FROM pmax)::int)
                          - (EXTRACT(YEAR FROM pmin)::int*4 + EXTRACT(QUARTER FROM pmin)::int) + 1)
    END AS grid_periods,
    CASE frequency
      WHEN 'annual' THEN (EXTRACT(YEAR FROM last_valid)::int - EXTRACT(YEAR FROM first_valid)::int + 1)
      WHEN 'monthly' THEN ((EXTRACT(YEAR FROM last_valid)::int*12 + EXTRACT(MONTH FROM last_valid)::int)
                         - (EXTRACT(YEAR FROM first_valid)::int*12 + EXTRACT(MONTH FROM first_valid)::int) + 1)
      WHEN 'quarterly' THEN ((EXTRACT(YEAR FROM last_valid)::int*4 + EXTRACT(QUARTER FROM last_valid)::int)
                          - (EXTRACT(YEAR FROM first_valid)::int*4 + EXTRACT(QUARTER FROM first_valid)::int) + 1)
    END AS span_periods
  FROM spans
)
SELECT indicator_id, country_iso3, frequency, rows, distinct_periods,
       grid_periods, (grid_periods - rows) AS no_record,
       valid, source_null, span_periods,
       round(valid::numeric/grid_periods, 4) AS d1_grid,
       round(valid::numeric/span_periods, 4) AS d2_span,
       'UNKNOWN' AS d3_expected_publication
FROM grid ORDER BY indicator_id, country_iso3;

\echo '=== E. per-source last successful sync + refresh history ==='
SELECT s.system, max(n.retrieval_time) AS last_sync, count(*) AS rows
FROM normalized_observations n JOIN source_catalog s ON s.id=n.source_id
GROUP BY 1 ORDER BY 1;
SELECT id, started_at, finished_at, trigger, status, series_total, series_failed
FROM refresh_runs ORDER BY id;
SELECT r.id AS run_id, o->>'code' AS series, o->>'status' AS status,
       o->>'reason' AS reason, o->>'attempts' AS attempts,
       o->>'new_periods' AS new_periods, o->>'detail' AS detail
FROM refresh_runs r, jsonb_array_elements(r.outcomes::jsonb) o
WHERE o->>'status' <> 'ok' ORDER BY r.id;

\echo '=== F. fingerprint (no-write verification anchor) ==='
SELECT count(*) AS rows, count(value) AS valid,
       count(*) FILTER (WHERE missing_reason='wb_missing_value') AS wb_nulls,
       sum(value)::numeric(38,6) AS value_sum,
       md5(string_agg(id::text || ':' || coalesce(value::text,'NULL'), ',' ORDER BY id)) AS row_fingerprint
FROM normalized_observations;
