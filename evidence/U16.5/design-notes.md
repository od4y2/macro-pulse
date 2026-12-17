# U16.5 · One Click Research Cases — design & integration notes (sanitized)

## Objective
Launch four real, reproducible economic questions directly from Overview, each in
one deliberate action, reusing the existing pure analysis engines (no new data logic).

## Architecture decision (DESIGN.md line 11)
Streamlit `st.tabs` exposes no safe public API to programmatically switch the active
tab. Per DESIGN.md ("If native routing cannot change active tabs safely, render the
selected result inline using the same assembler"), the four Overview cards render the
configured case result INLINE on Overview through the SAME pure engines the Research
lab / Provenance tabs use. The six tabs and every existing key/display mode are
preserved. No navigation mockup, no hidden paid call. Only the ACTIVE case fetches
(one fetch per case; pure recomputation, no network fan-out).

## New pure boundary (foundation skill)
`src/macropulse/features/research_cases.py` — PURE (no streamlit/plotly/DB import at
import; pinned by a fresh-subprocess test), paralleling `features/registry.py`:
- `ResearchCaseDescriptor`: stable id, title, question, order, required capabilities
  (closed `KNOWN_CASE_CAPABILITIES`), default params, plain result builder,
  component-free fallback, `widget_namespace` = `research-case-<id>`.
- `ResearchCaseRegistry.register` rejects duplicate / empty / non-string id and any
  capability outside the vocabulary (unsupported transform refused at registration).
- Each builder returns the shared `FeatureResult` envelope; `parameters` always carries
  sample_period / countries / variables / lag / source / sample_size; `values[0]` is the
  headline with a case-specific statistic; `text_summary` = finding + limitation (no
  preamble, never causal).
- `build_default_case_registry()` registers exactly the four real cases in order. A
  test-only FIFTH case registers through the same path with only its own descriptor +
  builder (no edit to macro calculation / navigation core / schema); the dynamic Overview
  card grid (`CASE_REGISTRY.ordered()`) shows it without a layout edit. Proven by contract
  tests (register / coexist / ordered / same-path / byte-unchanged defaults).

## The four cases (engine anchors reused, no new economics)
1. `phillips_curve` — USA annual unemployment X vs CPI inflation Y, lag 0, common observed
   years; scatter + OLS slope with 95% Student-t CI. Sign is whatever the data show (the
   real snapshot slope is negative, never assumed); association descriptive, not causal.
   Engines: `pairing.preset_for_key("phillips")` + `build_pair_sample` + `regression.fit_sample`.
2. `us_china_gdp` — World Bank NY.GDP.MKTP.KN constant-LCU levels, common valid base = 100;
   proportional change ONLY (never country sizes or index growth rates). Engines:
   `indexing.eligible_common_bases` / `indexed_chart_traces` / `base_values`; I(base)=100.0 exact.
3. `rates_inflation` — monthly US policy rate vs annual inflation; COMPLETE calendar-year
   means (all 12 months observed), labeled one-year lag X(t-1)/Y(t), lag 0 allowed;
   endogeneity explained; incompatible pairs REJECTED (warnings + empty values, never a
   silent resample or a raise into the UI). Engines: `annual_comparison.complete_year_means`
   + `pairing.build_pair_sample(aggregation="annual_mean")` + `regression.fit_sample`.
4. `policymakers_knew` — confirmed GDPC1 (gdp_real_level_usa) publication evidence, one
   revised quarter; first known release vs later revision with a selectable inclusive UTC
   cutoff; unknown dates stay unknown, NEVER look ahead. Engines:
   `vintage_archive.vintage_marks` / `three_timepoints` + `replay.replay_at_cutoff` +
   `revisions.build_revision_chains`.

## Main integration fixes (no assertion lowered)
- **Chart/engine parity.** The dashboard chart block originally read x_indicator /
  y_indicator / mode / transforms / aggregation from `params`, but the descriptors'
  default_params carry only country_order / lag_steps / date_range (the builders resolve
  the preset internally). Fixed the chart to call `pairing.preset_for_key(...)` exactly as
  the builders do, so the rendered sample equals the finding. Verified on real served data:
  Phillips n=34 (builder == chart), rates n=65 (builder == chart).
- **Rates complete-year basis.** `build_pair_sample(aggregation="annual_mean")` alone
  observed-member-averages a partial year; the builder filters monthly X rows to
  `complete_year_means` years BEFORE pairing. The dashboard chart replicates that same
  filter (both call the same pure engine), so a partial year is excluded, never
  partial-averaged, and the chart n matches the finding n.
- **Vintage cutoff gating (never look ahead).** The headline first_release_value /
  revision_value / delta / verified are now gated by the inclusive UTC cutoff: a value is
  "known" only if its confirmed release is at/before the cutoff; the revision delta requires
  BOTH releases public. Before the first release nothing is reported; on the first-release
  day the first estimate is public but the revision delta stays None until the revision is
  public. The dashboard table + verified-revision metric render only when both releases are
  public at the cutoff (using the builder's gated headline as the authority); otherwise an
  explicit "what was public at this cutoff" note. Verified on real GDPC1 2023Q1 (first
  release 2023-04-27 = 20235.878, revision 2023-05-25 = 20246.439, delta +10.561): cutoff
  2023-04-26 → all None; 2023-04-27 → first only; 2023-05-25 → both + delta; latest → both.

## State isolation
The active case is one session_state key (`research-case-active`); every widget key is
namespaced `research-case-<id>-*`, so switching cases never leaks a stale sample. Reset
restores only that case's defaults; unrelated custom settings on other tabs are preserved
on return. Close case pops the active key and reruns.

## Cloud wheel guard
U16.5 adds the NEW installed module features/research_cases.py (+ additive features/__init__
exports); dashboard.py imports build_default_case_registry at runtime. Version bumped
0.1.3 → 0.1.4 (pyproject + __init__) + requirements cache-bust; packaging proven by building
the 0.1.4 wheel independently of the editable install (see wheel-proof.txt).

## Browser-gate fix (found by the staging smoke, no assertion lowered)
The first staging smoke run failed at the `policymakers_knew` case: the session
waited for `.st-key-research-case-policymakers_knew-three-point` and timed out.
A read-only live-DOM probe proved the table DID render (the "Verified revision"
metric and the three-point grid were present, zero exceptions) but the locator
matched nothing: **`st.dataframe(key=...)` does not emit a `.st-key-` CSS class in
Streamlit 1.68** (unlike `st.plotly_chart` / `st.button`, whose keyed wrappers the
other three cases use). The data was never the problem — staging and local GDPC1
all-vintage are identical (638 rows, 319 periods, 15 verified quarters; the default
revised quarter 2023-01-01 is verified, first release 2023-04-27, revision
2023-05-25). Fix: wrap the verified three-point dataframe + caption + metric in
`st.container(key=f"{ns}-three-point")`, which DOES emit the `.st-key-` class, giving
the result region a stable, namespaced, locatable identity (the idiomatic Streamlit
way to key a non-widget region). The smoke locator is unchanged and now matches a
real rendered region — the assertion is preserved, not weakened. Re-probe confirmed
`.st-key-research-case-policymakers_knew-three-point` count 1, grid present, zero
exceptions. The failed run is preserved under `browser-staging-fail01/` (never
deleted); the full suite was re-run on the final tree because headless AppTest
dashboard tests exist (the change is render-only; B's 54 tests are pure-builder).

## Tests / gates
- B (independent fixtures, different method than the engines, tol 1e-9): 54 tests — engine
  cross-checks + builder headline reproduction (Phillips raw-moment slope +0.7 lag0 / +0.6
  lag1 positive no sign assumption; GDP value/base·100 = 108/106/105, I(base)=100.0; rates
  complete-year mean 3.65 intermediate + headline slopes 0.5 lag1 / 0.66 lag0 / 1.04 gap n=2;
  vintage delta 50.2 plain subtraction vs engine Decimal) + missing-data (short sample CI
  None, ineligible base requested → warning + empty, incompatible frequencies rejected, gap
  at lag named, no confirmed release excluded, cutoff before/on release day, single vintage
  delta None) + registry/fifth-case/purity. Main fixed the module vintage gating; B fixed its
  own `_leaves` dict-descent helper bug (absence checks now genuinely scan the headline) and
  corrected over-pins per the fixed contract — NO assertion lowered.
- Main: browser `u165-research-cases` session (four cards, open each, change one parameter,
  return with no stale leakage, mobile 390×844, briefing inspect-only zero paid no duplicate
  /observations) + full navigation loop. Full pytest one suite on the final tree; ruff check
  + format on owned/changed .py; CLI smoke ok/database. Zero screenshots/traces/video.
