# U18 - Rolling Fits and Break Tests

## Role and bounded context
Implement only U18 in the authorized batch. Read the corresponding Chinese plan section for the detailed scope.

## Read first
[Common contract](00_START.md) · [Plan](MacroPulse_Plan.md) · README.md · TASKS.md · STATUS.md · SESSION_STATE.md · docs/AuthoritativePlan.md · docs/Architecture.md · docs/DataGovernance.md · prompts/GlobalEngineeringContract.md · latest decisions and co-build log.

### Skills
- [checkpoint](skills/checkpoint/SKILL.md)
- [statistics](skills/statistics/SKILL.md)
- [interface](skills/interface/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

## Prior-state check
Verify U17 and its remote checkpoint. Record starting SHA, baseline and any pre-existing work. Reuse the current batch branch.

## Objective
Assess stability of US unemployment and inflation associations across time.

## Allowed changes
List intended paths first. Limit edits to the unit, tests, approved local data paths, documentation and sanitized evidence.

## Implementation requirements
Use a documented calendar window, minimum observations and prior 2008 split. Distinguish joint Chow restrictions from a slope interaction. Document assumptions, serial dependence and multiple testing. Show actual periods and n.

## Tests and manual checks
Test known break, no break, insufficient degrees of freedom, gaps, rank deficiency and US annual data. Verify reference calculations. Run every common gate after integration, including full pytest, lint, format, CLI smoke and desktop/mobile browser smoke.

## Acceptance criteria
No claim of structural change based only on different signs or separate interval overlap. Insufficient evidence is labeled.

## Do not do
No unapproved external writes, production changes, paid calls, secret disclosures, synthetic live evidence or silent contract changes.

## Evidence and checkpoint
Save evidence/U18/ and update state documents. Inspect the staged diff and scan for secrets. Commit only reviewed paths with message "U18: Rolling Fits and Break Tests". Push the tested commit to origin/innovationlab-upgrade. Create and push annotated tag macropulse/r20261215a/U18. Verify remote branch and peeled tag both equal HEAD. Retain U17 and any data snapshot as recovery points.

## Stop condition
Stop on a failed mandatory gate or at the authorized batch boundary. Continue only when accepted and the next unit is explicitly in scope.
