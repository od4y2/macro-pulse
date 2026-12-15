# U07 — Research Lab and Alignment: pinned shared contract

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · strategy main + 2
subagents (B data/economics, A frontend). Pinned BEFORE dispatch. ONLY main
performs Git operations; subagents perform NO Git operations. Non-overlapping
file ownership. Main reviews BOTH full diffs against this contract before
integration (the U05/U06 capture-review lesson).

Objective: "Build an auditable paired sample and scatter plot." Acceptance:
"Every scatter point maps to a unique auditable pair. The visible count matches
exported rows." Positive k = X at t−k paired with Y at t; transform BEFORE
pairing using exact calendar keys; never shift by row number across gaps;
require compatible frequencies or a documented aggregation; presets Phillips /
Okun / policy rate / financial inclusion; distinguish within-country time series
from cross-sectional samples; display matched dates, exclusions, units, vintage
policy and downloadable pairs; preserve units/dates/metadata/quality/missingness;
isolate synthetic fixtures. U07 is the PAIRED SAMPLE + SCATTER only — NO
regression coefficient / fit line / causal claim (that is U08). Association is
never presented as causation; serial-correlation caveat disclosed for time series.

## File ownership (non-overlapping)

- B ("u07-pairing"): NEW `src/macropulse/views/pairing.py`; NEW
  `tests/test_pairing.py`. Nothing else.
- A ("u07-scatter"): APPEND `src/macropulse/views/charts.py` (scatter_chart +
  vocabulary, append-only, existing builders/pins UNCHANGED); APPEND
  `src/macropulse/views/labels.py`; APPEND `src/macropulse/views/summary.py`;
  NEW `tests/test_pairing_views.py`. Nothing else.
- main: `app/dashboard.py` (Research lab tab + imports); NEW
  `tests/test_research_lab.py`; `scripts/smoke_browser.js` (u07 session);
  evidence/U07/*; state docs; Git checkpoint. NOTHING else.

No agent edits `api/` (pinned S03 schemas 0 diff; whole API layer 0 diff), the
catalog, the metrics layer, or another agent's files. The metrics calendar
primitive is REUSED, never re-derived.

## Reused primitives (single source of truth — do not re-derive)

- `macropulse.metrics.transforms.FREQUENCY_STEP_MONTHS` = {"monthly":1,
  "quarterly":3,"annual":12}.
- `macropulse.metrics.transforms._shift_months(period: date, months: int) -> date`
  — the S08 tested exact-calendar shift (day clamped into the target month, so
  Feb-29 → Feb-28). pairing.py imports it (`from macropulse.metrics import
  transforms`; use `transforms._shift_months`) and `transforms.FREQUENCY_STEP_MONTHS`.
  Lag in MONTHS = lag_steps * FREQUENCY_STEP_MONTHS[frequency]. Pairing uses this
  calendar shift on the Y period t to find the X period t−k; NEVER row-index shift.
- Transform functions (transform BEFORE pairing): `transforms.yoy(points)`,
  `transforms.pp_change_series(points, lag_months)`, operating on
  `list[transforms.SeriesPoint]` → `list[transforms.DerivedPoint]` (closed missing
  reasons insufficient_history/input_missing/zero_base/non_positive_base/
  incomplete_window; lineage input_periods). "level" = the raw value (identity).
- Observation row dict shape (from the API via views.fetch): keys period (ISO
  str), value (float|None), unit (str), vintage (str), evidence_label (str),
  quality_grade (str), missing_reason (str|None), country_iso3 (str),
  indicator_id (str), source (dict).
- `macropulse.catalog.CATALOG` for indicator frequency/unit/name (metadata only).
- views.theme tokens + `layout_update`, `series_style`, `marker_symbol` for the
  scatter (A); views.assembly `_fmt_value`/`MISSING` for cell formatting (B/A).

## B — `views/pairing.py` public contract (pure; NO streamlit/plotly import)

Imports: csv, io, dataclasses.dataclass, datetime.date, catalog.CATALOG,
`from macropulse.metrics import transforms`,
`from macropulse.metrics.transforms import FREQUENCY_STEP_MONTHS`,
`from macropulse.views.assembly import MISSING, _fmt_value`.

Constants (EXACT):
```
PAIR_TRANSFORMS = ("level", "yoy", "pp_change")
PAIR_TRANSFORM_LABELS = {
    "level": "Level (raw)",
    "yoy": "Year-over-year % change",
    "pp_change": "Percentage-point change (1 step)",
}
SAMPLE_MODES = ("time_series", "cross_section")
SAMPLE_MODE_LABELS = {
    "time_series": "Within-country time series",
    "cross_section": "Cross-sectional (one period)",
}
VINTAGE_POLICY = "latest"   # one vintage per (country, period): max vintage, deterministic
EXCLUSION_REASONS = (
    "x_no_record", "x_missing", "y_no_record", "y_missing",
    "transform_missing", "out_of_range", "no_common_period",
)
AGGREGATION_ANNUAL_MEAN = "annual_mean"
```
`pair_transform_for_label(label) -> str` and `sample_mode_for_label(label) -> str`
— unknown label raises ValueError (never guessed).

Frozen dataclasses (EXACT field names/order):
```
@dataclass(frozen=True)
class PairedPoint:
    country_iso3: str
    x_period: str          # ISO; the X leg period (t-k for time_series, t for cross_section)
    y_period: str          # ISO; the Y leg period t
    x_value: float         # non-None (a pair exists only when BOTH legs observed)
    y_value: float         # non-None
    x_unit: str
    y_unit: str
    x_vintage: str
    y_vintage: str
    x_evidence_label: str
    y_evidence_label: str
    x_quality_grade: str
    y_quality_grade: str
    x_transform: str
    y_transform: str
    lag_steps: int
    frequency: str
    mode: str
    aggregation: str | None
    x_aggregation_n: int | None   # observed months/quarters contributing to an aggregated X leg; None when not aggregated
    y_aggregation_n: int | None

@dataclass(frozen=True)
class PairExclusion:
    country_iso3: str
    y_period: str
    x_period: str | None   # the sought X period (None when not applicable)
    leg: str               # "x" | "y"
    reason: str            # one of EXCLUSION_REASONS
    detail: str            # human-readable, names the period/reason

@dataclass(frozen=True)
class PairSample:
    mode: str
    x_indicator: str
    y_indicator: str
    x_transform: str
    y_transform: str
    lag_steps: int
    frequency: str
    vintage_policy: str
    aggregation: str | None
    x_unit: str
    y_unit: str
    date_range: tuple[str, str] | None
    countries: tuple[str, ...]
    points: tuple[PairedPoint, ...]
    exclusions: tuple[PairExclusion, ...]
    matched_y_periods: tuple[str, ...]   # sorted Y periods with >=1 pair
```

Functions (EXACT signatures):
```
def indicator_frequency(indicator_id: str) -> str    # CATALOG lookup; unknown raises ValueError
def indicator_unit(indicator_id: str) -> str         # CATALOG lookup; unknown raises ValueError

def frequencies_compatible(x_freq: str, y_freq: str) -> bool   # equal -> True

def aggregate_annual_mean(observations: list[dict]) -> list[dict]:
    # Documented aggregation: higher-frequency (monthly/quarterly) -> annual.
    # Group by (country_iso3, calendar year of period). value = arithmetic mean of
    # the OBSERVED (non-NULL) member values; missing members are NOT counted and
    # NEVER filled. Output period = f"{year}-01-01"; unit unchanged;
    # vintage = max contributor vintage; evidence_label = "real" iff EVERY
    # contributing observed member is "real", else "excluded"; quality_grade =
    # "ungraded" (an aggregate is not individually graded — disclosed, never
    # fabricated); missing_reason = None when valued, "no_observed_members" when
    # the year has zero observed members (value None). Returns observation-shaped
    # dicts (same keys) sorted by (country_iso3, period). The count of observed
    # contributors is recoverable; build_pair_sample records it as x_aggregation_n.

def build_pair_sample(
    x_obs: list[dict],
    y_obs: list[dict],
    *,
    x_indicator: str,
    y_indicator: str,
    mode: str,                 # one of SAMPLE_MODES
    lag_steps: int,            # integer >= 0; negative raises ValueError
    x_transform: str,          # one of PAIR_TRANSFORMS
    y_transform: str,
    date_range: tuple[str, str] | None = None,   # inclusive ISO Y-period window
    aggregation: str | None = None,              # None or AGGREGATION_ANNUAL_MEAN
    country_order: list[str] | None = None,
) -> PairSample:
```

build_pair_sample rules (the auditable core):
1. Validate mode/transform keys (unknown raises), lag_steps int >= 0 (negative or
   non-int raises ValueError), date_range order (start <= end else ValueError).
2. Determine the pairing FREQUENCY: if frequencies_compatible(x_freq, y_freq) the
   frequency is that shared frequency. If NOT compatible: aggregation MUST be
   AGGREGATION_ANNUAL_MEAN AND the lower frequency must be "annual" AND the higher
   "monthly" or "quarterly"; then aggregate the higher-frequency series via
   aggregate_annual_mean and pair at "annual". Otherwise raise ValueError naming
   both frequencies (the caller renders this as the explicit incompatible-
   frequency unavailable state BEFORE calling, so a raise here is a guard).
3. VINTAGE POLICY: resolve ONE row per (country_iso3, period) = the MAX vintage
   (string compare on ISO vintage dates; deterministic tie-break by max vintage
   then first-seen). Duplicate vintages never create duplicate pairs. Documented
   vintage_policy="latest".
4. Restrict to country_order when given (else the sorted union of countries present
   in BOTH x_obs and y_obs). Apply date_range to the Y periods (inclusive).
5. TRANSFORM BEFORE PAIRING: for each country build a SeriesPoint list per indicator
   from the resolved rows (period→date, value, missing_reason; a NULL row becomes
   SeriesPoint(period, None, reason or "input_missing")). Apply the selected
   transform: "level" → identity (value as-is, missing stays missing); "yoy" →
   transforms.yoy; "pp_change" → transforms.pp_change_series(points,
   FREQUENCY_STEP_MONTHS[frequency]). The transform output is keyed by EXACT period.
   A transform output that is None excludes the leg with reason "transform_missing"
   (detail names the transform's missing_reason).
6. TIME_SERIES pairing: for each country, for each Y period t (sorted, in range)
   with an observed transformed Y value, compute x_period =
   transforms._shift_months(date(t), -lag_steps * FREQUENCY_STEP_MONTHS[frequency])
   .isoformat(). Look up the transformed X value at EXACTLY x_period. If both
   observed → a PairedPoint (unique key (country, x_period, y_period)). If the X
   period is absent → exclusion reason "x_no_record"; if present but NULL →
   "x_missing"; if the Y leg itself is NULL/absent → "y_missing"/"y_no_record".
   k=0 pairs X(t) with Y(t) (same period). NEVER pair by row index across a gap.
7. CROSS_SECTION pairing: lag_steps is forced to 0 (documented; a cross-section has
   no time lag). Find the latest COMMON observed Y period across the selected
   countries (intersection of observed transformed-Y periods); if none → a single
   "no_common_period" exclusion per country and zero points. At that period t, pair
   X(country, t) with Y(country, t) per country (both must be observed); missing legs
   named. matched_y_periods = (t,) when any pair exists.
8. points sorted by (country_iso3, y_period, x_period); exclusions sorted likewise.
   matched_y_periods = sorted distinct Y periods appearing in points.
9. Missing values are NEVER zero-filled/interpolated; a pair requires BOTH legs
   observed. Units/dates/vintage/evidence/quality travel on every pair untouched.

```
def pair_export_csv(sample: PairSample) -> str:
    # Long format, ONE data row PER POINT (visible count == exported rows).
    # EXACT header (comma-separated, this order):
    # country_iso3,x_period,y_period,x_value,y_value,x_unit,y_unit,x_vintage,
    # y_vintage,x_evidence_label,y_evidence_label,x_quality_grade,y_quality_grade,
    # x_transform,y_transform,lag_steps,frequency,mode,aggregation,x_aggregation_n,
    # y_aggregation_n
    # csv writer, \r\n line terminator, QUOTE_MINIMAL; values full precision repr;
    # aggregation/x_aggregation_n empty string when None. NO exclusion rows here
    # (exclusions are displayed separately; the pairs CSV is exactly the points).

def pair_matrix_rows(sample: PairSample) -> list[dict]:
    # Text-equivalent table rows: one per point, keys country_iso3, x_period,
    # y_period, x_value (repr via _fmt_value), y_value, x_unit, y_unit, x_vintage,
    # y_vintage, x_evidence_label, y_evidence_label, x_quality_grade, y_quality_grade.

def exclusion_rows(sample: PairSample) -> list[dict]:
    # One per exclusion: country_iso3, y_period, x_period (or MISSING), leg, reason, detail.
```

PRESETS (EXACT registry; tuple of dicts, this order):
```
PAIR_PRESETS = (
  {"key":"phillips","label":"Phillips curve",
   "x_indicator":"unemployment_rate","y_indicator":"cpi_inflation",
   "x_transform":"level","y_transform":"level","lag_steps":0,"mode":"time_series",
   "aggregation":None,
   "description":"Unemployment rate (X) vs consumer-price inflation (Y), within country, annual. A negative association is the classic Phillips curve; association is not causation."},
  {"key":"okun","label":"Okun",
   "x_indicator":"gdp_real_growth","y_indicator":"unemployment_rate",
   "x_transform":"level","y_transform":"pp_change","lag_steps":0,"mode":"time_series",
   "aggregation":None,
   "description":"Real GDP growth (X) vs the percentage-point change in unemployment (Y), within country, annual. Okun's law relates growth to falling unemployment; association is not causation."},
  {"key":"policy_rate","label":"Policy rate",
   "x_indicator":"policy_rate","y_indicator":"cpi_inflation",
   "x_transform":"level","y_transform":"level","lag_steps":0,"mode":"time_series",
   "aggregation":"annual_mean",
   "description":"Policy rate (X, monthly, USA) vs inflation (Y, annual, USA). Frequencies differ; a DOCUMENTED annual mean of the observed policy-rate months is applied (disclosed, never a raw observation). USA only."},
  {"key":"financial_inclusion","label":"Financial inclusion",
   "x_indicator":"internet_users_pct","y_indicator":"account_ownership_pct",
   "x_transform":"level","y_transform":"level","lag_steps":0,"mode":"cross_section",
   "aggregation":None,
   "description":"Internet use (X) vs account ownership (Y) across economies at one common observed period (cross-sectional, not a time series). Findex waves are sparse; uncovered economies are named."},
)
def preset_for_key(key: str) -> dict   # unknown raises ValueError
```

## A — frontend contract (append-only; existing pins UNCHANGED)

`views/charts.py` APPEND:
```
def scatter_chart(
    points: list[dict],          # PairedPoint-shaped dicts (B's dataclass as dict OR objects with the same attrs); A reads via getattr/itemgetter — contract: accept objects exposing the PairedPoint fields
    title: str,
    xaxis_title: str,
    yaxis_title: str,
) -> go.Figure:
```
- plotly only, NO streamlit, no app code at import. mode="markers" scatter; x =
  x_value, y = y_value (RAW paired values, never rounded/converted); one trace per
  country in entity color (series_style(country, False)) + marker_symbol; legend
  when >1 country. customdata per point = [country_iso3, x_period, y_period,
  x_vintage, y_vintage, x_evidence_label, y_evidence_label, x_quality_grade,
  y_quality_grade]; hovertemplate discloses X period+value+unit and Y period+value+
  unit + both vintages/evidence/quality (full pair audit on hover). Empty points
  raises ValueError (explicit caller state). NO display_mode param, NO episode
  bands (scatter is an EXCLUDED chart type per the U04.1/U05 policy — document in
  the docstring). layout_update(title, yaxis_title); xaxis_title via update_xaxes.
  Add "scatter_chart" to __all__. DO NOT touch line_chart/bar_chart/heatmap_chart
  or the COMPARISON_VIEWS / DISPLAY_MODES tuples (pinned).

`views/labels.py` APPEND (EXACT strings):
```
PAIRING_NOTE = (
    "Each point is one auditable pair: X at t-k paired with Y at t (positive k). "
    "Transforms are applied before pairing on exact calendar keys; missing legs "
    "are excluded, never filled. Association is not causation; time-series pairs "
    "are serially correlated, so treat any pattern as descriptive, not inference."
)
LAG_NOTE = (
    "Lag k (frequency steps): X is taken k steps before Y. k=0 pairs the same "
    "period. Calendar keys are exact (a missing month breaks the pair); pairs "
    "never shift by row number across a gap."
)
CROSS_SECTION_NOTE = (
    "Cross-sectional sample: one pair per economy at a single common observed "
    "period (lag forced to 0). This is not a within-country time series."
)
def pair_caption(sample) -> str          # names mode, X/Y indicators+units, lag, transforms, frequency, vintage policy, aggregation, pair count, matched-period span
def frequency_incompatibility_message(x_indicator, x_freq, y_indicator, y_freq) -> str  # names both frequencies; states no pairing without compatible frequencies or a documented aggregation
def aggregation_note(method: str) -> str # annual_mean: documented annual mean of OBSERVED members, missing months not counted/filled, aggregate is not a raw observation, quality ungraded
def empty_pair_message(sample) -> str    # names why zero pairs (no common period / all legs missing / out of range)
```
`views/summary.py` APPEND:
```
def pair_text_summary(sample) -> str:
    # Component-free (NO streamlit/plotly), renders FIRST (U02). SUMMARY_PREAMBLE
    # then: mode, X/Y indicator names+units, transforms, lag, frequency, vintage
    # policy, aggregation (if any), pair count, matched Y-period span, exclusion
    # count, and the association-not-causation + serial-correlation caveat. Names
    # a zero-pair sample honestly. Full precision; missing named.
```
A's tests `tests/test_pairing_views.py`: scatter figure pins on an ISOLATED
SYNTHETIC sample (evidence_label="synthetic"), hover/customdata audit, empty
raises, labels/summary exact-string pins, no-display-mode/bands exclusion. A
builds against B's PairedPoint/PairSample shape AS PINNED ABOVE (construct simple
namespace/dataclass stand-ins in tests if importing B's module is awkward — but
prefer importing the real pairing dataclasses; they are pure).

## main — dashboard wiring (Research lab tab)

- Add a 6th tab "Research lab" (after Comparison, before Provenance — OR append at
  the end; main decides, keeps the original five tabs' labels/keys/state EXACTLY).
  The tab declaration becomes six names; original five unchanged.
- Controls (stable keys): sample-mode radio "research-lab-mode"; preset buttons
  "research-lab-preset-{key}"; X indicator selectbox "research-lab-x"; Y indicator
  selectbox "research-lab-y"; economy selectbox "research-lab-economy" (time_series)
  / covered-economies multiselect "research-lab-economies" (cross_section); lag
  number_input "research-lab-lag" (min 0, step 1); X transform selectbox
  "research-lab-x-transform"; Y transform selectbox "research-lab-y-transform";
  date-range start/end selectboxes "research-lab-start"/"research-lab-end" (from the
  served Y grid, optional full range); aggregation checkbox "research-lab-aggregate"
  (shown only when frequencies incompatible). Preset click sets the controls via
  session_state (U05 preset pattern).
- Fetch raw observations via fetch_observations (vintage_mode="latest") for X and Y
  per selected economy/economies. Transform/lag/mode/aggregation/date-range are
  PURE client-side → NOT cache-key dimensions → ZERO extra API requests on their
  change (request-counter AppTest). Incompatible frequencies without aggregation →
  frequency_incompatibility_message (st.info), no chart, Raw controls still usable.
- build_pair_sample → pair_text_summary FIRST (st.markdown), PAIRING_NOTE +
  LAG_NOTE (+ CROSS_SECTION_NOTE / aggregation_note as applicable), pair_caption,
  scatter_chart (key "research-lab-chart"), matched-dates + exclusions tables
  (pair_matrix_rows / exclusion_rows), units + vintage policy display, and
  st.download_button "Download pairs CSV" (key "research-lab-export", file_name
  f"macropulse-pairs-{x}-{y}.csv", mime text/csv, data=pair_export_csv(sample)).
  Visible scatter point count == len(sample.points) == CSV data rows (pinned).
- Empty/zero-pair sample → empty_pair_message, no chart, tables still render.
- main tests `tests/test_research_lab.py`: AppTest wiring (preset sets controls,
  scatter renders, visible count == export rows via the U06 _download_spy pattern,
  request-counter cache neutrality, incompatible-frequency guard, cross-section vs
  time-series, zero-pair state). Synthetic fixtures isolated (evidence_label=
  "synthetic"); real-data acceptance pins queried via full-pagination API.
- main harness `scripts/smoke_browser.js`: NEW u07-research-lab session (desktop
  1440×900 + mobile 390×844): default preset, scatter point count == export rows,
  lag change recomputes pairs (calendar exact), incompatible-frequency guard +
  aggregation toggle, cross-section preset, zero-pair state, all tabs, briefing
  inspected only (NEVER clicked). Register the session; bump the session-count
  guard; add u07ResearchLabFlow report flag.

## Acceptance pins (real data, full-pagination API limit=500 + X-Total-Count)

main queries and pins BEFORE integration; B's tests reproduce the same constants:
- Phillips (USA, annual, unemployment_rate vs cpi_inflation, k=0): the paired
  count and a hand-computed pair (exact repr) pinned.
- Okun (USA, gdp_real_growth level vs unemployment_rate pp_change, k=0): pinned.
- Policy rate (USA, monthly policy vs annual cpi): incompatible-frequency guard
  fires without aggregation; with annual_mean aggregation the paired count + one
  aggregated X value (mean of observed months, count disclosed) pinned.
- Financial inclusion (cross-section, internet vs account, latest common period):
  the common period + per-country pairs + named exclusions pinned.
- Calendar math (synthetic monthly fixture): remove February; March at lag 1 must
  LOSE its pair (X period = February absent → x_no_record); k=0 pairs same period;
  duplicate vintages resolve to max vintage (one pair); invalid lag (negative)
  raises; incompatible frequency raises/guards; empty intersection → zero pairs.

## Gates (23, per the standing directive)

1 prior-state/remote verified · 2 state+prompt+skills read · 3 contract pinned
before parallel work · 4 baseline preserved (1219) · 5 owned-paths-only · 6 focused
new tests · 7 existing focused regressions · 8 full suite · 9 smoke module ·
10 scoped ruff · 11 schemas pin 0-diff · 12 API layer 0-diff · 13 secret scan ·
14 browser smoke (real exit code) · 15 capture review · 16 in-browser API identity ·
17 acceptance on real data + isolated synthetic fixtures · 18 evidence complete ·
19 state docs updated · 20 staged review · 21 commit+push+remote branch verify ·
22 annotated tag+push+peeled verify · 23 post-push receipt (outside the commit).