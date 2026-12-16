# MacroPulse Phase 2 · Start here

解压后保留整个 MacroPulse_Phase2 文件夹，放到 ~/Developer/macro-pulse/prompts/ 下。保留原 MacroPulse_Upgrade 目录。只在决定开始时把下面的英文指令发给 CC。单独阅读计划不会授权执行。

## 仅做 U13 审计

```text
Read prompts/MacroPulse_Phase2/00_START.md and execute U13 only. Apply the common contract and U13 prompt. Use safe read-only provider probes and local diagnostics. Complete the U13 tests and Git checkpoint. Stop before U14.
```

## 第一批 U13–U16

```text
Read prompts/MacroPulse_Phase2/00_START.md. Execute U13 through U16 in order under its common contract and individual prompts, resuming at the first unaccepted unit. Permit isolated local development imports only. Verify every checkpoint before starting the next unit. Stop after U16 for visual review. No production changes, paid calls or deployment.
```

## Common contract

Work only in ~/Developer/macro-pulse with ~/venvs/mp-dev. Read MacroPulse_Plan.md and the chosen unit file. Respect the repository contracts, existing S-series plan, pinned API schemas and original U01–U12 features including U04.1. Stop at the requested boundary. Additional units U17–U20 require a later user decision. No automatic schedule, push to main, merge, production write or deployment.

Use origin/innovationlab-upgrade if still the verified non-deploying destination, RUN r20261215a. Verify U12 at 4ddeab4b1c255620d06f8490f8f58fdca1cc965a and previous unit tag against remote history before editing. Inspect working tree, preserve unrelated work, handle a pre-existing untracked receipt without deleting or staging it. Detect existing accepted units before doing work. Never silently rewind or move a tag.

Read only needed files. Use one main agent and up to two independent workers if available and justified, with disjoint file ownership. Only the main agent runs imports, Git operations and final checks. Keep U13 single-agent. No concurrent units. Avoid duplicated broad scans and paid provider calls. End each unit with its existing checkpoint report only.

For local data changes confirm the local database target without logging credentials, snapshot the relevant tables, use isolated staging and immutable batches, check counts, uniqueness and idempotency, and exercise recovery on an isolated copy. Never change production or run destructive migrations. No masked or raw credential values in evidence, logs, URLs, traces or screenshots. Do not commit raw provider archives or local configuration. Separate permission to write local data from permission to publish data.

Use the linked skills directly. For every unit run focused checks, full python -m pytest, project lint and format checks, python -m macropulse.smoke and running browser checks on the integrated final state. Verify 1440×900 and 390×844. Re-run final gates after any code change. Distinguish third-party warnings, skipped gates and baseline failures. Never mark a required check passed when skipped. Evidence goes in evidence/<unit>/ with date, commands, versions, results, data snapshot, sanitized screenshots and recovery target. Update TASKS.md, STATUS.md, SESSION_STATE.md, docs/decisions.md and docs/CoBuildLog.md append-only. Never publish credentials, sensitive logs or database dumps.

A completed audit may document a blocked service. A data feature requires its specified real examples. If a mandatory gate fails, fix and retry safely or mark BLOCKED and stop before dependent work. Do not commit an incomplete checkpoint. If a push partly succeeds, inspect remote refs and retry only the missing operation with the tested commit. No forced updates. Only propose a rollback with a recovery branch and inverse commits. Keep post-push receipts outside the tested commit.

## Unit index

- [U13 · Source and Coverage Audit](U13_Source_and_Coverage_Audit.md)
- [U14 · Revision History and Replay](U14_Revision_History_and_Replay.md)
- [U15 · GDP Levels and International Rates](U15_GDP_Levels_and_International_Rates.md)
- [U16 · Dashboard and Research UX](U16_Dashboard_and_Research_UX.md)
- [U17 · Robust Inference and Reproduction](U17_Robust_Inference_and_Reproduction.md)
- [U18 · Rolling Fits and Break Tests](U18_Rolling_Fits_and_Break_Tests.md)
- [U19 · Briefing Evidence and Validation](U19_Briefing_Evidence_and_Validation.md)
- [U20 · Release Candidate and Recovery](U20_Release_Candidate_and_Recovery.md)
