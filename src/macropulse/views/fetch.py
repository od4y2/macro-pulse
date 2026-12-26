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
  and is independent of the dataset revision. The dashboard binds this
  revision on every run. Legacy services rely on a bounded TTL.

Loading feedback is owned by the CALLER (an explicit ``st.spinner``), so these
keep ``show_spinner=False`` and never double-render a spinner on a cache miss.
"""

from __future__ import annotations

from contextvars import ContextVar
from functools import wraps

import streamlit as st

from macropulse.analysis.vintage import VintageConflictError, latest_by_indicator
from macropulse.selection import (
    validate_series,
)
from macropulse.views.client import QueryServiceClient, QueryServiceError

# Bounded time-based invalidation (seconds). A refresh is reflected within
# this window; see the module docstring for the host/contract limitation.
CACHE_TTL = 60

# The served S03-pinned contract/schema version, an explicit cache-key
# dimension. A schema-version bump invalidates every cached read.
DATA_VERSION = "s03-v1"

dataset_revision: ContextVar[str | None] = ContextVar("dataset_revision", default=None)


def _cached_read(read):
    """Pass the request-local pin as an explicit Streamlit cache dimension."""
    cached = st.cache_data(ttl=CACHE_TTL, show_spinner=False)(read)

    @wraps(read)
    def fetch(*args, **kwargs):
        kwargs.setdefault("revision", dataset_revision.get())
        return cached(*args, **kwargs)

    fetch.clear = cached.clear
    return fetch


VINTAGE_MODES = ("latest", "all")


@_cached_read
def fetch_countries(
    api_url: str, *, revision: str | None = None, data_version: str = DATA_VERSION
) -> list[dict]:
    """All registered economies (safe read; keyed by URL + data version)."""
    return QueryServiceClient(api_url, revision=revision).countries()


@_cached_read
def fetch_indicators(
    api_url: str, *, revision: str | None = None, data_version: str = DATA_VERSION
) -> list[dict]:
    """All registered indicators (safe read; keyed by URL + data version)."""
    return QueryServiceClient(api_url, revision=revision).indicators()


@_cached_read
def fetch_observations(
    api_url: str,
    indicator_id: str | None,
    country_iso3: str | None,
    *,
    revision: str | None = None,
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
        rows = client.observations(
            indicator_id=indicator_id,
            country_iso3=country_iso3,
            latest_vintage=True,
            revision=revision,
        )
        try:
            latest_by_indicator(
                rows
            )  # Validate before caching. Preserve original history.
        except VintageConflictError as exc:
            raise QueryServiceError(str(exc)) from exc
        validate_series(rows, require_source=True)
        return rows
    return client.observations(
        indicator_id=indicator_id, country_iso3=country_iso3, revision=revision
    )
