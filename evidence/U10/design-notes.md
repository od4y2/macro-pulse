# U10 — Historical Replay and Releases: design notes and gate log

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · starting HEAD
6154d1f417c65e11fa1b3a103554156bfe61f7ce (U09, accepted). Strategy: main + 2
subagents (B replay engine, A frontend views), genuine parallelism, pinned contract
(evidence/U10/contract.md). ONLY main performs Git operations.

## Gate 1 — prior state (2026-12-16)

- branch innovationlab-upgrade; HEAD == remote refs/heads/innovationlab-upgrade ==
  U09 peeled remote tag == 6154d1f417c65e11fa1b3a103554156bfe61f7ce. U09 ACCEPTED.
- Clean tree at start (only untracked evidence/U09/post-push-receipt.txt + evidence/U10/).
- Services: API :8000 /health 200 (data_mode database); Streamlit :8130 200.
- U10 the only active upgrade; U11/U12 NOT started. No deployment triggers.

## Gate 2 — read-first completed

State docs carried from U09 (TASKS/STATUS/SESSION_STATE/decisions/CoBuildLog); U10 prompt
(prompts/MacroPulse_Upgrade/U10_Historical_Replay_and_Releases.md); skills checkpoint/
data/interface/smoke (+statistics). Read api/schemas.py (ObservationOut, extra=forbid,
no release-calendar field), views/fetch.py (cache-key contract), views/overview.py
(headline view-model), views/client.py (full pagination), db/models.py
(ReleaseCalendarEntry.actual_release NULLABLE = the confirmed public release;
scheduled_release NOT NULL = a calendar expectation only), dashboard.py wiring
(Overview/Country/Provenance), views/revisions.py (U09 engine pattern), the U07/U09
AppTest harness. Data skill: keep observation/publication/ingestion/freshness dates
distinct; never imply a historical release from ingestion alone; never manufacture dates.

## REAL-DATA REALITY (independently verified — evidence/U10/real-release-coverage.txt)

Live-API full-pagination sweep + local docker DB cross-check (API 8126 == DB 8126 → same
local docker DB, Neon untouched): release_time == retrieval_time for ALL 8126 rows
(retrieval proxy); release_calendar 0 rows (0 actual_release, 0 scheduled_release);
all evidence "real"; 2 vintages, 0 multi-vintage groups. => NO confirmed public release
dates on real data → replay reports UNAVAILABLE history; Jan/Feb-10/Mar-15 logic pinned
on ISOLATED SYNTHETIC fixtures. Mirrors U06/U09 honest-unavailable.

## Design decisions (to carry into docs/decisions.md at acceptance)

1. U10 is a Provenance-tab EXTENSION ("Historical replay") consuming the SAME already-
   fetched all-vintage obs (vintage_mode="all") + an Overview "Latest releases" panel.
   NEW pure module views/replay.py; no change to pairing/regression/indexing/api/fetch/
   client. The confirmed-release signal is per-row → zero extra API requests; replay
   context carried by the vintage_mode="all" cache-key dimension; cutoff is a pure
   client-side filter (cache-neutral, proven by AppTest request-counter).
2. Confirmed public release = release_calendar.actual_release (authoritative, unpopulated;
   no API endpoint). Per-row operational signal under the pinned schema: release_time is a
   confirmed publication date ONLY when distinct from retrieval_time (release_time !=
   retrieval_time); equal → ingestion proxy → UNVERIFIABLE → excluded (data skill: never
   imply a release from ingestion alone). Conservative exclusion can never create
   look-ahead. scheduled_release never used (expectation, not confirmation).
3. Four distinct dates kept separate; selection by CONFIRMED PUBLIC RELEASE (never vintage/
   retrieval alone). Timezone UTC; cutoff a UTC DAY (inclusive); release available iff
   release.astimezone(UTC).date() <= cutoff. Latest confirmed <= cutoff selected;
   deterministic tiebreak vintage ASC then retrieval_time ASC. cutoff=None → latest mode.
4. Closed status vocabulary ok/no_confirmed_release/after_cutoff/empty; archive states
   available/incomplete/unavailable. Unverifiable rows excluded + reported; incomplete
   archives labeled. Replay context in tables, charts (reused frozen line_chart, cutoff in
   title), exports (replay_cutoff + replay_mode columns). Synthetic fixtures isolated
   (evidence_label="synthetic"); missing never filled; no causal claim; no source row
   overwritten. The replay chart REUSES line_chart — no new chart type, charts.py unchanged.

## Execution strategy — main + 2 (genuine parallelism, pinned contract)

- B "u10-replay": views/replay.py + tests/test_replay.py (pure engine, dataclasses, closed
  statuses, confirmed-release index, cutoff selection + look-ahead prevention, history/
  exclusions rows, CSV, latest-releases rows; synthetic hand pins).
- A "u10-replay-views": labels.py + summary.py appends + tests/test_replay_views.py
  (frontend exact-string pins, preamble-first, duck-typed result so A is independent of
  B's concurrent file; captions over dict rows).
- main: dashboard.py Provenance Historical-replay panel + Overview Latest-releases panel +
  cutoff control, tests/test_replay_lab.py, smoke_browser.js u10 session, integration
  gates, state docs, Git checkpoint.
- Non-overlapping ownership; shared interface pinned in evidence/U10/contract.md BEFORE
  dispatch. Main reviews BOTH full diffs before integration.

## Gate log

- Gate 1 (prior state + remote): PASS — HEAD==remote==U09 peeled tag 6154d1f.
- Gate 2 (state + prompt + skills read): PASS — standing directive U04.1->U12; U10 prompt
  + checkpoint/data/interface/smoke skills read; real release-metadata coverage verified.
- Gate 3 (contract pinned before parallel work): PASS — evidence/U10/contract.md.
- Gate 4 (baseline preserved): PASS — 1601 passed, 1 warning, 58.54s before edits
  (evidence/U10/pytest-baseline.txt, BASELINE_EXIT=0).
- Gate 5 (owned paths + B pure + main cross-check): PASS — B views/replay.py pure
  (no streamlit/plotly/numpy/scipy/pandas), 77 tests; main fresh-interpreter
  cross-check of EVERY acceptance pin TOTAL FAILS=0 (evidence/U10/synthetic-engine-pins.txt);
  A labels.py/summary.py appends (+154/0, +110/0) + 35 tests; frozen api/pairing/
  regression/indexing/charts/fetch/client all 0-diff.
- Gate 6 (focused new B+A): PASS — tests/test_replay.py + tests/test_replay_views.py
  = 112 passed.
- Gate 7 (existing focused regressions + wiring AppTest): PASS — main wired the
  Overview "Latest releases" panel + Provenance "Historical replay" panel (replay-mode
  radio key=replay-mode, cutoff date_input key=replay-cutoff, history/exclusions
  tables, replay chart REUSING frozen line_chart with cutoff in title, replay CSV
  export). NO st.caption(SUMMARY_PREAMBLE) added — count-of-4 invariant preserved
  (test_overview.py:869 ==4, :945 ==3; test_comparison_views.py:1310/1318 ==4).
  tests/test_replay_lab.py = 19 AppTest wiring tests (synthetic Jan/Feb-9/Feb-10/
  Mar-15/Apr-1 + look-ahead trap + proxy exclusion + real unavailable + cache
  neutrality + Overview latest-releases). test_overview + test_comparison_views =
  100 passed; test_revision_lab + test_revisions + test_revision_views = 116 passed.
- Gate 8 (full suite): PASS — 1732 passed, 1 warning, 79.93s (1601 baseline + 112
  B+A + 19 lab), FULL_EXIT=0 (evidence/U10/pytest-full.txt).
- Gate 9 (smoke module): PASS — python -m macropulse.smoke exit 0, data_mode database
  (evidence/U10/smoke-module.txt).
- Gate 10 (scoped ruff): PASS — ruff check --fix fixed 1 I001 import order in
  dashboard.py; re-check All checks passed (RUFF_EXIT=0); format --check 7 files
  already formatted (FORMAT_EXIT=0) (evidence/U10/ruff-and-0diff.txt).
- Gate 11 (S03 schemas 0-diff): PASS — git diff 6154d1f -- api/schemas.py = 0 lines.
- Gate 12 (api/ + frozen views 0-diff): PASS — api/, pairing.py, regression.py,
  indexing.py, charts.py, fetch.py, client.py all 0 diff lines vs U09 HEAD;
  labels.py/summary.py additions-only (154/0, 110/0).
- Gate 13 (secret scan): PASS — no connection strings/keys/passwords/private keys in
  owned paths or evidence/U10; .env.local git-ignored (git check-ignore confirms),
  never staged. U09 streamlit log restored to committed state (only a transient
  "Stopping..." line from the U10 restart was reverted; U10 logs to its own file).
- Gate 14 (browser smoke, briefing NEVER clicked): PASS on attempt 2 — exit 0,
  FOURTEEN sessions incl. NEW u10-replay 9 steps (u10ReplayFlow:true,
  briefingGenerationTriggered:false, 0 console/page errors, 0 failed requests;
  the asset-block session's console errors are the INTENTIONAL Plotly-bundle
  block, passed). Attempt 1 FAIL exit 1 preserved (browser-smoke-attempt1.log +
  *-attempt1.png captures): "replay chart title ... cutoff 2026-12-16 does not
  carry the cutoff 2026-03-15" — the cutoff date_input fill+Enter did NOT commit.
  DIAGNOSIS (probes preserved in evidence/U10/probes/): the native input[type=date]
  is VISUALLY HIDDEN (bbox x=-1,y=-1); fill() focuses it programmatically and sets
  the value, but Streamlit commits ONLY on a GENUINE user-activation blur (a real
  mouse click). Enter / Tab / programmatic el.blur() / dispatched input+change
  events all FAIL to fire the trusted native change event (probe1 A/E, probe2 F/G,
  probe4 E/J all left the title at the default; probe1 B + probe5 K — fill then a
  REAL click on the neutral "Historical replay" heading — COMMITTED). FIX
  (setReplayCutoff): fill, then real-click the "Historical replay" heading (main
  area x=356, right of the 281px sidebar; direct input.click() is sidebar-
  intercepted), then waitForFunction the chart title carries the cutoff (the
  commit landed). NO assertion weakened — the step-3 title assertion is unchanged;
  the helper now waits for the commit it previously assumed. The product logic was
  already correct (AppTest set_value(date(...)) pins Feb9/Feb10/Mar15/Apr1).
- Gate 15 (capture review): PASS — step1 latest-mode honest EMPTY replay chart
  ("cutoff latest", no fabricated series, no title collision) + exclusions 66
  no_confirmed_release + CSV button; step3 historical cutoff 2026-03-15 COMMITTED
  in the date input + summary-first ("mode historical cutoff 2026-03-15", Replayed
  0 / Excluded 66 / Archive unavailable / History is UNAVAILABLE alert / verbatim
  notes), coexisting cleanly with the U09 revision panel; Overview "Latest
  releases" (supplementary scrolled capture) summary-first stored-vintage DISTINCT
  from public availability, all 4 headline series "public availability unavailable
  (no confirmed release date)" + "Unavailable series" named + source links (grid
  header truncation is the known glide-data-grid horizontal virtualization, full
  headers asserted by readGridByHeaders); mobile 390x844 no overflow. Supplementary
  scrolled captures added (the U08 internal-scroll lesson): overview-latest-
  releases-scrolled.png + mobile-replay-panel.png. No cosmetic defect found.
- Gate 16 (in-browser API identity / cache neutrality): PASS — u10 session
  u10CutoffCacheNeutrality extraApiRequests=0 (cutoffs 2026-02-10 + 2026-03-15),
  u10TotalApiRequests=0 (the dashboard fetches SERVER-SIDE so the browser
  /observations counter is 0 — documented honestly; the authoritative proof is the
  AppTest request-counter test). cpi USA groups=66 / confirmedCount=0 /
  archiveState=unavailable / history+exclusions ariaRowCount=67 / chartTraces=0;
  latest-releases rows=4 all unavailable ariaRowCount=5; replay CSV 66 rows / 66
  distinct periods / exact 19-col header / replay_mode=historical /
  replay_cutoff=2026-03-15 / evidence_label=real (real data exports verbatim).
- Gate 17 (acceptance real + synthetic): PASS — SYNTHETIC (isolated,
  evidence_label="synthetic", hand-derived pins confirmed offline TOTAL FAILS=0):
  January published Feb 10 (2.1) revised Mar 15 (2.4), trap vintage 2026-02-01
  release 2026-04-01 (2.9); Feb 9 shows NOTHING (after_cutoff, selected None),
  Feb 10 the initial 2.1 (trap NOT selected — look-ahead prevented), Mar 15 the
  revision 2.4 (trap STILL excluded), Apr 1 the trap 2.9, toggle back to latest
  2.9; proxy period (release==retrieval) excluded + reported; incomplete archive
  labeled; 23:59Z cutoff-day release available; equal-instant different-offset is
  a proxy; source rows not mutated. REAL: honest UNAVAILABLE history in BOTH modes
  (release_time==retrieval_time for all 8126 rows, release_calendar unpopulated),
  every period unverifiable + excluded + reported, nothing fabricated. Pinned in
  tests/test_replay.py (77) + test_replay_views.py (35) + test_replay_lab.py (19).
- Gate 18 (evidence complete): PASS — evidence/U10/ contract.md, design-notes.md
  (gate log 1-18 + browser diagnosis), test-results.md (23-gate receipt),
  pytest-baseline.txt (1601), pytest-full.txt (1732 FULL_EXIT=0), smoke-module.txt
  (ok/database SMOKE_EXIT=0), ruff-and-0diff.txt (gates 10/11/12), synthetic-
  engine-pins.txt (TOTAL FAILS=0), real-release-coverage.txt, previous-good-sha.txt
  (U09 6154d1f), streamlit-8130.log, browser-smoke.log (PASS exit 0) +
  browser-smoke-attempt1.log (FAIL preserved), probes/ (5 date probes +
  supplementary captures), browser/ (captures + smoke-report.json passed:true).
