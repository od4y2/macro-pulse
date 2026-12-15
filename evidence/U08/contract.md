# U08 — Regression and Period Comparison: pinned shared contract

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · strategy main + 2
subagents (B statistics engine, A frontend views). Pinned BEFORE dispatch. ONLY
main performs Git operations; subagents perform NO Git operations. Non-overlapping
file ownership. Main reviews BOTH full diffs against this contract before
integration (the U05/U06/U07 capture-review lesson).

Objective: "Quantify relationships and compare historical windows descriptively."
Acceptance: "Fits and intervals agree with reference within documented tolerance.
Unsupported estimates are labeled and no causal claim is made." U08 is REGRESSION
+ PERIOD COMPARISON ONLY — it consumes the U07 paired sample and adds Pearson r,
OLS-with-intercept, fitted line, R², n, a labeled 95% slope interval where valid,
and editable historical-window comparison. U09 owns revisions; U10 owns replay;
U11 owns the briefing. NO causal claim anywhere; association is descriptive.
Serial correlation / trends / structural change are disclosed; significance is
NEVER inferred from slope differences alone.

## File ownership (non-overlapping)

- B ("u08-regression"): NEW `src/macropulse/views/regression.py`; NEW
  `tests/test_regression.py`. Nothing else.
- A ("u08-regression-views"): APPEND `src/macropulse/views/charts.py`
  (`add_fit_line` ONLY, append-only; scatter_chart + DISPLAY_MODES +
  COMPARISON_VIEWS + line/bar/heatmap UNCHANGED); APPEND
  `src/macropulse/views/labels.py`; APPEND `src/macropulse/views/summary.py`;
  NEW `tests/test_regression_views.py`. Nothing else.
- main: `app/dashboard.py` (Research lab regression panel + window comparison);
  NEW `tests/test_regression_lab.py`; `scripts/smoke_browser.js` (u08 session +
  stale-comment refresh, assertions UNCHANGED); evidence/U08/*; state docs; Git
  checkpoint. NOTHING else.

No agent edits `api/` (pinned S03 schemas 0 diff; whole API layer 0 diff), the
catalog, the metrics layer, `views/pairing.py` (U07, frozen), or another agent's
files. The U07 pairing engine and the metrics calendar primitive are REUSED,
never re-derived.

## Reused primitives (single source of truth — do not re-derive)

- `macropulse.views.pairing.PairSample` / `PairedPoint` (U07, frozen). U08 reads
  `sample.points` (tuple of PairedPoint), `sample.frequency`, `sample.mode`,
  `sample.x_unit`/`y_unit`, `sample.x_indicator`/`y_indicator`,
  `sample.date_range`, `sample.matched_y_periods`. Each PairedPoint exposes
  `x_value`, `y_value` (float, both observed), `x_period`, `y_period` (ISO str),
  `country_iso3`, units/vintage/evidence/quality (travel UNTOUCHED).
- `macropulse.views.assembly._fmt_value` / `MISSING` for full-precision cell text.
- `macropulse.views.theme` tokens + `series_style` for the fit-line color (A).
- `math.fsum` for compensated sums (CPython 3.13) — B uses it for Sxx/Syy/Sxy/SSE.
- numpy is AVAILABLE in the test venv (scipy/statsmodels are NOT). The independent
  interval reference is `numpy.polyfit(x, y, 1, cov=True)` (slope SE = sqrt(cov[0,0]))
  + published Student-t 97.5th-percentile constants. B's IMPLEMENTATION must use a
  DIFFERENT code path (manual Sxy/Sxx + an incomplete-beta inverse t quantile), so
  the test cross-check is genuinely independent.

## B — `views/regression.py` public contract (pure; NO streamlit/plotly import)

Imports: math, dataclasses.dataclass, typing.Sequence,
`from macropulse.views import pairing`, `from macropulse.views.assembly import
MISSING, _fmt_value`. (NO numpy import in the implementation — numpy is the TEST
reference only.)

### Closed status vocabulary (EXACT)
```
FIT_STATUSES = (
    "ok",                # n>=3, Sxx>0, Syy>0, df>=1: every estimate defined
    "insufficient_df",   # n==2, Sxx>0, Syy>0: slope/intercept/r/R² defined (R²=1),
                         #   df==0 -> SE/CI suppressed (None), labeled
    "constant_x",        # n>=2, Sxx==0: slope/intercept/r/R²/SE/CI all None
    "constant_y",        # n>=2, Sxx>0, Syy==0: slope=0.0, intercept=mean(Y),
                         #   r/R²/SE/CI None (zero Y variance -> correlation undefined)
    "insufficient_n",    # n==1: only n defined; everything else None
    "empty",             # n==0: only n defined; everything else None
)
CI_LEVEL = 0.95
COVARIANCE_ESTIMATOR = (
    "Sample covariance with the (n-1) denominator ( unbiased sample covariance ); "
    "Pearson product-moment r = cov(X,Y) / (s_X * s_Y) using the same (n-1) sample "
    "standard deviations. OLS slope = Sxy / Sxx with Sxy = sum((x-xbar)(y-ybar)), "
    "Sxx = sum((x-xbar)^2); intercept = ybar - slope*xbar."
)
OLS_ASSUMPTIONS = (
    "Classical linear model: linearity in parameters, exogeneity E[error|X]=0, "
    "homoskedastic errors, and no serial correlation for the slope standard error "
    "to be valid; the exact Student-t interval additionally assumes normally "
    "distributed errors. Time-series pairs are serially correlated and trending, "
    "so the standard error and interval are DESCRIPTIVE, not reliable inference. "
    "R² = 1 - SSE/SST (equals r² for simple OLS with intercept)."
)
SAMPLE_POLICY = (
    "The U07 paired sample: both legs observed, one max-vintage row per "
    "(country, period), transforms applied before pairing on exact calendar keys; "
    "missing legs are excluded, never zero-filled or interpolated. n is the number "
    "of pairs. Window membership is by the Y observation year (inclusive)."
)
```
(Exact wording above is pinned; A embeds these constants verbatim in notes.)

### Frozen dataclasses (EXACT field names/order)
```
@dataclass(frozen=True)
class RegressionFit:
    n: int
    status: str                  # one of FIT_STATUSES
    slope: float | None
    intercept: float | None
    pearson_r: float | None
    r_squared: float | None
    slope_std_err: float | None
    slope_ci_low: float | None
    slope_ci_high: float | None
    df: int                      # max(n-2, 0)
    ci_level: float              # CI_LEVEL (0.95)
    x_mean: float | None         # None when n==0
    y_mean: float | None
    sxx: float | None            # None when n<2
    syy: float | None
    sse: float | None            # residual SS; None when slope undefined
    note: str                  # human-readable status explanation (closed per status)

@dataclass(frozen=True)
class Window:
    label: str                 # e.g. "1990-2007" (ASCII hyphen; A may en-dash for display)
    start_year: int
    end_year: int | None       # None == "latest" (resolve to max Y year in the sample)

@dataclass(frozen=True)
class WindowFit:
    window: Window
    nominal_start_year: int
    nominal_end_year: int | None     # the requested end (None == latest)
    resolved_end_year: int | None    # latest -> max Y year; None when sample empty
    actual_start_year: int | None    # min Y year with a pair inside the window
    actual_end_year: int | None      # max Y year with a pair inside the window
    fit: RegressionFit
```

### Functions (EXACT signatures)
```
def student_t_ppf_975(df: int) -> float:
    # Two-sided 95% Student-t critical value = the 97.5th percentile of t_df.
    # df integer >= 1 (df<=0 or non-int raises ValueError). Implemented via the
    # regularized incomplete beta function I_x(a,b) (Lentz continued fraction,
    # math.lgamma) + bisection on t: CDF(t)=1-0.5*I_{df/(df+t^2)}(df/2, 1/2)=0.975.
    # MUST agree with published constants within 1e-6 (tests pin df=1,2,3,4,5,
    # 10,15,16,17,30,32,60,120). NO scipy. Deterministic.

def fit_ols(xs: Sequence[float], ys: Sequence[float]) -> RegressionFit:
    # len(xs)!=len(ys) raises ValueError. Pure; math.fsum sums. Status precedence:
    #   n==0 -> empty; n==1 -> insufficient_n;
    #   n>=2: Sxx==0 -> constant_x (all estimates None except n/df/means/sxx/syy);
    #         else Syy==0 -> constant_y (slope=0.0, intercept=ybar, r/R²/SE/CI None);
    #         else df==0 (n==2) -> insufficient_df (slope/intercept/r/R² defined,
    #              r=sign(slope)*1.0, R²=1.0, SE/CI None);
    #         else ok (slope=Sxy/Sxx, intercept=ybar-slope*xbar, r=Sxy/sqrt(Sxx*Syy),
    #              R²=1-SSE/SST, SSE=sum((y-yhat)^2), SE=sqrt(SSE/df)/sqrt(Sxx),
    #              t=student_t_ppf_975(df), CI=slope +/- t*SE).
    # Perfect fit (SSE==0, n>=3): SE=0, CI=[slope,slope] (degenerate, status ok,
    #   note names the perfect fit). Never fabricate an interval when df<1.

def fit_sample(sample: pairing.PairSample) -> RegressionFit:
    # xs=[p.x_value for p in sample.points], ys=[p.y_value ...] in sample order;
    # delegates to fit_ols. The sample carries units/metadata; the fit is on the
    # paired values. n==len(sample.points).

def fitted_line(fit: RegressionFit, x_values: Sequence[float]) -> tuple[tuple[float, float], tuple[float, float]] | None:
    # ((xmin, yhat(xmin)), (xmax, yhat(xmax))) spanning min/max of x_values when
    # slope AND intercept are not None and x_values non-empty; else None.
    # yhat(x)=intercept+slope*x. A uses this for the overlay endpoints.

def default_windows() -> tuple[Window, ...]:
    # (Window("1990-2007",1990,2007), Window("2008-2019",2008,2019),
    #  Window("2020-latest",2020,None))

def compare_windows(sample: pairing.PairSample, windows: Sequence[Window]) -> tuple[WindowFit, ...]:
    # GUARD: window comparison requires compatible ANNUAL within-country data:
    #   sample.frequency=="annual" AND sample.mode=="time_series"; otherwise raise
    #   ValueError naming frequency+mode (the caller renders the unavailable state
    #   BEFORE calling, mirroring U07's incompatible-frequency guard).
    # Validate each window: start_year int, end_year int|None, and when end_year is
    #   not None start_year<=end_year else ValueError.
    # Resolve end_year None -> max Y year across sample.points (None when empty).
    # For each window subset points by int(p.y_period[:4]) in [start, resolved_end]
    #   inclusive; fit_ols on the subset; actual_start/end = min/max Y year among
    #   subset points (None when empty). Return one WindowFit per window, in order.
    # Empty sample -> each WindowFit.fit is the empty fit, actual coverage None.

def regression_export_csv(sample: pairing.PairSample, fit: RegressionFit, window_fits: Sequence[WindowFit]) -> str:
    # Auditable export. EXACT header (comma-separated, this order):
    # scope,label,n,status,slope,intercept,pearson_r,r_squared,slope_std_err,
    # slope_ci_low,slope_ci_high,df,ci_level,actual_start_year,actual_end_year
    # Row 1 scope="full", label=f"{x_indicator}~{y_indicator}", actual years = the
    #   sample's matched Y span (or empty). Then one row per window (scope="window",
    #   label=window.label, actual coverage from the WindowFit). csv writer, \r\n,
    #   QUOTE_MINIMAL, full-precision repr; None -> empty string. NO causal field.
```

B's tests `tests/test_regression.py`:
- HAND PIN (isolated synthetic, evidence_label="synthetic"): X=[1,2,3,4],
  Y=[2,3,5,6] -> slope==1.4 (abs 1e-12), intercept==0.5 (1e-12), r_squared==0.98
  (1e-12), pearson_r≈0.9899494936611666, n==4, df==2, SE≈0.14142135623730956,
  status=="ok", CI≈[0.7915130153555666, 2.008486984644433] (abs 1e-6).
- INDEPENDENT interval reference: for several samples (the hand fixture, a
  synthetic noisy sample, and the REAL Phillips sample built via pairing on
  fetched observations) assert slope/intercept match numpy.polyfit within 1e-9,
  SE matches sqrt(numpy.polyfit(cov=True)[0,0]) within 1e-9, and CI matches
  slope ± published_t(df)*SE within 1e-6. pearson_r matches numpy.corrcoef 1e-12.
- student_t_ppf_975 pinned against published constants (df list above) within 1e-6.
- BOUNDARY/INVALID: constant X (Sxx=0) -> status constant_x, slope None; constant
  Y -> status constant_y, slope 0.0, r None; two rows -> insufficient_df, R²==1,
  CI None; one row -> insufficient_n; empty -> empty; mismatched lengths raises;
  df<=0 raises; perfect-fit collinear sample -> SE 0, CI degenerate.
- WINDOWS: default_windows exact; compare_windows on the real Phillips sample
  reproduces the pinned per-window n/slope/coverage (below); non-annual or
  cross_section raises; reversed window raises; sparse window (n=5) labeled ok
  with wide CI; empty window -> empty fit, coverage None; editable custom windows.
- regression_export_csv header + row count + full precision + None empty.
- Real-data acceptance pins (below) reproduced exactly (build the sample via
  pairing.build_pair_sample on fetch_observations latest-vintage USA data).

## A — frontend contract (append-only; existing pins UNCHANGED)

`views/charts.py` APPEND (scatter_chart and ALL existing builders/tuples UNCHANGED):
```
def add_fit_line(fig: go.Figure, fit, x_values: list[float], *, name: str = "OLS fit") -> go.Figure:
    # Append ONE go.Scatter(mode="lines") trace spanning fitted_line(fit, x_values)
    # when fit.slope and fit.intercept are not None and the line is defined; else
    # return fig UNCHANGED (no trace). plotly only, NO streamlit. The line is a
    # regression ANNOTATION trace, NOT a display mode and NOT a layout.shape:
    # scatter_chart stays markers-only with zero shapes (U07 pins preserved); the
    # fit line is a separate trace the U07 markers-filter assertions ignore.
    # line=dict(dash="dash", width=2, color=<theme neutral>); showlegend=True;
    # hovertemplate names slope/intercept/R²/n at full precision; hoverinfo NOT
    # "skip" (it is an analytical line, not a bridge). Add "add_fit_line" to __all__.
    # fit is B's RegressionFit (read .slope/.intercept/.r_squared/.n/.status).
```
`views/labels.py` APPEND (EXACT strings; embed B's constants verbatim where noted):
```
REGRESSION_NOTE = (
    "Descriptive ordinary-least-squares fit of Y on X with an intercept, on the "
    "U07 paired sample. Pearson r, R², n and a 95% Student-t slope interval are "
    "reported where valid; undefined estimates are labeled, never fabricated. "
    "Association is not causation."
)
NO_CAUSAL_NOTE = (
    "No causal claim is made. A fitted slope or a correlation describes "
    "association in this sample only; it does not identify a causal effect. "
    "Time-series pairs are serially correlated and trending, so treat the fit and "
    "interval as descriptive, not inference."
)
WINDOW_NOTE = (
    "Editable historical windows (default 1990-2007, 2008-2019, 2020-latest) for "
    "compatible annual within-country data. Membership is by the Y observation "
    "year; actual coverage is reported and may be narrower than the nominal "
    "window. Trends, autocorrelation and structural changes differ across "
    "windows. Do NOT infer statistical significance from slope differences alone "
    "- no formal test of slope equality is performed; the comparison is "
    "descriptive."
)
def regression_caption(fit) -> str   # n, slope, intercept, r, R², SE, 95% CI, df,
                                     # status; full precision; names undefined honestly
def window_caption(wf) -> str        # label, nominal range, actual coverage, n,
                                     # slope, CI, R², status
def fit_unavailable_message(fit) -> str   # names the status reason (constant_x /
                                     # constant_y / insufficient_df / insufficient_n / empty)
def window_unavailable_message(sample) -> str  # non-annual / cross-section: names
                                     # frequency+mode, states windows need annual time series
# COVARIANCE_NOTE / ASSUMPTIONS_NOTE / SAMPLE_POLICY_NOTE render B's
# COVARIANCE_ESTIMATOR / OLS_ASSUMPTIONS / SAMPLE_POLICY verbatim (import them).
```
`views/summary.py` APPEND:
```
def regression_text_summary(sample, fit) -> str:
    # Component-free (NO streamlit/plotly). SUMMARY_PREAMBLE as the FIRST line
    # (U02), then: X/Y indicator names+units, n, slope, intercept, Pearson r, R²,
    # SE, 95% CI, df, status; the covariance estimator, assumptions and sample
    # policy (B's constants); the no-causal-claim + serial-correlation caveat.
    # Names undefined estimates honestly. Full precision; missing named.
def window_comparison_summary(sample, window_fits) -> str:
    # Component-free. SUMMARY_PREAMBLE first line, then per-window label, nominal
    # range, actual coverage, n, slope, 95% CI, R², status; the WINDOW_NOTE caution
    # (trends/autocorrelation/structural change; no significance from slope
    # differences alone). Names empty/sparse windows honestly.
```
A's tests `tests/test_regression_views.py`: add_fit_line adds exactly ONE line
trace when status ok (and none when slope/intercept None); scatter_chart UNCHANGED
(markers-only, zero shapes, no display_mode param — re-pin); labels exact-string
pins; regression_text_summary / window_comparison_summary embed SUMMARY_PREAMBLE
first; isolated synthetic fixtures (evidence_label="synthetic"). A imports B's
regression dataclasses/constants (pure).

## main — dashboard wiring (Research lab regression panel + windows)

- In the Research lab tab, AFTER the U07 scatter/tables/export, add a "Regression"
  section. The original five tabs + the U07 Research lab controls/keys/state stay
  EXACTLY. New stable keys:
  - regression summary st.markdown(regression_text_summary(sample, fit)) FIRST.
  - fit statistics table (n, slope, intercept, Pearson r, R², SE, 95% CI low/high,
    df, status) — full precision via _fmt_value; undefined cells MISSING/labeled.
  - the scatter figure (key "research-lab-chart" UNCHANGED) gains add_fit_line(...)
    when the fit is defined (markers traces untouched; U07 count assertions hold).
  - notes: REGRESSION_NOTE, COVARIANCE_NOTE, ASSUMPTIONS_NOTE, SAMPLE_POLICY_NOTE,
    NO_CAUSAL_NOTE (st.caption/markdown).
  - Window comparison: ONLY when sample.frequency=="annual" AND
    sample.mode=="time_series" AND sample.points. Three editable windows, each a
    start-year number_input "research-lab-window-{i}-start" and end-year
    number_input "research-lab-window-{i}-end" (i=0,1,2; defaults 1990/2007,
    2008/2019, 2020/<latest served Y year>). compare_windows(sample, windows) ->
    window_comparison_summary FIRST, a per-window table (label, nominal range,
    actual coverage, n, slope, 95% CI, R², status), WINDOW_NOTE + the
    no-significance-from-slope-differences caveat. Non-annual/cross-section ->
    window_unavailable_message (st.info), no window table.
  - fit undefined (constant_x/constant_y/insufficient_df/insufficient_n/empty) ->
    fit_unavailable_message, NO fit line, the stats table still shows the status.
  - st.download_button "Download regression CSV" key "research-lab-regression-export",
    file_name f"macropulse-regression-{x}-{y}.csv", mime text/csv,
    data=regression_export_csv(sample, fit, window_fits).
- Regression + windows are PURE client-side on the already-fetched U07 sample ->
  NOT cache-key dimensions -> ZERO extra API requests on fit/window-year changes
  (request-counter AppTest, the U06/U07 pattern).
- main tests `tests/test_regression_lab.py`: AppTest wiring — regression panel
  renders for the Phillips default; fit stats match the pins; fit line present
  (one extra line trace, markers count unchanged); window table renders for annual
  time series; editing a window year recomputes with no fetch; cross-section /
  non-annual -> window unavailable; constant-input honest state; request-counter
  cache neutrality; NO_CAUSAL_NOTE present; regression CSV header/rows. Synthetic
  fixtures isolated (evidence_label="synthetic"); real pins via full-pagination API.
- main harness `scripts/smoke_browser.js`: NEW u08-regression session (desktop
  1440x900 + mobile 390x844): default Phillips -> regression summary + fit stats +
  fit-line trace present (markers count unchanged) + 95% CI; window table 3 windows
  with actual coverage; edit a window year -> recompute (no extra API request);
  cross-section preset -> window unavailable; briefing inspected only (NEVER
  clicked). Register the session; bump the session-count guard (11 -> 12); add
  u08RegressionFlow report flag. Refresh the stale U07 "NO fit line" COMMENTS to
  note U08 adds a regression fit-line TRACE; the no-shapes + markers-filter
  assertions are UNCHANGED (no assertion weakened).

## Acceptance pins (real data, full-pagination API limit=500 + X-Total-Count)

main queried and pinned BEFORE integration (evidence/U08/real-data-pins.txt,
generated by evidence/U08/make_regression_pins.py via numpy.polyfit cov + a
numerically-integrated Student-t quantile that matches published constants to
~1e-9). B's tests reproduce the same constants; tolerance: slope/intercept/r/R²/SE
abs 1e-9 vs numpy, t abs 1e-6 vs published, CI abs 1e-6, hand-fixture slope/
intercept/R² abs 1e-12.

- HAND FIXTURE (synthetic) X=[1,2,3,4], Y=[2,3,5,6]: n=4, slope=1.4,
  intercept=0.5, pearson_r=0.9899494936611666, r_squared=0.98,
  slope_std_err=0.14142135623730956, df=2, t=4.302652729911275,
  CI=[0.7915130153555666, 2.008486984644433], status=ok.
- REAL Phillips USA (unemployment_rate level X, cpi_inflation level Y, k=0,
  annual time_series): n=34, Y span 1991-2024, slope=-0.3103672548567011,
  intercept=4.39468610116999, pearson_r=-0.35923892743972885,
  r_squared=0.1290526069880472, slope_std_err=0.14253236013932521, df=32,
  t=2.036933343460101, CI=[-0.6006961722619517, -0.020038337451450505], status=ok.
- WINDOWS on the real Phillips sample (membership by Y year):
  - 1990-2007: actual coverage 1991-2007, n=17, slope=0.15556213555913678,
    intercept=1.9091348945947195, r=0.23449580060800096, R²=0.05498828050278726,
    SE=0.16651056501735778, df=15, CI=[-0.199346733183336, 0.5104710043016096].
  - 2008-2019: actual coverage 2008-2019, n=12, slope=-0.07676421705812175,
    intercept=2.2613246999645695, r=-0.14355096283644492, R²=0.020606878931270334,
    SE=0.16735212822615653, df=10, CI=[-0.44964799647540143, 0.29611956235915793].
  - 2020-latest(2024): actual coverage 2020-2024, n=5 (SPARSE), slope=
    -0.9014399572642919, intercept=8.655658754578313, r=-0.675247959398433,
    R²=0.45595980667174774, SE=0.5684972786156429, df=3,
    CI=[-2.710652022303133, 0.9077721077745493].
  - The slope SIGN FLIPS across windows (+, ~0, -) — the structural-change /
    no-significance-from-slope-differences caution is mandatory and descriptive.
- SYNTHETIC boundary fixtures (isolated, evidence_label="synthetic"): constant X
  (e.g. X=[5,5,5,5], Y=[1,2,3,4]) -> constant_x; constant Y (X=[1,2,3,4],
  Y=[7,7,7,7]) -> constant_y slope 0; two rows (X=[1,2], Y=[2,4]) ->
  insufficient_df R²=1 CI None; one row -> insufficient_n; empty -> empty;
  sparse window (n=3) -> ok with wide CI; perfect fit (X=[1,2,3], Y=[2,4,6]) ->
  SE 0 CI degenerate.

## Gates (23, per the standing directive)

1 prior-state/remote verified · 2 state+prompt+skills read · 3 contract pinned
before parallel work · 4 baseline preserved (1381) · 5 owned-paths-only · 6 focused
new tests · 7 existing focused regressions · 8 full suite · 9 smoke module ·
10 scoped ruff · 11 schemas pin 0-diff · 12 API layer 0-diff · 13 secret scan ·
14 browser smoke (real exit code) · 15 capture review · 16 in-browser API identity ·
17 acceptance on real data + isolated synthetic fixtures · 18 evidence complete ·
19 state docs updated · 20 staged review · 21 commit+push+remote branch verify ·
22 annotated tag+push+peeled verify · 23 post-push receipt (outside the commit).
