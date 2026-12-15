# U04 - Overview and Navigation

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
- [interface](skills/interface/SKILL.md)
- [data](skills/data/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

Read these local procedures relative to this prompt. Apply them directly if automatic discovery is unavailable. Return to checkpoint after smoke.

## Prior-state check
Confirm U03 was accepted and its verified remote tag points to starting HEAD. Keep U04 as the only active upgrade. Inspect existing work and deployment triggers. Record baseline checks, branch, RUN and starting SHA. Resolve conflicts with project contracts before editing.

## Objective
Make the first screen useful with a clear path into existing tools.

## Allowed changes
State intended paths first. Limit changes to this objective, tests, documentation, evidence and persistent state.

## Implementation requirements
- Add Overview as the entry point. Group existing tools under Explore, Research, Briefing and Methodology as applicable. Preserve old navigation and state. Move localhost and developer diagnostics out of the public sidebar while retaining a useful service status.
- Select a covered economy and verified growth, inflation, unemployment and policy rate series where available. Show latest value, period, unit, comparable previous change and source link. Use percentage points for rate differences. Add a ten-year trend and a route to the existing briefing. No placeholder figures.
- Preserve units, dates, metadata, quality flags and missingness. Isolate synthetic fixtures.

## Tests and manual checks
1. Add focused normal, boundary, missing and invalid cases. Test a missing rate, different latest periods, one observation, country switch, narrow layout and return from each original tab. Check 4.1% minus 3.9% displays +0.2 pp on a fixture.
2. Run focused tests, then `python -m pytest` and `python -m macropulse.smoke` or documented equivalents.
3. Complete the running-app browser smoke procedure including this changed flow. Record commands, exit codes and observations. Fix and rerun failures before any checkpoint push.

## Acceptance criteria
- Every visible card is traceable or explicitly unavailable. The first view works without a key or AI request.
- All required tests and smoke checks pass. Update TASKS.md, STATUS.md, SESSION_STATE.md, docs/decisions.md and docs/CoBuildLog.md without deleting history. Record local results as pending remote verification.
- The remote branch and annotated tag resolve to the same tested commit.

## Do not do
Do not implement later units, rewrite unrelated architecture, invent data, commit secrets, bypass failed tests, force push, merge or deploy.

## Evidence and checkpoint
Save sanitized logs, captures or interaction notes, limitations and previous good SHA under `evidence/U04/`. Set REMOTE, BRANCH and RUN from the approved session. Stage explicit reviewed paths only with `git add -- <paths>`. Run each command separately and stop on any failure. Inspect staged changes before committing.

```bash
test -n "$REMOTE" && test -n "$BRANCH" && test -n "$RUN"
test "$(git branch --show-current)" = "$BRANCH"
git diff --cached --check
git diff --cached
git commit -m "U04: Overview and Navigation"
SHA=$(git rev-parse HEAD)
TAG="macropulse/$RUN/U04"
git push "$REMOTE" "HEAD:refs/heads/$BRANCH"
test "$(git ls-remote --exit-code "$REMOTE" "refs/heads/$BRANCH" | cut -f1)" = "$SHA"
git tag -a "$TAG" "$SHA" -m "U04 verified smoke checkpoint"
git push "$REMOTE" "refs/tags/$TAG"
test "$(git ls-remote --exit-code "$REMOTE" "refs/tags/$TAG^{}" | cut -f1)" = "$SHA"
git status --short
```

Report post-push verification outside the tested commit. Include both remote refs, SHA, previous good SHA and evidence path. Carry the receipt into the next log. For a separately authorized rollback of this latest unit propose `git revert "$SHA"` on a recovery branch and repeat verification. Never auto-revert.

## Stop condition
Stop after U04. If any check, push or verification fails, report BLOCKED with the last verified SHA and resume this unit after repair. Only on acceptance report ACCEPTED. Identify U05 as next without starting it.
