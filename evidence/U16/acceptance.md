# U16 real-data acceptance (DB-direct, read-only, measured 2026-12-16)

**10/10 PASS.** U16 is a presentation unit: NOTHING was
written to the database; the preserved store and total are byte-identical
to the U15 accepted anchors. The common-annual basis was verified against
an INDEPENDENT SQL max-vintage resolution on real USA policy_rate data.

| Check | Result | Detail |
| --- | --- | --- |
| preserved_store_unchanged | PASS | rows=8764 md5=f1690d1101d2ca5321f290d0af022137 (anchor 8764/f1690d1101d2ca5321f290d0af022137) |
| normalized_total_unchanged | PASS | rows=15771 (anchor 15771); U16 wrote NOTHING to the DB |
| api_total_matches_local_db | PASS | API X-Total-Count=15771 == local DB 15771 (LOCAL confirmed) |
| annual_complete_years_match_sql | PASS | module years=[1955, 1956, 1957, 1958, 1959, 1960, 1961, 1962, 1963, 1964, 1965, 1966, 1967, 1968, 1969, 1970, 1971, 1972, 1973, 1974, 1975, 1976, 1977, 1978, 1979, 1980, 1981, 1982, 1983, 1984, 1985, 1986, 1987, 1988, 1989, 1990, 1991, 1992, 1993, 1994, 1995, 1996, 1997, 1998, 1999, 2000, 2001, 2002, 2003, 2004, 2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025] latest=2025; SQL latest=2025 (71 complete years) |
| annual_mean_matches_sql | PASS | latest common complete year 2025: module mean=4.2124999999999995 SQL avg=4.2125 (12 observed month-end values) |
| annual_bar_entry_matches_mean | PASS | bar country=USA period=2025 value=4.2124999999999995 unit=percent_per_annum |
| partial_year_named_never_averaged | PASS | 2026: 8/12 observed, missing (9, 10, 11, 12); excluded from the annual basis (never partial-averaged) |
| no_common_annual_explicit | PASS | USA+BRA: intersection empty; message names each economy's latest complete year (BRA: none) - never a mixed-year comparison |
| cpi_mixed_latest_dates_named | PASS | USA latest=2024-01-01; other economies=['2025-01-01']; notice names each economy's own date |
| bra_survey_five_observed_waves | PASS | observed waves=[2011, 2014, 2017, 2021, 2024] (the 0/0/4 gap-bridge case; browser session re-verifies markers/bridges per display mode) |

No credential, DB URL or raw provider payload is recorded here. The live
browser session (evidence/U16/browser/) independently re-derives the annual
mean from the API and checks the rendered bar, mixed-date notice, coverage
note, Brazil 0/0/4 bridges and byte-identical exports.
