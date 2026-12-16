# U16.2 test-site pre-switch identity probe (read-only, no captures)

Probed 2026-12-16T18:45Z (UTC) against
`https://macro-pulse-hl-test.streamlit.app` with headless Chrome
(playwright-core). No screenshots, video or traces were produced.

## Method note
The Streamlit cloud app renders inside the iframe
`https://macro-pulse-hl-test.streamlit.app/~/+/`; the main frame body is
empty. Any probe/harness must target that frame (earlier main-frame
probes saw 0 metrics and timed out).

## Observed (rendered text only)
- Health caption: `Service: ok · data: database`
- Sidebar as-of date: 2026/12/16
- USA overview cards: Real GDP growth **2.16 % per year**; Consumer price
  inflation **2.95 % per year**; Unemployment rate **4.2 %**; Short-term
  policy rate **3.75 % per annum**, caption
  `2026-09-01 · +0.12 pp vs 2026-08-01 (up)`.
- `Database sentinel` expander: **absent** (deployed code predates U16.2,
  as expected — U16.2 has not been pushed).
- stException count: 0.

## Discriminator (value-level)
- Local original (:5432) has **no** 2026-09 US policy-rate row; its latest
  is 2026-08-01 = 3.63 (vintage 2026-09-01).
- Neon production (br-green-leaf-b5prdn7n) has 2026-09-01 = **3.75**
  (vintage 2026-10-01, release_time 2026-10-11, S20 refresh) — Neon-only.
- The site renders 3.75 @ 2026-09-01 ⇒ it serves a dataset containing the
  Neon-only S20 observation, i.e. **consistent with Neon production**,
  NOT with the local original.

## Conclusion and limits
Together with U16.1's eight matching discriminators, the cloud↔Neon
correspondence is now strongly evidenced at value level. It is still not
a direct branch-identity proof: the site exposes no host/branch metadata,
so the label remains "consistent with Neon production (verified value
discriminator)", upgrading U16.1's "NOT VERIFIED" to "value-level
verified; branch identity not directly exposed".

## Post-switch expectations (owner gate, PAUSED)
After the owner points the test app at the child staging branch
(macropulse-u16-2-staging, union 16065, head b7e3f1a9c2d4) and restarts:
- USA policy must STILL show 2026-09-01 = 3.75 (union preserves Neon-only
  rows) — a regression here would mean data loss.
- Local-only series (e.g. gdp_real_level_usa GDPC1 chains) must appear.
- `Database sentinel` must appear with normalized count 16065, alembic head
  b7e3f1a9c2d4, dbname neondb + Neon host tail. Alias/branch are optional
  operator labels (default `local-dev`/`""` unless the owner sets
  MACROPULSE_DB_ALIAS/MACROPULSE_NEON_BRANCH — see owner-handoff.md).
See owner-handoff.md for the owner-only switch procedure.
