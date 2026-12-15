# U04.1 — Chart Display Modes: design notes

- Unit: U04.1 (Chart Display Modes), innovationlab-upgrade track
- Accepted: 2026-12-16 (local). Browser-log timestamps are UTC
  (2026-12-15T16:03–16:06Z = 2026-12-16 local).
- Run: r20261215a · Remote: origin · Branch: innovationlab-upgrade
- Previous good SHA / rollback target: `3f6631d8ac18eea5024114e8b6963a0a3fcf0872`
  (U04, tag `macropulse/r20261215a/U04`) — see `previous-good-sha.txt`.
- Checkpoint tag: `macropulse/r20261215a/U04.1`
- Unit prompt: `prompts/MacroPulse_Upgrade/U04_1_Chart_Display_Modes.md`
  (created this unit, registered in `00_START.md` between U04 and U05
  without renumbering any existing unit).

## Prior-state verification (gate 1)

Before implementing: `git rev-parse HEAD` ==
`git rev-parse 'macropulse/r20261215a/U04^{commit}'` ==
`3f6631d8ac18eea5024114e8b6963a0a3fcf0872`; working tree clean; U01–U04
checkpoints verified on origin in their own units (not re-run). U04
baseline re-confirmed: 892 passing tests + 1 known third-party
StarletteDeprecationWarning. Services already running from
`~/venvs/mp-dev` + the resident clone: uvicorn :8000 (health ok/database)
and Streamlit :8130. All unit prompts, SKILL.md files and state docs read
per the directive; AGENTS.md/CLAUDE.md confirmed absent.

## Execution mode: SINGLE-AGENT (recorded decision, not simulated parallelism)

The standing directive mandates adaptive multi-agent execution **from U05**
and explicitly permits single-agent execution when parallelization adds
overhead. U04.1 is one tightly coupled view-layer contract: the mode
vocabulary, the pure bridge arithmetic, the figure builder, the dashboard
wiring and the tests all touch the same small surface
(`views/charts.py` + `views/assembly.py` + `app/dashboard.py`), so splitting
it across subagents would create interface churn and duplicate test runs
without independent workstreams. Decision: execute single-agent; document
it here. From U05: main orchestrator + up to 2 subagents with shared
interfaces and non-overlapping file ownership; only the main agent performs
Git operations.

## Visualization policy revision (the unit's core decision)

The no-bridging rule remains the **analytical default**: every calculation,
table, export and statistical path still sees only genuine observations,
with missing periods excluded and `connectgaps=False` unconditional on the
analytical line. U04.1 authorizes an **optional, labeled, user-controlled
visual-only exception** — Connect All Observations — behind a global
sidebar selector. History honored: the 2026-11-01 opt-in connector was
withdrawn 2026-11-02 (commit c463e4d) because its implemented effect
(bridging gaps) contradicted the claim that missing intervals stay
disconnected. U04.1 does not quietly reinstate it: the exception is
explicit, labeled with an exact note, and partitioned out of every data
path. Recorded in `docs/decisions.md` and `docs/Dashboard.md`.

## Design contract (as implemented)

### Vocabulary — `src/macropulse/views/charts.py` (single source of truth)

- `DISPLAY_MODES = ("observed_points", "continuous_segments", "connect_all")`
- `DISPLAY_MODE_LABELS` — exact UI texts, insertion order = UI order:
  "Observed Points", "Continuous Segments", "Connect All Observations".
- `CONNECT_ALL_NOTE` — exact text: "Dashed lines connect available
  observations for visual reference only. Missing values remain
  unobserved and are excluded from calculations."
- `display_mode_for_label(label)` — reverse lookup; unknown label raises
  `ValueError`. `line_chart(..., display_mode=...)` raises on an unknown
  mode key. Nothing is guessed or silently defaulted.
- Future time-series views (U06 indexed, U10 historical) import this
  vocabulary — never re-derive it.

### Pure bridge arithmetic — `src/macropulse/views/assembly.py`

```python
def bridge_pairs(ys: list) -> list[tuple[int, int]]:
    observed = [i for i, y in enumerate(ys) if y is not None]
    return [(a, b) for a, b in pairwise(observed) if b > a + 1]
```

Consecutive **observed** index pairs separated by ≥1 missing period.
Disjoint from `connected_observed_pairs` (adjacent observed pairs, the
pinned U04 analytical join rule, unchanged); together they partition all
consecutive observed pairs — the partition invariant is a tested
property. Frequency-agnostic index arithmetic: no date parsing, no
interpolation, no NULL replacement, no extension beyond first/last
observation.

### Figure builder — `line_chart(..., display_mode="continuous_segments")`

- **observed_points**: ONE `go.Scatter(mode="markers")` per country with
  the FULL served xs/ys (`None` preserved) so figure-to-API data identity
  stays exact; marker size/style color/symbol/SURFACE outline as the
  isolated-marker convention; full customdata hover provenance;
  `showlegend` per series style and multi-trace rule; `connectgaps=False`.
  All-missing input still yields one full-grid marker trace (renders
  nothing visible — honest, no fabricated points).
- **continuous_segments** (default): byte-identical behavior to the
  verified U04 builder — analytical line (`connectgaps=False`,
  `connected_observed_pairs` semantics) + explicit isolated-point markers
  + focus direct label on the last observed point. Pinned by a
  `to_plotly_json` equality test against the pre-U04.1 figure.
- **connect_all**: the default-mode traces EXACTLY unchanged, plus one
  dashed bridge trace per `bridge_pairs` entry:
  `go.Scatter(x=[xs[i], xs[j]], y=[ys[i], ys[j]], mode="lines",
  showlegend=False, hoverinfo="skip", connectgaps=False,
  line={color: series color, width: BRIDGE_WIDTH, dash: BRIDGE_DASH})`.
  No legend entry, no hover — identity stays with the analytical line, so
  legend/tooltips are never duplicated. Layout, axis labels, `x_range`
  and episode overlays identical across all three modes (tested).
- Theme tokens (`views/theme.py`): `BRIDGE_DASH = "dash"`,
  `BRIDGE_WIDTH = 1.25`.

### Dashboard wiring — `app/dashboard.py`

- Sidebar `st.selectbox("Chart Display Mode", key="chart-display-mode",
  index=DISPLAY_MODES.index("continuous_segments"), help=...)` after the
  service-status divider. Stable widget key ⇒ persistence across reruns,
  tab navigation, country and indicator changes (Streamlit session state).
  Native widget ⇒ keyboard accessible; mobile-usable (verified at
  390×844 via the collapsed-sidebar flow).
- `display_mode` wired at exactly three exploration call sites: the four
  Overview ten-year trends, the Country chart, the Comparison chart. The
  briefing small-multiple call site is deliberately NOT wired (briefing
  figures are evidence-adjacent; they keep the default analytical
  rendering).
- Conditional `st.caption(CONNECT_ALL_NOTE)` while connect_all is active:
  sidebar + Overview (after "Ten-year trends") + Country (after
  `key="country-view-chart"`) + Comparison (after
  `key="comparison-view-chart"`).
- The mode is NOT a cache-key dimension (`views/fetch.py` keys unchanged:
  api_url + indicator_id + country_iso3 + vintage_mode + data_version) ⇒
  a mode change issues ZERO extra API requests (pinned by a
  request-counter AppTest; browser session recorded 0 failed requests).

### Data-integrity boundary (untouched by construction)

DB records, API responses (pinned S03 `schemas.py` 0 diff; whole API layer
0 diff vs U04), observation arrays, NULLs, missingness classifications,
quality labels, transformations, statistical calculations, regression
samples, AI briefing evidence, tables, CSV/JSON exports, source/vintage
metadata, historical availability rules, provenance/event bands/citations/
source links, zoom, date-window defaults and full-history controls. See
`data-integrity.md`.

## Changed files (ownership: single agent, whole unit)

- `src/macropulse/views/charts.py` — vocabulary + mode-aware builder
- `src/macropulse/views/assembly.py` — `bridge_pairs` (+ `pairwise` import)
- `src/macropulse/views/theme.py` — BRIDGE_DASH / BRIDGE_WIDTH tokens
- `app/dashboard.py` — selector, note captions, three call sites
- `tests/test_display_modes.py` — NEW, 52 tests
- `scripts/smoke_browser.js` — NEW u041-display-modes session + helpers
- `prompts/MacroPulse_Upgrade/U04_1_Chart_Display_Modes.md` — NEW prompt
- `prompts/MacroPulse_Upgrade/00_START.md` — U04.1 row registered
- State docs (append-only): TASKS.md, STATUS.md, SESSION_STATE.md,
  docs/decisions.md, docs/CoBuildLog.md, docs/Dashboard.md
- `evidence/U04.1/` — this directory

## Browser harness: three failed attempts, diagnosed not hidden

Raw attempt logs were overwritten by the final run's redirect (same
output path); the diagnoses, measured DOM state and probe scripts are
preserved (`probes/`). No assertion was ever loosened; no application code
was changed to make the smoke pass.

1. **Attempt 1 FAIL** — `displayModeValue` timed out: the harness assumed a
   baseweb selectbox. Streamlit 1.68 renders a **react-aria ComboBox**: the
   selected value is `input[role="combobox"].value` (aria-label = widget
   label), read via `page.getByLabel(/^Chart Display Mode$/).inputValue()`;
   options are `[role="option"]` in a popover. Fix: value read + option
   clicks rewritten to the real DOM.
2. **Attempt 2 FAIL** — mobile sidebar open control timeout:
   `stSidebarCollapsedControl` does not exist in this build; the collapsed
   control is **`stExpandSidebarButton`** (aria "Expand sidebar"); close is
   the `[data-testid="stSidebarHeader"]` button. Fix: correct testids.
3. **Attempt 3 FAIL** — desktop restore-default click retried with
   "element is outside of the viewport". `probes/u041-probe5.js` measured
   the root cause: **sidebar collapse state PERSISTS across
   `setViewportSize`** — after the mobile section closed the sidebar,
   returning to 1440×900 left it collapsed (sidebarWidth 0, selector input
   x ≈ −261.5, expand button visible). Fix: `setDisplayMode` begins with an
   auto-expand step (click `stExpandSidebarButton` when visible; no-op when
   the sidebar is open). Final run: PASS, all 8 sessions.

Harness conventions carried/extended: content-based readiness waits
(rendered traces / note caption / all-markers state), never fixed sleeps
alone; bridge identification in figure JSON = `mode "lines"` +
`hoverinfo "skip"` + `x.length == 2`; analytical = `mode "lines"` +
`hoverinfo != "skip"`; hidden tabs keep widgets in the DOM ⇒ scope to
visible elements; `apiObs` paginates (limit=500 + X-Total-Count) — never
conclude coverage from page 1 (U03 lesson); norm strips HTML tags from
Plotly titles; substring title→indicator mapping.

**Capture lesson (U04 re-taught):** viewport-only screenshots left the
Overview trends below the fold while every DOM assertion passed.
Supplementary chart-level captures (`probes/u041-overview-shots.js` →
`browser/u041-overview-charts-*.png`) were added for all three modes and
reviewed. "A passing DOM assertion is not a passing screen."

## Verification matrix — where each required scenario is covered

| Scenario | pytest (`tests/test_display_modes.py`) | Running-app browser (u041 session) |
|---|---|---|
| Dense annual | `bridge_pairs_dense_annual_empty`, `continuous_segments_dense_single_line_no_markers`, `connect_all_dense_zero_bridges_identical_traces` | USA Overview gdp/cpi/unemp (0 bridges); Comparison dense GDP (survey note OFF, 0 bridges) |
| Sparse survey | `bridge_pairs_survey_waves_exact_indices`, `continuous_segments_survey_matches_pinned_rule`, BRA acceptance ×3 | Country BRA + CHN account_ownership_pct (66 periods / 61 source gaps / 5 waves / 4 bridges); Comparison survey 10 countries |
| Monthly | `connect_all_monthly_gaps` | USA policy_rate 866 points / 0 nulls / 0 bridges, range 2016-08→2026-08 |
| Quarterly | `connect_all_quarterly_gaps` | — (synthetic; no quarterly selection in the default real-data flow) |
| Consecutive missing | `bridge_pairs_single_gap`, `bridge_pairs_multiple_consecutive_missing_one_pair`, `bridge_pairs_mixed_dense_and_gaps` | BRA survey gaps between waves |
| Leading/trailing NULLs | `bridge_pairs_leading_trailing_nulls_no_extension`, `connect_all_no_extension_beyond_observations` | USA unemp 31/66 nulls incl. leading/trailing → 0 bridges; full-history capture (1960–2025 axis, leading NULLs empty) |
| Single observation | `bridge_pairs_single_observation_empty`, `single_observation_all_modes` | — (no real single-observation selection; synthetic, see limitations) |
| All-missing | `bridge_pairs_all_missing_empty`, `all_missing_all_modes_no_bridges_no_markers`, `observed_points_dense_and_all_missing` | — (no real all-NULL latest-vintage selection; synthetic, U03 precedent) |
| Multiple countries | `connect_all_multi_country_per_country_bridges` | Comparison 10 countries: 10 analytical traces, 40 bridges, 10-entry legend, MEX endpoints [[2011,2014],[2014,2017],[2017,2022],[2022,2024]] |
| Frequencies | monthly + quarterly tests; `bridge_pairs` is frequency-agnostic index arithmetic | real annual + monthly series |
| Full-history | `dashboard_mode_persists_across_rerun_and_full_history`, `x_range_respected_in_every_mode` | country-fullhistory-connect-all (bridges stay inside observed span) |
| Mode switching | `dashboard_observed_points_switch`, `dashboard_connect_all_switch_bridges_and_note` | switches on Overview/Country/Comparison + mobile + restore-default |
| Reruns / persistence | persistence across rerun, full-history, country, indicator, tab (5 tests) | CHN switch + tab-navigation return keeps mode |
| Desktop + mobile | — | 1440×900 + 390×844 (sidebar switches, note visible in main area, scrollWidth == innerWidth) |
| Partition invariant | `bridge_pairs_partition_consecutive_observed_pairs` | — |
| Default identity | `default_mode_is_continuous_segments_identical_figure`, `connect_all_analytical_line_identical_to_default`, `connect_all_isolated_markers_identical_to_default` | continuous mode = no bridges, no note |
| No duplicated legend/hover | `observed_points_no_duplicate_isolated_traces`, `connect_all_bridges_no_hover_no_legend`, `observed_points_colors_and_legend` | 10-entry legend for 10 countries |
| Zero extra API requests | `dashboard_mode_switch_costs_no_api_request` (request counter) | 0 failed requests; mode switches are pure reruns |
| Tables/exports unchanged | `dashboard_tables_unchanged_across_modes` (CSV identity) | — |
| Layout/bands/zoom identity | `episode_overlays_and_layout_identical_across_modes`, `x_range_respected_in_every_mode` | ten-year ranges identical across modes; WHO band + citation preserved |

## BRA account-ownership acceptance (real dev-DB data, in-browser)

5 waves 2011/2014/2017/2021/2024 within the 66-period 1960–2025 grid, 61
source-confirmed gaps, vintage 2026-09-10:
- Observed Points → 5 markers, no segments.
- Continuous Segments → 5 markers (all isolated), no bridges.
- Connect All Observations → 5 markers + exactly 4 dashed bridges.
MEX's wave year is 2022 (not 2021) — its bridges end at 2022, verified per
endpoint in the Comparison session. Coverage caption identical across
modes. Captures reviewed: `browser/u041-display-modes-country-connect-all.png`,
`...comparison-connect-all.png`, `...country-fullhistory-connect-all.png`,
`...mobile-390x844.png`, supplementary Overview shots.

## Environment / services

- Permanent dev dir `~/Developer/macro-pulse` (resident clone; original
  iCloud repo preserved, untouched). venv `~/venvs/mp-dev` (Python 3.13,
  streamlit 1.68.0, plotly 7.2.0, pytest 9.2.0, ruff 0.17.7).
- uvicorn :8000 (pid 59501, health ok/database) + Streamlit :8130
  (restarted earlier this unit after view-module changes; log
  /tmp/u041-streamlit.log). No view-module changes after the final
  restart ⇒ no further restart needed for the passing smoke.
- Test env convention: `env -u NEON_DATABASE_URL -u FRED_API_KEY
  PYTHONPATH=src ~/venvs/mp-dev/bin/python -m pytest … -q -p no:cacheprovider`
  (full suite adds `--ignore-glob='tests/* 2.py'`).
- Browser: playwright-core from /tmp/node_modules + system Chrome;
  `DASH_URL=http://127.0.0.1:8130 API_URL=http://127.0.0.1:8000`.
- No paid AI request: "Generate briefing" visible but NEVER clicked in any
  session (`briefingGenerationTriggered:false` throughout).
