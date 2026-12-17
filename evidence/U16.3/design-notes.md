# U16.3 · Overview Redesign — design notes (verified parts)

Status: implementation COMPLETE on the final tree. Gate results are recorded
in test-results.md (full suite / ruff / acceptance / CLI) and
browser-summary.md (staging + local browser smoke); this file records the
design decisions and the verified parts (no premature claims —
U16.2-fix01 lesson).

## Foundation boundary (requirement 6) — built + verified

New pure package `src/macropulse/features/` (NO streamlit/plotly import):
- `result.py` — `FeatureResult(feature_id, values, text_summary, units,
  provenance, dates, warnings, exclusions, parameters)`: the shared envelope.
- `registry.py` — `FeatureDescriptor(id, nav_label, order, capabilities,
  loader, fallback, default, widget_namespace)`, `FeatureRegistry`
  (register/get/has/ids/ordered), `KNOWN_CAPABILITIES` (closed view-capability
  vocabulary). Rejects duplicate id, empty/non-string id, and unsupported
  capability/transform (e.g. `forecast`, `interpolate`).
- `overview_feature.py` — `load_overview` shapes real served rows through the
  PINNED pure assembler `views.overview.overview_cards` (values byte-equal;
  the boundary adds NO data logic); `overview_fallback`; `OVERVIEW_DESCRIPTOR`
  (id "overview", order 0, default, namespace "overview");
  `build_default_registry()`.
- `__init__.py` — public re-exports; one-way dependency features→views→briefing.

`src/macropulse/views/header.py` — pure `overview_status_line(cards, obs,
as_of)`: compact header status (served count, human provider names, freshness
cue reusing the pinned `labels.freshness_summary` convention; no raw codes).

Dashboard wiring (`app/dashboard.py`): `FEATURE_REGISTRY =
build_default_registry()`; the Overview tab calls
`FEATURE_REGISTRY.get("overview").loader(overview_obs, indicator_by_id,
catalog_by_id, economy=overview_iso3, vintage_mode="latest",
data_version=DATA_VERSION)` and renders `result.values` (cards) +
`result.text_summary` (fallback). Compact header status caption added; the
repeated lead paragraph and the duplicate "use the tab bar" navigation
sentence removed (the pinned group map above the tabs + the "Where to go
next" path remain the one clear route). `docs/FeatureExtension.md` created.

### Pure-import + rejection sanity (project venv, verified)
- `import macropulse.features` pulls in NO streamlit/plotly (sys.modules check).
- `build_default_registry().ids() == ("overview",)`; descriptor default True,
  namespace "overview", order 0; capabilities ⊆ KNOWN_CAPABILITIES.
- duplicate id → ValueError; unsupported capability "forecast" → ValueError.

### Real-data drive through the boundary (local API :8000, ok/database)
USA (2846 served rows) — cards match the frozen pins EXACTLY:
- Real GDP growth: 2.16 % per year | 2025-01-01 · -0.63 pp vs 2024-01-01 (down)
- Consumer price inflation: 2.95 % per year | 2024-01-01 · -1.17 pp vs 2023-01-01 (down)
- Unemployment rate: 4.2 % | 2025-01-01 · +0.18 pp vs 2024-01-01 (up)
- Short-term policy rate: 3.63 % per annum | 2026-08-01 · 0 pp vs 2026-07-01 (unchanged)
- units ['%', '% per annum', '% per year']; dates ['2025-01-01','2024-01-01',
  '2025-01-01','2026-08-01'] (MIXED dates labeled); exclusions []; warnings 0.
BRA (1278 rows) — GDP 2.29 / CPI 5.02 / unemployment 5.97; policy rate
Unavailable ("No observations served for this economy. The catalog covers USA
only."); exclusions ['policy_rate']; warnings 1. Missing indicator does NOT
displace the other cards (4 cards, HEADLINE_INDICATORS order preserved).

## Packaging (cloud stale-cache guard — U16.2-fix01 lesson)
U16.3 ships a NEW module (`macropulse.features`) that dashboard.py imports.
Version bumped 0.1.1 → 0.1.2 (pyproject.toml + macropulse/__init__.py) and
requirements.txt cache-bust comment added, so Streamlit Cloud rebuilds a fresh
wheel. Verified: `pip wheel . --no-deps` → macropulse-0.1.2-py3-none-any.whl
INCLUDES macropulse/features/{__init__,result,registry,overview_feature}.py
and views/header.py; METADATA Version: 0.1.2. Disposable build/ artifact
cleaned (not committed).

## Scoped DESIGN theme (requirement 3/6) — worker A, verified constraints
DESIGN.md palette applied to the main-shell chrome tokens + config.toml
(page #F6F8FB, ink #14283F, secondary #43566D, blue #1956A3, hover #134A8C,
selected #E7EEF7, border #D8DEE7; baseFontSize 16; metric value 28px /
tabular digits; mobile 1-col stack). COUNTRY_COLORS / _HUES / RELIEF unchanged
(validated entity palette). WCAG contrast (computed): INK on PAGE 14.05,
secondary 7.07, accent 6.80, hover 8.27 — all >= 4.5.
HEATMAP_COLORSCALE kept referencing tokens (test pins colors ∈ current token
values); the DESIGN refresh made INK_SECONDARY (L 0.4468) darker than ACCENT
(L 0.4594), so the ramp dark end runs ACCENT→ACCENT_HOVER to stay strictly
monotonic: [SELECTED, BORDER, ACCENT, ACCENT_HOVER] L = 0.9464 > 0.8987 >
0.4594 > 0.4131; lowest SELECTED != SURFACE (missing != zero preserved).

## Fold fix — 1440×900 contract (product-side, assertions never lowered)

The DESIGN 16px root + 28px tabular metric values + the new status caption
pushed the card block ~125px below the U16 position (attempt 2: 2/4 metrics
above the fold). Fixes, all within the allowed Overview composition /
scoped-theme surface:

1. Removed the unpinned `st.subheader("Headline overview")` (−42px; the tab
   label already names the section; no test pinned it).
2. Economy picker + status caption side-by-side (`st.columns([1, 2])`,
   keys unchanged; stacks on mobile via the existing ≤480px rule) (−28px).
3. `st.container(key="overview-cards")` around the 2×2 grid; each card's
   sparkline caption + source link merged into ONE nested footer row with
   EQUAL halves (a 3:2 split wrapped "World Bank NY.GDP.MKTP.KD.ZG" and cost
   25px). ADD-ONLY scoped CSS tightens ONLY this container's vertical rhythm
   to 0.25rem; the global 0.5rem rule and every U16 pin stay verbatim.
4. Sparkline width 24 → 14 glyphs: measured 14px/glyph (Source Sans);
   14×14 = 196px fits the footer column at both targets (239px @1440,
   221px @1366). sparkline() downsamples deterministically keeping first
   and last positions; annual cards (≤11 points) unchanged.

Verified geometry (live DOM probes, staging :8131, rendered fonts):
1440×900 picker+status 343–411 · preamble 419–439 · native summary 447–664 ·
cards 672–906 (rows h115, gap 4); row-2 metric 791–852, date captions
856–877 → bottom 877 ≤ 900, 23px margin, all four metric+caption boxes above
the fold at scrollTop 0. 1366×768: 4 cards, no value clipping, no horizontal
overflow. 390×844: one column, full width (334 ≥ 0.9×358), first card value
416–453 + period 457–493 in viewport. The u16 browser session passed on this
tree (attempt 3), confirming the fold fix end-to-end.

## Harness lessons (attempt 3 → 4)

- NEW u163 step (4) spec-aligned to the prompt: 1366×768 requires NO
  CLIPPING, not a full fold (the pinned legend/group-map/tab-bar/native
  summary sit ~680px above the cards). 1440 fold assertions stay at full
  strength. Recorded in docs/decisions.md — a new-test over-specification
  corrected, not a pinned check lowered.
- u163 step 7 timed out clicking AI briefing because Streamlit's multiselect
  keeps its options popover OPEN after a selection and the overlay
  intercepted the click (u163 is the first session to click a tab right
  after selectCountryIndicatorOnly with only evaluate calls between).
  Fix: Escape after the chart-title wait in selectCountryIndicatorOnly
  (selection unchanged; verified by repro probe). Interaction hygiene only —
  no assertion touched, no product change. See
  browser-staging/attempt3-diagnosis.md.

## Ownership
Main: feature boundary + views/header.py + dashboard wiring/navigation +
packaging + docs/FeatureExtension.md + integration + visual review (C absorbed)
+ gates + checkpoint. Worker A: theme.py / chrome_css.py / config.toml +
theme tests. Worker B: boundary/market/layout/header tests + smoke session.
