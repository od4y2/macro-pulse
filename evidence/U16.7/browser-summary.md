# U16.7 · Releases and Economic Timeline — targeted browser smoke (staging)

- Session: `u167-releases-timeline` (ONLY), harness `scripts/smoke_browser.js`, node v24.18.0.
- Environment: Streamlit :8131 → API :8001 → staging union (:5435/staging), preferred integrated
  staging per the test-execution directive. Desktop 1440×900 + mobile 390×844. NO_CAPTURE=1
  (no screenshots / videos / traces). Zero paid calls; AI briefing inspect-only (button visible,
  NOT clicked). Pins: `evidence/U16.2/staging-pins.json` (u14 release-evidence pins).
- Result: **PASS** — steps=11, elapsed≈75.5s, consoleErrors=0, pageErrors=0, failedRequests=0,
  text-summary preamble present, no stException. Report: `smoke-report.json`; raw run log untracked.
- Full navigation regression deferred to U20 (documented per directive).

## Scenarios and independently-derived expectations (all matched)

1. **Overview latest-updates feed** — ariaRowCount 9 (8 rows + header); every painted row matched
   the independent full-pagination USA latest-vintage reference (3197 rows) by period+vintage+value
   (tol 1e-9); recency == maxRecency 2026-12-16; all 8 rows "Policy rate (international)"
   stored_update (0 confirmed — GDPC1 recency 2026-11-25 is older); publication "unavailable (no
   confirmed release date)"; availability "unavailable"; source + "Provenance →" evidence path on
   every row; component-free "latest update(s)" summary present.
2. **GDPC1 chronological timeline** — independent event count 653 (638 confirmed snapshots + 15
   revisions; snapshot identities unique precondition verified) == ariaRowCount 654. Painted rows:
   closed type vocabulary, NO stored_update, four date kinds DISTINCT (period ≠ publication;
   vintage == publication for confirmed; single retrieval stamp 2026-12-16; publication ≠ retrieval
   date), Order ok|uncertain, Confirmation confirmed, revision Delta finite, evidence paths present.
3. **Three-cutoff replay (2024Q1)** — radio options exactly the stable labels; dates line
   "Cutoffs for 2024-01-01 … Before first release = 2024-04-24 · After first release = 2024-04-25 ·
   After revision = 2024-05-30" (day-before derived from the release-evidence pin). Default
   before_release: metrics unavailable / not yet public / unavailable; history after_cutoff with
   named missing (never zero-filled); chart 0 traces; exclusions reported with reasons.
   after_first_release: 22768.866 public, revision still gated; history ok + confirmed 2024-04-25;
   chart plots exactly {(2024-01-01, 22768.866)}. after_revision: 22768.866 / 22749.846 / −19.020;
   history ok + confirmed 2024-05-30; chart == history; NO exclusions container; CSV download
   filename macropulse-timeline-replay-gdp_real_level_usa-USA-2024-01-01.csv, REPLAY_CSV_HEADER,
   row period/cutoff/value/status identical to the history (history == chart == CSV).
4. **Filters + reset** — event-type filter to stored_update → "0 timeline event(s)", column-less
   empty grid; Reset restores ariaRowCount 654; **0 extra API requests** across replay + filter
   (cache-neutral; all data server-side).
5. **Retrieval-proxy series (Real GDP growth)** — 66 stored_update events (ariaRowCount 67),
   0 confirmed, 0 multi-vintage; every painted row stored_update / missing / unavailable; NO cutoff
   radio; honest "No multi-vintage period" note. Never enters historical replay.
6. **Mobile + critical journeys** — 390×844 timeline grid readable, no overflow, no stException;
   desktop restored; Country / Comparison / Research / Overview / AI briefing revisited with
   text-summary checks; briefing untouched (no generation).

## Fixes made during execution (no assertion weakened)

- Cutoff radio: stable labels + dedicated dates line (react-aria loses visual selection when
  option labels change across reruns — genuine UI bug fixed in dashboard.py; see design-notes).
- Single-point chart assertion: union of plotted (x,y) pairs == {(period, selected value)}
  (line + isolated-marker traces carry the same point); stronger than a trace count.
- Default-cutoff read: event-driven waitForFunction (directive), strict equality unchanged.