# Feature Extension Boundary (U16.3)

The minimal shared **result + feature-registration** boundary that lets a new
view (for example a future stock-market feature) register itself without
editing the macro calculation, the navigation core or the database schema.
It is introduced here with exactly one real feature — the Overview — driven
by real served data through one existing real adapter.

## Real paths

| Concern | Path |
| --- | --- |
| Shared result envelope | `src/macropulse/features/result.py` (`FeatureResult`) |
| Explicit registry + descriptor | `src/macropulse/features/registry.py` (`FeatureRegistry`, `FeatureDescriptor`, `KNOWN_CAPABILITIES`) |
| Overview feature (real) | `src/macropulse/features/overview_feature.py` (`load_overview`, `overview_fallback`, `OVERVIEW_DESCRIPTOR`, `build_default_registry`) |
| Public re-exports | `src/macropulse/features/__init__.py` |
| Compact header status (pure) | `src/macropulse/views/header.py` (`overview_status_line`) |
| Pinned pure assembler | `src/macropulse/views/overview.py` (`overview_cards`, `overview_text_summary`) |
| Real adapter | `src/macropulse/views/fetch.py` (`fetch_observations`) → `src/macropulse/views/client.py` (`QueryServiceClient`) |
| Shell wiring | `app/dashboard.py` (`FEATURE_REGISTRY = build_default_registry()`; the Overview tab calls `FEATURE_REGISTRY.get("overview").loader(...)`) |
| Tests | `tests/test_u16_3_features.py`, `tests/test_u16_3_market_adapter.py`, `tests/test_u16_3_overview_layout.py`, `tests/test_u16_3_header.py` |

## Dependency direction (one-way)

```
app/dashboard.py  ──imports──>  macropulse.features  ──>  macropulse.views  ──>  macropulse.briefing
        (Streamlit)                     (PURE)                  (PURE)                 (PURE)
```

- `macropulse.features` is a **pure import**: no Streamlit, no Plotly, no DB
  session and no app code at import (pinned by a fresh-subprocess test). It
  only shapes already-served rows.
- The dashboard imports the boundary; the boundary never imports the
  dashboard. A feature loader is a plain callable over served rows + wire
  metadata, so it is testable as data on isolated synthetic fixtures.
- The boundary adds **no new data logic**: `load_overview` returns values
  byte-equal to the pinned `overview_cards` assembler. Measured-data logic,
  units, periods, vintage, evidence and source are unchanged.

## The shared result

`FeatureResult` carries the foundation-mandated fields: `values` (the shaped
value rows), `units`, `provenance`, `dates`, `warnings` (unavailable series,
named with their reason — never imputed), `exclusions` (indicator ids not
served) and `parameters` (the canonical request: economy, vintage mode, data
version). A result is reproducible and cacheable by its full query; a failed
or paid request is never cached.

## Registering a second feature (minimal example)

A future market view registers through the **same** boundary — no edit to
`build_default_registry`, the macro calculation, the navigation core or the
schema is required:

```python
from macropulse.features import (
    FeatureDescriptor, FeatureResult, build_default_registry,
)

def load_market(rows, meta, catalog=None, *, economy=None, **kw):
    # shape REAL served rows into the shared envelope (pure; no Streamlit)
    values = [...]  # value rows with unit/period/provenance per row
    return FeatureResult(
        feature_id="market", values=values, text_summary="...",
        parameters={"economy": economy},
    )

registry = build_default_registry()          # Overview already registered
registry.register(FeatureDescriptor(
    id="market", nav_label="Market", order=1,
    capabilities=frozenset({"headline_cards", "text_summary", "trend_charts"}),
    loader=load_market, fallback=lambda rows, meta, *a, **k: "...",
    widget_namespace="market",               # namespaced widget keys
))
```

The registry **rejects** a duplicate id, an empty/non-string id, and any
capability outside `KNOWN_CAPABILITIES` (an unsupported transform such as
`forecast` or `interpolate` is refused at registration, not silently
rendered). `tests/test_u16_3_market_adapter.py` proves a fictional,
test-only market instrument (two sessions, a non-trading date, an after-close
release, a later revision; **no network**) registers and coexists with the
Overview through this exact path.

## How the Overview is driven by real data

1. The dashboard fetches served rows through the existing real adapter
   `fetch_observations(API_URL, None, economy, vintage_mode="latest")`.
2. It passes them to `FEATURE_REGISTRY.get("overview").loader(rows,
   indicator_by_id, catalog_by_id, economy=..., vintage_mode="latest",
   data_version=DATA_VERSION)`.
3. The loader shapes them via the pinned assembler and returns a
   `FeatureResult`; the dashboard renders `result.values` (the headline
   cards) and `result.text_summary` (the component-free fallback) thin.

The compact header status (`overview_status_line`) reuses the pinned
freshness convention and names providers in human terms — no raw field codes
in the primary reading path.

## Tests

- **Pure import / stable ID / capability** — `test_u16_3_features.py`.
- **Second feature via registration** (test-only market adapter, no network)
  — `test_u16_3_market_adapter.py`.
- **Layout / fallback fixtures** (tiny values, long units, absent prior
  period, mixed dates, unsupported geography, rounded vs full precision,
  negative-zero / float-tail suppression, missing indicator never displaces
  others, component-free Plotly-failure fallback) —
  `test_u16_3_overview_layout.py`.
- **Header status** — `test_u16_3_header.py`.
- **Functional desktop / mobile browser smoke** (fold, clipping, mobile
  first value + period, rounded vs table precision, no extra AI / duplicate
  requests) — `scripts/smoke_browser.js` (`u163-overview-layout` session).

## Permissions

- No production database writes; no paid AI calls; no live market data; no
  network in the boundary or its tests. Adapters use the existing query
  service against the isolated dev / staging data.
- Secrets stay outside the repository (`.env.local`, never committed); the
  boundary reads no credentials.
- Widget keys are namespaced per feature (`widget_namespace`) so two
  features never collide; existing tabs, keys and measured-data logic are
  preserved.

## Licence checklist

- Test fixtures are **fictional / synthetic** and labelled as such; no
  licensed or scraped market data is committed.
- Provider links are built only from canonical templates for the served
  system + code (an unknown system gets its name as text, never an invented
  URL); no third-party trade dress or proprietary font is used.
- No raw logs, database files, private paths or credentials in Git.
