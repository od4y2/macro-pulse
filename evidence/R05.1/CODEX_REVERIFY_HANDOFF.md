# Independent re-verification · stop before R06

Start at R05 14901f6a60efd91540b2235e5d3a78f35409abcd. Resolve candidate using macropulse/refactor-20261217/R05.1^{} and compare against the private R05.1 receipt. Review the [issue matrix and symbols](corrections.md) and [gate results](verification.md). Use git diff --name-status between those two points for the exact file list. No production write or live AI verification is needed.

1. Simulate HTTP 503, then a valid revision, then HTTP 404 on the same session. Only the middle response may proceed to panel reads. Explicit legacy before any success must show a warning.
2. Mock a nonempty country page with pin A and header B, then A with a missing identity. Expect errors, no cache hit after recovery. A confirmed zero with matching pin succeeds.
3. Compare 2024-04-25T00:00Z and 2024-04-25T08:00+08:00. Expect retrieval_proxy in both annual policies and no confirmed release. Verify the mean of months 1–12 stays 6.5.
4. Inject only a fictional metering contract. At limit, compare the counter's complete payload with MockTransport's captured request and check the output cap. Above limit, wrong endpoint, missing policy, or provider extras must never reach transport. Audit the assumption that any future provider's cap includes all billable reasoning.
5. Use the guarded disposable fixture with a fresh session per request. Generate once with mock transport, repeat the key, advance generation keeping schema constant, repeat key again. Expect one outbound mock, replay, then 409. Missing seed must disable generation.
6. Compare identical rows under two snapshots. Only research_run_id should change between the two identifiers. Check source permutations, unknown code SHA, legacy CSV bytes and signed delta.
7. Mock failed DROP and interrupted ownership deletion separately. Confirm ownership survives the first and absence-only reconciliation completes the second with exactly one DROP. Do not run destructive tests against any existing database.

Residual scope: no real provider approval, intraday market support, permanent version archive, deployment, live DB upgrade or independent certification. R06–R10 remain unstarted. Code recovery target is R05. No schema rollback is required by this patch. Any revert requires separate authorization.

## Application and test delta

- app/dashboard.py
- src/macropulse/analysis/aggregation.py
- src/macropulse/analysis/publication.py
- src/macropulse/analysis/research.py
- src/macropulse/api/briefing.py
- src/macropulse/briefing/guard.py
- src/macropulse/briefing/llm.py
- src/macropulse/views/client.py
- src/macropulse/views/fetch.py
- src/macropulse/views/replay.py
- tests/refactor_db_guard.py
- tests/test_r01_database_safety.py
- tests/test_r02_pagination.py
- tests/test_r03_paid_boundary.py
- tests/test_r04_snapshot.py
- tests/test_r05_research_parity.py
