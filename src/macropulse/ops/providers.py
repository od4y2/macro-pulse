"""Connector construction and fetch conventions for scheduled and snapshot imports."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, NamedTuple

from macropulse.connectors.base import FetchedSeries
from macropulse.connectors.fred import FredConnector
from macropulse.connectors.ilostat import IlostatConnector
from macropulse.connectors.worldbank import WorldBankConnector

ConnectorFactory = Callable[[str], Any]


class SeriesTarget(NamedTuple):
    indicator_id: str
    country_iso3: str
    system: str
    code: str


class _Provider(NamedTuple):
    create: Callable[[], Any]
    fetch: Callable[[Any, SeriesTarget], FetchedSeries]


def _bis_connector():
    # Import the SDMX implementation only when this provider is selected.
    from macropulse.connectors.bis import BisConnector

    return BisConnector()


_PROVIDERS = {
    "world_bank": _Provider(
        WorldBankConnector, lambda c, t: c.fetch_indicator(t.code, t.country_iso3)
    ),
    "fred": _Provider(
        FredConnector, lambda c, t: c.fetch_series(t.code, t.country_iso3)
    ),
    "ilostat": _Provider(
        IlostatConnector, lambda c, t: c.fetch_dataflow(t.code, t.country_iso3)
    ),
    "bis": _Provider(_bis_connector, lambda c, t: c.fetch_policy_rate(t.country_iso3)),
}


def _provider(system: str) -> _Provider:
    try:
        return _PROVIDERS[system]
    except KeyError:
        raise ValueError(f"unknown source system {system!r}") from None


def default_connector_factory(system: str):
    """Build a fresh connector using the environment at call time."""
    return _provider(system).create()


def fetch_target(connector, target: SeriesTarget) -> FetchedSeries:
    """Fetch once using the supplied connector. Callers own retries."""
    return _provider(target.system).fetch(connector, target)
