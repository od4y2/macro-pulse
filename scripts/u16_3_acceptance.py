"""U16.3 read-only acceptance: the Overview is driven by REAL served data
through the shared feature-registration boundary (requirement 6).

Run against the ISOLATED LOCAL query service (loopback only; never production):

    PYTHONPATH=src ~/venvs/mp-dev/bin/python scripts/u16_3_acceptance.py

It independently recomputes the headline cards via the real adapter
(QueryServiceClient) -> FEATURE_REGISTRY.get("overview").loader and asserts the
frozen local pins, the pure-import / stable-ID / capability / rejection
contracts, and the compact header status. No Streamlit runtime, no network
beyond the loopback query service, no credentials printed, no writes.

LOCAL anchor: the local dev DB serves USA policy_rate latest 3.63 @ 2026-08-01.
The isolated staging union adds a Neon-only 2026-09-01 tail (3.75), so this
script is deliberately local-anchored (the staging browser smoke uses
make_staging_pins.py). GDP/CPI/unemployment pins are identical on both stores.
"""

from __future__ import annotations

import subprocess
import sys
from urllib.parse import urlparse

from macropulse.catalog import CATALOG
from macropulse.features import (
    KNOWN_CAPABILITIES,
    FeatureDescriptor,
    FeatureResult,
    build_default_registry,
)
from macropulse.views.client import QueryServiceClient
from macropulse.views.header import overview_status_line
from macropulse.views.overview import HEADLINE_INDICATORS

API_URL = "http://127.0.0.1:8000"
DATA_VERSION = "s03-v1"

# Frozen LOCAL pins (evidence/U16.3/design-notes.md; dev DB md5 f1690d11...).
USA_PINS = {
    "gdp_real_growth": ("2.16", "2025-01-01", "-0.63 pp", "down"),
    "cpi_inflation": ("2.95", "2024-01-01", "-1.17 pp", "down"),
    "unemployment_rate": ("4.2", "2025-01-01", "+0.18 pp", "up"),
    "policy_rate": ("3.63", "2026-08-01", "0 pp", "unchanged"),
}

FAILS: list[str] = []
PASSES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    (PASSES if ok else FAILS).append(f"{name}{(' — ' + detail) if detail else ''}")


def assert_loopback(url: str) -> None:
    host = urlparse(url).hostname
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit(f"refusing non-loopback API URL host {host!r} (no production)")


def pure_import_check() -> None:
    """A fresh interpreter importing macropulse.features pulls in NO
    streamlit/plotly (the boundary is a pure import)."""
    code = (
        "import sys; import macropulse.features; "
        "bad=[m for m in ('streamlit','plotly') if m in sys.modules]; "
        "print(','.join(bad))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
        env={"PYTHONPATH": "src", "PATH": "/usr/bin:/bin"},
    )
    leaked = out.stdout.strip()
    check(
        "pure import (no streamlit/plotly)",
        out.returncode == 0 and not leaked,
        f"leaked={leaked!r}" if leaked else "fresh subprocess clean",
    )


def registry_contracts() -> None:
    reg = build_default_registry()
    check("stable id: registry.ids() == ('overview',)", reg.ids() == ("overview",))
    d = reg.get("overview")
    check(
        "descriptor default + namespace + order",
        d.default is True and d.widget_namespace == "overview" and d.order == 0,
    )
    check(
        "capabilities ⊆ KNOWN_CAPABILITIES",
        d.capabilities <= KNOWN_CAPABILITIES and len(d.capabilities) > 0,
    )
    check("loader/fallback callable", callable(d.loader) and callable(d.fallback))

    # duplicate id rejected
    try:
        reg.register(d)
        check("duplicate id rejected", False, "no ValueError raised")
    except ValueError:
        check("duplicate id rejected", True)

    # unsupported capability/transform rejected at registration
    try:
        reg.register(
            FeatureDescriptor(
                id="bogus",
                nav_label="Bogus",
                order=9,
                capabilities=frozenset({"forecast"}),
                loader=lambda *a, **k: None,
                fallback=lambda *a, **k: "",
            )
        )
        check("unsupported transform rejected", False, "no ValueError raised")
    except ValueError:
        check("unsupported transform rejected", True)

    # empty / non-string id rejected
    for bad_id in ("", 123):
        try:
            reg.register(
                FeatureDescriptor(
                    id=bad_id,
                    nav_label="X",
                    order=9,
                    capabilities=frozenset({"text_summary"}),
                    loader=lambda *a, **k: None,
                    fallback=lambda *a, **k: "",
                )
            )
            check(f"invalid id {bad_id!r} rejected", False)
        except ValueError:
            check(f"invalid id {bad_id!r} rejected", True)


def real_data_drive() -> None:
    assert_loopback(API_URL)
    client = QueryServiceClient(API_URL)
    indicators = client.indicators()
    indicator_by_id = {i["indicator_id"]: i for i in indicators}
    catalog_by_id = {i.indicator_id: i for i in CATALOG}
    reg = build_default_registry()
    loader = reg.get("overview").loader

    # USA — all four headline series served; cards match the frozen pins.
    usa_obs = client.observations(
        indicator_id=None, country_iso3="USA", latest_vintage=True
    )
    usa = loader(
        usa_obs,
        indicator_by_id,
        catalog_by_id,
        economy="USA",
        vintage_mode="latest",
        data_version=DATA_VERSION,
    )
    check("USA result is FeatureResult", isinstance(usa, FeatureResult))
    check("USA feature_id stable", usa.feature_id == "overview")
    cards = {c["indicator_id"]: c for c in usa.values}
    check(
        "USA four cards in HEADLINE order",
        [c["indicator_id"] for c in usa.values] == list(HEADLINE_INDICATORS),
    )
    for ind, (val, period, change, direction) in USA_PINS.items():
        c = cards.get(ind, {})
        latest = c.get("latest") or {}
        chg = c.get("change") or {}
        ok = (
            c.get("state") == "ok"
            and latest.get("value_display") == val
            and latest.get("period") == period
            and chg.get("change_display") == change
            and chg.get("direction") == direction
        )
        check(
            f"USA {ind} pin {val}@{period} {change}",
            ok,
            f"got {latest.get('value_display')}@{latest.get('period')} "
            f"{chg.get('change_display')} ({chg.get('direction')})",
        )
    check("USA mixed dates labeled", len(set(usa.dates)) >= 3, f"dates={usa.dates}")
    check(
        "USA no exclusions / no warnings", usa.exclusions == [] and usa.warnings == []
    )
    check(
        "USA parameters carry the canonical query",
        usa.parameters.get("economy") == "USA"
        and usa.parameters.get("vintage_mode") == "latest"
        and usa.parameters.get("data_version") == DATA_VERSION,
    )
    check(
        "USA text_summary non-empty (component-free fallback)",
        isinstance(usa.text_summary, str) and len(usa.text_summary) > 0,
    )

    # BRA — policy_rate USA-only -> explicit Unavailable, never displaces others.
    bra_obs = client.observations(
        indicator_id=None, country_iso3="BRA", latest_vintage=True
    )
    bra = loader(
        bra_obs,
        indicator_by_id,
        catalog_by_id,
        economy="BRA",
        vintage_mode="latest",
        data_version=DATA_VERSION,
    )
    bcards = {c["indicator_id"]: c for c in bra.values}
    check(
        "BRA four cards, order preserved (missing does not displace)",
        [c["indicator_id"] for c in bra.values] == list(HEADLINE_INDICATORS),
    )
    pol = bcards.get("policy_rate", {})
    check(
        "BRA policy_rate Unavailable (named reason, not zero)",
        pol.get("state") == "unavailable" and bool(pol.get("unavailable_reason")),
        pol.get("unavailable_reason", ""),
    )
    check("BRA exclusions == ['policy_rate']", bra.exclusions == ["policy_rate"])
    check("BRA one warning naming the unavailable series", len(bra.warnings) == 1)
    for ind in ("gdp_real_growth", "cpi_inflation", "unemployment_rate"):
        check(f"BRA {ind} still ok", bcards.get(ind, {}).get("state") == "ok")

    # Compact header status: served count + human providers + freshness, no raw codes.
    status = overview_status_line(usa.values, usa_obs, None)
    check("header status names served count", "4 of 4" in status, status)
    # raw indicator ids and raw source-system codes never appear in the
    # primary reading path; human provider names (World Bank / FRED) do.
    check(
        "header status has no raw field codes",
        "gdp_real_growth" not in status
        and "world_bank" not in status
        and "fred" not in status,
        status,
    )
    check(
        "header uses human provider names",
        ("World Bank" in status or "FRED" in status),
        status,
    )


def main() -> int:
    pure_import_check()
    registry_contracts()
    real_data_drive()
    print(f"U16.3 acceptance: {len(PASSES)} passed, {len(FAILS)} failed")
    for p in PASSES:
        print(f"  PASS {p}")
    for f in FAILS:
        print(f"  FAIL {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
