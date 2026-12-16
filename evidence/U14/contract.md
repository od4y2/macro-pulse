# U14 contract — pinned BEFORE dispatch (main + 2 subagents)

Unit: U14 Revision History and Replay. Branch innovationlab-upgrade, RUN
r20261215a. Starting checkpoint U13 ca2750219cd152d8383382c899317fb70999b25c
(remote-verified). Governing: prompts/MacroPulse_Phase2/U14_Revision_History_and_Replay.md,
MacroPulse_Plan.md §U14, 00_START.md, GlobalEngineeringContract, the Extended
Autonomous Execution Directive (U13->U16), skills checkpoint/data/interface/smoke.
Design rationale + probe evidence: evidence/U14/design-notes.md,
evidence/U14/probe/release-evidence.json.

## Hard boundaries (all agents)

- Only the MAIN agent runs Git operations and the real local-DB import.
  Subagents may use the DISPOSABLE macropulse_test DB via the existing pytest
  `session` fixture (auto-skips when PG is unreachable) - never the dev DB,
  never Neon, never any write outside tests' disposable fixtures.
- No live API calls from subagent tests (mocked transports only). The probe
  already ran (main); the real import is main's job after integration.
- No credential printing/modification; keys only to api.stlouisfed.org.
- api/ (S03 pinned schemas), briefing engine, ops/refresh.py,
  pipeline/normalize.py, views/replay.py, views/revisions.py: 0-DIFF.
  U09/U10 pinned label constants: verbatim, untouched (APPEND only in labels.py).
- Existing 8126 normalized rows + vintages: preserved byte-identical.
- No fabricated dates/values; missing never zero-filled; evidence_label never
  laundered; synthetic test fixtures clearly synthetic (never live evidence).
- File ownership is EXCLUSIVE (below). Read anything; write only owned paths.
- Test command: env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src
  ~/venvs/mp-dev/bin/python -m pytest <paths> -q -p no:cacheprovider
  (full suite baseline 1893 passed; ignore 'tests/* 2.py' duplicates).
  Lint: ~/venvs/mp-dev/bin/ruff check <owned files> + ruff format --check.
- Report back: files written, test counts/results, any contract deviation
  (deviations require main approval BEFORE proceeding - never silent).

## New indicator (MAIN owns catalog.py; everyone codes against this)

indicator_id="gdp_real_level_usa", name="Real GDP level (quarterly, chained
2017 dollars)", module="traditional-indicators",
unit="billions_chained_2017_usd_saar", frequency="quarterly",
seasonal_adjustment="seasonally_adjusted",
primary_source=SourceRef(system="fred", code="GDPC1", verified="confirmed",
coverage="United States only; quarterly SAAR, billions of chained 2017 dollars
(BEA via FRED/ALFRED); full history 1947Q1->latest; U14 imports the 2023+
vintage chain", countries=("USA",)), fallback_source=None,
fallback_status="primary-only", direction="higher_is_better".
INDEX_EXCLUSIONS gains this id (USA-only level; U15 owns cross-country GDP
indexing). SHORT_NAMES["gdp_real_level_usa"]="Real GDP level (US)";
UNIT_DISPLAY["billions_chained_2017_usd_saar"]="bn chained 2017 USD, SAAR".

## Subagent B — historical ingestion / vintage integrity

Owned: src/macropulse/connectors/fred.py (ADD methods only),
src/macropulse/db/models.py (ADD VintageImportBatch only),
alembic/versions/<new>_u14_vintage_import_batches.py (additive),
src/macropulse/ops/alfred_history.py (new),
tests/test_u14_fred_vintages.py, tests/test_u14_alfred_history.py (new).

### FredConnector additions (same transport/error/retry conventions as fetch_series)

- fetch_vintage_dates(series_id, *, realtime_start=None, realtime_end=None)
  -> list[datetime.date]  (GET fred/series/vintagedates, sort_order=asc,
  limit=10000; live-only: no key -> ConnectorError("no_api_key: ...") BEFORE
  any request, mirroring the realtime-window rule; dedupe+sort ascending).
- fetch_release_dates(release_id, *, realtime_start=None, realtime_end=None)
  -> list[datetime.date]  (GET fred/release/dates, same conventions).
- fetch_series_release(series_id) -> dict  (GET fred/series/release; returns
  {"release_id": int, "name": str, "press_release": bool, "link": str|None}
  for the FIRST release; no releases -> ConnectorError("no_release_evidence...").
  Live-only like the other metadata calls.)
- Errors: non-200 -> ConnectorError("http_error: <status> ...") with
  RetryableFetchError for 429/500/502/503/504 (reuse the existing helper);
  error_message in a 200 body -> ConnectorError; 60s timeout; key never in
  messages/logs. fetch_series itself: UNCHANGED.

### VintageImportBatch model (additive; existing models untouched)

Table vintage_import_batches: id PK; batch_key String(120) UNIQUE NOT NULL;
indicator_id String(64) NOT NULL; country_iso3 String(3) NOT NULL;
source_system String(20) NOT NULL; source_code String(64) NOT NULL;
observation_start Date NULL; observation_end Date NULL; vintage_start Date
NOT NULL; vintage_end Date NOT NULL; started_at DateTime(tz) NOT NULL;
finished_at DateTime(tz) NULL; status String(20) NOT NULL default "running"
(closed: running/succeeded/failed); n_vintages_fetched / n_points_fetched /
n_rows_inserted / n_rows_skipped_duplicate / n_raw_archived /
n_release_calendar_entries Integer NOT NULL default 0; manifest JSON NOT NULL
default list; notes Text NULL. Alembic: additive create_table, down_revision
="c9af6b543047" (verify against alembic/versions), reversible downgrade
(drop_table only). Tests' create_all picks the model up automatically.

### ops/alfred_history.py (new; pure plan + guarded persistence + CLI)

- plan_vintage_import(vintage_dates: list[date], release_dates: list[date],
  observation_start: date|None, observation_end: date|None) ->
  list[VintageFetchPlan]  PURE. VintageFetchPlan frozen dataclass:
  vintage: date; confirmed_release: date|None  (== vintage iff vintage in
  release_dates else None). Ascending vintage order; dedupe.
- import_vintage_chain(session, connector, *, indicator_id, country_iso3,
  series_id, release_id, vintage_start: date, vintage_end: date,
  observation_start: date|None=None, observation_end: date|None=None,
  batch_key: str, include_latest_full_history: bool=False, dry_run: bool=False,
  sleep=time.sleep, progress=None) -> ImportResult.
  Behavior (pinned):
  1. Indicator/country must already exist (raise PersistError-style clear
     error otherwise; reference data is seeded deliberately by main).
  2. connector.fetch_release_dates(release_id, realtime_start=vintage_start,
     realtime_end=vintage_end) + fetch_vintage_dates(series_id, same window);
     plan_vintage_import filters to [vintage_start, vintage_end].
  3. dry_run=True -> fetch NOTHING, write NOTHING; return the plan + zeros
     (ImportResult.dry_run=True, planned_vintages=len(plan)).
  4. Create the batch row (status running, started_at=now UTC). Duplicate
     batch_key -> clear error BEFORE any fetch (immutable batches: one key,
     one run; a re-run uses a NEW key and skips existing identities).
  5. Per vintage ASCENDING, ONE transaction each: fetch_series(series_id,
     country_iso3, observation_start/end, realtime_start=vintage,
     realtime_end=vintage) -> persist_raw_series FIRST (raw archive commits
     with the vintage) -> normalize_series -> for CONFIRMED vintages replace
     each record's release_time with the vintage DATE (dataclasses.replace;
     normalize's retrieval-proxy contract itself stays untouched) ->
     idempotency filter: drop records whose (indicator_id, country_iso3,
     period, vintage, source_id) already exists (count skipped; NEVER update
     or delete an existing row) -> persist_normalized -> release_calendar
     insert-if-missing per period whose FIRST confirmed vintage is this one
     (scheduled_release=actual_release=midnight-UTC of the vintage date;
     notes name release_id, the vintage, the date-precision convention and
     that scheduled==actual is the provider's single official calendar date).
     Commit the vintage. A failing vintage rolls back ITS transaction only,
     marks the batch failed (finished_at, manifest names the failure +
     category), re-raises; earlier vintages stay committed (honest partial
     archive, never silent).
  6. include_latest_full_history=True -> ONE extra fetch at the LATEST vintage
     with NO observation_start/end (full history), same per-vintage rules
     (its identities overlap the window import -> skipped, counted).
  7. Finish: batch status succeeded, finished_at, counts, manifest =
     per-vintage {vintage, confirmed_release, points, inserted, skipped,
     raw_rows, payload_sha256} + release_calendar count. Manifest and batch
     counts are the immutable provenance record.
  ImportResult frozen dataclass: batch_key, dry_run, planned_vintages,
  n_vintages_fetched, n_points_fetched, n_rows_inserted,
  n_rows_skipped_duplicate, n_raw_archived, n_release_calendar_entries,
  per_vintage: tuple[dict, ...], failed_vintage: date|None.
- rollback_import_batch(session, batch_key) -> dict  (RECOVERY REHEARSAL ONLY,
  main runs it on an ISOLATED copy): removes EXACTLY the manifest-recorded
  inserted normalized identities + raw rows + calendar entries + the batch
  row, in one transaction; REFUSES (raises, deletes nothing) if any recorded
  normalized row's value/vintage/release_time differs from the manifest
  (altered data is never deleted) or the batch is missing/running.
- CLI: python -m macropulse.ops.alfred_history --series-id GDPC1 --indicator
  gdp_real_level_usa --country USA --release-id 53 --vintage-start 2023-01-01
  --vintage-end 2026-12-16 --observation-start 2023-01-01 --batch-key KEY
  [--include-latest-full-history] [--dry-run] [--db-url URL]. Loads no env
  files itself (main exports the local URL explicitly); prints sanitized
  counts only; exit 0 succeeded / 2 failed.

### B tests (disposable test DB + mocked transports; NO live calls)

test_u14_fred_vintages.py: parsing/dedupe/sort of vintage+release dates;
release identity; no-key refusal before any request; http_error categories;
429 retryable; error_message; empty lists; key never in error text.
test_u14_alfred_history.py: plan purity/confirmed mapping; three timepoints
over an imported fixture chain via the UNCHANGED U10 replay engine
(before first release -> after_cutoff/no row; at first release -> ok with the
first value; after revision -> ok with the revised value); same-value vintage
stored + genuine 0 revision via U09; duplicate import (new batch_key) ->
zero inserts, skipped counted; failed vintage rolls back only itself (earlier
vintages intact, batch failed, manifest names it); release_calendar
insert-if-missing idempotent; confirmed release_time == vintage date at
midnight UTC != retrieval_time; unconfirmed vintage keeps the proxy;
no look-ahead (fixture vintage EARLIER than its confirmed release never
selects before the release); dry-run zero writes; rollback removes exactly
the batch rows and refuses altered data; batch_key uniqueness.

## Subagent A — independent replay / revision verification

Owned: src/macropulse/views/vintage_archive.py (new),
src/macropulse/views/labels.py (APPEND U14 section ONLY),
tests/test_u14_vintage_archive.py, tests/test_u14_labels.py (new),
scripts/u14_acceptance.py (new; MAIN runs it against real data after import).

### views/vintage_archive.py (PURE: no I/O, no clock, no streamlit/plotly)

Consumes the SAME raw all-vintage ObservationOut dicts as U09/U10.
- ARCHIVE_STATUSES = ("ok", "not_yet_visible", "empty")
  ARCHIVE_STATES = ("available", "incomplete", "unavailable")
- archive_at_cutoff(observations: list[dict], cutoff: date|None) ->
  ArchiveResult. Per (country, indicator, unit, period) group: among rows
  with vintage <= cutoff (ISO date compare; cutoff None -> all), select MAX
  vintage (tie: release_time then retrieval_time ASC, deterministic).
  No stored row -> "empty"; rows exist but none <= cutoff ->
  "not_yet_visible"; else "ok". ArchiveResult frozen dataclass:
  selections: tuple[ArchiveSelection, ...] sorted (period, country,
  indicator, unit); cutoff; n_groups; n_ok; n_not_yet_visible; n_empty;
  archive_state ("unavailable" iff n_ok==0, "available" iff all ok, else
  "incomplete"); exclusions: tuple[dict, ...] {period, reason, detail,
  n_vintages} for EVERY non-ok. ArchiveSelection frozen dataclass:
  country_iso3, indicator_id, unit, period, selected_vintage: str|None,
  selected_value: float|None, n_vintages: int, n_visible_at_cutoff: int,
  status, source_system, source_code, evidence_label, quality_grade,
  missing_reason, selected_row: dict|None (FULL row untouched).
  DOCSTRING + labels must state: this is the ARCHIVE VIEW (stored snapshot
  visibility per ALFRED vintage), NOT confirmed public availability;
  official replay is views.replay (confirmed-release selection).
- archive_history_rows(result) -> list[dict] keys EXACTLY:
  ["period","unit","selected_vintage","selected_value","status",
   "n_visible_at_cutoff","source","source_url"] (MISSING/_fmt_value/
  source_label/source_url conventions reused from assembly/overview).
- vintage_marks(observations) -> list[dict] per group, keys EXACTLY:
  ["country_iso3","indicator_id","unit","period","first_stored",
   "earliest_archive_visible","confirmed_first_release","n_vintages",
   "n_value_changes","n_same_value_transitions"] where first_stored =
  min vintage; earliest_archive_visible = min vintage (equal while the store
  holds the full chain - the fields stay DISTINCT by contract);
  confirmed_first_release = min release_time DATE among rows with
  release_time != retrieval_time (both parse as UTC; else None -> display
  "unavailable"); transitions between consecutive vintage-ordered points:
  value change (both non-None, exact Decimal(repr) comparison) ->
  n_value_changes; equal values -> n_same_value_transitions (a genuine zero
  revision, annotated separately); a None endpoint -> neither (missing is
  never zero).
- three_timepoints(observations, country_iso3, indicator_id, unit, period)
  -> ThreePointComparison frozen dataclass: period; before_cutoff: date|None
  (day BEFORE the first confirmed release; None when no confirmed release);
  first_release: date|None; first_value: float|None; first_vintage: str|None;
  revision_cutoff: date|None (first confirmed release AFTER the first whose
  value differs; else the latest confirmed release; None when <2 confirmed);
  revision_value: float|None; revision_vintage: str|None;
  delta: float|None (exact Decimal(repr(revision)) - Decimal(repr(first))
  via overview._diff; None when either missing); verified: bool (True iff
  both confirmed releases exist and delta is not None);
  rows: tuple[dict, ...] THREE display rows keys EXACTLY
  ["timepoint","cutoff","status","vintage","value","confirmed_release"]
  with timepoint in ("before_release","after_first_release","after_revision"),
  cutoff ISO date or "unavailable", status from the U10 replay verdict at
  that cutoff ("ok"/"after_cutoff"/"no_confirmed_release"/"empty"), value
  full precision or MISSING text, confirmed_release ISO date or "unavailable".
  Implementation: call views.replay.replay_at_cutoff on the group's rows at
  each cutoff (engine REUSED, never re-derived). No confirmed release ->
  verified=False and every row honestly unavailable (never fabricated).
- release_evidence_rows(observations) -> list[dict] per confirmed row, keys
  EXACTLY ["period","vintage","confirmed_release","value","precision"] with
  precision="date" (the storage convention), sorted (period, vintage).

### labels.py U14 APPEND (new constants; pinned U09/U10 strings UNTOUCHED)

ASCII " - " hyphens, same conventions. Pinned text (main wires these):
- ARCHIVE_VIEW_NOTE = "Archive view as of the cutoff: the latest STORED vintage visible at that date (ALFRED archive visibility). This is an archive view, not a claim of confirmed public availability - official replay above selects by confirmed public release."
- CONFIRMED_RELEASE_NOTE = "Confirmed releases for this selection come from the official FRED release calendar (release 53, Gross Domestic Product) mapped to ALFRED vintages: a vintage whose date is an official release date carries that publication DATE. Date precision only - the calendar publishes dates, not timestamps; stored at midnight UTC and replayed at UTC-day granularity. Vintages without an official release date stay archive-only."
- FIRST_RELEASE_MARKS_NOTE = "First stored, earliest archive-visible and confirmed first release are marked separately. First stored is the earliest vintage held in the database; earliest archive-visible is the earliest ALFRED vintage carrying the period; confirmed first release is the earliest official-calendar-mapped publication - never inferred from ingestion."
- SAME_VALUE_NOTE = "Same-value vintages are retained and annotated separately: a republication with an unchanged value is a genuine zero revision, not a missing revision."
- THREE_POINT_NOTE = "Three-point comparison: the day before the first confirmed release (nothing public yet), the first confirmed release, and the first later confirmed release with a different value. Deltas are exact; an unavailable point is named, never zero-filled."
- archive_history_caption(rows), vintage_marks_caption(rows),
  three_point_caption(comparison_rows) -> pure caption functions, counts
  derived from the rows passed in (mirror revision_history_caption style).

### A tests

test_u14_vintage_archive.py: archive boundary-day inclusivity; day-before-
revision selects the prior vintage; not_yet_visible before first vintage;
cutoff None -> latest stored; same-value transitions counted separately from
value changes; missing endpoints never zero; marks fields distinct;
confirmed_first_release None without confirmed rows; three_timepoints on a
fixture chain shaped like the REAL probed 2024Q1 chain (22768.866 @2024-04-25,
22749.846 @2024-05-30, 23082.119 @2025-12-23, 23115.975 @2026-11-25 - fixture
constants from public probe evidence, clearly labeled fixtures): before
2024-04-24 unavailable, first 22768.866, revision picks 2024-05-30 (first
DIFFERENT value) delta -19.02 exact; no-confirmed fixture -> verified False;
naive stamps read as UTC; empty input; determinism; source dicts never
mutated. test_u14_labels.py: constants non-empty/exact, captions pure.

### scripts/u14_acceptance.py (A writes; MAIN runs post-import)

Read-only against the RUNNING API (API_URL env, default http://127.0.0.1:8000):
fetch all vintages for gdp_real_level_usa/USA; assert >=2 genuinely different
real values for 2024-01-01; run replay at cutoffs 2024-04-24 / 2024-04-25 /
2026-11-24 / 2026-11-25 and archive_at_cutoff at the same dates; verify the
three-point comparison, marks, same-value annotations, no look-ahead (no
selected confirmed_release > cutoff), evidence_label=="real" on every row;
write evidence/U14/acceptance.json (sanitized public values only) + print
PASS/FAIL per check; exit 0 iff ALL pass. No DB writes, no key usage.

## Main integration (after A+B report)

catalog/indexing/naming + pinned-test updates (ops 111->112, indexing 6->7),
dashboard provenance wiring (marks table, conditional CONFIRMED_RELEASE_NOTE/
FIRST_RELEASE_MARKS_NOTE, archive view section with its own date_input +
ARCHIVE_VIEW_NOTE, three-point table + THREE_POINT_NOTE, SAME_VALUE_NOTE when
same-value transitions exist; release_evidence rows in a collapsed expander),
tests/test_u14_dashboard.py, full gates, snapshot -> dry-run -> import ->
idempotency re-run -> fingerprint re-verify -> isolated-copy rollback rehearsal
-> acceptance script -> browser smoke (16 existing sessions + U14 GDPC1
sessions desktop+mobile) -> docs/evidence -> commit "U14: Revision History and
Replay" -> push -> annotated tag macropulse/r20261215a/U14 -> remote verify ->
post-push receipt OUTSIDE the commit -> proceed to U15.