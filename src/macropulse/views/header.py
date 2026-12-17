"""Compact Overview header status (U16.3): freshness cue + source status.

Pure view-model (like ``views.overview``): NO streamlit / plotly import and
no app code at import - pinned by tests. Derives ONE concise status line
from the headline cards plus the existing freshness convention
(``views.labels.freshness_summary``). It adds no new data logic and shows no
raw field codes: providers are named in human terms, and freshness reuses
the closed current / lagging / no_data vocabulary computed against the
caller-chosen as-of date (arithmetic on observation dates - the release
calendar is unpopulated, so no expected-release claim is made).
"""

from __future__ import annotations

from datetime import date

from macropulse.views.labels import freshness_summary
from macropulse.views.overview import HEADLINE_INDICATORS, SOURCE_SYSTEM_NAMES


def overview_status_line(
    cards: list[dict],
    observations: list[dict],
    as_of: date | None,
) -> str:
    """One-line header status: served count, providers and freshness cue.

    ``cards`` are the headline cards (``views.overview.overview_cards``);
    ``observations`` are the served rows for the selection. Unavailable
    series are counted out (named in the cards themselves, never here as a
    raw code). When no as-of date is set the freshness cue is "n/a" rather
    than a fabricated state.
    """
    available = [c for c in cards if c["state"] != "unavailable"]
    served = len(available)
    total = len(HEADLINE_INDICATORS)

    providers: list[str] = []
    for card in available:
        system = (card["latest"]["source"] or {}).get("system")
        name = SOURCE_SYSTEM_NAMES.get(system, system) if system else None
        if name and name not in providers:
            providers.append(name)
    provider_text = " + ".join(providers) if providers else "no served source"

    freshness = "n/a"
    headline_rows = [
        o for o in observations if o["indicator_id"] in HEADLINE_INDICATORS
    ]
    if as_of is not None and headline_rows:
        try:
            rows = freshness_summary(headline_rows, as_of)
        except ValueError:
            rows = []
        states = {r["state"] for r in rows}
        if "lagging" in states:
            freshness = "lagging"
        elif "current" in states:
            freshness = "current"
        elif states:
            freshness = "no data"

    return f"{served} of {total} headline series · {provider_text} · freshness: {freshness}"


__all__ = ["overview_status_line"]
