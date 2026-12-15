# U05 — Limitations (append-only; finalized at acceptance)

## Carried host/contract limits (unchanged, documented not invented around)

1. **TTL-bounded row-refresh invalidation** (U02): the pinned S03 API has
   no row-level data-version endpoint (`HealthOut={status,data_mode}`), so
   within `data_version="s03-v1"` a row refresh is reflected only after
   `CACHE_TTL=60s`; the in-memory cache is per-process. U05 adds no cache
   dimension for the view or the latest-available flag (zero extra API
   requests on switch — tested), so this limit is unchanged.
2. **WB HTML indicator pages are bot-challenged** from this environment
   (U04): provider codes are machine-verified via the keyless WB API; no
   alternative URL invented. U05 adds no new source links.
3. **Streamlit tabs cannot be switched programmatically** (U04): routes
   stay honest guidance text; the harness clicks tabs.

## U05-specific limits (from the subagent reports, reviewed by main)

4. **HEATMAP_COLORSCALE pale→slate gap**: the validated token set has no
   cool tone between OKLab L 0.91 (BORDER) and L 0.49 (INK_SECONDARY), so
   the middle of the value range rides that transition. Documented in
   theme.py; lightness strictly monotonic; no new hue families/hexes. The
   ramp starts at SELECTED (not SURFACE) so a real 0.0 is never visually
   indistinguishable from a blank missing cell (reviewed deviation).
5. **glide-data-grid matrix reads are virtualized**: the browser harness's
   `readMatrixColumn` reads the accessibility tree's LOADED row window,
   not all rows (e.g. policy_rate's 866 monthly periods). The full-grid
   identity proof rides the heatmap figure's z array (renderedCells vs
   ariaRowCount recorded); the AppTest table-identity tests cover the full
   matrix as data.
6. **Server-side fetches are invisible to the browser**: the dashboard
   calls the API server-side, so "zero extra API requests on view switch /
   expander open" is proved by the AppTest request counter (pytest), not
   by browser network logs; the browser-side evidence is pre-rendered
   keyed DOM + client-side toggling. Same fault-layer discipline as U02
   (query timeout in pytest, asset block in browser).
7. **pyFloatRepr** (harness helper) mirrors Python repr for ordinary
   decimals (integral ".0" handled) and assumes no exponent-notation
   values — the served data are percentages. A future served value in
   exponent range would need the helper extended (recorded, not hidden).
8. **Bar/heatmap exclusions are policy, not oversight**: no episode bands
   (categorical single-period axis / full-grid matrix has no rendered time
   window to band) and no U04.1 display modes (excluded chart types per
   the pinned U04.1 policy). The line view keeps modes + bands unchanged.
9. **Latest-available mode is bar-specific and resets to the safe
   common-period default on re-entering the bar view** (Contract 4
   documented choice): the checkbox is rendered only in the bar view, so
   its state does not persist across view switches — deliberate, so a
   mixed-date comparison is never the silent default.
10. **Mixed-unit selections render tables only** (S14 rule carried): no
    shared axis/color scale across units; the guard names the served units
    and nothing is converted.

11. **Streamlit-build visibility quirk (harness)**: in this Streamlit
    1.68 build, `getClientRects().length > 0` reports 1 for COLLAPSED
    expander content, while Playwright `:visible` correctly excludes it.
    The harness therefore uses Playwright visibility for expander state
    and scopes Observed-Points readiness to scatter-bearing plots (the
    four collapsed Overview heatmaps are contract-excluded types and
    must not satisfy a markers-only assertion). Selectbox/economy clicks
    can be swallowed mid-rerun — bounded open-retry, no assertion
    loosened. Five browser attempts diagnosed and preserved.
12. **Preset help pluralization**: fixed at main's capture review
    ("All 1 covered economy: USA" when covered==1); pre-fix browser
    log/report preserved. Not a data defect — recorded as a revision.

## Environment notes

- Permanent directory ~/Developer/macro-pulse (resident, outside iCloud);
  venv ~/venvs/mp-dev; services uvicorn :8000 + Streamlit :8130. Streamlit
  caches imported modules — :8130 restarted for the U05 view modules
  (Phase 2), uvicorn untouched.
- ruff 0.17.7 runs a broad parent/user config rule set (no [tool.ruff] in
  pyproject); scoped-lint convention per U04.1 (repo-wide pre-existing
  findings out of scope, recorded).