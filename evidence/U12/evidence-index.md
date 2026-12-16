# U12 — Evidence Index (read-only reconciliation audit)

RUN r20261215a · branch `innovationlab-upgrade` · remote `origin` · compiled 2026-12-16
Author: subagent C (`u12-evidence-audit`). Sole owned file: this index.

**Method / constraints honored:** LOCAL files only, via Read/Grep/ls (no Git operations of any
kind — not even read-only ls-remote/log/show; all Git is MAIN's). Remote tag data taken ONLY
from MAIN's already-measured `evidence/U12/remote-tags.txt` (measured 2026-12-16T02:49:19Z).
No paid AI requests; "Generate briefing" never clicked. No secrets printed (env-var names only).
Every number below is transcribed from the recorded evidence; absent files/numbers are marked
"not recorded" / "absent" — nothing invented, no acceptance criterion weakened or reinterpreted.

Sources: `evidence/U01..U11/test-results.md`, `previous-good-sha.txt` (where present),
`post-push-receipt.txt` (U09/U10/U11), `limitations.md` (U02/U03/U04/U04.1/U05),
`evidence/U01/data-map.md`, `TASKS.md`, `STATUS.md`, `docs/decisions.md`,
`evidence/U12/{contract.md, remote-tags.txt, pytest-baseline.txt, rollback-rehearsal.txt}`.

---

## 1. Per-unit evidence table (U01–U11, incl. U04.1)

Accepted SHAs cross-checked against the contract list, next-unit `previous-good-sha.txt`
files / gate-1 records, post-push receipts, and `remote-tags.txt` — all agree (see §3, §5).

| Unit | Accepted commit SHA | Rollback target / previous-good | Focused tests (measured) | Full suite (measured) | Smoke module | Browser smoke |
|------|--------------------|----------------------------------|--------------------------|------------------------|--------------|----------------|
| U01 Baseline and Recovery | `b344c79d121bd0d654419a63f55a27b36ad8486f` | pre-upgrade base `c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b` (TASKS.md U01; test-results header). `previous-good-sha.txt` absent | 77 passed (0.19s) | 774 passed, 1 warning (451.55s) | ok/database, exit 0 | PASS exit 0 · 2 sessions (fresh 8 steps 23.3s; warm 9 steps 23.6s; 2 external ERR_ABORTED failed requests = transient network, documented) |
| U02 Chart and Table Reliability | `7448445d6b319e2a3a12424e5e8232b6d7b49f13` | `b344c79d121bd0d654419a63f55a27b36ad8486f` (U01) — recorded in test-results header; `previous-good-sha.txt` absent | 80 (32 new reliability + 48 views) | 806 passed, 1 warning (164.57s) | ok/database (pass message recorded; exit code not recorded) | PASS exit 0 · 5 sessions (cold-1/2/3, warm-switch, asset-block) |
| U03 Coverage and Date Defaults | `2a9face89eddf22b8966df65c8b56d53013ba4e5` | `7448445d6b319e2a3a12424e5e8232b6d7b49f13` (U02) — previous-good-sha.txt | 40 | 846 passed (clone rerun 22.85s) | ok/database, exit 0 | PASS exit 0 · 6 sessions |
| U04 Overview and Navigation | `3f6631d8ac18eea5024114e8b6963a0a3fcf0872` | `2a9face89eddf22b8966df65c8b56d53013ba4e5` (U03) — previous-good-sha.txt | 118 (46 new) | 892 passed (29.61s) | ok/database, exit 0 | PASS exit 0 · 7 sessions (u04-overview 12 steps 33882ms); attempt 1 FAIL + attempt 2 PASS-with-ellipsis-defect logs preserved |
| U04.1 Restore display modes + connectors | `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2` | `3f6631d8ac18eea5024114e8b6963a0a3fcf0872` (U04) — previous-good-sha.txt | 52 (4.68s) | 944 passed (22.95s) | ok/database, exit 0 | PASS ec=0 · 8 sessions (u041-display-modes 17 steps 57483ms); 3 failed attempts' raw logs OVERWRITTEN (diagnoses preserved in design-notes/probes — recorded limitation) |
| U05 Comparison | `03fc920d40b8c4d39256c2b284988183c15b4bac` | `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2` (U04.1; tag object `4b9ead61…`) — previous-good-sha.txt | 350 (133 new: 79 B + 54 A) | 1077 passed (30.27s final) | ok/database (pass message recorded in smoke.txt; exit code not recorded) | PASS exit 0 · 9 sessions; 5 harness attempts preserved; pluralization fix "All 1 covered economy: USA" |
| U06 Research Lab (pairing) | `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` | `03fc920d40b8c4d39256c2b284988183c15b4bac` (U05) — previous-good-sha.txt | 142 NEW (121 B + 21 main); 380 regressions | 1219 passed (35.23s) | ok/database, exit 0 | PASS BROWSER_SMOKE_EXIT=0 · 10 sessions |
| U07 Research Lab (regression/indexing) | `fc751504f103faa9650eaf21abd3d822b2d60c75` | `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` (U06) — previous-good-sha.txt | 162 NEW (119+29+14); 503 regressions | 1381 passed (47.97s) | ok/database, exit 0 | PASS exit 0 · 11 sessions (u07ResearchLabFlow); real pins 34/33/34/65/10 pairs |
| U08 Charts/fetch/client | `f3ba79c112633eee1d115b3a73cd560494da18e4` | `fc751504f103faa9650eaf21abd3d822b2d60c75` (U07) — previous-good-sha.txt | 266 (64 B + 31 A + 9 main + 162 U07) | 1485 passed (49.80s) | ok/database, exit 0 | PASS exit 0 · 12/12 sessions |
| U09 Revisions | `6154d1f417c65e11fa1b3a103554156bfe61f7ce` | `f3ba79c112633eee1d115b3a73cd560494da18e4` (U08) — previous-good-sha.txt | 116 NEW (70+35+11) | 1601 passed (59.10s) | ok/database, exit 0 | PASS SMOKE_EXIT=0 (attempt 3) · 13 sessions (u09RevisionFlow) |
| U10 Replay | `39ae4a3c49c8e4c13a84c51af17f345f7b0e3add` | `6154d1f417c65e11fa1b3a103554156bfe61f7ce` (U09) — previous-good-sha.txt (SHA correct; revert-command text error, see §5.1) | 131 NEW (77+35+19) | 1732 passed (79.93s) | ok/database, SMOKE_EXIT=0 | PASS BROWSER_SMOKE_EXIT=0 (attempt 2) · 14 sessions (u10-replay) |
| U11 Briefing | `c2fb62844b48c121e81870e9a6b7ffe837b5b787` | `39ae4a3c49c8e4c13a84c51af17f345f7b0e3add` (U10) — previous-good-sha.txt | 247 (89 B+A + 18 lab + 140 engine byte-unchanged; 17.61s per STATUS.md); broader regression 218 | 1839 passed (89.51s) | ok/database, SMOKE_MODULE_EXIT=0 | PASS BROWSER_SMOKE_EXIT=0 · 15 sessions (u11-briefing 9 steps 34439ms, 0 console/0 failed/0 paid; u10-replay 3 console/2 failed = EXTERNAL transient-network artifacts; asset-block 27/1 intentional) |

**Arithmetic cross-check (all consistent):** full-suite chain
774 → 806 (+32) → 846 (+40) → 892 (+46) → 944 (+52) → 1077 (+133) → 1219 (+142) →
1381 (+162) → 1485 (+104) → 1601 (+116) → 1732 (+131) → 1839 (+107); each delta equals the
unit's recorded NEW-test count. Browser-session chain 2 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12 →
13 → 14 → 15 (one new session per unit from U03 on; U02 added 3). Every unit's smoke module
returned `{'status':'ok','data_mode':'database'}`; every browser smoke PASS with real exit 0.

**Provenance / presence notes (honest gaps, not inconsistencies):**
- U01's own accepted SHA is not recorded inside `evidence/U01/` (a commit cannot contain its
  own hash); it first appears in U02's test-results header (peeled `macropulse/r20261215a/U01`),
  U03's `previous-good-sha.txt`, and `remote-tags.txt`.
- `previous-good-sha.txt` ABSENT for U01 and U02 (targets recorded in test-results headers /
  TASKS.md / STATUS.md instead). Present for U03, U04, U04.1, U05, U06, U07, U08, U09, U10, U11.
- `post-push-receipt.txt` present for U09 (`6154d1f…`, tag object `3ba04ecf…`), U10
  (`39ae4a3…`, tag object `a257c5f7…`), U11 (`c2fb628…`, tag object `06a27ba2…`); parents chain
  correctly and prior-tags-unmoved lists match the canonical SHAs. U08 has NO receipt file in
  its dir — its post-push receipt lives OUTSIDE the tested commit and was carried into U09's
  gate-1 (recorded in U08/U09 test-results). Earlier units' receipts likewise carried forward.
- `limitations.md` present only for U02, U03, U04, U04.1, U05. U01 limits live in
  baseline-inventory/data-map/decisions; U06–U11 limits live in test-results limitations /
  REAL-DATA REALITY sections + `docs/decisions.md` (rolled up in §4).
- U02/U05 smoke exit codes: pass message + ok/database recorded, numeric exit not recorded.

---

## 2. Rollback-chain consistency check

Rule: unit N's recorded previous-good == unit N−1's accepted commit. U01 is the special first
link (pre-upgrade base lock). U12 base must == U11 `c2fb62844b48c121e81870e9a6b7ffe837b5b787`.

| Link | Expected (prior accepted) | Recorded previous-good | Source of record | Verdict |
|------|---------------------------|------------------------|------------------|---------|
| U01 base lock | pre-upgrade base `c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b` | `c463e4d2…` | TASKS.md U01 entry; U01/U02 test-results headers | **PASS** |
| U02 → U01 | `b344c79d121bd0d654419a63f55a27b36ad8486f` | `b344c79d…` | U02 test-results header (file absent) | **PASS** |
| U03 → U02 | `7448445d6b319e2a3a12424e5e8232b6d7b49f13` | `7448445d…` | U03 previous-good-sha.txt | **PASS** |
| U04 → U03 | `2a9face89eddf22b8966df65c8b56d53013ba4e5` | `2a9face8…` | U04 previous-good-sha.txt | **PASS** |
| U04.1 → U04 | `3f6631d8ac18eea5024114e8b6963a0a3fcf0872` | `3f6631d8…` | U04.1 previous-good-sha.txt | **PASS** |
| U05 → U04.1 | `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2` | `809ae92e…` | U05 previous-good-sha.txt | **PASS** |
| U06 → U05 | `03fc920d40b8c4d39256c2b284988183c15b4bac` | `03fc920d…` | U06 previous-good-sha.txt | **PASS** |
| U07 → U06 | `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` | `2a62f5c5…` | U07 previous-good-sha.txt | **PASS** |
| U08 → U07 | `fc751504f103faa9650eaf21abd3d822b2d60c75` | `fc751504…` | U08 previous-good-sha.txt | **PASS** |
| U09 → U08 | `f3ba79c112633eee1d115b3a73cd560494da18e4` | `f3ba79c1…` | U09 previous-good-sha.txt | **PASS** |
| U10 → U09 | `6154d1f417c65e11fa1b3a103554156bfe61f7ce` | `6154d1f4…` | U10 previous-good-sha.txt line 1 | **PASS** (revert-command text on line 2 names the wrong SHA — §5.1; the rollback-target SHA itself is correct) |
| U11 → U10 | `39ae4a3c49c8e4c13a84c51af17f345f7b0e3add` | `39ae4a3c…` | U11 previous-good-sha.txt | **PASS** |
| U12 base → U11 | `c2fb62844b48c121e81870e9a6b7ffe837b5b787` | `c2fb6284…` | contract.md line 4; remote-tags.txt line 3; rollback-rehearsal.txt line 3 | **PASS** |

**Chain verdict: ALL 12 LINKS PASS + U01 BASE LOCK PASS. No broken link, no mismatched SHA.**
Post-push receipts (U09/U10/U11) independently confirm the parent chain and prior-tag lists.

---

## 3. Remote-tag cross-check (vs MAIN-measured `evidence/U12/remote-tags.txt` ONLY)

Measured by MAIN 2026-12-16T02:49:19Z (read-only ls-remote). Remote branch
`refs/heads/innovationlab-upgrade` = `c2fb62844b48c121e81870e9a6b7ffe837b5b787` (== U11 == U12 base).
C did NOT re-measure; table transcribes the measured peeled values against the recorded
accepted SHAs (§1) and the contract's canonical list.

| Tag (`macropulse/r20261215a/…`) | Recorded accepted SHA | Measured peeled SHA | Verdict |
|--------------------------------|-----------------------|---------------------|---------|
| U01 | `b344c79d121bd0d654419a63f55a27b36ad8486f` | `b344c79d121bd0d654419a63f55a27b36ad8486f` | **UNMOVED (PASS)** |
| U02 | `7448445d6b319e2a3a12424e5e8232b6d7b49f13` | `7448445d6b319e2a3a12424e5e8232b6d7b49f13` | **UNMOVED (PASS)** |
| U03 | `2a9face89eddf22b8966df65c8b56d53013ba4e5` | `2a9face89eddf22b8966df65c8b56d53013ba4e5` | **UNMOVED (PASS)** |
| U04 | `3f6631d8ac18eea5024114e8b6963a0a3fcf0872` | `3f6631d8ac18eea5024114e8b6963a0a3fcf0872` | **UNMOVED (PASS)** |
| U04.1 | `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2` | `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2` | **UNMOVED (PASS)** |
| U05 | `03fc920d40b8c4d39256c2b284988183c15b4bac` | `03fc920d40b8c4d39256c2b284988183c15b4bac` | **UNMOVED (PASS)** |
| U06 | `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` | `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` | **UNMOVED (PASS)** |
| U07 | `fc751504f103faa9650eaf21abd3d822b2d60c75` | `fc751504f103faa9650eaf21abd3d822b2d60c75` | **UNMOVED (PASS)** |
| U08 | `f3ba79c112633eee1d115b3a73cd560494da18e4` | `f3ba79c112633eee1d115b3a73cd560494da18e4` | **UNMOVED (PASS)** |
| U09 | `6154d1f417c65e11fa1b3a103554156bfe61f7ce` | `6154d1f417c65e11fa1b3a103554156bfe61f7ce` | **UNMOVED (PASS)** |
| U10 | `39ae4a3c49c8e4c13a84c51af17f345f7b0e3add` | `39ae4a3c49c8e4c13a84c51af17f345f7b0e3add` | **UNMOVED (PASS)** |
| U11 | `c2fb62844b48c121e81870e9a6b7ffe837b5b787` | `c2fb62844b48c121e81870e9a6b7ffe837b5b787` | **UNMOVED (PASS)** |
| U12 | — | NOT YET CREATED | **PENDING** (correct — U12 checkpoint not yet committed/tagged) |

**Remote-tag verdict: ALL 12 PRIOR TAGS UNMOVED (PASS); recorded == measured == canonical list
for every unit; remote branch == U11. "ALL PRIOR TAGS UNMOVED: YES" per remote-tags.txt.**

---

## 4. Consolidated limitations + outstanding live checks

Grounded in per-unit test-results limitations / REAL-DATA REALITY sections, the five
limitations.md files, U01 data-map.md, and docs/decisions.md. Nothing here is a hidden defect:
each item was explicitly recorded at its unit. "Live check outstanding" = cannot be exercised
against real data in this environment yet; math/behavior is pinned on isolated synthetic
fixtures (`evidence_label="synthetic"`) and real data shows honest UNAVAILABLE/empty states —
never fabricated, never zero-filled/interpolated.

### 4.1 Real-data reality — honest-unavailable states (live checks outstanding)
1. **U06 no-eligible-base:** exhaustive real pair scan finds NO eligible base pair; the guard
   is exercised synthetic-only. Live check: re-verify when real eligible pairs exist.
2. **U09 no-multivintage:** real DB has 8126 rows / 8126 groups / ZERO multi-vintage groups;
   revision math synthetic-pinned. Real gdp vintages are DISJOINT (retrieved 2026-09-01 covers
   2015–2025, n=11; retrieved 2026-09-10 covers 1960–2014, n=55). Live check: a real
   overlapping-vintage revision flow once ingestion produces one.
3. **U10 no-confirmed-release:** `release_time == retrieval_time` on ALL 8126 real rows ⇒
   proxy ⇒ excluded from confirmed-release logic; `release_calendar` has 0 rows. Live check:
   populated release calendar / genuine confirmed public release dates. `preliminary` and
   `estimated` grades remain RESERVED, unexercised (decisions S07).
4. **U11 no-stored-briefing:** no stored briefing run for the smoke economies ⇒ honest empty
   state, no Overview preview. Paid "Generate briefing" NEVER clicked in any unit; briefing
   flows exercised only against mocked/offline providers (httpx.MockTransport). Live check:
   stored-briefing preview + Overview card after a separately authorized paid run.
5. **`cached` evidence label reserved, not yet emitted** (decisions S15 grep-verified; S17
   keeps it reserved). Live check: first real cache-hit emission.
6. **Frozen dev-DB expectations:** all real-data pins assume the frozen local docker DB
   (12 indicators / 10 economies / 8126 rows, all real; revised_series=0; data_quality_flags
   0 rows; briefing_runs 20 rows append-only; raw retrieved_at 2026-09-10 — U01 data-map).
   NO refresh/ingest ran during the upgrade. A data refresh requires deliberate re-query and
   re-pinning (U04 limitations). Four dates stay distinct: observation / confirmed public
   release / ingestion-retrieval / stored vintage; release==retrieval ⇒ proxy ⇒ excluded.

### 4.2 External / environment limitations
7. **WB HTML bot challenge (U04):** World Bank pages bot-challenged from this environment;
   human browser access unverified; tabs not programmatically switchable in the harness.
8. **External transient-network artifacts ≠ app faults:** U01 warm session 2 ERR_ABORTED
   failed requests; U11 u10-replay 3 console / 2 failed requests — external, documented.
   Asset-block session faults are INTENTIONAL fault injection (U02 asset-block; U11 27/1).
9. **iCloud eviction:** `.venv` dataless-file stalls (U01/U02 lesson, environment not app);
   permanent clone at `~/Developer/macro-pulse` (U03); venvs outside iCloud
   (`~/venvs/mp-u01`, `~/venvs/mp-dev`); original iCloud repository preserved (U12 pin 10).
10. **Pre-existing third-party warning:** StarletteDeprecationWarning (the "1 warning" in
    every full-suite run; also present in the U12 rehearsal) — not an app defect.
11. **Repo-wide lint drift out of scope:** scoped-ruff convention per unit (U04.1 limitations).
12. **Neon cloud untouched:** never queried/touched during the upgrade (U01 data-map; U12
    rehearsal ran with NEON_DATABASE_URL unset). Cloud redeploy remains for S20 (not started —
    STATUS.md). No merge to main, no production deploy (U12 pin 10).

### 4.3 Harness / product limitations (from limitations.md, U02–U05)
13. **U02:** TTL 60s per-process cache; GET-only bounded retry; fault layers simulated.
    (Real StreamlitDuplicateElementId bug found and fixed in U02.)
14. **U03:** synthetic fixture coverage; view-default date range; survey gating; carried limits.
15. **U04:** frozen-DB pins; synthetic edge states; paid generation never live-exercised.
16. **U04.1:** 3 failed attempts' raw browser logs overwritten (diagnoses preserved in
    design-notes/probes); no keyboard-only accessibility pass; display-mode persistence is
    session-only; briefing small multiples not wired; timestamp convention noted.
17. **U05:** colorscale pale→slate gap; glide-data-grid virtualization reads (aria-rowcount
    authoritative); server-side fetch invisibility; pyFloatRepr exponent assumption;
    latest-available reset behavior.
18. **Streamlit 1.68 harness quirks** (documented workarounds, not app bugs): react-aria
    ComboBox; hidden native date input commits only on genuine user-activation blur; sidebar
    collapse persists across viewport resizes; getClientRects-vs-:visible collapsed expander.

### 4.4 U12 gates — measured vs outstanding (at index-writing time; MAIN owns all)
**Already measured (MAIN):**
- Baseline full suite: **1839 passed, 1 warning, 90.18s, BASELINE_EXIT=0** (pytest-baseline.txt).
- Remote checkpoints U01–U11: **ALL UNMOVED** (remote-tags.txt, 2026-12-16T02:49:19Z).
- Non-destructive rollback rehearsal: **PASS** (rollback-rehearsal.txt, 2026-12-16T02:53:13Z) —
  disposable DETACHED worktree `/tmp/u12-rollback-rehearsal` at U11 `c2fb628…`; smoke
  ok/database SMOKE_EXIT=0 inside it; main tree HEAD/branch/src+app UNTOUCHED (0-diff PASS);
  worktree removed (exit 0). No rollback performed on the main tree; an actual rollback would
  need a SEPARATELY AUTHORIZED `git revert` on a recovery branch (but see §5.2 on the SHA named).

**Outstanding (contract pins 1–10):**
- B: `tests/test_integration_journey.py` (NEW) — end-to-end healthy journey + cold start,
  sparse data, API outage, stale cache, unavailable vintages, invalid AI response.
- A: `docs/OpsRunbook.md` append, `docs/ReleaseNotes.md` NEW, `docs/Dashboard.md` append.
- Full current suite re-run green (1839 baseline + B's new tests); smoke module ok/database;
  running-app browser smoke PASS exit 0 incl. the u12 complete-healthy-journey session
  (U04.1 display modes exercised); "Generate briefing" never clicked.
- Scoped ruff clean on changed files; ALL src/ + app/ 0-diff vs U11 (no feature changes in U12).
- Git checkpoint: commit "U12: Integration and Rollback Rehearsal" + push + remote-branch
  verify; annotated tag `macropulse/r20261215a/U12` + push + peeled verify == tested commit ==
  remote branch; post-push receipt OUTSIDE the commit.
- State docs appended (no history deleted); local results pending remote verification.
- Stop after U12: no merge to main, no deploy, iCloud repository preserved.

---

## 5. Inconsistencies and documentation findings (for MAIN to resolve; C edits no other file)

### 5.1 PRIMARY — `evidence/U10/previous-good-sha.txt` line 2 names the wrong SHA in the revert command
Exact recorded text (line 2):
> Rollback ONLY via a separately authorized `git revert 6154d1f417c65e11fa1b3a103554156bfe61f7ce` on a recovery branch; never auto-revert, never force-push, never move existing tags.

`6154d1f4…` is **U09's** accepted commit — i.e., U10's rollback TARGET (line 1, correct).
Rolling back U10 requires reverting **U10's own** commit
`39ae4a3c49c8e4c13a84c51af17f345f7b0e3add`, as U10's `post-push-receipt.txt` correctly states
(`git revert 39ae4a3c49c8e4c13a84c51af17f345f7b0e3add`). As written, the line-2 command would
revert U09's changes, not U10's. **Documentation-only copy/paste error.** The rollback-target
SHA itself is correct, so the U10→U09 chain link still PASSES (§2) and the remote tag is
UNMOVED (§3). No code/test/tag impact. MAIN resolves (file not owned by C).

### 5.2 SECONDARY (same class) — `evidence/U12/rollback-rehearsal.txt` lines 32–33
> An actual rollback would require a SEPARATELY AUTHORIZED git revert c2fb628... on a recovery branch

`c2fb628…` is **U11** (the rehearsal checkpoint / U12 rollback target). Reverting it would undo
U11, not U12. Once U12's commit exists, an actual U12 rollback must revert **U12's own commit
SHA** (not yet created at measurement time, 2026-12-16T02:53:13Z — likely why the target SHA
was substituted). MAIN-owned file; flag for correction in the final receipt wording. The
rehearsal verdict itself (PASS, non-destructive, main tree untouched) is unaffected.

### 5.3 Evidence gaps recorded honestly (absent ≠ inconsistent; see §1 notes)
- U01/U02: no `previous-good-sha.txt` (targets in headers/TASKS/STATUS).
- U01: own accepted SHA not inside its own evidence dir (first recorded in U02 header / U03
  previous-good / remote-tags).
- U02/U05: smoke exit code not recorded (pass message + ok/database recorded).
- U06–U11: no `limitations.md` (limits in test-results + decisions.md; rolled up in §4).
- U08: no `post-push-receipt.txt` file in its dir (receipt outside the commit, carried into
  U09 gate-1, as designed).
- U04.1: 3 failed attempts' raw logs overwritten (recorded limitation; diagnoses preserved).

**No other inconsistency found:** per-unit evidence, the canonical accepted-SHA list, the
rollback chain, and remote-tags.txt all agree on every SHA and every measured count.

---

*End of index. Compiled read-only by subagent C; only this file was written. No Git operations
performed by C; remote data exclusively from MAIN's remote-tags.txt.*
