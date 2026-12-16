# U14 — Revision History and Replay: acceptance gate receipt

RUN r20261215a · branch `innovationlab-upgrade` · REMOTE origin · measured 2026-12-16
Base / previous verified checkpoint: U13 = `ca2750219cd152d8383382c899317fb70999b25c`
(tag object `f6337e35a19e76e07947ca37a9e5924abb51a3f4`).
U14 makes ONE verifiable US real-GDP revision chain (FRED GDPC1 → indicator
`gdp_real_level_usa`) usable in Revision Explorer and Historical Replay, with a
FULL official replay (confirmed event-to-vintage mapping), not merely an archive
view. It IMPORTS verified public observations into the ISOLATED LOCAL dev DB only
(directive §4 safeguards); Neon production untouched; no paid calls; no credential
changes; no fabricated data.
Environment: venv ~/venvs/mp-dev (Python 3.13), local docker PostgreSQL 16.15
(postgres:16-alpine, container macro-pulse-db-1), Streamlit 1.68, uvicorn :8000
(pid 59501, reads DB live) + Streamlit :8130 (pid 32185, restarted to pick up U14
wiring), system Chrome headless, playwright-core harness (/tmp/node_modules).
Local results below are PENDING REMOTE VERIFICATION at the checkpoint; the tested
commit SHA is recorded OUTSIDE the commit in `evidence/U14/post-push-receipt.txt`.

## Gate 1 — Prior state + remote verification: PASS
- Starting HEAD = ca2750219cd152d8383382c899317fb70999b25c (U13) == remote
  `refs/heads/innovationlab-upgrade`; peeled tag `macropulse/r20261215a/U13^{}` ==
  HEAD; tag object f6337e35a19e76e07947ca37a9e5924abb51a3f4 (prior-state.txt).
- ALL FOURTEEN prior remote tags U01–U13 (incl. U04.1) peeled == their recorded
  commit SHAs, UNMOVED. Remote main 0d2fbbe9ec3394231bb990376dfd5d8136d10adb is NOT
  a destination (no merge/deploy).
- Pre-existing untracked receipts PRESERVED, NEVER staged:
  evidence/U12/post-push-receipt.txt AND evidence/U13/post-push-receipt.txt.
- U01–U13 NOT rerun. Pre-U14 full-suite baseline 1893 passed (U13 gate log).

## Gate 2 — Contracts, prompt, skills, plan, state docs read: PASS
- prompts/MacroPulse_Phase2/00_START.md (common contract), MacroPulse_Plan.md §U14,
  U14_Revision_History_and_Replay prompt, required local skills, engineering
  contracts read. Extended Autonomous Execution Directive (U13→U16) §1–§8 governs.
- TASKS.md / STATUS.md / SESSION_STATE.md / docs/decisions.md / docs/CoBuildLog.md
  read; U14 entries appended (append-only).

## Gate 3 — Multi-agent execution (U14 contract, main + ≤2 subagents): PASS
- Main agent + subagent A (vintage_archive engine, labels APPEND, acceptance
  script, U14 view/label tests) + subagent B (fred.py metadata methods ONLY,
  db models +VintageImportBatch, alembic, ops/alfred_history, import-engine tests).
- NON-OVERLAPPING file ownership (design-notes.md §2). ONLY the main agent ran
  Git operations and the database import; subagents wrote code/tests only.
- No duplicate scans / redundant tests; A and B workstreams disjoint.

## Gate 4 — Intended paths listed FIRST: PASS
- evidence/U14/design-notes.md §2 lists the intended change set BEFORE implementation;
  the actual change set matches. NOT touched: src/macropulse/api/ (0-diff vs U13),
  S03-pinned schemas, briefing engine logic, ops/refresh revision-diff,
  pipeline/normalize, views/replay + views/revisions engines, the existing 8126
  panel rows, credentials, Neon, the original iCloud repo. No .env.local, no logs/,
  no raw provider archives, no database dumps committed.

## Gate 5 — Credentials used unchanged, never exposed: PASS
- scripts/u14_import.py loads ONLY FRED_API_KEY from .env.local (git-ignored);
  forces NEON_DATABASE_URL / DATABASE_URL UNSET; asserts loopback host + db name
  == macropulse BEFORE any write; never prints credentials, DB URLs or raw payloads.
- FRED key sent ONLY to api.stlouisfed.org (read-only GETs). No rotation, no new
  host receives a key. Boolean/name-only reporting throughout.

## Gate 6 — Database locality + recovery snapshot BEFORE writes: PASS
- Import target confirmed LOCAL docker (container macro-pulse-db-1, db macropulse,
  PostgreSQL 16.15 aarch64-linux-musl); Neon production NOT touched.
- Recovery snapshot created BEFORE any write: /tmp/mp_u14_snapshot/u14_pre_import.dump
  (sha256 70a6adf9...5b42195, snapshot-receipt.txt). Post-import snapshot retained:
  /tmp/mp_u14_snapshot/u14_post_import.dump. Both local dumps NEVER committed.
- Pre-import panel fingerprint == U13 anchor: rows=8126 valid=4506 wb_nulls=3620
  value_sum=92653.923200 md5=3dfa76d23b54c559f3c30236b47c7472.
- Dry-run first: 2 metadata GETs, ZERO observation/raw/calendar/batch writes.

## Gate 7 — Real verified import + provenance + idempotency: PASS
- Batch u14-gdpc1-20261216a (succeeded, exit 0): planned_vintages=46,
  vintages_fetched=47 (46 in-window + 1 latest full-history), points_fetched=653,
  rows_inserted=638, rows_skipped_duplicate=15, raw_archived=653,
  release_calendar_entries=15. Internally consistent: 653 = 638 + 15.
  43 distinct in-window vintages stored (3 early-2023 vintages predate 2023Q1
  publication → 0 in-window points). Every stored vintage is an official
  release-53 date (46/46 mapped, 0 unmapped — probe/release-evidence.json).
- Idempotency re-run batch u14-gdpc1-20261216a-rerun (succeeded, exit 0):
  rows_inserted=0, rows_skipped_duplicate=653, raw_archived=653 (append-only,
  GDPC1 raw total 1306 = 653×2), release_calendar_entries=0. Full-store fingerprint
  UNCHANGED by the re-run (uq_observation_identity skip-existing, NEVER update).
- Four date kinds kept SEPARATE, never inferred from retrieval: observation period |
  official release date (release-53 calendar) | ALFRED archive-visible vintage date |
  ingestion retrieval_time. Confirmed vintage → release_time = vintage DATE at
  midnight UTC (DATE precision disclosed); release_time != retrieval_time so the
  UNCHANGED U10 replay engine treats it as confirmed. Immutable batch manifest
  records every inserted row id + payload sha256 + raw row ids + calendar entry ids.
- Two official release dates produced NO GDPC1 vintage (2023-11-17, 2024-10-02) —
  recorded honestly, never fabricated.

## Gate 8 — Existing observations + vintages preserved (byte-identical): PASS
- POST-IMPORT full store: rows=8764 md5=f1690d1101d2ca5321f290d0af022137,
  release_calendar=15, vintage_import_batches=2, GDPC1 raw=1306.
- EXISTING panel (WHERE indicator_id <> 'gdp_real_level_usa'): rows=8126
  md5=3dfa76d23b54c559f3c30236b47c7472 — BYTE-IDENTICAL to the U13 anchor.
  No pre-existing observation or vintage altered or deleted.
- GDPC1 normalized=638 rows, 319 distinct periods (full history at latest vintage
  back to 1947Q1), 15 multi-vintage groups (in-window 2023Q1–2026Q3),
  638 confirmed (release_time != retrieval_time).

## Gate 9 — Rollback rehearsal on ISOLATED disposable copies: PASS
- scripts/u14_rollback_rehearsal.py (MAIN only) on two disposable DBs restored from
  the post-import dump (macropulse_u14_restore, macropulse_u14_refuse); dev DB
  NEVER written by the rehearsal; loopback asserted; URL/credentials never printed.
- PATH 1 (rollback): rerun batch deletes 0 normalized / 653 raw / 0 calendar;
  original batch deletes 638 normalized / 653 raw / 15 calendar; AFTER rows=8126
  md5=3dfa76d23b54c559f3c30236b47c7472, calendar=0, GDPC1 raw=0, batches=0 →
  PRE-IMPORT STATE RESTORED: True (exit 0).
- PATH 2 (refuse): one manifest row (id 8127) altered +1.0 → rollback_import_batch
  raises PersistError "recorded observation 8127 differs from the manifest (altered
  data is never deleted) - refusing rollback"; rows 8764→8764, nothing deleted:
  True (exit 0). Engine verifies EVERY manifest record BEFORE any delete.
- Disposables dropped after rehearsal; dev re-verified INTACT (8764 / f1690d11 /
  2 batches / 15 calendar). Recovery points retained (previous-good-sha.txt).

## Gate 10 — Real-data acceptance (FULL official replay, not PARTIAL): PASS
- scripts/u14_acceptance.py (read-only against the RUNNING API): 18/18 checks PASS
  (acceptance.json, all_pass=true). Two genuinely different values for 2024Q1 with
  source evidence and a VERIFIED as-of change:
    first release 2024-04-25 → 22768.866 (advance estimate)
    second estimate 2024-05-30 → 22749.846 (DOWNWARD −19.020, exact, verified)
  Full 2024Q1 chain = six genuinely different values: 22749.846, 22758.752,
  22768.866, 23053.545, 23082.119, 23115.975. Genuine later-revision boundary
  2026-08-26 (23082.119) → 2026-09-30 (23115.975 FIRST appears); day-before
  2026-09-29. (The read-only probe sampled 2026-11-25 which republishes 23115.975
  UNCHANGED; acceptance pins reflect the full chain, actual observed data.)
- Three timepoints correct: before first release (2024-04-24) → after_cutoff;
  after first release (2024-04-25) → ok 22768.866; after revision → verified
  −19.020. Boundary days, day-before-revision, no-look-ahead (replay confirmed_release
  / archive vintage <= cutoff) all PASS. Archive view explicitly labeled
  "stored-vintage visibility, not public release"; not_yet_visible before first
  vintage. Same-value transitions annotated separately; NULL rows carry a
  missing_reason, never zero-filled. Release-evidence precision="date",
  confirmed==vintage convention disclosed.

## Gate 11 — Focused U14 regression tests: PASS
- 192 passed (6.38s): test_u14_alfred_history, test_u14_dashboard,
  test_u14_fred_vintages, test_u14_labels, test_u14_vintage_archive.
- Covers: real revised quarter before/after release/after revision; same-value
  vintages; date precision; cache keys; duplicate import (idempotency); rollback
  + refusal; no look-ahead; boundary days; unknown timezone; empty history;
  index exclusion; dashboard wiring (AppTest).

## Gate 12 — Complete pytest suite: PASS
- 2085 passed, 1 warning, 117.32s, exit 0 (gate-log.txt). Disposable macropulse_test
  database (auto-skip if PG unreachable); no dev/Neon writes. Baseline 1893 (U13)
  + 192 new U14 tests = 2085. Catalog pins updated: catalog size 13; test_indexing
  7 exclusions / 6 eligible / 13; test_ops plan 112 = 11×10 + 2; test_briefing_view
  13 themes (gdp_real_level_usa → "growth"); test_db_models 13 tables incl.
  vintage_import_batches.

## Gate 13 — Lint + format: PASS
- ruff check (changed Python files): "All checks passed!" exit 0.
- ruff format: "24 files already formatted" exit 0.

## Gate 14 — CLI smoke: PASS
- `python -m macropulse.smoke` → "MacroPulse query service smoke test passed:
  {'status': 'ok', 'data_mode': 'database'}" exit 0.

## Gate 15 — Browser smoke (desktop 1440×900 + mobile 390×844): PASS
- 17/17 sessions passed (smoke-report.json passed=true, generatedAt
  2026-12-16T07:56:05.192Z; final run log run-2026-12-16T07-42-38-975Z.log).
  Sessions: cold-1/2/3, warm-switch, asset-block, u03-coverage, u04-overview,
  u041-display-modes, u05-comparison, u06-indexed, u07-research-lab, u08-regression,
  u09-revision, u10-replay, u11-briefing, u12-integration, u14-gdpc1.
- u14Gdpc1Flow=true; u14-gdpc1 session: 7 steps, 10 shots, 16 observations,
  elapsedMs 80543, consoleErrors=0 pageErrors=0 failedRequests=0.
- briefingGenerationTriggered=false ("Generate briefing" visible in u11/u12,
  NEVER clicked). asset-block session's Plotly console errors / 1 failed request
  are the INTENTIONAL bundle block (native summary survives); all other sessions
  0/0/0.
- ATTEMPT 1 (run-2026-12-16T07-28-38-064Z.log) FAILED on a caption needle:
  st.caption renders markdown so "**Excluded**" appears as bold "Excluded" in
  browser innerText (no asterisks); the cutoff commit DID land (grid
  not_yet_visible). Needle corrected to includes("Excluded") &&
  includes("named, never filled or implied"); full re-run PASS. BOTH logs
  preserved (honest failure → fix → green). Virtualized-grid assertions use
  ariaRowCount for totals + painted-row invariants (319 periods / 638 evidence
  rows exceed the painted subset); pilot-specific values proven via the fully
  painted 3-row three-point grid + metric.
- U09/U10 assertions indicator-scoped (cpi single-vintage, gdp_real_growth
  disjoint) survive the import; HEADLINE_INDICATORS excludes gdp_real_level_usa
  so Overview latest-releases + U10 step-2 stay green. All three U04.1 chart
  display modes preserved (u041-display-modes session green).

## Gate 16 — API / schemas 0-diff vs U13: PASS
- `git diff --stat ca2750219 -- src/macropulse/api/` EMPTY. S03-pinned response
  schemas (extra="forbid") unchanged. View diffs ADDITIVE-ONLY: briefing_view
  INDICATOR_THEME +gdp_real_level_usa→"growth" (frozen engine logic unchanged);
  indexing +_US_LEVEL_REASON +INDEX_EXCLUSIONS entry (six U06-pinned reasons
  verbatim); naming +UNIT_DISPLAY["billions_chained_2017_usd_saar"] +
  SHORT_NAMES["gdp_real_level_usa"]. New indicator DISTINCT from WB gdp_real_growth.

## Gate 17 — Intended-change review + secret scan: PASS
- Staged diff reviewed (14 modified tracked + new U14 files; 982 insertions /
  24 deletions on tracked). Secret scan over the staged set + evidence/U14
  (browser captures, run logs, smoke-report.json, probe/release-evidence.json):
  ZERO credential / connection-string / raw-archive hits. .env.local git-ignored,
  NEVER staged. evidence/U12 + evidence/U13 post-push receipts NEVER staged.
  No masked or raw credential values, no DB URLs, no database dumps in evidence.

## Checkpoint (gates 18–23, PENDING at receipt time):
- Commit message EXACTLY "U14: Revision History and Replay" + body +
  "Co-Authored-By: Claude <noreply@anthropic.com>" trailer; push origin
  innovationlab-upgrade; annotated tag macropulse/r20261215a/U14; verify remote
  branch + peeled tag == HEAD; ALL FIFTEEN tags U01–U14 unmoved; post-push receipt
  written OUTSIDE the commit (evidence/U14/post-push-receipt.txt). U13 + the
  pre/post-import data snapshots retained as recovery points. Then auto-proceed U15.

RESULT: PASS — full official replay achieved (18/18 acceptance, not merely a
PARTIAL archive view); real verified idempotent import; existing panel
byte-identical; rollback + refusal rehearsed on isolated copies; all common
gates green (2085 pytest, 192 focused, ruff clean 24 files, CLI smoke, 17/17
browser desktop+mobile); API/schemas 0-diff; no secrets, no production writes,
no paid calls, no fabricated data.
