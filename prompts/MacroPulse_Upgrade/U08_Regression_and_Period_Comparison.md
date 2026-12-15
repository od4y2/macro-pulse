# U08 - Regression and Period Comparison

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
Confirm U07 was accepted and its verified remote tag points to starting HEAD. Keep U08 as the only active upgrade. Inspect existing work and deployment triggers. Record baseline checks, branch, RUN and starting SHA. Resolve conflicts with project contracts before editing.

## Objective
Quantify relationships and compare historical windows descriptively.

## Allowed changes
State intended paths first. Limit changes to this objective, tests, documentation, evidence and persistent state.

## Implementation requirements
- Use the U07 sample for Pearson r, OLS with intercept, fitted line, R², n and a labeled 95% slope interval where valid. State the covariance estimator, assumptions and sample policy. Handle constant inputs and insufficient degrees of freedom explicitly.
- Offer editable 1990–2007, 2008–2019 and 2020–latest windows for compatible annual data. Report actual coverage and caution about trends, autocorrelation and structural changes. Do not infer significance from slope differences alone.
- Preserve units, dates, metadata, quality flags and missingness. Isolate synthetic fixtures.

## Tests and manual checks
1. Add focused normal, boundary, missing and invalid cases. For X=[1,2,3,4], Y=[2,3,5,6], verify slope 1.4, intercept 0.5 and R² 0.98. Check interval against an independent reference. Test constant X, constant Y, two rows and sparse windows.
2. Run focused tests, then `python -m pytest` and `python -m macropulse.smoke` or documented equivalents.
3. Complete the running-app browser smoke procedure including this changed flow. Record commands, exit codes and observations. Fix and rerun failures before any checkpoint push.

## Acceptance criteria
- Fits and intervals agree with reference within documented tolerance. Unsupported estimates are labeled and no causal claim is made.
- All required tests and smoke checks pass. Update TASKS.md, STATUS.md, SESSION_STATE.md, docs/decisions.md and docs/CoBuildLog.md without deleting history. Record local results as pending remote verification.
- The remote branch and annotated tag resolve to the same tested commit.

## Do not do
Do not implement later units, rewrite unrelated architecture, invent data, commit secrets, bypass failed tests, force push, merge or deploy.

## Evidence and checkpoint
Save sanitized logs, captures or interaction notes, limitations and previous good SHA under `evidence/U08/`. Set REMOTE, BRANCH and RUN from the approved session. Stage explicit reviewed paths only with `git add -- <paths>`. Run each command separately and stop on any failure. Inspect staged changes before committing.

```bash
test -n "$REMOTE" && test -n "$BRANCH" && test -n "$RUN"
test "$(git branch --show-current)" = "$BRANCH"
git diff --cached --check
git diff --cached
git commit -m "U08: Regression and Period Comparison"
SHA=$(git rev-parse HEAD)
TAG="macropulse/$RUN/U08"
git push "$REMOTE" "HEAD:refs/heads/$BRANCH"
test "$(git ls-remote --exit-code "$REMOTE" "refs/heads/$BRANCH" | cut -f1)" = "$SHA"
git tag -a "$TAG" "$SHA" -m "U08 verified smoke checkpoint"
git push "$REMOTE" "refs/tags/$TAG"
test "$(git ls-remote --exit-code "$REMOTE" "refs/tags/$TAG^{}" | cut -f1)" = "$SHA"
git status --short
```

Report post-push verification outside the tested commit. Include both remote refs, SHA, previous good SHA and evidence path. Carry the receipt into the next log. For a separately authorized rollback of this latest unit propose `git revert "$SHA"` on a recovery branch and repeat verification. Never auto-revert.

## Stop condition
Stop after U08. If any check, push or verification fails, report BLOCKED with the last verified SHA and resume this unit after repair. Only on acceptance report ACCEPTED. Identify U09 as next without starting it.
