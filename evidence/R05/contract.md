# R05 — Unified Research Engine: frozen interface contract

UNIT R05 · RUN refactor-20261217 · MODE B · branch codex/macropulse-refactor-20261217 (non-deploying)
PREV (R04 verified): fb5c2b6827891a9ae23e1b41c76f8f9fb7f49ae9 · BASE (U16.7): 809d8ba369dbc51396affc506c9e72c962c2954a
Frozen: 2026-12-17T12:55Z ( BEFORE any parallel implementation ). Crosswalk: A3 (+companion), E2, E3.
**NO schema changes. No migrations. No new DB objects.** Additive code only; every existing public
behavior preserved byte-for-byte unless explicitly declared here.

## 1. Ownership (disjoint writable paths; no concurrent same-file edits)

| Owner | Files (ONLY these) |
| --- | --- |
| Main | `src/macropulse/features/research_cases.py`, `features/result.py`, `features/registry.py`, `app/dashboard.py` (repo root), `views/__init__.py` (reserved), `analysis/__init__.py` (additive re-exports only), `docs/FeatureExtension.md`, state docs, `evidence/R05/*`, Git/DB/services/gates |
| Agent A | `src/macropulse/analysis/research.py` (NEW), `src/macropulse/analysis/aggregation.py` (NEW), `src/macropulse/views/pairing.py`, `views/regression.py`, `views/annual_comparison.py` |
| Agent B | `tests/test_r05_research_parity.py` (NEW) |
| Agent C | read-only review (A3/E2/E3 + protected surface); no writes |

Protected (unchanged): `features/releases_timeline.py` (+ its 89 domain + 14 AppTest = 103 regression
tests — never weakened), `features/overview_feature.py`, `features/country_profile.py`,
`features/__init__.py`, `views/revisions.py`, `replay.py`, `vintage_archive.py`, `indexing.py`,
`assembly.py`, `labels.py`, `naming.py`, `overview.py`, `charts.py`, `client.py`, `fetch.py`,
`gdp_levels.py`, `api/schemas.py`, `deps.py`, `briefing/*`, `methodology.py`, `db_sentinel.py`,
`refresh.py`, `analysis/vintage.py`, `scripts/smoke_browser.js`, `tests/conftest.py`, ALL existing
test files. No test amendments anticipated; if a protected test breaks, STOP at that gate and declare
a stricter-not-weaker amendment (R04 §7C precedent) before proceeding.

## 2. Frozen current behavior (the parity baseline — must not change)

- `views.pairing`: `build_pair_sample(x_obs, y_obs, *, x_indicator, y_indicator, mode, lag_steps,
  x_transform, y_transform, date_range=None, aggregation=None, country_order=None)` — exact parameter
  names/kinds/defaults (test_pairing:670). `aggregate_annual_mean(observations)` single parameter.
  `PairedPoint` (21 fields), `PairExclusion` (6), `PairSample` (16) — exact names/order, frozen
  (test_pairing:607/659). Closed vocabularies `PAIR_TRANSFORMS`, `PAIR_TRANSFORM_LABELS`,
  `SAMPLE_MODES`, `SAMPLE_MODE_LABELS`, `VINTAGE_POLICY="latest"`, `EXCLUSION_REASONS` (7),
  `AGGREGATION_ANNUAL_MEAN="annual_mean"` (test_pairing:533). `PAIR_PRESETS` exact registry
  (test_pairing:1995), `preset_for_key`, label roundtrips, `indicator_frequency/unit`,
  `frequencies_compatible`. `_PAIR_CSV_HEADER` 21 columns exact; `pair_export_csv` one row per point,
  repr full precision, `\r\n`, QUOTE_MINIMAL, None→"". `pair_matrix_rows`, `exclusion_rows`.
  `_resolve_latest` thin delegation to `analysis.vintage.resolve_latest` — pinned by
  test_r04_snapshot:892–905 (same result, same error type AND message; parametrized over
  pairing AND indexing).
- `views.regression`: `RegressionFit` (17 fields), `Window` (3), `WindowFit` (7) exact order/frozen
  (test_regression:327). `FIT_STATUSES` (6), `CI_LEVEL=0.95`, `COVARIANCE_ESTIMATOR`,
  `OLS_ASSUMPTIONS`, `SAMPLE_POLICY` verbatim (labels.py:38 imports these four). `fit_ols`,
  `fit_sample`, `student_t_ppf_975`, `fitted_line` (charts.py:61 imports), `default_windows`,
  `compare_windows` (annual+time_series guard). `_REGRESSION_CSV_HEADER` 15 columns exact;
  `regression_export_csv(sample, fit, window_fits)` full row + window rows, None→"".
- `views.annual_comparison`: `complete_year_means` entry dict keys exactly {mean, months, year,
  periods, unit, vintage, evidence_label, quality_grade}; max-(period,vintage) resolution per month
  INCLUDING NULL rows (newer NULL supersedes older observed); evidence common-or-"mixed", grade
  common-or-"ungraded"; vintage = max constituent; periods = 12 served strings calendar order;
  monthly rows only; `common_complete_years`, `latest_common_complete_year`, `common_annual_bars`,
  `annual_incompatible_coverage`, `no_common_annual_message`, `mixed_latest_dates_message`,
  `annual_coverage_note`, `annual_bar_text_summary`, `ANNUAL_MEAN_DEFINITION`, `MONTHS_PER_YEAR=12`
  (51 protected tests).
- `features.research_cases`: four builders `(observations, indicator_by_id, *, params=None) ->
  FeatureResult`; headline keys, finding/limitation text, parameters metadata keys, warnings,
  exclusions, suppress_values state — all pinned by 43 tests incl. hand-computed slopes, byte-unchanged
  fifth registration, never-mutate, fresh-subprocess purity.
- `features.result.FeatureResult`: field names/types (list/dict) and equality preserved
  (test_u16_3_features:340 `result.values == cards` list equality). `features.registry`:
  registration guards, `KNOWN_CAPABILITIES`, descriptor identity pins (`d.loader is load_overview`).
- Dashboard/harness: widget keys `research-case-{id}-{chart,three-point,lag,base,cutoff,close}`,
  `research-lab-*` keys; "Sample: … n= … lag k" caption; lab CSV filenames
  `macropulse-pairs-{x}-{y}.csv` / `macropulse-regression-{x}-{y}.csv`; fit/window table headers;
  scatter marker counts + ONE additive fit-line trace; cache-neutral edits (zero extra
  /observations); app-wide standalone SUMMARY_PREAMBLE caption count stays exactly FOUR;
  u165 zero duplicate /observations, zero paid.

## 3. Target design (frozen interfaces)

### 3.1 `analysis/aggregation.py` (NEW, Agent A) — E2 shared named kernel

Pure module (no streamlit/plotly/DB/views/features imports). Dependency direction: views → analysis.

```python
POLICY_PARTIAL_OBSERVED = "partial_observed"   # U07 documented bridge: mean of OBSERVED members
POLICY_COMPLETE_12 = "complete_12"             # U16 common-annual basis: all 12 months observed
ANNUAL_POLICIES = (POLICY_PARTIAL_OBSERVED, POLICY_COMPLETE_12)
EXPECTED_MONTHS = 12

@dataclass(frozen=True)
class AnnualMean:
    country_iso3: str
    year: int
    policy: str
    mean: float | None            # partial: mean of observed (None iff zero observed);
                                  # complete_12: mean of 12 (None unless all 12 observed)
    expected_months: int          # 12
    observed_months: int          # ACTUAL contributor count
    periods: tuple[str, ...]      # constituent served periods, calendar order (observed members)
    missing_months: tuple[int, ...]
    unit: str
    vintage: str                  # legacy semantics per policy (see below)
    evidence_label: str           # legacy semantics per policy
    quality_grade: str            # legacy semantics per policy
    latest_verified_availability: str | None  # ISO; MAX observed-constituent release_time iff
                                  # EVERY observed constituent has a known release_time; else None
    availability_unknown_reason: str | None   # "no_observed_members" | "unknown_release_time" | None
```

- `resolve_monthly(rows, countries) -> dict[str, dict[tuple[int,int], dict]]`: exact
  `annual_comparison._resolved_monthly` semantics (monthly only, max (period, vintage) incl NULLs).
  NEW defensive guard: two rows with identical (country, period, vintage) but DIFFERENT value →
  `ValueError` naming "conflicting duplicate month" (impossible under uq_observation_identity;
  exact duplicates collapse). No protected fixture may trip this (full suite gates).
  The guard applies ONLY to `resolve_monthly` (complete_12 path). `aggregate_annual_rows`
  (partial-observed legacy projection) preserves the CURRENT duplicate handling verbatim —
  byte parity outranks the new guard on that path.
- `annual_means(rows, countries, *, policy) -> dict[str, dict[int, AnnualMean]]` — ONE kernel,
  both policies, rich facts. partial: groups latest-resolved input rows by (country, year)
  (monthly OR quarterly members; caller resolves vintages first, as today); vintage = max observed
  contributor vintage (zero observed → max member vintage); evidence "real" iff all observed real
  else "excluded"; grade "ungraded". complete_12: resolve_monthly first; only 12-observed years
  emitted; vintage = max constituent; evidence common-or-"mixed"; grade common-or-"ungraded".
- `aggregate_annual_rows(observations) -> list[dict]`: the legacy observation-shaped projection
  (template = first member sorted by (period, vintage); period f"{year}-01-01"; overrides exactly as
  today) — `views.pairing.aggregate_annual_mean` delegates here; output byte-identical.
- Availability NEVER substitutes retrieval_time; the FIRST month's release never represents the
  year (max, all-known rule); missing/unknown release_time → None + named reason.

### 3.2 `analysis/research.py` (NEW, Agent A) — A3 unified engine

Pure module. Moves the computation cores OUT of views (views keep display shaping + re-exports).
Moved verbatim (identical definitions, field order, signatures, vocabularies, pinned methodology
strings): pairing structures/constants/label-roundtrips/catalog-metadata/`build_pair_sample`/
`aggregate_annual_mean` (delegates to aggregation kernel)/`PAIR_PRESETS`/`preset_for_key`;
regression structures/constants/`_betacf`/`_betai`/`student_t_ppf_975`/`fit_ols`/`fit_sample`/
`fitted_line`/`default_windows`/`compare_windows`. `_resolve_latest` delegation preserved.
Internal private core may return facts; PUBLIC `build_pair_sample` signature/output unchanged.

New typed unified surface:

```python
ANNUAL_POLICY_COMPLETE = "complete_12"     # re-export of aggregation policy name
ALGORITHM_VERSION = "r05-research-v1"

@dataclass(frozen=True)
class ResearchRequest:
    x_indicator: str
    y_indicator: str
    mode: str
    lag_steps: int
    x_transform: str
    y_transform: str
    date_range: tuple[str, str] | None
    aggregation: str | None
    country_order: tuple[str, ...]         # deduped, order kept
    annual_policy: str | None              # None | "complete_12"; validated closed

@dataclass(frozen=True)
class AggregationFact:                     # one aggregated (leg, country, year)
    leg: str                               # "x" | "y"
    country_iso3: str
    year: int
    expected_months: int
    observed_months: int
    periods: tuple[str, ...]
    missing_months: tuple[int, ...]
    vintage: str
    evidence_label: str
    quality_grade: str
    latest_verified_availability: str | None
    availability_unknown_reason: str | None

@dataclass(frozen=True)
class IncompleteYear:
    country_iso3: str
    year: int
    observed_months: int
    missing_months: tuple[int, ...]

@dataclass(frozen=True)
class AnnualPolicyFacts:
    policy: str
    complete_years: tuple[tuple[str, tuple[int, ...]], ...]   # (country, years), selection order
    incomplete_years: tuple[IncompleteYear, ...]

@dataclass(frozen=True)
class PairResearch:
    request: ResearchRequest
    sample: PairSample
    fit: RegressionFit
    x_sources: tuple[str, ...]             # canonical-JSON sorted unique served source dicts
    y_sources: tuple[str, ...]
    aggregation_facts: tuple[AggregationFact, ...]   # empty when no aggregation applied
    annual_policy_facts: AnnualPolicyFacts | None    # None unless annual_policy == complete_12

def request_from_preset(preset_key, *, lag_steps=None, date_range=None,
                        country_order=None, aggregation=None,
                        annual_policy=None) -> ResearchRequest
    # SINGLE parameter-mapping site. annual_policy defaults None (lab policy_rate preset =
    # partial-observed bridge, NO complete-year filter). The rates CASE passes complete_12.

def compute_pair_research(request: ResearchRequest, x_obs: list[dict],
                          y_obs: list[dict]) -> PairResearch
    # THE one entry point: (1) validate; (2) if annual_policy == complete_12, pre-filter the
    # monthly side to complete calendar years EXACTLY as build_rates_result does today
    # (annual_comparison.complete_year_means semantics via the shared kernel); (3)
    # build_pair_sample; (4) fit_sample ONCE; (5) collect aggregation facts + policy facts.
    # Incompatible frequencies WITHOUT the documented bridge raise ValueError (guard, as today).

def canonical_json(value) -> str
    # json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    # UTF-8; ISO date strings; finite floats round-trip EXACTLY (Python repr shortest round-trip).

def sample_identity(sample: PairSample) -> str
    # sha256 hex of canonical_json({"parameters": {mode,x_indicator,y_indicator,x_transform,
    # y_transform,lag_steps,frequency,vintage_policy,aggregation,x_unit,y_unit,date_range(list|null),
    # countries(list)}, "rows": [ordered full 21-field point dicts sorted (country,y_period,x_period)]})

def research_manifest(sample, fit, *, window_fits=(), aggregation_facts=(),
                      annual_policy_facts=None, x_sources=(), y_sources=(),
                      snapshot=None, code_sha=None,
                      pairs_csv_sha256=None, regression_csv_sha256=None) -> dict
def manifest_json(manifest: dict) -> str   # canonical_json
```

Manifest dict keys: `manifest_version` (1), `algorithm_version`, `sample_id`, `indicators`
{x:{indicator_id,unit,sources},y:{…}}, `parameters` (canonical request incl annual_policy),
`rows` (ordered full point dicts), `exclusions` (ordered full dicts), `matched_y_periods`,
`fit` (all RegressionFit fields, None→null), `windows` (window+coverage+fit), `aggregation`
(fact dicts), `annual_policy` (facts dict|null), `snapshot` (str|null), `code_sha` (str|null),
`csv_sha256` {pairs,regression} (str|null each — recorded SEPARATELY from code_sha).
No clock reads (deterministic manifest). Unknown values are null, NEVER fabricated.
Reconstruction contract: manifest rows+parameters → PairSample → `pair_export_csv` bytes
== original; manifest fit (+windows) → `regression_export_csv` bytes == original;
recomputed `sample_identity` from manifest rows+parameters == recorded `sample_id`
(tamper-evident). Shuffled input rows → identical sample_id (canonical ordering).

### 3.3 Views become compatibility + display layers (Agent A)

- `views/pairing.py`: re-export EVERY public name currently accessible (incl. `PAIR_PRESETS`,
  `preset_for_key`, dataclasses, vocabularies, `build_pair_sample`, `aggregate_annual_mean`,
  `_resolve_latest`) from `analysis.research` — object identity preserved (`is` checks pass).
  Keeps `_PAIR_CSV_HEADER`, `pair_export_csv`, `pair_matrix_rows`, `exclusion_rows`
  (assembly `_fmt_value`/MISSING imports stay HERE, never in analysis).
- `views/regression.py`: re-export structures/constants/engine functions from `analysis.research`;
  keeps `_REGRESSION_CSV_HEADER`, `_csv_cell`, `_fit_csv_cells`, `regression_export_csv`; NEW
  `research_export_manifest(sample, fit, window_fits, *, snapshot=None, code_sha=None,
  pairs_csv=None, regression_csv=None, aggregation_facts=(), annual_policy_facts=None,
  x_sources=(), y_sources=()) -> str` — computes the two CSV texts' sha256 when the texts are
  passed (or None), delegates to `analysis.research.research_manifest` + `manifest_json`.
- `views/annual_comparison.py`: `_resolved_monthly`/`complete_year_means` delegate to the kernel;
  pinned entry dicts/messages byte-identical; message helpers unchanged.
- No views module imports analysis lazily to hide cycles; analysis NEVER imports views/features.

### 3.4 Features boundary hardening (Main)

- `features/result.py`: `FeatureResult` gains
  `computation: "PairResearch | None" = field(default=None, compare=False, repr=False)`
  (TYPE_CHECKING import only — runtime import surface unchanged; equality semantics UNCHANGED).
  `__post_init__` defensive `copy.deepcopy` of values/units/provenance/dates/warnings/exclusions/
  parameters via `object.__setattr__` (envelope never aliases caller containers; list/dict public
  types preserved for caller compatibility — residual documented in handoff).
- `features/registry.py`: `@runtime_checkable class FeatureLoader(Protocol):
  def __call__(self, rows: list[dict], *args: Any, **kwargs: Any) -> FeatureResult` and
  `FeatureFallback` (→ str). `FeatureDescriptor.loader: FeatureLoader`, `fallback: FeatureFallback`
  (was `Callable[..., object]` / `Callable[..., str]`). Registration guards unchanged; both real
  loaders and the test market loader satisfy the protocol.
- `features/research_cases.py`: phillips/rates builders call `compute_pair_research` ONCE
  (request via `request_from_preset`; rates passes `annual_policy="complete_12"` in the can_pair
  branch) and attach `computation=comp`; envelope text/parameters/warnings/exclusions UNCHANGED.
  Presets + frequency helpers imported from `analysis.research` (computation back-edge resolved).
  Formatting imports (labels/naming/overview) remain — presentation, documented. GDP/vintage
  builders unchanged (computation=None); indexing/replay/revisions/vintage_archive engine moves
  DEFERRED (out of R05 ownership; recorded in handoff).

### 3.5 Dashboard single-computation wiring (Main)

- `_render_research_case`: phillips/rates chart consumes `result.computation.sample/fit` — NO
  second `build_pair_sample`/`fit_sample`, NO duplicated complete-year filter, NO raw-params
  re-derivation. `computation is None` → the existing incompatible-frequency / empty states render
  from the envelope (prior projection preserved). Additive caption: `Sample ID {sid[:12]}…`
  (phillips/rates only; no SUMMARY_PREAMBLE text). GDP chart uses builder-resolved
  `head["base_period"]` (+ `base not in bases` guard mirroring the builder); vintage chart uses
  builder-resolved `head["period"]`/`head["cutoff"]` — single parameter source; same pure engines.
- Research lab: routes through `compute_pair_research` (request built from lab controls;
  annual_policy=None) — one sample+fit per render; window comparison unchanged. NEW additive
  download: label "Download research manifest (JSON)", key `research-lab-manifest-export`,
  filename `macropulse-manifest-{x}-{y}.json`, mime application/json,
  `_note_export_revision("research-lab-manifest-export")`; snapshot=DATASET_REVISION,
  code_sha=lazy `git rev-parse HEAD` (None on any failure — never fabricated), csv hashes from the
  EXACT legacy CSV texts (computed once, reused for both buttons). Existing CSV buttons/filenames/
  captions/keys unchanged. Zero extra API requests; zero paid.

### 3.6 Verified dependency facts (checked against source before freeze)

- `views/pairing.py` imports: `analysis.vintage.resolve_latest`, `catalog.CATALOG`,
  `metrics.transforms` (+`FREQUENCY_STEP_MONTHS`) — ALL lower layers, safe for analysis to import;
  `views.assembly.MISSING/_fmt_value` used ONLY in `pair_matrix_rows` (:712–713) and
  `exclusion_rows` (:732–733) — display shaping stays in views.
- `views/regression.py` imports `views.pairing` ONLY for type annotations (:341/:380/:425/:493);
  `assembly.MISSING/_fmt_value` for notes/CSV display. `_STATUS_NOTES`/`_PERFECT_FIT_NOTE` embed
  `MISSING` (= the literal string `"missing"`, assembly.py:33). Resolution: `analysis.research`
  defines `MISSING_TEXT = "missing"` (closed constant) and builds the note strings byte-identically;
  Agent B pins `views.assembly.MISSING == analysis.research.MISSING_TEXT` and note-string equality
  so drift is impossible. `views.regression` keeps importing assembly for `_csv_cell`.
- `views/annual_comparison.py` display helpers (`labels.quality_badge`, `naming.unit_display`)
  used ONLY in `annual_bar_text_summary` (:356–359) — message helpers stay in views; kernel move safe.
- `metrics/transforms.py`, `catalog.py`, `analysis/vintage.py` import NO views/features modules.
- `analysis/__init__.py` already exists (R04: re-exports `VintageConflictError`, `resolve_latest`);
  Main appends research/aggregation re-exports additively.

## 4. Economics / data integrity (unchanged, tested)

Transform BEFORE exact-calendar pairing (`_shift_months`, never row-index across gaps); lag sign
(k≥0, X at t−k); units/dates/vintage/evidence/quality travel untouched; missing never zero-filled/
interpolated; exclusions closed vocabulary; full precision (rounding display-time only); descriptive
OLS caveats verbatim; association never causation; synthetic fixtures labeled + isolated; no live
provider imports; zero paid requests; no DB writes in R05 (read-only clone for smokes).

## 5. Acceptance gates (in order; stop at first failure)

1. Focused: A's moved-engine parity + B's new file green (targeted runs).
2. Main integration verify: protected research suites (test_pairing 88, test_regression 38,
   test_u16_annual_comparison 51, test_u16_5_research_cases 43, test_u16_3_features,
   test_u16_3_market_adapter, lab/view AppTests, test_r04_snapshot selector pins,
   releases_timeline 103) — ALL green, no amendments.
3. FULL pytest MANDATORY — ONCE on the unchanged final candidate (baseline 3078 + B's new tests).
4. Leak scan + cluster verify (anchor-only before clone), CLI smoke, ruff lint + format.
5. Browser 7 scenarios (cold-1, warm-switch, u07-research-lab, u08-regression, u165-research-cases,
   u12-integration, u167-releases-timeline) on a recreated verified disposable clone
   (mp_refactor_20261217_r05smoke) + own services :8002/:8132; NO_CAPTURE=1; verify scenarios
   actually executed; zero console/page/request errors; zero paid.
6. `evidence/R05/parity.md`: test IDs, measured outcomes, risks; redacted counterexample on any
   failure; prior projection kept available until parity proven.
7. `evidence/R05/CODEX_REVIEW_HANDOFF.md` BEFORE the checkpoint commit: R01–R05 checkpoint map,
   finding resolution matrix A1–A6/E1–E4/T1–T3/S1–S2 (RESOLVED / PARTIALLY RESOLVED / DEFERRED /
   UNRESOLVED / NOT APPLICABLE) with file:line/test IDs/evidence; remaining debt (R08 deferrals),
   schema compat (no changes), API/CSV/snapshot compat, reproducibility, AI safeguards, limitations.
8. Secret scan → 18-step GIT_CHECKPOINT (PREV fb5c2b6; tag macropulse/refactor-20261217/R05;
   commit "R05: Unified Research Engine" + Co-Authored-By trailer) → committed-state smoke
   (health + one changed journey; NO second full suite) → cleanup (drop clone, stop own services,
   leak re-verify) → receipt outside repo → ONE Chinese summary (22 items) → **STOP**.

Acceptance criteria (prompt): no duplicate fitting or divergent projection; independent numeric
parity; explicit policy differences; reproducible sample. Failure fingerprint limit: 2 targeted
repairs per identical failure; then STOP with preserved state.
