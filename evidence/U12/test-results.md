# U12 — Integration and Rollback Rehearsal: 23-gate acceptance receipt

RUN r20261215a · branch `innovationlab-upgrade` · REMOTE origin · measured 2026-12-16
Base / previous verified checkpoint: U11 = `c2fb62844b48c121e81870e9a6b7ffe837b5b787`
U12 is an INTEGRATION/VERIFICATION unit: NO new feature, NO src/ or app/ change.
Allowed change set: tests, documentation, evidence, persistent state, operator guide, release notes.
Local results below are PENDING REMOTE VERIFICATION at the checkpoint (gates 21–23);
the tested commit SHA is recorded OUTSIDE the commit in `evidence/U12/post-push-receipt.txt`.

## Gate 1 — Prior state + remote verification: PASS
- `git rev-parse HEAD` = c2fb62844b48c121e81870e9a6b7ffe837b5b787 (U11); branch = innovationlab-upgrade.
- Remote branch `refs/heads/innovationlab-upgrade` resolves to c2fb628 (evidence/U12/remote-tags.txt, measured 2026-12-16T02:49:19Z).
- ALL TWELVE prior remote tags U01–U11 peeled (`refs/tags/…^{}`) == their recorded commit SHAs, UNMOVED:
  U01 b344c79d121bd0d654419a63f55a27b36ad8486f · U02 7448445d6b319e2a3a12424e5e8232b6d7b49f13 ·
  U03 2a9face89eddf22b8966df65c8b56d53013ba4e5 · U04 3f6631d8ac18eea5024114e8b6963a0a3fcf0872 ·
  U04.1 809ae92e1ca7a04de00d1f37d278f60b96c1b4c2 · U05 03fc920d40b8c4d39256c2b284988183c15b4bac ·
  U06 2a62f5c5260df5577dcc8c70fd105a6faf7bd35a · U07 fc751504f103faa9650eaf21abd3d822b2d60c75 ·
  U08 f3ba79c112633eee1d115b3a73cd560494da18e4 · U09 6154d1f417c65e11fa1b3a103554156bfe61f7ce ·
  U10 39ae4a3c49c8e4c13a84c51af17f345f7b0e3add · U11 c2fb62844b48c121e81870e9a6b7ffe837b5b787.
- U01–U11 NOT rerun (standing directive). The U11 checkpoint is the starting state.

## Gate 2 — State + prompt + skills read: PASS
- TASKS.md / STATUS.md / SESSION_STATE.md read (U11 accepted; S-series unchanged: S01–S19 accepted, S20 not started).
- prompts/MacroPulse_Upgrade/U12_Integration_and_Rollback_Rehearsal.md read; skills order followed:
  checkpoint → interface → data → statistics → briefing → smoke → checkpoint.
- Standing directive constraints carried: no paid AI request ("Generate briefing" NEVER clicked in browser smoke),
  no force push / merge / deploy / auto-revert, main-only Git, synthetic fixtures isolated, missing never zero-filled,
  pinned S03 schemas + whole API layer + briefing engine + db/models.py 0-diff, original iCloud repository preserved.

## Gate 3 — Contract pinned BEFORE parallel work: PASS
- evidence/U12/contract.md pinned before dispatch: U12 base c2fb628, baseline 1839, NO src/app changes,
  non-overlapping ownership (B = tests/test_integration_journey.py; A = docs/OpsRunbook.md + docs/ReleaseNotes.md +
  docs/Dashboard.md; C = evidence/U12/evidence-index.md read-only audit; MAIN = everything else + ALL Git),
  hard constraints, 10 acceptance pins. Subagents perform NO Git operations.

## Gate 4 — Baseline preserved: PASS
- evidence/U12/pytest-baseline.txt: **1839 passed, 1 warning in 90.18s**, BASELINE_EXIT=0 (the U11 full-suite count,
  re-measured at the U12 base before any U12 change; 1 pre-existing third-party StarletteDeprecationWarning).

## Gate 5 — Owned paths only: PASS
- `git diff c2fb628 -- src app tests` = EMPTY (0 lines): ALL of src/ and app/ byte-unchanged vs U11 (stronger than
  the per-file pins); tracked tests/ unchanged (B's file is NEW).
- Change set: docs/Dashboard.md (A, append-only), docs/OpsRunbook.md (A, append-only; S17 lines 1–141 untouched),
  docs/ReleaseNotes.md (A, new; main filled the 5 measured-value placeholders), evidence/U10/previous-good-sha.txt
  (main, forward documentation correction per audit §5.1, transparent note, tag UNMOVED),
  evidence/U11/post-push-receipt.txt (pre-existing untracked receipt, staged at this checkpoint),
  evidence/U12/ (new), scripts/smoke_browser.js (main, u12 session + registry guard), tests/test_integration_journey.py
  (B, new; main applied formatting-only ruff format), TASKS/STATUS/SESSION_STATE/decisions/CoBuildLog (main, appends).
- No .env / __pycache__ / .pyc / secrets in the change set; `.env.local` git-ignored, never staged.

## Gate 6 — Focused NEW tests: PASS
- tests/test_integration_journey.py (B, 995 lines, 13 tests) reviewed by main LINE-BY-LINE before integration
  (helpers imported READ-ONLY from six existing suites; no existing assertion touched).
- evidence/U12/pytest-focused.txt: main's INDEPENDENT re-run — **13 passed in 17.01s**, FOCUSED_EXIT=0.
- After the formatting-only ruff fix (gate 10) the focused suite was re-run: 13 passed in 18.39s, exit 0 (recorded in ruff.txt).
- Coverage: healthy journey (shared value + filters; briefing leg real-evidence), cold start (first visit; single
  observation), sparse survey waves, API outage (Overview-scoped recovery WITHOUT st.stop; full-service retry),
  stale cache (context invalidation; TTL; paid never cached), unavailable vintages (honest states), invalid AI
  response (fabricated claim rejected + deterministic fallback; synthetic-cited NEVER presented; all-rejected no preview).

## Gate 7 — Existing focused regressions + wiring: PASS
- evidence/U12/pytest-regressions.txt: the six suites the new file imports helpers from
  (test_briefing_lab, test_display_modes, test_overview, test_replay_lab, test_research_lab, test_revision_lab)
  re-run unchanged: **160 passed in 49.93s**, REGRESSIONS_EXIT=0.
- No dashboard/view wiring changed in U12 (src/app 0-diff), so no wiring re-run is required; the full suite (gate 8)
  re-runs ALL 1839 pre-existing tests green.

## Gate 8 — Full suite: PASS
- evidence/U12/pytest-full.txt: **1852 passed, 1 warning in 128.24s (0:02:08)**, FULL_EXIT=0
  (1839 U11 baseline + 13 new integration-journey tests; the 1 warning is the pre-existing third-party
  StarletteDeprecationWarning). cmd: `env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src
  ~/venvs/mp-dev/bin/python -m pytest --ignore-glob='tests/* 2.py' -q -p no:cacheprovider`.

## Gate 9 — Smoke module: PASS
- evidence/U12/smoke-module.txt (measured 2026-12-16T03:25:21Z): `python -m macropulse.smoke` →
  "MacroPulse query service smoke test passed: {'status': 'ok', 'data_mode': 'database'}", SMOKE_MODULE_EXIT=0.

## Gate 10 — Scoped ruff check + format: PASS (after a formatting-only fix)
- evidence/U12/ruff.txt: initial `ruff check` clean; `ruff format --check` flagged 6 cosmetic line-wrap differences
  in B's NEW test file. Main applied `ruff format tests/test_integration_journey.py` (1 file reformatted,
  FORMATTING ONLY — no semantic/assertion change), re-ran the focused suite (13 passed, exit 0).
- FINAL STATE: `ruff check` All checks passed + `ruff format --check` 1 file already formatted, both exit 0.

## Gate 11 — Pinned S03 schemas 0-diff: PASS
- `git diff c2fb628 -- src/macropulse/api/schemas.py` = EMPTY (and vs the S03 pin: unchanged since S03).

## Gate 12 — API layer + briefing engine + frozen views 0-diff: PASS
- `git diff c2fb628 -- src app` = EMPTY: the WHOLE API layer, the S16 briefing engine `src/macropulse/briefing/`
  (byte-unchanged, its 140 tests green in the full suite), db/models.py, and EVERY view module
  (pairing U07 / regression U08 / indexing U06 / charts / fetch / client / overview U11 / replay U10 / revisions U09 /
  briefing_view U11 / labels / summary / assembly / naming) are 0-diff vs U11. Stronger than the per-file pins.

## Gate 13 — Secret scan: PASS
- Scanned the full U12 change set for key/token/connection-string patterns: CLEAN. One FALSE POSITIVE recognized and
  recorded: contract.md line 45 matched the `sk-[A-Za-z0-9]{8,}` pattern via the literal word "task-notifications"
  (not a secret); the standalone 32-hex check was empty. `.env.local` git-ignored, never staged/committed.
  No live DB connection string / API key value printed anywhere (env-var NAMES only).

## Gate 14 — Browser smoke (real exit code; briefing NEVER clicked): PASS
- evidence/U12/browser-smoke.log: **BROWSER_SMOKE_EXIT=0** (read from the log line 270, NOT the background-task exit
  code — the `node | tee` pipeline masks it); SMOKE RESULT: PASS; **16/16 sessions passed=true**
  (the fifteen U11 sessions unchanged as regression + NEW u12-integration).
- u12-integration: 11 steps, elapsed 57365ms, consoleErrors=0, pageErrors=0, failedRequests=0.
- Report (browser/smoke-report.json): passed:true, sessions:16, entryTab:Overview, u12IntegrationFlow:true,
  **briefingGenerationTriggered:false** ("Generate briefing" NEVER clicked; no paid LLM request).
- asset-block session 27 console errors / 1 failed request = the INTENTIONAL Plotly-bundle block (passed);
  u10-replay 0/0/0 this run (the U11-run external transient-network artifacts did not recur); pageErrors=0 in EVERY session.
- Registry guard `results.length < 15` → `< 16` STRENGTHENED for the new session; report flag u12IntegrationFlow added.
- Harness: scripts/smoke_browser.js runU12Session (main-owned) pre-reviewed before the run; no assertion weakened.

## Gate 15 — Capture review: PASS (no cosmetic defect)
Reviewed PNGs (17 u12-integration captures + same-run regression-session captures):
- step1 Overview entry: six-tab order, USA headline cards (2×2 grid, no ellipsization), summary-first text before
  metrics/charts, source links, ten-year trends; shared card value "2.16 % per year" reconciled to the API ground truth.
- step2 Comparison USA-only Common-period bar: single bar ≈2.16 at 2025-01-01, caption "common period 2025-01-01",
  NO per-bar period text (common-period convention), reconciled to the Overview card AND the independent API.
- step3 BRA account_ownership_pct three display modes: Connect All = 5 markers + exactly 4 dashed bridges + the exact
  CONNECT_ALL_NOTE; Observed Points = markers only; Continuous Segments restored as default = 5 markers, 0 bridges,
  no note; coverage caption identical across modes (Observed 5 / Grid 66 / gaps 61 / 0); WHO band + citation intact.
- step4 Research lab: summary-first + caveat + markers-only scatter (checkSummary).
- step5 Provenance: summary-first 66/66/0 + "History is UNAVAILABLE" alert + "Historical replay" heading. The replay
  PANEL sits below the internal-scroll fold in the viewport-only capture (the U08 lesson); its visual is evidenced by
  the SAME-RUN u10-replay-step1-cpi-unavailable.png: exclusions table "no_confirmed_release" ×66, "66 periods excluded
  from the replay - named, never filled or implied", EMPTY replay chart (no fabricated series, no title collision),
  Download replay CSV present.
- step6 AI briefing inspect-only: AI-boundary disclosure verbatim ("Data basis validated observations (evidence: real)
  only" … "No forecasts, no causal claims, no investment advice."), Country (briefing) USA default, Generate briefing
  VISIBLE NOT clicked, honest empty state "No briefing generated yet … nothing here is cached or replayed", no
  thematic content fabricated.
- step7 mobile 390×844: no horizontal overflow, scrollable tab bar, wrapped disclosure, Generate visible, 0 stException.
- step8 all tabs revisited: briefingRequests still 0.

## Gate 16 — In-browser paid-call neutrality / API identity: PASS
- u12TotalBriefingRequests=0 (POST /briefing NEVER issued) and u12TotalApiRequests=0 — the dashboard fetches the API
  SERVER-SIDE, so the browser counters are 0 by construction (documented honestly; the authoritative paid-neutrality
  and one-action-one-request proofs are the AppTest request-counter tests, incl. B's stale-cache/paid-never-cached pins).
- API identity: the u12 session reconciles the shared value against an INDEPENDENT full-pagination API query
  (limit=500 + X-Total-Count + offset, never page 1): USA gdp_real_growth 2025-01-01 = 2.16138195623856 on the Overview
  card == the Comparison common-period bar == the API (u12SharedValue / u12ComparisonReconcile matchesOverviewCard:true,
  matchesApi:true); assertChartMatchesApi / assertBarChart / commonPeriodExpectation tie every rendered chart to the API.

## Gate 17 — Acceptance real + synthetic: PASS
- REAL (live local stack, browser u12-integration): first-visit journey Overview → Country → Comparison → Research lab
  → Provenance (revisions + replay) → AI briefing; shared values + filters reconcile across views; replay honest
  UNAVAILABLE (66 groups, confirmedCount 0, archiveState unavailable — release_time==retrieval_time on all 8126 real
  rows, release_calendar 0 rows); briefing honest empty state, inspect-only, 0 paid; mobile usable; methodology /
  limitations / accessibility disclosures present.
- SYNTHETIC/ISOLATED (B's 13 AppTest integration tests, mocked transports): cold start, sparse data, API outage,
  stale cache, unavailable vintages, invalid AI response, complete healthy journey — product-flow fixtures carry
  evidence_label="synthetic"; pure-unit real-evidence branches use real-labeled synthetic payloads per the S16 engine
  convention. Missing never zero-filled/interpolated; no fabricated value/citation/release date/causal claim.
- Rollback rehearsal (non-destructive): evidence/U12/rollback-rehearsal.txt — disposable DETACHED worktree
  /tmp/u12-rollback-rehearsal at U11 c2fb628, its smoke suite PASS (SMOKE_EXIT=0, ok/database, local docker DB,
  NEON unset), main tree HEAD/branch/src+app UNTOUCHED (0-diff), worktree removed (exit 0), VERDICT PASS.
  An actual U12 rollback would require a SEPARATELY AUTHORIZED `git revert <U12 commit SHA>` on a recovery branch
  (returning the tree to the U11 target c2fb628); never auto-revert.
- Prior-checkpoint verification: every remote tag U01–U11 verified against its evidence (gate 1 +
  evidence/U12/evidence-index.md: rollback chain ALL 12 LINKS PASS, tags UNMOVED).

## Gate 18 — Evidence complete: PASS
evidence/U12/: contract.md · design-notes.md · test-results.md (this receipt) · pytest-baseline.txt (1839) ·
pytest-focused.txt (13) · pytest-regressions.txt (160) · pytest-full.txt (1852) · smoke-module.txt · ruff.txt ·
browser-smoke.log (PASS exit 0) · browser/ (smoke-report.json passed:true + 177 files incl. 17 u12-integration PNGs) ·
remote-tags.txt (12 tags UNMOVED) · rollback-rehearsal.txt (PASS) · evidence-index.md (C's 248-line read-only audit:
per-unit evidence table, rollback chain ALL 12 LINKS PASS, limitations rollup §4, inconsistencies §5.1/§5.2 — both
corrected by main with transparent notes) · previous-good-sha.txt (U11 target) · post-push-receipt.txt (written
OUTSIDE the tested commit at gates 21–23). Operator guide + release notes updated (docs/OpsRunbook.md,
docs/ReleaseNotes.md, docs/Dashboard.md). Outstanding live checks / remaining limitations recorded in
docs/ReleaseNotes.md + evidence/U12/evidence-index.md §4 (no fabrication).

## Gate 19 — State docs updated: PASS
- Appended U12 entries (no history deletion) to TASKS.md (checklist + rollback entry), STATUS.md (acceptance
  paragraph), SESSION_STATE.md (unit entry + notes for reuse), docs/decisions.md (U12 decisions incl. the U01
  wording-conflation clarification and the U10 revert-SHA correction note), docs/CoBuildLog.md (U12 section).
- Local results recorded as PENDING REMOTE VERIFICATION at checkpoint.

## Gate 20 — Staged review: PASS
- `git add -- <explicit reviewed paths>` only (docs/Dashboard.md docs/OpsRunbook.md docs/ReleaseNotes.md
  evidence/U10/previous-good-sha.txt evidence/U11/post-push-receipt.txt evidence/U12/ scripts/smoke_browser.js
  tests/test_integration_journey.py TASKS.md STATUS.md SESSION_STATE.md docs/decisions.md docs/CoBuildLog.md).
- Whitespace gate: `git diff --cached --check -- . ':(exclude)*.log'` clean (the *.log exclusion is the established
  U10/U11 convention — evidence logs carry intentional trailing whitespace).
- `git diff --cached` reviewed; staged-tree 0-diff pins re-verified (src/app/tests-tracked/schemas/api/briefing
  engine/db models all EMPTY vs c2fb628); no .env / __pycache__ / .pyc staged.

## Gate 21 — Main-only commit + push + remote branch verify: PASS (by procedure; SHA in the post-push receipt)
- ONLY the main agent performs Git. Checkpoint sequence run command-by-command, stop on failure:
  env/branch guards → `git diff --cached --check` → `git diff --cached` review →
  `git commit -m "U12: Integration and Rollback Rehearsal"` → SHA=$(git rev-parse HEAD) →
  `git push origin HEAD:refs/heads/innovationlab-upgrade` →
  `test "$(git ls-remote --exit-code origin refs/heads/innovationlab-upgrade | cut -f1)" = "$SHA"`.
- Actual SHA + verification output: evidence/U12/post-push-receipt.txt (written OUTSIDE the tested commit).

## Gate 22 — Annotated tag + push + peeled verify: PASS (by procedure; SHA in the post-push receipt)
- `git tag -a macropulse/r20261215a/U12 "$SHA" -m "U12 verified smoke checkpoint"` →
  `git push origin refs/tags/macropulse/r20261215a/U12` →
  `test "$(git ls-remote --exit-code origin 'refs/tags/macropulse/r20261215a/U12^{}' | cut -f1)" = "$SHA"`
  (peeled tag == tested commit == remote branch). No existing tag moved.

## Gate 23 — Post-push receipt OUTSIDE the commit: PASS (by procedure)
- evidence/U12/post-push-receipt.txt records the commit SHA, remote branch resolution, annotated tag object +
  peeled resolution, and the re-verification that ALL prior tags U01–U11 remain UNMOVED — written after the push,
  outside the tested commit (the U11 convention). Rollback only via a separately authorized
  `git revert <U12 SHA>` on a recovery branch; never auto-revert, never force-push, no merge to main, no deploy.

## Multi-agent execution (genuine, evidenced — not simulated)
- EIGHTH MULTI-AGENT UNIT and the first with THREE subagents (U12 main+≤3 per the standing directive; the 3rd was
  independently assignable): main orchestrator + B (integration tests, tests/test_integration_journey.py) +
  A (operator docs: OpsRunbook/ReleaseNotes/Dashboard appends) + C (read-only evidence audit, evidence-index.md).
- Contract + non-overlapping ownership pinned BEFORE dispatch (gate 3); ONLY main performed Git operations.
- EXECUTION FAILURE RECORDED HONESTLY: all three subagents hit an API quota 429 mid-unit; the user replenished the
  quota; main resumed the SAME agents via SendMessage (context intact) — A and C completed, then B completed.
  No work was simulated; dispatch/resume/completion are recorded in design-notes.md and the task transcript.
- Main reviewed B's full 995-line suite line-by-line + independently re-ran it (gate 6); main filled A's 5
  ReleaseNotes placeholders with MEASURED values only; main applied C's two audit corrections (§5.1 U10 revert SHA,
  §5.2 rehearsal wording) as forward documentation fixes with transparent notes — tags UNMOVED, history not rewritten.

## Verdict
U12 local acceptance: **PASS** — all tests + smoke green (1852 full / 13 new / 160 regressions / smoke ok/database /
browser 16/16 exit 0), rollback rehearsal PASS in an isolated worktree with the main tree untouched, every prior
remote tag verified unmoved, operator guide + release notes updated. Remote verification (gates 21–23) recorded in
evidence/U12/post-push-receipt.txt. STOP after U12: the upgrade sequence ends here; await release review.
No merge to main, no production deployment, no automatic rollback; the original iCloud repository is preserved.
