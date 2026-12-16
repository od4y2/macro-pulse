# U15 gate receipt (final tree, measured 2026-12-16)

All mandatory common gates re-run on the FINAL tree (after the two harness-only
`scripts/smoke_browser.js` precision fixes; NO Python application code changed this
segment, so the Python gates are unaffected by the JS edits and were re-measured anyway).

| Gate | Result | Detail |
| --- | --- | --- |
| Previous checkpoint verified | PASS | HEAD == U14 `ddc191db915db87680aca7c2019b6d136e9e8ffe`; tag `macropulse/r20261215a/U14` peeled == HEAD UNMOVED; all 15 tags U01–U14 unmoved |
| Focused U15 NEW tests | PASS | 143 passed (8.53s): 77 BIS+international-rates (B) + 46 GDP-levels (A) + 12 snapshot-import + 8 dashboard AppTest; +21 test_indexed_views pins = 164 focused |
| Full pytest | PASS | **2229 passed**, 1 pre-existing third-party StarletteDeprecationWarning, 127.21s, exit 0 (`--ignore-glob='tests/* 2.py'`, NEON/DATABASE_URL/FRED_API_KEY unset) |
| ruff check | PASS | "All checks passed!" (scoped to all U15 changed/new .py) |
| ruff format --check | PASS | "25 files already formatted" |
| CLI smoke | PASS | `python -m macropulse.smoke` → {'status':'ok','data_mode':'database'}, exit 0 |
| Real-data acceptance | PASS | `scripts/u15_acceptance.py` **10/10 PASS**, exit 0 (DB-direct, frozen U06 engine); preserved set rows=8764 md5=f1690d1101d2ca5321f290d0af022137 UNCHANGED; 40 snapshot batches |
| Browser smoke | PASS | **18 sessions all passed**, exit 0; u15GdpRatesFlow:true, u14Gdpc1Flow:true, briefingGenerationTriggered:false; desktop 1440×900 + mobile 390×844; non-asset-block 0/0/0; u15-gdp-rates 10 steps/15 shots/68445ms; mobile scrollWidth==innerWidth==390 (no overflow). Final report generatedAt 2026-12-16T10:07:21Z, run-2026-12-16T09-52-32-444Z.log. FIVE attempts (2 stale-process restarts + 2 harness precision fixes) diagnosed + preserved, NO assertion weakened — see browser-summary.md + browser/attempt1-diagnosis.md |
| node --check | PASS | scripts/smoke_browser.js syntax OK |
| Frozen-layer 0-diff | PASS | `git diff ddc191d -- src/macropulse/api/ views/replay.py views/revisions.py views/pairing.py views/regression.py briefing/` EMPTY (S03 schemas + whole API layer + U09/U10 engines + S16 briefing engine unchanged) |
| Secret scan | PASS | clean — only `[a-f0-9]{32}` matches are public 40-char Git SHAs; no credential/DB-URL value, no raw archive/dump in evidence; .env.local git-ignored never staged; evidence/U12+U13+U14 post-push receipts PRESERVED never staged; os.environ.pop refs are variable NAMES only |
| Rendered-screenshot inspection | PASS | GDP USA+CHN indexed (desktop+mobile), rate pilot, rate definitions, GDP coverage, mobile panels inspected — no U15-introduced layout defect; BRA hyperinflation spike / mobile title length / wide-table internal scroll recorded as U16 considerations (browser-summary.md) |

## Import + recovery (directive §4, verified earlier this unit, re-confirmed)
- ISOLATED LOCAL dev DB only (container macro-pulse-db-1, db macropulse, PostgreSQL
  16.15; Neon production untouched; no paid call; no credential change; no fabrication).
- Recovery snapshot BEFORE writes: /tmp/u15_pre_import_20261216a.dump sha256
  4b57c1483437a4d7178f0808da08c47d412ff4c86dbbba32c1ac2ebdb8d2f11a (9601835 bytes,
  28 TABLE entries) — NEVER committed.
- Additive migration b7e3f1a9c2d4 (`ALTER TYPE source_system ADD VALUE 'bis'`); catalog
  13→15; 13 tables unchanged; no S03 lock broken.
- Import 7007 rows (660 GDP + 6347 rates) through the frozen S06 pipeline under
  uq_observation_identity (skip-existing, never update/delete); preserved 8764-row store
  byte-identical (f1690d11) before AND after; post-import normalized 15771; 42 batches
  (2 U14 + 40 U15: 20 data stamp 20261216a + 20 no-op 20261216b); idempotency re-run 0
  inserted.
- Rollback rehearsal on ISOLATED disposable copies (MAIN only; dev never written):
  PATH 1 restores U14 state exactly (True), PATH 2 refuses altered data (PersistError,
  nothing deleted). Recovery points retained: U14 tag + the pre-import dump.

## Services (both restarted for U15 — the first unit to add a source_system enum value)
- uvicorn :8000 pid 10402 (fresh; NEON/DATABASE_URL unset → local docker; log
  /tmp/u15_uvicorn_8000.log). Stale pid 59501 cached the 3-value enum → bis HTTP 500.
- Streamlit :8130 pid 96861 (fresh; MACROPULSE_API_URL=http://127.0.0.1:8000
  PYTHONPATH=src; log /tmp/u15_streamlit_8130.log). Stale pid 32185 cached the
  13-indicator catalog → gdp_levels StopIteration.
- API X-Total-Count 15771 == local DB normalized 15771 (LOCAL confirmed); bis USA 200.

Checkpoint: commit subject EXACTLY "U15: GDP Levels and International Rates"; annotated
tag macropulse/r20261215a/U15; previous good SHA / rollback target ddc191d (U14).