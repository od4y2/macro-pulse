# U13 - Source and Coverage Audit

## Role and bounded context
Implement only U13 in the authorized batch. Read the corresponding Chinese plan section for the detailed scope.

## Read first
[Common contract](00_START.md) · [Plan](MacroPulse_Plan.md) · README.md · TASKS.md · STATUS.md · SESSION_STATE.md · docs/AuthoritativePlan.md · docs/Architecture.md · docs/DataGovernance.md · prompts/GlobalEngineeringContract.md · latest decisions and co-build log.

### Skills
- [checkpoint](skills/checkpoint/SKILL.md)
- [data](skills/data/SKILL.md)
- [smoke](skills/smoke/SKILL.md)

## Prior-state check
Verify U12 and its remote checkpoint. Record starting SHA, baseline and any pre-existing work. Reuse the current batch branch.

## Objective
Identify exactly which inputs are usable, absent or misconfigured before expanding scope.

## Allowed changes
List intended paths first. Limit edits to the unit, tests, approved local data paths, documentation and sanitized evidence.

## Implementation requirements
Use the existing ingestion paths for minimal read-only checks. Probe FRED GDPC1 metadata, vintage dates and two snapshots, World Bank NY.GDP.MKTP.KN pagination and BIS WS_CBPOL structure and sample. Check local DB identity, not production. Never send a key to a new host. Produce a coverage and source matrix, the three denominators defined in the plan, license questions, safe setup steps, and cold/warm baselines. Correct unsupported price-puzzle wording in the audit notes.

## Tests and manual checks
Include missing key, access refusal, rate limit, empty history, expected sparse survey and pagination cases. Validate 3620/8126 against the frozen report and explain live changes. Run every common gate after integration, including full pytest, lint, format, CLI smoke and desktop/mobile browser smoke.

## Acceptance criteria
Every dependency has an evidenced readiness state and next action. No DB writes. A blocked live dependency prevents downstream activation.

## Do not do
No unapproved external writes, production changes, paid calls, secret disclosures, synthetic live evidence or silent contract changes.

## Evidence and checkpoint
Save evidence/U13/ and update state documents. Inspect the staged diff and scan for secrets. Commit only reviewed paths with message "U13: Source and Coverage Audit". Push the tested commit to origin/innovationlab-upgrade. Create and push annotated tag macropulse/r20261215a/U13. Verify remote branch and peeled tag both equal HEAD. Retain U12 and any data snapshot as recovery points.

## Stop condition
Stop on a failed mandatory gate or at the authorized batch boundary. Continue only when accepted and the next unit is explicitly in scope.
