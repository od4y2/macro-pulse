"""MacroPulse dashboard (units S14-S18): country, comparison, provenance
views with freshness labels, quality badges, and limitations, rendered
in the editorial visual language (muted validated palette, entity-
colored comparison charts with focus emphasis, documented-episode
bands) with the first-round UI
refinement applied (2026-11-01): ink-blue + cool-white tokens, serif
page title only, centrally managed chrome CSS (views/chrome_css.py).

Thin Streamlit rendering over the S13 query service; all data shaping
lives in tested, pure functions (``macropulse.views.assembly``), labels
in ``macropulse.views.labels``, and fetching in
``macropulse.views.client``. Static indicator methodology (limitations,
comparability notes) is read from the code-level S02 catalog - the same
source the S13 methodology endpoints read formulas from - so the pinned
API contract stays unchanged.

Run (from the repo root, until the editable install is repaired in E01):

    PYTHONPATH=src .venv/bin/streamlit run app/dashboard.py

Requires the query service to be running:

    PYTHONPATH=src .venv/bin/python -m uvicorn macropulse.api.main:app --port 8000

(or set ``MACROPULSE_API_URL`` to point elsewhere).

Single-process hosts (Streamlit Community Cloud): the service runs on
an in-process thread instead of a standalone uvicorn - see
``macropulse.cloud_runtime``. When that module is absent, the
standalone service above is expected to be running.
"""

from __future__ import annotations

import functools
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import streamlit as st

try:
    from macropulse.cloud_runtime import boot
except ImportError:
    pass  # not a cloud deployment: the standalone service is expected
else:
    boot()

from macropulse.catalog import CATALOG

# R04 (A4 companion): the dashboard NEVER builds a UI database engine. The
# sanitized branch-identity diagnostic is SERVICE-SIDE and click-gated below
# (the query service exposes its own allowlisted identity + sentinel); the
# former direct make_engine()/build_sentinel() imports are removed.
# U16.3 foundation boundary: features register explicitly through a shared
# result + registry (pure import, no Streamlit). The Overview below is driven
# by real served data through this boundary; a second feature registers the
# same way without editing the macro calculation, navigation core or schema.
from macropulse.features import (
    build_default_case_registry,
    build_default_profile_registry,
    build_default_registry,
)
from macropulse.ui.navigation import TAB_LABELS
from macropulse.ui.renderers import _render_query_failure
from macropulse.ui.renderers.briefing import render_briefing
from macropulse.ui.renderers.comparison import render_comparison
from macropulse.ui.renderers.country import render_country
from macropulse.ui.renderers.overview import render_overview
from macropulse.ui.renderers.provenance import render_provenance
from macropulse.ui.renderers.research import render_research
from macropulse.ui.state import (
    _sync_mode_from_inline,
    _sync_mode_from_sidebar,
    init_display_mode,
)
from macropulse.views.charts import (
    CONNECT_ALL_NOTE,
    DISPLAY_MODE_LABELS,
    display_mode_for_label,
)
from macropulse.views.chrome_css import dashboard_css
from macropulse.views.client import (
    LegacyRevisionUnavailable,
    QueryServiceClient,
    QueryServiceError,
)
from macropulse.views.fetch import (
    CACHE_TTL,
    DATA_VERSION,
    fetch_countries,
    fetch_indicators,
)
from macropulse.views.labels import (
    FRESHNESS_LAG_STEPS,
    GRADE_MEANINGS,
    QUALITY_BADGES,
    quality_badge,
)
from macropulse.views.naming import (
    indicator_help,
    option_label,
)

st.set_page_config(page_title="MacroPulse", page_icon="🌍", layout="wide")

# One explicit feature registry for the shell (Overview registered first).
FEATURE_REGISTRY = build_default_registry()

# U16.5: one explicit research-case registry (four real economic questions).
# Each case is a descriptor with required capabilities, default parameters and a
# pure result builder reusing the existing engines; a fifth case registers the
# same way without editing the macro calculation, navigation core or schema.
CASE_REGISTRY = build_default_case_registry()

# U16.6: one explicit profile entity-kind registry (the real "country" kind).
# A second entity kind (e.g. a test-only peer bloc grouping REAL economies)
# registers through register() alone - no catalog / scope / navigation / schema
# edit. The Country view renders the profile through this boundary.
PROFILE_REGISTRY = build_default_profile_registry()

# Chrome styling is centrally managed: colors come from the views.theme
# tokens, selectors are stable data-testid/data-baseweb hooks only, and
# what config.toml themes natively is not repeated here. The serif
# display face (Spectral - financial-press faces are proprietary and are
# NOT used) is reserved for the page title; it degrades to Georgia
# offline rather than substituting silently. Everything else stays the
# system sans (config.toml pins light mode).
st.markdown(f"<style>{dashboard_css()}</style>", unsafe_allow_html=True)

st.title("MacroPulse")
st.caption(
    "Observed macroeconomic data with full provenance. No forecasts, no causal "
    "claims, no investment advice. Every row carries its evidence label, "
    "vintage, and source; missing values are named, never imputed."
)

client = QueryServiceClient.from_env()
API_URL = client.base_url


@functools.cache
def _code_sha() -> str | None:
    """R05 (E3): the running checkout's commit SHA for research manifests.

    Read lazily from the repository containing this file. ANY failure (no
    git binary, not a checkout, timeout) returns None - the manifest records
    unknown, never a fabricated identity. Recorded SEPARATELY from the CSV
    hashes and the dataset revision snapshot.
    """
    try:
        repo_root = Path(__file__).resolve().parent.parent
        out = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


# Initialize the canonical chart-display key before any widget is created.
init_display_mode()

with st.sidebar:
    st.subheader("Query service")
    try:
        health = client.health()
    except QueryServiceError as exc:
        _render_query_failure(exc, "retry-health", API_URL)
    if health.get("status") != "ok":
        _render_query_failure(
            QueryServiceError(
                f"service reports {health.get('status')} ({health.get('data_mode')})"
            ),
            "retry-health-status",
            API_URL,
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

# Never downgrade an API that has already supplied a verified revision.
_revision_key = f"revision-capable:{API_URL}"
DATASET_REVISION = None
try:
    DATASET_REVISION = client.dataset_revision()["revision"]
    st.session_state[_revision_key] = True
except LegacyRevisionUnavailable as exc:
    if not client.legacy_allowed or st.session_state.get(_revision_key):
        _render_query_failure(exc, "retry-revision", API_URL)
    st.warning(
        "Legacy service: dataset revision unavailable. Results and exports are unpinned."
    )
except QueryServiceError as exc:
    _render_query_failure(exc, "retry-revision", API_URL)

try:
    with st.spinner("Loading panel data…"):
        countries = fetch_countries(API_URL, revision=DATASET_REVISION)
        indicators = fetch_indicators(API_URL, revision=DATASET_REVISION)
except QueryServiceError as exc:
    _render_query_failure(exc, "retry-panel", API_URL)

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


with st.expander("Labels legend"):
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

# U04 group map: the existing tools keep their exact tab labels, widget keys
# and state; the groups name where each tool lives. Methodology is the Labels
# legend above plus each view's indicator-methodology expander.
st.caption(
    "**Explore** Country view · Comparison view · **Research** Research lab · "
    "Provenance view · **Briefing** AI briefing · **Methodology** Labels legend "
    "+ methodology expanders"
)

# U16: an obvious in-page chart-mode entry, reachable on mobile WITHOUT opening
# the collapsed sidebar. It mirrors the sidebar "Chart Display Mode" selectbox
# (same three modes, same global preference) via the sync callbacks above. The
# label differs in case so the two controls never collide; collapsed by default
# to protect the overview fold. Dashed bridges stay visual-only — data, tables
# and calculations are unchanged in every mode.
with st.expander("Chart display mode", expanded=False):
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


(
    tab_overview,
    tab_country,
    tab_comparison,
    tab_research,
    tab_provenance,
    tab_briefing,
) = st.tabs(list(TAB_LABELS))


with tab_overview:
    render_overview(
        API_URL=API_URL,
        DATASET_REVISION=DATASET_REVISION,
        as_of=as_of,
        display_mode=display_mode,
        country_labels=country_labels,
        indicator_by_id=indicator_by_id,
        catalog_by_id=catalog_by_id,
        FEATURE_REGISTRY=FEATURE_REGISTRY,
        CASE_REGISTRY=CASE_REGISTRY,
    )

with tab_country:
    render_country(
        API_URL=API_URL,
        DATASET_REVISION=DATASET_REVISION,
        as_of=as_of,
        display_mode=display_mode,
        country_labels=country_labels,
        indicator_by_id=indicator_by_id,
        option_labels=option_labels,
        INDICATOR_HELP=INDICATOR_HELP,
        catalog_by_id=catalog_by_id,
    )

with tab_comparison:
    render_comparison(
        API_URL=API_URL,
        DATASET_REVISION=DATASET_REVISION,
        as_of=as_of,
        display_mode=display_mode,
        country_labels=country_labels,
        indicator_by_id=indicator_by_id,
        option_labels=option_labels,
        INDICATOR_HELP=INDICATOR_HELP,
        catalog_by_id=catalog_by_id,
    )

with tab_research:
    render_research(
        API_URL=API_URL,
        DATASET_REVISION=DATASET_REVISION,
        country_labels=country_labels,
        indicator_by_id=indicator_by_id,
        option_labels=option_labels,
        INDICATOR_HELP=INDICATOR_HELP,
        code_sha_fn=_code_sha,
    )

with tab_provenance:
    render_provenance(
        API_URL=API_URL,
        DATASET_REVISION=DATASET_REVISION,
        display_mode=display_mode,
        country_labels=country_labels,
        indicator_by_id=indicator_by_id,
        option_labels=option_labels,
        INDICATOR_HELP=INDICATOR_HELP,
        catalog_by_id=catalog_by_id,
    )

with tab_briefing:
    render_briefing(
        API_URL=API_URL,
        DATASET_REVISION=DATASET_REVISION,
        as_of=as_of,
        country_labels=country_labels,
        indicator_by_id=indicator_by_id,
    )

st.divider()
# U04: localhost/developer diagnostics live here (collapsed), out of the
# public sidebar; the sidebar keeps only the useful service status.
with st.expander("Developer diagnostics"):
    st.caption(
        "Local development details - the reading experience above needs none of this."
    )
    st.code(API_URL, language="text")
    st.markdown(
        f"- data version: `{DATA_VERSION}` · read-cache TTL: {CACHE_TTL}s "
        "(failures and paid generation are never cached)\n"
        f"- dataset revision: `{DATASET_REVISION or 'unpinned (legacy service)'}` "
        "(acquired once per run; pinned on every list read)\n"
        f"- health: {health.get('status')} / {health.get('data_mode')} · "
        "vintage modes: latest / all"
    )
st.caption(
    "MacroPulse InnovationLab · data served by the MacroPulse query service · "
    "evidence vocabulary: real / synthetic / mocked / cached / external"
)
