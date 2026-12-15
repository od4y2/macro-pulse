# U04 limitations — recorded honestly, not invented around

Date: 2026-12-15 · RUN r20261215a · BRANCH innovationlab-upgrade

## 1. World Bank HTML indicator pages are bot-challenged from this environment

The Overview source links use the provider's canonical indicator-page
pattern `https://data.worldbank.org/indicator/{code}`. Live verification
(`verify_source_links.js`, logs `source-links-run.txt` and
`source-links-wb-retry.txt`):

- **FRED** `https://fred.stlouisfed.org/series/FEDFUNDS` → HTTP 200 in
  system Chrome, exact title "Federal Funds Effective Rate (FEDFUNDS) |
  FRED | St. Louis Fed". Fully live-verified.
- **World Bank codes** → machine-verified against the provider's own
  keyless API (`api.worldbank.org/v2/indicator/{code}?format=json`,
  HTTP 200, exact indicator names): NY.GDP.MKTP.KD.ZG = "GDP growth
  (annual %)"; FP.CPI.TOTL.ZG = "Inflation, consumer prices (annual %)";
  SL.UEM.TOTL.ZS = "Unemployment, total (% of total labor force) (modeled
  ILO estimate)".
- **World Bank HTML pages** could NOT be loaded from this build
  environment: curl → HTTP 403 with a "Just a moment..." challenge page;
  system Chrome headless AND headful with a desktop user agent →
  `net::ERR_CONNECTION_CLOSED` on all three indicator URLs. This is an
  environment-level bot challenge, not evidence that the URLs are wrong.
  The URL pattern is the provider's documented indicator-page format and
  the codes are machine-verified against the provider API; human browser
  access to the rendered pages remains unverified from here. No
  alternative URL was invented to route around the challenge.

## 2. Streamlit tabs cannot be switched programmatically

The "Where to go next" routes (and the group map) are honest guidance
text naming the target tab — not links, and not hidden tab-switch calls.
Streamlit's `st.tabs` selects the first tab by default (which is why
Overview is the entry point) but offers no supported API to activate a
tab from a button. The browser smoke verifies the real navigation path:
click each original tab, then click back to Overview.

## 3. Real-data assertions are pinned to the frozen dev database

The u04-overview browser session asserts the exact USA/BRA values,
periods and changes recorded in `design-notes.md` (queried from the
running API, paginated to exhaustion, before implementation). No refresh
or ingest ran during U04, so these are stable expectations, not a live
re-derivation. If the database is ever refreshed, the session's expected
values must be re-queried and updated deliberately — a mismatch is a
signal to investigate, never to loosen the assertion silently.

## 4. Edge states are exercised on synthetic fixtures, not real data

No real single-economy+indicator selection in the dev database is fully
all-NULL in latest vintage, and none has a single observation for a
headline series. The required missing-rate / all-missing / single-
observation / unknown-frequency / Feb-29-window cases are therefore
covered in `tests/test_overview.py` on isolated synthetic fixtures
(`evidence_label="synthetic"`), including the real catalog metadata for
the USA-only policy-rate coverage note. The real-data instance of
"different latest periods" (USA: 2025 / 2024 / 2025 / 2026-08) and of the
unavailable card (BRA policy rate: 0 rows served) IS exercised against
the running app.

## 5. Paid generation is never exercised

The AI briefing tab is inspected only (button visible, never clicked) in
every browser session; the Overview route names "Generate briefing" as
paid but never requests it. All mocked requests in the focused AppTest
suite are asserted GET-only. Briefing generation itself is out of scope
for U04 and unchanged.