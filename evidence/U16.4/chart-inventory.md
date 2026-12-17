# U16.4 chart system inventory (call sites + pinned surfaces)

Derived from source at PREV=2be1493 (U16.3). Line numbers are pre-U16.4-edit.

## Chart call sites (app/dashboard.py)
- Overview line ~974 (display_mode passed); Overview heatmap expander ~1041.
- Country line ~1202 (single-series ACCENT, no focus; chart only when exactly
  one indicator AND one unit ~1164).
- Comparison line ~1630 (key comparison-view-chart); bar ~1762
  (comparison-bar-chart); heatmap ~1767-1773 (comparison-heatmap-chart).
- Research scatter ~2213-2228 (research-lab-chart) + add_fit_line ~2222.
- Provenance revision ~2505-2514 (provenance-revision-chart); replay line
  ~2628-2636 (provenance-replay-chart, empty-safe line_chart([])).
- Briefing trends ~2997-3013 (briefing-trend-{indicator_id}; NO display_mode/
  x_range -> always default continuous_segments).
- 12 st.plotly_chart(width="stretch") sites; responsiveness solely via stretch.

## Display-mode system
- Canonical key chart-display-mode init ~340-341; sidebar selectbox ~378-391
  on_change _sync_mode_from_sidebar (~344-347, no index=); inline radio
  chart-display-mode-inline in expander "Chart display mode" ~748-765,
  _sync_mode_from_inline (~350-353). Mode NOT a fetch cache-key dimension
  (~374-377). CONNECT_ALL_NOTE captions ~952-953/1211-1212/1641-1642 + sidebar.
- DISPLAY_MODES = observed_points / continuous_segments / connect_all;
  labels "Observed Points" / "Continuous Segments" / "Connect All Observations".

## Comparison controls (tab_comparison ~1301-1947)
- Indicator selectbox ~1302-1307 (NO key). covered=covered_countries ~1317.
  presets=comparison_presets ~1318. Preset buttons ~1323-1333: "Default (3
  covered)" (default), "US–China" (us-chn, en dash), "All covered" (all-covered);
  keys comparison-preset-{key}; on press set comparison-countries + st.rerun.
- Country multiselect comparison-countries ~1347-1352, init covered[:3] or
  first-3-registered (~1343-1346); persists across indicator AND view changes.
- Focus selectbox ~1362-1372 (no key, index=0, Line-only effect).
- Bar common default ~1444; latest_common_period ~1540; common_period_bars ~1542.
  Mixed-latest checkbox "Latest available per country (shows each bar's own
  date)" key comparison-latest-available-{indicator} ~1493-1503 value=False.
  Annual checkbox "Common annual mean (only years with all 12 months observed)"
  key comparison-annual-basis-{indicator} ~1515-1527 (monthly-only when not
  latest). full-history comparison-full-history-{indicator} ~1396-1406.
  View radio comparison-view ~1409-1415. value-mode comparison-value-mode
  ~1426-1437. base comparison-index-base-{indicator} ~1466-1479.

## Recovery / coverage message strings (views/)
- empty_selection_message (labels ~447-453 -> dashboard ~1355).
- empty_comparison_message (summary ~279-326 -> ~1376-1380): covered-elsewhere
  branch names first three + "Recover:" preset guidance; no-coverage branch.
- latest-mode empty info inline literal ~1687-1692; no_common_period_message
  (summary ~329-358 -> ~1751); no_common_annual_message (annual_comparison
  ~261-284 -> ~1725); mixed_latest_dates_message (annual_comparison ~287-304 ->
  ~1709-1711); no-bar caption ~1715-1719; annual_coverage_note ~1745-1749;
  mixed_units_message (labels ~431-444 -> ~1390, no chart ~1586-1587, tables
  render); LATEST_AVAILABLE_NOTE (labels ~410-414); HEATMAP_ENCODING_NOTE
  (~416-420); common_period_caption (~423-428); coverage_caption (~294-339);
  coverage_state_note (~342-369); chart_caption (~249-288); missingness_note (~171).
- NO button embedded inside any empty/unsupported info message (pre-U16.4).

## theme.py / charts.py pinned vs free
- layout_update pins: title sans 16/600/INK x0.01 left; yaxis title 12, grid
  GRID width 1, zeroline/linecolor BASELINE, tickfont 11 INK_SECONDARY; font
  sans INK_SECONDARY; paper rgba(0,0,0,0); plot SURFACE; margin l56 r24 t88 b40;
  hoverlabel 12 INK SURFACE BORDER. NO height/autosize/legend config (pre-U16.4).
- test_theme (13): COUNTRY_COLORS exact S01 panel/10 distinct/entity-fixed/
  unknown raises "no color token"; series_style focus 2.5 context 1.75
  showlegend True; relief ZAF dash/diamond MEX dot/square KOR+CHN solid;
  layout title/paper/plot/one-axis (no yaxis2/overlaying); focus_label_point
  last observed/all-missing None/mismatched raises. Margins/legend/height NOT pinned.
- Identity tests (test_display_modes 52, test_indexed_views 21) compare builder
  calls to EACH OTHER via to_plotly_json -> uniform layout changes survive.
- Heatmap None blank missing PINNED (test_heatmap_none_preserved_and_real_zero_colored).
- bridge logic assembly.bridge_pairs (pairwise observed b>a+1); BRIDGE_WIDTH 1.25
  BRIDGE_DASH "dash" showlegend=False hoverinfo="skip"; isolated_point_indices;
  connected_observed_pairs (consecutive observed only). Brazil 0/0/4 five-wave.

## Pure computation (FROZEN 0-diff for U16.4)
assembly.py (chart_traces ~132, isolated_point_indices ~170,
connected_observed_pairs ~193, bridge_pairs ~216, covered_countries ~434,
comparison_presets ~447, common_observed_periods ~502, latest_common_period ~522,
common_period_bars ~576, latest_available_bars ~596, heatmap_matrix ~609);
indexing.py; annual_comparison.py; pairing.py; regression.py.
naming.py unit_display/display_name/option_label/wrap_lines/wrap_title
(TITLE_LINE_CHARS=40). overview.py PERCENT_UNITS frozenset (percent,
percent_per_year, percent_per_annum, percent_gross, percent_of_adults,
percent_of_gdp).

## Second-series fixture (requirement 5 reuse validation)
tests/test_u16_3_market_adapter.py: TSTX "TEST Equity Index", CLOSE_HOUR_UTC 16;
SYNTHETIC_SESSIONS [2026-12-14 close 100.0 vintage 12-14 rel 21:05Z; 2026-12-15
close 101.5 vintage 12-15 rel 21:03Z; 2026-12-14 close 100.25 vintage 12-16 rel
21:10Z]; NON_TRADING_DATES ["2026-12-12","2026-12-13"]; load_market_test
latest-vintage-wins, FeatureResult units ["index points"]. Session grid adjacency:
weekend non-trading dates are NOT grid gaps; after-close release cannot join an
earlier close; no forward/back fill.
