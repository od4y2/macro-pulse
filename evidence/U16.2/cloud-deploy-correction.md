# U16.2-fix01 · cloud deploy correction (forward correction of U16.2)

Status: forward correction. U16.2 annotated tag `macropulse/r20261215a/U16.2`
(commit `1e4b02f2d4b1b092111fd67e989dd0dab3c89920`) is PRESERVED, never moved.
Correction tag `macropulse/r20261215a/U16.2-fix01`. Human-accepted recovery
target remains U16 `9f9482a3ecc3758478b49225e9d66be560d1833e`.

## Symptom (post-push read-only test-site probe)
The deployed Streamlit Cloud app (https://macro-pulse-hl-test.streamlit.app/~/+/)
crashed at module load. Rendered traceback (error message redacted by Streamlit):

    File "/mount/src/macro-pulse/app/dashboard.py", line 50, in <module>
        from macropulse.ops.db_sentinel import build_sentinel
    ModuleNotFoundError

HTTP 200 on the shell did NOT mean a healthy app ("never infer the cloud SHA
from HTTP 200"). The probe captured the rendered error text via DOM only — no
screenshots/traces/video.

## Root cause
Stale cached cloud `macropulse` wheel. U16.2 added `src/macropulse/ops/db_sentinel.py`
but did not change `pyproject.toml`/`requirements.txt`, so Streamlit Cloud's
dependency cache was not invalidated and the installed package predated the new
module. The new `dashboard.py` (source, git-updated) imported a module the stale
installed package lacked. The local editable install (`pip install -e .` ->
src/) always has the module, which masked the defect locally.

Proof packaging is correct: a wheel built from the U16.2 source
(`pip wheel . --no-deps`) INCLUDES `ops/db_sentinel.py`, `ops/union_reconcile.py`
and `ops/__init__.py` (all 11 ops files). The cloud traceback line 49
`make_engine` (pre-existing) succeeded while line 50 `db_sentinel` (new) failed —
consistent with a stale installed package, not a packaging bug.

## Fix (minimal, behavior-preserving where the module is present)
1. `app/dashboard.py`: guard the sentinel import —
   `try: from macropulse.ops.db_sentinel import build_sentinel / except ImportError: build_sentinel = None`
   (ModuleNotFoundError is an ImportError subclass). The Provenance expander
   raises a caught `ImportError` when `build_sentinel is None`, so any
   stale-package/missing-dep situation degrades to the existing
   "Database sentinel unavailable (<ErrorClass>)." note instead of crashing the
   whole dashboard. Matches the `cloud_runtime.boot` try/except-ImportError idiom
   already in the file. The sentinel still renders normally when importable.
2. `pyproject.toml` + `src/macropulse/__init__.py`: version `0.1.0 -> 0.1.1`.
3. `requirements.txt`: cache-bust comment so Streamlit Cloud reinstalls `.` and
   rebuilds a fresh wheel that includes `ops.db_sentinel`.

No production write, no schema/API change, no weakened assertions, no tag moved.
Diff: 4 files, +15/-3 (dashboard.py +10/-1; pyproject 1 line; __init__ 1 line;
requirements +4 comment lines).

## Gates re-run on the fix tree (project venv ~/venvs/mp-dev)
- Full pytest: 2335 passed, 1 pre-existing warning, 155.92s, exit 0.
- Focused tests/test_u16_2_db_sentinel.py: 9 passed.
- Scoped ruff check (app/dashboard.py, src/macropulse/__init__.py): All checks passed;
  ruff format --check: 2 files already formatted.
- CLI smoke: ok/database exit 0 on local :8000 AND staging :8001.
- Wheel rebuilt: macropulse-0.1.1, ops/db_sentinel.py present, version 0.1.1 in METADATA.
- Degradation path simulated: build_sentinel=None -> caught ImportError -> note, app survives.
- Committed-state staging browser harness (no captures): passed=True, 20 sessions /
  181 steps, all 14 flow flags True, sentinelPanel=True, 0 pageErrors (27 consoleErrors
  + 1 failedRequest confined to the intentional asset-block; native fallback verified).
  db-sentinel session: alias staging-local, normalizedObservations 16065, alembicHead
  b7e3f1a9c2d4, hostTailLength 9, sanitized True; expands and collapses again.
  generatedAt 2026-12-16T21:26:57Z. Zero new captures; repo-wide capture count 2053 unchanged.
- Secret scan over staged content: 0 hits. Whitespace clean.

The doc/evidence-only amend after the harness leaves the executable tree byte-identical
to the validated tree (dashboard.py unchanged), so the harness result stands for the
pushed commit. Committed-state CLI + focused re-run after the amend.

## Post-push (recorded OUTSIDE the tested commit, in the external receipt)
A cloud rebuild re-probe (read-only, iframe-aware, no captures) is performed AFTER
the push and its actual result is recorded in the external receipt — not asserted
here. The site DATABASE_URL is still Neon production until the owner switches
(owner gate PAUSED), so the live sentinel is expected to show production identity
(8420 / c9af6b543047), NOT the child union; cloud parity is NOT claimed.
Receipt: ~/.local/state/macropulse/r20261215a/U16.2-fix01/receipt.txt.
