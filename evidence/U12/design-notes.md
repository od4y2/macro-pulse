# U12 — Integration and Rollback Rehearsal: design notes / execution log

RUN r20261215a · 2026-12-16 · branch innovationlab-upgrade · base U11 c2fb62844b48c121e81870e9a6b7ffe837b5b787

## 1. Unit boundary (decision)
U12 is an INTEGRATION/VERIFICATION unit, not a feature unit: "Verify the complete upgrade and produce a reviewable
release candidate." Allowed changes = tests, documentation, evidence, persistent state, operator guide, release notes.
Decision: NO src/ or app/ change at all — the entire source tree stays 0-diff vs U11 (verified, gate 5/12). This is
stronger than the per-file pins and makes the release candidate exactly the verified U11 application plus U12's
integration tests, documentation, and evidence. Skills order followed: checkpoint → interface → data → statistics →
briefing → smoke → checkpoint.

## 2. Multi-agent execution log (genuine; failure + resume recorded, not hidden)
- Contract pinned BEFORE dispatch (evidence/U12/contract.md): base c2fb628, baseline 1839, no src/app changes,
  ownership table, hard constraints, 10 acceptance pins. Non-overlapping file ownership:
  B = tests/test_integration_journey.py (new); A = docs/OpsRunbook.md + docs/ReleaseNotes.md + docs/Dashboard.md
  (appends/new); C = evidence/U12/evidence-index.md (read-only audit of U01–U11 evidence); MAIN = everything else
  (browser harness u12 session, integration gates, state docs) + ALL Git operations. Subagents: NO Git.
- Dispatched main + THREE concurrent subagents (the directive's U12 main+≤3; the 3rd was independently assignable —
  a read-only evidence audit touches no code and blocks nothing). This is the first 3-subagent unit (U05–U11 used ≤2).
- FAILURE (recorded honestly): all three subagents hit an API quota 429 mid-unit and stalled. The user replenished
  the quota and instructed resumption exactly where left off. Main resumed the SAME agents via SendMessage (context
  intact, no re-dispatch, no repeated work): A completed (OpsRunbook +242 lines, ReleaseNotes 402 lines new,
  Dashboard +90 lines), C completed (248-line evidence-index.md audit), B completed (995-line, 13-test integration
  journey suite). No parallel execution was simulated; the dispatch/quota/resume/completion sequence is in the task
  transcript and the agents' returned reports.
- Main's integration review: B's full suite reviewed LINE-BY-LINE (helpers imported read-only from six existing
  suites; no existing assertion touched) + independently re-run (13 passed, exit 0). A's docs reviewed; main filled
  the 5 {{U12_FULL_COUNT}} placeholders in ReleaseNotes.md with the MEASURED full-suite value (1852) — no fabricated
  number, date, or deployment status. C's audit reviewed; its two findings corrected by main (§4 below).

## 3. Integration fixes applied by main (no assertion weakened)
- ruff format: `ruff format --check` flagged 6 cosmetic line-wrap differences in B's NEW test file. Main applied
  `ruff format tests/test_integration_journey.py` — FORMATTING ONLY (no semantic/assertion change) — then re-ran the
  focused suite (13 passed, exit 0). Both initial and final states recorded in evidence/U12/ruff.txt.
- B's two hand-pin errors were self-corrected by B during implementation (strengthened, not weakened): annual
  age_steps = age_months/12 (not age_months); the Comparison merged coverage/freshness dataframe has first_observed
  (10 columns, not 9). B's cache subtlety noted: the Overview economy fetch (None, iso3, latest) shares cache-key
  dimensions with the Country per-country fetch, so BRA is already cached after the Overview leg — the new-economy
  assertion uses CHN.
- Secret-scan false positive recognized: contract.md line 45 matched the `sk-[A-Za-z0-9]{8,}` pattern via the literal
  word "task-notifications" (not a secret); standalone 32-hex check empty. Recorded, not "fixed" by deleting content.

## 4. Evidence-audit corrections (C's findings; forward fixes, history NOT rewritten)
- §5.1 — evidence/U10/previous-good-sha.txt line 2 named the rollback TARGET SHA 6154d1f (U09) in the revert command;
  corrected to U10's OWN commit 39ae4a3c49c8e4c13a84c51af17f345f7b0e3add (matching evidence/U10/post-push-receipt.txt
  line 46), with a transparent U12 correction note. The U10 annotated tag is UNMOVED; this is a forward documentation
  fix in the U12 change set, not a rewrite of U10 history.
- §5.2 — evidence/U12/rollback-rehearsal.txt wording corrected: c2fb628 is the rollback TARGET (U11), not the commit
  a U12 rollback would revert; an actual U12 rollback reverts U12's OWN commit (SHA in the post-push receipt) on a
  recovery branch, returning the tree to c2fb628. Correction note appended; the rehearsal result itself unchanged.
- U01 wording conflation (clarification, NOT a history rewrite): some U01-era entries conflate the pre-upgrade BASE
  c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b (round-3 tip, the baseline U01 locked) with U01's OWN verified commit
  b344c79d121bd0d654419a63f55a27b36ad8486f (the U01 tag / U02 rollback target). Both SHAs are correct in their own
  roles; the U12 decisions entry records the distinction. Existing U01 text is left as written (append-only history).

## 5. Rollback rehearsal (non-destructive; main tree untouched)
- Disposable DETACHED worktree /tmp/u12-rollback-rehearsal created at the previous verified checkpoint U11 c2fb628.
- Its smoke suite run INSIDE the worktree (PYTHONPATH=<worktree>/src, local docker DATABASE_URL, NEON_DATABASE_URL
  unset — cloud untouched): "MacroPulse query service smoke test passed: {'status': 'ok', 'data_mode': 'database'}",
  SMOKE_EXIT=0.
- Main working tree confirmed UNTOUCHED after the rehearsal: HEAD c2fb628, branch innovationlab-upgrade, src+app
  0-diff vs U11. Worktree removed (exit 0); `git worktree list` shows main only. VERDICT PASS
  (evidence/U12/rollback-rehearsal.txt). No rollback was performed on the main tree; an actual rollback requires a
  SEPARATELY AUTHORIZED `git revert <U12 SHA>` on a recovery branch. Never auto-revert / force-push / move tags.

## 6. Browser integration journey (main-owned harness session)
- scripts/smoke_browser.js runU12Session (8 steps / 11 sub-steps) + registry guard `< 15` → `< 16` + report flag
  u12IntegrationFlow, pre-reviewed before the run. Journey: Overview entry (six-tab order, USA cards, API ground
  truth, card reconciliation) → Comparison USA-only common-period bar reconciled to the shared value/period AND the
  independent full-pagination API → BRA three display modes (Connect All 4 bridges + note; Observed Points markers;
  Continuous Segments restored default; caption identical) → Research lab summary → Provenance USA gdp replay
  (confirmedCount 0 / unavailable + alert + heading) → AI briefing INSPECT-ONLY (Generate visible, NEVER clicked,
  empty state, briefingRequests 0) → mobile 390×844 no overflow → all tabs revisited (briefingRequests still 0).
- Result: 16/16 sessions PASS, BROWSER_SMOKE_EXIT=0 (read from the log, not the masked pipeline exit),
  u12IntegrationFlow:true, briefingGenerationTriggered:false, pageErrors=0 everywhere. u12 shared value:
  USA gdp_real_growth 2025-01-01 = 2.16138195623856 ("2.16 % per year") identical on Overview card / Comparison bar /
  API. u12TotalBriefingRequests=0, u12TotalApiRequests=0 (server-side fetch documented honestly).
- Capture review (gate 15): clean. The step5 replay panel sits below the internal-scroll fold in the viewport-only
  capture (the U08 lesson); its visual is evidenced by the SAME-RUN u10-replay-step1-cpi-unavailable.png (exclusions
  no_confirmed_release ×66, empty replay chart, Download replay CSV). No cosmetic defect; no supplementary capture
  needed beyond the same-run regression-session evidence.

## 7. Real-data reality carried into the release candidate (no fabrication)
- Dev DB: 12 indicators / 10 economies / 8126 rows, all evidence real; release_time==retrieval_time on ALL rows
  (ingestion proxy) → 0 confirmed releases, release_calendar 0 rows → replay honest UNAVAILABLE; revised_series=0;
  gdp vintages DISJOINT; no stored briefing for the smoke economies → honest empty state; `cached` label reserved /
  unemitted. These limitations are recorded in docs/ReleaseNotes.md + evidence/U12/evidence-index.md §4, not hidden.
- The enhanced presentation/replay/revision/briefing MATH is pinned on isolated synthetic fixtures + mocked providers
  (the U06/U09/U10/U11 honest-unavailable pattern); real acceptance is the honest unavailable/empty state.

## 8. Final delivery decision (after U12 acceptance)
- Stop after U12; end the upgrade sequence; await release review. Verify all remote checkpoints U01–U12, clean tree,
  start/verify the final local API (:8000) + Streamlit (:8130), OPEN the dashboard in the user's default browser
  (explicitly requested), preserve rollback points. NO merge to main, NO production deploy, original iCloud repository
  (~/Desktop/y11/macro-pulse) preserved (not deleted).
