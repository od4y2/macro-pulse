# U11 — Evidence-Linked AI Briefing — PINNED shared contract

RUN r20261215a · branch innovationlab-upgrade · starting HEAD 39ae4a3 (U10).
Strategy: main orchestrator + 2 subagents (B u11-briefing-view, A u11-briefing-text),
NON-OVERLAPPING file ownership, this contract pinned BEFORE dispatch. ONLY main
performs Git operations. "Generate briefing" is NEVER clicked during smoke; the
briefing flow is exercised only against mocked/offline providers (no paid call).

## ARCHITECTURE DECISION (locked)
U11 is a VIEW-LAYER + DASHBOARD unit (the U06-U10 pattern). The S16 briefing ENGINE
(src/macropulse/briefing/{__init__,facts,claims,prose,generate,llm,run}.py) stays
BYTE-UNCHANGED — all 117 engine tests (test_briefing.py / test_briefing_generate.py /
test_briefing_llm.py / test_api_briefing.py) pass unchanged. The whole src/macropulse/api/
layer stays 0-diff (pinned S03 schemas extra="forbid"; BriefingClaimOut wire shape
{claim_text, evidence_refs[6-field FactRefOut], validated} CANNOT grow). db/models.py
briefing tables (briefing_runs/briefing_claims) stay 0-diff (S03 schema).

The evidence-linked presentation is delivered by a NEW pure view helper
views/briefing_view.py built from the SERVED validated claims + the fetched
latest-vintage observations (the dashboard already fetches these for the briefing
visuals). It presents ONLY observations cited by VALIDATED claims (the S16
"prose derives only from validated structured inputs" discipline, preserved at the
view layer). Calculation details are computed deterministically from the cited
observations (exact Decimal(repr) arithmetic, reusing views.overview.change_display /
PERCENT_UNITS / display_value) and attached to each claim in the presentation; the
persisted claim audit already records the reproducible endpoints + 6-field identity.

## FILE OWNERSHIP (non-overlapping)
- B (u11-briefing-view): NEW src/macropulse/views/briefing_view.py + NEW
  tests/test_briefing_view.py. NO other file.
- A (u11-briefing-text): APPEND-ONLY src/macropulse/views/labels.py +
  src/macropulse/views/summary.py + NEW tests/test_briefing_text.py. NO other file.
- Main: app/dashboard.py (wiring) + NEW tests/test_briefing_lab.py (AppTest) +
  scripts/smoke_browser.js (u11 session) + integration gates + state docs + Git.

## FROZEN 0-DIFF (re-verified at the U11 checkpoint)
src/macropulse/api/ (whole layer incl. schemas.py, briefing.py);
src/macropulse/briefing/ (whole engine);
src/macropulse/db/models.py;
views/{client,fetch,charts,pairing,regression,indexing,overview,replay,revisions,
assembly,naming}.py (all existing view modules). labels.py/summary.py ADDITIONS-ONLY
(0 deletions). briefing_view.py is NEW. No __pycache__/.pyc/.env staged; .env.local
git-ignored. generate_briefing NEVER cache-wrapped; paid POST /briefing NEVER retried
(U02 pins, test_reliability.py). LLM_TIMEOUT_SECONDS < BRIEFING_TIMEOUT (test_views.py).

## views/briefing_view.py — PURE (NO streamlit/plotly import; pinned by a source-level
## test like overview/summary). Imports allowed: math, decimal, datetime,
## macropulse.briefing.claims.consecutive_periods, macropulse.briefing.prose
## (display_value, check_prose), macropulse.views.overview (PERCENT_UNITS,
## change_display, latest_observed, consecutive_prior, source_label, source_url),
## macropulse.views.naming (display_name, unit_display), macropulse.views.pairing
## (frequencies_compatible), macropulse.catalog (CATALOG). NO app code, NO I/O, NO clock.

Closed vocabularies (insertion order = presentation order):
  BRIEFING_THEMES = ("growth","labour","inflation","monetary","digital","health","other")
  THEME_LABELS = {"growth":"Growth","labour":"Labour","inflation":"Inflation",
    "monetary":"Monetary conditions","digital":"Digital inclusion",
    "health":"Health and resilience","other":"Other indicators"}
  INDICATOR_THEME = {  # all 12 catalog indicators; unknown id -> "other" (never guessed)
    "gdp_real_growth":"growth",
    "unemployment_rate":"labour","youth_unemployment_rate":"labour","neet_rate":"labour",
    "tertiary_enrollment":"labour",
    "cpi_inflation":"inflation",
    "policy_rate":"monetary",
    "internet_users_pct":"digital","mobile_subscriptions_per100":"digital",
    "account_ownership_pct":"digital","digital_payments_made_pct":"digital",
    "health_expenditure_pct_gdp":"health"}
  CONFLICT_STATUSES = ("divergent","aligned","no_compatible_window","insufficient")

Functions (signatures pinned; return shapes pinned):
  theme_for_indicator(indicator_id: str) -> str
      # INDICATOR_THEME.get(id, "other"); never raises, never guesses a theme.

  claim_calculation(prior_value: float, value: float, unit: str) -> dict
      # {"comparable": bool, "delta_display": str, "formula": str, "direction": str|None}
      # Reuses overview.change_display(value, prior_value, unit) for delta_display
      # ("+0.3 pp" for PERCENT_UNITS, "0 pp", "<0.01" honesty, non-finite ->
      # "not comparable (non-finite value)" + comparable False).
      # formula = f"{display_value(value)} - {display_value(prior_value)}" (the
      # reproduced arithmetic; ASCII " - " hyphen). direction up/down/unchanged from
      # exact Decimal(repr(value)) - Decimal(repr(prior_value)); None when non-finite.

  briefing_themes(observations: list[dict], claims: list[dict],
                  indicator_by_id: dict[str, dict]) -> list[dict]
      # claims = served BriefingClaimOut dicts {claim_text, evidence_refs, validated}.
      # Build the set of observation identities cited by VALIDATED claims only
      # (evidence_refs 6-field). Present ONLY those observations (latest_observed per
      # series). Group by theme_for_indicator. Returns ordered sections in
      # BRIEFING_THEMES order, each:
      #   {"theme": str, "label": str, "entries": [entry...], "empty_reason": str|None}
      # entry = {"indicator_id","title","period","value_display","unit","unit_display",
      #   "vintage","evidence_label","quality_grade","source_label","source_url",
      #   "calculation": dict|None, "change_reason": str|None}
      # calculation present ONLY when a validated CHANGE claim cites the series AND
      # consecutive_prior exists (one frequency step, no gap); else change_reason names
      # the absence honestly ("no consecutive prior period" / "no validated change
      # claim"). A theme with no validated entries -> entries [] + empty_reason
      # ("No validated <label> observations in this briefing." ) — never a placeholder.
      # Missingness: a series whose latest served row is NULL is named missing with its
      # reason (never zero-filled); excluded (non-real) observations never presented.

  briefing_summary(sections: list[dict], claims: list[dict]) -> str
      # A short deterministic lead (markdown, banned-phrase-free): counts of validated
      # value statements / recorded missing / rejected claims, economies + indicators
      # covered, and the theme labels with coverage. NO merit/causal/forecast/advice.
      # Must pass check_prose (test it). Preamble-first body (SUMMARY_PREAMBLE) so the
      # dashboard renders it as st.markdown (NOT st.caption — count-of-4 invariant).

  conflicting_signals(observations: list[dict], claims: list[dict],
                      indicator_by_id: dict[str, dict]) -> list[dict]
      # Cross-indicator direction comparison ONLY across COMPATIBLE time windows:
      # frequencies_compatible(freq_a, freq_b) AND the two validated change claims share
      # the same (prior_period, period) window (aligned consecutive periods). Detect
      # pairs whose directions diverge (one up, other down) -> status "divergent";
      # same direction -> "aligned". Incompatible frequencies or misaligned windows ->
      # status "no_compatible_window" (named, NEVER compared). Fewer than 2 validated
      # change claims -> "insufficient". Each result:
      #   {"indicator_a","indicator_b","label_a","label_b","period","prior_period",
      #    "direction_a","direction_b","status","note"}
      # note is DESCRIPTIVE only (passes check_prose): e.g. "Growth up (+0.3 pp) and
      # unemployment up (+0.2 pp) over the same annual window 2024-01-01 -> 2025-01-01;
      # directions align (both up)." / a divergent pair: "Growth up (+0.3 pp) and
      # unemployment down (-0.2 pp) over the same annual window ...; directions diverge
      # (one up, one down)." NO because/caused/driven by/forecast/advice/merit.
      # Deterministic order (sorted indicator pair). Empty list when nothing comparable.
      # GOVERNANCE (authoritative mapping): "divergent" = OPPOSITE directions (one up,
      # other down); "aligned" = SAME direction (both up or both down). This is the
      # purely descriptive, model-free vector reading. It deliberately does NOT encode
      # an expected economic co-movement (e.g. "growth up should bring unemployment
      # down") nor judge which direction is "good" for an indicator - that would be a
      # merit/causal interpretation banned by the S16 AI boundary and BRIEFING_CONFLICT_NOTE
      # ("descriptive; no causal claim is made"). The earlier acceptance-pin parenthetical
      # that called up+up "divergent" was an ERROR and is corrected below.

  methodology_rows(claims: list[dict], observations: list[dict]) -> list[dict]
      # One row per SERVED claim (validated AND rejected — the audit records refusals):
      #   {"claim_text","validated","indicator_id","country_iso3","period","vintage",
      #    "source_label","calculation": str|None,"rejection_reason": str|None}
      # period/vintage/source_label from evidence_refs[−1] (current endpoint);
      # calculation = claim_calculation(...)["delta_display"] + " = " + formula for a
      # change claim matched to observations, else None. rejection_reason: the served
      # wire has NO reason field (BriefingClaimOut), so for a rejected claim name
      # "rejected during validation (reason recorded in the run audit)" — NEVER invent
      # a specific reason the wire does not carry. validated rows -> rejection_reason None.

  briefing_preview(result: dict|None, overview_iso3: str) -> dict|None
      # READ-ONLY match of an EXISTING briefing in session state to the Overview economy.
      # None when result is None OR result["country_iso3"] != overview_iso3 OR not
      # verified. verified = at least one claim with validated True (a deterministic
      # fallback briefing IS verified — its claims are validated; status may be
      # "completed" or "fallback"). Returns:
      #   {"country_iso3","status","model","run_id","n_validated","n_rejected",
      #    "summary_line"}  # summary_line: a short banned-phrase-free lead.
      # NEVER triggers a request (pure function of its inputs).

  briefing_fingerprint(country_iso3: str, as_of: str|None, data_version: str) -> str
      # Deterministic context key, e.g. f"{country_iso3}|{as_of or 'latest'}|{data_version}".
  briefing_is_stale(result: dict|None, fingerprint: str) -> bool
      # True when result is not None and result.get("context_fingerprint") != fingerprint.
      # The dashboard stores context_fingerprint into the result at generation time.

## views/labels.py + summary.py — APPEND-ONLY (A). New constants (exact text pinned):
  BRIEFING_THEMATIC_NOTE — explains the thematic presentation derives only from
    validated claims, values display-rounded, full precision + provenance in the
    methodology expander and the Country table; nothing imputed/zero-filled.
  BRIEFING_METHODOLOGY_NOTE — the expandable methodology holds per-claim period/
    source/vintage/calculation, the adjudicated claims (incl. rejected), the fallback
    label and the full auditable document.
  BRIEFING_CONFLICT_NOTE — conflicting signals compare directions only across
    compatible time windows (equal frequency, aligned consecutive periods);
    incompatible windows are named, never compared; descriptive, no causal claim.
  BRIEFING_PREVIEW_NOTE — the Overview preview shows an EXISTING matching verified
    briefing only; it is read-only and makes NO generation request; press Generate
    briefing on the AI briefing tab to create one (each press is one paid generation).
  BRIEFING_STALE_NOTE — the stored briefing was invalidated because its context
    (economy / as-of / data version) changed; press Generate briefing to run the
    current context.
  All notes ASCII " - " hyphens (no em-dash in pinned literals unless matching the
  existing house style — check labels.py existing convention; prefer ASCII).
  summary.py: briefing_text_summary(...) preamble-first (SUMMARY_PREAMBLE) markdown
  body wrapping the thematic lead for the component-free fallback (U02 rule). Signature
  pinned by A's tests; main calls it. Keep SUMMARY_PREAMBLE count-of-4 invariant:
  these render as st.markdown, NEVER st.caption(SUMMARY_PREAMBLE).

## GOVERNANCE (all agents)
- Never fabricate values/citations/release dates/causal claims. Never weaken a test or
  harness assertion to pass. Synthetic fixtures isolated (evidence_label="synthetic");
  non-real evidence never presented as observed. Missingness named by reason, never
  zero-filled/interpolated. Units/dates/metadata/quality flags preserved.
- All briefing presentation text must pass check_prose (no causal/advice/forecast/merit).
- Keep observation/publication/ingestion/freshness dates distinct; never imply a
  historical release from ingestion (U10 rule carried).
- One explicit Generate action -> AT MOST ONE POST /briefing (never retried/cached).
  Overview preview + navigation make NO paid call. Invalid claims rejected; fallback
  visible; audit (validated=False persistence) preserved by the unchanged engine.

## ACCEPTANCE PINS (isolated synthetic fixtures, hand-derived; main cross-checks offline)
- Numeric claim end-to-end: gdp_real_growth 2.1 (2024-01-01) -> 2.4 (2025-01-01),
  annual, percent_per_year -> calculation delta_display "+0.3 pp", formula "2.4 - 2.1",
  direction "up"; the SAME number appears in the thematic entry, the methodology row,
  and the served claim text endpoint (reproduced arithmetic, exact Decimal).
- Conflicting signals (AUTHORITATIVE descriptive mapping: divergent = OPPOSITE
  directions, aligned = SAME direction; see the governance note in the function desc):
  growth up (+0.3 pp) & unemployment up (+0.2 pp) over the SAME annual window ->
  "aligned" (both up); growth up & unemployment down -> "divergent" (one up, one down);
  monthly vs annual -> "no_compatible_window" (named, not compared); misaligned periods
  -> "no_compatible_window"; <2 validated change claims -> "insufficient".
- Preview: a verified USA briefing matches overview USA -> preview dict; BRA overview ->
  None; a result with ZERO validated claims -> None (not verified); never a request.
- Invalidation: fingerprint USA|latest|s03-v1; result stamped USA -> not stale; overview
  switches to BRA (or as_of/data_version changes) -> stale True.
- Themes: only validated-claim observations presented; a NULL latest row named missing;
  a mocked/excluded row never presented; an unknown indicator -> "other".
- Engine unchanged: full suite stays green (1732 baseline + U11 new); the 117 engine
  tests pass byte-unchanged.

## TEST REQUIREMENTS
- B: tests/test_briefing_view.py — normal/boundary/missing/invalid for every function;
  source-level purity test (no streamlit/plotly import); check_prose on summary/conflict
  text; synthetic fixtures isolated; hand-derived calculation/conflict/preview/fingerprint
  pins; empty/None inputs safe.
- A: tests/test_briefing_text.py — the new constants exist + exact text; summary
  preamble-first; additions-only (labels/summary 0 deletions); count-of-4 caption
  invariant preserved (no new st.caption(SUMMARY_PREAMBLE)).
- Main: tests/test_briefing_lab.py — AppTest: Generate button exists; country change
  invalidates stale output; stale preview hidden; rerun; Overview preview read-only
  (request counter: navigation/preview add ZERO POST /briefing); one Generate -> one
  POST (mocked client); numeric claim end-to-end through the rendered tab; methodology
  expander present. Browser smoke u11 session: briefing tab enhanced presentation +
  methodology expander, Overview preview, NEVER click Generate (briefingUntouched),
  briefingGenerationTriggered:false.
