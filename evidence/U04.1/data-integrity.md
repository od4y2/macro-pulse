# U04.1 — data-integrity verification

The unit is a VIEW-ONLY display preference. Every item below was verified
against the U04 checkpoint `3f6631d8ac18eea5024114e8b6963a0a3fcf0872`
and/or the running app + API; nothing is asserted from intent alone.

## 1. API contract and responses — 0 diff

- `git diff 3f6631d -- src/macropulse/api/` → **0 lines** (the whole API
  layer, including the S03-pinned `schemas.py` with `extra="forbid"`,
  is byte-identical to the verified U04 checkpoint).
- No endpoint, schema, pagination, vintage or missingness semantics
  changed. The dashboard still consumes the service over HTTP only.

## 2. No data writes

- Changed code is confined to the view layer (`views/charts.py`,
  `views/assembly.py`, `views/theme.py`), the thin dashboard glue
  (`app/dashboard.py`), tests, the browser harness and docs. No
  connector, normalization, refresh, migration or DB code touched.
- The dev DB was only READ (service queries + health). Neon/FRED/dev-DB
  data untouched; no paid AI request (Generate briefing never clicked;
  `briefingGenerationTriggered:false` in every browser session).

## 3. Observation arrays and NULLs preserved — in-browser, per mode, per chart

The u041-display-modes session compared every rendered chart's figure
JSON against the paginating API (`limit=500` + `X-Total-Count`, all
pages — never page 1 alone, the U03 lesson):

- x/y arrays equal the served grid in ALL three modes, with missing
  periods still `None` (Observed Points carries the full grid in one
  markers trace; the other modes keep the U04 trace structure).
- USA Overview: gdp 66 periods/1 null, unemp 66/31 (leading/trailing
  nulls → 0 bridges), cpi 66/1, policy 866/0; ten-year ranges identical
  across modes (2015→2025, 2015→2025, 2014→2024, 2016-08→2026-08).
- Analytical lines keep `connectgaps=False` in every mode.
- Bridge endpoints are GENUINE observed pairs only: BRA survey 4 bridges
  (2011→2014→2017→2021→2024); MEX endpoints end at 2022, not 2021; dense
  GDP 0 bridges. No interpolated point, no NULL replacement, no
  extension beyond first/last observation (also pinned in pytest:
  `connect_all_no_extension_beyond_observations`,
  `bridge_pairs_leading_trailing_nulls_no_extension`).
- Coverage caption identical across modes (u041-country/BRA flags:
  observed/grid/srcGaps/noRecord/survey true, noDataAlert false) — the
  missingness classification never changes with the display mode.
- Legend duplicate-free: 10 entries for 10 countries in Comparison;
  bridges carry `showlegend=False` and `hoverinfo="skip"` (no fabricated
  hover, no duplicated identity).

## 4. Tables, exports, calculations — unchanged (headless AppTest)

- `test_dashboard_tables_unchanged_across_modes`: the rendered
  Dataframe values (CSV identity) are the same in all three modes.
- `test_dashboard_mode_switch_costs_no_api_request`: a request counter
  on the mock transport proves a mode switch issues ZERO extra API
  requests — the mode is not a cache-key dimension (`views/fetch.py`
  keys unchanged: api_url + indicator_id + country_iso3 + vintage_mode +
  data_version="s03-v1").
- No transformation, statistical calculation, regression sample or
  briefing-evidence path touched: the briefing small-multiple call site
  is deliberately not wired; the S16 facts/claim machinery and the S08/S09
  engines are outside the change set (0 diff).
- Default-mode figure identity: `to_plotly_json` equality with the
  pre-U04.1 builder (`test_default_mode_is_continuous_segments_identical_figure`)
  — the verified U04 rendering is preserved exactly when the user has
  not opted into another mode.

## 5. Provenance and metadata preserved

- Hover provenance (value, vintage, evidence label, quality grade at
  full precision) travels on the data traces in every mode
  (`observed_points_hover_provenance_preserved`); bridges have no hover
  at all, so no tooltip can present a fabricated point.
- Episode bands, citations, source links, zoom, date-window defaults and
  full-history controls unchanged (`episode_overlays_and_layout_identical_across_modes`,
  `x_range_respected_in_every_mode`; WHO band + citation visible in the
  reviewed connect-all captures; full-history 1960–2025 axis keeps
  bridges inside the observed span).
- Source/vintage metadata, quality labels and historical availability
  rules: no code path touched (view-layer diff only).

## 6. Analytical join rule intact

`assembly.connected_observed_pairs` (the pinned U04 join rule) is
unchanged; `bridge_pairs` is a DISJOINT pure index set (partition
invariant tested: `bridge_pairs_partition_consecutive_observed_pairs`).
The bridging prohibition remains the analytical default — the visual
exception cannot leak into any calculation because it exists only as
separate plotly traces built from already-served observed endpoints.
