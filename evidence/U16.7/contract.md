# U16.7 · Releases and Economic Timeline — design contract (sanitized)

## Prior state (verified)
- HEAD == origin/innovationlab-upgrade == macropulse/r20261215a/U16.6 peeled ==
  a15316cbdecbfdf3a305ef935ab80180ccd804df. Baseline U16 9f9482a is an ancestor.
- 24 tags unmoved (U01..U16.6); origin/main 0d2fbbe unchanged. No existing U16.7 work
  (no tag, no evidence, no releases_timeline refs). Last human-accepted recovery target 2be1493 (U16.3).
- Both APIs ok/database (local :8000, staging :8001). Tracked tree clean.

## Objective
Show what changed, when it became public and which observations were revised. Add a compact
latest-updates section (Overview) + a chronological, filterable economic timeline with a
three-cutoff replay control (Provenance drill-down). Every displayed event has a type, source,
date meaning and evidence path; confirmed revisions visible; NO look-ahead. Allowed changes:
Overview updates, timeline, Provenance drill-down. NO new scheduled provider calls.

## REUSE UNCHANGED (pinned by tests; U14 contract forbids re-deriving)
- views/replay.py: confirmed_release_index:186 (confirmed ONLY when release_time != retrieval_time
  as UTC instants; equal-even-different-offsets = proxy → absent; duplicate identity → latest
  confirmed wins, order-independent), replay_at_cutoff:320 (available iff release.UTC.date() <=
  cutoff, DAY-INCLUSIVE; winner max by (confirmed_release_dt, vintage, retrieval_time); cutoff=None
  → latest; archive_state unavailable iff confirmed_release_count==0), latest_releases_rows:505,
  replay_history_rows:401, replay_exclusions_rows:439, replay_export_csv:460. REPLAY_STATUSES:67.
- views/revisions.py: build_revision_chains:145 (RevisionChain per country/indicator/unit/period;
  first_stored = earliest STORED, NOT confirmed first release; delta exact Decimal(repr) latest−first
  via overview._diff; single_vintage → delta None never zero; identical repeats → ok delta 0.0;
  timestamp_conflict FLAGGED never reordered), revision_delta_display:218, vintage_coverage:346,
  no_multivintage_message:374.
- views/vintage_archive.py: vintage_marks:399 (first_stored vs confirmed_first_release DISTINCT
  fields; proxy → confirmed_first_release None), three_timepoints:474 (ALREADY computes the three
  cutoffs: before_cutoff = first_release−1day, first_release, revision_cutoff = first LATER confirmed
  release with DIFFERENT value else latest confirmed, None when <2; every verdict = replay_at_cutoff;
  verified iff both releases exist AND delta not None), release_evidence_rows:595 (precision="date",
  proxy rows never appear), archive_at_cutoff:300 (latest STORED vintage ≤ cutoff; archive visibility
  NOT public availability). _THREE_TIMEPOINTS:75 = ("before_release","after_first_release","after_revision").
- views/overview.py: source_url:84, source_label:93, _diff:133, change_display:140,
  HEADLINE_INDICATORS:44, PERCENT_UNITS:55. views/naming.py: display_name, unit_display, option_label.
- views/assembly.py: chart_traces:132, provenance_rows:74. views/charts.py: line_chart:112,
  revision_bar:786. views/annotations.py: assert_no_causal_wording:49, episodes_in_range:63,
  episode_overlays:73 (sourced MACRO_EPISODES event bands; NO holidays registry exists — never invent).
- features/result.py:32 FeatureResult(feature_id, values, text_summary, units, provenance, dates,
  warnings, exclusions, parameters). features/registry.py:32 KNOWN_CAPABILITIES (closed). The
  research_cases.build_vintage_result:693 cutoff gate (793–807) is the no-look-ahead builder template.
- views/fetch.py: fetch_observations(api_url, indicator_id, country_iso3, *, vintage_mode="all")
  is a DISTINCT cache-key dimension; the Provenance tab already fetches ALL vintages once (:3128).

## Data reality (source audit, role C — main)
Confirmed official release dates exist ONLY for gdp_real_level_usa (GDPC1 pilot: 15 release_calendar
entries 2023Q1..2026Q3, 638 rows; evidence/U14/import-receipt.txt). Every OTHER series is
release_time == retrieval_time → ingestion proxy → archive-only (honest "unavailable" is the expected
real-data state). NO release-calendar API endpoint (S03 api/ 0-diff pinned). Confirmed releases are
DATE precision (midnight UTC); cutoffs UTC days INCLUSIVE. The browser smoke uses a real GDPC1
quarter (gdp_real_level_usa) at the three cutoffs; retrieval-proxy series must NOT enter replay.

## NEW pure module (Agent A owns the file) — src/macropulse/features/releases_timeline.py
PURE: no streamlit/plotly/DB import at import (fresh-subprocess pinned). Mirrors research_cases.py /
country_profile.py. Reuses the engines above UNCHANGED; shapes the envelope, never re-derives a value.
- KNOWN_TIMELINE_CAPABILITIES = frozenset({"chronological_list","latest_updates","three_cutoff_replay",
  "evidence_link","as_of_alignment","filter_reset"}).
- @dataclass(frozen=True) TimelineEvent: event_id, event_type ("confirmed_release"|"revision"|
  "stored_update"|"contextual_event"), economy, indicator_id, indicator_title, observation_period,
  confirmed_publication: str|None (UTC ISO DATE; None when proxy/missing), stored_vintage: str (ISO date),
  retrieval_time: str|None (ISO), source_system, source_code, source_url: str|None, evidence_path: str
  (link to a SPECIFIC evidence view, e.g. "Provenance → Release evidence (period, vintage)"),
  value: float|None (RAW exact), delta: float|None (exact, consistent unit/precision), unit,
  precision="date", timezone="UTC", date_meaning: str (human label distinguishing the four date kinds),
  uncertain_order: bool (from timestamp_conflict), missing_confirmation: bool (proxy/None confirmed),
  evidence_label (verbatim, never laundered).
- build_timeline(observations, indicator_by_id, catalog_by_id=None, *, economy=None, indicator_id=None,
  date_from=None, date_to=None, event_types=None, confirmed_releases=None) -> FeatureResult:
  chronological list filterable by economy/indicator/date/event_type; merge confirmed releases +
  revisions + stored updates (stored_update labeled "stored update", NEVER publication); display-level
  dedup of repeated ingestion (reuse replay._release_key identity + latest-wins); keep observation
  period / confirmed publication / stored vintage / retrieval time DISTINCT in display AND ordering
  (order by confirmed publication when present, else stored vintage; retrieval NEVER promotes an event
  to a publication); mark uncertain_order / source timezone / missing_confirmation; each entry carries
  type/source/date_meaning/evidence_path. Contextual events from MACRO_EPISODES only where sourced,
  non-causal (assert_no_causal_wording). values = event rows; warnings name proxy/unavailable;
  exclusions name filtered-out / unsupported; parameters carries the canonical filter request.
- build_latest_updates(observations, indicator_by_id, catalog_by_id=None, *, limit=8) -> FeatureResult:
  compact Overview latest-updates feed projecting vintage_marks / latest_releases_rows + stored updates;
  never ingestion-as-publication; confirmed vs stored distinguished.
- build_replay_timeline(observations, indicator_by_id, *, country_iso3, indicator_id, unit, period,
  cutoff=None, confirmed_releases=None) -> FeatureResult: three-cutoff replay reusing three_timepoints
  (derives before/first/revision cutoffs) + replay_at_cutoff at the selected cutoff; excluded entries
  with reasons (reuse replay_exclusions_rows shape); NO look-ahead (cutoff gate like build_vintage_result
  793–807); values = the three timepoint rows + the selected-cutoff selection; parameters carries the
  three cutoffs + selected; the dashboard re-derives timeline+chart+export from the SAME obs+cutoff so
  history==chart==CSV. Retrieval-proxy series → archive_state unavailable, never enters replay.
- PURE AS-OF ALIGNMENT POLICY (req 5; market-specific, ISOLATED from annual macro logic — separate
  functions, never mixed into build_timeline's macro date logic):
  @dataclass(frozen=True) AsOfAlignment: cutoff, cutoff_precision, session_id, session_close (UTC ISO
  instant), publication: str|None (UTC ISO instant), available: bool, status ("ok"|"after_close"|
  "unknown_precision"|"non_trading"|"unavailable"), reason.
  align_publication_to_session(sessions, publication, *, cutoff, cutoff_precision) -> AsOfAlignment:
  model session timezone + exchange calendar + publication availability; an AFTER-CLOSE release cannot
  join an earlier close (publication instant > session close → after_close, joins the NEXT session);
  REJECT unknown cutoff precision (status unknown_precision) or label unavailable; a non-trading date
  is named, never imputed; NEVER forward-fill unobserved prices or backfill revisions. Tested with the
  EXISTING fictional TSTX two-session fixture (tests/test_u16_3_market_adapter.py:45–68: sessions
  2026-12-14 close 100.0 released 21:05Z, 2026-12-15 close 101.5 released 21:03Z, a 2026-12-14 revision
  vintage 2026-12-16 released 21:10Z after close; non-trading weekend named). No network, no real symbol.
- TimelineEventKind(id, label, order, capabilities: frozenset, resolver, widget_namespace="timeline-<id>")
  + TimelineEventKindRegistry.register (ValueError on duplicate/empty/non-string id or capability outside
  KNOWN_TIMELINE_CAPABILITIES), get/has/ids/ordered/__len__. build_default_timeline_registry() registers
  exactly the real "macro_release" kind. A test-only SECOND kind ("market_session", the fictional TSTX
  instrument, NO real symbol/catalog/COUNTRIES change) registers via register() alone and reuses the same
  envelope; the real macro kind stays byte-unchanged (contract test). Market behavior isolated.
- timeline_fallback(...) -> str component-free text. text_summary embeds NO standalone SUMMARY_PREAMBLE
  (the Provenance/Overview tabs keep their ONE caption each — count-of-4 invariant).

## Main integration (dashboard.py; main owns wiring) + role C source audit
- Overview: extend the existing "Latest releases" section (:1393–1420) with a compact latest-updates
  feed (build_latest_updates over the already-fetched overview_obs; ZERO extra requests). Keep the
  existing latest_releases_rows panel + its captions. Embed preamble in markdown (no new standalone caption).
- Provenance drill-down: a NEW chronological timeline section (build_timeline over the SAME shared
  obs fetch :3128, vintage_mode="all"; ZERO extra requests) with filters (economy/indicator/date/event
  type) + reset, namespaced keys timeline-*; each entry links to a specific evidence view. A NEW
  three-cutoff replay control (before/first/revision, derived via three_timepoints) driving
  build_replay_timeline + replay_at_cutoff at the selected cutoff; timeline + chart (reuse line_chart
  over chart_traces(selected_rows)) + export re-derive from the SAME obs+cutoff (synchronized);
  excluded entries shown with reasons (reuse replay_exclusions_rows). PRESERVE all existing Provenance
  panels (Revision explorer :3161, Historical replay :3228, U14 section :3333) + the preamble count-of-4.
- Role C (main): read-only source audit — verify the GDPC1 confirmed release dates in the staging DB
  (release_evidence_rows / release_calendar) against the documented FRED release-53 official dates
  (evidence/U14/import-receipt.txt); confirm retrieval-proxy series are archive-only. NO live provider call.

## Tests / gates (smoke skill)
- B (independent fixtures, different method, tol 1e-9): tests/test_u16_7_releases_timeline.py — equal
  timestamps, duplicates, timezones, no confirmed events, unsupported revisions, filters/reset, exact
  boundary, out-of-order input; a GDPC1-shaped quarter before publication / after initial release /
  after revision (reuse the gdpc1_chain pattern test_u14_dashboard.py:83, exact delta); retrieval-only
  series cannot enter replay; four date kinds distinct in display AND ordering; dedup; uncertain order
  flagged; missing confirmation marked; evidence path/type/source present; as-of alignment two-session
  fixture (after-close can't join earlier close; unknown precision rejected; non-trading never imputed;
  no forward-fill/backfill); pure import; second-kind registration; no look-ahead; missing never zero;
  evidence_label never laundered. Never lower assertions.
- Main: tests/test_u16_7_timeline_ui.py (AppTest over the U07 synthetic panel, hand-derived expectations;
  preamble count-of-4 preserved; history==chart==CSV; filters/reset; three-cutoff no look-ahead).
- Main: targeted browser smoke u167-releases-timeline (TEST EXECUTION OPTIMIZATION directive,
  MACROPULSE_SMOKE_ONLY): one real GDPC1 quarter at three cutoffs (before publication / after initial
  release / after revision), cross-check values+dates against release evidence; retrieval-only series
  excluded from replay; filters/reset; desktop 1440×900 + mobile 390×844; staging preferred; 5–8
  scenarios; zero captures/paid; /observations no duplicate fan-out. Full navigation regression deferred to U20.
- Full pytest ONE suite on final tree; ruff check --extend-select I001 + format --check on owned/changed
  .py; CLI smoke ok/database local+staging.

## Cloud wheel guard
U16.7 adds the NEW installed module features/releases_timeline.py (+ additive features/__init__ exports).
Bump version 0.1.5 → 0.1.6 (pyproject.toml + src/macropulse/__init__.py) + requirements.txt cache-bust
comment; prove packaging by building the wheel independently of the editable install. dashboard.py is app code.

## Git
UNIT=U16.7 TITLE="Releases and Economic Timeline"; PREV=a15316cbdecbfdf3a305ef935ab80180ccd804df;
two-block guarded procedure (GIT.md); push tested checkpoint, tag macropulse/r20261215a/U16.7, verify
both remote refs, all prior tags unmoved, origin/main unchanged; external receipt outside the tested
commit; never amend post-push output. Append-only TASKS/STATUS/SESSION_STATE/decisions/CoBuildLog.