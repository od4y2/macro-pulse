# U16.5 · One Click Research Cases — browser smoke summary (sanitized)

Per the TEST EXECUTION OPTIMIZATION directive: targeted browser smoke covering the
changed functionality + critical existing journeys + data integrity, desktop + mobile,
integrated staging preferred; the full 22/23-session navigation regression is deferred
to U20. Zero screenshots / video / traces (MACROPULSE_SMOKE_NO_CAPTURE=1).

## Staging (integrated, :8131 / API :8001, staging-local union) — PASS
Targeted sessions (`MACROPULSE_SMOKE_ONLY=u165-research-cases,u163-overview-layout,db-sentinel`,
sentinel gated ON): **3 sessions, passed=True, 0 pageErrors / 0 consoleErrors / 0 failedRequests.**
- `u165-research-cases` (14 steps): four accessible Overview cards present; open each case
  inline, change one parameter, return with no stale-sample leakage:
  - phillips_curve — Sample 1991–2024 · USA · unemployment_rate × cpi_inflation · lag 0 · n=34; lag→1.
  - us_china_gdp — Sample 1960–2025 · USA,CHN · gdp_real_level · n=132; base→1961-01-01 (11 options).
  - rates_inflation — Sample 1960–2024 · USA · policy_rate × cpi_inflation · lag 1 · n=65; lag→2.
  - policymakers_knew — Sample 2023 · USA · gdp_real_level_usa · n=43; cutoff→2023-06-30.
  - mobile 390×844: scrollWidth=innerWidth=390 (no horizontal overflow), 0 stException.
  - request neutrality: /observations=0 (all served from cache, no fan-out), duplicate=0, paid=0;
    "Generate briefing" visible but NEVER clicked.
- `u163-overview-layout` (10 steps): critical existing Overview journey — compact status line,
  four headline cards above the desktop fold, mobile one-column stack, USA→BRA→USA return.
- `db-sentinel` (3 steps): sanitized database sentinel panel (operator alias + count + alembic
  head; no connection URL / password / full host) — data-integrity check preserved.

## Local (dev, :8130 / API :8000) — PASS (changed functionality)
Targeted `u165-research-cases` (14 steps): passed=True, 0 pageErrors; identical four-case flow
and parameter changes (incl. cutoff→2023-06-30), mobile no overflow, /observations=0 / dup=0 / paid=0.
A read-only live-DOM probe also confirmed the local vintage three-point region renders
(`.st-key-research-case-policymakers_knew-three-point` count 1, verified-revision metric, 0 exceptions).
The full local navigation regression is deferred to U20 (environment-agnostic render change;
local GDPC1 all-vintage data verified identical to staging: 638 rows / 319 periods / 15 verified quarters).

## Two browser-gate bugs found and fixed (no assertion lowered)
1. **Three-point locator.** `st.dataframe(key=…)` emits no `.st-key-` CSS class in Streamlit 1.68
   (unlike `st.plotly_chart` / `st.button`). The verified three-point table rendered but the smoke
   locator matched nothing. Fix: wrap the verified region in `st.container(key=f"{ns}-three-point")`
   (emits the class). Dashboard render-only change; full pytest re-run on the final tree (2516 passed).
2. **Cutoff commit.** Streamlit's native `date_input` commits only on a genuine user-activation blur
   (real mouse click); `fill+Enter` does not fire the trusted change event (proven `setReplayCutoff`
   idiom). Fix: fill, real-click the neutral case-title heading to blur+commit, then an event-driven
   `waitForFunction` until the cutoff caption carries 2023-06-30 (replaces a fixed sleep + post-hoc check).

## Harness optimization (directive)
Added `MACROPULSE_SMOKE_ONLY` (comma-separated session names) to run targeted sessions instead of the
full loop; the count gate adapts to the eligible targeted set. Unset => the full 22/23-session suite
is unchanged (used at U20). Failed runs preserved (never deleted): browser-staging-fail01 (original
locator bug), -fail02 (concurrent-contention timeouts), -fail03 (cutoff-commit bug);
browser-local-regression-fail01 (concurrent-contention timeout). Lesson: run browser smokes sequentially
(concurrent Chrome instances slow Streamlit reruns past timing-sensitive waits).
