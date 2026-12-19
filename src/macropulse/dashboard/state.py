"""Transitions shared across controls or pages. State is per Streamlit session."""

from __future__ import annotations

from collections.abc import MutableMapping

from macropulse.views.pairing import (
    AGGREGATION_ANNUAL_MEAN,
    PAIR_TRANSFORM_LABELS,
    SAMPLE_MODE_LABELS,
)


def select_profile(state: MutableMapping, economy: str) -> None:
    ns = "country-profile"
    # Atomic country change: drop a stale peer comparison and a colliding peer so
    # no previous economy's comparison leaks under the new name (state isolation).
    last_key = f"{ns}-last-economy"
    if state.get(last_key) != economy:
        state[last_key] = economy
        state.pop(f"{ns}-compare-active", None)
        if state.get(f"{ns}-peer") == economy:
            state.pop(f"{ns}-peer", None)


def open_comparison(
    state: MutableMapping, economy: str, peer: str, indicator: str
) -> None:
    state["comparison-countries"] = [economy, peer]
    state["comparison-indicator"] = indicator
    state["country-profile-compare-active"] = True


FULL_RANGE = "(full range)"


def apply_research_preset(
    state: MutableMapping, preset: dict, country_labels: dict[str, str]
) -> None:
    state["research-lab-mode"] = SAMPLE_MODE_LABELS[preset["mode"]]
    state["research-lab-x"] = preset["x_indicator"]
    state["research-lab-y"] = preset["y_indicator"]
    state["research-lab-x-transform"] = PAIR_TRANSFORM_LABELS[preset["x_transform"]]
    state["research-lab-y-transform"] = PAIR_TRANSFORM_LABELS[preset["y_transform"]]
    state["research-lab-lag"] = preset["lag_steps"]
    state["research-lab-aggregate"] = preset["aggregation"] == AGGREGATION_ANNUAL_MEAN
    if preset["mode"] == "time_series":
        state["research-lab-economy"] = (
            "USA" if "USA" in country_labels else next(iter(country_labels))
        )
    else:
        state["research-lab-economies"] = list(country_labels)
    state["research-lab-start"] = FULL_RANGE
    state["research-lab-end"] = FULL_RANGE
