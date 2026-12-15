# U04.1 — limitations (recorded, not invented around)

1. **Briefing small multiples are deliberately not wired.** The briefing
   tab's trend figures keep the default analytical rendering: a briefing
   figure is evidence-adjacent, not an exploration surface. The selector
   applies to the four Overview trends, Country and Comparison charts.
   Future indexed/historical time-series views (U06/U10) must import the
   `views/charts.py` vocabulary and wire the mode explicitly.
2. **Excluded chart types by spec:** scatter, regression, heatmap, bar
   and revision-bar visualizations never take display modes.
3. **Persistence scope:** the preference persists across reruns, tab
   navigation and country/indicator changes via the stable Streamlit
   widget key (session state). A brand-new browser session starts at the
   default Continuous Segments — cross-session/cross-device persistence
   was not required by the spec and is not implemented.
4. **Keyboard accessibility rests on the native widget.** The selector
   is a standard `st.selectbox` (react-aria ComboBox with native
   arrow/enter semantics); no custom widget was introduced. A dedicated
   keyboard-only browser pass was not recorded — mobile usability and
   the native widget semantics were verified instead.
5. **Synthetic-only edge states.** No real country+indicator selection
   in the frozen dev DB is fully all-NULL or single-observation in
   latest vintage, so those states (plus quarterly grids) are pinned on
   isolated synthetic fixtures (`evidence_label="synthetic"`, never
   presented as observed) — the U03 precedent. Real-data verification
   covers dense annual, sparse survey, monthly, multi-country,
   leading/trailing NULLs and full-history.
6. **Raw failed-attempt logs were overwritten.** The three failed
   browser attempts wrote to the same `browser-smoke.txt` redirect
   target as the final passing run, so their raw logs no longer exist.
   The diagnoses (root cause + measured DOM state + fix) are recorded in
   `design-notes.md` / `docs/decisions.md`, and the diagnostic probe
   scripts are preserved in `probes/`. Future units should capture each
   attempt's log to a distinct file.
7. **Viewport-only captures can miss below-fold charts.** Carried from
   U04: full-page screenshots are viewport-only in this harness.
   Addressed this unit with supplementary scroll-into-view chart-level
   Overview captures (`u041-overview-charts-*.png`, reviewed); the
   general limitation remains for other views.
8. **Repo-wide lint drift out of scope.** Pre-existing findings
   (scripts/validate_structure.py I001/F401, tests/test_case_study.py
   RUF100 ×2, ~45 files format drift; no [tool.ruff] config) predate the
   upgrade track. The unit's 5 changed Python files are ruff-check and
   format clean (scoped convention recorded in `ruff-run.txt`).
9. **Frozen dev-DB expectations.** Real-data numbers (66 periods / 61
   gaps / 5 waves, MEX 2022, policy 866 points, vintage 2026-09-10,
   USA card values) are pinned to the current frozen dev DB. A data
   refresh would change them; pytest determinism rests on synthetic
   fixtures, and the browser expectations are documented as
   data-dependent.
10. **WB HTML bot challenge carried from U04.** Source links are
    unchanged by this unit and were not re-verified live; the U04
    limitation (WB HTML pages bot-challenged from this environment;
    codes machine-verified via the keyless API, FRED page live-verified)
    still stands. No alternative URL invented.
11. **Known third-party warning.** The full suite's single
    StarletteDeprecationWarning (fastapi/testclient.py:1, "install
    `httpx2` instead") pre-exists the unit (U04 baseline: 892 + 1
    warning) and is not introduced or addressed here.
12. **Timestamp convention.** Browser-log timestamps are UTC
    (2026-12-15T16:03–16:06Z); the local acceptance date is 2026-12-16.
