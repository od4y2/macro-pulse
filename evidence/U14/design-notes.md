# U14 design notes — Revision History and Replay (GDPC1 pilot)

Written 2026-12-16 after the read-first pass (prompt, plan, common contract,
skills, README/Architecture/DataGovernance/AuthoritativePlan, db/models.py,
catalog.py, ops/refresh.py, ops/release.py, ops/retry.py, pipeline/normalize.py,
connectors/fred.py, connectors/persist.py, views/replay.py, views/revisions.py,
views/fetch.py, views/naming.py, views/indexing.py, scope.py, app/dashboard.py
provenance section) and the read-only release-evidence probe
(scripts/u14_release_probe.py -> evidence/U14/probe/release-evidence.json,
15 read-only GETs, all HTTP 200, key never printed).

## Intended paths (listed FIRST per the U14 prompt)

Main agent:
- src/macropulse/catalog.py                     (+1 indicator: gdp_real_level_usa)
- src/macropulse/views/indexing.py              (+1 INDEX_EXCLUSIONS entry, new reason)
- src/macropulse/views/naming.py                (+1 SHORT_NAMES, +1 UNIT_DISPLAY)
- app/dashboard.py                              (provenance tab: U14 archive view,
                                                 release-evidence marks, three-point
                                                 comparison, conditional notes)
- tests/test_ops.py                             (plan-series count 111 -> 112, documented)
- tests/test_indexing.py                        (registry 6 -> 7 exclusions, documented)
- tests/test_u14_dashboard.py                   (new: U14 wiring tests)
- scripts/u14_release_probe.py                  (new: read-only probe, already run)
- evidence/U14/                                 (prior state, contract, probe, import
                                                 receipts, acceptance, browser, gates)
- TASKS.md STATUS.md SESSION_STATE.md docs/decisions.md docs/CoBuildLog.md (append-only)

Subagent B (historical ingestion / vintage integrity):
- src/macropulse/connectors/fred.py             (+3 read-only metadata methods ONLY;
                                                 fetch_series and its contract untouched)
- src/macropulse/db/models.py                   (+VintageImportBatch model ONLY, additive)
- alembic/versions/<new>_u14_vintage_import_batches.py  (additive CREATE TABLE)
- src/macropulse/ops/alfred_history.py          (new: guarded vintage-chain import engine + CLI)
- tests/test_u14_fred_vintages.py               (new)
- tests/test_u14_alfred_history.py              (new)

Subagent A (independent replay / revision verification):
- src/macropulse/views/vintage_archive.py       (new: pure archive-view + marks +
                                                 three-timepoint engine)
- src/macropulse/views/labels.py                (APPEND U14 section only; pinned U09/U10
                                                 constants untouched)
- tests/test_u14_vintage_archive.py             (new)
- tests/test_u14_labels.py                      (new)
- scripts/u14_acceptance.py                     (new: real-data acceptance, main runs it)

NOT touched: api/ (pinned S03 schemas, 0-diff), briefing engine (U11 frozen),
ops/refresh.py revision-diff semantics, pipeline/normalize.py contract,
views/replay.py + views/revisions.py engines (U09/U10 pinned), existing
observations/vintages (8126 rows preserved byte-identical), credentials,
production Neon, original iCloud repository.

## Probe results that pin the design (public evidence)

- GDPC1 -> release_id 53 "Gross Domestic Product" (press_release=true,
  link https://www.bea.gov/data/gdp/gross-domestic-product); exactly 1 release.
- GDPC1 membership in release 53 confirmed by paginating fred/release/series
  (found on page 8; search_text proved non-filtering - never conclude from page 1):
  title "Real Gross Domestic Product", units "Billions of Chained 2017 Dollars",
  frequency Quarterly, seasonal_adjustment "Seasonally Adjusted Annual Rate".
- Window 2023-01-01 -> 2026-12-16: 48 official release dates, 46 GDPC1 vintages;
  ALL 46 vintages fall on official release dates (0 unmapped). Two release dates
  produced no GDPC1 vintage (2023-11-17, 2024-10-02) - a release event does not
  necessarily revise every series; recorded honestly.
- 2024Q1 pilot chain (real values): first release vintage 2024-04-25 = 22768.866
  (advance estimate); 2024-05-30 = 22749.846 (second estimate, DOWNWARD -19.020);
  2025-12-23 = 23082.119; 2026-11-25 = 23115.975 (+33.856 vs 2025-12-23, the
  U13-measured revision). Two genuinely different values for the same quarter
  with source evidence: CONFIRMED.
- Default-realtime behavior: a plain (non-realtime) GDPC1 fetch returns
  realtime_start = today (2026-12-16), value 23115.975. The scheduled refresh
  therefore stores vintage = retrieval day; after the U14 import its
  revision-diff finds unchanged values and adds ZERO rows (idempotent).

## Design decisions

1. NEW indicator gdp_real_level_usa (FRED GDPC1, quarterly, USA-only,
   unit billions_chained_2017_usd_saar, seasonally_adjusted, module
   traditional-indicators, direction higher_is_better) - DISTINCT from the
   World Bank annual gdp_real_growth and from the future U15 constant-LCU
   family. Follows the policy_rate USA-only precedent exactly.
2. Confirmed event-to-vintage mapping IS achievable (46/46): a vintage whose
   date is an official release-53 date gets release_time = that publication
   DATE (midnight-UTC storage convention, DATE precision only - the provider
   calendar publishes dates, not timestamps; disclosed in notes + UI + tests).
   release_time != retrieval_time then makes the U10 replay engine treat it as
   a CONFIRMED public release automatically (no engine change). A vintage NOT
   on an official release date keeps release_time = retrieval proxy ->
   archive-only, excluded from official replay, reported. No timestamp is ever
   inferred from retrieval; no time-of-day is fabricated.
3. release_calendar (S07 table, 0 rows today): one entry per imported period
   with a confirmed FIRST release; scheduled_release = actual_release = the
   official calendar date (documented convention: the provider lists one
   official date per event; no separate announcement record is held - stated
   in notes, never claimed otherwise). Insert-if-missing, never overwrite.
4. Import path is NEW (ops/alfred_history.py), NOT the scheduled refresh:
   deliberate multi-vintage archive. Every vintage snapshot is stored
   (including same-value vintages - U14 must annotate them separately), unlike
   refresh's revision-diff. Idempotency anchor: uq_observation_identity
   (indicator_id, country_iso3, period, vintage, source_id) - re-import skips
   existing identities, counts skips, NEVER updates/deletes existing rows.
5. Scope: all 46 vintages 2023-01-01 -> 2026-11-25 with observation_start
   2023-01-01 (15 quarters 2023Q1-2026Q3, complete chains incl. before-release
   vintages for every quarter) PLUS one full-history fetch at the latest
   vintage (1947Q1 -> latest, ~304 additional periods) so the Country view has
   the complete US quarterly level series. ~950 new normalized rows, ~960 raw
   archive rows, ~15 release_calendar entries. Immutable batch record
   (VintageImportBatch) + per-point raw payload archive (persist_raw_series)
   + manifest with per-vintage counts and payload sha256.
6. Four date kinds stay separate: period (observation quarter), release_time
   (confirmed publication DATE or disclosed proxy), retrieval_time (actual
   fetch instant), vintage (ALFRED realtime_start visibility date).
   first_stored / earliest_archive_visible / confirmed_first_release are
   marked separately (views/vintage_archive.vintage_marks).
7. Archive-only mode is EXPLICITLY labeled: new pure engine
   views/vintage_archive.archive_at_cutoff selects the latest STORED vintage
   <= cutoff (ALFRED visibility) and is presented as "archive view as of
   <date>" - never a public-availability claim. Official replay (U10 engine,
   unchanged) selects by confirmed release. Both coexist in the provenance tab.
8. U09/U10 pinned constants stay verbatim (FIRST_STORED_NOTE etc. describe the
   original panel state, which is unchanged). U14 APPENDS new note constants
   and shows them conditionally when the selection carries confirmed releases.
   The dashboard comment claiming "real data carries no confirmed release
   dates" is updated to name the GDPC1 exception (explicit, documented).
9. Index registry: gdp_real_level_usa is EXCLUDED from U06 cross-country
   indexing (USA-only SAAR level; the U15 constant-LCU family owns GDP level
   indexing). New reason constant; the six pinned reasons untouched;
   tests/test_indexing.py registry assertions updated 6 -> 7 with a comment.
   tests/test_ops.py plan count 111 -> 112 (11 WB x 10 + policy_rate USA +
   gdp_real_level_usa USA). Both are explicit, documented contract extensions.
10. Safeguards before the real import (main only): behavioral local-DB identity
    check, full pg_dump recovery snapshot to /tmp (sha256 recorded, never
    committed), pre-import fingerprint of the EXISTING indicator set, dry-run
    first, per-vintage transactions, post-import fingerprint re-verification
    (existing 8126 rows byte-identical), idempotency re-run (zero new rows),
    recovery rehearsal on an ISOLATED copy (rollback_import_batch removes
    exactly the manifest-recorded rows; refuses altered data).
11. Acceptance (scripts/u14_acceptance.py, main runs after import): 2024Q1
    before release (cutoff 2024-04-24: not yet visible / after_cutoff),
    after first release (cutoff 2024-04-25: 22768.866), after revision
    (cutoff 2026-11-25: 23115.975), day-before-revision (2026-11-24 selects
    the pre-revision vintage), boundary-day inclusivity, same-value vintages
    annotated, duplicate import zero, no look-ahead, cache keys (latest vs all
    distinct), rollback rehearsal. A verified archive view alone would be
    PARTIAL - with the confirmed mapping U14 targets FULL official replay.

## Integration readiness (main-agent verification while subagents implement)

Catalog/registry extension verified safe against EVERY count pin (pure run, no DB):
- catalog.FREQUENCIES already = ("monthly","quarterly","annual"); the Germany GDP
  mirror is quarterly, so frequency="quarterly" is valid. validate_catalog() == [].
- catalog size 13; indicator_frequency/unit("gdp_real_level_usa") return
  quarterly / billions_chained_2017_usd_saar; index_eligibility -> excluded with
  the new _US_LEVEL_REASON.
- All other catalog-derived assertions are DYNAMIC and adapt: test_catalog
  (module coverage set, subset id checks, n_unverified=len(...), no-whitespace),
  test_ops (validate_catalog==[], ensure_reference_data indicators_added=len(CATALOG),
  idempotency), test_pairing (per-id frequency/unit lookups, preset fields vs
  catalog_ids superset), test_indexing (eligibility agrees with registry per id).
  The three EXACT pins were updated with documented U14 comments: test_indexing
  (7 exclusions / 6 eligible / 13 catalog), test_ops plan (112 = 11*10+2),
  test_briefing_view (13 themes, gdp_real_level_usa -> "growth").

Existing 16 browser sessions SURVIVE the GDPC1 import (verified by reading the
harness, scripts/smoke_browser.js):
- HEADLINE_INDICATORS = (gdp_real_growth, cpi_inflation, unemployment_rate,
  policy_rate) — gdp_real_level_usa is NOT headline, so the Overview latest-releases
  panel (latest_releases_rows iterates HEADLINE_INDICATORS) never includes it.
  U10 step-2 "every headline series public-availability unavailable" stays GREEN.
- U09 session assertions are indicator-scoped via provObs("cpi_inflation"/
  "gdp_real_growth","USA"): cpi stays single-vintage, gdp_real_growth stays two
  DISJOINT vintages (per-period single). The "ZERO multi-vintage" premise comment
  is globally stale post-import but the ASSERTIONS are scoped and remain valid;
  the comment will be re-scoped to name the GDPC1 exception (U14 session).
- U10 session uses cpi_inflation (release_time==retrieval_time, no confirmed) —
  stays GREEN. replayExpectation comment re-scoped likewise.
- sessionPassed() requires pageErrors==0 + a textSummaryPreamble>0 observation +
  no stException; the new U14 session calls clickTab(PROVENANCE_TAB,...,
  {checkSummary:true}) to satisfy it. results.length threshold bumped 16 -> 17.

U14 browser session plan (ONE u14-gdpc1 session, desktop default + internal mobile
step, mirroring U09/U10): select USA / "Real GDP level"; independent provObs
reference; revision explorer shows a GENUINE multi-vintage 2024Q1 chain (two
different real values, Status ok, real Revision delta — never unavailable);
new marks table (first_stored / earliest_archive_visible / confirmed_first_release
/ n_value_changes / n_same_value_transitions); three-point comparison table +
THREE_POINT_NOTE; archive-view section (own date_input) + ARCHIVE_VIEW_NOTE;
replay historical cutoff 2024-04-24 vs 2024-04-25 (no look-ahead) and 2026-11-24
vs 2026-11-25; CONFIRMED_RELEASE_NOTE / FIRST_RELEASE_MARKS_NOTE / SAME_VALUE_NOTE
conditional captions; release-evidence expander; mobile 390x844 no-overflow;
briefing inspected only (NEVER clicked). Written AFTER the dashboard wiring lands.

Dashboard wiring plan (app/dashboard.py, main-owned, deferred until A's module
exists so a rerun never imports a missing symbol):
- import block: from views.vintage_archive import archive_at_cutoff,
  archive_history_rows, vintage_marks, three_timepoints, release_evidence_rows
  (+ ArchiveResult/ThreePointComparison if needed); from views.labels import the
  5 U14 note constants + 3 caption functions (exact names confirmed from A's report).
- update the comment at lines 2127-2129 to name the GDPC1 confirmed-release exception.
- AFTER the U10 Historical replay section (after line 2220), add a U14 block:
  marks table (key provenance-vintage-marks) + conditional CONFIRMED_RELEASE_NOTE /
  FIRST_RELEASE_MARKS_NOTE; a period selectbox (key provenance-threepoint-period,
  default earliest genuine-revision period) -> three_timepoints 3-row table +
  THREE_POINT_NOTE + SAME_VALUE_NOTE when n_same_value_transitions>0; an archive-view
  subheader with its OWN date_input (key provenance-archive-cutoff) ->
  archive_at_cutoff + archive_history_rows (key provenance-archive-history) +
  ARCHIVE_VIEW_NOTE (explicitly "stored-vintage visibility, NOT confirmed public
  release"); st.expander release_evidence_rows. New column_config dicts as needed.
- tests/test_u14_dashboard.py via the dash_env/AppTest harness (test_coverage.py
  pattern), synthetic GDPC1-shaped fixtures (mocked transport, no live calls).