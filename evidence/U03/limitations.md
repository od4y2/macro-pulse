# U03 — Coverage and Date Defaults: limitations and honest boundaries

RUN r20261215a · branch innovationlab-upgrade · REMOTE origin · 2026-12-15
Starting HEAD / previous good SHA (U02): `7448445d6b319e2a3a12424e5e8232b6d7b49f13`

## 1. The acceptance fixture is SYNTHETIC and isolated (governance)

The U03 acceptance shape — **5 observations over 2011–2024 within a 66-period
1960–2025 grid, 61 gaps** — is pinned by an **isolated synthetic fixture**
(`tests/test_coverage.py`, every row `evidence_label="synthetic"`), so the
focused tests are deterministic and never depend on dev-DB contents. The
fixture is never presented as observed real data.

The SAME shape also exists in REAL dev-DB data (measured): the Findex survey
indicator `account_ownership_pct`, latest vintage, serves **66 periods
(1960–2025)** per economy with **5 valued waves** (2011/2014/2017/2021/2024;
MEX 2022 instead of 2021) and **61 source-confirmed NULL gaps**
(`missing_reason="wb_missing_value"`), `evidence_label="real"`,
vintage 2026-09-10. The running-app browser smoke verifies the changed flow
against this REAL series (Observed 5 values / Grid 66 periods / Source-
confirmed gaps 61 / No record 0 + the metadata-gated "Survey waves" note +
the observed-span default window and full-history toggle), and against a
DENSE series (`gdp_real_growth`) via the Comparison Indicator selectbox.

PAGINATION ARTIFACT corrected during U03 (do not repeat): a direct
`GET /observations?...&latest_vintage=true` WITHOUT a large `limit` returns
only the first page (`DEFAULT_LIMIT`, ordered by indicator/country/period).
For `account_ownership_pct` the first page is periods 1960–2009 — all NULL,
because the valued waves start in 2011 — which looks like an "all-NULL
series". The client (`QueryServiceClient._get_all`) paginates through ALL
pages, so the app correctly sees all 66 periods including the 5 waves. An
earlier working note ("account_ownership_pct is all-NULL for every economy")
was this page-1 artifact, NOT the real data; it is corrected here.

The explicit **all-missing / single-observation / date-filter-excludes-all**
states are exercised in the focused pytest suite on the synthetic fixture
(including a headless AppTest all-missing no-data assertion). No real
single-country+indicator selection is fully all-NULL in latest vintage (every
indicator has valued rows for every panel economy), so those states are not
forced onto real data in the browser — that would require fabricating a
selection, which the contract forbids.

## 2. The chart range is a VIEW default, never a data filter

`default_chart_range` / `x_range` only choose the initial x-axis window
(first/last VALID observation, or the full served grid for full-history
access). The trace data still carries **every** served period (missing ones
as `None`); the table and export below the chart always carry every served
period with its named gaps. No observation is dropped, filled, rounded or
invented by the range. `connectgaps=False` is unconditional: segments join
consecutive observed periods only; isolated observed points get explicit
markers (`isolated_point_indices`); nothing is interpolated or zero-filled.

## 3. Survey labels are metadata-gated, not inferred from shape

`survey_supported` / `survey_wave_note` read the **catalog** metadata
(`coverage`, `comparability_notes`, `limitations`; case-insensitive substring
"survey"). The pinned API wire `IndicatorOut` carries **no** survey flag, so
the gate cannot read the wire — it reads the catalog. A dense annual series
whose metadata never says "survey" is never mislabeled as survey waves; an
all-NULL series is not assumed to be a survey either (the no-data state is
shape-agnostic).

## 4. Carried-forward data/host limits (not re-litigated here)

- `gdp_real_growth` holds two DISJOINT vintages (U01 data map: 2026-09-01
  covering 2015–2025; 2026-09-10 covering 1960–2014); the chart uses the
  latest-vintage selection. `revised_series=0` remains a U09 limitation.
- The pinned API exposes no row-level data-version endpoint (U02 limitation):
  within a schema version, row-refresh invalidation is TTL-bounded (<=60 s)
  and the read cache is per-process. U03 changes no caching or API contract.
- Pinned S03 `api/schemas.py` is UNCHANGED by U03 (0 diff).

## 5. Test environment (re-taught from U01/U02)

The project tree is iCloud-synced and re-evicts to dataless files that stall
imports/git/grep in a blocking read with no exception. The suite ran from
`~/venvs/mp-u01` (outside iCloud, same editable `src/` + same local docker
Postgres `macro-pulse-db-1`, pytest 9.2.0 / ruff 0.17.7); `tests/src/app` were
materialized before the run. Streamlit :8130 was RESTARTED from mp-u01 before
the browser smoke so the NEW `views/charts.py` module loads (Streamlit caches
imported modules). An over-broad `find .` materialization (scanning
`.venv`/`node_modules`/`.git`) was observed to block pytest from starting;
materialization is scoped to `tests/src/app` only.

## 6. Paid generation never triggered

The browser smoke inspects the AI briefing tab only; "Generate briefing" is
visible but NEVER clicked. No paid LLM request is made by any U03 test or
smoke session. Dev-DB briefing rows are append-only and untouched; Neon
production is not modified by any test.
