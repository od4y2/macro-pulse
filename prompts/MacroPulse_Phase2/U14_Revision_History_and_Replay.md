# U14 - Revision History and Replay

## Role and bounded context
Implement only U14 in the authorized batch. Read the corresponding Chinese plan section for the detailed scope.

## Read first
[Common contract](00_START.md) · [Plan](MacroPulse_Plan.md) · README.md · TASKS.md · STATUS.md · SESSION_STATE.md · docs/AuthoritativePlan.md · docs/Architecture.md · docs/DataGovernance.md · prompts/GlobalEngineeringContract.md · latest decisions and co-build log.

### Skills
- [checkpoint](skills/checkpoint/SKILL.md)
- [data](skills/data/SKILL.md)
- [interface](skills/interface/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

## Prior-state check
Verify U13 and its remote checkpoint. Record starting SHA, baseline and any pre-existing work. Reuse the current batch branch.

## Objective
Make one verifiable US real GDP revision chain usable in Revision Explorer and Historical Replay.

## Allowed changes
List intended paths first. Limit edits to the unit, tests, approved local data paths, documentation and sanitized evidence.

## Implementation requirements
Reuse the existing ALFRED path. Store GDPC1 quarterly snapshots separately from annual growth. Track release source, archive availability, observation date and ingestion separately. Never infer public timestamps from retrieval. Provide explicitly labeled archive-only mode when appropriate. Require confirmed event-to-vintage mapping for official replay. Keep source precision, definition and units comparable.

## Tests and manual checks
Use a real revised quarter and compare before release, after release and after revision. Test same-value vintages, date precision, cache keys, duplicate import, rollback and no look-ahead. Run every common gate after integration, including full pytest, lint, format, CLI smoke and desktop/mobile browser smoke.

## Acceptance criteria
Show two genuinely different values for the same quarter with source evidence and a verified as-of change. A verified archive view alone is PARTIAL for official replay.

## Do not do
No unapproved external writes, production changes, paid calls, secret disclosures, synthetic live evidence or silent contract changes.

## Evidence and checkpoint
Save evidence/U14/ and update state documents. Inspect the staged diff and scan for secrets. Commit only reviewed paths with message "U14: Revision History and Replay". Push the tested commit to origin/innovationlab-upgrade. Create and push annotated tag macropulse/r20261215a/U14. Verify remote branch and peeled tag both equal HEAD. Retain U13 and any data snapshot as recovery points.

## Stop condition
Stop on a failed mandatory gate or at the authorized batch boundary. Continue only when accepted and the next unit is explicitly in scope.
