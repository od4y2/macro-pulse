# U16.7 · Releases and Economic Timeline — design / integration notes (sanitized)

## Role C source audit (main, read-only, complete)
See `source-audit.md`. Both isolated DBs (local :5432/macropulse, staging :5435/staging)
hold the IDENTICAL GDPC1 confirmed chain: 638 rows, all `release_time <> retrieval_time`
(CONFIRMED, DATE precision), 15 release_calendar entries. `release_calendar` official
actual_release for 2024Q1 = **2024-04-25** (matches the first confirmed release). Every
other USA series (gdp_real_growth 66, cpi_inflation 97, unemployment_rate 66) is
`confirmed = 0` → ingestion proxy → ARCHIVE-ONLY. The staging union includes the GDPC1
pilot, so the targeted browser smoke runs on **staging** (preferred). NO live provider call.

Canonical 2024Q1 three cutoffs (reused `three_timepoints`, UNCHANGED):
- before_release 2024-04-24 → unavailable (NO look-ahead; advance NOT visible)
- after_first_release 2024-04-25 → 22768.866 (advance, first confirmed)
- after_revision 2024-05-30 → 22749.846, delta −19.020 (VERIFIED)

## Parallel ownership
- Agent A owns `src/macropulse/features/releases_timeline.py` (PURE module; interface in contract.md).
- Agent B owns `tests/test_u16_7_releases_timeline.py` (independent fixtures, tol 1e-9).
- Main owns dashboard wiring + `features/__init__.py` exports + version bump + main AppTest
  (`tests/test_u16_7_timeline_ui.py`) + browser smoke u167 + role C audit + Git checkpoint.
- Reconcile A↔B after both land: run B against A, fix interface drift WITHOUT weakening assertions.

## Dashboard wiring (main; insertion points verified against current tree)
ZERO extra API requests — reuse the already-fetched `overview_obs` (Overview) and the shared
all-vintage `obs` (Provenance :3128, `vintage_mode="all"`). Preserve the preamble count-of-4
invariant: new sections embed SUMMARY_PREAMBLE in their markdown `text_summary`, NEVER a new
standalone `st.caption(SUMMARY_PREAMBLE)`. Preserve ALL existing panels.

1. **Overview latest-updates feed** — insert after the "Latest releases" panel (after :1420),
   before the briefing preview (:1422). `build_latest_updates(overview_obs, indicator_by_id,
   catalog_by_id, limit=8)`: compact "what changed" feed projecting confirmed releases + stored
   updates, each labeled (stored update ≠ publication). Wrap the dataframe in
   `st.container(key="overview-latest-updates")` (st.dataframe(key=) emits no .st-key). Keep the
   existing latest_releases_rows panel + its captions untouched.

2. **Provenance chronological timeline** — insert after the U14 section (after :3462), before the
   Database sentinel (:3464). `build_timeline(obs, indicator_by_id, catalog_by_id, economy=prov_iso3,
   indicator_id=prov_indicator, date_from/date_to/event_types filters)`. Interactive filters:
   event-type multiselect (`timeline-event-types`), date range (`timeline-date-from`/`-to`), reset
   (`timeline-reset`); economy/indicator are the current Provenance scope (shown as context, the
   function-level economy/indicator filtering is pinned by B's multi-series fixtures). Each event
   row carries type / source / date_meaning / evidence_path (link to a specific evidence view).
   Four date kinds DISTINCT columns + ordering (confirmed publication when present, else stored
   vintage; retrieval NEVER promotes to publication). Dataframe in `st.container(key="timeline-list")`.

3. **Three-cutoff replay control** — a NEW explicit selector (`timeline-cutoff-mode`:
   before_release / after_first_release / after_revision) deriving the cutoffs via `three_timepoints`
   and driving `build_replay_timeline` + `replay_at_cutoff` at the selected cutoff. Timeline + chart
   (reuse `line_chart` over `chart_traces(selected_rows)`) + export re-derive from the SAME obs+cutoff
   each rerun (history == chart == CSV, no callbacks). Excluded entries shown with reasons (reuse
   `replay_exclusions_rows` shape). Retrieval-proxy series → archive_state unavailable, never enter
   replay. Keys namespaced `timeline-*`; chart `timeline-replay-chart`, export `timeline-replay-export`.
   This is the human review path "选择同一季度三个截止日，看首次公布、修订和未发布状态".

## Browser smoke u167 (TEST EXECUTION OPTIMIZATION directive)
Session `u167-releases-timeline`, `MACROPULSE_SMOKE_ONLY=u167-releases-timeline`, staging
(Streamlit :8131 → API :8001 → staging union), desktop 1440×900 + mobile 390×844, NO_CAPTURE=1,
zero paid. REUSE the u14 helpers + pins: `selectProvenance`, `provObs("gdp_real_level_usa","USA")`,
`replayExpectation`, `readGridByHeaders`, `PINS.u14` (firstValue 22768.866 / firstDate 2024-04-25 /
revValue 22749.846 / revDate 2024-05-30 / delta −19.020), `clickTab`, `briefingUntouched`,
`visibleCaptions`. 5–8 scenarios focused on the NEW U16.7 surface (the u14 session already pins the
three-point grid + archive + release evidence):
1. GDPC1 2024Q1 three-cutoff control: before → unavailable/no look-ahead; first → 22768.866;
   revision → 22749.846 (delta −19.020), cross-checked vs release evidence + live API reference.
2. Timeline + chart + export synchronized at the selected cutoff (history == chart == CSV).
3. Chronological timeline filters (event type / date) + reset restore the full list.
4. Retrieval-proxy series (gdp_real_growth USA) → replay unavailable, excluded + reported, never plotted.
5. Overview latest-updates feed renders, stored updates labeled ≠ publication.
6. Mobile 390×844 no overflow; briefing inspect-only zero paid; no duplicate /observations fan-out.
Full navigation regression deferred to U20.

## Cloud wheel guard
NEW installed module `features/releases_timeline.py` (+ additive `features/__init__` exports) →
bump 0.1.5 → 0.1.6 (`pyproject.toml` + `src/macropulse/__init__.py`) + `requirements.txt` cache-bust;
prove packaging by building the wheel independently of the editable install. dashboard.py is app code.

## Git
UNIT=U16.7 TITLE="Releases and Economic Timeline"; PREV=a15316cbdecbfdf3a305ef935ab80180ccd804df;
tag macropulse/r20261215a/U16.7; two-block guarded procedure; verify both remote refs + 24 prior tags
unmoved + origin/main 0d2fbbe unchanged; external receipt outside the tested commit; append-only logs.

## Smoke-execution findings (2026-12-17, staging; all fixed WITHOUT weakening assertions)
1. **react-aria radio label-keyed selection (GENUINE UI bug, fixed in dashboard).** The cutoff
   radio originally used `format_func` with period-dependent labels ("Before first release
   (2024-04-24)"…). Probes proved: on FIRST mount the default option is checked (property true,
   blue border); after a period switch the labels change and react-aria shows NOTHING selected
   (all inputs `.checked === false`, grey borders) even though the server-side value persists and
   the gated output is correct. A period-keyed container remount did NOT fix it. FIX: STABLE
   option labels ("Before first release" / "After first release" / "After revision", no
   format_func); the period's three cutoff DATES render on a dedicated markdown line
   ("Cutoffs for **<period>** (UTC days, inclusive): … = <date> · …") and in the chart title.
   Verified in-browser: selection now persists visually across period switches. AppTest +
   harness updated to the stable labels; the dates line is asserted against the release-evidence
   pins (no information lost; assertions moved, not weakened).
2. **Single-point replay chart trace shape (harness expectation corrected).** A lone selected
   point renders as the analytical line trace PLUS the isolated-marker trace
   (`charts.py isolated_point_indices` — both carry the SAME point). The harness now asserts the
   UNION of non-null plotted (x, y) pairs == exactly {(period, selected_value)} — stronger than a
   trace count: no look-ahead point, no fabricated zero. Before-release stays 0 traces.
3. **Default-cutoff read made event-driven** (waitForFunction for painted labels + hydrated
   checked state) per the test-execution directive; strict equality assertions unchanged.

## Database test isolation (owner architecture-audit intervention, verified 2026-12-17)
- `tests/conftest.py` `session` fixture: DROP/CREATE **macropulse_test** only, on the server from
  `database_url()` = NEON_DATABASE_URL → DATABASE_URL → DEFAULT (`localhost:5432/macropulse`).
  With all three env vars UNSET (verified: none present in the run environment) the target is the
  disposable local docker test DB `localhost:5432/macropulse_test` — never `macropulse` (dev),
  never `staging`, never Neon. The full suite is run with
  `env -u NEON_DATABASE_URL -u DATABASE_URL -u MACROPULSE_TEST_DB_URL -u FRED_API_KEY`.
- `tests/test_u16_2_union_reconcile.py`: HARD loopback guard — `make_url(DEFAULT_DATABASE_URL).set(
  host="127.0.0.1", port=5432, …)`, asserts `u162_fix_` prefix, `!= macropulse`, host ∈
  {127.0.0.1, ::1}; immune to env overrides. DROP/CREATE/TRUNCATE only `u162_fix_<pid>_*`.
- `tests/test_u16_2_db_sentinel.py`: sqlite in pytest `tmp_path` (no Postgres).
- No test connects to a non-loopback host; NEON references in tests are `monkeypatch.delenv`
  (removal) or docstring run instructions only.
- Residual footgun (NOT fixed this unit — no refactoring per owner): conftest derives its target
  from `database_url()`, so a future run with DATABASE_URL/NEON_DATABASE_URL set would aim the
  DROP/CREATE at that remote server. Mitigation in force: explicit env unsets on every suite run.
