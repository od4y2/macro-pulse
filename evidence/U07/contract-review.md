# U07 — main's contract review of subagent diffs (before integration)

Per the standing directive (the U05/U06 capture-review lesson): main reviews
BOTH subagents' FULL diffs against `evidence/U07/contract.md` before integration.
ONLY main performs Git operations; neither subagent performed any.

## Subagent A ("u07-scatter") — REVIEW PASS

Diff (append-only to tracked files): charts.py +128, labels.py +230/−1,
summary.py +110/−1 (466 insertions, 2 deletions); NEW tests/test_pairing_views.py
(791 lines, 29 tests). Pinned tuples CONFIRMED unchanged:
`DISPLAY_MODES = ("observed_points","continuous_segments","connect_all")`,
`COMPARISON_VIEWS = ("line","common_period_bar","heatmap")`. No existing figure
builder modified.

- `scatter_chart(points, title, xaxis_title, yaxis_title)` (charts.py:568):
  markers-only; x=x_value/y=y_value RAW (never rounded/converted); one trace per
  country in first-appearance order, `series_style(country, False)` color +
  `marker_symbol` relief + SURFACE outline; `showlegend` iff >1 country;
  customdata EXACTLY the pinned 9 columns (country_iso3, x_period, y_period,
  x_vintage, y_vintage, x_evidence_label, y_evidence_label, x_quality_grade,
  y_quality_grade); full-pair hover — values+units at full `repr` precision via
  per-point `hovertext` (heatmap audit precedent), periods/vintages/evidence/
  quality via customdata[1..8]; empty points raises ValueError; NO display_mode
  param, NO episode bands, NO fit line (excluded chart type, docstring documents
  U08 owns any estimate); `layout_update(title, yaxis_title)` +
  `update_xaxes(title_text=...)`; "scatter_chart" added to __all__. `_pair_field`
  accepts BOTH attribute-objects and dicts (superset of the contract signature;
  pinned byte-identical). COMPLIANT.
- labels.py: PAIRING_NOTE / LAG_NOTE / CROSS_SECTION_NOTE VERBATIM contract
  strings (ASCII hyphens in "t-k" preserved). `pair_caption` names mode, X/Y
  indicators+units+transforms, lag, frequency, vintage policy, aggregation, the
  requested Y window, pair count + matched Y span (zero-pair reads "0 pairs … no
  matched Y period"). `frequency_incompatibility_message` names BOTH indicators
  + BOTH frequencies + the no-pairing-without-compatible-frequencies-or-
  documented-aggregation rule + recovery. `aggregation_note("annual_mean")`
  discloses observed-member mean / missing never counted-or-filled / not a raw
  observation / quality ungraded / count travels; unknown method raises
  ValueError. `empty_pair_message` names why from the sample's own exclusions
  (no_common_period / out_of_range / missing legs with the closed vocabulary +
  counts) + recovery; no-exclusions → nothing served. COMPLIANT.
- summary.py: `pair_text_summary(sample)` component-free, EMBEDS SUMMARY_PREAMBLE
  as its first line (WIRING NOTE: main must NOT add a separate st.caption
  preamble above it — unlike U02–U06). Names mode/X-Y names+units/transforms
  (before pairing)/lag/frequency/vintage policy/aggregation/pair count/matched
  Y span/exclusion count; per-country latest pair (max y_period, tie max
  x_period) at full `repr` with both legs' periods/vintages/evidence/quality +
  aggregation member counts; no-pair countries named; zero-pair named honestly;
  closes with the EXACT association-not-causation + serial-correlation caveat.
  COMPLIANT.
- Tests: 29, synthetic-isolated (evidence_label="synthetic", SimpleNamespace
  stand-ins with the EXACT pinned fields, no pairing.py import → independent of
  B). Strong pins: empty→ValueError; no-display-mode→TypeError; no-bands
  CONTRASTED against line_chart banding the same window (line shapes>0, scatter
  shapes==0); customdata 9-column audit + country column matches trace; hover
  full precision + customdata[1..8]; raw values never rounded; visible count ==
  len(points); dict/object figure identity; charts module no streamlit import;
  exact-string pins for all three notes + caption + incompatibility +
  aggregation + empty messages + summary; unknown mode/transform render as
  themselves; summary/labels component-free. NO assertion weakened (A
  strengthened a split-assert bug PLW0129/B015 caught, added a CHN-line pin).

A documented enhancements beyond the contract minimum (accepted): caption names
the requested Y window; summary adds per-country latest-pair bullets +
aggregation member-count disclosure; aggregation_note raises on unknown methods
(house closed-vocabulary style); labels keeps local mirrors of the mode/transform
label maps so labels/summary stay importable without B's engine.

A regression check (main, independent): tests/test_pairing_views.py +
test_indexed_views.py + test_indexing.py = 171 passed; ALL nine existing
charts/labels/summary importers (test_comparison_assembly, test_comparison_views,
test_coverage, test_display_modes, test_indexed_views, test_indexing,
test_labels, test_overview, test_reliability) + test_pairing_views = **503
passed** (B's in-progress test_pairing.py ignored). ZERO regressions from A's
appends. Ruff check + format --check clean on A's four owned files (A fixed 27
ISC004 in its NEW literals only + the one genuine split-assert; existing code
byte-unchanged).

## Cross-checks (main)

1. **Label consistency**: A's local `_PAIR_MODE_LABELS` / `_PAIR_TRANSFORM_LABELS`
   (labels.py:532–540) EXACTLY match B's canonical `SAMPLE_MODE_LABELS` /
   `PAIR_TRANSFORM_LABELS` (pairing.py:47–56): "Within-country time series",
   "Cross-sectional (one period)", "Level (raw)", "Year-over-year % change",
   "Percentage-point change (1 step)". CONSISTENT.
2. **Aggregation summation (float nuance)**: B's `aggregate_annual_mean` uses
   `sum(o["value"] for o in observed) / len(observed)` (pairing.py:221) =
   CPython 3.13 compensated builtin sum == math.fsum. The browser API-identity
   expectation's exactly-rounded `fsum` mirror therefore matches B bit-for-bit
   (verified 0 mismatches across all 73 policy years; see
   browser-expectation-notes.md). RESOLVED — no statistics.mean divergence.

## Subagent B ("u07-pairing") — REVIEW PASS

NEW src/macropulse/views/pairing.py (810 lines, pure; no streamlit/plotly) +
NEW tests/test_pairing.py (119 tests). Imports exactly per contract (csv, io,
dataclass, date, CATALOG, transforms, FREQUENCY_STEP_MONTHS, assembly
MISSING/_fmt_value). No Git performed.

- Constants EXACT: PAIR_TRANSFORMS, PAIR_TRANSFORM_LABELS, SAMPLE_MODES,
  SAMPLE_MODE_LABELS, VINTAGE_POLICY="latest", EXCLUSION_REASONS (7 closed),
  AGGREGATION_ANNUAL_MEAN. pair_transform_for_label / sample_mode_for_label
  unknown→ValueError. COMPLIANT.
- Frozen dataclasses EXACT field names/order: PairedPoint (21), PairExclusion
  (6), PairSample (16). COMPLIANT (test_dataclass_field_names_and_order_exact).
- indicator_frequency/indicator_unit CATALOG lookup unknown→ValueError;
  frequencies_compatible equal-only. COMPLIANT.
- aggregate_annual_mean: group (country, year); mean of OBSERVED members
  `sum(...)/len(...)` (compensated == fsum); missing NOT counted/filled;
  period YYYY-01-01; unit unchanged; quality "ungraded"; vintage max OBSERVED
  contributor (zero-observed → max member, evidence "excluded",
  missing_reason "no_observed_members"); evidence "real" iff EVERY observed
  contributor real else "excluded"; sorted (country, period). COMPLIANT.
- build_pair_sample (exact kw-only signature): closed-key validation (bool lag
  rejected, non-int/negative lag, unknown mode/transform/aggregation, reversed
  date_range → ValueError); frequency compatible→shared (aggregation NOT
  applied) else annual_mean + annual lower freq → "annual" else raise naming
  both; max-vintage resolution BEFORE aggregation/pairing; aggregate the
  higher-frequency side with observed-member counts disclosed
  (x_aggregation_n/y_aggregation_n); countries = country_order (dedup, order
  kept) else sorted intersection of BOTH inputs; transform BEFORE pairing per
  country on exact period keys (level identity / yoy / pp_change via the S08
  functions); time_series x_period = transforms._shift_months(t, -lag*step)
  EXACT calendar (never row-index); cross_section lag forced 0 + latest COMMON
  observed transformed-Y period (intersection) else no_common_period per
  country; a pair requires BOTH legs observed; closed exclusion mapping
  (absent→{leg}_no_record, raw NULL→{leg}_missing, transform-failed-on-observed
  →transform_missing); points/exclusions sorted (country, y_period, x_period);
  matched_y_periods sorted distinct; units/dates/vintage/evidence/quality
  travel untouched. COMPLIANT.
- pair_export_csv: EXACT 21-column header in contract order; csv.writer
  defaults (\r\n, QUOTE_MINIMAL); ONE data row PER POINT; repr values;
  aggregation/counts empty string when None; NO exclusion rows. COMPLIANT
  (test_export_header_exact_and_crlf, test_export_one_row_per_point_visible_
  count_equals_exported — the acceptance pin).
- pair_matrix_rows (one per point, _fmt_value repr cells, 13 keys);
  exclusion_rows (one per exclusion, y_period/x_period or MISSING). COMPLIANT.
- PAIR_PRESETS: 4 VERBATIM presets (phillips/okun/policy_rate/
  financial_inclusion) exact contract; preset_for_key unknown→ValueError.
  COMPLIANT (test_preset_registry_exact, test_every_preset_drives_build_pair_sample).

B's documented contract-ambiguity resolutions (ALL accepted):
1. time_series iterates the UNION of served X/Y periods so an absent Y leg is
   NAMED (y_no_record) — more auditable; pair counts UNCHANGED (Phillips 34 +
   31 x_no_record 1960–1990; Okun 34 + 30 y_no_record + 1 transform_missing
   @1991). Matches the pins exactly.
2. raw NULL row → {leg}_missing (row's reason); transform None on an OBSERVED
   input → transform_missing (transform's reason) — reconciles rules 5/6.
3. out_of_range = Y grid periods outside the inclusive window; no_common_period
   exclusions carry y_period="" → rendered MISSING by exclusion_rows.
4. compatible frequencies + aggregation="annual_mean" → NOT applied
   (sample.aggregation=None); aggregation is the incompatible-frequency bridge
   only (the dashboard shows the aggregation checkbox only when incompatible).
5. bool lag_steps rejected explicitly (bool subclasses int).
6. aggregate vintage = max OBSERVED-contributor vintage; zero-observed fallback
   = max member vintage, evidence "excluded", reason "no_observed_members". The
   all-real→"real" branch is exercised on LIVE data (policy preset, all_real=
   True @2024, verified by main's independent JS pin + the browser acceptance);
   offline synthetic fixtures verify the complement (synthetic→"excluded",
   never laundered into real) per the isolation directive.
7. PairSample.x_unit/y_unit from CATALOG; per-point units/provenance from served
   rows untouched. Guard `"annual" in (x_freq, y_freq)` ≡ the contract's
   monthly/quarterly→annual condition given the catalog's three frequencies.

B tests: 119 passed (focused). Required cases all present and PASSING:
February-removed monthly lag-1 March-loses-pair (x_no_record) + January;
k=0 same period; lag-2 exact calendar; NULL-February x_missing vs x_no_record;
lag-1 annual previous year; duplicate vintages max→exactly one pair + equal-
vintage first-wins + never double-count in annual mean; transform-before-pair
exact calendar gap; yoy null-base input_missing / zero-or-negative-base
excluded; pp_change negative values / insufficient history; null Y y_missing
vs transform_missing; pair requires both legs never zero-filled; countries
default sorted intersection / country_order; empty intersection / disjoint
periods / empty inputs zero pairs; date_range inclusive + out_of_range +
excluding-everything (65 exclusions); deterministic sort; metadata echo;
provenance untouched; aggregate observed-only / no_observed_members / quarterly
/ partial-count disclosure; cross_section latest-common + lag-0 + null-Y-drops-
common + no_common_period + rowless-country + missing/absent X + window +
empty-country-order; CSV header/crlf/one-row-per-point/repr/None-cells/
aggregated-cells/quote-minimal/empty-header-only/deterministic; matrix/exclusion
rows; exclusion vocabulary closed + ALL 7 reasons reachable; preset registry
verbatim + roundtrip + unknown-raises + fields-valid + every-preset-drives-build;
purity (no streamlit/plotly import, no mutation, reproducible, input-order-
independent). The four real-data preset pins PASS BY NAME
(test_phillips_usa_pin_34_pairs_and_hand_pair, test_okun_usa_pin_34_pairs_and_
pp_change_hand_pair, test_policy_usa_pin_guard_then_annual_mean_65_pairs,
test_financial_inclusion_pin_cross_section_ten_pairs_no_exclusions) with exact
IEEE754 constants (0.17600000000000016, 5.1433333333333335, 3.2158333333333338).
Every fixture row evidence_label="synthetic"; NO live API calls. 3 initial
failures were test-FIXTURE bugs, fixed WITHOUT weakening any assertion. Ruff
check + format --check clean on both owned files.

## Combined integration baseline (main, independent)

Full suite (A+B integrated, NO ignore): **1367 passed, 1 warning** (1219 U06
baseline + 29 A + 119 B), 36.12s — the same pre-existing StarletteDeprecationWarning,
ZERO regressions. Both subagents' diffs reviewed against the contract and
APPROVED before main wiring. Cross-checks (label consistency, aggregation
summation) PASS. Main proceeds to the dashboard Research lab wiring +
tests/test_research_lab.py + the u07 browser session.

## Main wiring (dashboard Research lab) — COMPLETE

`app/dashboard.py`: added a 6th "Research lab" tab (inserted after Comparison
view, before Provenance view; the original five tabs keep their EXACT labels,
keys, state and relative order). Imports extended (charts.scatter_chart;
labels.PAIRING_NOTE/LAG_NOTE/CROSS_SECTION_NOTE/pair_caption/
frequency_incompatibility_message/aggregation_note/empty_pair_message;
summary.pair_text_summary; views.pairing engine). New `_PAIR_TABLE_COLUMNS` /
`_EXCLUSION_COLUMNS` display configs. The group-map caption names Research lab
under Research.

Wiring contract compliance:
- Stable-key controls: research-lab-mode (radio), -x/-y (selectbox),
  -economy (selectbox, time_series) / -economies (multiselect, cross_section),
  -lag (number_input), -x-transform/-y-transform (selectbox),
  -start/-end (Y-window selectboxes from the served Y grid + "(full range)"),
  -aggregate (checkbox, rendered ONLY when incompatible AND an annual side
  exists). Every preset-driven widget is created with a key and NO
  default/index/value param (session-state authoritative; U05 precedent).
- Four preset buttons research-lab-preset-{phillips,okun,policy_rate,
  financial_inclusion} set the control keys + st.rerun (U05 comparison
  precedent). Default state = Phillips USA time_series lag 0 level/level.
- Fetches ALL latest-vintage observations for X and Y (every country) so
  mode/economy/economies/transform/lag/window/aggregation are ALL pure
  client-side dimensions → ZERO extra API requests on their change; only an
  X/Y indicator change fetches (verified by the request-counter test).
- Incompatible-frequency guard renders frequency_incompatibility_message and
  draws NO chart/export unless the documented annual-mean bridge is enabled
  (`can_pair = compatible or aggregation is not None`).
- pair_text_summary rendered FIRST and EMBEDS SUMMARY_PREAMBLE itself → NO
  separate st.caption(SUMMARY_PREAMBLE) above it (the WIRING NOTE; unlike
  U02–U06). Notes + pair_caption + scatter_chart(key="research-lab-chart") +
  matched-pairs table + exclusions table + st.download_button "Download pairs
  CSV" (key="research-lab-export", file_name macropulse-pairs-{x}-{y}.csv,
  mime text/csv). Empty pairs/exclusions tables render an empty column dict so
  their headers + identity survive a zero-row sample.
- Two integration bugs found by the wiring tests and FIXED (not by weakening
  any assertion): (1) can_pair stayed False when aggregation bridged
  incompatible frequencies → restructured to `compatible or aggregation is
  not None`; (2) st.dataframe([]) rendered a column-less frame → empty tables
  now pass `{k: [] for k in columns}`.

`tests/test_research_lab.py` (NEW, main): 14 AppTest wiring tests over an
ISOLATED SYNTHETIC panel (every row evidence_label="synthetic"; real catalog
indicator ids; the module does NOT import build_pair_sample). Every expectation
is a HAND-DERIVED constant confirmed offline against the engine
(/tmp/u07_panel_check.py), never read back from the wiring. Covers: default
Phillips 6 pairs + summary-first + notes/caption + axis units; the ACCEPTANCE
pin (visible scatter count == pairs-table rows == exported CSV data rows == 6,
exact 21-column header, repr values, filename, mime); lag-1 exact-calendar 5
pairs (x_period exactly one year before y_period); cache neutrality (lag/
transform/economy/window/mode → zero extra requests, X change → fetch);
incompatible guard (no chart/export, checkbox present); annual-mean 2 pairs
(4.065/5.065, n=12 disclosed in caption + CSV); cross-section preset 5 pairs at
2024 (multi-country legend, lag forced 0, CROSS_SECTION_NOTE, hand pins);
zero-pair window honest state (empty_pair_message, header-only CSV, 7
exclusions); Okun pp_change hand pin (2021 X=5.9 Y=-3.0); policy preset
auto-aggregation; Phillips preset restore; synthetic evidence travels never
laundered; transform switch cache-neutral; mode-switch note/lag semantics.

### Existing-test adaptations REQUIRED by the new 6th tab (intent + strength preserved)

Adding a tab necessarily changes the page-global element tree. Five existing
assertions were over-broad (page-global) and were adapted to keep their EXACT
intent — NOT weakened:
1. tests/test_indexed_views.py::test_dashboard_value_mode_radio_default_raw_and_identity
   — `assert not at.get("download_button")` → scoped to
   `comparison-indexed-export` (intent: raw comparison mode renders no INDEXED
   export; the Research lab pairs export is a different feature/key).
2. tests/test_indexed_views.py::test_dashboard_indexed_export_button_labeled
   — button list AND captured payloads scoped to the indexed export
   (key/filename); still asserts EXACTLY one indexed export + its label,
   filename, mime, header and hand pins. Strength unchanged.
3. tests/test_overview.py::test_dashboard_overview_is_entry_point_with_acceptance_change
   — expected tab list updated to the intended 6-tab order (exact-equality
   strength preserved; Research lab inserted at index 3).
4. tests/test_overview.py::test_dashboard_overview_fetch_failure_recovers_without_stop
   — `len(at.tabs) == 5` → 6 (the no-st.stop recovery invariant unchanged; the
   caption-preamble count stays 3 because Research lab embeds its preamble in
   markdown).
5. tests/test_reliability.py::test_dashboard_renders_text_summary_without_exception
   — expected tab list updated to 6; STRENGTHENED with a new assertion that the
   Research lab markdown summary embeds SUMMARY_PREAMBLE and names the paired
   sample. The caption-preamble count stays 4 (Research lab adds no caption).

No assertion was loosened; no pinned tuple, schema or existing figure builder
changed. Full suite after wiring + adaptations: **1381 passed, 1 warning**
(1367 + 14), ZERO regressions. Scoped ruff check + format --check clean on
dashboard.py + the four touched/new test files.
