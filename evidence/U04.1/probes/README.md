# U04.1 diagnostic probe scripts

Preserved diagnostic artifacts from the browser-harness debugging during
U04.1. The final passing smoke run overwrote `evidence/U04.1/browser-smoke.txt`
(same redirect target on every attempt), so the raw logs of the three failed
attempts no longer exist; their root causes, fixes and measured DOM state are
recorded in `../design-notes.md` and `docs/decisions.md`, and these probe
scripts are the reproducible diagnostic evidence.

- `u041-probe.js`, `u041-probe2.js`, `u041-probe3.js`, `u041-probe4.js` —
  DOM-state probes run against the live dashboard (http://127.0.0.1:8130)
  while diagnosing the failed attempts: selectbox structure (Streamlit 1.68
  renders a react-aria ComboBox, not baseweb — selected value lives in
  `input[role="combobox"].value` with `aria-label` = widget label; options are
  `[role="option"]` in a popover) and the mobile collapsed-sidebar open
  control (`stExpandSidebarButton`, not `stSidebarCollapsedControl`).
- `u041-probe5.js` — the mobile→desktop sidebar-state probe that diagnosed
  attempt 3's failure. Measured after `setViewportSize` back to desktop
  following the mobile section: `sidebarWidth 0`, selector input rect
  `x ≈ −261.5` (off-canvas), `stExpandSidebarButton` visible — i.e. Streamlit
  PRESERVES the sidebar collapsed state across viewport resizes. Fix:
  `setDisplayMode` in `scripts/smoke_browser.js` auto-expands the sidebar via
  `stExpandSidebarButton` when visible (no-op when already open). No
  assertion was loosened.
- `u041-overview-shots.js` — supplementary chart-level Overview captures.
  Viewport-only screenshots left the ten-year trend charts below the fold
  while every DOM assertion passed; this script sets each display mode,
  waits on rendered content, scrolls the first visible `.js-plotly-plot`
  into view and captures it. Outputs:
  `../browser/u041-overview-charts-{observed-points,continuous-segments,connect-all}.png`
  (reviewed: markers-only with bands/citations and no note in observed
  points; dense solid lines plus the exact sidebar note in connect all).

Run convention (same as the smoke harness): playwright-core from
`/tmp/node_modules` (`NODE_PATH=/tmp/node_modules`), system Chrome at
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", against the
running uvicorn :8000 + Streamlit :8130 services.
