# U19 - Briefing Evidence and Validation

## Role and bounded context
Implement only U19 in the authorized batch. Read the corresponding Chinese plan section for the detailed scope.

## Read first
[Common contract](00_START.md) · [Plan](MacroPulse_Plan.md) · README.md · TASKS.md · STATUS.md · SESSION_STATE.md · docs/AuthoritativePlan.md · docs/Architecture.md · docs/DataGovernance.md · prompts/GlobalEngineeringContract.md · latest decisions and co-build log.

### Skills
- [checkpoint](skills/checkpoint/SKILL.md)
- [briefing](skills/briefing/SKILL.md)
- [data](skills/data/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

## Prior-state check
Verify U18 and its remote checkpoint. Record starting SHA, baseline and any pre-existing work. Reuse the current batch branch.

## Objective
Make briefing claims auditable for a specific country, data version and cutoff.

## Allowed changes
List intended paths first. Limit edits to the unit, tests, approved local data paths, documentation and sanitized evidence.

## Implementation requirements
Preserve fallback and audit logs. Reconcile every number, period, unit and transformation with evidence. Isolate app-provider configuration from the CC launcher. Disable unsupported historical claims. Only with separate approval run one capped real request without automatic retries.

## Tests and manual checks
Exercise timeout, stale results, wrong units, fabricated numbers, missing historical releases, conflicting indicators and provider failure using offline stubs. Run every common gate after integration, including full pytest, lint, format, CLI smoke and desktop/mobile browser smoke.

## Acceptance criteria
Offline claims and failure handling pass. Report live status separately as NOT VERIFIED until an authorized real run succeeds. Never report simulated success as live.

## Do not do
No unapproved external writes, production changes, paid calls, secret disclosures, synthetic live evidence or silent contract changes.

## Evidence and checkpoint
Save evidence/U19/ and update state documents. Inspect the staged diff and scan for secrets. Commit only reviewed paths with message "U19: Briefing Evidence and Validation". Push the tested commit to origin/innovationlab-upgrade. Create and push annotated tag macropulse/r20261215a/U19. Verify remote branch and peeled tag both equal HEAD. Retain U18 and any data snapshot as recovery points.

## Stop condition
Stop on a failed mandatory gate or at the authorized batch boundary. Continue only when accepted and the next unit is explicitly in scope.
