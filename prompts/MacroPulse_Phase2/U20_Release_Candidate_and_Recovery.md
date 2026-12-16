# U20 - Release Candidate and Recovery

## Role and bounded context
Implement only U20 in the authorized batch. Read the corresponding Chinese plan section for the detailed scope.

## Read first
[Common contract](00_START.md) · [Plan](MacroPulse_Plan.md) · README.md · TASKS.md · STATUS.md · SESSION_STATE.md · docs/AuthoritativePlan.md · docs/Architecture.md · docs/DataGovernance.md · prompts/GlobalEngineeringContract.md · latest decisions and co-build log.

### Skills
- [checkpoint](skills/checkpoint/SKILL.md)
- [interface](skills/interface/SKILL.md)
- [data](skills/data/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

## Prior-state check
Verify U19 and its remote checkpoint. Record starting SHA, baseline and any pre-existing work. Reuse the current batch branch.

## Objective
Produce a locally reviewable candidate and a release decision without deploying.

## Allowed changes
List intended paths first. Limit edits to the unit, tests, approved local data paths, documentation and sanitized evidence.

## Implementation requirements
Recheck prior tags and unit receipts. Reuse U13 timing methodology. Check data permissions, attribution, secrets, app readiness and residual risks. Rehearse prior-code recovery and isolated database recovery independently.

## Tests and manual checks
Exercise the full desktop and mobile journey, chart failure, source outage, stale caches and export parity. Verify previous snapshot restore and unchanged production. Run every common gate after integration, including full pytest, lint, format, CLI smoke and desktop/mobile browser smoke.

## Acceptance criteria
Deliver the release matrix, unresolved risks, performance comparisons and recovery evidence. A release with unresolved critical risks is NO-GO. Stop without merging, publishing or scheduling.

## Do not do
No unapproved external writes, production changes, paid calls, secret disclosures, synthetic live evidence or silent contract changes.

## Evidence and checkpoint
Save evidence/U20/ and update state documents. Inspect the staged diff and scan for secrets. Commit only reviewed paths with message "U20: Release Candidate and Recovery". Push the tested commit to origin/innovationlab-upgrade. Create and push annotated tag macropulse/r20261215a/U20. Verify remote branch and peeled tag both equal HEAD. Retain U19 and any data snapshot as recovery points.

## Stop condition
Stop on a failed mandatory gate or at the authorized batch boundary. Continue only when accepted and the next unit is explicitly in scope.
