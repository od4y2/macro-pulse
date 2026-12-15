# U12 - Integration and Rollback Rehearsal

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
- [statistics](skills/statistics/SKILL.md)
- [briefing](skills/briefing/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

Read these local procedures relative to this prompt. Apply them directly if automatic discovery is unavailable. Return to checkpoint after smoke.

## Prior-state check
Confirm U11 was accepted and its verified remote tag points to starting HEAD. Keep U12 as the only active upgrade. Inspect existing work and deployment triggers. Record baseline checks, branch, RUN and starting SHA. Resolve conflicts with project contracts before editing.

## Objective
Verify the complete upgrade and produce a reviewable release candidate.

## Allowed changes
State intended paths first. Limit changes to this objective, tests, documentation, evidence and persistent state.

## Implementation requirements
- Run a first-visit journey through Overview, Country, Comparison, Research, Provenance, Replay and Briefing. Reconcile shared values and filters. Review methodology, limitations, accessibility and mobile layouts. Update the operator guide and release notes.
- In a disposable detached worktree at the previous verified checkpoint run its smoke suite and record the result. Confirm the main working tree remains untouched. List every prior remote tag and SHA, remaining limitations and any live checks still outstanding.
- Preserve units, dates, metadata, quality flags and missingness. Isolate synthetic fixtures.

## Tests and manual checks
1. Add focused normal, boundary, missing and invalid cases. Test cold start, sparse data, API outage, stale cache, unavailable vintages, invalid AI response and a complete healthy journey. Verify each previous remote tag against evidence and run the full current suite again.
2. Run focused tests, then `python -m pytest` and `python -m macropulse.smoke` or documented equivalents.
3. Complete the running-app browser smoke procedure including this changed flow. Record commands, exit codes and observations. Fix and rerun failures before any checkpoint push.

## Acceptance criteria
- The release candidate has reproducible evidence and a tested recovery path. No automatic merge, public deployment or production rollback.
- All required tests and smoke checks pass. Update TASKS.md, STATUS.md, SESSION_STATE.md, docs/decisions.md and docs/CoBuildLog.md without deleting history. Record local results as pending remote verification.
- The remote branch and annotated tag resolve to the same tested commit.

## Do not do
Do not implement later units, rewrite unrelated architecture, invent data, commit secrets, bypass failed tests, force push, merge or deploy.

## Evidence and checkpoint
Save sanitized logs, captures or interaction notes, limitations and previous good SHA under `evidence/U12/`. Set REMOTE, BRANCH and RUN from the approved session. Stage explicit reviewed paths only with `git add -- <paths>`. Run each command separately and stop on any failure. Inspect staged changes before committing.

```bash
test -n "$REMOTE" && test -n "$BRANCH" && test -n "$RUN"
test "$(git branch --show-current)" = "$BRANCH"
git diff --cached --check
git diff --cached
git commit -m "U12: Integration and Rollback Rehearsal"
SHA=$(git rev-parse HEAD)
TAG="macropulse/$RUN/U12"
git push "$REMOTE" "HEAD:refs/heads/$BRANCH"
test "$(git ls-remote --exit-code "$REMOTE" "refs/heads/$BRANCH" | cut -f1)" = "$SHA"
git tag -a "$TAG" "$SHA" -m "U12 verified smoke checkpoint"
git push "$REMOTE" "refs/tags/$TAG"
test "$(git ls-remote --exit-code "$REMOTE" "refs/tags/$TAG^{}" | cut -f1)" = "$SHA"
git status --short
```

Report post-push verification outside the tested commit. Include both remote refs, SHA, previous good SHA and evidence path. Carry the receipt into the next log. For a separately authorized rollback of this latest unit propose `git revert "$SHA"` on a recovery branch and repeat verification. Never auto-revert.

## Stop condition
Stop after U12. If any check, push or verification fails, report BLOCKED with the last verified SHA and resume this unit after repair. Only on acceptance report ACCEPTED. End the upgrade sequence and await release review.
