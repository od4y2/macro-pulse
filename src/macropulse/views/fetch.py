"""Cached safe reads for the dashboard (unit U02; extracted from the S14
dashboard so the caching contract is importable and testable in isolation).

Cache contract (the S14 decision is preserved: keys are the API URL string
plus query dimensions, never client objects):

- Only SAFE, idempotent GET reads are cached. A failure is NEVER cached
  (``st.cache_data`` does not store exceptions - a raising call re-executes
  next time), and paid generation (``client.generate_briefing``) is NEVER
  wrapped here. Both are pinned by tests.
- The key includes EVERY query dimension that distinguishes one result from
  another: ``api_url``, ``indicator_id``, ``country_iso3``, ``vintage_mode``
  ("latest" resolves the newest vintage per group server-side; "all" returns
  every stored vintage) and ``data_version``.
- ``data_version`` is the served S03-pinned contract/schema version
  (``DATA_VERSION``). HOST/CONTRACT LIMITATION (documented, not invented
  around): the pinned API exposes NO row-level data-version endpoint
  (``HealthOut`` is ``{status, data_mode}``), so within a schema version a
  data refresh is reflected only after ``CACHE_TTL`` seconds. The cache is
  in-memory and per-process: on the single-process Streamlit Community Cloud
  host there is one cache; a multi-worker host would cache per worker.
  Immediate row-level invalidation would require an API change outside U02.

Completeness guarantee (R02/A1): the client's ``_get_all`` now returns a
COMPLETE VERIFIED list or raises ``QueryServiceError`` - it pins the
``X-Total-Count`` announced on page one, requires it on every page, advances
by the actual page length to the exact total, and rejects an early empty
page, count drift, an oversized page, an overrun, a malformed body and
duplicate row identities. Because a failure is never cached (above), ONLY
complete verified lists reach this cache and hence any export; a truncated
or duplicate-identity read can never be served as data.

Two documented limitations remain until R04: (1) the count alone does NOT
detect a same-total content replacement within one schema version - the
client reads and pins ``X-Dataset-Revision`` when the service supplies it
(rejecting a change or disappearance mid-read), but the R02 routes do not
emit it yet, so mid-read publication consistency is R04's job; (2) the
legacy headerless EMPTY first page is an explicitly isolated UNVERIFIED
path that returns ``[]`` (empty, so it carries no research data); a
headerless NON-EMPTY first-party read fails closed rather than caching an
unverifiable partial list.

Loading feedback is owned by the CALLER (an explicit ``st.spinner``), so these
keep ``show_spinner=False`` and never double-render a spinner on a cache miss.
"""

from __future__ import annotations

import streamlit as st

from macropulse.views.client import QueryServiceClient

# Bounded time-based invalidation (seconds). A refresh is reflected within
# this window; see the module docstring for the host/contract limitation.
CACHE_TTL = 60

# The served S03-pinned contract/schema version, an explicit cache-key
# dimension. A schema-version bump invalidates every cached read.
DATA_VERSION = "s03-v1"

VINTAGE_MODES = ("latest", "all")


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_countries(api_url: str, *, data_version: str = DATA_VERSION) -> list[dict]:
    """All registered economies (safe read; keyed by URL + data version)."""
    return QueryServiceClient(api_url).countries()


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_indicators(api_url: str, *, data_version: str = DATA_VERSION) -> list[dict]:
    """All registered indicators (safe read; keyed by URL + data version)."""
    return QueryServiceClient(api_url).indicators()


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_observations(
    api_url: str,
    indicator_id: str | None,
    country_iso3: str | None,
    *,
    vintage_mode: str = "latest",
    data_version: str = DATA_VERSION,
) -> list[dict]:
    """Observations for one query, keyed by ALL its dimensions.

    ``vintage_mode="latest"`` asks the service for the newest vintage per
    (indicator, country, period, source) group; ``"all"`` returns every
    stored vintage (the provenance chain). The mode is an explicit key
    dimension, so a latest-vintage read and an all-vintages read of the same
    indicator/country can never collide.
    """
    if vintage_mode not in VINTAGE_MODES:
        raise ValueError(
            f"vintage_mode must be one of {VINTAGE_MODES}, got {vintage_mode!r}"
        )
    client = QueryServiceClient(api_url)
    if vintage_mode == "latest":
        return client.observations(
            indicator_id=indicator_id,
            country_iso3=country_iso3,
            latest_vintage=True,
        )
    return client.observations(indicator_id=indicator_id, country_iso3=country_iso3)
