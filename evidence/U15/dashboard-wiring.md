# U15 Dashboard Presentation Wiring (main agent)

View-layer PRESENTATION only. No new query/transform logic, no API change, no
change to any existing indicator's rendering. Both new blocks are gated on the
selected comparison indicator, so every pre-U15 indicator stays byte-identical
(the three U04.1 chart display modes, raw/indexed modes, all U05/U06 pins
preserved — confirmed by the 21 `test_indexed_views.py` pins + the full suite).

## Imports (app/dashboard.py)
- `from macropulse.views.gdp_levels import GDP_INDICATOR_ID, GDP_RELATIVE_GROWTH_NOTE, gdp_level_coverage_rows`
- `from macropulse.views.international_rates import PILOT_NOTES, convention_groups, convention_label, convention_warning, definition_notes, rate_coverage_rows`

## Governance notes (below EVERY comparison view, after the missingness note)
- `gdp_real_level`: renders `GDP_RELATIVE_GROWTH_NOTE` VERBATIM — "Relative growth,
  not economy size: ... MUST NOT be compared across countries as economy size".
  Raw levels are constant LCU (different national currencies); the honest
  cross-country comparison is the Indexed mode (each economy rebased to its OWN
  value == 100 at one common base year), never a level-vs-level size comparison.
- `policy_rate_international`: when every selected economy shares one established
  time convention, renders "Time convention: Month-end (end of period) for every
  selected economy (BIS WS_CBPOL TITLE)."; `convention_warning` surfaces any
  mixed / unverified selection. Indexed mode is correctly EXCLUDED for the policy
  instrument (the pinned U06 reason: a policy rate can sit at or near zero;
  indexing it implies relative growth of a policy instrument, which is not
  meaningful) — the existing `index_exclusion_message` info renders, no chart.

## Coverage / definition expanders (after the freshness dataframe)
- GDP branch — `st.expander("GDP-level coverage — World Bank constant LCU")`:
  an explanatory caption + a `st.dataframe` projection of
  `gdp_level_coverage_rows(obs, comparison_countries)` (Country / Source
  NY.GDP.MKTP.KN / Unit constant_local_currency / Observed years / First / Last /
  Served years / Missing (source NULL) / No record (grid gap)). Source-NULL gaps
  and no-record grid gaps are kept DISTINCT.
- Rate branch — `st.expander("International rate pilot — coverage, conventions and definitions")`:
  the 5 `PILOT_NOTES` verbatim as captions + a `st.dataframe` projection of
  `rate_coverage_rows(obs, comparison_countries)` (Country / Ref area / Instrument /
  Target-effective / Convention / Central bank / Jurisdiction / Observed months /
  First / Last / Source-verified / Gap) + per-economy definition notes
  (`definition_notes`) rendered as `st.markdown` with hard line breaks
  (`replace("\n", "  \n")`) so the verbatim BIS COMPILATION wraps on mobile.
  DEU: the euro-area (ECB, XM) jurisdiction from 1999-01 is documented, NEVER
  spliced into the DE national series (ends 1998-12). USA: BIS is the Fed
  target-range mid-point (since 1985-12-19), NOT the FEDFUNDS effective rate —
  never interchangeable.

## Mobile-safety design
- Wide coverage tables use `st.dataframe` (glide-grid internal scroll → no page
  overflow at 390×844).
- Verbatim multi-line definition notes use `st.markdown` with hard breaks (wraps;
  `st.text` would risk horizontal overflow).
- NO nested expanders (Streamlit forbids them) — definitions are markdown inside
  the single rate expander.

## Tests
- `tests/test_u15_dashboard.py` (8 AppTest tests over an isolated synthetic panel,
  evidence_label="synthetic"): relative-growth note verbatim; indexed base
  selectbox + both economies == 100.0 at base + every year == independent
  100×level/base hand calc + 4-column customdata + base caption; GDP coverage
  table maps selected economies (source-NULL vs no-record distinct); indexed
  toggle cache-neutral (0 extra /observations); rate indexed exclusion + raw
  recovery; convention caption + all 5 pilot notes verbatim; definition needles
  (NEVER spliced / ECB / target-midpoint / FEDFUNDS / never interchangeable);
  rate coverage convention + gap.
- Real-data acceptance: `scripts/u15_acceptance.py` 10/10 PASS (main, post-import).
- Browser: the 18th session `u15-gdp-rates` (desktop 1440×900 + mobile 390×844)
  produces the two required real screenshots (USA+CHN GDP indexed + rate pilot),
  with independent API hand-pins, cache-neutrality, coverage aria-rowcounts and
  verbatim governance needles.

## Service-restart requirement (U15-specific, learned this unit)
U15 is the FIRST unit to add a `source_system` ENUM value (`bis`).
`db/models.py` builds `Enum(*SOURCE_SYSTEMS)` at import, so a long-running
process caches the enum. BOTH services had to be restarted to pick up the
4-value SOURCE_SYSTEMS / 15-indicator catalog:
- Streamlit :8130 — the stale process (pid 32185, started for U14) cached the
  13-indicator catalog; the new `gdp_levels.py` `next(... gdp_real_level ...)`
  raised StopIteration → no tab bar. Restarted → pid 96861.
- API :8000 — the stale process (pid 59501, running since Dec 15) cached the
  3-value source_system enum; a `bis` source_catalog row raised
  `LookupError: 'bis' is not among the defined enum values` → HTTP 500 on
  /observations. Restarted (Neon/DATABASE_URL unset → local docker) → pid 10402.
"uvicorn reads the DB live, no restart for new DATA" holds for observations, but
a new ENUM VALUE is a CODE change requiring a restart. No application code was
changed to fix this; no assertion weakened. See browser/attempt1-diagnosis.md.
