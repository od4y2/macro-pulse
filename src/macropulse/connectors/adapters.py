"""Provider adapter bindings (unit R07, audit A5).

ONE explicit binding per source system replaces the former two-place
dispatch in ``ops.refresh`` (constructor ``if``-chain + fetch-method
``if``-chain). Each binding pairs a lazy connector factory with an
adapter function that maps a structural fetch target onto the provider's
own public method and returns the shared ``FetchedSeries`` contract:

- ``world_bank`` -> ``fetch_indicator(code, country_iso3)``
- ``fred``       -> ``fetch_series(code, country_iso3)``
- ``ilostat``    -> ``fetch_dataflow(code, country_iso3)``
- ``bis``        -> ``fetch_policy_rate(country_iso3)`` (U15 additive:
  monthly (M) national policy instrument, full history; the series code
  is not a BIS query parameter).

Adding a provider means adding ONE entry here (plus its connector and
catalog governance) - no existing provider or macro edit. The table is
explicit and static: no dynamic plugin discovery, no entry-point magic.

``FetchTarget`` is a structural protocol so this module never imports
``ops`` (``ops.refresh.SeriesTarget`` satisfies it). Persistence, retry
orchestration and the FRED no-API-key guard stay in ``ops.refresh``;
provider-specific parsing, timeout/retry classification and raw-payload
preservation stay in the connectors.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, NamedTuple, Protocol

from macropulse.connectors.base import FetchedSeries
from macropulse.connectors.fred import FredConnector
from macropulse.connectors.ilostat import IlostatConnector
from macropulse.connectors.worldbank import WorldBankConnector


class FetchTarget(Protocol):
    """Structural view of a planned series (ops.refresh.SeriesTarget)."""

    system: str
    code: str
    country_iso3: str


class ProviderBinding(NamedTuple):
    """One provider's construction + fetch dispatch, bound together."""

    factory: Callable[[], Any]
    fetch: Callable[[Any, FetchTarget], FetchedSeries]


def fetch_world_bank(connector: Any, target: FetchTarget) -> FetchedSeries:
    """World Bank indicator API: code + country identify the series."""
    return connector.fetch_indicator(target.code, target.country_iso3)


def fetch_fred(connector: Any, target: FetchTarget) -> FetchedSeries:
    """FRED series observations: code + country (ALFRED vintage defaults)."""
    return connector.fetch_series(target.code, target.country_iso3)


def fetch_ilostat(connector: Any, target: FetchTarget) -> FetchedSeries:
    """ILOSTAT dataflow: code + country (sex/time defaults in connector)."""
    return connector.fetch_dataflow(target.code, target.country_iso3)


def fetch_bis(connector: Any, target: FetchTarget) -> FetchedSeries:
    """BIS policy rate: country only; monthly (M), full history (U15)."""
    return connector.fetch_policy_rate(target.country_iso3)


def _world_bank_factory() -> Any:
    return WorldBankConnector()


def _fred_factory() -> Any:
    return FredConnector()


def _ilostat_factory() -> Any:
    return IlostatConnector()


def _bis_factory() -> Any:
    # U15 additive: lazy import keeps the refresh layer loadable independent
    # of the BIS connector module (keyless public SDMX service).
    from macropulse.connectors.bis import BisConnector

    return BisConnector()


# The single dispatch table, keyed by the EXACT existing source-system
# identifiers (catalog ``SourceRef.system`` values). Order is cosmetic;
# lookup is by key only.
PROVIDER_BINDINGS: dict[str, ProviderBinding] = {
    "world_bank": ProviderBinding(_world_bank_factory, fetch_world_bank),
    "fred": ProviderBinding(_fred_factory, fetch_fred),
    "ilostat": ProviderBinding(_ilostat_factory, fetch_ilostat),
    "bis": ProviderBinding(_bis_factory, fetch_bis),
}


def binding_for(system: str) -> ProviderBinding:
    """Look up one binding; unknown systems are refused, never guessed."""
    try:
        return PROVIDER_BINDINGS[system]
    except KeyError:
        raise ValueError(f"unknown source system {system!r}") from None


def register_binding(system: str, binding: ProviderBinding) -> None:
    """Bind an additional provider (test seam for a fifth fake source).

    A genuinely new PERSISTED source still requires catalog/schema
    governance; registration alone never approves one.
    """
    PROVIDER_BINDINGS[system] = binding


def connector_for(system: str) -> Any:
    """Construct the real connector for a source system (env-driven)."""
    return binding_for(system).factory()


def fetch_via_binding(connector: Any, target: FetchTarget) -> FetchedSeries:
    """Dispatch one fetch through the binding for ``target.system``."""
    return binding_for(target.system).fetch(connector, target)
