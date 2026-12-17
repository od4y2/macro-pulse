# U16.6 · Country Profiles — design notes (sanitized)

## Boundary split (modular, stock-market-extensible)
- **Agent A — pure assembler** `src/macropulse/features/country_profile.py` (1137 lines,
  PURE: no streamlit/plotly/DB import at import; fresh-subprocess purity pinned). Mirrors
  `features/research_cases.py`: `ProfileSection`, `ProfileEntityKind`,
  `ProfileEntityKindRegistry`, `CountryProfileAdapter` (economy-specific assumptions),
  `build_profile_snapshot` / `build_profile_coverage` / `build_peer_comparison` /
  `build_country_profile` / `country_profile_fallback`, all returning the SHARED
  `FeatureResult` envelope (never a second truth). A test-only SECOND entity kind
  (`peer_bloc`, a group of REAL economies — no fake ISO3, no catalog/COUNTRIES change)
  registers through `register()` alone and reuses the same presentation; the real
  "country" kind stays byte-unchanged (contract test).
- **Agent B — independent fixtures** `tests/test_u16_6_country_profile.py` (50 cases,
  different method, tol 1e-9): peer identity, no-overlap, mixed units, stale date, back
  navigation, keyboard selection, simulated query failure, raw-series reconciliation,
  all-economies coverage, survey-wave vs annual prior, cross-currency guard, USA-only
  unavailable, second-kind registration, pure import.
- **Main — wiring** `app/dashboard.py` `_render_country_profile` / `_render_profile_card`
  / `_render_profile_comparison` + `tests/test_u16_6_profile_ui.py` (13 AppTest cases over
  the U07 synthetic panel, every expectation hand-derived from served rows + pinned
  `display_value`/`unit_display`, never read back from the wiring).

## Navigation decision (DESIGN.md line 11)
`st.tabs` has no safe public API to switch the active tab. The peer comparison renders
INLINE in the Country profile through the SAME Comparison engines AND pre-seeds the
Comparison tab `session_state` (`comparison-countries=[economy,peer]`, stable
`comparison-indicator` key init-once) + `st.rerun()` — the sanctioned pre-seed pattern.
No unsafe tab switch, no navigation mockup, no hidden paid call.

## Bounded fetch / atomic switch
The profile reuses the SAME cached `fetch_observations(API_URL, None, economy,
vintage_mode="latest")` as the preserved detailed Country view → ONE network fetch per
country (cache hit, no fan-out). The pure assembler is deterministic over rows, so a
country change recomputes the whole profile from the new economy's rows each rerun — no
previous value survives under a new name (atomic). Atomic-change reset pops the active
comparison + a colliding peer when the economy changes.

## SUMMARY_PREAMBLE count-of-4 invariant (regression found + fixed)
Exactly FOUR standalone `st.caption(SUMMARY_PREAMBLE)` exist app-wide (Overview, Country
detailed view, Comparison, Provenance); the Research lab EMBEDS the preamble in markdown.
Six pre-existing tests pin this global count (and 3 on an Overview fetch-failure stop).
The first integration draft added a FIFTH standalone caption in the profile → 6 failures.
**Fix:** the profile renders its component-free `text_summary` markdown FIRST (the native
fallback survives a rich-component failure) but adds NO standalone preamble caption — it
reuses the Country tab's ONE caption rendered by the preserved detailed view. No assertion
was weakened; the new AppTest pins both the fallback-first ordering (profile text summary
markdown precedes the first snapshot metric) and the Country-tab count-of-1. Full suite
green on final code.

## Browser robustness fix carried
`selectCountry` now retries the dropdown open (the proven `selectEconomy` idiom): a click
landing mid-rerun on the heavier profile render was previously swallowed, leaving the
listbox closed. The mobile country switch also waits for the prior rerun to settle. No
assertion weakened.

## No-common-period explanation
Staging's aligned annual/survey panels share common observed periods, so no real disjoint
USA–peer pair exists to trigger the refusal in the browser. The explanation is pinned
DETERMINISTICALLY by `test_profile_no_common_period_explained_not_fabricated` (custom
disjoint cpi panel → "no common observed period for USA and CHN" + "Supported alternative:
gdp_real_growth", no chart) and Agent B's fixtures. The browser session records
`realDataDisjointPair: false, pinnedBy: tests/test_u16_6_profile_ui.py` rather than
fabricating disjoint data.

## Cloud stale-wheel guard
U16.6 adds the NEW installed module `features/country_profile.py` (+ additive
`features/__init__` exports). Version bumped 0.1.4 → 0.1.5 (`pyproject.toml` +
`src/macropulse/__init__.py`) + `requirements.txt` cache-bust comment; packaging proven by
building the 0.1.5 wheel independently of the editable install (ships `country_profile.py`
+ `research_cases.py`). `dashboard.py` is app code (not installed). The editable dist-info
metadata reads 0.1.0 (cosmetic — nothing reads `importlib.metadata.version('macropulse')`;
only `__version__` is used; Cloud builds a fresh 0.1.5 wheel).