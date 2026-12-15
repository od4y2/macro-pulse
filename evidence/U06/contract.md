# U06 shared interface contract — PINNED before dispatch (2026-12-16)

Both agents implement against this contract. Changes require main's review;
no agent edits the other's files. ONLY main performs Git operations.

## File ownership (non-overlapping)

- Subagent B: `src/macropulse/views/indexing.py` (NEW),
  `src/macropulse/views/labels.py` (APPEND only),
  `src/macropulse/views/summary.py` (APPEND only),
  `tests/test_indexing.py` (NEW).
- Main: `src/macropulse/views/charts.py`, `app/dashboard.py`,
  `tests/test_indexed_views.py` (NEW), `scripts/smoke_browser.js`,
  evidence/state docs, Git.
- Read-only for both: `views/assembly.py` (B imports MISSING/_fmt_value/
  common_observed_periods helpers), `catalog.py`, `api/schemas.py` (S03 pin,
  0-diff), everything else.

## Observation row shape (served by client, latest_vintage=True)

Keys used: `country_iso3`, `period` (ISO date str), `value` (float|None),
`unit`, `vintage`, `evidence_label`, `quality_grade`, `missing_reason`
(str|None), `indicator_id`. One row per (country, period) at latest
vintage; defensively, duplicate (country, period) rows resolve by MAX
vintage (mirror `latest_observed_by_country` tie-break).

## views/indexing.py (B) — exact public API

```python
INDEX_EXCLUSIONS: dict[str, str]   # 6 entries, exact reasons below
INDEX_ELIGIBLE: tuple[str, ...]    # 6 ids in CATALOG order

def index_eligibility(indicator_id: str) -> dict:
    """{"eligible": bool, "reason": str}. Eligible iff id in CATALOG and
    not in INDEX_EXCLUSIONS. Unknown id -> False, reason 'no catalog entry
    for this indicator - indexing eligibility cannot be established'."""

def eligible_common_bases(observations: list[dict], country_order: list[str]) -> list[str]:
    """Sorted ascending. Periods where EVERY country in country_order has
    an observed (value not None), strictly positive (> 0) latest-vintage
    value. Empty country_order or no such period -> []. Countries outside
    country_order ignored; a selected country with zero observed rows makes
    the result empty (never silently dropped)."""

def base_values(observations, country_order, base_period) -> dict[str, float]:
    """Per-country raw value at base_period (latest vintage), keys in
    country_order order. Raises ValueError if base_period not in
    eligible_common_bases(...)."""

def indexed_series(observations, country_order, base_period) -> dict[str, list[dict]]:
    """Keys: countries in country_order that have >=1 served row (mirror
    chart_traces skipping). Per country: rows sorted by period, one per
    served row: {"period", "raw", "indexed", "vintage", "evidence_label",
    "quality_grade", "missing_reason"}. indexed = 100.0 * raw / base_value
    for observed raw; EXACTLY 100.0 when period == base_period (by
    definition, not float division); None when raw is None (never
    zero-filled/interpolated). raw/provenance copied untouched. Raises
    ValueError if base ineligible. Full precision, no rounding."""

def indexed_chart_traces(observations, country_order, base_period) -> list[dict]:
    """line_chart trace dicts: {"country", "xs", "ys", "unit", "hover"}.
    xs = served periods sorted; ys = indexed (None preserved); unit = raw
    unit string (obs[0]["unit"], mirror chart_traces). hover = one dict per
    point: {"vintage", "evidence_label", "quality_grade", "missing_reason",
    "raw_value"} where raw_value = raw float or None. Countries with no
    rows skipped. Raises ValueError if base ineligible."""

def indexed_matrix_rows(observations, country_order, base_period) -> list[dict]:
    """comparison_matrix-shaped rows over the UNION grid of all served
    periods for country_order countries (mirror comparison_matrix grid).
    Row: {"period": p, <country>: cell}. Cell = repr(indexed) full
    precision, or assembly._fmt_value(None, missing_reason) for missing
    ('missing (reason)' / 'missing (no reason recorded)'), or
    assembly.MISSING ('missing') when the country has NO row at that
    period. Raises ValueError if base ineligible."""

def indexed_export_csv(observations, country_order, base_period, indicator_id) -> str:
    """Long-format CSV via csv module (deterministic, quoted as needed).
    Header EXACTLY: indicator_id,country_iso3,period,raw_value,
    indexed_value,base_period,base_value,unit,missing_reason,vintage,
    evidence_label,quality_grade. One row per (country in country_order
    with served rows, served period), sorted country_order then period.
    raw_value/indexed_value = assembly._fmt_value(value, missing_reason)
    (missing named, never blank/zero). base_period constant per row;
    base_value = repr of that country's base value. missing_reason =
    row's reason or ''. No rounding. Raises ValueError if base ineligible."""
```

Exact exclusion reasons (pin verbatim):
- `gdp_real_growth`, `cpi_inflation`: "already a transformed growth series
  (annual % change); indexing a growth rate would compound percentages into
  a misleading curve"
- `unemployment_rate`, `youth_unemployment_rate`, `neet_rate`: "a
  labor-market rate (% of a population); relative change of a rate misleads
  - percentage-point change is the honest measure"
- `policy_rate`: "a policy interest rate that can sit at or near zero;
  indexing it implies relative growth of a policy instrument, which is not
  meaningful"
- Eligible reason (index_eligibility when eligible): "a positive level
  series - relative change from a common base is meaningful"

INDEX_ELIGIBLE (CATALOG order): internet_users_pct,
mobile_subscriptions_per100, account_ownership_pct,
digital_payments_made_pct, tertiary_enrollment, health_expenditure_pct_gdp.
Test pins: set(INDEX_EXCLUSIONS) | set(INDEX_ELIGIBLE) == set(CATALOG ids),
disjoint, both directions (S19 anchoring discipline).

## views/labels.py (B) — APPEND, exact names

```python
VALUE_MODES = ("raw", "indexed")
VALUE_MODE_LABELS = {"raw": "Raw values", "indexed": "Indexed (base = 100)"}
def value_mode_for_label(label: str) -> str   # mirror display_mode_for_label; unknown -> ValueError
INDEX_FORMULA_NOTE = (
    "Indexed mode: I(t) = 100 × X(t) / X(base). One common base period for "
    "every selected country; the base is 100 by definition. Values are full "
    "precision (rounding only at display time); raw observations are "
    "unchanged - the tables below stay raw."
)
def indexed_base_caption(base_period: str, base_values: dict[str, float]) -> str:
    """'Base {base_period} (= 100): ' + ' · '.join(f'{c} {v!r}' for c, v in
    base_values.items())  (dict insertion order = country_order)."""
def index_exclusion_message(indicator_id: str, reason: str) -> str:
    """'Indexed mode is unavailable for {indicator_id}: {reason}. Switch to
    Raw values, or choose an eligible indicator.'"""
def no_eligible_base_message(country_order: list[str]) -> str:
    """'No common base period: the selected countries ({', '.join(...)})
    never share an observed, strictly positive value in the same period.
    Indexed mode needs one common base for every country. Change the
    country selection, choose another indicator, or switch to Raw values.'"""
```

## views/summary.py (B) — APPEND

```python
def indexed_text_summary(indicator_name: str, country_order: list[str],
                         base_period: str, base_values: dict[str, float],
                         series: dict[str, list[dict]]) -> str:
    """Component-free text (NO plotly/streamlit imports), renders FIRST.
    Names the indicator, the common base period (= 100 for every country),
    each country's base value (repr), the formula I(t) = 100 × X(t) /
    X(base), and each country's latest OBSERVED indexed value + its period
    (max observed period; a country with no observed row is named as having
    none - never a fabricated value). Deterministic; full precision."""
```

## views/charts.py (MAIN) — line_chart extension

New optional keyword param `indexed_base: str | None = None` (last param).
- `indexed_base is None` → figure BYTE-IDENTICAL to U05 (existing pins +
  new identity test; default hovertemplate/customdata unchanged).
- When set: customdata rows become [vintage, evidence_label, quality_grade,
  raw_repr] where raw_repr = repr(hover["raw_value"]) or
  f"missing ({hover['missing_reason'] or 'no reason recorded'})";
  hovertemplate EXACTLY:
  `"%{x}<br>index: %{y}<br>raw: %{customdata[3]}<br>vintage: %{customdata[0]}<br>evidence: %{customdata[1]}<br>quality: %{customdata[2]}<extra>%{fullData.name}</extra>"`
- ys stay as passed (indexed, None preserved); bridges/isolated markers/
  display modes/episode overlays operate on indexed ys unchanged.

## app/dashboard.py (MAIN) — wiring summary

Value-mode radio (labels from VALUE_MODE_LABELS, key
"comparison-value-mode", index 0, horizontal, help "Indexed applies to the
Line view only; tables stay raw.") rendered in every non-mixed-unit view.
Line branch, indexed mode: eligibility guard (st.info
index_exclusion_message, no chart) → eligible_common_bases; empty → st.info
no_eligible_base_message, no chart → base selectbox "Base period (common,
= 100)" key f"comparison-index-base-{indicator}" index 0 → captions
(indexed_base_caption + INDEX_FORMULA_NOTE) → indexed_text_summary FIRST →
line_chart(indexed_chart_traces(...), yaxis_title=f"Index ({base} = 100)",
title suffix f" · indexed (base {base} = 100)", indexed_base=base,
focus/x_range/display_mode unchanged) key "comparison-view-chart" →
indexed matrix st.dataframe key "comparison-indexed-matrix" + caption →
st.download_button label f"Download indexed CSV (base {base})", key
"comparison-indexed-export", file_name
f"macropulse-indexed-{indicator}-base-{base}.csv", mime "text/csv",
data=indexed_export_csv(...). Raw captions + comparison_matrix + freshness
tables UNCHANGED below in every mode. Value mode/base NOT cache-key
dimensions; zero extra API requests on toggle (request-counter test).

## Test split

- B `tests/test_indexing.py`: hand fixture 80→100 == 125.0; base period
  EXACTLY 100.0 for every eligible base incl. float-hostile values (e.g.
  0.1); zero/negative/missing base values excluded from bases and
  ValueError paths; one common base enforced (single base_period param;
  per-country different bases impossible by construction); gaps preserved
  (indexed None exactly where raw None; observed structure invariant);
  raw values untouched in series/traces/matrix/export; eligibility
  partition covers CATALOG both directions + unknown id excluded;
  real-data-shaped sparse fixture (Findex waves); export CSV header +
  missing naming + base columns; reproducibility (same inputs → same
  outputs); labels/summary exact-string pins.
- MAIN `tests/test_indexed_views.py`: line_chart default-figure identity
  (to_plotly_json) + indexed hover/customdata pins; AppTest: default Raw,
  toggle Indexed (real local API :8000), base selector options/default,
  real-data hand pins (account base 2011: BRA 2024 == 154.63763556988297,
  CHN == 140.0607891101009, DEU == 100.16783875353197; base ys == 100.0),
  alternative base (internet 1990 zero → default 1993; account base 2014
  recompute), ineligible guard, no-eligible-base guard (real selection
  discovered via API query, documented), switch-back-to-raw figure
  identity, raw tables byte-identical across modes, request-counter cache
  neutrality, export button presence/label.
- MAIN `scripts/smoke_browser.js`: new u06-indexed session (desktop
  1440×900 + mobile 390×844), sanitized captures, real exit code.

## Hard rules (both agents)

No Git operations by B. No paid AI requests ("Generate briefing" never
clicked). No secrets printed/committed. Never weaken assertions. Missing
never zero-filled/interpolated. Synthetic fixtures isolated
(evidence_label="synthetic") and only if no real case exists. S03
api/schemas.py 0-diff. B runs focused tests + scoped ruff on its files and
reports a diff summary; main reviews B's full diff before integration.
