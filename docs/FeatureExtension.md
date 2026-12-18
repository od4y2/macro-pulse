# Feature Extension Boundary (U16.3)

The minimal shared **result + feature-registration** boundary that lets a new
view (for example a future stock-market feature) register itself without
editing the macro calculation, the navigation core or the database schema.
It is introduced here with exactly one real feature — the Overview — driven
by real served data through one existing real adapter.

## Real paths

| Concern | Path |
| --- | --- |
| Shared result envelope | `src/macropulse/features/result.py` (`FeatureResult`) |
| Explicit registry + descriptor | `src/macropulse/features/registry.py` (`FeatureRegistry`, `FeatureDescriptor`, `KNOWN_CAPABILITIES`) |
| Overview feature (real) | `src/macropulse/features/overview_feature.py` (`load_overview`, `overview_fallback`, `OVERVIEW_DESCRIPTOR`, `build_default_registry`) |
| Public re-exports | `src/macropulse/features/__init__.py` |
| Compact header status (pure) | `src/macropulse/views/header.py` (`overview_status_line`) |
| Pinned pure assembler | `src/macropulse/views/overview.py` (`overview_cards`, `overview_text_summary`) |
| Real adapter | `src/macropulse/views/fetch.py` (`fetch_observations`) → `src/macropulse/views/client.py` (`QueryServiceClient`) |
| Shell wiring | `app/dashboard.py` (`FEATURE_REGISTRY = build_default_registry()`; the Overview tab calls `FEATURE_REGISTRY.get("overview").loader(...)`) |
| Tests | `tests/test_u16_3_features.py`, `tests/test_u16_3_market_adapter.py`, `tests/test_u16_3_overview_layout.py`, `tests/test_u16_3_header.py` |

## Dependency direction (one-way)

```
app/dashboard.py  ──imports──>  macropulse.features  ──>  macropulse.views  ──>  macropulse.briefing
        (Streamlit)                     (PURE)                  (PURE)                 (PURE)
                                           │                      │
                                           └──────┬───────────────┘
                                                  ▼
                                         macropulse.analysis   (PURE, R04/R05)
                                                  │
                                                  ▼
                                  macropulse.metrics / catalog  (PURE)
```

- R05 (A3): the shared research COMPUTATION lives below views in
  `macropulse.analysis.research` (pairing + OLS cores, presets, the unified
  `compute_pair_research` entry) and `macropulse.analysis.aggregation` (the
  named annual-mean kernel). `views.pairing` / `views.regression` /
  `views.annual_comparison` are compatibility + display layers re-exporting
  the analysis objects (identity preserved); `features.research_cases`
  imports computation from analysis and only PRESENTATION helpers from
  views. `analysis` never imports views or features.
- `macropulse.features` is a **pure import**: no Streamlit, no Plotly, no DB
  session and no app code at import (pinned by a fresh-subprocess test). It
  only shapes already-served rows.
- The dashboard imports the boundary; the boundary never imports the
  dashboard. A feature loader is a plain callable over served rows + wire
  metadata, so it is testable as data on isolated synthetic fixtures.
- The boundary adds **no new data logic**: `load_overview` returns values
  byte-equal to the pinned `overview_cards` assembler. Measured-data logic,
  units, periods, vintage, evidence and source are unchanged.

## The shared result

`FeatureResult` carries the foundation-mandated fields: `values` (the shaped
value rows), `units`, `provenance`, `dates`, `warnings` (unavailable series,
named with their reason — never imputed), `exclusions` (indicator ids not
served) and `parameters` (the canonical request: economy, vintage mode, data
version). A result is reproducible and cacheable by its full query; a failed
or paid request is never cached.

R05 (A3 companion) hardened the envelope without changing its public shape:
an optional `computation` field carries the ONE shared `PairResearch`
(sample + fit + facts) behind a research result so charts and summaries
consume the same computation; it is excluded from equality/repr, so every
pre-R05 equality pin holds. The mutable containers are defensively copied at
construction (the envelope never aliases caller-owned lists/dicts); their
public types stay list/dict for caller compatibility. The loader/fallback
descriptor types are narrowed to the caller-compatible `FeatureLoader` /
`FeatureFallback` protocols (`(rows, *args, **kwargs)`), matching the
documented promise that a loader returns a `FeatureResult`.

## Registering a second feature (minimal example)

A future market view registers through the **same** boundary — no edit to
`build_default_registry`, the macro calculation, the navigation core or the
schema is required:

```python
from macropulse.features import (
    FeatureDescriptor, FeatureResult, build_default_registry,
)

def load_market(rows, meta, catalog=None, *, economy=None, **kw):
    # shape REAL served rows into the shared envelope (pure; no Streamlit)
    values = [...]  # value rows with unit/period/provenance per row
    return FeatureResult(
        feature_id="market", values=values, text_summary="...",
        parameters={"economy": economy},
    )

registry = build_default_registry()          # Overview already registered
registry.register(FeatureDescriptor(
    id="market", nav_label="Market", order=1,
    capabilities=frozenset({"headline_cards", "text_summary", "trend_charts"}),
    loader=load_market, fallback=lambda rows, meta, *a, **k: "...",
    widget_namespace="market",               # namespaced widget keys
))
```

The registry **rejects** a duplicate id, an empty/non-string id, and any
capability outside `KNOWN_CAPABILITIES` (an unsupported transform such as
`forecast` or `interpolate` is refused at registration, not silently
rendered). `tests/test_u16_3_market_adapter.py` proves a fictional,
test-only market instrument (two sessions, a non-trading date, an after-close
release, a later revision; **no network**) registers and coexists with the
Overview through this exact path.

## How the Overview is driven by real data

1. The dashboard fetches served rows through the existing real adapter
   `fetch_observations(API_URL, None, economy, vintage_mode="latest")`.
2. It passes them to `FEATURE_REGISTRY.get("overview").loader(rows,
   indicator_by_id, catalog_by_id, economy=..., vintage_mode="latest",
   data_version=DATA_VERSION)`.
3. The loader shapes them via the pinned assembler and returns a
   `FeatureResult`; the dashboard renders `result.values` (the headline
   cards) and `result.text_summary` (the component-free fallback) thin.

The compact header status (`overview_status_line`) reuses the pinned
freshness convention and names providers in human terms — no raw field codes
in the primary reading path.

## Tests

- **Pure import / stable ID / capability** — `test_u16_3_features.py`.
- **Second feature via registration** (test-only market adapter, no network)
  — `test_u16_3_market_adapter.py`.
- **Layout / fallback fixtures** (tiny values, long units, absent prior
  period, mixed dates, unsupported geography, rounded vs full precision,
  negative-zero / float-tail suppression, missing indicator never displaces
  others, component-free Plotly-failure fallback) —
  `test_u16_3_overview_layout.py`.
- **Header status** — `test_u16_3_header.py`.
- **Functional desktop / mobile browser smoke** (fold, clipping, mobile
  first value + period, rounded vs table precision, no extra AI / duplicate
  requests) — `scripts/smoke_browser.js` (`u163-overview-layout` session).

## Permissions

- No production database writes; no paid AI calls; no live market data; no
  network in the boundary or its tests. Adapters use the existing query
  service against the isolated dev / staging data.
- Secrets stay outside the repository (`.env.local`, never committed); the
  boundary reads no credentials.
- Widget keys are namespaced per feature (`widget_namespace`) so two
  features never collide; existing tabs, keys and measured-data logic are
  preserved.

## Licence checklist

- Test fixtures are **fictional / synthetic** and labelled as such; no
  licensed or scraped market data is committed.
- Provider links are built only from canonical templates for the served
  system + code (an unknown system gets its name as text, never an invented
  URL); no third-party trade dress or proprietary font is used.
- No raw logs, database files, private paths or credentials in Git.

## Research-case extension (U16.5)

The same registration discipline now drives the four **one-click research
cases** on the Overview. A case is a real, reproducible economic question that
opens its configured result inline (DESIGN.md: when native routing cannot switch
`st.tabs` safely, render the selected result inline through the same assembler).

| Concern | Path |
| --- | --- |
| Case registry + descriptor | `src/macropulse/features/research_cases.py` (`ResearchCaseRegistry`, `ResearchCaseDescriptor`, `KNOWN_CASE_CAPABILITIES`) |
| Four real case builders | `build_phillips_result`, `build_gdp_result`, `build_rates_result`, `build_vintage_result` |
| Default registration | `build_default_case_registry()` (exactly four, in order) |
| Public re-exports | `src/macropulse/features/__init__.py` |
| Shell wiring | `app/dashboard.py` (`CASE_REGISTRY = build_default_case_registry()`; the Overview renders four cards and `_render_research_case(case_id)` inline) |
| Tests | `tests/test_u16_5_research_cases.py`; browser `u165-research-cases` session |

- **Pure boundary, no new data logic.** `research_cases.py` imports no Streamlit,
  Plotly or DB session at import (pinned by a fresh-subprocess test). Every
  builder reuses the existing pinned engines — R05: `analysis.research.
  compute_pair_research` (Phillips, rates: ONE shared sample + fit, presets
  mapped in ONE place), `indexing.eligible_common_bases` / `indexed_chart_traces`
  (GDP), `annual_comparison` messages (rates warnings), `vintage_archive.
  three_timepoints` / `vintage_marks` + `replay` (policymakers). The builder
  shapes the finding / metadata / evidence envelope AND carries the computation
  on it (`result.computation`); the dashboard chart consumes that **same**
  sample + fit — it never rebuilds the sample, refits, or replicates the
  complete-year filter (the pre-R05 duplicate computation is removed). GDP /
  vintage charts consume the builder-resolved headline parameters (base period,
  period, cutoff) instead of re-deciding them.
- **Shared envelope.** Each builder returns the same `FeatureResult`
  (`values`, `units`, `provenance`, `dates`, `warnings`, `exclusions`,
  `parameters`). `parameters` always carries `sample_period`, `countries`,
  `variables`, `lag`, `source`, `sample_size`; `values[0]` is the headline with a
  case-specific `statistic`. `text_summary` is one short descriptive finding from
  the current data plus a limitation — no preamble, never causal.
- **Explicit descriptors, closed vocabulary.** A descriptor has a stable id,
  title, question, order, required capabilities (a closed
  `KNOWN_CASE_CAPABILITIES` set), default parameters, a plain result builder, a
  component-free fallback and a `widget_namespace` (`research-case-<id>`).
  `register` rejects a duplicate / empty / non-string id and any capability
  outside the vocabulary — an unsupported transform is refused at registration,
  never silently rendered.
- **Registering a fifth case (minimal example).** A new question registers
  through the same path with only its own descriptor + builder — no edit to the
  macro calculation, the navigation core or the schema:

```python
from macropulse.features import ResearchCaseDescriptor, build_default_case_registry

def build_my_case(observations, indicator_by_id, *, params=None):
    ...  # reuse the pinned engines; return a FeatureResult

reg = build_default_case_registry()
reg.register(ResearchCaseDescriptor(
    id="my_case", title="My question", question="...", order=4,
    capabilities=frozenset({"descriptive_finding", "evidence_link", "editable_controls"}),
    default_params={}, builder=build_my_case, fallback=lambda *a, **k: "unavailable",
))
```

  The Overview card grid is dynamic (`CASE_REGISTRY.ordered()`), so a registered
  fifth case appears without a layout edit. A contract test proves the fifth case
  registers by calling `register` alone and leaves the four default results
  byte-unchanged.
- **State isolation.** The active case is one `session_state` key
  (`research-case-active`); every widget key is namespaced per case, so switching
  cases never leaks a stale sample. Reset restores only that case's defaults;
  unrelated custom settings on other tabs are preserved on return.
- **Missing prerequisites are named, never fabricated.** A missing base, short
  sample, incompatible frequencies, a gap at lag, no confirmed release proof or a
  cutoff before the first release yields an explicit warning + a valid alternative
  path; undefined estimates stay `None` and incompatible rates pairs return empty
  values (never a silent resample or a raise into the UI).

## Country-profile extension (U16.6)

The same registration discipline drives a structured **Country Profile** on the
Country view: one dated economic snapshot (output / prices / labour / monetary
conditions / structural), then trends, coverage, definitions and evidence, plus a
peer selector and an action opening a same-basis Comparison. The detailed Country
view (chart, full-history table, freshness table, methodology expander) is preserved.

| Concern | Path |
| --- | --- |
| Profile assembler + adapter + entity-kind registry | `src/macropulse/features/country_profile.py` (`ProfileEntityKindRegistry`, `ProfileEntityKind`, `ProfileSection`, `CountryProfileAdapter`, `KNOWN_PROFILE_CAPABILITIES`) |
| Snapshot / coverage / peer-comparison builders | `build_profile_snapshot`, `build_profile_coverage`, `build_peer_comparison`, `build_country_profile` |
| Default registration | `build_default_profile_registry()` (exactly the real `country` entity kind) |
| Public re-exports | `src/macropulse/features/__init__.py` |
| Shell wiring | `app/dashboard.py` (`PROFILE_REGISTRY = build_default_profile_registry()`; the Country view renders `_render_country_profile(selected_iso3)` + an inline `_render_profile_comparison(...)`) |
| Tests | `tests/test_u16_6_country_profile.py`; browser `u166-country-profiles` session |

- **Pure boundary, no new data logic.** `country_profile.py` imports no Streamlit,
  Plotly or DB session at import (pinned by a fresh-subprocess test). It reuses the
  pinned helpers — `assembly.coverage_counts` / `coverage_state` / `latest_common_period`
  / `common_observed_periods` / `latest_observed_by_country` / `covered_countries`,
  `labels.freshness_summary` / `survey_wave_note`, `naming.display_name` / `unit_display`,
  `overview.source_label` / `source_url`, `theme.country_color`, `annual_comparison` and
  `indexing` for compatible transformations. The assembler shapes the snapshot /
  coverage / comparison envelope; it never recomputes or imputes a value.
- **Economy-specific assumptions live in the adapter.** `CountryProfileAdapter`
  decides the monetary-section rate source (USA → FRED `policy_rate`; other economies →
  BIS `policy_rate_international`, with FEDFUNDS named unavailable), flags the Findex/g20
  **survey waves** (`account_ownership_pct`, `digital_payments_made_pct`) whose prior
  comparable change is the prior WAVE (not the prior calendar year), and guards the
  **cross-currency** `gdp_real_level` (constant local currency) against level comparisons
  and rankings on different dates. No global per-country if-chain in the shell.
- **Shared envelope.** `build_country_profile` returns the same `FeatureResult`
  (`values` = snapshot rows, `parameters` carries economy / as_of / data_version /
  entity_kind / peer / compare_indicator / sections / n_served / n_unavailable,
  `warnings` name stale / missing / unavailable with reasons, `exclusions` name
  unsupported indicators). `build_peer_comparison` returns a comparison at the COMMON
  date only (`latest_common_period`); no common period → an explicit reason + a supported
  alternative indicator (empty values, never fabricated); mixed units and cross-currency
  levels are refused with a named alternative.
- **Registering a second entity kind (minimal example).** A test-only second entity kind
  (e.g. a `peer_bloc` grouping REAL economies) registers through the same path with only
  its own descriptor + resolver — no fake ISO3 code, no edit to `catalog.py` / `scope.py` /
  `COUNTRIES`, the macro calculation, the navigation core or the schema:

```python
from macropulse.features import ProfileEntityKind, build_default_profile_registry

reg = build_default_profile_registry()          # real "country" kind registered
reg.register(ProfileEntityKind(
    id="peer_bloc", label="Peer bloc (test-only)", order=1,
    capabilities=frozenset({"dated_snapshot", "coverage_panel", "peer_comparison"}),
    resolver=lambda token: {"economies": ["USA", "CHN"], "label": "US–China bloc"},
    widget_namespace="country-profile-peer_bloc",
))
```

  A contract test proves the second kind registers by calling `register` alone and leaves
  the real `country` kind byte-unchanged; duplicate / empty / non-string ids and unsupported
  capabilities are rejected at registration.
- **Atomic country change + bounded queries.** The profile reads the one shared country
  selector (`country-view-economy`) and the SAME cached `fetch_observations(API_URL, None,
  economy, vintage_mode="latest")` the detailed view uses (one network fetch per country,
  cache hit on rerun). Changing country recomputes the whole profile from the new economy's
  rows — no previous values under a new name. The peer comparison fetches one indicator
  across countries (the same cached call the Comparison tab uses) only when active.
- **Comparison handoff (no unsafe tab switch).** `st.tabs` cannot be switched programmatically
  (DESIGN.md), so the "Open comparison" action pre-seeds the Comparison tab session_state
  (`comparison-countries` = [economy, peer]; the new init-once `comparison-indicator` key;
  compatible transformation) AND renders the same-basis comparison INLINE through the same
  Comparison engines, in a keyed container (`country-profile-comparison-result`). The
  Comparison tab is consistent when opened manually; no navigation mockup, no paid call.

## Releases-and-timeline extension (U16.7)

`src/macropulse/features/releases_timeline.py` is a PURE module (no I/O, no Streamlit, no
engine imports) that answers "what changed, when it became public, and which observations were
revised" from already-served observation rows. It is additive: the S03 schemas/API/briefing
boundaries and the U10 replay engine are byte-unchanged; the dashboard wires it to the SAME
cached rows (zero extra API requests).

- **Four date kinds, never conflated.** Every event keeps observation period, confirmed
  publication, stored vintage and retrieval time as DISTINCT fields. A release is CONFIRMED only
  when `release_time != retrieval_time` as UTC instants; confirmed publications carry official
  DATE precision and (release-53 convention) equal the stored vintage. Ingestion time is NEVER
  promoted to a publication date; ordering uses confirmed publication when present, else stored
  vintage. Equal-timestamp duplicates dedup to the latest confirmed snapshot; uncertain order /
  source timezone / missing confirmation are marked, never guessed.
- **Three builders.** `build_timeline` (chronological confirmed releases + one revision per
  multi-vintage chain + stored updates + sourced contextual bands), `build_latest_updates`
  (compact Overview feed projecting the latest release panel verbatim), `build_replay_timeline`
  (gates first/revision values at a cutoff; excluded entries reported with reasons). Revisions
  carry the exact latest-minus-first delta in consistent units/precision; repeated ingestion is
  deduped; contextual events never imply causality.
- **No look-ahead.** `build_replay_timeline` and the dashboard's three-cutoff control re-derive
  history == chart == CSV from the SAME rows + selected cutoff each rerun. A retrieval-proxy
  series (release == retrieval) is archive-only and never enters historical replay.
- **Market-specific alignment is isolated.** `align_publication_to_session` models the fictional
  TSTX exchange close (16:00 UTC convention, `MARKET_SESSION_CLOSE_HOUR_UTC`); a session's
  `release_time` is the close-RELEASE stamp AFTER the close, never the close itself. An explicit
  per-session `close_time` overrides the convention — the extension point for a future real
  market kind. Annual macro logic is untouched; a second registered kind leaves `country`
  byte-unchanged (contract-tested).
- **UI.** Overview `overview-latest-updates` feed; Provenance `timeline-list` with event-type /
  date-window filters + reset; `timeline-replay-period` + `timeline-cutoff-mode` three-cutoff
  control. The cutoff radio uses STABLE labels (react-aria tracks selection by option label, so
  period-dependent labels would show no selection after a period switch); the period's cutoff
  dates render on a dedicated markdown line and in the chart title. New sections embed their
  component-free summaries in markdown — the app-wide standalone SUMMARY_PREAMBLE caption count
  stays exactly FOUR.
- **Tests.** `tests/test_u16_7_releases_timeline.py` (Agent B, 89 cases: dedup / timezone /
  boundary / filters / GDPC1 three-cutoff / four date kinds / TSTX alignment / registry second
  kind / purity) + `tests/test_u16_7_timeline_ui.py` (main AppTest, 14 cases: wiring, gating,
  history==chart==CSV, filters/reset, proxy archive-only, feed labeling, count-of-4). Browser
  session `u167-releases-timeline` (staging, desktop+mobile) cross-checks every rendered value
  against an independent full-pagination API reference and the U14 release-evidence pins.

## Unified research engine (R05 — A3 / E2 / E3)

R05 moved the paired-sample + OLS computation BELOW views into
`src/macropulse/analysis/research.py` and the annual-mean kernel into
`src/macropulse/analysis/aggregation.py`, with NO schema change and NO
behavior change to any existing export, caption, widget key or pinned
methodology string.

- **One computation per request (A3).** `compute_pair_research(request, x_obs,
  y_obs)` is the single entry: it validates the frozen `ResearchRequest`,
  applies the explicit annual policy, builds the sample, fits ONCE, and
  returns the frozen `PairResearch` (request, sample, fit, sources,
  aggregation facts, policy facts). `request_from_preset` is the ONE
  parameter-mapping site. The Phillips/rates case builders attach the
  computation to the envelope; the dashboard chart and the Research lab
  consume the same result — no duplicate fitting, no divergent projection.
  `views.pairing` / `views.regression` keep every public name as an
  identity-preserving re-export plus display shaping (CSV/matrix/exclusion
  formatting); `pairing._resolve_latest` still delegates to the R04 shared
  vintage selector.
- **Named annual policies (E2).** The shared kernel exposes
  `partial_observed` (the U07 documented bridge: mean of the OBSERVED members
  of a calendar year, any frequency) and `complete_12` (the U16 common-annual
  basis: all 12 months observed, monthly resolution incl. newer-NULL
  supersession). The lab `policy_rate` preset keeps the partial bridge; the
  rates CASE explicitly requests `complete_12`. Rich facts travel with every
  aggregated year: expected vs observed month counts, constituent periods,
  missing months, vintage/evidence/quality, and `latest_verified_availability`
  = the MAX observed-constituent release time iff ALL are known, else
  `None` + a named reason (never retrieval-substituted; the first month never
  represents the year). Conflicting duplicate months are rejected; exact
  duplicates collapse.
- **Reproducible exports (E3).** `sample_identity` = SHA-256 of the canonical
  JSON of the normalized parameters + ordered full-precision rows — the
  shared ID tying case text, scatter, tables and downloads to ONE sample.
  The lab's new "Download research manifest (JSON)" button
  (`research-lab-manifest-export`, `macropulse-manifest-{x}-{y}.json`) emits a
  deterministic canonical manifest: parameters, ordered row identities +
  values, both indicator IDs, units, sources, transformations, aggregation,
  lag, range, exclusions, fit + windows, aggregation/policy facts, dataset
  revision snapshot, algorithm version, code SHA and the two legacy CSV
  SHA-256 hashes recorded SEPARATELY. Unknown values are null, never
  fabricated. The legacy pairs/regression CSV schemas, filenames and
  precision are byte-unchanged; the manifest reconstructs them exactly.
- **Tests.** `tests/test_r05_research_parity.py` (independent golden fixtures:
  numeric parity, one-fit-per-case, case↔lab reconciliation, policy naming +
  availability, manifest canonicalization/reconstruction/tamper-evidence,
  re-export identity/signature pins, envelope defensive copy, purity).
  Browser sessions `u07-research-lab`, `u08-regression`, `u165-research-cases`
  re-verify the unchanged harness pins plus the additive manifest export.

## R09 · Reproduce the synthetic cross-asset example

Run `python -m pytest -q tests/test_r09_point_in_time.py` from a checkout with the development dependencies and src import path. All values below are synthetic. No database, provider, API endpoint or UI entry is required.

1. Call `register()` in `tests/r09_market_fixture.py`. It adds the r09-market loader and text fallback to a fresh FeatureRegistry and r09-split to a fresh TimelineEventKindRegistry. Resolve eq-a and eq-b separately. Fresh default registries still contain only their production descriptors.
2. Use the four labeled dictionary rows in `test_same_country_same_symbol_distinct_identities_and_real_registries`. Pass them to the loader with cutoff 2026-03-09. Read px-a 100 and px-b 73 USD/share, fixing 1.25 USD/EUR and growth 0 percent. The reciprocal is 0.8 EUR/USD. Zero growth stays in the result. No currency conversion or regression is implied.
3. Use observed 2026-03-09 and cutoff 2026-03-10 to inspect a historical correction. Omitting observed instead requests March 10 itself. Missing legs remain explicit exclusions. Compare the text fallback with the structured result under the same arguments.
4. For a split, call adjusted with the raw price and a separate action. On March 9 the pre-split 100 is unchanged. After the announced 2-for-1 event becomes effective on March 10, its comparable value is 50. The new raw 50 and the unrelated listing remain unchanged.

The fixture deliberately covers a few served sessions, one action and one fixing convention. It does not define a general security master, a market data feed, a tradable event-study signal or a holiday service. See [the architecture boundary](Architecture.md#r09--synthetic-asset-identity-and-information-sets).
