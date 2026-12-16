# U17 - Robust Inference and Reproduction

## Role and bounded context
Implement only U17 in the authorized batch. Read the corresponding Chinese plan section for the detailed scope.

## Read first
[Common contract](00_START.md) · [Plan](MacroPulse_Plan.md) · README.md · TASKS.md · STATUS.md · SESSION_STATE.md · docs/AuthoritativePlan.md · docs/Architecture.md · docs/DataGovernance.md · prompts/GlobalEngineeringContract.md · latest decisions and co-build log.

### Skills
- [checkpoint](skills/checkpoint/SKILL.md)
- [statistics](skills/statistics/SKILL.md)
- [data](skills/data/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

## Prior-state check
Verify U16 and its remote checkpoint. Record starting SHA, baseline and any pre-existing work. Reuse the current batch branch.

## Objective
Make every reported fit independently reproducible from an exported sample.

## Allowed changes
List intended paths first. Limit edits to the unit, tests, approved local data paths, documentation and sanitized evidence.

## Implementation requirements
Add sample and exclusion export, calendar-aligned lag controls and a common-sample option. Add classical versus HAC covariance with explicit bandwidth, kernel, finite-sample correction and critical value. Include residual diagnostics and sample limitations. No causal claims.

## Tests and manual checks
Recalculate coefficients and uncertainty with an independent implementation from row-level data, covering U12 models where reproducible. Test constant inputs, gaps, short windows and irregular spacing. Run every common gate after integration, including full pytest, lint, format, CLI smoke and desktop/mobile browser smoke.

## Acceptance criteria
Record tolerances and sample hashes. OLS coefficients match across covariance choices. Unsupported estimates are suppressed.

## Do not do
No unapproved external writes, production changes, paid calls, secret disclosures, synthetic live evidence or silent contract changes.

## Evidence and checkpoint
Save evidence/U17/ and update state documents. Inspect the staged diff and scan for secrets. Commit only reviewed paths with message "U17: Robust Inference and Reproduction". Push the tested commit to origin/innovationlab-upgrade. Create and push annotated tag macropulse/r20261215a/U17. Verify remote branch and peeled tag both equal HEAD. Retain U16 and any data snapshot as recovery points.

## Stop condition
Stop on a failed mandatory gate or at the authorized batch boundary. Continue only when accepted and the next unit is explicitly in scope.
