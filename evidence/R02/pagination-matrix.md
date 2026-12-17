# R02 · Data Integrity and Pagination — pagination matrix (audit A1)

RUN refactor-20261217 · BRANCH codex/macropulse-refactor-20261217 ·
PREV(R02) b5917c924d25926ffff517636b37da73d9936065 (verified R01 tag peeled).
Contract: evidence/R02/contract.md (frozen before parallel work).

## 1. The defect (A1) and the negatives-first proof

`QueryServiceClient._get_all` (legacy `src/macropulse/views/client.py:146–184`)
broke on an empty page **before** consulting the announced total:

```
rows.extend(page); offset += len(page)
if not page: break          # <-- breaks BEFORE reading X-Total-Count
announced = response.headers.get("X-Total-Count") ...
```

So a first page of 100 rows announcing **101**, followed by an empty page,
silently returned a **100-row partial** — a truncated list served as complete
data (and cacheable/exportable). Audit A1 also flags the per-request independent
count/offset in `routes.py:230–242` (snapshot race — deferred to R04).

**Negatives-first proof** (private `r02_negatives_first.py`, OLD client loaded
from `git PREV` vs NEW worktree client, identical `httpx.MockTransport`):

| scenario | OLD client (PREV) | NEW client (R02) |
|---|---|---|
| 100 rows announced 101, next page empty (page_size 50) | **RETURNED 100** (silent partial / BUG) | **RAISED QueryServiceError** (incomplete rejected) |
| announce 5, serve 2, then empty (page_size 2) | **RETURNED 2** (silent partial / BUG) | **RAISED QueryServiceError** |

`NEGATIVES_FIRST_PROOF: PASS`. B's `test_r02_a1_truncation_100_announced_101_raises`
(parametrized over all four routes) asserts `pytest.raises` — a returned 100-row
list fails with DID NOT RAISE, so the test genuinely catches A1 and the fix
resolves it.

## 2. The completeness contract (implemented in client.py)

`_get_all(path, params, *, identity_keys=())` returns a **complete verified list
or raises `QueryServiceError`**; the whole accumulator is discarded on any
violation (no partial yield, no failure sentinel). `st.cache_data` stores no
exceptions, so only complete lists reach the cache/export.

- **Total pin**: parse one nonnegative int from `X-Total-Count` on page one;
  require equality on every later page (missing/different → count-drift raise).
- **Advance** offset by actual `len(page)` until `offset == expected_total`.
- **Zero total + empty first page** → `[]` (legitimate empty, distinct from failure).
- **Reject**: early empty/nonprogress (`len==0` while `offset<total`), oversized
  page (`len>page_size`), overrun (`offset>total`, message contains `more rows`),
  malformed body (non-list JSON / decode error), malformed/negative count.
- **Identity collisions** (within/across pages, even with changed non-identity
  values) → raise + discard. Identity tuples:

| route | identity tuple |
|---|---|
| `/countries` | `(iso3,)` |
| `/indicators` | `(indicator_id,)` |
| `/observations` | `(indicator_id, country_iso3, period, vintage, source.system, source.code, source.role)` |
| `/metrics` | `(metric_key, country_iso3, period)` |

- **X-Dataset-Revision reader** (reserved for R04): pin from page one if present;
  reject a later change/disappearance, or an appearance after an unpinned page
  one. R02 routes do **not** emit it.

## 3. routes.py /metrics count-consistency fix (main)

`list_metrics` announced `query.count()` over **all** matching `DerivedMetric`
rows but **skipped** version-less rows when assembling output (S13: never invent
a version). With out-of-contract version-less rows, count > served, so a strict
client could never reach the exact total. Fix: restrict the query itself to
versioned rows — `db.query(DerivedMetric).filter(DerivedMetric.versions.any())` —
so **count == served** and offsets stay stable. The per-row `version is None`
skip remains a defensive no-op. MetricOut shape and the skip-version-less
semantics are preserved. No version-less metric fixture exists in the suite;
ORM-level derive tests (`test_derive_engine`/`test_gates`/`test_release`) query
the model directly and are unaffected by the HTTP query change.

## 4. Adversarial test matrix (Agent B — tests/test_r02_pagination.py, 44 tests)

Black-box from the frozen contract; A's implementation never read; all fixtures
synthetic + isolated via `httpx.MockTransport` (zero live/network/DB/paid);
observation rows carry `evidence_label="synthetic"`. **Measured: 44 passed**
(integrated focused run, exit 0).

| category | test IDs | outcome |
|---|---|---|
| A1 truncation ×4 routes | `a1_truncation_100_announced_101_raises[countries/indicators/observations/metrics]` | PASS (raise, no partial) |
| negative count | `negative_total_count_raises` | PASS |
| count drift across pages | `changed_total_count_across_pages_drift_raises` | PASS |
| missing count, nonempty first page ×4 | `missing_total_on_nonempty_first_page_raises[4 routes]` | PASS (fail closed) |
| malformed count | `malformed_total_count_raises[abc/12.5/"1 2"]` | PASS |
| duplicate identity within page ×4 | `duplicate_identity_within_page_raises[4 routes]` | PASS |
| duplicate identity across pages ×4 | `duplicate_identity_across_pages_discards_accumulator[4 routes]` | PASS (whole accumulator discarded) |
| malformed body | `malformed_body_raises[dict/scalar/decode]` | PASS |
| overrun | `overrun_more_rows_than_announced_raises` | PASS (match "more rows") |
| oversized page | `oversized_page_larger_than_page_size_raises` | PASS |
| early empty / nonprogress | `early_empty_before_total_nonprogress_raises` | PASS |
| exact multiple, no extra fetch | `exact_multiple_no_extra_fetch_beyond_total` | PASS (1000 rows, 2 calls) |
| short continuation | `short_continuation_last_page_shorter_succeeds` | PASS (5 rows, 3 calls) |
| empty dataset ×4 | `empty_dataset_total_zero_succeeds[4 routes]` | PASS ([], 1 call) |
| revision pinned/consistent | `revision_pinned_and_consistent_succeeds` | PASS |
| revision change | `revision_change_on_later_page_raises` | PASS |
| revision disappearance | `revision_disappearance_on_later_page_raises` | PASS |
| revision absent→appears | `revision_absent_page_one_appears_later_raises` | PASS |
| revision absent throughout | `revision_absent_throughout_succeeds_no_pin` | PASS |
| failed read → healthy retry | `failed_read_then_healthy_retry_succeeds_counts_fetches` | PASS (2+2=4 real fetches) |
| row count vs enumerated keys | `observation_row_count_matches_enumerated_keys` | PASS (7 keys, 3 calls) |
| economic: nulls + source identities | `multipage_observations_preserve_nulls_and_source_identities` | PASS (deep equality; nulls never zero-filled) |
| protected: string rows | `protected_string_rows_paginate_to_total` | PASS |
| protected: headerless empty | `protected_headerless_empty_first_page_returns_empty` | PASS |
| protected: dicts w/o identity overflow | `protected_dicts_without_identity_overflow_more_rows` | PASS |

## 5. Protected regression (immutable, must stay green)

`tests/test_views.py` + `tests/test_reliability.py` + `tests/test_api_service.py`
= **103 passed** at PREV baseline and at the integrated candidate. Combined
integrated focused run (103 protected + 44 B) = **147 passed, 1 warning, 10.08s**,
import identity pinned to worktree/src. The 1 warning is the pre-existing
third-party StarletteDeprecationWarning.

## 6. Documented tolerances (required by protected tests, not silent)

- **Best-effort identity tracking**: a row that is not a dict, or a dict missing
  one/more identity keys, has no extractable identity → accumulated and counted
  but NOT collision-checked. This keeps `test_client_paginates_until_announced_total`
  (string rows `["a","b","c"]`) and `test_client_refuses_more_rows_than_announced`
  (dicts without `iso3` → must hit the `more rows` overflow, not a malformed-row
  error) green. **Real first-party rows always carry full identities**, so the
  collision guarantee holds for all real data.
- **Isolated legacy headerless-EMPTY path**: an EMPTY first page with no
  `X-Total-Count` returns `[]` — explicitly UNVERIFIED (no total to check), empty
  so it carries no research data. A headerless NON-EMPTY first-party read fails
  closed; no such caller exists today. Never cached/used for research.

## 7. Remaining limitations / deferred risk

- **Same-total content replacement is NOT detected by the count alone.** Within
  one schema version a same-size swap passes the total check. The
  `X-Dataset-Revision` pin (client reader implemented in R02; **route emission is
  R04**) is the mechanism that will detect it. R02 does not claim otherwise.
- **Per-request independent count/offset snapshot race** (`routes.py:230–242`,
  A1 second half) is **DEFERRED to R04** (A4/E4 snapshot consistency). R02 adds
  no snapshot pinning to routes.
- No schema migration in R02; migration head unchanged.

## 8. Checkpoint gate results

| gate | result |
|---|---|
| Tier 1 integrated focused (103 protected + 44 B) | **147 passed**, 1 warning, 10.08s, exit 0 |
| negatives-first proof (old vs new) | **PASS** (old truncates 100/101 & 2/5; new raises) |
| **FULL pytest ONCE** (mandatory, _get_all changed) | **2886 passed**, 1 warning, 319.09s, exit 0 (= 2842 R01 + 44 R02; zero regressions) |
| post-suite ownership leak check | anchor only; **leaked_non_anchor=[]** (zero leaks); verify 16/16 ALL_TRUE |
| CLI smoke | ok/database, exit 0, import identity worktree/src |
| ruff check + format (4 owned files) | **All checks passed / 4 files already formatted** |
| browser smoke (6 scenarios, worktree services :8132/:8002) | **PASS 6/6** executed (sessions_reported 6 == requested 6), all passed=true, 0 console/page/request errors, briefingGenerationTriggered=false (zero paid), zero captures, desktop+mobile (browser-summary.md) |
| secret scan (staged diff) | _appended after staging — REAL_SECRET_HARD_FAIL must be 0_ |

Details: test-results.md (numbers + slowest-20 context), checks.md (lint/CLI/
services/deployment/data-integrity), browser-summary.md (sessions).
