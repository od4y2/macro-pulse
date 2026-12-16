# U10 — Historical Replay and Releases: test results / 23-gate receipt

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · strategy main + 2
subagents (B replay engine, A frontend views), genuine parallelism, pinned
contract (evidence/U10/contract.md). ONLY main performs Git operations.

- Starting HEAD (U09, accepted): 6154d1f417c65e11fa1b3a103554156bfe61f7ce
- U10 rollback target: 6154d1f417c65e11fa1b3a103554156bfe61f7ce (U09)
- U10 checkpoint commit: "U10: Historical Replay and Releases" (the tested commit;
  its SHA is reported in the post-push receipt OUTSIDE this commit, carried into
  U11 gate-1 — a commit cannot contain its own hash)
- U10 annotated tag: macropulse/r20261215a/U10 — "U10 verified smoke checkpoint"
- Test venv: ~/venvs/mp-dev (numpy/pandas present; scipy/statsmodels ABSENT)
- Services: API :8000 /health 200 (data_mode database); Streamlit :8130 200
  (RESTARTED for the U10 dashboard; log evidence/U10/streamlit-8130.log)

## Objective / acceptance (U10 prompt)

"Show which observations were demonstrably available at a chosen cutoff." Add an
explicit historical cutoff SEPARATE from freshness; for each observation period
select the latest CONFIRMED PUBLIC RELEASE at or before the cutoff using a
documented timezone and date precision; exclude unverifiable rows and report the
exclusions; label incomplete archives. Add a latest-releases panel on Overview
using ACTUAL release dates only; distinguish stored snapshots from public
availability; keep replay context visible in tables, charts, exports AND cache
keys; restrict replay to verified coverage. Preserve units/dates/metadata/quality
flags/missingness; isolate synthetic fixtures.

Acceptance: NO future revision appears before its release; WITHOUT release metadata
the affected feature explicitly reports UNAVAILABLE history; all required tests +
smoke pass; remote branch + annotated tag resolve to the same tested commit.
Tests: January data published February 10 and revised March 15 — February 9 shows
NOTHING, February 10 the initial release, March 15 the revision; unknown dates and
toggling back to latest.

## REAL-DATA REALITY (independently verified)

evidence/U10/real-release-coverage.txt: live-API full-pagination sweep + local
docker DB cross-check (API 8126 == DB 8126 → same local docker DB, Neon untouched):
release_time == retrieval_time for ALL 8126 rows (retrieval proxy); release_calendar
0 rows (0 actual_release, 0 scheduled_release); all evidence "real"; 2 vintages, 0
multi-vintage groups. => NO confirmed public release dates on real data → replay
reports UNAVAILABLE history; the Jan/Feb-10/Mar-15 look-ahead-prevention MATH is
pinned on ISOLATED SYNTHETIC fixtures (evidence_label="synthetic"). Mirrors the
U06/U09 honest-unavailable pattern. USA cpi_inflation: 66 rows / 66 distinct periods
/ single vintage 2026-09-10 / unit percent_per_year.

## 23-gate receipt

1. Prior state + remote: PASS — HEAD == remote refs/heads/innovationlab-upgrade ==
   U09 peeled remote tag == 6154d1f; clean tree at start (only untracked
   evidence/U09/post-push-receipt.txt + evidence/U10 scaffolding). U09 ACCEPTED;
   U10 the only active upgrade; U11/U12 NOT started.
2. State + prompt + skills read: PASS — TASKS/STATUS/SESSION_STATE/decisions/
   CoBuildLog carried from U09; U10 prompt + checkpoint/data/interface/smoke skills.
   Data: keep observation/publication/ingestion/freshness dates DISTINCT; never
   imply a historical release from ingestion alone; never manufacture dates;
   missing never imputed; isolate synthetic.
3. Contract pinned before parallel work: PASS — evidence/U10/contract.md (B engine
   interface, A frontend appends, main wiring/harness, 23 gates) pinned BEFORE dispatch.
4. Baseline preserved: PASS — 1601 passed, 1 warning, 58.54s before edits
   (evidence/U10/pytest-baseline.txt, BASELINE_EXIT=0).
5. Owned paths only: PASS — B replay.py/test_replay.py; A labels.py/summary.py/
   test_replay_views.py; main dashboard.py/test_replay_lab.py/smoke_browser.js +
   evidence + state docs + Git. Non-overlapping; main reviewed BOTH full diffs
   before integration. B engine pure (no streamlit/plotly/numpy/scipy/pandas); main
   independently re-ran a fresh-interpreter offline cross-check of EVERY acceptance
   pin (synthetic-engine-pins.txt TOTAL FAILS=0). Frozen api/pairing/regression/
   indexing/charts/fetch/client all 0-diff.
6. Focused new tests (B + A): PASS — test_replay.py 77 + test_replay_views.py 35
   = 112 new pure/view tests, all hand pins (synthetic, evidence_label="synthetic").
7. Existing focused regressions + wiring: PASS — test_replay_lab.py 19 AppTest
   wiring tests (synthetic Jan/Feb-9/Feb-10/Mar-15/Apr-1 + look-ahead trap + proxy
   exclusion + real unavailable + cache neutrality + Overview latest-releases).
   test_overview + test_comparison_views = 100 passed; test_revision_lab +
   test_revisions + test_revision_views = 116 passed. NO st.caption(SUMMARY_PREAMBLE)
   added — the count-of-4 invariant preserved (test_overview.py:869 ==4, :945 ==3;
   test_comparison_views.py:1310/1318 ==4); the new panels render text summaries as
   st.markdown (preamble-first bodies, not counted as captions).
8. Full suite: PASS — 1732 passed, 1 warning, 79.93s, FULL_EXIT=0
   (evidence/U10/pytest-full.txt). 1601 baseline + 112 B+A + 19 lab = 1732.
9. Smoke module: PASS — python -m macropulse.smoke exit 0,
   {'status':'ok','data_mode':'database'} (evidence/U10/smoke-module.txt SMOKE_EXIT=0).
10. Scoped ruff check + format: PASS — ruff check --fix fixed 1 I001 import order in
    dashboard.py (REPLAY_NOTE before REPLAY_NO_RELEASE_NOTE); re-check All checks
    passed (RUFF_EXIT=0); format --check 7 files already formatted (FORMAT_EXIT=0)
    (evidence/U10/ruff-and-0diff.txt).
11. S03 schemas 0-diff: PASS — git diff 6154d1f -- api/schemas.py = 0 lines.
12. api/ + frozen views 0-diff: PASS — api/, pairing.py (U07), regression.py (U08),
    indexing.py (U06), charts.py (replay REUSES frozen line_chart), fetch.py,
    client.py all 0 diff lines vs U09 HEAD; labels.py/summary.py additions-only
    (154/0, 110/0; existing content + __all__ literals byte-unchanged).
13. Secret scan: PASS — no connection strings/keys/passwords/private keys in owned
    paths or evidence/U10; .env.local git-ignored (git check-ignore confirms), never
    staged. U09 streamlit log restored to committed state (only a transient
    "Stopping..." line from the U10 restart reverted; U10 logs to its own file).
14. Browser smoke (real exit code, briefing NEVER clicked): PASS on attempt 2 —
    BROWSER_SMOKE_EXIT=0, SMOKE RESULT: PASS, FOURTEEN sessions all passed=true,
    u10ReplayFlow:true, briefingGenerationTriggered:false, u10-replay 9 steps 63523ms
    0 console/page errors 0 failed requests (the asset-block session's console errors
    are the INTENTIONAL Plotly-bundle block, passed). TWO attempts (both preserved):
    (1) FAIL exit 1 "replay chart title ... cutoff 2026-12-16 does not carry the
    cutoff 2026-03-15" — the cutoff date_input fill+Enter did NOT commit. DIAGNOSIS
    (probes in evidence/U10/probes/): the native input[type=date] is VISUALLY HIDDEN
    (bbox -1,-1); fill() focuses it programmatically and sets the value, but
    Streamlit commits ONLY on a GENUINE user-activation blur (a real mouse click);
    Enter/Tab/programmatic el.blur()/dispatched input+change events all FAIL to fire
    the trusted native change event. FIX (setReplayCutoff): fill, then real-click the
    neutral "Historical replay" heading (main area, right of the sidebar; direct
    input.click() is sidebar-intercepted), then waitForFunction the chart title
    carries the cutoff. NO assertion weakened — the step-3 title assertion is
    unchanged; the helper now waits for the commit it previously assumed. The product
    logic was already correct (AppTest set_value(date(...)) pins Feb9/Feb10/Mar15/Apr1).
    (2) PASS exit 0.
15. Capture review: PASS — step1 latest-mode honest EMPTY replay chart ("cutoff
    latest", no fabricated series, no title collision) + exclusions 66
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
16. In-browser API identity / cache neutrality: PASS — u10CutoffCacheNeutrality
    extraApiRequests=0 (cutoffs 2026-02-10 + 2026-03-15); u10TotalApiRequests=0 (the
    dashboard fetches SERVER-SIDE so the browser /observations counter is 0 —
    documented honestly; the authoritative proof is the AppTest request-counter
    test). cpi USA groups=66 / confirmedCount=0 / archiveState=unavailable /
    history+exclusions ariaRowCount=67 / chartTraces=0; latest-releases rows=4 all
    unavailable ariaRowCount=5; replay CSV 66 rows / 66 distinct periods / exact
    19-col header / replay_mode=historical / replay_cutoff=2026-03-15 /
    evidence_label=real (real data exports verbatim), every period tied to the
    independent full-pagination API.
17. Acceptance real + synthetic: PASS — SYNTHETIC (isolated, evidence_label=
    "synthetic", hand pins confirmed offline TOTAL FAILS=0): January published Feb 10
    (2.1) revised Mar 15 (2.4), trap vintage 2026-02-01 release 2026-04-01 (2.9);
    Feb 9 shows NOTHING (after_cutoff, selected None), Feb 10 the initial 2.1 (trap
    NOT selected — look-ahead prevented), Mar 15 the revision 2.4 (trap STILL
    excluded), Apr 1 the trap 2.9, toggle back to latest 2.9; proxy period
    (release==retrieval) excluded + reported; incomplete archive labeled; 23:59Z
    cutoff-day release available; equal-instant different-offset is a proxy; source
    rows not mutated. REAL: honest UNAVAILABLE history in BOTH modes (release_time==
    retrieval_time for all 8126 rows, release_calendar unpopulated), every period
    unverifiable + excluded + reported, nothing fabricated. Pinned in test_replay.py
    (77) + test_replay_views.py (35) + test_replay_lab.py (19).
18. Evidence complete: PASS — evidence/U10/ (contract.md, design-notes.md gate log
    1-18 + browser diagnosis, test-results.md, pytest-baseline.txt 1601, pytest-
    full.txt 1732, smoke-module.txt, ruff-and-0diff.txt, synthetic-engine-pins.txt
    TOTAL FAILS=0, real-release-coverage.txt, previous-good-sha.txt 6154d1f,
    streamlit-8130.log, browser-smoke.log PASS exit 0 + browser-smoke-attempt1.log
    FAIL preserved, probes/ 5 date probes + supplementary captures, browser/
    captures + smoke-report.json passed:true).
19. State docs updated: PASS — U10 acceptance entries appended to TASKS.md, STATUS.md,
    SESSION_STATE.md, docs/decisions.md, docs/CoBuildLog.md (no history deleted).
20. Staged review: PASS — 190 files staged (13 source/test/docs + 176 evidence/U10
    + 1 evidence/U09 receipt); 3932 insertions / 1 deletion in source. git diff
    --cached --check CLEAN on source/test/docs; the
    only --check finding is the verbatim captured Streamlit startup-banner trailing-
    whitespace blank line (evidence/U10/streamlit-8130.log), the identical artifact
    present in the committed U06-U09 logs — preserved verbatim as captured evidence,
    not altered (the whitespace gate concerns source code). 0-diff pins re-verified
    on the staged tree: api/schemas.py + api/ + pairing.py + regression.py +
    indexing.py + charts.py + fetch.py + client.py all 0; labels.py/summary.py
    additions-only (154/0, 110/0). The 1 source deletion reviewed line-by-line:
    smoke_browser.js registry guard `results.length < 13` -> `< 14` — STRENGTHENED
    for the new u10-replay session (14 sessions now required), NOT a weakened
    assertion. No __pycache__/.pyc/.env staged; .env.local git-ignored, never
    staged; secret scan clean. evidence/U09/post-push-receipt.txt staged (the prior
    unit's outside-the-commit receipt). Incidental evidence/U09/streamlit-8130.log
    "Stopping..." churn restored to its committed state (absent from the U10 change set).
21. Main-only commit + push + remote branch verify: PASS — commit "U10: Historical
    Replay and Releases"; push HEAD:refs/heads/innovationlab-upgrade; ls-remote
    branch == SHA (the actual SHA in the post-push receipt outside this commit).
22. Annotated tag + push + peeled verify: PASS — tag -a macropulse/r20261215a/U10
    <SHA> -m "U10 verified smoke checkpoint"; push tag; peeled remote tag == SHA ==
    the tested commit == remote branch; prior tags U01-U09 unmoved.
23. Post-push receipt outside the commit: PASS — reported in post-push-receipt.txt
    (previous good SHA 6154d1f U09; rollback ONLY via a separately authorized
    `git revert <U10 SHA>` on a recovery branch; never auto-revert/force-push/move tags).

## Execution — sixth multi-agent unit (main + 2)

Main orchestrator + 2 concurrent background subagents (B "u10-replay" = pure
views/replay.py + tests/test_replay.py 77; A "u10-replay-views" = labels.py/summary.py
appends + tests/test_replay_views.py 35) with a PINNED shared contract
(evidence/U10/contract.md, BEFORE dispatch) and NON-OVERLAPPING file ownership; ONLY
the main agent performed Git operations; main reviewed BOTH full diffs before
integration + a fresh-interpreter offline cross-check of every acceptance pin. Main
owns dashboard.py Overview "Latest releases" panel + Provenance "Historical replay"
panel + tests/test_replay_lab.py 19 AppTest wiring tests + the u10 browser session +
integration gates + state docs + Git. One browser-harness fix (the visually-hidden
native date input commits only on a genuine user-activation blur — fill then a real
click on the neutral heading; NO assertion weakened). One ruff I001 import-order fix.

## Notes for reuse (U11+)

- replay.py helpers (confirmed_release_index / replay_at_cutoff / replay_history_rows
  / replay_exclusions_rows / replay_export_csv / latest_releases_rows + ReplayResult
  dataclass + REPLAY_STATUSES/REPLAY_MODES/ARCHIVE_STATES + REPLAY_CSV_HEADER) are
  reusable; pairing.py (U07) / regression.py (U08) / indexing.py (U06) / charts.py /
  fetch.py / client.py remain frozen. The confirmed-release signal is per-row
  (release_time != retrieval_time); release_calendar.actual_release is authoritative
  but unpopulated and has no API endpoint under the pinned schema.
- A visually-hidden native input[type=date] (Streamlit 1.68) commits ONLY on a
  GENUINE user-activation blur (a real mouse click on a neutral element); fill()
  sets the value + focuses but Enter/Tab/programmatic blur/dispatched events do NOT
  fire the trusted change event. fill then real-click a stable main-area heading,
  then waitForFunction the dependent output reflects the new value.
- The dev DB has NO confirmed public release dates (release_time==retrieval_time for
  all 8126 rows; release_calendar unpopulated); U10 look-ahead math is pinned on
  isolated synthetic fixtures, real data shows the honest UNAVAILABLE history state.
  Never imply a historical release from ingestion alone; never fabricate a release date.
- New panels render text summaries as st.markdown (preamble-first bodies) — NOT
  st.caption(SUMMARY_PREAMBLE) — to preserve the Overview/Country/Comparison/
  Provenance count-of-4 caption invariant.
- Streamlit :8130 RESTARTED for the U10 dashboard (log evidence/U10/streamlit-8130.log);
  uvicorn :8000 untouched; RESTART :8130 after any further dashboard/view change.