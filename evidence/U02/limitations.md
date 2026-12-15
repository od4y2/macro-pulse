# U02 — limitations and host/contract constraints (r20261215a)

Recorded honestly, not invented around. None of these is a U02 acceptance
blocker; each is a documented boundary of the unit or its host.

## Cache invalidation is TTL-bounded within a schema version (contract limit)

The S03-pinned API exposes NO row-level data-version endpoint: `HealthOut` is
`{status, data_mode}` and is pinned (`extra="forbid"`), so the dashboard
cannot learn that a specific row refreshed. The cache key therefore carries
`data_version = "s03-v1"` (the served contract/schema version constant) plus
every query dimension (`api_url`, `indicator_id`, `country_iso3`,
`vintage_mode`). A schema-version bump invalidates every cached read
immediately; a ROW refresh within the same schema version is reflected only
after `CACHE_TTL = 60` seconds. Immediate row-level invalidation would require
an API change outside U02's scope (and outside the pinned contract). This is
the S14 caching decision preserved and made explicit, not a new mechanism.

## Cache is in-memory and per-process (host limit)

`st.cache_data` is process-local. On the single-process Streamlit Community
Cloud host there is one cache; on a multi-worker host each worker caches
independently (a refresh may appear on one worker before another within the
TTL window). U02 does not add a shared cache store — that is a host/architecture
decision for a later unit, not a reliability fix.

## Bounded retry is transport-only and GET-only (deliberate boundary)

The client retries only `httpx.TransportError` (incl. `ConnectError` /
`TimeoutException`) on GET, default 1 extra attempt (hard cap, no backoff
loop). Non-200 responses and logical errors are NOT retried (they are
deterministic, not transient). `POST /briefing` (paid generation) is NEVER
retried and NEVER cached. The dashboard "Retry once" button is user-initiated
(clears the read cache, reruns once); there is no automatic retry loop. This
is intentionally narrower than the S17 ops-layer retry (429/5xx, 3 attempts) —
the dashboard's first-visit path favors a fast, bounded, user-visible recovery
over silent repeated load.

## Fault simulation layers differ by fault type (method note)

A query timeout is simulated in the focused pytest suite (httpx.MockTransport),
because the dashboard reaches the API server-side and a browser route-block
cannot intercept that path. An unavailable chart asset is simulated in the
running-app browser smoke (route-block the Plotly bundle), because that is a
frontend failure the browser CAN isolate. The two are exercised separately, as
the contract requires; neither is faked in the other layer.

## Environment: iCloud eviction (not an app failure)

The project tree is iCloud-synced; `.venv/lib` and intermittently `src/`
re-evict to dataless files and stall imports in a blocking read with no
exception. U02 ran the suite from `~/venvs/mp-u01` (outside iCloud, same
editable source, same docker DB) with pytest/ruff added, and materialized
`app/src/scripts/tests` for git. This is an environment stall distinguished
from an application loading failure (the U01 lesson); no application code was
changed to work around it. The `.venv` materialization was left running in the
background and is not required for the recorded results.

## Scope boundaries held

U02 changed only the reliability surface (text fallback, loading feedback,
bounded retry/recovery, explicit cache keys, chart element keys) and its
tests/harness/evidence. No later-unit work (e.g. U09 Revision Explorer), no
architecture rewrite, no API contract change, no data change, no Neon/FRED/.env
modification, no merge/deploy/force-push. The dev-DB `gdp_real_growth` two
disjoint vintages / `revised_series=0` limitation recorded in U01 still stands
for U09; U02 did not fabricate a revision chain.
