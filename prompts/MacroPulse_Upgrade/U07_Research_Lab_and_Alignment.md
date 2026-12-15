# U07 - Research Lab and Alignment

## Role and bounded context
Act as the implementation partner for this single MacroPulse InnovationLab upgrade unit.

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
- [statistics](skills/statistics/SKILL.md)
- [data](skills/data/SKILL.md)
- [interface](skills/interface/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

Read these local procedures relative to this prompt. Apply them directly if automatic discovery is unavailable. Return to checkpoint after smoke.

## Prior-state check
Confirm U06 was accepted and its verified remote tag points to starting HEAD. Keep U07 as the only active upgrade. Inspect existing work and deployment triggers. Record baseline checks, branch, RUN and starting SHA. Resolve conflicts with project contracts before editing.

## Objective
Build an auditable paired sample and scatter plot.

## Allowed changes
State intended paths first. Limit changes to this objective, tests, documentation, evidence and persistent state.

## Implementation requirements
- Add X and Y selectors, economy, date range, transforms and calendar lag. Define positive k as X at t−k paired with Y at t. Transform before pairing using exact calendar keys. Do not shift by row number across gaps. Require compatible frequencies or a documented aggregation.
- Offer supported Phillips curve, Okun, policy rate and financial inclusion presets. Explain unavailable series. Distinguish within-country time series from cross-sectional samples. Display matched dates, exclusions, units, vintage policy and downloadable pairs.
- Preserve units, dates, metadata, quality flags and missingness. Isolate synthetic fixtures.

## Tests and manual checks
1. Add focused normal, boundary, missing and invalid cases. Remove February in a monthly fixture. March at lag one must lose its pair. Check k=0, duplicate vintages, invalid lag, incompatible frequency and an empty intersection.
2. Run focused tests, then `python -m pytest` and `python -m macropulse.smoke` or documented equivalents.
3. Complete the running-app browser smoke procedure including this changed flow. Record commands, exit codes and observations. Fix and rerun failures before any checkpoint push.

## Acceptance criteria
- Every scatter point maps to a unique auditable pair. The visible count matches exported rows.
- All required tests and smoke checks pass. Update TASKS.md, STATUS.md, SESSION_STATE.md, docs/decisions.md and docs/CoBuildLog.md without deleting history. Record local results as pending remote verification.
- The remote branch and annotated tag resolve to the same tested commit.

## Do not do
Do not implement later units, rewrite unrelated architecture, invent data, commit secrets, bypass failed tests, force push, merge or deploy.

## Evidence and checkpoint
Save sanitized logs, captures or interaction notes, limitations and previous good SHA under `evidence/U07/`. Set REMOTE, BRANCH and RUN from the approved session. Stage explicit reviewed paths only with `git add -- <paths>`. Run each command separately and stop on any failure. Inspect staged changes before committing.

```bash
test -n "$REMOTE" && test -n "$BRANCH" && test -n "$RUN"
test "$(git branch --show-current)" = "$BRANCH"
git diff --cached --check
git diff --cached
git commit -m "U07: Research Lab and Alignment"
SHA=$(git rev-parse HEAD)
TAG="macropulse/$RUN/U07"
git push "$REMOTE" "HEAD:refs/heads/$BRANCH"
test "$(git ls-remote --exit-code "$REMOTE" "refs/heads/$BRANCH" | cut -f1)" = "$SHA"
git tag -a "$TAG" "$SHA" -m "U07 verified smoke checkpoint"
git push "$REMOTE" "refs/tags/$TAG"
test "$(git ls-remote --exit-code "$REMOTE" "refs/tags/$TAG^{}" | cut -f1)" = "$SHA"
git status --short
```

Report post-push verification outside the tested commit. Include both remote refs, SHA, previous good SHA and evidence path. Carry the receipt into the next log. For a separately authorized rollback of this latest unit propose `git revert "$SHA"` on a recovery branch and repeat verification. Never auto-revert.

## Stop condition
Stop after U07. If any check, push or verification fails, report BLOCKED with the last verified SHA and resume this unit after repair. Only on acceptance report ACCEPTED. Identify U08 as next without starting it.
