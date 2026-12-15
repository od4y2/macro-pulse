# U04.1 - Chart Display Modes

## Role and bounded context
Act as the implementation partner for this single MacroPulse InnovationLab upgrade unit. U04.1 is an inserted refinement between U04 and U05; existing unit numbers are never renumbered.

## Read first
- `README.md`
- `TASKS.md`
- `STATUS.md`
- `SESSION_STATE.md`
- `docs/AuthoritativePlan.md`
- `docs/Architecture.md`
- `docs/DataGovernance.md`
- `prompts/GlobalEngineeringContract.md`
- latest `docs/decisions.md` and `docs/CoBuildLog.md`

### Skills to invoke in order
- [checkpoint](skills/checkpoint/SKILL.md)
- [interface](skills/interface/SKILL.md)
- [data](skills/data/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

Read these local procedures relative to this prompt. Apply them directly if automatic discovery is unavailable. Return to checkpoint after smoke.

## Prior-state check
Confirm U04 was accepted and its verified remote tag (`macropulse/r20261215a/U04`, peeled `3f6631d8ac18eea5024114e8b6963a0a3fcf0872`) points to starting HEAD. Keep U04.1 as the only active upgrade. Inspect the existing chart layer (`views/charts.py`, `views/assembly.py`, `views/theme.py`) and the withdrawn-connector history (added c2e3618, withdrawn c463e4d) before editing. Record baseline checks (892 passing tests + 1 known third-party warning), branch, RUN and starting SHA. Resolve conflicts with project contracts before editing.

## Objective
Restore chart connection functionality as an explicit user-controlled visualization preference: three display modes (Observed Points / Continuous Segments / Connect All Observations) with a global sidebar selector, without touching any data, calculation, table or export.

## Allowed changes
State intended paths first. Limit changes to this objective, tests, documentation, evidence and persistent state:
- `prompts/MacroPulse_Upgrade/U04_1_Chart_Display_Modes.md`, `prompts/MacroPulse_Upgrade/00_START.md` (index registration only)
- `src/macropulse/views/assembly.py`, `src/macropulse/views/theme.py`, `src/macropulse/views/charts.py`
- `app/dashboard.py`
- `tests/test_display_modes.py` (new)
- `scripts/smoke_browser.js` (additive session)
- `docs/Dashboard.md`, `docs/decisions.md`, `docs/CoBuildLog.md`, `TASKS.md`, `STATUS.md`, `SESSION_STATE.md`
- `evidence/U04.1/`

## Implementation requirements
- Three modes on every time-series line chart: **Observed Points** (markers only, no lines), **Continuous Segments** (default; the current verified behavior - connect consecutive observed periods, break at missing intervals, preserve `connected_observed_pairs`), **Connect All Observations** (solid analytical lines unchanged PLUS dashed visual-only bridges across missing intervals, connecting ONLY genuine observed endpoints - never intermediate values, never NULL replacement, never extension beyond the first/last observation, never fabricated hover points). Bridges are separate traces; series colors preserved; no duplicated legend entries or hover.
- Exact note while Connect All Observations is active: "Dashed lines connect available observations for visual reference only. Missing values remain unobserved and are excluded from calculations."
- Global sidebar selector titled **Chart Display Mode** with options Observed Points / Continuous Segments / Connect All Observations; persists across reruns, tab navigation, country and indicator changes; stable widget identity; keyboard accessible; usable on mobile; no mode-change API requests.
- Apply to all four Overview trend charts, the Country chart and the Comparison chart (and future indexed/historical time-series via the same parameter). Do NOT apply to scatter/regression lines, heatmaps, bar charts or revision bars (none exist yet; the parameter stays opt-in per call site).
- Never modify: database records, API responses, original observation arrays, NULLs, missingness classifications, quality labels, transformations, statistical calculations, regression samples, AI briefing evidence, tables, CSV/JSON exports, source/vintage metadata, historical availability rules. The pinned `src/macropulse/api/schemas.py` stays untouched.
- Preserve provenance hover, episode bands and citations, source links, zoom, date-window defaults and full-history controls in every mode.
- Document the revised visualization policy explicitly: the analytical bridging prohibition remains the default; an optional labeled visual-only exception is authorized. Do not weaken any existing missing-data test.
- BRA account ownership (2011/2014/2017/2021/2024) acceptance: Observed Points = 5 markers, no segments; Continuous Segments = 5 markers, no bridges; Connect All Observations = 5 markers + 4 dashed connections between the genuine wave endpoints, no fabricated intermediates.

## Tests and manual checks
1. Focused tests (`tests/test_display_modes.py`) on isolated synthetic fixtures covering: dense annual, sparse survey, monthly, quarterly, multiple consecutive missing periods, leading/trailing NULLs, single observation, all-missing, empty input, multiple countries, different frequencies, full-history mode, country/indicator switching, reruns; mode changes leave data/tables/calculations/exports unchanged.
2. Run focused tests, then the full `python -m pytest` suite (baseline 892 passing + 1 known third-party warning; no reduction), lint/format, and `python -m macropulse.smoke` or documented equivalents.
3. Complete the running-app browser smoke procedure covering all three modes on real data (Overview four charts, Country BRA survey, Comparison multi-country sparse and dense), desktop and mobile, with visual evidence for every mode under `evidence/U04.1/`. Record commands, exit codes and observations. Fix and rerun failures before any checkpoint push.

## Acceptance criteria
- All three modes render correctly on every covered chart; the default is byte-compatible with the verified U04 behavior; the exact note is visible whenever Connect All Observations is active; the selector persists and costs no API requests.
- All required tests and smoke checks pass. Update TASKS.md, STATUS.md, SESSION_STATE.md, docs/decisions.md and docs/CoBuildLog.md without deleting history. Record local results as pending remote verification.
- The remote branch and annotated tag resolve to the same tested commit.

## Do not do
Do not implement later units, rewrite unrelated architecture, invent data, interpolate, commit secrets, bypass failed tests, weaken missing-data tests, force push, merge or deploy. Do not touch the briefing generation flow (paid).

## Evidence and checkpoint
Save sanitized logs, captures or interaction notes, limitations and previous good SHA (`3f6631d8ac18eea5024114e8b6963a0a3fcf0872`, tag `macropulse/r20261215a/U04`) under `evidence/U04.1/`. Set REMOTE, BRANCH and RUN from the approved session. Stage explicit reviewed paths only with `git add -- <paths>`. Run each command separately and stop on any failure. Inspect staged changes before committing.

```bash
test -n "$REMOTE" && test -n "$BRANCH" && test -n "$RUN"
test "$(git branch --show-current)" = "$BRANCH"
git diff --cached --check
git diff --cached
git commit -m "U04.1: Restore chart display modes and visual connectors"
SHA=$(git rev-parse HEAD)
TAG="macropulse/$RUN/U04.1"
git push "$REMOTE" "HEAD:refs/heads/$BRANCH"
test "$(git ls-remote --exit-code "$REMOTE" "refs/heads/$BRANCH" | cut -f1)" = "$SHA"
git tag -a "$TAG" "$SHA" -m "U04.1 verified smoke checkpoint"
git push "$REMOTE" "refs/tags/$TAG"
test "$(git ls-remote --exit-code "$REMOTE" "refs/tags/$TAG^{}" | cut -f1)" = "$SHA"
git status --short
```

Report post-push verification outside the tested commit. Include both remote refs, SHA, previous good SHA and evidence path. Carry the receipt into the next log. For a separately authorized rollback of this latest unit propose `git revert "$SHA"` on a recovery branch and repeat verification. Never auto-revert.

## Stop condition
Stop after U04.1 acceptance. If any check, push or verification fails, report BLOCKED with the last verified SHA and resume this unit after repair. Only on acceptance report ACCEPTED. Under the 2026-12-15 execution directive (U04.1 through U12), acceptance auto-proceeds to U05 from this verified checkpoint; the directive supersedes the earlier stop-after-unit instruction. Without that directive, identify U05 as next without starting it.
