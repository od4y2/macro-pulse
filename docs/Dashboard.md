# Dashboard (S14–S18, U04–U05)

Version 0.1.8 obtains a dataset revision from the health check on each rerun. All cached reads include this revision and all paginated queries use the corresponding pin. A stale pin requires a fresh read. When using an older service that supplies no revision, the dashboard labels the data as unpinned and disables exports and generation. The public endpoint generates free templates.


The Streamlit dashboard opens on an **Overview** entry point (U04) and
serves three data views over the S13 query service: country, comparison,
and provenance. All data shaping lives in tested,
pure functions (`src/macropulse/views/assembly.py`, and the Overview
headline cards in `src/macropulse/views/overview.py`); presentation labels
(freshness, badges, captions) in `src/macropulse/views/labels.py`; the
S18 visual language (design tokens, focus-and-context, episode overlays)
in `src/macropulse/views/theme.py` and
`src/macropulse/views/annotations.py`; all fetching lives in the typed
client (`src/macropulse/views/client.py`); the Streamlit script itself is
a thin rendering layer.

## Run

The dashboard consumes the query service over HTTP (per the architecture
data flow: connectors → store → FastAPI service → dashboard). Start the
service first, then the dashboard (repo root):

```bash
# terminal 1 - the query service
PYTHONPATH=src .venv/bin/python -m uvicorn macropulse.api.main:app --port 8000

# terminal 2 - the dashboard
PYTHONPATH=src .venv/bin/streamlit run app/dashboard.py
```

`PYTHONPATH=src` is required until the `.venv` hidden-flag defect is
repaired in E01. The service URL defaults to
`http://127.0.0.1:8000` and can be overridden with the
`MACROPULSE_API_URL` environment variable.

## Overview and navigation (U04)

**Overview is the first tab and the entry point.** It shows the four
verified headline series for one economy — real GDP growth, consumer
price inflation, unemployment rate, short-term policy rate — as cards
built by the pure view-model `src/macropulse/views/overview.py`
(no streamlit/plotly import, pinned by tests):

- **Economy selector** (key `overview-economy`, distinct from the Country
  view's widget): defaults to USA when registered — the only economy the
  catalog covers for all four series (`policy_rate` is USA-only, FRED
  FEDFUNDS) — else the first registered economy. One cached latest-vintage
  fetch serves all four cards; a fetch failure renders the bounded
  recovery path (error + readable message + one user-initiated retry)
  **without** stopping the other tabs.
- **Each available card** shows the latest *observed* value (a NULL tail
  row never wins), rounded for display (2 decimals, ROUND_HALF_UP; full
  precision stays in the Country view table), with period, unit,
  frequency, vintage, evidence label, quality badge, and a provider
  source link built only from the served `source.system` + `source.code`
  via canonical templates (World Bank indicator page / FRED series page;
  an unknown system is named as text, never an invented URL).
- **Previous change** is shown only when a valued prior period is exactly
  one frequency step before the latest (the briefing change-claim rule —
  never across a gap). Rate differences are **percentage points**:
  4.1 − 3.9 renders `+0.2 pp` (exact `Decimal(repr(...))` subtraction).
  Zero is `0 pp`; a nonzero difference that rounds to zero keeps the
  `<0.01` honesty. Direction, change and prior period live in a caption —
  no `st.metric` delta arrow.
- **Unavailable series are explicit cards** ("Unavailable" + the reason:
  not registered / no observations served for this economy, with the
  catalog coverage note / all served periods missing, newest period and
  recorded reason named). Never a placeholder figure, never zero-filled.
- **Ten-year trends**: one small-multiple line chart per available card,
  opening on a ten-year window ending at the latest observed period
  (clamped to the observed span when shorter). The window is a *view
  default* (U03): the trace keeps every served period, gaps stay gaps,
  isolated points keep markers, and episode-band citations follow the
  rendered range.
- A component-free **text summary renders before** the metrics/charts
  (U02 rule), so the headline numbers survive a rich-component failure.
  The first view needs no API key and makes no AI request.

**Navigation groups, old state preserved.** A one-line group map above
the tab bar names where each tool lives: **Explore** → Country view ·
Comparison view, **Research** → Provenance view, **Briefing** → AI
briefing, **Methodology** → Labels legend + each view's methodology
expander. The Overview repeats the map as "Where to go next", including
the route to the existing briefing. Only an explicit click requests a document.
The four original tabs keep their exact labels, widget keys and state;
Streamlit tabs are clicked, not linked, so the routes are honest guidance
text. The sidebar keeps the service-status line and the as-of date; the
localhost URL, data version and cache TTL moved out of the public sidebar
into a collapsed **Developer diagnostics** expander at the page foot.

## The three views

### Country view
The current picture of one country: latest-vintage observations for the
selected indicators with every provenance field visible (unit, frequency,
vintage, evidence label, quality grade, source system + code + role,
release/retrieval times, missing reason). A line chart is shown when
exactly one indicator (one unit) is selected — several indicators with
different units never share a chart axis, because a shared axis would
mislead; the table is shown instead.

**Survey-wave series are visible, not blank.** For an indicator whose
observed points are isolated — every grid neighbour a recorded gap (the
Global Findex shape: five survey years, e.g. 2011/2014/2017/2021/2024,
the years between source-confirmed empty) — a line-only trace with
`connectgaps=False` would draw *nothing at all*. An observed point both
of whose neighbours are missing therefore also renders as an explicit
marker in the series color (`isolated_point_indices`, pure and tested):
the actual survey years stand out, the gaps around them stay gaps, and
nothing is interpolated or zero-filled. A **missingness note** under the
chart separates the two kinds of absence: periods the source itself
reports no value for (named with their `missing_reason` — non-survey
years of a survey series, *not* retrieval omissions) vs. grid periods
with no record at all (*expected but missing* — a retrieval/recording
gap). Observed periods are listed by name when there are ≤10 of them,
counted otherwise.

### Comparison view
One indicator across selected countries, in **three chart views** over
one stable selection (U05): **Line**, **Common-period bar** and
**Country-by-time heatmap** (radio key `comparison-view`). Every selected
country wears its fixed entity hue and a legend entry on the line chart
(the 2026-11-01 fix: uniform context grey made non-focus countries
unreadable); the **focus country** adds a heavier line and a direct end
label (Line view only). The periods × countries matrix and per-country
coverage counts (observed / missing / total periods, first and last
observed) render under EVERY view, byte-identical across views. The
matrix names missing cells — never blank, zero, or interpolated; the
analytical line leaves gaps (`connectgaps=False`) rather than drawing
lines through missing periods, with markers on isolated observed points
and the missingness note exactly as in the country view. The optional
**Connect All Observations** display mode adds labeled visual-only
dashed bridges between genuine observed endpoints (see *Chart display
modes* below) — never a data change; bar and heatmap are excluded chart
types (no display modes, no episode bands). The coverage counts split
`missing` into `source_no_data` (a row exists with a NULL value — the
provider was asked and reported nothing) and `no_record` (the grid has
the period but the country has no row at all); the split always sums
back to `missing`.

#### Comparison controls and chart views (U05)
- **Default selection**: at most three covered economies, first in
  registration order (an economy is covered when it has ≥1 observed
  value for the indicator). The selection is a stable-key multiselect
  (`comparison-countries`) that persists across indicator AND view
  changes; custom selection stays fully available.
- **Presets** (documented buttons): `Default (3 covered)`, `US–China`
  (available whenever both are registered — coverage not required),
  `All covered`. Each press sets the selection and reruns; a caption
  documents the default rule and every preset's membership.
- **Line**: the U03/U04.1 behavior unchanged (observed-span default
  window, stable-key full-history toggle, display modes, episode bands).
- **Common-period bar**: one bar per country at the LATEST period
  observed for EVERY selected country — no dates mixed; the caption
  names that period. Countries not observed there are excluded and
  named, never drawn as zero. When no period is common, an explicit
  recovery message names each country's last observed period and the
  ways out (Line/heatmap, deselect uncovered, another indicator, or the
  latest-available mode). The optional **latest-available** checkbox
  (bar view only, default off) instead draws each country's OWN latest
  observed period with the date printed on every bar and the exact
  disclosure note — explicitly not a common-period comparison.
- **Country-by-time heatmap**: rows = countries, columns = every served
  period; colored cells are observed values (hover carries value +
  vintage/evidence/quality), blank cells are missing — never zero (a
  real 0.0 is colored). The sequential scale is built from the validated
  theme tokens and starts at the lightest TINTED token so a low observed
  value never looks like a blank cell; the unit lives on the colorbar.
  The matrix table below is the text equivalent; a grid-span caption
  discloses first/last served period.
- **Guards**: empty selection and row-less selections get explicit
  recovery messages (presets / covered countries / another indicator);
  mixed units name the served units and render tables only — no shared
  axis or color scale, nothing converted.
- **Accessible text equivalents**: a component-free plain-text summary
  renders BEFORE the chart in every view (bar lines carry value + period
  + unit; the heatmap summary carries counts), so the numbers survive a
  chart-bundle failure (U02).
- **Overview reuse**: a collapsed "Country-by-time heatmaps" expander on
  Overview shows one heatmap per available headline card for the
  selected economy (2×2 grid), built from the already-fetched rows —
  zero extra API requests; unavailable series get no heatmap.
- Switching views or the latest-available flag costs ZERO extra API
  requests (neither is a fetch cache-key dimension; request-counter
  tested).

### Provenance view
Revision transparency (RQ4): every stored vintage for one country +
indicator, sorted by period then vintage, with the newest vintage per
period flagged. Superseded vintages stay visible next to what replaced
them — nothing is overwritten.

## Chart display modes (U04.1)

A global sidebar selector **Chart Display Mode** (stable widget key
`chart-display-mode`) chooses how every exploration time-series chart
draws missing intervals. It is a **view preference only**: changing it
issues no API request (the mode is not a cache-key dimension), and
tables, CSV/JSON exports, observation arrays, NULLs, missingness
classifications, quality labels, transformations, statistical
calculations and source/vintage metadata are untouched. The choice
persists across reruns, tab navigation and country/indicator changes.

Three modes (vocabulary in `src/macropulse/views/charts.py`:
`DISPLAY_MODES`, `DISPLAY_MODE_LABELS`, `CONNECT_ALL_NOTE`,
`display_mode_for_label`; an unknown key or label raises):

1. **Observed Points** — markers only, no lines. One trace per country
   carrying the full served grid (missing periods stay `None`), with
   full hover provenance and entity colors/symbols.
2. **Continuous Segments** (default) — exactly the verified U04
   behavior: the analytical line (`connectgaps=False`) joins only
   consecutive observed periods (`assembly.connected_observed_pairs`),
   and isolated observed points keep explicit markers.
3. **Connect All Observations** — the default-mode traces stay exactly
   unchanged, plus separate thin **dashed visual-only bridges** between
   genuine observed endpoints across missing intervals
   (`assembly.bridge_pairs`: consecutive observed index pairs separated
   by at least one missing period). A bridge never interpolates, never
   replaces a NULL, never extends beyond the first/last observation,
   carries no hover (`hoverinfo="skip"`) and no legend entry — identity
   stays with the analytical line, so legend and tooltips are never
   duplicated. Bridges wear the series color at the theme tokens
   `BRIDGE_WIDTH` / `BRIDGE_DASH`.

While Connect All Observations is active, this exact note renders in
the sidebar and under every affected chart:

> Dashed lines connect available observations for visual reference only. Missing values remain unobserved and are excluded from calculations.

**Scope.** The selector applies to all four Overview ten-year trends,
the Country chart and the Comparison chart; future indexed/historical
time-series views inherit it. Scatter, regression, heatmap, bar and
revision-bar visualizations are excluded. The briefing tab's small
multiples deliberately keep the default analytical rendering.

**Policy revision.** The no-bridging rule remains the *analytical*
default — every calculation still sees only genuine observations with
missing periods excluded. Connect All Observations is an optional,
labeled, user-controlled *visual* exception (the earlier opt-in
connector of 2026-11-01 was withdrawn 2026-11-02 because it bridged
gaps while claiming missing intervals stay disconnected; U04.1
authorizes the exception explicitly and keeps it out of every data
path — see `docs/decisions.md`).

**Real-data example.** BRA `account_ownership_pct` (five survey waves
2011/2014/2017/2021/2024 inside a 66-period 1960–2025 grid, 61
source-confirmed gaps): Observed Points draws 5 markers and no
segments; Continuous Segments draws 5 markers and no bridges; Connect
All Observations draws 5 markers plus exactly 4 dashed bridges. MEX's
bridges end at 2022 (its wave year), not 2021. Dense annual GDP has no
bridges in any mode; full-history keeps bridges inside the observed
span (leading/trailing NULLs are never bridged).

## Labels (S15)

The label layer (`src/macropulse/views/labels.py`, pure and tested)
answers "what am I looking at, how old is it, and how far can I trust
it":

- **Labels legend** (main-column expander above the tabs): the quality-badge vocabulary
  with each grade's S07 meaning (including why `preliminary` and
  `estimated` are reserved), the freshness convention and its threshold,
  and the five evidence labels with their true origins — `cached` is
  honestly marked "reserved: the S17 refresh layer stores real data or
  records failure; no cached rows are emitted" (the layer exists as of
  S17 and still emits nothing labelled `cached`; verified again when the
  legend was reworded).
- **Freshness** is computed, not stored: a sidebar **as-of date**
  (default today UTC) is the only clock read; every state derives from
  it arithmetically — age from the last *observed* period to the
  as-of date, in frequency steps (monthly = 1, quarterly = 3, annual =
  12). `current` below 2 steps, `lagging` at 2+ steps, `no_data` when
  nothing is observed. It is arithmetic on observation dates, not a
  claim about scheduled releases (the release calendar is unpopulated
  by S07 decision, so no expected-release is invented). Negative ages
  (as-of before the last observed period) are shown, not clamped.
  A per-indicator freshness table sits in the country view; the
  comparison view merges freshness states onto the coverage counts
  (a country with no data for the indicator reads `no_data`, never a
  guessed age).
- **Quality badges decorate, never replace**: the grade word always
  travels with its symbol (`● official`, `◌ ungraded`, `↻ revised`,
  `⚠ flagged`, …) in the country and provenance tables; a grade outside
  the closed vocabulary renders `unknown(<grade>)` — visible, never
  silently remapped.
- **Chart captions** state only what the chart shows — economies,
  periods, evidence labels, vintage range, and missing-point count are
  all computed from the observations actually rendered.
- **Missingness note** (`missingness_note`, pure and tested): under
  every chart, a second caption separates *source-confirmed gaps* (rows
  with NULL values, named with their recorded `missing_reason` — e.g.
  the non-survey years of a survey series; retrieval happened, the
  source itself has no value) from *unrecorded grid periods* (no row at
  all where the shared grid expects one — expected but missing). It
  lists the observed periods by name when few (survey waves) and always
  ends with "Nothing is interpolated or zero-filled." Absent when
  nothing is missing.
- **Provenance on hover**: chart points show value, vintage, evidence
  label, and quality grade in the tooltip, at full precision — tooltips
  match the tables.
- **Indicator methodology and limitations** (country-view expander):
  unit, frequency, seasonal adjustment, fallback status, primary and
  fallback sources, comparability notes, and limitations read from the
  code-level S02 catalog (the same source the S13 methodology
  endpoints read formulas from — static methodology from code, dynamic
  data from the API; the pinned API contract stays unchanged). An
  indicator absent from the catalog renders an explicit
  "no catalog entry" line.

## Visual language (S18)

An editorial look-and-feel, referenced from the Financial Times's modern
presentation (adopted: serif headline type, hairline grid, recessive
non-data ink, generous whitespace, direct labels; NOT adopted: the
newsroom palette and dark mode). Light mode is **pinned** in
`.streamlit/config.toml` — the palette is validated against the light
surface and an automatic dark flip would invalidate it. One mode,
rendered right.

- **Design tokens** (`src/macropulse/views/theme.py`, pure and tested):
  an entity-fixed ten-hue palette covering exactly the S01 panel. Color
  follows the **entity, never its rank** — switching the focus country
  repaints nothing; the new focus keeps its own hue and the old focus
  falls back to context grey. An unknown country raises rather than
  defaulting to a hue (identity is never fabricated). The palette is
  validator-run (`evidence/S18/palette-validation.txt`); the floor-band
  WARNs are legal only under the relief rule — every chart ships
  secondary encoding (direct label + legend + the matrix table view)
  and at most one colored line renders at a time.
- **Focus-and-context**: the focus series wears its entity hue at focus
  width and is the only legend entry; context series wear grey at a
  lighter width with no legend entry. A direct label names the focus
  series at its last *observed* point — a gap at the tail is never
  labeled.
- **Documented episode bands**
  (`src/macropulse/case_study/macro_episodes.py` +
  `src/macropulse/views/annotations.py`): validated registry entries —
  citation is a constructor rule, the evidence label is always
  `external` (an episode is a document about an event, never an API
  observation), and the URL is live-verified. The 2020 WHO pandemic
  window renders as a wash drawn *below* the lines, clipped to the
  rendered range, with a callout anchored inside the band (a window
  under 1% of the rendered range gets the wash but no callout). The
  caption carries the full citation and states the band is *drawn as
  observed*; a causal-wording filter runs at render time, so no
  caption can claim the event caused the values.

## Failure and empty states

- Service unreachable / degraded → an error with the exact command to
  start the service; no data is shown or invented.
- Empty database → an explicit "no countries/indicators registered yet"
  message; nothing is inferred.
- No observations for a selection → an explicit empty-state message.
- Values are rendered exactly as served (no rounding); missing values
  render as `missing (<reason>)`.

## Caching

Fetches are cached for 60 s (`st.cache_data`) keyed by the API URL and
query parameters, so widget interactions do not re-hit the service.
Caching never masks an error: the first failed call raises and renders
the error state.

## Verification

- `tests/test_views.py` (38 tests): the client is exercised against
  `httpx.MockTransport` (pagination until the announced total, filter
  pass-through, HTTP/transport errors wrapped as `QueryServiceError`,
  refusal of over-delivery) and the assembly functions are tested as
  pure data transformations (missing marking, vintage-chain flagging,
  gap preservation, coverage counting with the `source_no_data` /
  `no_record` split summing to `missing`, isolated-point detection for
  survey-wave series — all-isolated, dense, edge, single-gap, run
  interior, empty inputs).
- `tests/test_labels.py` (29 tests): badge vocabulary coverage and
  unknown-grade visibility; freshness boundary arithmetic (exactly 2
  steps → lagging, 1.92 → current; quarterly boundaries), observed-only
  measurement, grouping, negative ages not clamped, unknown frequency
  rejected; coverage/freshness merge with `no_data` defaults; chart
  captions (normal, singular, vintage range, missing clause, empty);
  the missingness note (survey years listed and source gaps named with
  their reason, unrecorded grid periods flagged as expected-but-missing,
  count-not-list above 10 observed periods, `None` when nothing is
  missing, reason-less NULL still a source gap, no zero-fill);
  per-point hover provenance parallel to the rendered points.
- `evidence/S14/live-demo-output.txt`: the real dashboard script run
  against the live service via Streamlit's AppTest harness — all three
  views rendering real (evidence_label=real) World Bank data with full
  provenance, view switches, and the empty state.
- `evidence/S15/live-demo-output.txt`: the same harness exercising the
  labels layer — freshness tables, merged coverage+freshness, badges,
  chart captions, limitations from the catalog, and the computed-label
  proof (moving the as-of date to 2028-01-01 flips every comparison
  state from `current` to `lagging`).
- `tests/test_overview.py` (46 tests, U04): the Overview view-model on
  isolated synthetic fixtures — the acceptance change 4.1 − 3.9 →
  `+0.2 pp` across the percent-family units, latest-observed selection
  (NULL tail never wins), the consecutive-prior rule (gap, missing prior,
  day mismatch, single observation, unknown frequency), provider source
  links (never invented), the ten-year window (clamp, Feb-29, invalid
  years), card states (missing rate with the real catalog coverage note,
  different latest periods, unregistered, all-missing) and the text
  summary; plus headless AppTest wiring — Overview first and USA-default,
  summary before metrics, economy switch, original-tab keys/state
  preserved, diagnostics out of the sidebar, fetch-failure recovery
  without `st.stop`. Narrow layout and return-from-each-tab navigation
  are exercised against the running app by `scripts/smoke_browser.js`
  (u04-overview session, `evidence/U04/browser/`).
- `tests/test_display_modes.py` (52 tests, U04.1): the pure
  `bridge_pairs` endpoint arithmetic (dense, sparse survey, consecutive
  missing, leading/trailing NULLs, single observation, all-missing,
  empty; the partition invariant with `connected_observed_pairs`),
  the mode vocabulary (unknown key/label raises), default-mode figure
  identity (`to_plotly_json` equality with the pre-U04.1 builder),
  Observed Points structure (full grid incl. `None`, markers only),
  Connect All structure (bridges join only genuine observed endpoints,
  `hoverinfo="skip"`, no legend duplication, series colors, layout and
  episode overlays identical across modes), the BRA five-wave
  acceptance (5 markers; mode 3 adds exactly 4 bridges), and 9 headless
  AppTest wiring tests (selector default, switching, persistence across
  full-history/country/indicator/tab changes, table CSV identity across
  modes, zero extra API requests on a mode switch). The running-app
  browser session `u041-display-modes` (`scripts/smoke_browser.js`,
  `evidence/U04.1/browser/`) verifies per-mode per-chart API identity
  on the four Overview charts, Country (BRA/CHN) and the ten-country
  Comparison, coverage-caption identity, mobile sidebar flows and
  restore-default.
- `tests/test_theme.py` (14), `tests/test_macro_episodes.py` (15),
  `tests/test_annotations.py` (19): the token layer (panel-exact palette,
  unknown-country rejection, focus/context styling, serif-left one-axis
  layout, last-observed-point labels), the episode registry
  (citation-mandatory construction, closed kinds, window arithmetic,
  registry uniqueness), and the overlay builders (causal-wording
  filter, range filtering, band/callout specs, narrow-band rule,
  clipping, application to real figures, full-citation captions).
- `evidence/S18/live-demo-output.txt` (DEMO PASSED, exit 0): the full
  six-leg chain on a disposable database — live ingest through the
  refresh CLI, gate + standardization, the service with a served-vs-
  stored byte-check, the AppTest-driven dashboard asserting the S18
  visual language on the served figure JSON (including the USA→CHN
  focus switch), the S16 briefing, and the historical case (2020 panel
  values beside the documented WHO window).

## Upgrade views (U06–U12)

Appended by U12 (append-only; the S14–S18 and U04/U04.1/U05 sections
above are unchanged). Capabilities added after the S14–S18 baseline,
all as pure, tested view modules over the UNCHANGED S03-pinned query
service (whole API layer 0 diff across U06–U11). Tab bar order is now
Overview · Country view · Comparison view · Research lab · Provenance
view · AI briefing (the Research lab tab is inserted after Comparison
view, before Provenance view; the original tabs keep their exact
labels, keys and state). Per-unit contracts, test results and browser
evidence: `evidence/U06/` … `evidence/U12/`; decisions:
`docs/decisions.md`; operator guide: `docs/OpsRunbook.md`; release
summary: `docs/ReleaseNotes.md`.

- **Indexed comparison (U06, `src/macropulse/views/indexing.py`)** — a
  Raw values / Indexed (base = 100) VALUE MODE within the Line view
  (not a fourth comparison view). Eligibility is a closed
  catalog-anchored registry (growth rates, labor-market rates and the
  policy rate excluded); ONE common base = the earliest common observed
  period where every selected country is strictly positive, with every
  eligible alternative offered. I(t) = 100 × X(t) / X(base) at full
  precision; I(base) = 100.0 exactly by definition; missing stays None;
  the raw matrix renders byte-identically and a labeled long-format CSV
  export carries raw + indexed + base + provenance per row.
  Evidence: `evidence/U06/test-results.md`.
- **Research lab / pairing (U07, `src/macropulse/views/pairing.py`)** —
  the new Research lab tab: an auditable paired sample + markers-only
  scatter. Pairing is on EXACT calendar keys (lag via the S08
  `transforms._shift_months` primitive, never row index), transforms
  before pairing, max-vintage resolution before aggregation;
  incompatible frequencies pair only via the documented annual-mean
  bridge (contributor count disclosed, quality "ungraded"); a closed
  7-reason exclusion vocabulary names every dropped candidate.
  Acceptance: visible scatter points == pairs-table rows == exported
  CSV rows (21-column header). No regression / fit line / causal claim
  here. Evidence: `evidence/U07/test-results.md`.
- **Regression / period comparison (U08,
  `src/macropulse/views/regression.py`)** — consumes the U07 paired
  sample UNCHANGED: OLS with intercept, Pearson r, R², n and a labeled
  95% Student-t slope interval (self-contained incomplete-beta t
  quantile; no scipy). A closed `FIT_STATUSES` vocabulary labels
  degenerate samples; undefined estimates are None, never fabricated.
  The fitted line is an additive trace (the scatter stays markers-only).
  Editable 1990–2007 / 2008–2019 / 2020–latest windows report ACTUAL
  coverage. Descriptive association only — no causal claim, no
  significance inferred from slope differences. Evidence:
  `evidence/U08/test-results.md`.
- **Revision explorer (U09, `src/macropulse/views/revisions.py`)** — a
  Provenance-tab extension over the already-fetched all-vintage rows
  (zero extra API requests). Chains group by (country, indicator, unit,
  observation period), ordered by the verified vintage date; FIRST
  STORED is labeled separately from confirmed first release (the
  release calendar is unpopulated; `release_time` is a retrieval
  proxy). Latest-minus-earliest in exact Decimal arithmetic (pp for
  rates); a single vintage is UNAVAILABLE, never zero; identical
  repeats are a genuine 0; conflicting timestamps are flagged, never
  used to reorder. `revision_bar` is an excluded chart type (no display
  modes, no episode bands). Evidence: `evidence/U09/test-results.md`.
- **Historical replay / releases (U10,
  `src/macropulse/views/replay.py`)** — the Provenance "Historical
  replay" panel + the Overview "Latest releases" panel. Four distinct
  dates stay separate: observation period, confirmed public release,
  ingestion/retrieval time, stored vintage. Selection is by CONFIRMED
  PUBLIC RELEASE only (`release_time != retrieval_time`; equal means an
  ingestion proxy → excluded AND reported) at a UTC-day inclusive
  cutoff, separate from the freshness as-of date — look-ahead can never
  be created. Archive states available / incomplete / unavailable;
  replay context travels in tables, charts, exports and cache keys.
  Evidence: `evidence/U10/test-results.md`.
- **Evidence-linked AI briefing (U11,
  `src/macropulse/views/briefing_view.py`)** — a PURE presentation layer
  over the UNCHANGED S16 briefing engine (byte-unchanged, its 140 tests
  green). Presents only `evidence_label=="real"` observations cited by
  VALIDATED claims, with period/source/vintage/calculation per claim;
  conflicting signals are a model-free descriptive direction reading
  (divergent = opposite, aligned = same) across compatible windows
  only; the methodology audit records rejected claims without
  presenting them; output is invalidated when its context changes
  (stale warning + preview hidden). The Overview preview is a READ-ONLY
  match of an existing matching verified briefing; ONE explicit
  Generate action triggers at most one request — navigation and
  preview issue ZERO paid calls. Evidence:
  `evidence/U11/test-results.md`.
- **Integration + rollback rehearsal (U12)** — a VERIFICATION unit, no
  new feature: end-to-end integration tests
  (`tests/test_integration_journey.py`), a non-destructive
  detached-worktree rollback rehearsal at the U11 checkpoint, remote
  checkpoint re-verification, this operator-facing documentation and
  the evidence audit. Evidence: `evidence/U12/` (contract, baseline,
  remote-tags, rehearsal and test results, post-push receipt).
