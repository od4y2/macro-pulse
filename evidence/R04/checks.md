# R04 checks — review dispositions + gate results

RUN refactor-20261217 · contract evidence/R04/contract.md (§7 amendments).

## Agent C read-only review dispositions (11 findings)

| # | Finding | Disposition |
|---|---|---|
| C#1 | Hard revision acquisition would st.stop every protected AppTest journey (mocks 404 unknown paths) | RESOLVED — 404-tolerant acquisition → DATASET_REVISION=None unpinned legacy run; placed AFTER health() so the full-outage bounded-attempt pin holds; data-fetch failures still render _render_query_failure (§7A). Verified: 91 protected dashboard tests passed. |
| C#2 | HIGH: test_pairing.py:907 + test_indexing.py:522 pin order-dependent first-wins on conflicting equal vintages; delegation to resolve_latest raises conflicting_values → breaks protected tests; no amendment declared | RESOLVED — the seven DECLARED protected-test amendments (§7C): 3 first-wins tests renamed to expect conflicting_values under BOTH orders; 4 kitchen-sink fixtures shifted to distinct vintages (assertions unchanged). Stricter E4 behavior, not a weakening; 286 amended-file tests passed. |
| C#3 | 409 must carry X-Dataset-Revision (current) so the client can re-acquire | RESOLVED — HTTPException headers param; probe-confirmed on all four list routes. |
| C#4 | Frozen "13 fetch sites" was an undercount | RESOLVED — recount = 18 (16 fetch_observations + fetch_countries + fetch_indicators); all threaded (§7D). |
| C#5 | Availability must precede mixed_units (a future unreleased vintage must not poison a historical read) | RESOLVED — rule order source → availability → units, checked on survivors (§2 rule 1). |
| C#6 | ambiguous_source must be reachable; malformed scan must run first | RESOLVED — verified in vintage.py; B's suite exercises both. |
| C#7 | TRUNCATE lock semantics | RESOLVED (mechanism) — ACCESS EXCLUSIVE + statement trigger bumps in the same txn; no lost increment. RESIDUAL: heavy TRUNCATE contention is operational → R08 refresh-worker scope. |
| C#8 | Physical restore / Neon branch preserves dbname+OID → namespace unchanged | DOCUMENTED LIMITATION — namespace discriminates LOGICAL restores only; generation still advances on write so drift is still detected. Disclosed in summary + DatabaseContract.md. |
| C#9 | SQLite has no triggers → constant revision | DOCUMENTED — non-PG is test-only convenience; the cross-process guarantee is PostgreSQL-only; in-memory acceptance FORBIDDEN and not claimed. |
| C#10 | Overlapping-row writers may deadlock on the single generation row | DOCUMENTED RESIDUAL — PG aborts one (retryable); retry OWNER = R08 refresh worker; R04 adds no retry loop. FK KEY SHARE vs catalog UPDATE noted for R08. |
| C#11 | row.get avoids KeyError; vintage stays ISO-string strict > | RESOLVED — verified in vintage.py; B's malformed/unparseable-vintage tests pass. |

## Main integration amendments (§7, declared — NOT weakenings)

- B: same-series indicator partition in the selector (cross-indicator rows are
  different measurements, never conflicts); deterministic projection back to
  the unchanged (country, period) key; single-indicator behavior byte-identical.
- C: seven protected-test amendments (3 first-wins → conflict-rejected under
  BOTH orders, renamed; 4 kitchen-sink fixtures shifted to distinct vintages,
  assertions UNCHANGED). Full list + rationale in contract §7C. Such
  same-identity duplicates are impossible in the governed store
  (uq_observation_identity) — defensive paths only; staging has ZERO
  multi-source latest groups (read-only verified).
- tests/test_db_models.py table-set pin 14→15 (R03 precedent; `==` UNCHANGED).

## Gate results (frozen §5 order; final candidate)

| Gate | Result | Evidence |
|---|---|---|
| Focused server mechanism (main, during dev) | 98 passed 9.70s | PRIV/r04_focused_server.log |
| Server probe (real PG, 2 DBs) | 57/57 ALL_TRUE | PRIV/r04_server_probe.py |
| Main independent verify of A+B focused | 610 passed 41.15s | PRIV/r04_verify_ab.log |
| E4 amendments (pairing/indexing/u15) | 286 passed 0.38s | PRIV/r04_e4_green2.log |
| Protected dashboard AppTest | 91 passed 27.03s | PRIV/r04_dashboard_protected.log |
| Negatives-first guard matrix | satisfied in R01 (13-check verify before EVERY destructive op; re-verified 16/16 this unit) | R01 evidence + verify_cluster.py |
| Additive-migration matrix (disposable ONLY) | 114/114 ALL_TRUE | PRIV/r04_migration.log |
| **FULL pytest (mandatory, once, unchanged final candidate)** | **3078 passed, exit 0, 285.77s** (attempt 1 — no repair needed) | PRIV/r04_full1.log |
| Post-suite leak scan | owned_count 1 (anchor), leaked_non_anchor [] | diag_leaks.py |
| Cluster identity | 16/16 ALL_TRUE | verify_cluster.py |
| CLI smoke | passed ({status: ok, data_mode: database}) | run_cli_smoke.py |
| ruff check + format (owned files) | ALL_RUFF_CLEAN | ruff |
| Browser smoke (7 mandated, NO_CAPTURE) | 7/7 executed, passed:true, 0 console/page/request errors, 0 paid, 373.4s | evidence/R04/smoke-report.json |
| Secret scan (staged patch) | REAL_SECRET_HARD_FAIL=0 (at checkpoint) | secret_scan.py |

Full-suite delta vs R03 (2928) = +150 = Agent B's new file exactly; zero
regressions; no test removed/weakened/skipped-concealed.

## Safety checks

- ZERO real paid requests (MockTransport in tests; service env strips LLM_* /
  MACROPULSE_PAID_*; browser briefingGenerationTriggered=false).
- Disposable :5439 ONLY for DB tests/migration/clone; pre-existing
  :5432/:5433/:5434/:5435 + Neon UNTOUCHED (staging read-only; never migrated —
  the browser smoke used a disposable migrated CLONE, dropped after smokes).
- U16.7 preserved: 103 releases_timeline regression tests green in the full
  suite; stable cutoff labels, four date kinds, no look-ahead, archive-only
  proxies, history==chart==CSV, TSTX 16:00Z semantics all pinned by the suite.
- S03/S13 wire shapes intact (schemas.py UNCHANGED; old-client no-pin tests).
- Additive migration only; NOT applied to any pre-existing environment.
- No secrets in responses/logs/evidence/Git (scan at checkpoint).