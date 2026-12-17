# U16.4 pinned worker contract (one wave, non-overlapping ownership)

UNIT=U16.4 TITLE="Chart System and Comparison" PREV=2be1493ea69831ea2a67a67b7d60bbc535b48117
Tag target: macropulse/r20261215a/U16.4. Branch innovationlab-upgrade.

## Ownership (no file overlap)
- Worker A: `src/macropulse/views/theme.py`, `src/macropulse/views/charts.py`,
  NEW `src/macropulse/views/chart_spec.py`. A may RUN any tests but must NOT
  edit any test file or any other product file. If an existing pinned test
  fails, A fixes its OWN code, never the assertion ("Never lower assertions").
- Worker B: NEW `tests/test_u16_4_chart_spec.py`,
  NEW `tests/test_u16_4_comparison_behavior.py`. B edits NO product code and
  NO existing test. B writes against this contract; tests that depend on A's
  new module or main's new button may fail until those land — expected.
- Main: `app/dashboard.py` wiring (recovery button + unsupported caption),
  additive label strings if needed, `scripts/smoke_browser.js` u164 session,
  all gates, Git checkpoint, receipt, Chinese summary. Main absorbs visual
  review (C) per agents cap.
- FROZEN 0-diff: `views/assembly.py`, `views/indexing.py`,
  `views/annual_comparison.py`, `views/pairing.py`, `views/regression.py`,
  `views/summary.py`, `views/labels.py` (existing texts), all existing tests,
  `features/*`, S03 schemas/API/briefing boundaries.

## A. Shared presentation (additive; unpinned surfaces only)
`theme.layout_update` currently pins: title x=0.01/xanchor left/system-ui
16/600/INK; paper rgba(0,0,0,0); plot SURFACE; exactly one y-axis (no
yaxis2/overlaying); margins l56 r24 t88 b40; NO legend/height/autosize config.
Identity tests (test_display_modes / test_indexed_views) compare builder
calls to each other via to_plotly_json — uniform layout changes survive.
test_theme does NOT pin margins/legend/height.

A adds, uniformly across line/bar/heatmap/scatter/revision builders:
1. Horizontal legend below the plot: `legend=dict(orientation="h",
   yanchor="top", y=-0.18, x=0.0, xanchor="left", font=dict(size=11))`.
   Per-trace `showlegend` semantics unchanged (single-series line stays
   showlegend=False; bar stays showlegend=False; bridges stay
   showlegend=False/hoverinfo="skip").
2. Bottom margin b=40 -> 76 to seat the horizontal legend; keep l56 r24 t88
   (t88 is episode-callout headroom, CALLOUT_Y=1.02). Add `autosize=True`.
3. Shared height token: line/bar/scatter/revision `height=420`; heatmap
   `height=max(300, 28*n_rows+140)` (n_rows = len(matrix)). Bar
   `show_periods` outside-text headroom preserved (t88 unchanged).
4. Focus identity already pinned (LINE_WIDTH_FOCUS 2.5 vs CONTEXT 1.75,
   RELIEF_DASH/SYMBOL ZAF dash/diamond MEX dot/square, focus annotation).
   A verifies, does not weaken. Country colors stay the closed 10-hue panel.
5. Heatmap missing cells stay `None` -> blank (PINNED
   test_heatmap_none_preserved_and_real_zero_colored). HEATMAP_COLORSCALE
   unchanged. No dual axes, no interpolation, raw traces/exports untouched.
6. Brazil account-ownership three modes unchanged: observed_points 0
   bridges, continuous_segments 0 bridges, connect_all 4 dashed bridges on
   the five-wave sample. Bridge logic (assembly.bridge_pairs) untouched.

A stop condition: focused suites pass UNMODIFIED —
`tests/test_theme.py tests/test_display_modes.py tests/test_comparison_views.py
tests/test_indexed_views.py tests/test_u16_presentation.py
tests/test_u16_dashboard.py` plus A's own chart_spec smoke (B owns the real
spec tests). Run with project venv
`~/venvs/mp-dev/bin/python -m pytest -q <files> -p no:cacheprovider` (project venv).
Return <=250 words: files changed, layout deltas, focused-test result.

## A. NEW pure module `views/chart_spec.py` (requirement 5)
Pure: NO Plotly, NO Streamlit, NO I/O, NO network. Reusable by macro AND
future market series. Calendar/adjacency supplied by series metadata (grid).

```python
class IncompatibleUnitsError(ValueError): ...

@dataclass(frozen=True)
class SeriesSpec:
    series_id: str
    unit: str            # canonical unit token
    frequency: str       # "annual"|"quarterly"|"monthly"|"session"
    calendar: str        # "macro"|"sessions"
    grid: tuple[str, ...]  # ordered period/session labels FROM METADATA

def validate_unit(units: Iterable[str]) -> str
    # all identical -> return it; mixed -> IncompatibleUnitsError naming
    # the distinct units; empty -> ValueError("no units supplied")

def traces_from_spec(spec, observations_by_series: dict[str, list[dict]],
                     order: list[str]) -> list[dict]
    # SAME trace dict shape as assembly.chart_traces:
    # {country, xs, ys, unit, hover:[{vintage,evidence_label,
    #  quality_grade,missing_reason}]}. Values positioned on spec.grid;
    # a grid position with no served row for that series is OMITTED from
    # xs (macro served-row semantics), a served row with value None keeps
    # None in ys. Latest vintage per (series,period) wins. Raw values, no
    # rounding. For a macro full-grid fixture this MUST equal
    # assembly.chart_traces(obs, order) exactly (B pins byte-equality).
    # For session grids, weekend/non-trading dates are NOT grid positions
    # -> consecutive sessions are adjacent -> no fabricated gap.

def format_value(value: float|None, unit: str, *,
                 missing_reason: str|None=None) -> str
    # None -> f"missing ({missing_reason})" or "missing (no record)".
    # round 2 decimals, strip trailing zeros/dot (4.20->"4.2", 4.00->"4").
    # small nonzero: if value!=0 and round(value,2)==0 -> show enough
    # decimals to be nonzero (max 6), e.g. 0.001->"0.001". -0.0 -> "0".

def format_change(delta: float|None, unit: str) -> str
    # None -> "n/a". PERCENT_UNITS family (import from views.overview) ->
    # "pp" suffix, else naming.unit_display(unit). Always 2 decimals with
    # explicit sign (+0.20 pp / -0.63 pp); delta==0 -> "0.00 pp" (no sign);
    # small nonzero override as format_value (+0.001 pp). Full raw
    # precision remains available separately (repr) — never lost.

def format_period(period: str, frequency: str) -> str
    # annual "2025-01-01"->"2025"; monthly "2026-09-01"->"Sep 2026";
    # quarterly "2025-04-01"->"2025 Q2"; session "2026-12-14"->"14 Dec 2026".
    # Malformed period/frequency -> ValueError. Pure string parsing.
```
`__all__` frozen literal listing the public names. A wires NOTHING into
dashboard (main owns wiring); the module is validated by B's tests and is
genuinely reusable because the EXISTING line_chart consumes its traces.

## Main. Dashboard wiring (requirement 3) — B tests against these pins
Comparison view, zero-coverage branch (where `empty_comparison_message`
renders, ~dashboard 1376-1380), AFTER the info message, when `covered` is
non-empty:
- `st.button(label, key="comparison-recover-covered", type="primary")`
- label = `f"Select {len(covered)} covered: {', '.join(covered)}"`
  (count + names; requirement 3 "prominent one-click action ... with count
  and names").
- on click: `st.session_state["comparison-countries"] = list(covered)`;
  `st.rerun()`. No silent replacement — selection changes ONLY on click.
- covered empty -> NO button (message already directs to another indicator).
- Existing preset row ("Default (3 covered)"/"US–China"/"All covered",
  keys comparison-preset-{key}) and ALL pinned message texts stay unchanged.

Partial-support caption (additive, when >=1 selected country IS covered and
>=1 is NOT, line/bar/heatmap views): after the chart,
`st.caption(f"Not covered for this indicator: {', '.join(unsupported)} "
            "(kept in selection; no values inferred).")`
unsupported = selected countries with no observed value for the indicator,
in selection order. Never drops them from the selection silently.

Stale-chart guard: recovery rerun must refresh the chart (B AppTest pins
post-click traces == covered selection). Mode is NOT a fetch cache-key
dimension (pinned) — display toggle triggers NO new API request (B pins).

## B. Tests (new files only)
`tests/test_u16_4_chart_spec.py` (~15): validate_unit identical/mixed/empty;
format_value/format_change/format_period pinned examples above (incl.
small-nonzero, negative-zero, None missing, pp vs unit); macro byte-equality
`traces_from_spec == assembly.chart_traces` on a 3-country monthly fixture
with a gap; TSTX second-series reuse — import
`from test_u16_3_market_adapter import SYNTHETIC_SESSIONS, load_market_test,
NON_TRADING_DATES` (pytest rootdir sys.path; if import fails under full
suite, fall back to a local copy of the fixture documented as TSTX-modelled).
Build session spec grid=("2026-12-14","2026-12-15"), calendar="sessions",
frequency="session", unit="index points"; latest-vintage-wins gives
ys=[100.25,101.5]; feed through EXISTING `views.charts.line_chart`:
default continuous_segments joins the two adjacent sessions (1 segment,
0 bridges); connect_all 0 bridges (no separated observations);
observed_points markers only; weekend 2026-12-12/13 NOT grid positions (no
gap, no forward-fill); after-close release vintage 2026-12-16 for 12-14
does NOT create a new grid position nor join an earlier close; 12-15 stays
101.5 (no backfill). Hover provenance preserved (4-col raw repr).

`tests/test_u16_4_comparison_behavior.py` (~12, AppTest): MIRROR
`tests/test_u16_dashboard.py` AppTest setup exactly (read-only, local API,
no DB writes, no new env). Pin: 1/3/10-country selections render; 10-country
line has 10 legend entries + horizontal legend + focus width 2.5 vs 1.75 +
focus annotation; empty intersection shows recovery button with count+names
and clicking it sets comparison-countries to covered + refreshes chart;
partial support shows the unsupported caption and keeps selection;
common-period bar default (mixed-latest unchecked) + latest opt-in shows
per-bar dates; annual basis excludes partial years (12/12 only); bars and
heatmap observed cells parity for the common period; chart hover customdata
full precision == table values; identical selection rerun -> identical
figure JSON; display-mode toggle -> NO additional API request (monkeypatch
client call counter); country/focus change updates annotation. Brazil
account-ownership three modes 0/0/4 re-pinned at builder level if not
already covered by test_display_modes (do not duplicate existing pins).

B stop condition: new tests written and collected; spec tests pass once A
lands; behavior tests pass once main lands. B runs its own files with the
project venv. Return <=250 words: test names/count, pass/fail state, any
contract ambiguity found (do NOT resolve by editing product code).

## Gates (main, final tree)
Focused chart+spec+behavior suites; FULL pytest
`env -u NEON_DATABASE_URL -u FRED_API_KEY python -m pytest -q
--ignore-glob='tests/* 2.py' -p no:cacheprovider` (baseline 2432 passed);
ruff check --extend-select I001 + format --check on owned/changed .py only;
`python -m macropulse.smoke`; local+staging API ok/database; u164 browser
session + full staging (21) and local (20) browser suites, zero captures.
Human path: 巴西切换三种连线，试不覆盖国家的恢复按钮，再比较年度柱状图.
No screenshots/traces/video. Fix and rerun failed gates before pushing.
GIT.md two-block checkpoint under bash; receipt outside commit; post-push
read-only cloud probe; Chinese summary; auto-proceed U16.5 per batch directive.
