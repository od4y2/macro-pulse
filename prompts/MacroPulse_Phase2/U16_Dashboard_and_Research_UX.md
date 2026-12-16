# U16 - Dashboard and Research UX

## Role and bounded context
Implement only U16 in the authorized batch. Read the corresponding Chinese plan section for the detailed scope.

## Read first
[Common contract](00_START.md) · [Plan](MacroPulse_Plan.md) · README.md · TASKS.md · STATUS.md · SESSION_STATE.md · docs/AuthoritativePlan.md · docs/Architecture.md · docs/DataGovernance.md · prompts/GlobalEngineeringContract.md · latest decisions and co-build log.

### Skills
- [checkpoint](skills/checkpoint/SKILL.md)
- [interface](skills/interface/SKILL.md)
- [data](skills/data/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

## Prior-state check
Verify U15 and its remote checkpoint. Record starting SHA, baseline and any pre-existing work. Reuse the current batch branch.

## Objective
Make dates, comparison basis and model results visible before long tables.

## Allowed changes
List intended paths first. Limit edits to the unit, tests, approved local data paths, documentation and sanitized evidence.

## Implementation requirements
Follow the U16 layout in the plan. Keep accessible native fallback text available without Plotly. Separate latest from common annual mode. Require twelve months for a full annual rate mean. Show incompatible coverage explicitly. Keep all three chart modes, country state, raw exports, metadata and keyboard navigation.

## Tests and manual checks
Check four cards and dates above the desktop fold, mobile controls, missing rates, failed chart bundle, mixed latest dates, 5 survey markers with 0/0/4 gap bridges and identical exported data. Capture before/after screens. Run every common gate after integration, including full pytest, lint, format, CLI smoke and desktop/mobile browser smoke.

## Acceptance criteria
Headline values and research results are visible before details. No clipped essential text or hidden fallback. Provide a local preview and stop at the first-batch boundary.

## Do not do
No unapproved external writes, production changes, paid calls, secret disclosures, synthetic live evidence or silent contract changes.

## Evidence and checkpoint
Save evidence/U16/ and update state documents. Inspect the staged diff and scan for secrets. Commit only reviewed paths with message "U16: Dashboard and Research UX". Push the tested commit to origin/innovationlab-upgrade. Create and push annotated tag macropulse/r20261215a/U16. Verify remote branch and peeled tag both equal HEAD. Retain U15 and any data snapshot as recovery points.

## Stop condition
Stop on a failed mandatory gate or at the authorized batch boundary. Continue only when accepted and the next unit is explicitly in scope.
