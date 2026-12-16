# U11 — Evidence-Linked AI Briefing — design notes and gate log

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin
(https://github.com/od4y2/macro-pulse.git, the authorized project remote).
Strategy: main orchestrator + <=2 subagents (adaptive multi-agent), non-overlapping
file ownership + a pinned shared contract before parallel work; ONLY main performs
Git operations. "Generate briefing" is NEVER clicked during smoke (no paid LLM
request); the briefing flow is exercised only against mocked/offline providers.

## Objective (U11 prompt)
Present a short auditable economic briefing on explicit request. Lead with summary,
growth, labour, inflation, monetary conditions, conflicting signals and limitations
as coverage permits; verification details in an expandable methodology section; an
Overview preview of an EXISTING MATCHING VERIFIED briefing only. Attach period,
source, vintage and calculation details to each claim; require compatible time
windows for conflicting signals; preserve deterministic fallback, validation and
audit logging; invalidate output when its context changes. Preserve units, dates,
metadata, quality flags and missingness; isolate synthetic fixtures.

## Acceptance (U11 prompt)
One explicit action triggers AT MOST ONE generation request. Invalid claims are
rejected, fallback is visible, and NO new paid call occurs on navigation. All
required tests + smoke pass. State docs updated without deleting history; local
results recorded as pending remote verification. Remote branch + annotated tag
resolve to the same tested commit. Commit "U11: Evidence Linked AI Briefing"; tag
macropulse/r20261215a/U11 message "U11 verified smoke checkpoint".

## Skills applied (in order)
checkpoint -> briefing -> data -> interface -> smoke (return to checkpoint after smoke).
- briefing: offline provider stub; resolve each factual sentence to observation IDs
  and reproduce all displayed arithmetic; reject invented values, unsupported
  direction, cross-country leakage, forecasts, causal interpretations, investment
  advice; test timeout, invalid payload, deterministic fallback; keep validated
  evidence, audit records and failure labels intact; no real data to new services.
- data: trace one displayed value through query/transform/period/release/vintage/
  provider/unit; keep observation/publication/ingestion/freshness distinct; never
  manufacture dates or imply a historical release from ingestion; compare a fixture
  to an independently calculated expectation.
- interface: first visit -> first interpretable observation; desktop 1440x900 +
  mobile 390x844; stable widget identity; reruns/selection changes for stale output;
  native accessible controls; sanitized before/after captures.
- smoke: project env + documented launch; baseline before editing; focused + full
  pytest + project smoke + running-app browser check; isolated deterministic
  fixtures + mock paid services; fresh context, wait for content, capture errors/
  failed assets, exercise the changed flow, revisit Country/Comparison/Provenance/
  AI briefing WITHOUT a paid generation; tear down owned processes; repeat after fixes.

## Baseline gates (1-3)
1. Prior-state check: PASS — U10 ACCEPTED; verified remote tag
   macropulse/r20261215a/U10 peeled == starting HEAD
   39ae4a3c49c8e4c13a84c51af17f345f7b0e3add. Branch innovationlab-upgrade; RUN
   r20261215a; REMOTE origin (authorized). U11 is the only active upgrade. Previous
   good SHA / rollback target = 39ae4a3 (U10), recorded in
   evidence/U11/previous-good-sha.txt. Tree clean except the untracked U10
   post-push receipt (staged at this U11 checkpoint).
2. Services: PASS — API :8000 /health 200; Streamlit :8130 200 (running from the
   prior unit; RESTART after any dashboard/view change).
3. Baseline suite: PASS — 1732 passed, 1 pre-existing third-party
   StarletteDeprecationWarning, 79.24s, BASELINE_EXIT=0 (evidence/U11/pytest-baseline.txt),
   carried unchanged from U10. Established BEFORE any edit.

## Governance constraints resolved before editing
- S16 briefing baseline (docs/decisions.md): prose derives ONLY from a validated
  BriefingFacts JSON contract; every statement is an atomic claim adjudicated
  against that JSON with a closed 8-reason rejection vocabulary; banned-phrase
  check (causal/advice/forecast/merit) with NO exemption; non-real evidence
  PARTITIONED OUT at facts construction; change claims only across exactly one
  frequency step (consecutive_periods); rejected claims PERSISTED validated=False
  (audit records refusals); no LLM called by default — deterministic template is
  the no-key default, briefing_runs.model="deterministic-template"; the document is
  pure (no clock reads — the run row records time).
- Architecture section 5 AI boundary: summarize validated facts, compare periods,
  describe cross-indicator context, state limitations; NEVER calculate
  source-of-truth metrics, invent causes, hide missingness, or give financial advice.
- DataGovernance: AI prose must trace to structured evidence; preserve provenance/
  retrieval/release/vintage/units/missing reasons/quality; never fabricate or
  present synthetic as observed.
- Pinned: the whole src/macropulse/api/ layer (incl. api/schemas.py extra="forbid"
  and api/briefing.py) stays 0-diff. generate_briefing is NEVER cache-wrapped (paid
  never cached); the client never retries the paid POST /briefing (U02 pins).
- Audit entities: briefing_runs + briefing_claims (db/models.py).

## Contract corrections during parallel implementation (main, pinned)
- briefing_summary composition: A's summary.briefing_text_summary(sections,
  summary_lead) PREPENDS SUMMARY_PREAMBLE exactly once and wraps the lead verbatim.
  Therefore briefing_view.briefing_summary returns the deterministic LEAD ONLY (no
  leading SUMMARY_PREAMBLE); the dashboard composes
  st.markdown(briefing_text_summary(sections, briefing_summary(sections, claims)))
  so the rendered thematic fallback carries exactly ONE preamble. The contract's
  "preamble-first body" intent is satisfied by the COMPOSED output. B confirmed.
- conflicting_signals AUTHORITATIVE mapping (governance): "divergent" = OPPOSITE
  directions (one up, other down); "aligned" = SAME direction (both up or both down).
  The contract's function desc said this, but the acceptance-pin parenthetical
  erroneously called growth-up + unemployment-up "divergent". That alternative
  encodes an EXPECTED economic co-movement ("growth up should bring unemployment
  down") and judges which direction is "good" per indicator - a merit/causal
  interpretation BANNED by the S16 AI boundary and BRIEFING_CONFLICT_NOTE
  ("descriptive; no causal claim is made"). The literal direction-vector reading is
  the only model-free, descriptive choice. CORRECTED evidence/U11/contract.md (note
  example + acceptance pin): up+up -> "aligned", up+down -> "divergent", monthly vs
  annual / misaligned periods -> "no_compatible_window", <2 validated change claims ->
  "insufficient". B implements + pins the corrected mapping; main's offline
  cross-check uses it. Subagent B surfaced the contradiction before finalizing
  (contract-first parallelism working as intended).

## Parallel implementation (main + 2 subagents, non-overlapping ownership)
Pinned shared contract evidence/U11/contract.md BEFORE dispatch. ONLY main performed
Git operations; subagents performed none.
- Subagent B "u11-briefing-view": NEW pure src/macropulse/views/briefing_view.py
  (639 lines; no streamlit/plotly import, source-pinned) + NEW tests/test_briefing_view.py
  (64 tests). Owns briefing_view.py + test_briefing_view.py only. Functions:
  theme_for_indicator, claim_calculation (exact Decimal(repr) subtraction, pp suffix
  for the closed percent family, non-finite -> not comparable), briefing_themes
  (presents ONLY evidence_label=="real" AND cited-by-VALIDATED; latest_observed;
  NULL -> "missing (reason)"; calculation only across one consecutive frequency step),
  briefing_summary (LEAD ONLY, no preamble), conflicting_signals (CORRECTED mapping),
  methodology_rows (rejected reason honest generic, never invented), briefing_preview
  (None on None/mismatch/zero-validated), briefing_fingerprint / briefing_is_stale.
- Subagent A "u11-briefing-text": APPEND views/labels.py (5 BRIEFING_* constants,
  39/0 additions-only) + APPEND views/summary.py (briefing_text_summary, 59/0
  additions-only) + NEW tests/test_briefing_text.py (25 tests). Owns labels.py /
  summary.py appends + test_briefing_text.py only. briefing_text_summary PREPENDS
  SUMMARY_PREAMBLE exactly once, wraps the lead verbatim, per-theme bullets, closes
  BRIEFING_THEMATIC_NOTE.
- Main: app/dashboard.py wiring (briefing tab restructure: thematic summary FIRST as
  st.markdown, theme/conflict/methodology tables, methodology expander, stale warning,
  context fingerprint stamp at generation; Overview read-only preview) + NEW
  tests/test_briefing_lab.py (18 AppTest wiring tests, mocked provider) + the u11
  browser session + integration gates + state docs + Git.
- Main reviewed BOTH full diffs line-by-line before integration (the U05-U10
  capture-review lesson): both REVIEW PASS. Main's fresh-interpreter offline
  cross-check of EVERY acceptance pin (evidence/U11/synthetic-engine-pins.txt,
  /tmp/u11_crosscheck.py hand-derived fixtures NOT importing B's test code):
  TOTAL PASSES=68 TOTAL FAILS=0. Engine (src/macropulse/briefing/) BYTE-UNCHANGED:
  its 140 tests (test_briefing.py / test_briefing_generate.py / test_briefing_llm.py /
  test_api_briefing.py) green unchanged.

## Dashboard wiring decision: briefing economy defaults to USA (main)
The briefing selectbox (key briefing-country) previously defaulted to the FIRST
registered economy (BRA). The Overview economy selector defaults to USA (the headline
economy the catalog covers for all four cards). With a BRA briefing default, a generated
USA briefing (the mocked acceptance fixture) would never match the USA Overview preview,
and the stale-warning/preview-match flow could not be exercised coherently by default.
Main mirrored the Overview's `index=(...index("USA") if "USA" in country_labels else 0)`
so the briefing economy defaults to USA when registered (else first registered). No test
pinned the prior BRA default; this is a wiring coherence choice, recorded here. The
AppTest lab (test_briefing_lab.py) and the browser u11 session both assert the USA default.

## Integration gates (4-17, measured)
4. Focused U11 + engine: PASS — 247 passed (107 NEW: B64 + A25 + main18; + 140 engine
   byte-unchanged), 1 pre-existing third-party StarletteDeprecationWarning, 17.61s, exit 0.
5. Full suite: PASS — 1839 passed (1732 U10 baseline + 107 NEW), 1 pre-existing
   third-party StarletteDeprecationWarning, 90.87s, exit 0.
6. Smoke module: PASS — python -m macropulse.smoke exit 0,
   {'status':'ok','data_mode':'database'} (evidence/U11/smoke-module.txt). DB env loaded
   inline from git-ignored .env.local (DATABASE_URL/NEON_DATABASE_URL only); values
   never printed; no paid LLM call (GET /health only).
7. Scoped ruff: PASS — ruff check clean on the 7 changed/new Python files
   (dashboard.py, labels.py, summary.py, briefing_view.py, test_briefing_lab.py,
   test_briefing_text.py, test_briefing_view.py), exit 0.
8. 0-diff pins: PASS — git diff empty for the whole src/macropulse/api/ layer (incl.
   schemas.py extra="forbid" + briefing.py), src/macropulse/briefing/ engine,
   db/models.py, and the frozen views pairing.py (U07) / regression.py (U08) /
   indexing.py (U06) / charts.py / fetch.py / client.py / overview.py. labels.py /
   summary.py additions-only (39/0, 59/0).
9. Secret scan: PASS — no connection strings / API keys / PEM / literal secret
   assignments in any U11 file; .env.local git-ignored, NOT staged; "Generate briefing"
   NEVER clicked (no paid LLM request).
10-17. (covered by 4-9 + the browser gate 18 below; per-unit gate numbering follows
   the U10 23-gate receipt in test-results.md).
