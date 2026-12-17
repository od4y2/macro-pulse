"""Cached safe reads for the dashboard (unit U02; extracted from the S14
dashboard so the caching contract is importable and testable in isolation).

Cache contract (the S14 decision is preserved: keys are the API URL string
plus query dimensions, never client objects):

- Only SAFE, idempotent GET reads are cached. A failure is NEVER cached
  (``st.cache_data`` does not store exceptions - a raising call re-executes
  next time), and paid generation (``client.generate_briefing``) is NEVER
  wrapped here. Both are pinned by tests.
- The key includes EVERY query dimension that distinguishes one result from
  another. Full ``fetch_observations`` key: ``api_url`` + ``revision`` +
  ``data_version`` + ``indicator_id`` + ``country_iso3`` + ``vintage_mode``
  ("latest" resolves the newest vintage per group server-side; "all" returns
  every stored vintage) + ``source`` + ``as_of``; the catalog reads key on
  ``api_url`` + ``revision`` + ``data_version``.
- ``revision`` (R04) is the acquired dataset revision (``GET
  /dataset-revision``, acquired once per dashboard run BEFORE the first
  fetch) - the PRIMARY batch key: a publication bumps the revision, so a
  new run reads a new key and can never mix old/new rows. ``CACHE_TTL``
  (60 s) stays as the SECONDARY time bound.
- ``data_version`` is the served S03-pinned contract/schema version
  (``DATA_VERSION``) - the SCHEMA dimension, distinct from dataset
  identity: the three responsibilities service/schema/data are separate.
  The cache is in-memory and per-process: on the single-process Streamlit
  Community Cloud host there is one cache; a multi-worker host would cache
  per worker.
- ``source`` and ``as_of`` are KEY-ONLY dimensions on ``fetch_observations``
  (conservative separation, documented): the raw served rows do NOT depend
  on them - the client query is unchanged - but the key separates scoped
  research reads so a source-filtered or as-of read can never collide with
  an unscoped read of the same indicator/country. Eligibility itself is
  applied downstream by the shared selector (``analysis.vintage``), never
  by mutating the served rows. The sidebar ``as_of`` stays a FRESHNESS cue,
  never a knowability filter at this layer.
- Scoped invalidation: each cached function exposes its OWN ``.clear()``
  (the dashboard's retry paths clear only the relevant functions); there
  is NO global clear here.

Completeness guarantee (R02/A1): the client's ``_get_all`` now returns a
COMPLETE VERIFIED list or raises ``QueryServiceError`` - it pins the
``X-Total-Count`` announced on page one, requires it on every page, advances
by the actual page length to the exact total, and rejects an early empty
page, count drift, an oversized page, an overrun, a malformed body and
duplicate row identities. Because a failure is never cached (above), ONLY
complete verified lists reach this cache and hence any export; a truncated
or duplicate-identity read can never be served as data.

R04 closes the two documented R02-era limitations: (1) route emission now
EXISTS - all four list routes emit ``X-Dataset-Revision`` and the service
exposes ``GET /dataset-revision`` for per-run acquisition; (2) a same-total
content replacement within one schema version IS now detected - when a
revision is supplied the client pins ``X-Dataset-Revision-Pin`` on EVERY
page request (including page one), and a mid-read publication answers
HTTP 409 (``DatasetRevisionConflict``) or trips the unchanged R02
response-pin verification, so the whole batch is discarded and never
cached. The legacy headerless EMPTY first page remains an explicitly
isolated UNVERIFIED path that returns ``[]`` (empty, so it carries no
research data); a headerless NON-EMPTY first-party read fails closed rather
than caching an unverifiable partial list.

Loading feedback is owned by the CALLER (an explicit ``st.spinner``), so these
keep ``show_spinner=False`` and never double-render a spinner on a cache miss.
"""

from __future__ import annotations

import streamlit as st

from macropulse.views.client import QueryServiceClient

# Bounded time-based invalidation (seconds) - the SECONDARY bound; the
# acquired dataset revision is the primary batch key (R04).
CACHE_TTL = 60

# The served S03-pinned contract/schema version, an explicit cache-key
# dimension (the SCHEMA responsibility, distinct from dataset identity).
# A schema-version bump invalidates every cached read.
DATA_VERSION = "s03-v1"

VINTAGE_MODES = ("latest", "all")


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_countries(
    api_url: str, *, revision: str | None = None, data_version: str = DATA_VERSION
) -> list[dict]:
    """All registered economies (safe read; keyed by URL + revision + schema).

    ``revision`` (R04) pins the acquired dataset revision on every page
    request; ``.clear()`` on THIS function is the scoped invalidation seam.
    """
    return QueryServiceClient(api_url).countries(revision=revision)


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_indicators(
    api_url: str, *, revision: str | None = None, data_version: str = DATA_VERSION
) -> list[dict]:
    """All registered indicators (safe read; keyed by URL + revision + schema).

    ``revision`` (R04) pins the acquired dataset revision on every page
    request; ``.clear()`` on THIS function is the scoped invalidation seam.
    """
    return QueryServiceClient(api_url).indicators(revision=revision)


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_observations(
    api_url: str,
    indicator_id: str | None,
    country_iso3: str | None,
    *,
    vintage_mode: str = "latest",
    revision: str | None = None,
    source: tuple | None = None,
    as_of: str | None = None,
    data_version: str = DATA_VERSION,
) -> list[dict]:
    """Observations for one query, keyed by ALL its dimensions.

    ``vintage_mode="latest"`` asks the service for the newest vintage per
    (indicator, country, period, source) group; ``"all"`` returns every
    stored vintage (the provenance chain). The mode is an explicit key
    dimension, so a latest-vintage read and an all-vintages read of the same
    indicator/country can never collide.

    R04: ``revision`` pins the acquired dataset revision on EVERY page
    request (the primary batch key). ``source`` and ``as_of`` are KEY-ONLY
    dimensions - the raw served rows do not depend on them (the client
    query is unchanged); the key separates scoped research reads
    conservatively so they can never collide with an unscoped read.
    ``.clear()`` on THIS function is the scoped invalidation seam.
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
            revision=revision,
        )
    return client.observations(
        indicator_id=indicator_id, country_iso3=country_iso3, revision=revision
    )
