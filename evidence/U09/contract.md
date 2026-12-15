# U09 — Revision Explorer: pinned shared contract (BEFORE dispatch)

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · starting HEAD
f3ba79c112633eee1d115b3a73cd560494da18e4 (U08, accepted). Strategy: main + 2
subagents (B revision engine, A frontend views), genuine parallelism, non-overlapping
file ownership. ONLY main performs Git operations. Main reviews BOTH full diffs
before integration.

## Objective / acceptance (U09 prompt)

"Reveal the effect of revisions without implying unavailable history." Extend the
Provenance view with first-available vs latest-stored series and revision bars.
Group by identical economy, indicator, unit and observation period. Order using
verified release metadata. Label FIRST STORED separately from CONFIRMED FIRST
RELEASE. Compute latest minus earliest comparable value. Show release history,
sources and units. If there are no multi-vintage periods, explain coverage and offer
only verified alternatives. Never overwrite source rows. Preserve units, dates,
metadata, quality flags and missingness. Isolate synthetic fixtures.

Acceptance: a SINGLE vintage shows UNAVAILABLE revision, NOT zero. Charts match the
history table and retain source links. All required tests + smoke pass. Remote branch
+ annotated tag resolve to the same tested commit.

## REAL-DATA REALITY (independently verified, evidence/U09/real-vintage-coverage.txt)

Full-pagination sweep of the live dev DB: 8126 rows, 8126 (indicator,country,unit,
period) groups, **ZERO groups with >1 vintage**. NO real revision chain exists.
gdp_real_growth holds two DISJOINT vintages (USA 2026-09-01 covers 2015-2025 n11;
2026-09-10 covers 1960-2014 n55 — no overlapping period); policy_rate only
2026-09-01; every other indicator a single vintage 2026-09-10. Therefore:
- The revision MATH (+0.7 pp out-of-order, single-vintage unavailable, identical
  repeated, downward correction, conflicting timestamps) is pinned on ISOLATED
  SYNTHETIC fixtures (evidence_label="synthetic"), per the standing directive
  ("isolated synthetic fixtures if no real multi-vintage coverage").
- REAL-data acceptance = the honest UNAVAILABLE state (every real selection has no
  multi-vintage period → revision unavailable, NOT zero) + the gdp disjoint-vintage
  VERIFIED ALTERNATIVE (two stored series shown as separate coverage spans, never a
  fabricated revision chain). Mirrors the U06 no-eligible-base pattern.

## Frozen / 0-diff (gates 11/12)

api/schemas.py + whole api/ 0-diff; views/pairing.py (U07), views/regression.py (U08),
views/indexing.py (U06) 0-diff; catalog, metrics, scope untouched; no data change;
never overwrite source rows. Pinned U04.1 DISPLAY_MODES + U05 COMPARISON_VIEWS EXACT.
scatter_chart (U07) + add_fit_line (U08) byte-unchanged. revision_bar is a NEW
EXCLUDED chart type (the U04.1 policy already names "revision" charts excluded): NO
display modes, NO episode bands, NO shapes.

## Reused primitives (import, never re-derive)

- views/overview.py: PERCENT_UNITS (frozenset: percent, percent_per_year,
  percent_per_annum, percent_gross, percent_of_adults, percent_of_gdp); source_url
  (source dict -> str|None, never invented); source_label; the exact Decimal(repr)
  subtraction + change_display convention (4.1-3.9 -> "+0.2 pp"; 0 -> "0 pp";
  non-finite -> named, never a number).
- views/assembly.py: _fmt_value (missing named "missing (<reason>)", full-precision
  repr otherwise).
- views/summary.py: SUMMARY_PREAMBLE = "Plain-text summary".
- views/theme.py: validated tokens only (entity colors / ACCENT / INK_* etc.).

## B "u09-revisions" — owns src/macropulse/views/revisions.py + tests/test_revisions.py

Pure module: NO streamlit/plotly/numpy import (pinned by a source-level test). May
import overview/assembly/labels constants. Consumes RAW observation dicts (the
all-vintage fetch), NOT the formatted provenance_rows.

### Dataclasses (frozen=True)

```
@dataclass(frozen=True)
class VintagePoint:
    vintage: str            # ISO date string (the verified stored snapshot date)
    value: float | None     # None == missing, never imputed
    release_time: str       # ISO datetime (retrieval proxy per S06/S07)
    retrieval_time: str     # ISO datetime
    source_system: str
    source_code: str
    evidence_label: str
    quality_grade: str
    missing_reason: str | None

@dataclass(frozen=True)
class RevisionChain:
    country_iso3: str
    indicator_id: str
    unit: str
    period: str             # ISO date string (the observation period)
    points: tuple[VintagePoint, ...]   # ordered by (vintage, release_time, retrieval_time) ASC
    first_stored: VintagePoint | None  # points[0]  (earliest stored vintage)
    latest_stored: VintagePoint | None # points[-1] (latest stored vintage)
    n_vintages: int
    status: str             # REVISION_STATUSES member
    delta: float | None     # exact latest-first comparable difference; None if unavailable
    timestamp_conflict: bool  # release_time order disagrees with vintage order (flagged, NOT reordered)
```

### Closed status vocabulary + precedence

```
REVISION_STATUSES = ("ok", "single_vintage", "no_comparable", "empty")
```
Precedence per group: n==0 -> "empty" (delta None); n==1 -> "single_vintage" (delta
None — UNAVAILABLE, NOT zero); n>=2 and (first_stored.value is None or
latest_stored.value is None or either non-finite) -> "no_comparable" (delta None);
else "ok" (delta = float(Decimal(repr(latest.value)) - Decimal(repr(first.value)))).
Identical repeated values (n>=2, same value) -> "ok", delta 0.0 (a GENUINE zero
revision, distinct from single_vintage unavailable).

### Ordering + conflicting timestamps

Order points by (vintage, release_time, retrieval_time) ASC — vintage is the VERIFIED
stored snapshot date (primary). timestamp_conflict = True iff sorting the points by
release_time yields a DIFFERENT sequence than sorting by vintage (detect & flag; the
chain is ALWAYS ordered by vintage, never silently reordered by an unverified
timestamp). first_stored = points[0], latest_stored = points[-1].

### Functions (exact signatures)

```
build_revision_chains(observations: list[dict]) -> list[RevisionChain]
    # group by (country_iso3, indicator_id, unit, period); sort chains by (period,
    # country_iso3, indicator_id) for stable display; empty input -> [].
revision_delta_display(chain: RevisionChain) -> str
    # ok: signed pp (unit in PERCENT_UNITS) else unit_display(unit), exact Decimal,
    #     reuse overview.change_display(latest.value, first.value, unit) convention;
    #     delta 0 -> "0 pp"/"0 <unit>".
    # single_vintage -> "unavailable (single vintage)"  (NEVER "0").
    # no_comparable  -> "not comparable (missing endpoint)".
    # empty          -> "unavailable (no stored vintage)".
revision_history_rows(chains: list[RevisionChain]) -> list[dict]
    # one row per period: keys EXACTLY
    # ["period","unit","n_vintages","first_stored_vintage","first_stored_value",
    #  "latest_stored_vintage","latest_stored_value","revision","status","source",
    #  "source_url"]
    # values formatted via _fmt_value (missing named); revision = revision_delta_display;
    # source = source_label of the latest_stored source; source_url = source_url(...) or "".
revision_bar_rows(chains: list[RevisionChain]) -> list[dict]
    # one row per chain: keys ["period","delta","status","unit"]; delta float|None
    # (None for unavailable — the chart names these, never plots a fake 0).
revision_export_csv(chains: list[RevisionChain]) -> str
    # ONE row PER VINTAGE POINT (full chain audit), repr values, \r\n, QUOTE_MINIMAL.
    # REVISION_CSV_HEADER EXACT (15 cols):
    # country_iso3,indicator_id,unit,period,vintage,value,release_time,retrieval_time,
    # source_system,source_code,evidence_label,quality_grade,missing_reason,
    # n_vintages,revision_delta
    # (revision_delta = repr(delta) or "" when None; repeated per point of the chain).
vintage_coverage(observations: list[dict]) -> list[dict]
    # per (indicator_id, vintage): keys ["indicator_id","vintage","n_periods",
    # "first_period","last_period"]; sorted by (indicator_id, vintage). The verified
    # alternative for disjoint vintages (separate stored spans, NOT a revision chain).
no_multivintage_message(observations: list[dict]) -> str
    # honest coverage explanation when NO group has >1 vintage: names the count of
    # stored vintages and that a revision needs >=2 vintages of the SAME period;
    # when gdp_real_growth's two disjoint vintages are present, names them as separate
    # stored coverage spans (the verified alternative), never a revision chain.
```

### Constants (engine-level, in revisions.py)

REVISION_STATUSES, REVISION_CSV_HEADER (exact 15-col tuple). UI prose disclosures
(REVISION_NOTE / FIRST_STORED_NOTE / SINGLE_VINTAGE_NOTE / NO_MULTIVINTAGE_NOTE /
CONFLICTING_TIMESTAMP_NOTE / captions) live in A's labels.py — B does NOT define them.

### B tests (tests/test_revisions.py) — normal/boundary/missing/invalid, synthetic only

Hand pins (unit "percent", evidence_label="synthetic", real catalog ids e.g.
cpi_inflation / USA / period 2024-01-01):
- OUT-OF-ORDER vintages: input shuffled [2.8@2026-03-01, 2.1@2026-01-01,
  2.4@2026-02-01] -> ordered points 2.1,2.4,2.8; first_stored 2.1, latest_stored 2.8;
  n_vintages 3; status "ok"; delta == 0.7 (exact); revision_delta_display == "+0.7 pp".
- SINGLE vintage (2.1@2026-01-01) -> status "single_vintage", delta None, display
  "unavailable (single vintage)" (assert NOT "0", NOT 0.0).
- IDENTICAL repeated (2.1@2026-01-01, 2.1@2026-02-01) -> status "ok", delta 0.0,
  display "0 pp".
- DOWNWARD correction (2.8@2026-01-01, 2.1@2026-02-01) -> delta -0.7, display "-0.7 pp".
- CONFLICTING timestamps: vintage asc v1<v2<v3 but release_time desc -> chain ordered
  by vintage, timestamp_conflict True, delta still +0.7 pp.
- MISSING endpoint (first or latest value None) -> "no_comparable", delta None.
- NON-FINITE endpoint -> "no_comparable", delta None.
- GROUPING: different unit / period / country / indicator -> separate chains.
- EMPTY input -> build_revision_chains [] ; no_multivintage_message names coverage.
- EXPORT: exact REVISION_CSV_HEADER, one row per point, repr values, \r\n.
- VINTAGE COVERAGE: disjoint gdp spans (2026-09-01 2015-2025; 2026-09-10 1960-2014).
- NON-PERCENT unit (e.g. "index") -> delta suffix is the unit, not "pp".
- Independent reference: hand Decimal deltas cross-checked (no scipy needed).
- Source-level purity test: revisions.py imports no streamlit/plotly/numpy.
Target ~55-70 tests (parametrized). NO live API calls in B tests (synthetic fixtures).

## A "u09-revision-views" — owns charts.py (append revision_bar) + labels.py (append)
## + summary.py (append) + tests/test_revision_views.py

A writes against the PINNED B interface above (RevisionChain fields, revision_bar_rows
dict keys, revision_history_rows dict keys). Append-only; scatter_chart/add_fit_line/
DISPLAY_MODES/COMPARISON_VIEWS byte-unchanged.

### charts.py APPEND

```
revision_bar(rows: list[dict], title: str, unit_title: str) -> go.Figure
    # rows = revision_bar_rows output (period, delta, status, unit).
    # EXCLUDED chart type: NO display modes, NO episode bands, NO layout.shapes.
    # One go.Bar trace of the OK deltas (delta is not None); x = period, y = delta.
    # Unavailable periods (delta None) are NOT plotted as 0 — named in a caption/
    # annotation text, never a fabricated bar. customdata hover carries
    # period/delta/status/source so the chart matches the history table.
    # Zero-row / all-unavailable input -> an honest empty figure (no bars) rather
    # than raising; the caller renders the unavailable note. theme tokens only.
```

### labels.py APPEND (verbatim UI prose; exact strings pinned by A tests)

```
REVISION_NOTE = (
    "Revisions are descriptive: the latest stored value minus the earliest "
    "comparable stored value for the same economy, indicator, unit and observation "
    "period. A revision is not a causal effect and implies no forecast."
)
FIRST_STORED_NOTE = (
    "First stored is the earliest vintage held in the database - not a confirmed "
    "first release. The release calendar is unpopulated and release_time is a "
    "retrieval proxy, so no confirmed first-release date is claimed."
)
SINGLE_VINTAGE_NOTE = (
    "Only one stored vintage for this period - a revision is unavailable, not zero."
)
NO_MULTIVINTAGE_NOTE = (
    "No observation period has more than one stored vintage for this selection, so "
    "no revision can be computed. Stored vintages are shown as separate coverage "
    "spans (a verified alternative), never merged into a revision chain."
)
CONFLICTING_TIMESTAMP_NOTE = (
    "Release timestamps disagree with vintage order for some periods; chains are "
    "ordered by the verified vintage date and the conflict is flagged, not silently "
    "reordered."
)
revision_bar_caption(...) / revision_history_caption(...)  # exact strings A pins
```

### summary.py APPEND

```
revision_text_summary(chains: list[RevisionChain]) -> str
    # component-free; EMBEDS SUMMARY_PREAMBLE as its FIRST line (U07/U08 pattern; the
    # wiring adds NO separate preamble caption). Names selection, n chains, n with
    # revisions, per-period first->latest + revision at full precision, single-vintage
    # unavailable named (NOT zero), closes with the no-causal/no-forecast caveat.
    # Empty chains -> an honest "no stored vintages" summary (still preamble-first).
```

### A tests (tests/test_revision_views.py) — exact-string pins + figure structure

- revision_bar: OK deltas plotted (y matches revision_bar_rows), unavailable NOT
  plotted as 0, zero shapes, no display-mode param, customdata hover, empty/all-
  unavailable honest figure, theme tokens.
- labels: each NOTE verbatim (exact string equality).
- summary: preamble FIRST line, full-precision pins, single-vintage unavailable named,
  no-causal caveat, empty-chain summary.
- chart==table: revision_bar y values == revision_history_rows "revision" numeric
  deltas for ok chains (the acceptance "charts match the history table").
Target ~28-35 tests. A may import B's revisions.py (pinned interface).

## main — owns app/dashboard.py + tests/test_revision_lab.py + scripts/smoke_browser.js
## + evidence/U09 + state docs + Git

dashboard.py Provenance tab: AFTER the existing all-vintage rows table, a "Revision
explorer" subheader + revision_text_summary(obs-derived chains) FIRST + the notes
(REVISION_NOTE/FIRST_STORED_NOTE/SINGLE_VINTAGE_NOTE/NO_MULTIVINTAGE_NOTE/
CONFLICTING_TIMESTAMP_NOTE as applicable) + revision history table (key
provenance-revision-history) + revision_bar chart (key provenance-revision-chart) +
the no-multivintage honest state (NO_MULTIVINTAGE_NOTE + vintage_coverage alternative
table) when no group has >1 vintage + "Download revision CSV" (key
provenance-revision-export, file_name macropulse-revisions-{indicator}-{iso3}.csv).
Reuses the SAME already-fetched all-vintage obs (NO extra fetch; revision explorer is
pure client-side -> zero extra API requests, request-counter AppTest). Stable keys.
Single-vintage real selection -> unavailable revision, NOT zero. gdp_real_growth ->
disjoint-vintage verified alternative. NEVER overwrite source rows.

tests/test_revision_lab.py (AppTest, ~10-14): synthetic multi-vintage fixture ->
+0.7 pp history+chart+CSV identity; single-vintage unavailable (not zero); real-data
no-multivintage honest state; gdp disjoint alternative; cache neutrality (request
counter); chart==table; source links retained; reversed/empty guards. Synthetic rows
evidence_label="synthetic", hand-derived constants confirmed offline against the
engine (never read back from the wiring).

smoke_browser.js: NEW u09-revision session (Provenance tab; real single-vintage
unavailable state NOT zero; gdp disjoint-vintage alternative; history table renders
all vintages; source links retained; chart region honest empty state on real data;
mobile 390x844; briefing visible NEVER clicked). Reuse named tab constants. The
synthetic +0.7 pp bar is covered by AppTest (no real chain exists). Assertions never
weakened; diagnose+preserve any harness attempt.

## 23 mandatory quality gates (per standing directive)

1 prior state + remote (HEAD==remote==U08 peeled f3ba79c; clean tree); 2 state+prompt+
skills read (checkpoint/data/statistics/interface/smoke); 3 contract pinned before
parallel work (this file); 4 baseline preserved (1485 before edits); 5 owned paths
only; 6 focused new tests (B + A); 7 existing focused regressions + wiring; 8 full
suite; 9 smoke module (python -m macropulse.smoke); 10 scoped ruff check+format; 11
S03 schemas 0-diff; 12 api/ + frozen views 0-diff; 13 secret scan; 14 browser smoke
(real exit code, briefing NEVER clicked); 15 capture review; 16 in-browser API
identity / cache neutrality; 17 acceptance real (honest unavailable) + isolated
synthetic (+0.7 pp); 18 evidence complete; 19 state docs updated; 20 staged review;
21 main-only commit "U09: Revision Explorer" + push + remote branch verify; 22
annotated tag macropulse/r20261215a/U09 "U09 verified smoke checkpoint" + push +
peeled verify == tested commit; 23 post-push receipt outside the commit (previous good
SHA f3ba79c U08). Auto-proceed to U10 only after full acceptance.

## Session constants

REMOTE=origin BRANCH=innovationlab-upgrade RUN=r20261215a. Test venv ~/venvs/mp-dev.
pytest: env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src ~/venvs/mp-dev/bin/python
-m pytest --ignore-glob='tests/* 2.py' -q -p no:cacheprovider. Smoke MODULE
python -m macropulse.smoke. Browser: DASH_URL=http://127.0.0.1:8130
API_URL=http://127.0.0.1:8000 NODE_PATH=/tmp/node_modules EVID_DIR=evidence/U09/browser
node scripts/smoke_browser.js. RESTART Streamlit :8130 after any dashboard/view change.
No paid LLM requests; "Generate briefing" NEVER clicked. Subagents perform NO Git.
