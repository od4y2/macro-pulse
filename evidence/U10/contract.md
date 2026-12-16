# U10 — Historical Replay and Releases: pinned shared contract

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · starting HEAD
6154d1f417c65e11fa1b3a103554156bfe61f7ce (U09, accepted). Strategy: main + 2
subagents (B replay engine, A frontend views), genuine parallelism, NON-OVERLAPPING
file ownership. ONLY the main agent performs Git operations. This contract is pinned
BEFORE dispatch; subagents must not change shared interfaces or touch paths they do
not own. Main reviews BOTH full diffs before integration.

## Objective (U10 prompt)

"Show which observations were demonstrably available at a chosen cutoff." Add an
explicit historical cutoff SEPARATE from freshness; for each period select the latest
CONFIRMED PUBLIC RELEASE at or before cutoff using documented timezone and date
precision; exclude unverifiable rows and report exclusions; label incomplete archives.
Add a latest-releases panel on Overview using ACTUAL release dates only; distinguish
stored snapshots from public availability; keep replay context visible in tables,
charts, exports AND cache keys; restrict replay to verified coverage. Preserve units,
dates, metadata, quality flags, missingness; isolate synthetic fixtures.

Acceptance: NO future revision appears before its release. WITHOUT release metadata the
affected feature explicitly reports UNAVAILABLE history. All tests + smoke pass; remote
branch + annotated tag resolve to the same tested commit.

## REAL-DATA REALITY (independently verified — evidence/U10/real-release-coverage.txt)

Full-pagination live-API sweep + local docker DB cross-check (API total 8126 == DB
normalized 8126 → SAME local docker DB; Neon untouched):
- 8126 rows; release_time == retrieval_time for ALL 8126 (release_time is a RETRIEVAL
  PROXY, not a confirmed publication date).
- release_calendar: 0 rows total, 0 actual_release NOT NULL, 0 scheduled_release NOT
  NULL → completely UNPOPULATED.
- evidence_label: all "real"; 2 vintages (2026-09-01, 2026-09-10); 0 multi-vintage groups.
=> NO confirmed public release dates exist on real data. U10 replay reports UNAVAILABLE
history on real data (every row unverifiable, excluded + reported). The Jan/Feb-10/Mar-15
replay logic is pinned on ISOLATED SYNTHETIC fixtures (evidence_label="synthetic").
Mirrors the U06 no-eligible-base / U09 no-multivintage honest-unavailable pattern.

## CONFIRMED-PUBLIC-RELEASE operational definition (documented; never fabricated)

- The AUTHORITATIVE confirmed public release source is release_calendar.actual_release
  (a core entity per docs/Architecture.md). It is UNPOPULATED and the query service
  exposes NO release-calendar endpoint (pinned S03 api/ 0-diff — no new endpoint).
- Per-row signal available under the pinned ObservationOut schema: a stored vintage's
  release_time is a CONFIRMED PUBLIC RELEASE date ONLY when it is a genuine publication
  timestamp DISTINCT from ingestion, i.e. release_time != retrieval_time. When
  release_time == retrieval_time it is an INGESTION PROXY (the verified real-data
  condition) → NO confirmed public release date → the row is UNVERIFIABLE and EXCLUDED.
  This implements the data skill verbatim: "Do not ... imply a historical release from
  ingestion alone." The conservative direction (equal → excluded) can never create
  look-ahead; a distinct publication timestamp is used as public availability.
- release_time is NEVER used as a publication date when it equals retrieval_time.
  scheduled_release (a calendar expectation) is NOT a confirmed release and is never
  used. No date is manufactured; missing/non-parseable release timestamps → excluded.

## FOUR DISTINCT DATES (kept separate, never conflated)

observation period (`period`) != publication/public-release (confirmed release_time when
distinct) != ingestion/retrieval (`retrieval_time`) != vintage (stored snapshot stamp).
Selection is by CONFIRMED PUBLIC RELEASE, never by vintage or retrieval alone.

## TIMEZONE + DATE PRECISION (documented)

- Confirmed release datetimes are ISO-8601, parsed and normalized to UTC.
- The historical cutoff is a DATE (DAY precision, UTC), SEPARATE from the freshness
  as-of date (the sidebar "As-of date (freshness)" is untouched).
- A confirmed release is available at cutoff iff `release.astimezone(UTC).date() <= cutoff`
  (day-precision INCLUSIVE: a release timestamped any time on the cutoff UTC day counts).
- Per period, among vintages with a confirmed release <= cutoff, select the LATEST by
  confirmed release datetime; deterministic tiebreak vintage ASC then retrieval_time ASC.
- cutoff=None → "latest" mode (no historical restriction): latest confirmed release per
  period. Toggling back to latest restores this.

## CACHE KEYS (replay context visible)

The replay panel consumes the SAME already-fetched all-vintage observations
(vintage_mode="all", the Provenance fetch) — a DISTINCT cache key from the latest-only
read, so a replayed view can never serve the latest-only cache entry. The cutoff is a
PURE CLIENT-SIDE filter and the confirmed-release index is built client-side from the
rows in hand → ZERO extra API requests (U09 pattern). Replay context is carried by the
vintage_mode="all" cache-key dimension; the cutoff/mode travel in tables, charts (title +
caption) and exports (replay_cutoff + replay_mode columns). Cache neutrality proven by
the AppTest request-counter (zero extra /observations on cutoff toggle + re-run).
NO change to fetch.py / client.py / api/ (the confirmed-release signal is per-row).

## FILE OWNERSHIP (non-overlapping)

- B "u10-replay": src/macropulse/views/replay.py (NEW) + tests/test_replay.py (NEW).
- A "u10-replay-views": src/macropulse/views/labels.py (APPEND only) +
  src/macropulse/views/summary.py (APPEND only) + tests/test_replay_views.py (NEW).
- main: app/dashboard.py (Provenance "Historical replay" panel + Overview latest-releases
  panel + cutoff control), tests/test_replay_lab.py (NEW), scripts/smoke_browser.js (u10
  session), evidence/U10/*, state docs, Git checkpoint.
- FROZEN / 0-diff: api/ (incl. schemas.py), pairing.py (U07), regression.py (U08),
  indexing.py (U06). charts.py DISPLAY_MODES / COMPARISON_VIEWS / scatter_chart /
  add_fit_line / revision_bar / __all__ literal byte-unchanged; the replay chart REUSES
  the frozen line_chart over the selected rows (cutoff in title) — NO new chart type, NO
  charts.py change required. labels.py / summary.py: pure appends + new import lines, no
  deletions of existing content; existing __all__ literals byte-unchanged (append via
  __all__ += if present).

## B — views/replay.py PURE engine (no streamlit/plotly/numpy/scipy/pandas; AST+source pinned)

May import pure view helpers (overview.source_url/source_label/PERCENT_UNITS,
assembly._fmt_value/MISSING, naming) — never re-derive them. Mirrors revisions.py.

Closed vocabularies (exact tuples):
- REPLAY_STATUSES = ("ok", "no_confirmed_release", "after_cutoff", "empty")
- REPLAY_MODES = ("latest", "historical")
- ARCHIVE_STATES = ("available", "incomplete", "unavailable")
- REPLAY_CSV_HEADER = (
    "country_iso3","indicator_id","unit","period","replay_mode","replay_cutoff",
    "selected_vintage","selected_value","confirmed_release","retrieval_time","status",
    "n_vintages","n_confirmed","n_available_at_cutoff","source_system","source_code",
    "evidence_label","quality_grade","missing_reason",
  )  # 19 columns; replay_cutoff/replay_mode carry export context.

Dataclasses (frozen):
- ReplaySelection: country_iso3, indicator_id, unit, period, selected_vintage (str|None),
  selected_value (float|None), confirmed_release (str ISO|None), retrieval_time (str),
  status (REPLAY_STATUSES), n_vintages (int), n_confirmed (int),
  n_available_at_cutoff (int), source_system, source_code, evidence_label, quality_grade,
  missing_reason (str|None), selected_row (dict|None — the FULL selected observation dict,
  preserving units/dates/metadata/quality/missingness; None unless status ok).
- ReplayResult: selections (tuple[ReplaySelection,...]), selected_rows (tuple[dict,...] —
  ok selections' rows, period ASC), cutoff (date|None), mode (REPLAY_MODES), n_rows (int),
  n_groups (int), n_ok (int), n_excluded_no_release (int), n_excluded_after_cutoff (int),
  archive_state (ARCHIVE_STATES), confirmed_release_count (int),
  exclusions (tuple[dict,...]).

Functions (signatures pinned):
- confirmed_release_index(observations: list[dict]) -> dict[tuple[str,str,str,str,str], datetime]
  key=(country_iso3, indicator_id, unit, period, vintage); value = aware UTC datetime of
  release_time ONLY when release_time != retrieval_time (both parsed ISO; equal or
  non-parseable → absent). Never fabricate.
- replay_at_cutoff(observations: list[dict], cutoff: date | None,
                   confirmed_releases: dict | None = None) -> ReplayResult
  confirmed_releases None → confirmed_release_index(observations). Group by
  (country,indicator,unit,period). Per group: n_confirmed = vintages with a confirmed
  release; available = confirmed <= cutoff (cutoff None → all confirmed). no confirmed →
  status no_confirmed_release (excluded); confirmed but none <= cutoff → after_cutoff
  (excluded); else select latest by (confirmed_release, vintage, retrieval_time) → ok,
  selected_row = that observation dict. archive_state: unavailable if
  confirmed_release_count==0; available if every group ok; else incomplete. exclusions
  record every non-ok group {period, reason, detail, n_vintages}.
- replay_history_rows(result) -> list[dict]  # columns:
  ["period","unit","selected_vintage","selected_value","confirmed_release","status",
   "n_confirmed","n_available_at_cutoff","source","source_url"]
  selected_value via assembly._fmt_value (MISSING for None); confirmed_release ISO date or
  "unavailable"; source via overview.source_label; source_url via overview.source_url.
- replay_exclusions_rows(result) -> list[dict]  # ["period","reason","detail","n_vintages"]
- replay_export_csv(result) -> str  # exact REPLAY_CSV_HEADER; one row per group;
  replay_cutoff = cutoff.isoformat() or "latest"; replay_mode = result.mode;
  selected_value full-precision repr (None → ""); evidence_label preserved verbatim.
- latest_releases_rows(observations, indicator_by_id, confirmed_releases=None) -> list[dict]
  # Overview panel data, per headline indicator present:
  ["indicator_id","title","latest_stored_vintage","latest_stored_period",
   "latest_confirmed_release","public_availability","source","source_url"]
  public_availability ∈ {"confirmed","unavailable"}; latest_confirmed_release = max
  confirmed release ISO date for that indicator or "unavailable (no confirmed release
  date)"; latest_stored_vintage/period from the latest stored snapshot (DISTINCT from
  public availability). Uses overview.HEADLINE_INDICATORS ordering; title via naming.

## A — labels.py + summary.py APPENDS (exact-string pins; preamble-first; no causal claim)

labels.py new constants (exact strings pinned in tests/test_replay_views.py):
- REPLAY_NOTE — describes historical replay: latest confirmed public release at/before a
  UTC day cutoff; separate from freshness; unverifiable rows excluded + reported.
- REPLAY_TIMEZONE_NOTE — "Confirmed release timestamps are UTC; the cutoff is a UTC day
  (inclusive)." (exact wording pinned by A's tests).
- REPLAY_UNAVAILABLE_NOTE — without confirmed release metadata, history is UNAVAILABLE
  (release_time is an ingestion proxy; release_calendar unpopulated). Never fabricated.
- REPLAY_INCOMPLETE_NOTE — incomplete archive: some periods have confirmed releases,
  others are excluded; exclusions named.
- REPLAY_NO_RELEASE_NOTE — a period with no confirmed public release date is unverifiable.
- REPLAY_LATEST_NOTE — latest mode shows the latest confirmed release (no cutoff).
- replay_history_caption(rows) -> str ; replay_exclusions_caption(rows) -> str ;
  latest_releases_caption(rows) -> str.
summary.py:
- replay_text_summary(result) -> str — starts with SUMMARY_PREAMBLE; names mode + cutoff
  (or "latest"), counts ok/excluded, archive state; component-free; NO causal claim.
- latest_releases_text_summary(rows) -> str — starts with SUMMARY_PREAMBLE; distinguishes
  stored snapshots from public availability; names unavailable series.
Existing labels.py/summary.py content + __all__ literals byte-unchanged (appends only).

## main — dashboard wiring + AppTest + browser

- Provenance view: NEW "Historical replay" subheader AFTER the U09 revision explorer,
  consuming the SAME all-vintage `obs`. A replay-mode control (radio: "Latest available"
  / "Historical cutoff", key="replay-mode") + a cutoff date_input (key="replay-cutoff",
  shown only in historical mode) SEPARATE from the sidebar freshness as-of. Renders:
  replay_text_summary (preamble-first), REPLAY_NOTE + REPLAY_TIMEZONE_NOTE captions,
  the replay history table (key="provenance-replay-history"), the exclusions report
  (key="provenance-replay-exclusions"), a replay chart REUSING line_chart over
  result.selected_rows with the cutoff in the title (key="provenance-replay-chart"),
  the archive-state label (unavailable/incomplete info), and a replay CSV export
  (key="provenance-replay-export", file macropulse-replay-<indicator>-<iso3>.csv).
  Real data → UNAVAILABLE history (no confirmed releases); honest empty chart, exclusions
  named. NO source row overwritten.
- Overview: NEW "Latest releases" panel using latest_releases_rows over overview_obs —
  ACTUAL confirmed release dates only; distinguishes stored snapshot (vintage) from public
  availability; real data → unavailable per series. Preamble-first text summary.
- tests/test_replay_lab.py: AppTest over the U07 synthetic panel (reuse dash_env /
  _panel_handler / _fig / _download_spy / _caption_text / _info_text / _markdown_text).
  Synthetic confirmed releases via DISTINCT release_time != retrieval_time on injected
  rows (evidence_label="synthetic"). Hand-derived pins (below). Cache-neutrality
  request-counter. Real-data honest unavailable. Existing U07/U08/U09 guards preserved.
- scripts/smoke_browser.js: u10 session exercising the replay flow (cutoff toggle Feb 9 /
  Feb 10 / Mar 15 on a synthetic-backed flow OR the real unavailable state), latest-releases
  panel, export; briefingGenerationTriggered:false (Generate briefing NEVER clicked).

## ACCEPTANCE PINS (synthetic, hand-derived; evidence_label="synthetic")

Synthetic USA cpi_inflation period 2026-01-01, three vintages (out-of-order input):
- initial: value 2.1, vintage 2026-02-10, release_time 2026-02-10T13:30:00Z,
  retrieval_time 2026-02-10T14:00:00Z  → confirmed public release 2026-02-10.
- revision: value 2.4, vintage 2026-03-15, release_time 2026-03-15T13:30:00Z,
  retrieval_time 2026-03-15T14:00:00Z  → confirmed public release 2026-03-15.
- LOOK-AHEAD TRAP: value 2.9, vintage 2026-02-01 (stored EARLY), release_time
  2026-04-01T13:30:00Z (published LATE), retrieval_time 2026-02-01T14:00:00Z.
Pins:
- cutoff 2026-02-09 → January NOTHING (all confirmed releases > cutoff → after_cutoff;
  selected_rows empty for January; "February 9 shows nothing").
- cutoff 2026-02-10 → initial release selected, value 2.1, confirmed_release 2026-02-10;
  revision + trap excluded ("February 10 the initial release").
- cutoff 2026-03-15 → revision selected, value 2.4, confirmed_release 2026-03-15; trap
  (Apr 1) STILL excluded ("March 15 the revision"; no future revision before its release).
- cutoff 2026-04-01 → trap selected value 2.9 (latest confirmed).
- The trap is NEVER selected at Feb 10 / Mar 15 despite its EARLY vintage 2026-02-01
  (selection by publication, not storage → look-ahead prevented).
- unknown/no-release: a period whose vintages all have release_time==retrieval_time →
  no_confirmed_release, excluded + reported.
- toggle back to latest (cutoff=None) → latest confirmed release per period (January →
  trap 2.9, confirmed 2026-04-01).
- REAL data: confirmed_release_count==0 → archive_state "unavailable" → UNAVAILABLE
  history; every group no_confirmed_release; exclusions reported; empty replay chart;
  Overview latest-releases public_availability "unavailable" per series.
- CSV: exact 19-col header; replay_cutoff/replay_mode columns carry context; every row
  evidence_label="synthetic" (never laundered to real); history==chart==CSV identity.

## 23 MANDATORY QUALITY GATES (per unit; mirror U09)

1 prior state + remote (HEAD==remote==U09 peeled tag 6154d1f); 2 read-first (state docs +
U10 prompt + checkpoint/data/interface/smoke skills); 3 contract pinned before parallel
work; 4 baseline preserved (1601 passed before edits); 5 owned paths only + B engine pure
+ main independent offline cross-check of every acceptance pin; 6 focused new tests B+A;
7 existing focused regressions + wiring AppTest; 8 full suite; 9 smoke module; 10 scoped
ruff check+format; 11 S03 schemas 0-diff; 12 api/ + frozen views 0-diff; 13 secret scan;
14 browser smoke real exit code (briefing NEVER clicked); 15 capture review; 16 in-browser
API identity / cache neutrality; 17 acceptance real + synthetic; 18 evidence complete;
19 state docs updated (no history deleted); 20 staged review (--check + full diff + 0-diff
pins + no pycache/env/secret); 21 main-only commit + push + remote branch verify;
22 annotated tag + push + peeled verify (prior tags unmoved); 23 post-push receipt outside
the tested commit (rollback ONLY via separately authorized git revert on a recovery branch).

Commit "U10: Historical Replay and Releases"; annotated tag macropulse/r20261215a/U10
message "U10 verified smoke checkpoint". Stage evidence/U09/post-push-receipt.txt at the
U10 checkpoint (carried forward). Stop after U10 acceptance → auto-proceed U11 (standing
directive supersedes the prompt's "stop after U10"). Never fabricate; never weaken an
assertion; never move existing tags; only main performs Git; synthetic fixtures isolated.
