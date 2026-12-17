# U16.5 · One Click Research Cases — design contract (sanitized)

## Prior state (verified)
- HEAD == origin/innovationlab-upgrade == b284ef8299f66cd83ef8590e848063b2ef304862 (U16.4-fix01).
- U16.4 tag a61181b preserved; U16.4-fix01 tag object 77d5aa9 peeled b284ef8; 22 tags unmoved.
- origin/main 0d2fbbe unchanged. No existing U16.5 work (no tag, no evidence, no research_case refs).
- Last human-accepted recovery target: 2be1493 (U16.3).

## Objective
Launch four real, reproducible economic questions directly from Overview, each in
one deliberate action, reusing the existing pure analysis engines (no new data logic).

## Architecture decision (DESIGN.md line 11)
Streamlit `st.tabs` has no safe public API to programmatically switch the active tab.
Per DESIGN.md: "If native routing cannot change active tabs safely, render the selected
result inline using the same assembler." Therefore the four Overview cards render the
configured case result INLINE on Overview through the SAME pure engines the Research lab
uses. The six tabs (Overview, Country, Comparison, Research lab, Provenance, AI briefing)
and all existing keys/display modes are preserved. No navigation mockup, no hidden paid call.

## New pure boundary (foundation skill)
`src/macropulse/features/research_cases.py` (PURE: no streamlit/plotly/DB import at import,
pinned by a fresh-subprocess test), paralleling `features/registry.py`:
- `ResearchCaseDescriptor`: stable id, title, question, order, required capabilities
  (closed vocabulary), default parameters, result builder (plain callable over served rows),
  component-free fallback, widget_namespace.
- `ResearchCaseRegistry`: explicit ordered registration; rejects duplicate id, empty/non-string
  id, and any capability outside `KNOWN_CASE_CAPABILITIES` (unsupported transform refused at
  registration, never silently rendered).
- Each builder returns the shared `FeatureResult` envelope (values, units, provenance, dates,
  warnings, exclusions, parameters) — reuse, never a second source of truth.
- `build_default_case_registry()` registers exactly the four real cases. A test-only FIFTH
  case registers through the same path with only its own descriptor + builder (no edit to the
  macro calculation, navigation core or schema) — proven by a contract test.

## The four cases + survey-confirmed engine anchors (views = src/macropulse/views)
1. `phillips_curve` — USA annual unemployment X vs CPI inflation Y, lag 0, common observed
   years; scatter + OLS fitted slope with 95% Student-t CI. Do NOT assume a negative sign;
   association descriptive, never causal.
   - pairing.py:373 `build_pair_sample(x_obs, y_obs, *, x_indicator, y_indicator, mode,
     lag_steps, x_transform, y_transform, date_range=None, aggregation=None, country_order=None)
     -> PairSample` (points/exclusions/matched_y_periods). preset "phillips" (:736,
     preset_for_key :805) = unemployment_rate × cpi_inflation, level/level, lag 0.
   - regression.py:341 `fit_sample(sample) -> RegressionFit` (slope, slope_ci_low/high 95%
     Student-t; CI None unless status "ok", n>=3); :252 fit_ols; :348 fitted_line.
   - charts.py:595 scatter_chart + :704 add_fit_line (dashboard research-lab wiring :2243-2254).
2. `us_china_gdp` — World Bank NY.GDP.MKTP.KN constant local-currency levels, common valid
   base year = 100; proportional change ONLY. Never compare country sizes or index growth rates.
   - indexing.py:200 `eligible_common_bases(obs, country_order)`; :266 `indexed_chart_traces(obs,
     order, base_period)` (:229 indexed_series). Guard :156 ValueError unless every selected
     country observed strictly >0 at base; I(base)=100.0 exact.
   - gdp_levels.py:68 gdp_level_coverage_rows; :134 gdp_indexed_sample_csv; id "gdp_real_level"
     :44; relative-growth-only note :56.
3. `rates_inflation` — monthly US policy rate vs annual inflation; complete calendar-year means,
   clearly labeled one-year lag (X(t-1), Y(t)); allow lag 0; explain endogeneity; REJECT
   incompatible pairs rather than silently resampling.
   - build_pair_sample(lag_steps=1, aggregation="annual_mean") (preset "policy_rate").
   - annual_comparison.py:130 `complete_year_means(rows, order)` (all 12 months observed,
     monthly-only :77); :160 common_complete_years; :225 annual_incompatible_coverage;
     :261 no_common_annual_message.
   - international_rates.py:526 rate_coverage_rows; :491 convention_warning; :603 definition_note
     (BIS US != FRED policy_rate).
4. `policymakers_knew` — confirmed GDPC1 publication evidence, one revised quarter; first known
   release vs later revision side by side with a selectable cutoff; respect unknown dates, never
   look ahead. GDPC1 id = "gdp_real_level_usa"; needs ALL-vintage raw rows.
   - replay.py:320 `replay_at_cutoff(obs, cutoff, confirmed_releases=None)`; :186
     confirmed_release_index (release_time != retrieval_time); no_confirmed_release/after_cutoff
     excluded, inclusive UTC cutoff, no look-ahead.
   - vintage_archive.py:474 `three_timepoints(obs, country_iso3, indicator_id, unit, period)
     -> ThreePointComparison` (:130 first vs revision value, delta, verified); :300
     archive_at_cutoff; :399 vintage_marks; :595 release_evidence_rows.
   - revisions.py:145 build_revision_chains; single_vintage -> delta None (:49).
   - Provenance tab wiring: replay :2611, three_timepoints :2737, archive_at_cutoff :2780.

## Fixed module interface (main defines; Agent A owns the file; B tests against it)
`src/macropulse/features/research_cases.py` (PURE; fresh-subprocess purity pinned):
- `KNOWN_CASE_CAPABILITIES = frozenset({"scatter_fit","indexed_paths","annual_means_lag",
  "vintage_replay","descriptive_finding","evidence_link","editable_controls"})`.
- `@dataclass(frozen=True) ResearchCaseDescriptor`: id, title, question, order,
  capabilities:frozenset[str], default_params:dict, builder:Callable[...,FeatureResult],
  fallback:Callable[...,str], widget_namespace:str (= "research-case-<id>").
- `ResearchCaseRegistry`: register (ValueError on duplicate/empty/non-string id or capability
  outside KNOWN_CASE_CAPABILITIES), get, has, ids, ordered, __len__.
- Uniform builder signature: `builder(observations, indicator_by_id, *, params=None) ->
  FeatureResult`. observations = rows the dashboard fetched for the case (latest-vintage for
  phillips/gdp/rates; ALL-vintage raw for vintage). params overrides default_params (merged).
  FeatureResult.values = render-ready result row dicts (case-specific); text_summary = one short
  descriptive finding from CURRENT data + a limitation; parameters carries canonical merged
  params + sample metadata (sample_period, countries, variables, lag, source, sample_size);
  warnings name missing prerequisites with reason + a valid alternative path (never fabricated).
- `build_phillips_result`, `build_gdp_result`, `build_rates_result`, `build_vintage_result`.
- `PHILLIPS_DESCRIPTOR`/`GDP_DESCRIPTOR`/`RATES_DESCRIPTOR`/`VINTAGE_DESCRIPTOR`;
  `build_default_case_registry()` registers exactly the four in order.
- ids: "phillips_curve", "us_china_gdp", "rates_inflation", "policymakers_knew".
- Dashboard renders charts by calling the SAME engine + charts.py helpers the existing tabs use
  (one fetch per case; pure recomputation, no network fan-out); the builder supplies the
  finding/metadata/evidence envelope. Inline rendering on Overview (no cross-tab switch).

## Result requirements (every case)
- Visible sample period, countries, variables, lag, source and sample size.
- Controls remain editable + offer reset; preserve unrelated custom settings when returning.
- One short descriptive finding computed from CURRENT data + a limitation + a link to its evidence.
- Missing prerequisites → explicit reason + a valid alternative path (never a fabricated figure).
- Namespaced widget keys per case (`research-case-<id>-*`); switching case must not leak stale
  results; the active case is a session_state key, reset restores the case defaults only.

## Cloud wheel guard
If U16.5 modifies ANY installed-package module (features/* or views/*), bump version
0.1.3 → 0.1.4 (pyproject.toml + src/macropulse/__init__.py) + requirements.txt cache-bust
comment, and prove packaging by building the wheel independently of the editable install.
dashboard.py is app code (not installed) so it alone would not need a bump — but the new
features/research_cases.py IS installed, so a bump IS required.

## Tests / gates (smoke skill)
- B: independent economic fixtures reproducing one statistic per card; missing base, short
  sample, mixed frequencies, gap at lag, no release proof, cutoff just before release; test-only
  fifth case registration proof; pure-import test.
- Main: browser smoke all four cards from a clean session, change a parameter and return, confirm
  exact selected controls / rendered sample / no state leakage; repeat mobile 390×844. Full
  navigation loop Overview→Country→Comparison→Research lab→Provenance→AI briefing→Overview.
- Full pytest (one suite on final tree), ruff check --extend-select I001 + format --check on
  owned/changed .py only, CLI smoke ok/database. Zero screenshots/traces/video. Zero paid calls.

## Git
UNIT=U16.5 TITLE="One Click Research Cases"; two-block guarded procedure (GIT.md); push tested
checkpoint, tag macropulse/r20261215a/U16.5, verify both remote refs, all prior tags unmoved,
origin/main unchanged; external receipt outside the tested commit; never amend post-push output.
