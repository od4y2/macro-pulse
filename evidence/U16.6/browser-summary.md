# U16.6 · Country Profiles — browser smoke summary

Targeted session `u166-country-profiles` against the integrated **staging**
environment (Streamlit :8131 → staging API :8001 → isolated staging union DB,
15 registered indicators, 10 registered economies). Desktop 1440×900 + mobile
390×844. No screenshots / videos / traces (`MACROPULSE_SMOKE_NO_CAPTURE=1`).
Briefing inspected only — the Generate button was visible but **never clicked**;
zero paid generation requests.

Result: **PASS** — 12 steps, 0 console errors, 0 page errors, 0 failed requests,
~58 s. Report: `smoke-report.json` (`u166CountryProfilesFlow: true`). Re-run on the
FINAL code after the count-of-4 `SUMMARY_PREAMBLE` fix (the profile reuses the Country
tab's single preamble caption rather than adding a second); the session's coarse
`textSummaryPreamble > 0` DOM presence check still passes, and the precise count-of-4
invariant is pinned by the AppTest suite (2579 passed).

## Scenarios verified on real served data

| Scenario | Observation |
| --- | --- |
| Profile boots | USA snapshot, five sections (Output / Prices / Labour / Monetary / Structural), dated-snapshot caption + "no single reference date" disclosure, native fallback first |
| Atomic switch USA→CHN→BRA→USA | Real GDP growth latest = `2.16` / `4.96` / `2.29` % per year (three distinct); USA-on-return byte-identical `2.16`; reconciled to the raw served USA latest `2.16138195623856` (display rounds half-up to 2 dp) |
| Non-US rate convention | CHN USA-only `Short-term policy rate` = **Unavailable**, reason names `policy_rate_international`; the BIS card serves `3 % per annum` |
| Survey-wave prior | USA `Account ownership` = `97.02 % of adults`, comparable change captioned **prior wave** |
| Peer handoff (common period) | USA vs CHN on Real GDP growth → inline bar at common `2025-01-01`, bars USA `2.16138195623856` / CHN `4.95994886240992` (exact raw), stable per-country colors `#9d2244` / `#0e95a6`; "Same basis for both economies at 2025-01-01" |
| Comparison tab pre-seed | Selection `[USA, CHN]`, indicator `Real GDP growth · % per year` (same indicator + economies handed off) |
| Cross-currency refusal | `gdp_real_level` (constant LCU) → **no chart drawn**, info names `gdp_real_growth` / the INDEXED alternative |
| Mobile 390×844 | snapshot renders, `scrollWidth == innerWidth == 390` (no horizontal overflow), 15 visible metrics, 0 exceptions |
| Request neutrality | 0 paid generation requests; no duplicate client-side `/observations` fetch (data fetches are server-side and `st.cache_data`-deduped; profile + detailed view share one cached country fetch) |

## No-common-period explanation

Staging's aligned annual / survey panels share common observed periods, so no
real disjoint USA–peer pair exists to trigger the no-common-period refusal in the
browser. That explanation is pinned **deterministically** by the main-owned
AppTest `tests/test_u16_6_profile_ui.py::test_profile_no_common_period_explained_not_fabricated`
(custom disjoint panel: USA cpi 2022/2023 vs CHN 2024/2025 → "no common observed
period for USA and CHN" + "Supported alternative: gdp_real_growth", no chart) and
by Agent B's fixture suite. The browser session records this explicitly
(`realDataDisjointPair: false, pinnedBy: tests/test_u16_6_profile_ui.py`) rather
than fabricating disjoint data.

## Robustness fix carried

`selectCountry` now retries the dropdown open (the proven `selectEconomy` idiom):
a click landing mid-rerun on the heavier U16.6 profile render was previously
swallowed, leaving the listbox closed. No assertion was weakened; the mobile
country switch also waits for the prior rerun to settle first.

## Environment note

Both Streamlit processes (local :8130, staging :8131) were restarted to import the
new `macropulse.features` boundary (with `build_country_profile` /
`build_peer_comparison`); a stale module cache would otherwise raise ImportError
on the Country profile. The cloud stale-wheel guard is proven separately by
building the 0.1.5 wheel (`python -m pip wheel . --no-deps`).
