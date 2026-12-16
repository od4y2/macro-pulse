# U15 - GDP Levels and International Rates

## Role and bounded context
Implement only U15 in the authorized batch. Read the corresponding Chinese plan section for the detailed scope.

## Read first
[Common contract](00_START.md) · [Plan](MacroPulse_Plan.md) · README.md · TASKS.md · STATUS.md · SESSION_STATE.md · docs/AuthoritativePlan.md · docs/Architecture.md · docs/DataGovernance.md · prompts/GlobalEngineeringContract.md · latest decisions and co-build log.

### Skills
- [checkpoint](skills/checkpoint/SKILL.md)
- [data](skills/data/SKILL.md)
- [statistics](skills/statistics/SKILL.md)
- [interface](skills/interface/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

## Prior-state check
Verify U14 and its remote checkpoint. Record starting SHA, baseline and any pre-existing work. Reuse the current batch branch.

## Objective
Enable indexed cross-country GDP paths and an international policy-rate pilot.

## Allowed changes
List intended paths first. Limit edits to the unit, tests, approved local data paths, documentation and sanitized evidence.

## Implementation requirements
Use World Bank constant LCU levels, rebase independently to a positive common year. Keep growth and level IDs distinct. Verify all 10 economy mappings. Fetch BIS metadata before data. Keep national instrument, area, breaks, aggregation, native frequency and provenance explicit. Never splice non-equivalent definitions silently.

## Tests and manual checks
Check USA and China, unavailable years, missing and invalid base, monthly mean versus end-period, switch countries, export, idempotency and recovery. Run every common gate after integration, including full pytest, lint, format, CLI smoke and desktop/mobile browser smoke.

## Acceptance criteria
Two GDP paths share at least ten years and both equal 100 at base. At least two non-US policy rate series are source-verified. Provide a coverage table and definition notes.

## Do not do
No unapproved external writes, production changes, paid calls, secret disclosures, synthetic live evidence or silent contract changes.

## Evidence and checkpoint
Save evidence/U15/ and update state documents. Inspect the staged diff and scan for secrets. Commit only reviewed paths with message "U15: GDP Levels and International Rates". Push the tested commit to origin/innovationlab-upgrade. Create and push annotated tag macropulse/r20261215a/U15. Verify remote branch and peeled tag both equal HEAD. Retain U14 and any data snapshot as recovery points.

## Stop condition
Stop on a failed mandatory gate or at the authorized batch boundary. Continue only when accepted and the next unit is explicitly in scope.
