# U16.4 design notes (Chart System and Comparison)

PREV=2be1493ea69831ea2a67a67b7d60bbc535b48117 (U16.3). Branch innovationlab-upgrade.
Contract: evidence/U16.4/contract.md. Inventory: evidence/U16.4/chart-inventory.md.

## Requirement → surface mapping
1. Shared presentation (typography/gridlines/margins/legend/country identity/
   focus/responsive/separate units/no dual axes): theme.layout_update + the six
   chart builders already share tokens. UNPINNED freedom confirmed: test_theme
   pins title x0.01/left/system-ui, paper transparent, plot SURFACE, single
   axis — NOT margins/legend/height. Identity tests (test_display_modes,
   test_indexed_views) compare builder calls to EACH OTHER via to_plotly_json,
   so a uniform layout change survives. A adds horizontal legend (orientation
   h, y=-0.18), b=40→76, autosize, shared height 420 (heatmap row-scaled).
   Country identity = closed 10-hue panel + RELIEF_DASH/SYMBOL (ZAF/MEX);
   focus = 2.5 width + direct label vs 1.75 context. No dual axes (pinned).
2. Three display modes preserved verbatim: observed_points / continuous_segments
   (default, consecutive observed only) / connect_all (dashed bridges between
   separated genuine observations only). Bridge logic = assembly.bridge_pairs
   (FROZEN). Brazil account ownership 0/0/4 on the five-wave sample. Bridges
   showlegend=False/hoverinfo="skip" (out of legends/hover statistics). Raw
   traces/exports untouched.
3. Indicator-change selection persistence + unsupported identification +
   one-click recovery: selection key comparison-countries never changes (already
   persists). Preset row already exists (Default/US–China/All covered). NEW:
   prominent primary button IN the empty-intersection state, label
   "Select {n} covered: {names}", key comparison-recover-covered, click sets
   selection=covered + st.rerun (no silent replacement). NEW partial-support
   caption names unsupported economies while keeping them selected. Stale-chart
   guard: rerun recomputes obs + redraws (B AppTest pins post-click traces).
4. Bar default common date; mixed-latest explicit opt-in + per-bar dates
   (existing checkbox + show_periods); annual mean 12/12 only (existing
   annual_comparison, FROZEN); readable UI precision + full raw precision
   (hover customdata repr, tables full precision); heatmap None blank missing
   (PINNED test_heatmap_none_preserved_and_real_zero_colored) ≠ real zero;
   focus unambiguous with ten economies (A legend + width, B/u164 pin).
5. Reusable chart specs + pure display formatting: NEW pure views/chart_spec.py
   (SeriesSpec metadata grid supplies calendar/adjacency; validate_unit rejects
   incompatible units; traces_from_spec reproduces assembly.chart_traces for
   macro byte-for-byte; format_value/format_change/format_period). Validated by
   an in-memory TSTX second series (sessions grid: weekend non-trading dates are
   NOT grid gaps; after-close release creates no new position; no forward/back
   fill) fed through the EXISTING line_chart. assembly/indexing/annual_comparison
   stay 0-diff — the spec is an alternative pure path, not a rewrite.

## Ownership (one wave, non-overlapping)
- A: theme.py, charts.py, NEW chart_spec.py.
- B: NEW tests/test_u16_4_chart_spec.py, tests/test_u16_4_comparison_behavior.py.
- Main: dashboard.py wiring (recovery button + partial caption), u164 browser
  session + gates + flags + header, all gates, Git, receipt, Chinese summary,
  absorbs visual review (C) per agents cap.
- FROZEN 0-diff: assembly/indexing/annual_comparison/pairing/regression/summary/
  labels (existing texts), features/*, all existing tests, S03 boundaries.

## Main wiring landed (this session)
- dashboard.py: recovery button in the `if not obs:` branch (covered non-empty),
  primary, key comparison-recover-covered, label count+names, click→covered+rerun.
- dashboard.py: partial-support caption before the data-level captions, condition
  `unsupported and len(unsupported) < len(comparison_countries)`, text
  "Not covered for this indicator: {names} (kept in selection; no values inferred)."
- scripts/smoke_browser.js: runU164Session (8 steps) registered; core gate 20→21,
  sentinel gate 21→22; u164ChartComparisonFlow flag; header docstring updated.
  node --check OK. Services healthy (local/staging API + Streamlit 200).

## Verification plan
Focused chart+spec+behavior suites unmodified; FULL pytest (baseline 2432);
ruff check+format on owned/changed .py; python -m macropulse.smoke; local+staging
API ok/database; u164 + full staging (22) / local (21) browser, zero captures.
Human path: 巴西切换三种连线，试不覆盖国家的恢复按钮，再比较年度柱状图.
GIT.md two-block checkpoint under bash; receipt outside commit; post-push read-only
cloud probe; Chinese summary; auto-proceed U16.5 per batch directive.
