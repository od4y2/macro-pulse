# U10 - Historical Replay and Releases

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
- [data](skills/data/SKILL.md)
- [interface](skills/interface/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

Read these local procedures relative to this prompt. Apply them directly if automatic discovery is unavailable. Return to checkpoint after smoke.

## Prior-state check
Confirm U09 was accepted and its verified remote tag points to starting HEAD. Keep U10 as the only active upgrade. Inspect existing work and deployment triggers. Record baseline checks, branch, RUN and starting SHA. Resolve conflicts with project contracts before editing.

## Objective
Show which observations were demonstrably available at a chosen cutoff.

## Allowed changes
State intended paths first. Limit changes to this objective, tests, documentation, evidence and persistent state.

## Implementation requirements
- Add an explicit historical cutoff separate from freshness. For each period select the latest confirmed public release at or before cutoff using documented timezone and date precision. Exclude unverifiable rows and report exclusions. Label incomplete archives.
- Add a latest releases panel on Overview using actual release dates only. Distinguish stored snapshots from public availability. Keep replay context visible in tables, charts, exports and cache keys. Restrict replay to verified coverage.
- Preserve units, dates, metadata, quality flags and missingness. Isolate synthetic fixtures.

## Tests and manual checks
1. Add focused normal, boundary, missing and invalid cases. Use January data published February 10 and revised March 15. Verify February 9 shows nothing, February 10 the initial release and March 15 the revision. Test unknown dates and toggling back to latest.
2. Run focused tests, then `python -m pytest` and `python -m macropulse.smoke` or documented equivalents.
3. Complete the running-app browser smoke procedure including this changed flow. Record commands, exit codes and observations. Fix and rerun failures before any checkpoint push.

## Acceptance criteria
- No future revision appears before its release. Without release metadata the affected feature explicitly reports unavailable history.
- All required tests and smoke checks pass. Update TASKS.md, STATUS.md, SESSION_STATE.md, docs/decisions.md and docs/CoBuildLog.md without deleting history. Record local results as pending remote verification.
- The remote branch and annotated tag resolve to the same tested commit.

## Do not do
Do not implement later units, rewrite unrelated architecture, invent data, commit secrets, bypass failed tests, force push, merge or deploy.

## Evidence and checkpoint
Save sanitized logs, captures or interaction notes, limitations and previous good SHA under `evidence/U10/`. Set REMOTE, BRANCH and RUN from the approved session. Stage explicit reviewed paths only with `git add -- <paths>`. Run each command separately and stop on any failure. Inspect staged changes before committing.

```bash
test -n "$REMOTE" && test -n "$BRANCH" && test -n "$RUN"
test "$(git branch --show-current)" = "$BRANCH"
git diff --cached --check
git diff --cached
git commit -m "U10: Historical Replay and Releases"
SHA=$(git rev-parse HEAD)
TAG="macropulse/$RUN/U10"
git push "$REMOTE" "HEAD:refs/heads/$BRANCH"
test "$(git ls-remote --exit-code "$REMOTE" "refs/heads/$BRANCH" | cut -f1)" = "$SHA"
git tag -a "$TAG" "$SHA" -m "U10 verified smoke checkpoint"
git push "$REMOTE" "refs/tags/$TAG"
test "$(git ls-remote --exit-code "$REMOTE" "refs/tags/$TAG^{}" | cut -f1)" = "$SHA"
git status --short
```

Report post-push verification outside the tested commit. Include both remote refs, SHA, previous good SHA and evidence path. Carry the receipt into the next log. For a separately authorized rollback of this latest unit propose `git revert "$SHA"` on a recovery branch and repeat verification. Never auto-revert.

## Stop condition
Stop after U10. If any check, push or verification fails, report BLOCKED with the last verified SHA and resume this unit after repair. Only on acceptance report ACCEPTED. Identify U11 as next without starting it.
