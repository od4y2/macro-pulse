# U16.6 · Country Profiles — design contract (sanitized)

## Prior state (verified)
- HEAD == origin/innovationlab-upgrade == macropulse/r20261215a/U16.5 peeled ==
  0ba3a136c19cc80b0e5187194d3acba944ade117. Baseline U16 9f9482a is an ancestor.
- 23 tags unmoved (U01..U16.5); origin/main 0d2fbbe unchanged. No existing U16.6 work
  (no tag, no evidence, no country_profile refs). Last human-accepted recovery target 2be1493 (U16.3).
- Both APIs ok/database (local :8000, staging :8001). Tracked tree clean.

## Objective
Let a visitor understand one economy and compare it to a peer without rebuilding a query.
Add a structured Country Profile (dated snapshot → trends → coverage → definitions → evidence)
to the Country view, reusing the existing country selector + navigation, plus a peer selector
and an action opening a same-basis Comparison. PRESERVE the detailed Country view (chart,
full-history table, freshness table, methodology expander) and all original history/tables.

## Architecture decision (DESIGN.md line 11)
`st.tabs` has no safe public API to programmatically switch the active tab (dashboard comments
:776, :1438). Per DESIGN.md the peer comparison renders INLINE in the Country profile through
the SAME Comparison engines, AND pre-seeds the Comparison tab session_state so the tab is
consistent when opened manually (the sanctioned pre-seed + st.rerun pattern, :1681/:1692).
No unsafe tab switch, no navigation mockup, no hidden paid call.

## Reused interface (verified anchors; views = src/macropulse/views)
- scope.py:29 COUNTRIES (10: USA,CHN,JPN,DEU,GBR,IND,BRA,KOR,ZAF,MEX); :119 MODULES.
- catalog.py:70 CATALOG (15 indicators); Indicator:53 (indicator_id,name,module,unit,frequency,
  seasonal_adjustment,primary_source,fallback_source,fallback_status,comparability_notes,
  limitations,direction); SourceRef:40 (system,code,verified,coverage,countries:tuple|None).
- assembly.py: coverage_counts:295 (observed/missing/source_no_data/no_record/first/last),
  coverage_state:408 (empty/no_data/single/ok), covered_countries:434, common_observed_periods:502,
  latest_common_period:522, latest_observed_by_country:536, observed_span:346, grid_span:360,
  default_chart_range:372, filter_by_period:384, comparison_presets:447, country_view_rows:44.
- labels.py: freshness_summary:81 (current/lagging/no_data; FRESHNESS_LAG_STEPS=2:49),
  merge_freshness:139, survey_wave_note:391, coverage_caption:294, coverage_state_note:342,
  missingness_note. naming.py: display_name:83, unit_display:78, option_label:88.
- overview.py: source_label, source_url. theme.py: COUNTRY_COLORS:99, country_color:210
  (ValueError unknown), series_style:227. annual_comparison.py: latest_common_complete_year,
  common_annual_bars, complete_year_means:130. indexing.py: eligible_common_bases:200.
- fetch.py: fetch_observations(api_url, indicator_id, country_iso3, *, vintage_mode="latest",
  data_version=DATA_VERSION):58 @st.cache_data(ttl=60):45; DATA_VERSION="s03-v1":40.
  indicator_id=None + country_iso3=X fetches ALL indicators for X (one cached call per country).
- dashboard.py: tabs :1094; Country selectbox :1479 (no key, default USA), detailed view
  :1484-1646 (PRESERVE); Comparison indicator selectbox :1651 (no key), comparison-countries
  multiselect :1696 (key, init-once, no default), preset pre-seed :1681 + st.rerun.

## Profile sections (economy-aware via the adapter)
- output: gdp_real_growth (annual %), gdp_real_level (constant LCU — cross-currency, NOT
  comparable levels), gdp_real_level_usa (quarterly GDPC1, USA only).
- prices: cpi_inflation (annual %).
- labour: unemployment_rate, youth_unemployment_rate, neet_rate (sparse), tertiary_enrollment.
- monetary: policy_rate (monthly FEDFUNDS, USA only) + policy_rate_international (monthly BIS,
  ALL). Adapter: USA shows FEDFUNDS policy_rate (and BIS as a distinct convention); non-USA
  shows policy_rate_international only (FEDFUNDS unavailable, named).
- structural: internet_users_pct, mobile_subscriptions_per100, account_ownership_pct,
  digital_payments_made_pct, health_expenditure_pct_gdp. account_ownership_pct +
  digital_payments_made_pct are Findex/g20 SURVEY WAVES (triennial), not continuous annual.

## New pure boundary (foundation skill) — Agent A owns the file
`src/macropulse/features/country_profile.py` (PURE: no streamlit/plotly/DB import at import,
fresh-subprocess purity pinned), paralleling features/research_cases.py:
- `KNOWN_PROFILE_CAPABILITIES = frozenset({"dated_snapshot","section_trends","coverage_panel",
  "definitions","evidence_link","peer_comparison","coverage_explanation"})`.
- `@dataclass(frozen=True) ProfileSection`: id, label, indicator_ids:tuple[str,...].
- `@dataclass(frozen=True) ProfileEntityKind`: id, label, order, capabilities:frozenset[str],
  resolver:Callable[...,dict], widget_namespace:str (= "country-profile-<id>").
- `ProfileEntityKindRegistry`: register (ValueError on duplicate/empty/non-string id or
  capability outside KNOWN_PROFILE_CAPABILITIES), get, has, ids, ordered, __len__.
- `CountryProfileAdapter` (economy-specific assumptions, PURE): sections_for(economy),
  rate_indicator_for(economy) (USA→policy_rate else policy_rate_international),
  is_survey_wave(indicator_id) (account_ownership_pct, digital_payments_made_pct),
  is_cross_currency_level(indicator_id) (gdp_real_level), unavailable_reason(indicator_id,
  economy) (USA-only policy_rate/gdp_real_level_usa for non-USA), comparable_indicators(economy).
- `build_profile_snapshot(observations, indicator_by_id, catalog_by_id, *, economy, as_of,
  data_version, adapter=None) -> list[dict]`: per supported indicator one row with
  indicator_id/name/section/unit/frequency/survey_wave/source/source_url/latest_period/
  latest_value(raw exact)/prior_period/prior_value/change(comparable, unit-aware pp vs %)/
  recent_values(for sparkline)/freshness/status(ok|stale|missing|unavailable)+reason/coverage.
  Survey-wave prior = prior WAVE, not prior calendar year. Missing named, never fabricated.
- `build_profile_coverage(rows_by_indicator, country_order) -> list[dict]` (reuse coverage_counts).
- `build_peer_comparison(observations, indicator_by_id, catalog_by_id, *, economy, peer,
  indicator_id, as_of, adapter=None) -> FeatureResult`: peer identity (peer!=economy, both
  registered); cross-currency level guard (refuse gdp_real_level levels → offer gdp_real_growth
  or indexed); mixed-units guard; common period via latest_common_period; NO common period →
  explicit reason + a supported alternative indicator (empty values, never fabricated);
  comparison at the COMMON date only (never rankings on different dates); compatible
  transformation (level for same-unit %, annual mean for monthly rates, indexed for LCU).
- `build_country_profile(observations, indicator_by_id, catalog_by_id, *, economy, as_of,
  data_version, peer=None, compare_indicator=None, adapter=None, entity_kind="country")
  -> FeatureResult`: values = snapshot rows + coverage (+ comparison when peer+indicator);
  text_summary = one dated snapshot sentence + limitation; parameters carries economy/as_of/
  data_version/entity_kind/peer/compare_indicator/sections/n_served/n_unavailable; warnings =
  stale/missing/unavailable + comparison reasons; exclusions = unsupported indicators;
  provenance/dates/units. Reuse the shared FeatureResult envelope (never a second truth).
- `COUNTRY_PROFILE_KIND` (id="country", resolver maps a real COUNTRIES iso3 → economies/label);
  `build_default_profile_registry()` registers exactly the real "country" kind. A test-only
  SECOND entity kind (e.g. "peer_bloc", a group of REAL economies, NO fake ISO3, NO catalog/
  COUNTRIES change) registers through register() alone and reuses the same presentation —
  proven by a contract test (four-default-style byte-unchanged real kind).
- `country_profile_fallback(...) -> str` component-free text.

## Main integration (dashboard.py; main owns wiring)
- Country view: after the existing selectbox :1479, render the profile for selected_iso3 using
  the SAME cached fetch_observations(API_URL, None, selected_iso3, vintage_mode="latest")
  (cache hit with the detailed view → ONE network fetch per country, bounded). Snapshot cards
  grouped by section (latest value+unit+prior comparable change+source+period+freshness+
  survey/annual badge+stale/missing/unavailable reason), trends (sparkline from recent_values),
  coverage panel, definitions, evidence links. Stable per-country color (theme.country_color)
  + text labels. Namespaced widget keys `country-profile-*`. Atomic country change (profile
  recomputed from the new economy's rows each rerun → no previous values under a new name).
- Peer selector `country-profile-peer` + compare-indicator selector `country-profile-compare-
  indicator` + "Open comparison" action `country-profile-compare`: pre-seed Comparison tab
  (comparison-countries=[economy,peer]; add stable key `comparison-indicator` init-once to the
  Comparison selectbox :1651 preserving its default; compatible transform state) + render the
  same-basis comparison INLINE (keyed container `country-profile-comparison-result`, the U16.5
  st.container lesson) via build_peer_comparison + the SAME Comparison engines. No-common-period
  → explicit explanation + supported alternative. Active comparison in session_state
  `country-profile-compare-active`; close pops it. PRESERVE the detailed Country view :1484-1646.
- Cache by full selection + version (fetch_observations already keyed by country+indicator+
  vintage+data_version; the pure assembler is deterministic over rows). No query fan-out.

## Cloud wheel guard
U16.6 adds the NEW installed module features/country_profile.py (+ additive features/__init__
exports). Bump version 0.1.4 → 0.1.5 (pyproject.toml + src/macropulse/__init__.py) +
requirements.txt cache-bust comment; prove packaging by building the wheel independently of the
editable install. dashboard.py is app code (not installed).

## Tests / gates (smoke skill)
- B (independent fixtures, different method, tol 1e-9): tests/test_u16_6_country_profile.py —
  peer identity, no overlap (no common period), mixed units, stale date, back navigation,
  keyboard selection, simulated query failure; reconcile ONE profile against raw series + a
  common-date comparison; ALL registered economies vs coverage metadata incl incomplete panels;
  survey-wave vs annual prior; cross-currency guard; USA-only unavailable; test-only second
  entity kind registration; pure-import test. Never lower assertions.
- Main: targeted browser smoke (TEST EXECUTION OPTIMIZATION directive, MACROPULSE_SMOKE_ONLY):
  USA→CHN→BRA→USA atomic switch (no stale), a sparse survey (neet/account), a non-US rate
  (policy_rate_international), peer comparison same indicator/economies/common period, no-common-
  year explanation + supported alternative; desktop 1440×900 + mobile 390×844; staging preferred;
  5-8 scenarios; zero captures/paid; /observations no duplicate fan-out. Full navigation regression
  deferred to U20. Full pytest ONE suite on final tree; ruff check --extend-select I001 + format
  --check on owned/changed .py; CLI smoke ok/database local+staging.

## Git
UNIT=U16.6 TITLE="Country Profiles"; PREV=0ba3a136c19cc80b0e5187194d3acba944ade117; two-block
guarded procedure (GIT.md); push tested checkpoint, tag macropulse/r20261215a/U16.6, verify both
remote refs, all prior tags unmoved, origin/main unchanged; external receipt outside the tested
commit; never amend post-push output. Append-only TASKS/STATUS/SESSION_STATE/decisions/CoBuildLog.