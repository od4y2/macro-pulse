# U15 - World Bank constant-LCU GDP levels: 10-economy coverage

Probe run 2026-12-16T08:53:31.933098+00:00 - `scripts/u15_gdp_probe.py` (read-only GETs only;
keyless World Bank API v2; no database write; no key loaded; bounded
retries: 3 attempts, sleeps 1 s / 2 s on 429/5xx/transport errors).

Indicator: `NY.GDP.MKTP.KN` - catalog id `gdp_real_level`, unit token
`constant_local_currency` (annual, not seasonally adjusted). WB metadata:

- name: 'GDP (constant LCU)'
- http_status: 200 - category: ok
- sourceNote excerpt: 'Gross domestic product is the total income earned through the production of goods and services in an economic territory during an accounting period. It can be measured in three different ways: using either the expenditure approach, the income approach, or the production approach. This indicator is e'
- sourceOrganization excerpt: 'Country official statistics, National Statistical Organizations and/or Central Banks;\nNational Accounts data files, Organisation for Economic Co-operation and Development (OECD);\nStaff estimates, Worl'

## Coverage table (all 10 panel economies)

Mapping verified from the served rows themselves: every row's
`countryiso3code` equals the requested ISO3 and the indicator id equals
`NY.GDP.MKTP.KN`. Coverage is concluded ONLY when `pages == 1` AND `total`
equals the parsed row count (never from page 1 alone).

| ISO3 | WB economy | WB id | mapping ok | observed span | non-null | null | page/pages/per_page/total | single page covers total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USA | United States | US | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |
| CHN | China | CN | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |
| JPN | Japan | JP | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |
| DEU | Germany | DE | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |
| GBR | United Kingdom | GB | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |
| IND | India | IN | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |
| BRA | Brazil | BR | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |
| KOR | Korea, Rep. | KR | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |
| ZAF | South Africa | ZA | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |
| MEX | Mexico | MX | True | 1960-2025 | 66 | 0 | 1/1/20000/66 | True |

## Gap reasons

Missing vocabulary: `wb_missing_value` = the provider itself returned
`value: null` for that year (a source-confirmed gap, NOT a retrieval
omission). A year with no row at all would be a `no_record` gap.
Missing years stay missing - never zero-filled, never interpolated.
This file reflects the LATEST probe run; a transient fetch failure
(network / 5xx) is NOT a data gap - it is recorded per economy below
and resolved by re-running the probe (bounded retries already ran).

- None: every economy resolved its mapping and every served year carries a non-null value; one page provably covers each total.

## USA + CHN common-base analysis (REAL fetched values)

- Earliest eligible COMMON base year: **1960** (both USA
  and CHN observed and strictly positive there; one common base
  period for both, each rebased to its OWN value = 100.0 EXACTLY).
- Common annual years (both observed, strictly positive): **66** (1960-2025); >= 10 required: True.
- Base values (full precision repr):
  - USA: 3715459348000.0
  - CHN: 1116839236334.34

Hand-computed indexed values I(t) = 100 * GDP(t) / GDP(base) -
plain arithmetic on the fetched raw values, computed INDEPENDENTLY
of the U06 indexing engine (never read back from the code under
test) and cross-checked against exact rational arithmetic
(fractions.Fraction; max relative difference 0.0). At the base year the
index is 100.0 EXACTLY by definition (the engine special-cases the
base because 100.0*x/x is not always exactly 100.0 in IEEE754).

| year | USA raw (constant LCU) | USA indexed | CHN raw (constant LCU) | CHN indexed |
| --- | --- | --- | --- | --- |
| 1960 | 3715459348000.0 | 100.0 | 1116839236334.34 | 100.0 |
| 1970 | 5602275212000.0 | 150.7828423695621 | 1630987830630.96 | 146.03604328803354 |
| 2000 | 14854034675000.0 | 399.7899932075909 | 19593804064500.0 | 1754.3978960490554 |
| 2025 | 25146527796000.0 | 676.808045539138 | 134568798262700.0 | 12049.075093777876 |

Both == 100.0 EXACTLY at base 1960: True.

## Comparability caveats (legend requirements)

- The common-base index measures each economy's OWN RELATIVE GROWTH
  from the shared base year (= 100) - it is NOT a comparison of levels.
- Raw constant-LCU GDP levels are in DIFFERENT national currencies and
  MUST NOT be compared across countries as economy size.
- The constant-price reference year may differ by economy (WB rebases
  constant-price series periodically); the INDEX base year is COMMON
  to every selected economy.
- Distinct ids: `gdp_real_level` (this level series) vs
  `gdp_real_growth` (WB annual % change) vs `gdp_real_level_usa`
  (U14 FRED GDPC1 quarterly SAAR chained-2017 USD).
- Vintage = retrieval date (WB serves the current snapshot only; no
  per-observation release timestamp exists - release_time is the
  documented retrieval proxy, never a claimed official release).
- Missing years stay missing (None with a reason) - never zero-filled.

Sanitized evidence: booleans, HTTP statuses, counts, year spans and
public metadata only. No keys (WB is keyless), no key-bearing URLs,
no raw provider archives, no database content.

Per-economy machine-readable rows: `evidence/U15/gdp-coverage.csv`.
