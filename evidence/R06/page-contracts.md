# R06 · Dashboard Decomposition — page contracts & acceptance evidence

UNIT=R06 · RUN=refactor-20261217 · BRANCH=codex/macropulse-refactor-20261217
PREV=aef629474002621e378f0b048ba5ec372104ded0 (R05.1, independently re-verified)
Audit owner: A2 (dashboard orchestration) + directly related page-state risk (§9.4).
Remote verification: **PENDING** (this file written pre-commit; branch/tag remote
checks recorded in the private receipt after the checkpoint).

## 1. Goal & scope

Converge `app/dashboard.py` into entry + shared context + navigation + page
dispatch; six pages fully usable; existing UI / data semantics / interactions
preserved. Acceptance by responsibility, no hard line-count target. Scope limited
to A2 + the §9.4 briefing-validity page-state risk; no re-scoring, no full-repo
scan, no provider/test/DB-migration work (those belong to R07/R08/R09).

## 2. Before / after metrics

| Metric | PREV (R05.1) | R06 candidate |
|---|---|---|
| `app/dashboard.py` lines | 4289 | 425 |
| Entry responsibilities | imports, chrome, sidebar, shared maps, table configs, ALL six page bodies, profile helpers, research-case renderer, fitting/assembly calls, footer | imports, chrome, sidebar, shared context/maps, navigation, six-way dispatch, footer ONLY |
| Page bodies in entry | 6 (Overview/Country/Comparison/Research/Provenance/Briefing) | 0 |
| Fitting / assembly logic in entry | present (research case, profile, comparison) | 0 (moved to renderers, reusing features/views/analysis) |

New UI package (`src/macropulse/ui/`), explicit keyword-only dependencies whose
names mirror the entry globals they bind (uppercase preserved); bodies migrated
VERBATIM by a script reading pristine `git show HEAD:app/dashboard.py` (zero
transcription):

| Module | Lines | Responsibility |
|---|---|---|
| `ui/__init__.py` | 4 | package marker |
| `ui/state.py` | 92 | pure display-mode init/sync callbacks + §9.4 shared briefing validity (`briefing_context_key`, `briefing_is_current`) |
| `ui/navigation.py` | 17 | `TAB_LABELS` — six tab names in pinned order |
| `ui/renderers/__init__.py` | 350 | shared helpers (`with_badges`, `_clear_read_cache`, `_note_export_revision(export_key, revision)`, `_render_revision_conflict`, `_render_query_failure(exc, retry_key, api_url)`) + 19 display-only table column configs |
| `ui/renderers/provenance.py` | 763 | Provenance page (vintage table, revision explorer, historical replay, confirmed releases/archive, U16.7 economic timeline, service diagnostic) |
| `ui/renderers/briefing.py` | 365 | AI briefing page (generation, staleness, thematic evidence, conflicts, highlights, trends, methodology) |
| `ui/renderers/country.py` | 552 | Country view + nested profile helpers (`_render_profile_card`, `_render_profile_comparison`, `_render_country_profile`) |
| `ui/renderers/comparison.py` | 844 | Comparison view + module-level `_matrix_columns` |
| `ui/renderers/research.py` | 613 | Research lab (`code_sha_fn` callable passed from entry) |
| `ui/renderers/overview.py` | 893 | Overview + nested `_render_research_case` (U16.5 inline cases) + briefing preview |
| `tests/test_r06_page_contracts.py` | 366 | 6 regression tests (5 Agent-B gap-fill + 1 main §9.4) |

`_code_sha` KEPT in the entry (its `Path(__file__).resolve().parent.parent` repo
anchor must stay at `app/`), passed to `render_research` as `code_sha_fn`. No
reverse import of the entry, no `app/pages` auto-discovery, no god-context, no
plugin framework. Shared helpers take run context explicitly (revision / api_url)
instead of reading entry globals.

### Residual coupling (recorded, not introduced by R06)
- `PROFILE_REGISTRY = build_default_profile_registry()` remains defined in the
  entry but is consumed via the Country renderer's own `CountryProfileAdapter()`
  + `build_country_profile` (defined-but-unused in PREV too; preserved verbatim,
  out of R06 scope to remove pre-existing dead code).
- Each renderer carries its own trimmed import header (ruff F401 removed unused
  imports); total UI-package lines exceed the original entry because of per-module
  headers/docstrings/signatures — the entry itself dropped 90%, which is the A2 goal.
- Renderers reuse `features` / `views` / `analysis` unchanged; no API/schema/cache
  isolation/pagination/provider-interface/billing-protection change.

## 3. Six-page contract table (invariant → coverage)

| Page | Invariant contracts preserved | Existing coverage (reused) | New R06 coverage |
|---|---|---|---|
| Overview | economy selectbox USA default; 2×2 cards + dates above fold; sparkline; ten-year trends; heatmaps; latest releases/updates; read-only briefing preview; U16.5 inline cases (only active case fetches, namespaced keys, reset isolation); SUMMARY_PREAMBLE count-of-4 | test_overview, test_u16_dashboard, test_u16_7_timeline_ui, test_replay_lab; smoke u163-overview-layout, u165-research-cases | case-reset isolation; overview-scoped revision conflict; §9.4 preview isolation |
| Country view | profile five sections; atomic USA/CHN/BRA no-leak; non-US rate unavailable named; survey wave prior; peer handoff; comparison preseed; cross-currency refused; table reconciled to full precision | test_u16_6_profile_ui, test_u16_6_country_profile, test_coverage, test_indexed_views; smoke u166-country-profiles | — (equivalent coverage reused) |
| Comparison view | empty-intersection recovery; partial-support caption; ten-country horizontal legend; common-period bar API parity; display-toggle zero extra fetch; mobile no overflow | test_comparison_views, test_u16_4_comparison_behavior; smoke u164-chart-comparison | — |
| Research lab | unified computation (result.computation); manifest export; lag/base/cutoff controls; sample identity no leakage; CSV/sample_id/run_id/manifest rules; code_sha | test_research_lab, test_regression_lab, test_r05_research_parity; smoke u165-research-cases | — |
| Provenance view | full-vintage collapsed; revision explorer; historical replay; confirmed releases/archive; U16.7 four date kinds + three-cutoff replay + stable cutoff labels + filter/reset; service diagnostic click-gated | test_u14_dashboard, test_replay_lab, test_revision_lab, test_u16_7_timeline_ui, test_u16_7_releases_timeline; smoke u167-releases-timeline | — |
| AI briefing | one explicit Generate → one POST; navigation/rerun zero paid; country/as-of invalidation; deterministic fallback verified; synthetic-cited never presented; tile-fetch failure still serves verified doc; thematic/conflict/methodology audit | test_briefing_lab, test_integration_journey; smoke (briefing inspected only, never clicked) | tile-fetch failure degradation; §9.4 revision-bump isolation |
| Cross-cutting | entry path; six names/order; widget keys; defaults; callback timing; session_state namespaces; navigation; downloads; diagnostics; text fallbacks; display-mode sync; R04 conflict recovery (panel st.stop / overview scoped / case namespaced) | test_display_modes, test_reliability, test_r04_snapshot; smoke cold-1, warm-switch, u16-dashboard-ux, asset-block | panel/overview/case revision-conflict UI |

## 4. §9.4 briefing-validity risk — reproduced, fixed, regression-pinned

**Risk.** `DATA_VERSION` is a STATIC schema label (`"s03-v1"`, views/fetch.py:78).
`briefing_fingerprint(country, as_of, data_version)` = `country|as_of|DATA_VERSION`
binds neither the dataset revision nor the service identity. The generation API
(`BriefingGenerateOut`) returns NO server-side snapshot/revision on the wire.

**Offline reproduction (pre-fix, log r06_94_repro).** Generate a USA briefing under
revision R1; bump the service to R2; a plain rerun re-acquires R2 (the entry reads
`/dataset-revision` every run) so charts advance to R2 while the stored briefing
was generated under R1. Result: `_warning_text` EMPTY — the old R1 briefing is
still presented as current (Overview "Briefing preview" + "Thematic evidence"
present) beside R2 charts. **Cross-version mixing CONFIRMED.**

**Fix (UI layer only, no API extension).** `ui/state.py`:
- `briefing_context_key(api_url, country, as_of_iso, data_version, revision)` binds
  all five; an unpinned legacy service uses a stable `unpinned` token.
- `briefing_is_current(result, …)` = NOT `briefing_is_stale(legacy fingerprint)`
  AND `result["ui_context_key"] == briefing_context_key(current…)`. A result with
  no `ui_context_key` cannot confirm its snapshot → treated as stale (isolate).
- At generation the briefing stamps `ui_context_key` with the CLIENT-OBSERVED
  revision (NOT a claim that server-side evidence is pinned).
- The Briefing tab staleness branch AND the Overview preview share this ONE
  judgment. Same context keeps reusing; a revision/service change isolates the old
  text (existing `BRIEFING_STALE_NOTE`, unchanged pinned label) on both surfaces.
  No automatic paid retry; the deterministic text fallback is preserved.

**Regression (log r06_94_fix).** `test_r06_briefing_revision_bump_isolates_old_text_no_paid_retry`:
same-context rerun reuses (POST count stays 1); R1→R2 isolates (stale note in both
warning + caption, no preview, no thematic content, POST count stays 1).

## 5. Failure & repair ledger (max 2 repairs per cause, new evidence each)

1. **Cached-renderer early binding (FIXED, 1 repair).** 7 briefing tests
   `KeyError: 'briefing'` + 1 numeric failure post-decomposition. Cause: renderers
   cached in `sys.modules` early-bind `from …client import QueryServiceClient`,
   bypassing `dash_env`'s per-test `monkeypatch.setattr(client_mod/fetch_mod,
   "QueryServiceClient", MockClient)` (the PREV entry re-executed fresh each
   AppTest run, re-binding its import). Fix: late-bound module reference
   `from macropulse.views import client as _views_client;
   _views_client.QueryServiceClient(API_URL)` in briefing.py (generate_briefing) +
   provenance.py (diagnostics). This PRESERVES the monkeypatch seam and is
   identical in production — NOT a test weakening. Re-run: briefing_lab 18 passed.

## 6. Gate results (final candidate)

| Gate | Result |
|---|---|
| ruff check + format (all changed Python) | All checks passed (F821 zero; 1223 unused imports auto-trimmed during migration; import-sort I001 fixed). No JS changed → no node --check. |
| Full pytest (ONE protected run, log r06_full) | **3304 passed, 1 warning, 0 failed, 0 skipped, 0 xfail; exit 0; 235.32s.** Collection 3298 (R05.1) → 3304 (+6: 5 Agent-B gap tests + 1 §9.4 regression). The single warning is the pre-existing third-party StarletteDeprecationWarning (fastapi/testclient.py), unrelated to R06. No test deleted/weakened; no new skip/xfail. |
| Dev offline nodes (merged, pre-final) | u14_dashboard 5; briefing_lab 18 (post-fix); r06_page_contracts 5 (Agent B); 21 dashboard files merged 855 passed exit 0 (160.6s); §9.4 fix contracts+briefing+overview 70 passed exit 0. |
| CLI smoke (run_cli_smoke) | exit 0; import identity worktree; `{'status':'ok','data_mode':'database'}` (read-only). |
| DB provisioning (r06_clone_staging) | cluster_identity 13/13 PASS; disposable clone `mp_refactor_20261217_r06smoke` created on guarded :5439; alembic head c3d4e5f6a7b8 UNCHANGED; 13 tables / 56831 rows copied READ-ONLY from staging (:5435 never migrated/written); all count_match PASS; generation 49809 advanced; namespace mp_refactor_20261217_r06smoke.863514. |
| Services (start_r06_services) | R06_IMPORT_IDENTITY_OK (ui package + six renderers from worktree, canonical TAB_LABELS, shared briefing validity, late-bound client seam, no reverse entry import, entry dispatches, PIN_HEADER unchanged). API :8002 pid 84310 / dash :8132 pid 84311, cwd=worktree, paid env stripped. /health ok/database; /dataset-revision = clone namespace:49809. Pre-existing :8000/:8001 (original repo) untouched. |
| Browser smoke (NINE scenarios, NO_CAPTURE=1, log r06_browser) | **exit 0; sessions_reported 9 == requested 9; top-level passed True; 391.45s.** Scenarios: cold-1, warm-switch, u163-overview-layout, u164-chart-comparison, u165-research-cases, u166-country-profiles, u16-dashboard-ux, asset-block, u167-releases-timeline. Desktop 1440×900 + mobile 390×844; 1366×768 layout gap covered (u16-dashboard-ux). Six tabs (entryTab Overview + five). pinsFile evidence/U16.2/staging-pins.json. **briefingGenerationTriggered False (ZERO paid).** coldLoads 1, warmCountrySwitch True, chartAssetIsolation true. Console/page/request errors clean on all sessions EXCEPT asset-block, whose 27 consoleErrors + 1 failedRequest are the INTENTIONALLY blocked Plotly bundle (native fallback survives — the scenario's assertion). No screenshots/video/trace. |

## 7. Lightweight acceptance (§13, one pass)

- Entry no longer carries page bodies or fitting logic (425 lines: imports, chrome,
  sidebar, shared context/maps, navigation, six-way dispatch, footer). ✓
- No lost pages (six tabs via TAB_LABELS, all six renderers dispatched in original
  source order). ✓
- No key drift (bodies verbatim; widget keys/defaults/session_state namespaces
  unchanged; full suite + browser green). ✓
- No duplicate actions (briefing zero-paid rerun tests; browser
  briefingGenerationTriggered False; display-toggle/case-reset zero extra fetch). ✓
- No cross-version mixing (§9.4 shared validity + regression). ✓
- No regression-protection weakening (3304 = 3298 + 6; zero skips/xfail; U16.7
  releases_timeline regression suite intact; SUMMARY_PREAMBLE count-of-4 held). ✓
- Zero paid requests (paid env stripped in services; browser never clicks Generate;
  mocked offline POST only in tests). ✓

## 8. Timing (wall-clock vs agent-cumulative)

- Night run start 2026-12-17T16:24:58Z; R06 preflight PASS ~16:30Z.
- R06 candidate gates complete ~2026-12-17T17:14Z (UTC; local date rolled to
  2026-12-18 during the run). R06 wall-clock ≈ 49 min to this point (checkpoint
  timing finalized in the receipt).
- Full pytest 235.32s; browser smoke 391.45s; merged dev nodes 160.6s; clone +
  services + CLI ≈ 90s.
- Agent B (test gap-fill, parallel): ~793s wall, 47672 tokens, 85 tool uses.
  Main critical path ran concurrently with Agent B (no duplicate scans/tests).
- Token usage (main): no precise reading available → reported as unknown.

## 9. Residual risks / uncovered

- `PROFILE_REGISTRY` defined-but-unused in the entry (pre-existing; preserved).
- The §9.4 binding uses the CLIENT-OBSERVED revision at generation; the generation
  API still returns no server-side snapshot, so server-side evidence pinning is
  NOT claimed (unchanged wire contract; a future API extension is out of R06 scope).
- `BRIEFING_STALE_NOTE` text lists "(economy / as-of date / data version)" and is
  reused unchanged for revision/service invalidation (pinned label outside the R06
  write whitelist); the note's "its context changed" remains accurate.
- Browser asset-block consoleErrors are intentional (blocked Plotly bundle); not a
  defect. All other sessions error-free.
- Independent re-verification (Codex) still required; this is the executing agent's
  own acceptance, not an independent audit.

## 10. Suggested Codex spot-checks

- Entry dispatch order + TAB_LABELS == pinned six names/order; widget-key drift.
- §9.4: revision-bump isolation on BOTH surfaces; same-context reuse; zero auto
  paid retry; legacy unpinned reuse; absent ui_context_key → isolate.
- Late-bound `_views_client.QueryServiceClient` seam in briefing/provenance.
- U16.7 four date kinds / three-cutoff replay / stable labels / filter-reset intact.
- Full-suite collection delta (+6) and zero new skips/xfail.
- Disposable-clone isolation (staging never written; head unchanged; paid disabled).
