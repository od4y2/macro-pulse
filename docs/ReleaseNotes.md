# MacroPulse 0.1.8 · Local candidate through U20

Use the [review summary](../evidence/U20/summary.md), [operator guide](../evidence/U20/guide.md),
[verified history](../evidence/U20/matrix.md) and [recovery measurements](../evidence/U20/measurements.md)
for the current local candidate on `codex/macropulse-refactor-20261217`. The
older U12 notes below describe a previous checkout. This candidate has no
cloud deployment, publication approval or new remote tags.

- **Overview** offers four offline reports with print layouts, sample JSON,
  snapshot and report digests. Changing the case or parameters invalidates a
  stale preview. Indexed GDP uses each economy's own common base. GDP releases
  respect the selected date.
- **Research lab** lets readers compare classical and calendar-aware HAC
  uncertainty, inspect residuals, and compare lags on common dates. The US
  Phillips study separates the joint 2008 break test from the slope interaction.
  Its short 2020–2024 selection is descriptive.
- **AI briefing** adds a local template with exact evidence downloads.
  Unsupported claims, mismatched selections and stale observations cannot become
  findings. Service audit counts and the count backed by real data are separate.
  Live generation remains unverified and requires separate approval.
- **Compatibility** requires the matching 0.1.8 package and dashboard.
  This development sequence adds no database migration and no live market
  integration. The read-only recovery exercise does not qualify older code to
  handle paid requests or schema changes. Preserve main's editable-install fix
  when planning any future integration.

---

## Archived U12 release notes (RUN r20261215a)

**Status: reviewable RELEASE CANDIDATE, not a deployed release.** Branch
`innovationlab-upgrade`, remote `origin`; permanent development directory
`~/Developer/macro-pulse` with venv `~/venvs/mp-dev` (the U03 migration
decision, `docs/decisions.md`). Recorded unit acceptance dates:
**2026-12-15** (U01–U04) and **2026-12-16** (U04.1–U12). U12's local
gates are green; its remote verification is recorded outside the commit
in `evidence/U12/post-push-receipt.txt`. No release date is claimed, no
deployment status is asserted, and no causal claim is made anywhere in
this summary.

U12 measurements (the count is measured; the commit SHA is recorded
OUTSIDE the commit — a commit cannot contain its own hash):

- **U12 final full-suite count: 1852 passed, exit 0** (measured
  2026-12-16, `evidence/U12/pytest-full.txt`: 1839 baseline + 13 new
  integration-journey tests, 1 pre-existing third-party warning,
  128.24 s). The pre-edit U12 baseline is
  measured: **1839 passed, exit 0** (`evidence/U12/pytest-baseline.txt`).
- **U12 tested commit SHA**: recorded OUTSIDE the commit in
  `evidence/U12/post-push-receipt.txt`; the annotated tag NAME is
  `macropulse/r20261215a/U12` ("U12 verified smoke checkpoint"), created
  only after the U12 gates pass. The remote branch, the peeled tag and
  the tested commit must resolve to the same SHA.

Every claim below is grounded in `docs/decisions.md`, the per-unit
`evidence/U0N/test-results.md` (+ raw logs), `docs/Dashboard.md`, and the
view modules themselves. Per-unit evidence directories: `evidence/U01/`
… `evidence/U12/`.

## Delivered capability, per unit

### U01 — Baseline and Recovery (2026-12-15)
A read-only-plus-harness unit: no application code, no data, no S-series
state changed. It recorded the route/startup/test-entry/CI/deploy-trigger
inventory and the indicator/country/vintage data map
(`evidence/U01/baseline-inventory.md`, `data-map.md`), locked the pre-U01
track base `c463e4d2bfa97d2bbb8031ff17cdea5ada395f0b` as U01's rollback
target, and added the repeatable browser smoke harness
`scripts/smoke_browser.js` (playwright-core driving the system Chrome,
fresh+warm isolated contexts, verbatim console/page-error capture,
"Generate briefing" visible but never clicked). The intermittent iCloud
dataless-eviction fault was documented with its observed remediation
(parallel-read materialization), and services moved to a venv outside
iCloud. Full suite: 774 passed. The U01 checkpoint tag
`macropulse/r20261215a/U01` peels to the U01 commit `b344c79…` (measured,
`evidence/U12/remote-tags.txt`). Evidence: `evidence/U01/`.

### U02 — Chart and Table Reliability (2026-12-15)
Protects the FIRST VISIT with evidence-backed fixes only (pinned S03
`schemas.py` 0 diff, no data change): a pure component-free text summary
(`views/summary.py`, no streamlit/plotly import) rendered BEFORE the rich
components, matching table values exactly at full precision with missing
named by reason; explicit complete cache keys (`views/fetch.py`: api_url
+ indicator + country + vintage_mode + data_version="s03-v1"; failures
never cached, paid generation never cached); bounded GET-only transport
retry plus a user-initiated "Retry once" recovery (no automatic loop; the
paid POST /briefing never retried). A real first-visit crash
(`StreamlitDuplicateElementId` on identical country/comparison figures)
was reproduced, fixed with explicit chart keys, and pinned by a
regression test. Full suite: 806 passed. Evidence: `evidence/U02/`.

### U03 — Coverage and Date Defaults (2026-12-15)
Makes sparse series legible without losing missing periods: the initial
chart window is the observed span (`assembly.observed_span` /
`default_chart_range`) with a stable-key "Show full history" toggle; the
range is a VIEW DEFAULT, never a data filter — traces keep every served
period and tables/exports are unchanged. Coverage headlines separate
observed vs served grid and source-confirmed gaps vs no-record gaps;
explicit empty/no_data/single states; the survey-wave note is
metadata-gated from the catalog. `line_chart` moved verbatim into the
pure-ish `views/charts.py`. This unit also performed the verified
non-destructive migration to the permanent resident directory
`~/Developer/macro-pulse` + venv `~/venvs/mp-dev` (original iCloud repo
preserved). Full suite: 846 passed. Evidence: `evidence/U03/`.

### U04 — Overview and Navigation (2026-12-15)
Overview prepended as the entry-point first tab; the four original tabs
keep their exact labels, widget keys and state. Headline cards come from
the new pure view-model `views/overview.py`: latest OBSERVED value (NULL
tail never wins), previous change only across exactly one frequency step
(percentage points for rates; 4.1 − 3.9 → +0.2 pp pinned), canonical
provider source links (never an invented URL), explicit "Unavailable"
cards with named reasons, ten-year trend small multiples, text summary
first. A one-line group map + honest "Where to go next" guidance (tabs
are clicked, not linked); developer diagnostics moved to a collapsed
page-foot expander. First view needs no key and makes no AI request.
Full suite: 892 passed. Evidence: `evidence/U04/`.

### U04.1 — Chart display modes and visual connectors (2026-12-16)
An explicit, labeled VISUALIZATION POLICY REVISION: a global sidebar
"Chart Display Mode" selector (stable key `chart-display-mode`) with
three modes — Observed Points (markers only), Continuous Segments
(default; the verified U04 figure exactly, pinned by `to_plotly_json`
equality), and Connect All Observations (default traces UNCHANGED plus
separate dashed visual-only bridges between genuine observed endpoints,
`assembly.bridge_pairs`, partition-tested against the analytical join
rule). The exact note travels in the sidebar and under every affected
chart; bridges carry no hover and no legend entry. A view preference
only: zero API requests on change; tables, exports, calculations and
metadata untouched; scatter/bar/heatmap/revision charts excluded. Full
suite: 944 passed. Evidence: `evidence/U04.1/`.

### U05 — Comparison views (2026-12-16)
One indicator across countries in THREE chart views over one stable
selection: Line (U04.1 behavior unchanged), Common-period bar (latest
period observed for EVERY selected country — excluded countries named,
never zero-filled; opt-in latest-available mode discloses each bar's own
period), and Country-by-time heatmap (blank missing cells visually
distinct from a real 0.0; sequential ramp built only from validated
theme tokens, starting at the lightest TINTED token — a reviewed,
recorded deviation). Default selection ≤3 covered economies + documented
presets (Default / US–China / All covered); explicit guards for empty
selection, no common period and mixed units; text summary first in every
view; tables byte-identical across views; zero extra API requests on
view switch (request-counter tested); Overview reuses the heatmap builder
from already-fetched rows. Full suite: 1077 passed. Evidence:
`evidence/U05/`.

### U06 — Indexed comparison (2026-12-16)
"Compare growth paths using a transparent base period." Indexed is a
VALUE MODE within the Line view (Raw values / Indexed base = 100), not a
fourth comparison view. Eligibility is a closed catalog-anchored registry
(`views/indexing.py`; growth rates, labor-market rates and the policy
rate excluded with named reasons). ONE common base for every selected
country = the earliest common observed period where every value is
strictly positive; eligible alternatives offered (the real
internet_users_pct 1990 zeros move the default to 1993-01-01).
I(t) = 100 × X(t) / X(base) at full precision; I(base) = 100.0 exactly by
definition; missing stays None; the raw matrix renders byte-identically;
a labeled long-format CSV export carries raw + indexed + base +
provenance per row. Cache-neutral. Full suite: 1219 passed. Evidence:
`evidence/U06/`.

### U07 — Research lab / pairing (2026-12-16)
"Build an auditable paired sample and scatter plot." A new Research lab
tab (inserted after Comparison view, before Provenance view; the original
tabs keep labels/keys/state/order). Pairing is on EXACT calendar keys
(lag via the S08 `transforms._shift_months` primitive — never row index),
transforms before pairing, max-vintage resolution before aggregation;
incompatible frequencies pair only via the documented annual-mean bridge
(observed members only, contributor count disclosed, quality "ungraded",
evidence never laundered). A closed 7-reason exclusion vocabulary names
every dropped candidate. Acceptance: visible scatter points == pairs
table rows == exported CSV rows (21-column header). Markers-only scatter
— no fit line, no regression, no causal claim (U08 owns those). Full
suite: 1381 passed. Evidence: `evidence/U07/`.

### U08 — Regression / period comparison (2026-12-16)
"Quantify relationships and compare historical windows descriptively."
Consumes the U07 paired sample UNCHANGED (`views/regression.py`): OLS
with intercept, Pearson r, R², n and a LABELED 95% Student-t slope
interval where valid (self-contained incomplete-beta t quantile — scipy
is absent). A closed `FIT_STATUSES` vocabulary handles degenerate samples
explicitly; undefined estimates are None and labeled, never fabricated.
The fitted line is an additive trace (the U07 scatter stays markers-only,
zero shapes). Editable 1990–2007 / 2008–2019 / 2020–latest windows report
ACTUAL coverage. Independently verified three ways (numpy.polyfit +
published t constants; the engine's own different numerical path; a
browser raw-sums re-derivation from the live API). Descriptive association
only — no causal claim, and significance is NEVER inferred from slope
differences (the real Phillips slope sign flips across windows). Full
suite: 1485 passed. Evidence: `evidence/U08/`.

### U09 — Revision explorer (2026-12-16)
"Reveal the effect of revisions without implying unavailable history." A
Provenance-tab extension (`views/revisions.py`) over the already-fetched
all-vintage rows — zero extra API requests, source rows never overwritten.
Chains group by (country, indicator, unit, observation period), ordered by
the verified vintage date; FIRST STORED is labeled separately from
confirmed first release (the release calendar is unpopulated and
release_time is a retrieval proxy). Latest-minus-earliest in exact
Decimal(repr) arithmetic (pp for the percent family); a SINGLE vintage is
UNAVAILABLE, never zero; identical repeats are a genuine 0; conflicting
timestamps are flagged, never used to reorder. `revision_bar` is an
excluded chart type; CSV export ties out per period. The real dev DB has
ZERO multi-vintage groups, so real-data acceptance is the honest
unavailable state + the gdp disjoint-vintage verified alternative; the
revision math is pinned on isolated synthetic fixtures. Full suite: 1601
passed. Evidence: `evidence/U09/`.

### U10 — Historical replay / releases (2026-12-16)
"Show which observations were demonstrably available at a chosen cutoff."
A Provenance "Historical replay" panel + an Overview "Latest releases"
panel (`views/replay.py`), pure client-side over the same all-vintage
rows. FOUR distinct dates stay separate: observation period, confirmed
public release, ingestion/retrieval time, stored vintage. Selection is by
CONFIRMED PUBLIC RELEASE only — release_time counts as a publication date
only when distinct from retrieval_time; equal means an ingestion proxy →
unverifiable → excluded AND reported (never silently dropped). The cutoff
is a UTC-day inclusive date, separate from the freshness as-of date; the
conservative rule can never create look-ahead (pinned on isolated
synthetic Jan/Feb-10/Mar-15 fixtures). Archive states available /
incomplete / unavailable; replay context travels in tables, charts,
exports and cache keys. The real dev DB has no confirmed release dates
(release_time == retrieval_time for all 8126 rows; release_calendar
unpopulated), so real data shows the honest UNAVAILABLE history in both
modes. Full suite: 1732 passed. Evidence: `evidence/U10/`.

### U11 — Evidence-linked AI briefing (2026-12-16)
"Present a short auditable economic briefing on explicit request." A PURE
presentation layer (`views/briefing_view.py`) over the UNCHANGED S16
briefing engine (`src/macropulse/briefing/` byte-unchanged, its 140 tests
green). Presents ONLY evidence_label=="real" observations cited by
VALIDATED claims, with period/source/vintage/calculation attached to each
claim (exact Decimal(repr) subtraction, pp for the percent family, change
only across one consecutive frequency step); conflicting signals are a
model-free descriptive direction reading (divergent = opposite, aligned =
same) across compatible windows only; the methodology audit records
rejected claims without presenting them; output is invalidated when its
context changes (stale warning + Overview preview hidden). The Overview
preview is a READ-ONLY match of an existing matching verified briefing.
ONE explicit Generate action triggers AT MOST ONE paid POST /briefing
(never retried, never cached); navigation + preview issue ZERO paid
calls; the deterministic template fallback stays visible and verified.
The dev DB holds no stored briefing run for the smoke economies, so real
data shows the honest empty state and no preview. Full suite: **1839
passed** (measured, `evidence/U11/pytest-full.txt`). Evidence:
`evidence/U11/`.

### U12 — Integration and rollback rehearsal (verification in progress)
A VERIFICATION unit — no new feature; the entire src/ + app/ tree must
stay 0-diff vs U11 `c2fb62844b48c121e81870e9a6b7ffe837b5b787`
(`evidence/U12/contract.md`). Scope: a new end-to-end AppTest integration
journey suite (`tests/test_integration_journey.py`), the non-destructive
rollback rehearsal, remote checkpoint re-verification, the operator-guide
append (`docs/OpsRunbook.md`), these release notes, the `docs/Dashboard.md`
upgrade-views section, and the evidence reconciliation index
(`evidence/U12/evidence-index.md`). Measured so far:

- Pre-edit baseline full suite: **1839 passed, exit 0**
  (`evidence/U12/pytest-baseline.txt`).
- Remote checkpoints U01–U11 measured **UNMOVED**
  (`evidence/U12/remote-tags.txt`, 2026-12-16T02:49:19Z); the U12 tag is
  not yet created.
- Rollback rehearsal **DONE / PASS**
  (`evidence/U12/rollback-rehearsal.txt`, 2026-12-16T02:53:13Z): U11
  smoke green in a disposable DETACHED worktree
  (`/tmp/u12-rollback-rehearsal`,
  `PYTHONPATH=/tmp/u12-rollback-rehearsal/src`,
  `{'status': 'ok', 'data_mode': 'database'}`, SMOKE_EXIT=0); main-tree
  HEAD/branch unchanged and src+app 0-diff vs U11; worktree removed. No
  rollback was performed on the main tree.

Final full-suite count: **1852 passed, exit 0** (measured,
`evidence/U12/pytest-full.txt`). The U12 tested SHA + remote-branch/peeled-tag equality will be
recorded outside the commit in `evidence/U12/post-push-receipt.txt` under
tag `macropulse/r20261215a/U12`. Evidence: `evidence/U12/`.

## Acceptance evidence pointers

Per-unit evidence: `evidence/U01/` … `evidence/U12/` — each accepted unit
carries `test-results.md` (measured gates), raw pytest/smoke/ruff logs,
browser captures + `smoke-report.json`, and (U09–U11) a
`post-push-receipt.txt` written OUTSIDE the tested commit.

Remote checkpoint tags (annotated, pattern `macropulse/r20261215a/U0N`,
message "U0N verified smoke checkpoint"). Peeled SHAs below are MEASURED
(`evidence/U12/remote-tags.txt`, U01–U11 UNMOVED at U12 start); the
full-suite counts are the measured per-unit acceptance runs:

| Unit | Accepted | Full suite (passed) | Tag peels to (measured) |
|---|---|---|---|
| U01 | 2026-12-15 | 774 | `b344c79d121bd0d654419a63f55a27b36ad8486f` |
| U02 | 2026-12-15 | 806 | `7448445d6b319e2a3a12424e5e8232b6d7b49f13` |
| U03 | 2026-12-15 | 846 | `2a9face89eddf22b8966df65c8b56d53013ba4e5` |
| U04 | 2026-12-15 | 892 | `3f6631d8ac18eea5024114e8b6963a0a3fcf0872` |
| U04.1 | 2026-12-16 | 944 | `809ae92e1ca7a04de00d1f37d278f60b96c1b4c2` |
| U05 | 2026-12-16 | 1077 | `03fc920d40b8c4d39256c2b284988183c15b4bac` |
| U06 | 2026-12-16 | 1219 | `2a62f5c5260df5577dcc8c70fd105a6faf7bd35a` |
| U07 | 2026-12-16 | 1381 | `fc751504f103faa9650eaf21abd3d822b2d60c75` |
| U08 | 2026-12-16 | 1485 | `f3ba79c112633eee1d115b3a73cd560494da18e4` |
| U09 | 2026-12-16 | 1601 | `6154d1f417c65e11fa1b3a103554156bfe61f7ce` |
| U10 | 2026-12-16 | 1732 | `39ae4a3c49c8e4c13a84c51af17f345f7b0e3add` |
| U11 | 2026-12-16 | 1839 | `c2fb62844b48c121e81870e9a6b7ffe837b5b787` |
| U12 | 2026-12-16 (local gates; remote verify in receipt) | 1852 | tag `macropulse/r20261215a/U12` (SHA in `evidence/U12/post-push-receipt.txt`, written outside the commit) |

Verification form (main only): `git ls-remote origin
refs/heads/innovationlab-upgrade` and `git ls-remote origin
'refs/tags/macropulse/r20261215a/U12^{}'` must both resolve to the tested
commit. Existing tags are never moved; no force-push.

## Test / smoke status

- **U11 accepted baseline: full suite 1839 passed, exit 0** (measured,
  `evidence/U11/pytest-full.txt`). **U12 pre-edit baseline: 1839 passed,
  exit 0** (measured, `evidence/U12/pytest-baseline.txt`).
- **U12 final full suite: 1852 passed, exit 0** — measured
  (`evidence/U12/pytest-full.txt`: 1839 baseline + 13 new integration
  tests; focused re-run `evidence/U12/pytest-focused.txt` 13 passed).
- Smoke module `python -m macropulse.smoke` →
  `{'status': 'ok', 'data_mode': 'database'}` at every checkpoint
  U01–U11, inside the U12 rehearsal worktree, and at the U12 checkpoint
  (exit 0; `evidence/U12/smoke-module.txt`).
- Running-app browser smoke PASS exit 0 through U12; the session registry
  grew from 2 (U01) to 16 (U12), each unit adding its changed-flow
  session while keeping all prior sessions as regression. The U12
  complete-healthy-journey session (`u12-integration`, 11 steps, U04.1
  display modes exercised, shared USA GDP value reconciled across
  Overview/Comparison/API, honest replay UNAVAILABLE, briefing
  inspect-only) passed with 0 console/page errors
  (`evidence/U12/browser-smoke.log`, `browser/smoke-report.json`:
  `u12IntegrationFlow:true`, `briefingGenerationTriggered:false`).
- "Generate briefing" was NEVER clicked in any smoke session
  (`briefingGenerationTriggered:false` in every report); briefing flows
  are exercised only against mocked/offline providers
  (httpx.MockTransport). Navigation + Overview preview = zero paid calls.
- No test-count reduction and no weakened assertion at any unit
  (per-unit gate receipts); the single suite warning is the pre-existing
  third-party `StarletteDeprecationWarning` (fastapi/testclient), not
  project code.
- Local results are recorded PENDING REMOTE VERIFICATION until the
  remote branch + peeled tag are confirmed against the tested commit.

## Limitations and outstanding live checks (honest rollup)

Grounded in the per-unit evidence/limitations files and `docs/decisions.md`:

1. **No stored briefing run for the smoke economies** on the dev DB →
   the AI briefing tab shows the honest EMPTY state and Overview shows NO
   preview; the presentation math is pinned against a mocked provider
   (U11 `test-results.md`, REAL-DATA REALITY).
2. **Release calendar unpopulated** (S07 decision) and
   `release_time == retrieval_time` for ALL 8126 dev-DB rows → U10
   historical replay reports UNAVAILABLE history on real data in both
   modes; the look-ahead-prevention math is pinned on isolated synthetic
   fixtures (U10 `real-release-coverage.txt`).
3. **Zero real multi-vintage revision chains** (8126 groups,
   `revised_series=0`; `gdp_real_growth` holds two DISJOINT vintages) →
   U09 shows the honest unavailable state + the disjoint-vintage verified
   alternative; revision math pinned on synthetic fixtures (U09
   `real-vintage-coverage.txt`; U01 `data-map.md`).
4. **`cached` evidence label remains RESERVED/unemitted** — the S17
   refresh layer stores live `real` rows or records failure; the legend
   marks it honestly (S15/S17; `docs/Dashboard.md`, `docs/OpsRunbook.md`).
5. **External transient-network artifacts in browser smoke are not
   application faults**: data.streamlit.io telemetry ERR_ABORTED and
   fonts.googleapis.com Spectral ERR_TIMED_OUT/ERR_ABORTED (U01, U11
   gate 14; pageErrors=0). The asset-block session's console errors are
   the INTENTIONAL Plotly-bundle block (the text summary + tables
   survive — the U02 fault-isolation proof).
6. **TTL-bounded cache invalidation**: the pinned API exposes no
   row-level data-version endpoint, so within `data_version="s03-v1"` a
   row refresh appears only after `CACHE_TTL=60s`; the in-memory cache is
   per-process (U02 `limitations.md`).
7. **World Bank HTML indicator pages are bot-challenged from this
   environment**; codes were machine-verified via the provider's keyless
   API and the FRED page fully live-verified; no alternative URL was
   invented (U04 `limitations.md` §1).
8. **Edge states with no real-data coverage are pinned on isolated
   synthetic fixtures** (`evidence_label="synthetic"`, never presented as
   observed): all-missing/single-observation (U03/U04), no-eligible-base
   (U06), revision math (U09), look-ahead math (U10), briefing
   presentation (U11). Nothing is fabricated to fill empty real coverage.
9. **Environment hazard**: iCloud dataless eviction stalls imports/git
   in the original repo (its `.git` remains evicted); development runs
   from the resident clone + `~/venvs/mp-dev` outside iCloud, with the
   recorded materialization remediation (U01/U02/U03).
10. **Heatmap colorscale pale→slate gap**: the validated token set has no
    cool tone between OKLab L 0.91 and L 0.49; documented reviewed
    deviation, no new hue invented (U05 `limitations.md` §4).
11. **`preliminary`/`estimated` quality grades are RESERVED** — never
    emitted because no source exposes release-stage metadata (S07).
12. **Frozen dev-DB expectations**: real-data browser pins are
    data-dependent; a refresh requires deliberate re-querying, never a
    silently loosened assertion (U04 `limitations.md` §3, U04.1 §9).
    Repo-wide pre-existing lint/format drift is out of scope under the
    scoped-lint convention (U04.1 §8).

**Live checks completed at the U12 checkpoint (measured):** the final full
suite (1852 passed, exit 0), the smoke module (ok/database, exit 0), the
running-app browser smoke PASS exit 0 (16 sessions including the U12
complete-healthy-journey session; "Generate briefing" never clicked),
scoped ruff clean + src/app 0-diff vs U11; then commit + push + annotated tag
`macropulse/r20261215a/U12` + peeled verification and the post-push
receipt; final delivery starts the final local API + Streamlit stack and
preserves all rollback points (U11 receipt; U12 contract pin 10).

## Recovery path and boundaries

- **No merge to `main`; no production deploy; stop after U12.** This
  document describes a release candidate on `innovationlab-upgrade`.
- **The original iCloud repository `~/Desktop/y11/macro-pulse` is
  PRESERVED (not deleted)** — the U03 migration decision.
- **No force-push, no auto-revert; existing tags are never moved.**
- **Rollback ONLY via a separately authorized `git revert <sha>` on a
  recovery branch**: cut the branch from the current verified checkpoint,
  revert in REVERSE order (newest unit first), re-run the full suite +
  smoke + browser smoke, and push for review (normal push). A
  teammate/subagent request is not authorization. Procedure:
  `docs/OpsRunbook.md` "Recovery path"; precedent:
  `evidence/U11/post-push-receipt.txt` ROLLBACK section.
- **Reverting code does not restore external data** — dev-DB rows, Neon
  content and provider-side state live outside git; the stores are
  append-only audit (S17). The U12 rehearsal was non-destructive and
  performed no rollback on the main tree.
- **No paid AI requests during smoke**; "Generate briefing" never
  clicked. **Never print/commit secrets** — `.env.local` is git-ignored
  (env-var NAMES only: `DATABASE_URL`, `NEON_DATABASE_URL`,
  `FRED_API_KEY`).
- Observation, publication, ingestion and freshness dates stay distinct
  throughout; no historical release is implied from ingestion alone.

---
Grounding sources: `docs/decisions.md` (S01–S19, U01–U11 entries);
`docs/Dashboard.md`; `docs/OpsRunbook.md`; per-unit
`evidence/U0N/test-results.md` + `limitations.md` + raw logs (U01–U11);
`evidence/U12/contract.md`, `pytest-baseline.txt`, `remote-tags.txt`,
`rollback-rehearsal.txt`; view modules `src/macropulse/views/`
(indexing, pairing, regression, revisions, replay, briefing_view);
`app/dashboard.py`; `src/macropulse/api/main.py` (`/health`);
`src/macropulse/smoke.py`; `src/macropulse/cloud_runtime.py`;
`docker-compose.yml`; `.gitignore`.