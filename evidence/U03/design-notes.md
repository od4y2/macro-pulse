# U03 — Coverage and Date Defaults: design notes

## Session constants
- REMOTE = origin (https://github.com/od4y2/macro-pulse.git)
- BRANCH = innovationlab-upgrade
- RUN = r20261215a  → tag `macropulse/r20261215a/U03`
- Starting HEAD / previous good SHA (U02 rollback target) =
  `7448445d6b319e2a3a12424e5e8232b6d7b49f13`
- U01 rollback = `b344c79d121bd0d654419a63f55a27b36ad8486f`
- Track base = `c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b`

## Prior-state check (baseline, before editing)
- `git branch --show-current` = innovationlab-upgrade ✓
- `git rev-parse HEAD` = 7448445d6b319e2a3a12424e5e8232b6d7b49f13 ✓
- `git rev-parse macropulse/r20261215a/U02^{}` = 7448445… (U02 accepted tag peels
  to starting HEAD) ✓
- `git status --short` = clean (no uncommitted application changes) ✓
- Services: API :8000 `/health` = {"status":"ok","data_mode":"database"};
  Streamlit :8130 = HTTP 200; docker `macro-pulse-db-1` Up (healthy). ✓
- Deployment triggers inspected: the `deploy` orphan branch (origin/deploy) is
  the Streamlit Community Cloud target; U03 touches only `innovationlab-upgrade`
  application/view code + tests + docs + evidence. No deploy branch change, no
  merge, no CI trigger touched. Neon production untouched (tests use local docker).

## Objective
Make sparse series legible without losing missing periods.

## Evidence-backed gaps in the current code (why U03 is needed)
Traced through `app/dashboard.py`, `views/assembly.py`, `views/labels.py`,
`views/theme.py`, the catalog, and the live local API:

- **G1 — initial chart range is the full served grid, not the observed span.**
  `line_chart` (dashboard.py:211) sets NO x-axis `range` (`layout_update` xaxis
  has no range), so Plotly auto-ranges to every served period. A sparse survey
  series (5 valued years inside a 1960–2025 annual grid) renders its 5 points
  scattered across a mostly-empty 66-year axis — hard to read. Contract: choose
  the initial range from the first/last VALID observation.
- **G2 — the country view never shows coverage counts.** `coverage_counts`
  (assembly.py:271) already splits `source_no_data` (NULL row the source itself
  reported) from `no_record` (grid period with no row = retrieval gap) and
  carries `first_observed`/`last_observed`, but only the COMPARISON view renders
  it (via `merge_freshness`). `chart_caption` reports the GRID span as
  "Coverage" (e.g. "66 periods (1960 to 2025)"), not the observed count/span.
  Contract: show observed count, span and source-confirmed gaps SEPARATELY from
  retrieval failures.
- **G3 — no explicit single-observation / no-data state.** The baseline country
  and comparison views render a blank chart for an all-missing selection with
  no explicit "no observed values" message, and a lone observed point with no
  "single observation" note. This is a CODE gap (the renderer never names the
  state), independent of which selection triggers it. Contract: show a single
  observation or no-data state explicitly. (The states are pinned on the
  synthetic fixture in pytest; no real single-country+indicator selection is
  fully all-NULL in latest vintage — see the corrected real-data note below.)
- **G4 — no metadata-gated survey label.** Contract: use survey labels only when
  supported by metadata. The catalog supports survey wording for the Findex
  indicators (`account_ownership_pct`, `digital_payments_made_pct`:
  `primary_source.coverage`, `comparability_notes`, `limitations` all say
  "survey"); other indicators do not. `IndicatorOut` (the API wire shape) has NO
  survey flag, so the gate must read the catalog metadata, not the wire.
- **G5 — no full-history access control on the country chart.** Contract:
  preserve full-history access, gap reasons and export.

## Real-data note (synthetic fixture for determinism; real data mirrors it)
The U03 acceptance is pinned on an ISOLATED SYNTHETIC fixture
(evidence_label="synthetic", never presented as observed), per the contract and
DataGovernance, so the focused tests are deterministic and independent of dev-DB
contents. The SAME shape exists in REAL dev-DB data (measured):
`account_ownership_pct`, latest vintage, serves 66 periods (1960–2025) per
economy with 5 valued waves (2011/2014/2017/2021/2024; MEX 2022) and 61
source-confirmed NULL gaps (`wb_missing_value`), evidence_label="real",
vintage 2026-09-10. The browser smoke verifies the changed flow on this REAL
sparse survey series (Observed 5 / Grid 66 / Source-confirmed gaps 61 / No
record 0 + metadata-gated "Survey waves" note + observed-span default window +
full-history toggle) and on a DENSE series (gdp_real_growth) via the Comparison
Indicator selectbox (survey note gated OFF).

PAGINATION ARTIFACT corrected (do not repeat): a direct
`GET /observations?...&latest_vintage=true` without a large `limit` returns only
page 1 (DEFAULT_LIMIT, ordered indicator/country/period). For
account_ownership_pct page 1 = periods 1960–2009, all NULL (waves start 2011),
which masquerades as an "all-NULL series". The client `_get_all` paginates ALL
pages, so the app sees all 66 periods incl. the 5 waves. An earlier working note
("all-NULL for every economy") was this artifact, not the real data.

The explicit all-missing / single-point / date-filter-excludes-all states are
exercised in pytest on the synthetic fixture (incl. a headless AppTest all-
missing no-data assertion); they are not forced onto real data in the browser
because no real single-country+indicator selection is fully all-NULL.

## Acceptance math (independently calculated expectation)
Synthetic fixture: annual periods 1960–2025 inclusive = 2025−1960+1 = **66**
periods. Values only in 2011, 2014, 2017, 2021, 2024 = **5** observed.
Gaps = 66 − 5 = **61** (all source-confirmed NULL rows, `no_record`=0).
- Initial chart range = first/last valid = **2011-01-01 … 2024-01-01**.
- Full-history range = grid = **1960-01-01 … 2025-01-01**.
- coverage_counts: observed=5, missing=61, source_no_data=61, no_record=0,
  total_periods=66, first_observed=2011-01-01, last_observed=2024-01-01.
- No invented annual observations: the 61 gap years carry value=None +
  missing_reason, never a fabricated/interpolated/zero value.

## Intended paths (limited to objective + tests + docs + evidence + state)
1. `src/macropulse/views/charts.py` (NEW) — `line_chart` moved verbatim from
   dashboard.py + a new `x_range` parameter; pure-ish (plotly only, NO streamlit,
   no module-level app execution) so the figure x-range is directly unit-testable
   with the synthetic fixture. Episode overlays follow the RENDERED range.
2. `src/macropulse/views/assembly.py` — ADD pure helpers (existing functions
   unchanged): `observed_span`, `grid_span`, `default_chart_range`,
   `filter_by_period`, `coverage_state`.
3. `src/macropulse/views/labels.py` — ADD pure presentation (existing unchanged):
   `coverage_caption`, `survey_supported`, `survey_wave_note`,
   `coverage_state_note`.
4. `app/dashboard.py` — import `line_chart` from charts (remove the local def +
   the now-unused `import plotly.graph_objects as go`); country + comparison
   views gain: observed-span default range, a stable-key "Show full history"
   checkbox (full-history access), `coverage_caption`, explicit single/no-data
   state, metadata-gated survey note; band caption follows the rendered range.
   Tables/CSV/JSON export UNCHANGED (all served periods preserved). Briefing
   small multiples UNCHANGED (they intentionally show the full latest-vintage
   series).
5. `tests/test_coverage.py` (NEW) — focused normal/boundary/missing/invalid
   cases on the synthetic 1960–2025 fixture: all-missing, one point, unsorted
   order, date filter excluding every value; survey gating; direct line_chart
   x-range assertion; an isolated AppTest.from_file integration (mocked service,
   synthetic fixture) for the wiring + full-history toggle.
6. Docs/state (append, no history deletion): TASKS.md, STATUS.md,
   SESSION_STATE.md, docs/decisions.md, docs/CoBuildLog.md.
7. `evidence/U03/` — design-notes.md, test-results.md, limitations.md, run logs,
   browser captures, previous good SHA.

## Design decisions
- **Range is a VIEW default, not a data filter.** The chart x-range defaults to
  the observed span; "Show full history" expands it to the served grid. The
  table/export always carry every served period (66) with named gaps (61), so
  full-history access, gap reasons and export are preserved regardless of the
  chart window. `filter_by_period` is the pure date-filter primitive tested with
  a range that excludes every value (→ explicit no-data state, nothing invented).
- **Markers vs connections stay distinct from interpolation.** Unchanged:
  `connectgaps=False` unconditionally; `isolated_point_indices` marks observed
  points both of whose grid neighbours are missing (the survey-wave shape);
  `connected_observed_pairs` pins the join rule. The 5 survey years render as 5
  discrete markers, no bridging line, nothing interpolated/zero-filled.
- **Survey labels gated on catalog metadata.** `survey_supported(metadata)`
  reads coverage/comparability_notes/limitations for "survey"; the note renders
  ONLY when supported. The dashboard builds the metadata dict from
  `catalog_by_id[indicator_id]` (the catalog Indicator), not the wire IndicatorOut.
- **Explicit states.** `coverage_state` ∈ {empty, no_data, single, ok};
  `coverage_state_note` renders an explicit message for empty/no_data/single and
  None for ok. All-missing real Findex data now shows an explicit no-data state
  instead of a silent blank chart.
- **No architecture rewrite, no API/schema change, no data change.** The pinned
  S03 `api/schemas.py` is untouched. Additive view-layer helpers + a bounded
  line_chart move for testability.

## Skills applied (in order)
checkpoint (prior-state + baseline recorded; push/verify after smoke) →
interface (first-visit legibility, stable widget keys, native controls,
empty/single states, rerun/selection) → data (fixture vs independently
calculated expectation; provenance/missingness preserved; no invented values) →
smoke (focused → full pytest → macropulse.smoke → running-app browser check of
the changed flow; isolated deterministic fixtures; no paid generation) →
checkpoint (commit/push/tag/verify both refs).