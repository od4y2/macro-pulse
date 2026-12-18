# R08.1 independent review and acceptance

2026-12-18 UTC · PREV 5106647913685347c96d06a0d45f1499454313f9 · isolated refactor branch · remote pending at commit.

## Corrections

- R06. On a pinned Generate click, a changed or unreadable revision after POST withholds the response without another POST. The client cannot prove a server evidence revision. Legacy reads remain unpinned.
- R07. Scheduled refresh rejects mismatched system, series or economy, non-real evidence, invalid UTC timestamps and invalid date types before raw persistence. The duplicate-period normalization contract is unchanged.
- R08. Register guarded teardown immediately after creation. Engine setup or disposal failures now still invoke guarded cleanup. Worker isolation tests arrange their own prior writes and use the provisioned prefix.
- R01 guard. Two R04 teardown errors in the first run (3349 passed) left owned temporary databases. A closed connection counted as 1 in the original transaction and 0 after rollback. Recheck activity in a fresh read transaction during bounded drain. No forced disconnect. The two databases were confirmed idle and removed by the guard.

## Verification

- Python 3.13.14 mp-dev, isolated PostgreSQL. python -m pytest -q -p no:cacheprovider. Final result: 3350 passed, 2 warnings in 215.74s (0:03:35). Candidate diff SHA-256 before documentation: 4fc41486830c025f58f593094e1aa34366456897a80af1ff1883e059667219d2.
- Ruff check and format on eight changed Python files, git diff --check. New regressions cover revision changes and outages, rejected series, cleanup faults and stale activity.
- macropulse.smoke returned ok/database. Read-only staging copy into guarded disposable clone, 13 tables, 56,831 rows. U16.2 pins. scripts/smoke_browser.js ran cold-1, u11-briefing, u12-integration and u167-releases-timeline, 39 steps, zero page/console/request errors. No media capture or briefing POST. The reporting wrapper looked up name instead of session after execution. Verified the original passing JSON and logs directly. Browser code and application were unchanged by the subsequent test-only drain fix.
- No migrations, deployment, live provider or paid model calls. Remote identity and final cleanup recorded privately after acceptance.
