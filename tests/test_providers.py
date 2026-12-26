"""Provider routing contract. Constructor checks and injected connectors only."""

from unittest.mock import create_autospec

import pytest

from macropulse.catalog import SOURCE_SYSTEMS
from macropulse.connectors.bis import BisConnector
from macropulse.connectors.fred import FredConnector
from macropulse.connectors.ilostat import IlostatConnector
from macropulse.connectors.worldbank import WorldBankConnector
from macropulse.ops import providers, refresh


@pytest.mark.parametrize(
    ("system", "connector_type", "method", "args"),
    [
        ("world_bank", WorldBankConnector, "fetch_indicator", ("CODE", "USA")),
        ("fred", FredConnector, "fetch_series", ("CODE", "USA")),
        ("ilostat", IlostatConnector, "fetch_dataflow", ("CODE", "USA")),
        ("bis", BisConnector, "fetch_policy_rate", ("USA",)),
    ],
)
def test_connector_and_call_convention(
    monkeypatch, system, connector_type, method, args
):
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    assert isinstance(providers.default_connector_factory(system), connector_type)
    connector = create_autospec(connector_type, instance=True)
    target = providers.SeriesTarget("indicator", "USA", system, "CODE")
    call = getattr(connector, method)
    assert providers.fetch_target(connector, target) is call.return_value
    call.assert_called_once_with(*args)


def test_constructor_reads_environment_on_each_call(monkeypatch):
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    assert not providers.default_connector_factory("fred").live
    monkeypatch.setenv("FRED_API_KEY", "synthetic")
    assert providers.default_connector_factory("fred").live


def test_unknown_provider_fails_before_contacting_connector():
    target = providers.SeriesTarget("indicator", "USA", "unknown", "CODE")
    with pytest.raises(ValueError, match="unknown source system 'unknown'"):
        providers.default_connector_factory(target.system)
    with pytest.raises(ValueError, match="unknown source system 'unknown'"):
        providers.fetch_target(None, target)


def test_dispatch_covers_catalog_and_preserves_refresh_imports():
    assert set(providers._PROVIDERS) == set(SOURCE_SYSTEMS)
    assert refresh.SeriesTarget is providers.SeriesTarget
    assert refresh.ConnectorFactory is providers.ConnectorFactory
    assert refresh.default_connector_factory is providers.default_connector_factory
    assert refresh._do_fetch is providers.fetch_target
    assert refresh._latest_by_period is refresh.latest_by_period


@pytest.mark.parametrize("provider", ["fred", "world_bank"])
def test_complete_fetch_preserves_page_text_and_rejects_drift(provider):
    import json

    import httpx

    from macropulse.connectors.base import ConnectorError
    from macropulse.connectors.fred import FredConnector
    from macropulse.connectors.pages import original_pages
    from macropulse.connectors.worldbank import WorldBankConnector

    pages = []

    def handler(request):
        params = request.url.params
        i = len(pages)
        total = 3 if not drift or not i else 4
        values = [2020, 2021] if not i else [2022]
        if provider == "fred":
            assert int(params.get("offset", 0)) == i * 2
            doc = {
                "count": total,
                "offset": i * 2,
                "observations": [
                    {
                        "date": f"{y}-01-01",
                        "realtime_start": "2023-01-01",
                        "value": "1.2",
                    }
                    for y in values
                ],
            }
        else:
            assert int(params.get("page", 1)) == i + 1
            doc = [
                {"page": i + 1, "pages": 2, "total": total},
                [{"date": str(y), "value": 1.2} for y in values],
            ]
        pages.append(json.dumps(doc) + "  ")
        return httpx.Response(200, text=pages[-1])

    def fetch():
        transport = httpx.MockTransport(handler)
        if provider == "fred":
            return FredConnector(api_key="fixture", transport=transport).fetch_series(
                "SYN"
            )
        return WorldBankConnector(transport=transport).fetch_indicator("SYN", "USA")

    drift = False
    result = fetch()
    assert len(pages) == 2 and original_pages(result.raw_payload) == tuple(pages)
    assert [p.period.year for p in result.points] == [2020, 2021, 2022]
    pages.clear()
    drift = True
    with pytest.raises(ConnectorError):
        fetch()
