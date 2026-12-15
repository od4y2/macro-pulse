# U05 — Comparison Controls and Charts: design contract

- Unit: U05, innovationlab-upgrade track · Run r20261215a · Remote origin
- Starting SHA / rollback target: `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2`
  (U04.1, tag `macropulse/r20261215a/U04.1`) — verified at gate 1: HEAD ==
  that SHA, tree clean, uvicorn :8000 + Streamlit :8130 both HTTP 200.
- Unit prompt: `prompts/MacroPulse_Upgrade/U05_Comparison_Controls_and_Charts.md`
- Execution: main orchestrator + 2 subagents (directive: U05 main+2).
  Only the main agent performs Git operations. This file is the pinned
  shared interface contract; subagents must not redesign it or expand
  scope. Deviations are reported, not silently taken.

## Requirements (from the unit prompt)

1. Default to at most three covered countries. Keep custom selection; add
   documented presets including US–China where available.
2. Add line, common-period bar and country-by-time heatmap views. Reuse
   the heatmap on Overview.
3. Show units, common dates, missing cells and accessible text
   equivalents. Keep missing distinct from zero. A separate
   latest-available mode (optional) must disclose actual dates. Keep
   selections stable across view changes.
4. Preserve units, dates, metadata, quality flags and missingness.
   Isolate synthetic fixtures.

Tests: normal, boundary, missing, invalid; one / three / ten economies;
missing country; unequal final dates; no shared period; heatmap cells vs
the source table; chart labels after switching modes.
Acceptance: a user can compare a common period without silently mixing
dates or units; empty comparisons explain how to recover.

## Real-data facts pinned at design time (running API, frozen dev DB)

- Registered country order (`/countries`): BRA, CHN, DEU, GBR, IND, JPN,
  KOR, MEX, USA, ZAF (alphabetical). Indicator order (`/indicators`):
  account_ownership_pct first, policy_rate ninth; 12 indicators.
- Periods are full ISO dates ("1960-01-01", monthly "2026-08-01").
- account_ownership_pct: all 10 economies covered; 66-period grid
  1960–2025; 5 survey waves (MEX 2022 instead of 2021); 61 source gaps.
  → default selection = first 3 covered in registration order =
  **BRA, CHN, DEU**; common observed periods 2011/2014/2017/2021/2024.
- policy_rate: USA-only coverage → default selection = **[USA]**.
  Adding BRA (custom) gives a real-data missing-country + no-common-
  period case (BRA has zero rows).
- gdp_real_growth / cpi_inflation / unemployment_rate: all 10 covered.

## File ownership (non-overlapping; main owns everything else)

- **Subagent B (data/economics):** `src/macropulse/views/assembly.py`,
  `src/macropulse/views/summary.py`, `src/macropulse/views/labels.py`,
  NEW `tests/test_comparison_assembly.py`.
- **Subagent A (frontend/visualization):**
  `src/macropulse/views/charts.py`, `src/macropulse/views/theme.py`,
  `app/dashboard.py`, NEW `tests/test_comparison_views.py`,
  `scripts/smoke_browser.js`.
- **Main:** integration review, existing-test fixes if any, all other
  tests, docs, evidence, services for final gates, ALL Git operations.

Phase 1 (parallel): B implements the pure helpers + text + pure tests;
A implements chart builders + theme token + builder tests + harness
(no dashboard wiring yet — it imports B's helpers).
Phase 2 (A, after B lands): dashboard wiring + AppTest wiring tests +
harness debugging against the restarted app. Main integrates and runs
the full gates.

## Contract 1 — pure helpers (B, `views/assembly.py`)

All pure: no I/O, no clock, no streamlit/plotly import. Observations are
the client's latest-vintage records (fields as served: indicator_id,
country_iso3, period, value, unit, frequency, vintage, evidence_label,
quality_grade, missing_reason, source{...}, release_time,
retrieval_time). "Observed" = `value is not None` (same rule as
coverage_counts; evidence_label is NOT filtered here). Values are never
rounded, converted, imputed or zero-filled.

```python
def covered_countries(observations: list[dict], country_order: list[str]) -> list[str]:
    # Countries of country_order with >= 1 observed row, order preserved.

def comparison_presets(covered: list[str], registered: list[str]) -> list[dict]:
    # Ordered available presets; each {"key", "label", "countries", "help"}:
    #  1. key "default",     label "Default (3 covered)", countries covered[:3]
    #     (only when covered non-empty)
    #  2. key "us-chn",      label "US–China" (EN DASH U+2013),
    #     countries ["USA", "CHN"] (only when BOTH registered; coverage
    #     not required — "where available" = registered)
    #  3. key "all-covered", label "All covered", countries list(covered)
    #     (only when covered non-empty)
    # help strings document membership (one sentence each).

def common_observed_periods(observations: list[dict], country_order: list[str]) -> list[str]:
    # Sorted periods where EVERY country in country_order has an observed
    # row. [] when country_order empty or no such period. A selected
    # country with zero rows makes the result empty (honest, never
    # silently dropped).

def latest_common_period(observations: list[dict], country_order: list[str]) -> str | None:
    # max(common_observed_periods) or None.

def latest_observed_by_country(observations: list[dict], country_order: list[str]) -> dict[str, dict | None]:
    # Per country: the observed row with max period (tie-break: max
    # vintage); None when the country has no observed row. Keys = every
    # country in country_order.

def common_period_bars(observations: list[dict], country_order: list[str], period: str) -> list[dict]:
    # One entry per country OBSERVED at period, in country_order order;
    # countries not observed there are excluded (caller names them).

def latest_available_bars(observations: list[dict], country_order: list[str]) -> list[dict]:
    # Entries from latest_observed_by_country, None skipped, order kept.

# Bar entry shape (both builders): value is NEVER None here.
# {"country": str, "period": str, "value": float, "unit": str,
#  "vintage": str, "evidence_label": str, "quality_grade": str}

def heatmap_matrix(observations: list[dict], country_order: list[str]) -> dict:
    # {
    #  "periods": sorted union of served periods (ALL rows, incl. NULL),
    #  "countries": list(country_order),   # even row-less countries
    #  "z": [[float | None]],              # [country][period]; raw value
    #                                      # or None — NEVER 0 for missing
    #  "cells": [[{                        # same shape as z
    #     "state": "observed" | "source_no_data" | "no_record",
    #     "value": float | None,
    #     "vintage": str | None, "evidence_label": str | None,
    #     "quality_grade": str | None, "missing_reason": str | None,
    #  }]],
    #  "unit": str | None,                 # the single served unit; None
    #                                      # when empty or mixed
    # }
    # source_no_data = row exists with NULL value (reason carried);
    # no_record = no row at all (vintage/evidence/quality None).
    # Cell identity with comparison_matrix is a REQUIRED tested property:
    # z[j][i] is None exactly when comparison_matrix row periods[i],
    # column countries[j] is "missing"/"missing (reason)"; otherwise
    # _fmt_value(z[j][i], reason) == that cell string.
    # Empty input: periods [], z/cells = one empty list per country.
```

## Contract 2 — text (B, `views/summary.py` + `views/labels.py`)

Exact constants (A's dashboard/harness/tests assert them verbatim):

```python
# labels.py
LATEST_AVAILABLE_NOTE = (
    "Latest-available mode: each bar is that country's own latest observed "
    "period - the dates differ across countries and are shown on every bar. "
    "This is not a common-period comparison."
)
HEATMAP_ENCODING_NOTE = (
    "Rows are countries, columns are every served period. Colored cells are "
    "observed values (hover for value and provenance); blank cells are "
    "missing - never zero."
)

def common_period_caption(period: str) -> str:
    # f"Common period: {period} - the latest period observed for every "
    # f"selected country. No dates are mixed."

def mixed_units_message(units) -> str:
    # Names the served units; says a shared axis/color scale would
    # mislead, so only the tables are shown.

def empty_selection_message() -> str:
    # "Select at least one country" + recovery: press a preset
    # (Default / US–China / All covered) or pick countries manually.
```

```python
# summary.py (match the existing plain-text summary style; full-precision
# values like comparison_text_summary; no rounding unless that module
# already rounds — read it first)
def bar_text_summary(entries: list[dict], mode: str, meta: dict) -> str:
    # mode "common" | "latest". One plain-text sentence/line per country:
    # value + period (+ unit). Component-free fallback rendered BEFORE
    # the bar chart.

def heatmap_text_summary(matrix: dict) -> str:
    # Counts only: N countries × M periods; K observed cells, L missing
    # cells (never zero). No table reference (Overview reuses it).

def empty_comparison_message(all_obs: list[dict], selected: list[str], indicator_id: str) -> str:
    # When the filtered selection has NO rows: name the selected
    # countries without rows, say whether the indicator has any coverage
    # at all, and give concrete recovery (press "All covered" /
    # "Default (3 covered)" preset, select a covered country, or choose
    # another indicator). Never infer values.

def no_common_period_message(observations: list[dict], country_order: list[str]) -> str:
    # Name each selected country's last observed period (or "no observed
    # value"), state that no period is observed for ALL selected
    # countries, and give recovery: switch to Line or Country-by-time
    # heatmap (each country's own dates + named gaps), deselect
    # uncovered countries, choose another indicator, or use the
    # latest-available bar mode (which discloses each bar's date).
```

## Contract 3 — chart builders (A, `views/charts.py` + `views/theme.py`)

charts.py keeps its rule: plotly + pure view helpers only, NO streamlit
import, no app code at import. U04.1 display-mode vocabulary is UNCHANGED
and remains the single source of truth; bar and heatmap are EXCLUDED
chart types (they never take display modes — pinned U04.1 policy).

```python
COMPARISON_VIEWS = ("line", "common_period_bar", "heatmap")
COMPARISON_VIEW_LABELS = {           # insertion order = UI order
    "line": "Line",
    "common_period_bar": "Common-period bar",
    "heatmap": "Country-by-time heatmap",
}
def comparison_view_for_label(label: str) -> str:  # unknown -> ValueError

def bar_chart(entries: list[dict], title: str, yaxis_title: str,
              show_periods: bool = False) -> go.Figure:
    # ValueError on empty entries (explicit states are the caller's job).
    # go.Bar: x = country ISO3 in entry order; y = RAW values (negative
    # values draw below the zero baseline — never shifted); marker color
    # = series_style(country, False)["color"] (entity palette, relief
    # dash not applicable to bars); text = each entry's period when
    # show_periods else no text; textposition "outside" when text.
    # customdata per bar: [period, vintage, evidence_label, quality_grade];
    # hovertemplate shows country, period, value, vintage, evidence,
    # quality (provenance identical to the line hover contract).
    # layout via theme.layout_update(title, yaxis_title). NO episode
    # bands (categorical single-period axis — documented exclusion).

def heatmap_chart(matrix: dict, title: str, unit_title: str) -> go.Figure:
    # ValueError when matrix has no periods or no countries.
    # go.Heatmap: x = matrix["periods"] (exact served strings), y =
    # matrix["countries"], z = matrix["z"] (None preserved -> blank
    # cell; a real 0.0 is a COLORED cell — missing != zero).
    # colorscale = theme.HEATMAP_COLORSCALE; colorbar title = unit_title;
    # xgap = ygap = 1; hoverongaps = True; NO zmin/zmax override (auto
    # range over observed values only).
    # Per-cell hover from matrix["cells"]: observed -> repr(value) +
    # vintage/evidence/quality; source_no_data -> "missing (<reason>)";
    # no_record -> "missing (no record)". Hover never fabricates a value.
    # layout via theme.layout_update; y axis ticks are the ISO3 codes;
    # the unit lives on the colorbar title + caller captions.
```

theme.py: add `HEATMAP_COLORSCALE` — a sequential, muted scale built
from the existing validated tokens (e.g. SURFACE -> a cool mid tone ->
ACCENT). No new hue families; respect tests/test_theme.py palette
constraints (read it). Document the stops.

## Contract 4 — dashboard wiring (A, phase 2, `app/dashboard.py`)

Comparison tab order (widget labels/keys pinned; existing labels kept
where stated so current tests/harness keep working):

1. `st.selectbox("Indicator", ...)` — unchanged label/options/help.
2. Fetch ALL latest-vintage observations for the indicator (the existing
   cached `fetch_observations(API_URL, comparison_indicator, None,
   vintage_mode="latest")`) BEFORE the country widgets — coverage drives
   the default. Spinner kept. Failure behavior unchanged.
3. `covered = covered_countries(all_obs, list(country_labels))`;
   `presets = comparison_presets(covered, list(country_labels))`.
4. Preset buttons (only available ones), keys
   `comparison-preset-default` / `comparison-preset-us-chn` /
   `comparison-preset-all-covered`, labels EXACTLY the preset labels
   ("Default (3 covered)", "US–China" en dash, "All covered"), help =
   preset help. On press: set
   `st.session_state["comparison-countries"] = preset["countries"]` then
   `st.rerun()`. A caption documents the default rule (first three
   covered economies in registration order; at most three) and each
   preset's membership.
5. `st.multiselect("Countries", list(country_labels),
   key="comparison-countries", format_func=...)` — NO default param;
   initialize once:
   `if "comparison-countries" not in st.session_state:
   st.session_state["comparison-countries"] = (covered[:3] or
   list(country_labels)[:3])` (documented fallback: zero coverage shows
   an honest no-data state instead of an empty widget; still ≤ 3).
   Selection persists across indicator AND view changes (stable key).
6. Empty selection → `st.info(empty_selection_message())`; nothing else.
7. Focus selectbox — EXACT existing label "Focus country (heavier line +
   direct label)", no key (existing identity behavior), options =
   current selection, index=0. Applies to the LINE view only (help text
   says so); rendered in every view so identity is stable.
8. `obs` = all_obs filtered to the selection. Empty →
   `st.info(empty_comparison_message(all_obs, selected, indicator))`
   (recovery included); no charts/tables.
9. Unit guard: `len({o["unit"] for o in obs}) > 1` →
   `st.warning(mixed_units_message(units))`, NO chart in any view;
   matrix + coverage tables still render.
10. Full-history checkbox — EXACT existing key
    `f"comparison-full-history-{comparison_indicator}"`, rendered in
    ALL views (help: chooses the LINE window; the heatmap always spans
    the full served grid; the bar ignores it). State survives view
    switches because it is always rendered.
11. View radio: `st.radio("Chart view",
    list(COMPARISON_VIEW_LABELS.values()), horizontal=True,
    key="comparison-view", index=0)`.
12. `st.caption(SUMMARY_PREAMBLE)` + the view's text summary
    (component-free fallback FIRST, U02 pattern):
    line → existing `comparison_text_summary(obs, selected,
    indicator_by_id)`; bar → `bar_text_summary(entries, mode, meta)`;
    heatmap → `heatmap_text_summary(matrix)`.
13. View branch:
    - **line**: the EXISTING chart code unchanged (traces, x_range from
      full-history, `line_chart(..., display_mode=display_mode)`, key
      `comparison-view-chart`, connect-all note, episode bands,
      coverage/survey/chart/missingness captions). U04.1 modes apply.
    - **common_period_bar**:
      - latest-available checkbox (bar view only): label "Latest
        available per country (shows each bar's own date)", key
        `f"comparison-latest-available-{comparison_indicator}"`,
        default False. (Bar-specific option; re-entering the bar view
        starts at the safe common-period default — documented.)
      - OFF: `period = latest_common_period(obs, selected)`; None →
        `st.info(no_common_period_message(obs, selected))`, no chart.
        Else `common_period_bars`, `bar_chart(entries,
        title=wrap_title(display_name(...)) + f" · common period
        {period}", yaxis_title=unit_display(unit), show_periods=False)`,
        key `comparison-bar-chart`, caption
        `common_period_caption(period)`.
      - ON: `latest_available_bars`; empty → honest info (no observed
        value anywhere; recovery). Else `bar_chart(..., title=... +
        " · latest available per country", show_periods=True)`, caption
        `LATEST_AVAILABLE_NOTE`, plus a caption naming selected
        countries with no observed value ("no bar drawn - never zero").
    - **heatmap**: `matrix = heatmap_matrix(obs, selected)`;
      `heatmap_chart(matrix, title=wrap_title(display_name(...)),
      unit_title=unit_display(unit))`, key
      `comparison-heatmap-chart`; caption `HEATMAP_ENCODING_NOTE` +
      "The matrix table below is the text equivalent of the heatmap."
      + grid span disclosure (first/last served period).
    - Bar/heatmap draw NO episode bands and take NO display mode
      (excluded chart types). Data-level captions (coverage_caption,
      survey note, chart_caption, missingness_note) still render below
      every view — they describe the data, not the chart.
14. Matrix table + coverage/freshness table + the "Reading the chart"
    caption (updated to describe the three views + presets) — unchanged
    structure, rendered under EVERY view. Table content is byte-identical
    across views (tested).

Overview (same file): after the Ten-year trends section, before "Where
to go next", add `with st.expander("Country-by-time heatmaps"):` — one
heatmap per AVAILABLE headline card for the selected economy, 2×2
columns, reusing `heatmap_matrix(rows_i, [overview_iso3])` +
`heatmap_chart`, keys `f"overview-heatmap-{indicator_id}"`, titles =
card titles, unit on colorbar; shared `HEATMAP_ENCODING_NOTE` caption +
per-heatmap `coverage_caption(rows_i)` (the accessible text equivalent
on Overview; the cards above carry the values). Uses the ALREADY fetched
overview_obs — zero extra API requests. Unavailable series get no
heatmap (named by the existing Unavailable card). No SUMMARY_PREAMBLE
caption inside (the existing count-of-4 test must keep passing).

Cache neutrality: neither the view nor the latest-available flag is a
fetch cache-key dimension — switching views costs ZERO extra API
requests (tested with a request counter, U04.1 precedent).

## Contract 5 — browser harness (A, `scripts/smoke_browser.js`)

- NEW `u05-comparison` session (desktop 1440×900 + mobile 390×844
  section), content-based waits, per-attempt logs to DISTINCT files
  (U04.1 lesson). Verify against the paginating API (limit=500 +
  X-Total-Count — never page 1 alone):
  1. Default selection ≤ 3 covered (account default = BRA, CHN, DEU;
     3 analytical traces, names match).
  2. Presets: US–China → exactly USA+CHN; All covered → 10; Default →
     BRA/CHN/DEU. Buttons documented (help/caption present).
  3. View switch Line → Common-period bar: bar count == selection,
     common period == independently computed latest common observed
     period, bar values == API values, caption names the period;
     selection UNCHANGED after the switch. → Country-by-time heatmap:
     z cells == API identity (observed values raw, missing null),
     y == selected countries, x == union grid; encoding note visible;
     selection unchanged. → back to Line: same countries, U04.1 mode
     still honored.
  4. Latest-available toggle: every bar's text == that country's own
     latest observed period from the API; LATEST_AVAILABLE_NOTE
     visible; toggle OFF returns the common period.
  5. Missing country / no common period (real data): policy_rate,
     custom-add BRA → bar view shows the no-common-period recovery
     (names USA's last observed period, BRA none); heatmap shows BRA's
     blank row; matrix column all "missing".
  6. Empty selection recovery: deselect all → info with recovery text.
  7. Overview heatmap expander: USA → 4 heatmaps (keys), z identity for
     at least gdp; BRA → policy heatmap absent (Unavailable card), 3
     heatmaps; no extra API requests on open.
  8. Mobile: radio usable, bar + heatmap render, scrollWidth ==
     innerWidth, captures reviewed.
  9. Captures per step incl. scroll-into-view chart-level shots
     (viewport-only lesson); review them — a passing DOM assertion is
     not a passing screen.
- UPDATE existing sessions for the new default (do NOT weaken
  assertions): u04 comparison flow + u041-display-modes 10-country
  sections must first press "All covered" (exercises the preset), then
  keep EVERY existing expectation (10 analytical traces, 40 bridges,
  MEX endpoints [[2011,2014],[2014,2017],[2017,2022],[2022,2024]],
  10-entry legend, coverage captions). Check `assertCoverageCaption`
  and any helper that assumed the all-countries default — make them
  read the ACTUAL selection or set it explicitly.
- All 8 existing sessions must still pass (regression). Generate
  briefing NEVER clicked (paid LLM).

## Contract 6 — tests

- B: `tests/test_comparison_assembly.py` — pure helpers, isolated
  synthetic fixtures (`evidence_label="synthetic"`), independently
  calculated expectations. Required scenarios: one / three / ten
  economies; missing country (zero rows); unequal final dates; no
  shared period; empty input; empty country_order; covered ordering;
  preset availability (US–China absent when CHN unregistered);
  heatmap-vs-comparison_matrix cell-by-cell identity (observed /
  source_no_data / no_record); latest tie-break; bar entry exclusion;
  text helpers (recovery content, exact constants, date disclosure).
- A: `tests/test_comparison_views.py` — phase 1: builder tests on plain
  synthetic entry/matrix dicts (vocabulary, raw values, entity colors,
  provenance hover, show_periods, None≠0, colorbar unit, empty raises,
  1/3/10 countries). Phase 2: AppTest wiring (MockTransport pattern from
  tests/test_display_modes.py: dash_env, _page with X-Total-Count,
  cr.boot no-op, MACROPULSE_API_URL=http://test, cache clear): default
  ≤3 covered, presets, custom selection stability across views/reruns/
  indicator change, common-period identity, latest-available disclosure,
  no-common-period recovery, missing country, mixed units guard, empty
  selection + empty obs recovery, heatmap-figure-vs-table identity,
  tables byte-identical across views, zero extra API requests on view
  switch, Overview expander heatmaps (USA 4 / BRA 3), line view honors
  display modes while bar/heatmap never carry bridges.
- Existing tests: the synthetic panels serve 1–2 countries, so the ≤3
  covered default keeps them green (verified by reading them at design
  time). If any existing test legitimately breaks on the NEW default,
  main updates it to the new contract — never weakens missing-data
  assertions. Baseline: 944 passing + 1 known third-party warning;
  no test-count reduction allowed.

## Conventions / prohibitions (both subagents)

- Repo `/Users/henryliu/Developer/macro-pulse`, venv `~/venvs/mp-dev`.
  Focused tests only (your own file):
  `env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-dev/bin/python -m pytest tests/<your file> -q -p no:cacheprovider`
  NO full-suite runs (main runs the integration gate).
- Scoped lint at the end: `~/venvs/mp-dev/bin/ruff check <your changed
  .py files>` and `ruff format --check` — both exit 0. Repo-wide
  pre-existing drift is out of scope.
- NO Git operations of any kind (main only). No edits outside owned
  files. No API/schema/connector/DB changes. No new dependencies. No
  paid AI requests. No architecture redesign, no scope expansion.
- B: do not restart services. A phase 2: may restart Streamlit :8130
  (inspect the running process first, replicate its args; log
  /tmp/u05-streamlit.log); uvicorn :8000 untouched.
- Never fabricate results. Report: changed files, implemented signatures
  (any contract deviation explicitly), focused test count + verbatim
  summary line, ruff results, limitations.

## Execution log (append-only)

- 2026-12-16 (interrupted session): gate 1 verified (HEAD ==
  809ae92e1ca7a04de00d1f37d278f60b96c1b4c2 == peeled tag
  macropulse/r20261215a/U04.1, tree clean, uvicorn :8000 + Streamlit
  :8130 HTTP 200); this design contract pinned; previous-good-sha.txt
  written. Session interrupted BEFORE any code change (git status at
  resume: only untracked evidence/U05/).
- 2026-12-16 (resume): gate 1 RE-VERIFIED from the permanent directory
  ~/Developer/macro-pulse: `git rev-parse HEAD` ==
  809ae92e1ca7a04de00d1f37d278f60b96c1b4c2; branch
  innovationlab-upgrade up to date with origin; tree clean except
  untracked evidence/U05/; `GET :8000/health` ==
  {"status":"ok","data_mode":"database"}; `GET :8130` == HTTP 200.
  No completed work repeated (U01-U04.1 untouched).
- 2026-12-16 (resume): Phase 1 dispatched as REAL parallel execution
  per the standing directive (U05 main+2): subagent B (data/economics —
  assembly.py/summary.py/labels.py + tests/test_comparison_assembly.py)
  and subagent A (frontend — charts.py/theme.py +
  tests/test_comparison_views.py builder tests + smoke_browser.js
  harness code, NO dashboard wiring in phase 1) launched concurrently
  with the pinned contracts above and non-overlapping file ownership.
  Only the main agent performs Git operations. Agent completion
  reports are recorded in test-results.md as the parallel-execution
  evidence. Phase 2 (A: dashboard wiring + AppTest wiring tests +
  harness debugging against the restarted :8130) starts only after B
  lands and main reviews its report.
- 2026-12-16: B landed (79 new tests; additive-only diff; main review
  PASS). A Phase 1 landed (39 builder tests + harness code; 107 focused;
  one reviewed deviation: HEATMAP_COLORSCALE starts at SELECTED so a
  real 0.0 never looks like a blank missing cell). Phase 2 authorized
  and completed by A (Contract-4 wiring + 15 AppTest wiring tests +
  five diagnosed browser attempts, final PASS exit 0, nine sessions).
- 2026-12-16: main integration gates green (focused 350; full 1077 =
  944+79+54, 1 known warning; smoke ok/database; scoped ruff 8 files;
  API layer 0 diff; secret scan clean). Main's capture review caught
  one cosmetic defect (preset help "All 1 covered economies") — fixed
  in assembly.py (pluralization), pre-fix browser evidence preserved,
  ALL gates + browser smoke re-run green, corrected caption verified
  on screen. Streamlit :8130 restarted from mp-dev for the module
  change (pid inspected; uvicorn :8000 untouched). Checkpoint follows.