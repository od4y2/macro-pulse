"""Streamlit entry point. Run from the project root with streamlit run app/dashboard.py."""

from __future__ import annotations

import os
import re
from base64 import b64encode
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from urllib.parse import urlencode

import streamlit as st

import macropulse
from macropulse.catalog import CATALOG
from macropulse.dashboard.context import DashboardContext, show_query_failure
from macropulse.dashboard.navigation import render_pages
from macropulse.views.charts import (
    CONNECT_ALL_NOTE,
    DISPLAY_MODE_LABELS,
    display_mode_for_label,
)
from macropulse.views.chrome_css import dashboard_css
from macropulse.views.client import QueryServiceClient, QueryServiceError
from macropulse.views.fetch import (
    CACHE_TTL,
    DATA_VERSION,
    dataset_revision,
    fetch_countries,
    fetch_indicators,
)
from macropulse.views.labels import (
    FRESHNESS_LAG_STEPS,
    GRADE_MEANINGS,
    QUALITY_BADGES,
    quality_badge,
)
from macropulse.views.naming import indicator_help, option_label
from macropulse.views.overview_theme import focus_css

# Fail before service startup if a cached package belongs to another dashboard.
if getattr(macropulse, "__version__", None) != "0.1.11":
    st.error(
        "MacroPulse dashboard requires package 0.1.11. Reinstall the matching wheel and restart."
    )
    st.stop()

BRAND_DIR = Path(__file__).with_name("brand")

if st.query_params.get("daily") == "1":
    from macropulse.daily.archive import reader_directory
    from macropulse.dashboard.daily import show

    daily = reader_directory(Path(__file__).resolve().parents[1])
    show(daily, icon=BRAND_DIR / "favicon.svg")
    st.stop()

try:
    from macropulse.cloud_runtime import boot
except ImportError:
    pass  # not a cloud deployment: the standalone service is expected
else:
    if not os.environ.get("MACROPULSE_API_URL"):
        boot()

st.set_page_config(
    page_title="MacroPulse",
    page_icon=BRAND_DIR / "favicon.svg",
    layout="wide",
    initial_sidebar_state="collapsed",
)

def workspace_return(params):
    """Carry only public coordinates. Classic selections remain independent."""
    iso = params.get("country", "")
    target = params.get("origin")
    if re.fullmatch(r"[A-Z]{3}", iso):
        year = params.get("year", "")
        if target == "story" and re.fullmatch(r"[12][0-9]{3}", year):
            return f"/?story=jobs&country={iso}&year={year}", f"返回就业专题 · {iso} {year}"
        metric = params.get("metric")
        span = params.get("range")
        if target == "overview" and metric in {i.indicator_id for i in CATALOG} and span in {"5Y", "10Y", "All"}:
            fields = {"page": "overview", "country": iso, "metric": metric, "range": span}
            interval = params.get("opt_interval", "")
            if re.fullmatch(r"[0-9-]{10},[0-9-]{10}", interval):
                fields["opt_interval"] = interval
            en = params.get("lang") == "en"
            label = {
                "gdp_real_growth": ("实际 GDP 增速", "Real GDP growth"),
                "cpi_inflation": ("CPI 涨幅", "CPI inflation"),
                "unemployment_rate": ("失业率", "Unemployment"),
                "youth_unemployment_rate": ("青年失业率", "Youth unemployment"),
            }.get(metric, (metric, metric))[int(en)]
            title = "Return to workspace" if en else "返回工作台"
            return "/?" + urlencode(fields), f"{title} · {iso} · {label}"
    return "/", "返回工作台"


st.markdown(f"<style>{dashboard_css()}{focus_css()}</style>", unsafe_allow_html=True)
toolbar = st.container(key="mp-top", horizontal=True, vertical_alignment="center")
with toolbar:
    return_href, return_title = workspace_return(st.query_params)
    st.html(
        f'<a class="mp-daily-link" href="{escape(return_href)}" target="_self">← {escape(return_title)}</a>',
        width="content",
    )
    logo = b64encode((BRAND_DIR / "macropulse.svg").read_bytes()).decode("ascii")
    st.html(
        '<h1 id="macropulse">'
        f'<img src="data:image/svg+xml;base64,{logo}" alt="MacroPulse" '
        'style="display:block;width:14rem;max-width:100%;height:auto"></h1>'
    )
    st.html(
        '<a class="mp-daily-link" href="?daily=1">每日宏观观察</a>',
        width="content",
    )

client = QueryServiceClient.from_env()
API_URL = client.base_url


def _render_query_failure(exc: Exception, retry_key: str) -> None:
    show_query_failure(API_URL, exc, retry_key)
    st.stop()


# U16: one global chart-display preference, mirrored by an obvious in-page
# mobile entry below. Initialize the canonical key ONCE; the sidebar selectbox
# and the in-page radio both bind to it through on_change callbacks and are
# created WITHOUT index=, so a value the other control wrote to session_state
# is honored on the next run (callbacks fire before widgets re-instantiate).
if "chart-display-mode" not in st.session_state:
    st.session_state["chart-display-mode"] = DISPLAY_MODE_LABELS["continuous_segments"]


def _sync_mode_from_sidebar() -> None:
    st.session_state["chart-display-mode-inline"] = st.session_state[
        "chart-display-mode"
    ]


def _sync_mode_from_inline() -> None:
    st.session_state["chart-display-mode"] = st.session_state[
        "chart-display-mode-inline"
    ]


with st.sidebar:
    st.subheader("Query service")
    try:
        health = client.health()
    except QueryServiceError as exc:
        _render_query_failure(exc, "retry-health")
    if health.get("status") != "ok":
        _render_query_failure(
            QueryServiceError(
                f"service reports {health.get('status')} ({health.get('data_mode')})"
            ),
            "retry-health-status",
        )
    dataset_revision.set(client.revision)
    if not client.revision:
        st.caption(
            "Unpinned data. Cross-page consistency is unverified. Exports and generation are disabled."
        )
    # U04: a useful service status stays public; the localhost URL and the
    # version/cache internals moved to the collapsed "Developer diagnostics"
    # expander at the page foot (out of the public sidebar).
    st.caption(f"Service: {health.get('status')} · data: {health.get('data_mode')}")
    st.divider()
    # U04.1: a global, view-only chart preference. The stable key keeps the
    # choice across reruns, tab navigation and country/indicator switches;
    # the mode is NOT part of any fetch cache key, so switching costs no
    # API request. Default = the verified U04 behavior.
    display_mode_label = st.selectbox(
        "Chart Display Mode",
        list(DISPLAY_MODE_LABELS.values()),
        key="chart-display-mode",
        on_change=_sync_mode_from_sidebar,
        help=(
            "Observed Points: markers only, no lines. Continuous Segments "
            "(default): lines join consecutive observed periods; missing "
            "intervals stay disconnected. Connect All Observations: adds "
            "dashed visual-only bridges between genuine observed points "
            "across missing intervals - never interpolation; data, tables "
            "and calculations are unchanged."
        ),
    )
    display_mode = display_mode_for_label(display_mode_label)
    if display_mode == "connect_all":
        st.caption(CONNECT_ALL_NOTE)
    st.divider()
    # Freshness is computed against this caller-chosen date. The default is
    # today in UTC (a render-layer clock read); every label derives from the
    # value, never from a hidden clock.
    as_of = st.date_input("As-of date (freshness)", value=datetime.now(UTC).date())
    if as_of is None:
        as_of = datetime.now(UTC).date()
        st.info(f"No freshness date selected. Using today in UTC ({as_of}).")

try:
    with st.spinner("Loading panel data…"):
        countries = fetch_countries(API_URL)
        indicators = fetch_indicators(API_URL)
except QueryServiceError as exc:
    _render_query_failure(exc, "retry-panel")

if not countries or not indicators:
    st.info(
        "The query service has no countries/indicators registered yet - the "
        "database behind it is empty. Nothing is shown rather than inferred."
    )
    st.stop()

country_labels = {c["iso3"]: c["name"] for c in countries}
# Indicator naming is tiered (views.naming): selectors and chart titles
# show the display-name + unit tiers; the FULL served name and internal
# code stay reachable in each widget's native help tooltip (below), in
# the methodology expander, and in every table's indicator_id column.
# Underlying fields, widget keys and query params are untouched.
indicator_by_id = {i["indicator_id"]: i for i in indicators}
option_labels = {
    i["indicator_id"]: option_label(i["indicator_id"], i["name"], i["unit"])
    for i in indicators
}
INDICATOR_HELP = indicator_help(indicators)
catalog_by_id = {i.indicator_id: i for i in CATALOG}

EVIDENCE_LABEL_MEANINGS = {
    "real": "live-retrieved from the provider API",
    "mocked": "deterministic no-key fixture (connector fixture mode)",
    "synthetic": "test fixture - never presented as observed",
    "cached": "reserved: the S17 refresh layer stores real data or "
    "records failure; no cached rows are emitted",
    "external": "document-verified registry entry (case study; a document, "
    "never an API observation)",
}


with toolbar.popover("Labels legend"):
    st.caption(
        "Observed macroeconomic data with full provenance. No forecasts, no causal "
        "claims, no investment advice. Every row carries its evidence label, "
        "vintage, and source; missing values are named, never imputed."
    )

    badge_lines = [
        f"- {quality_badge(grade)} — {GRADE_MEANINGS[grade]}"
        for grade in QUALITY_BADGES
    ]
    st.markdown("**Quality badges** (S07 closed vocabulary)")
    st.markdown("\n".join(badge_lines))
    st.markdown(
        f"**Freshness** (presentation convention, computed against the "
        f"as-of date in the sidebar): *current* = last observed period is "
        f"fewer than {FRESHNESS_LAG_STEPS} frequency steps old; *lagging* = "
        f"{FRESHNESS_LAG_STEPS} steps or more; *no_data* = nothing observed. "
        "Arithmetic on observation dates - the release calendar is "
        "unpopulated, so no expected-release claim is made."
    )
    st.markdown("**Evidence labels** (S01 vocabulary)")
    st.markdown(
        "\n".join(
            f"- {name} — {meaning}" for name, meaning in EVIDENCE_LABEL_MEANINGS.items()
        )
    )

# U16: an obvious in-page chart-mode entry, reachable on mobile WITHOUT opening
# the collapsed sidebar. It mirrors the sidebar "Chart Display Mode" selectbox
# (same three modes, same global preference) via the sync callbacks above. The
# label differs in case so the two controls never collide; collapsed by default
# to protect the overview fold. Dashed bridges stay visual-only — data, tables
# and calculations are unchanged in every mode.
with toolbar.popover("Chart display mode"):
    if "chart-display-mode-inline" not in st.session_state:
        st.session_state["chart-display-mode-inline"] = st.session_state[
            "chart-display-mode"
        ]
    st.radio(
        "Chart display mode",
        list(DISPLAY_MODE_LABELS.values()),
        key="chart-display-mode-inline",
        on_change=_sync_mode_from_inline,
        help=(
            "Same three modes as the sidebar Chart Display Mode. Observed "
            "Points: markers only. Continuous Segments (default): lines join "
            "consecutive observed periods, gaps stay disconnected. Connect All "
            "Observations: dashed visual-only bridges across gaps - never "
            "interpolation."
        ),
    )


render_pages(
    DashboardContext(
        client=client,
        as_of=as_of,
        display_mode=display_mode,
        country_labels=country_labels,
        indicator_by_id=indicator_by_id,
        catalog_by_id=catalog_by_id,
        option_labels=option_labels,
        indicator_help=INDICATOR_HELP,
    )
)

st.divider()
# U04: localhost/developer diagnostics live here (collapsed), out of the
# public sidebar; the sidebar keeps only the useful service status.
st.caption(
    "**Explore** Country view · Comparison view · **Research** Research lab · "
    "Provenance view · **Briefing** AI briefing · **Methodology** Labels legend "
    "+ methodology expanders"
)

with st.expander("Developer diagnostics"):
    st.caption(
        "Local development details - the reading experience above needs none of this."
    )
    st.code(API_URL, language="text")
    st.markdown(
        f"- data version: `{DATA_VERSION}` · read-cache TTL: {CACHE_TTL}s "
        "(failures and paid generation are never cached)\n"
        f"- health: {health.get('status')} / {health.get('data_mode')} · "
        "vintage modes: latest / all"
    )
st.caption(
    "MacroPulse InnovationLab · data served by the MacroPulse query service · "
    "evidence vocabulary: real / synthetic / mocked / cached / external"
)
