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
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

import streamlit as st

try:
    from macropulse.cloud_runtime import boot
except ImportError:
    pass  # not a cloud deployment: the standalone service is expected
else:
    boot()

from macropulse.analysis.research import (
    ResearchRequest,
    compute_pair_research,
    request_from_preset,
    sample_identity,
)

from macropulse.briefing.prose import display_value
from macropulse.case_study.macro_episodes import MACRO_EPISODES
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
    TIMELINE_EVENT_TYPES,
    CountryProfileAdapter,
    build_country_profile,
    build_default_case_registry,
    build_default_profile_registry,
    build_default_registry,
    build_latest_updates,
    build_peer_comparison,
    build_replay_timeline,
    build_timeline,
)
from macropulse.views.annotations import (
    episode_captions,
    episodes_in_range,
)
from macropulse.views.annual_comparison import (
    ANNUAL_MEAN_DEFINITION,
    annual_bar_text_summary,
    annual_coverage_note,
    annual_incompatible_coverage,
    common_annual_bars,
    latest_common_complete_year,
    mixed_latest_dates_message,
    no_common_annual_message,
)
from macropulse.views.assembly import (
    _fmt_value,
    briefing_highlights,
    chart_traces,
    common_period_bars,
    comparison_matrix,
    comparison_presets,
    country_view_rows,
    coverage_counts,
    coverage_state,
    covered_countries,
    default_chart_range,
    grid_span,
    heatmap_matrix,
    latest_available_bars,
    latest_common_period,
    provenance_rows,
)
from macropulse.views.briefing_view import (
    briefing_fingerprint,
    briefing_is_stale,
    briefing_preview,
    briefing_summary,
    briefing_themes,
    conflicting_signals,
    methodology_rows,
)
from macropulse.views.charts import (
    COMPARISON_VIEW_LABELS,
    CONNECT_ALL_NOTE,
    DISPLAY_MODE_LABELS,
    add_fit_line,
    bar_chart,
    comparison_view_for_label,
    display_mode_for_label,
    heatmap_chart,
    line_chart,
    revision_bar,
    scatter_chart,
)
from macropulse.views.chrome_css import dashboard_css
from macropulse.views.client import (
    DatasetRevisionConflict,
    QueryServiceClient,
    QueryServiceError,
)
from macropulse.views.fetch import (
    CACHE_TTL,
    DATA_VERSION,
    fetch_countries,
    fetch_indicators,
    fetch_observations,
)
from macropulse.views.gdp_levels import (
    GDP_INDICATOR_ID,
    GDP_RELATIVE_GROWTH_NOTE,
    gdp_level_coverage_rows,
)
from macropulse.views.header import overview_status_line
from macropulse.views.indexing import (
    base_values,
    eligible_common_bases,
    index_eligibility,
    indexed_chart_traces,
    indexed_export_csv,
    indexed_matrix_rows,
    indexed_series,
)
from macropulse.views.international_rates import (
    PILOT_NOTES,
    convention_groups,
    convention_label,
    convention_warning,
    definition_notes,
    rate_coverage_rows,
)
from macropulse.views.labels import (
    ARCHIVE_VIEW_NOTE,
    ASSUMPTIONS_NOTE,
    BRIEFING_CONFLICT_NOTE,
    BRIEFING_METHODOLOGY_NOTE,
    BRIEFING_PREVIEW_NOTE,
    BRIEFING_STALE_NOTE,
    BRIEFING_THEMATIC_NOTE,
    CONFIRMED_RELEASE_NOTE,
    CONFLICTING_TIMESTAMP_NOTE,
    COVARIANCE_NOTE,
    CROSS_SECTION_NOTE,
    FIRST_RELEASE_MARKS_NOTE,
    FIRST_STORED_NOTE,
    FRESHNESS_LAG_STEPS,
    GRADE_MEANINGS,
    HEATMAP_ENCODING_NOTE,
    INDEX_FORMULA_NOTE,
    LAG_NOTE,
    LATEST_AVAILABLE_NOTE,
    NO_CAUSAL_NOTE,
    NO_MULTIVINTAGE_NOTE,
    PAIRING_NOTE,
    QUALITY_BADGES,
    REGRESSION_NOTE,
    REPLAY_INCOMPLETE_NOTE,
    REPLAY_LATEST_NOTE,
    REPLAY_NO_RELEASE_NOTE,
    REPLAY_NOTE,
    REPLAY_TIMEZONE_NOTE,
    REPLAY_UNAVAILABLE_NOTE,
    REVISION_NOTE,
    SAME_VALUE_NOTE,
    SAMPLE_POLICY_NOTE,
    SINGLE_VINTAGE_NOTE,
    THREE_POINT_NOTE,
    VALUE_MODE_LABELS,
    WINDOW_NOTE,
    aggregation_note,
    archive_history_caption,
    chart_caption,
    common_period_caption,
    coverage_caption,
    coverage_state_note,
    empty_pair_message,
    empty_selection_message,
    fit_unavailable_message,
    frequency_incompatibility_message,
    freshness_summary,
    index_exclusion_message,
    indexed_base_caption,
    latest_releases_caption,
    merge_freshness,
    missingness_note,
    mixed_units_message,
    no_eligible_base_message,
    pair_caption,
    quality_badge,
    regression_caption,
    replay_exclusions_caption,
    replay_history_caption,
    revision_bar_caption,
    revision_history_caption,
    survey_wave_note,
    three_point_caption,
    value_mode_for_label,
    vintage_marks_caption,
    window_caption,
    window_unavailable_message,
)
from macropulse.views.naming import (
    display_name,
    indicator_help,
    option_label,
    unit_display,
    wrap_title,
)
from macropulse.views.overview import (
    PERCENT_UNITS,
    ten_year_range,
)
from macropulse.views.pairing import (
    AGGREGATION_ANNUAL_MEAN,
    PAIR_PRESETS,
    PAIR_TRANSFORM_LABELS,
    SAMPLE_MODE_LABELS,
    exclusion_rows,
    frequencies_compatible,
    indicator_frequency,
    pair_export_csv,
    pair_matrix_rows,
    pair_transform_for_label,
    sample_mode_for_label,
)
from macropulse.views.regression import (
    Window,
    compare_windows,
    default_windows,
    regression_export_csv,
    research_export_manifest,
)
from macropulse.views.replay import (
    latest_releases_rows,
    replay_at_cutoff,
    replay_exclusions_rows,
    replay_export_csv,
    replay_history_rows,
)
from macropulse.views.revisions import (
    build_revision_chains,
    no_multivintage_message,
    revision_bar_rows,
    revision_export_csv,
    revision_history_rows,
    vintage_coverage,
)
from macropulse.views.sparkline import sparkline
from macropulse.views.summary import (
    SUMMARY_PREAMBLE,
    bar_text_summary,
    briefing_text_summary,
    comparison_text_summary,
    country_text_summary,
    empty_comparison_message,
    failure_recovery_message,
    heatmap_text_summary,
    indexed_text_summary,
    latest_releases_text_summary,
    no_common_period_message,
    pair_text_summary,
    provenance_text_summary,
    regression_text_summary,
    replay_text_summary,
    revision_text_summary,
    window_comparison_summary,
)
from macropulse.views.vintage_archive import (
    archive_at_cutoff,
    archive_history_rows,
    release_evidence_rows,
    three_timepoints,
    vintage_marks,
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


def _clear_read_cache() -> None:
    """R04: SCOPED read-cache invalidation (never a global clear).

    Each cached fetch function owns its ``.clear()`` seam; the retry paths
    clear ONLY the three read caches, leaving any unrelated cached
    computation untouched. The "Retry once" labels/keys are unchanged.
    """
    fetch_countries.clear()
    fetch_indicators.clear()
    fetch_observations.clear()


def _note_export_revision(export_key: str) -> None:
    """R04: stamp the dataset revision behind an export (filenames UNCHANGED).

    Records the revision in ``st.session_state["export-revisions"]`` keyed by
    the export widget key, and renders a caption so a downloaded CSV is
    traceable to the exact snapshot it was built from. An unpinned legacy run
    (a service without /dataset-revision) records None and says so.
    """
    revisions = st.session_state.setdefault("export-revisions", {})
    revisions[export_key] = DATASET_REVISION
    label = (
        DATASET_REVISION
        if DATASET_REVISION is not None
        else "unpinned (legacy service)"
    )
    st.caption(f"Dataset revision: {label}")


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


def _render_revision_conflict(exc: DatasetRevisionConflict, retry_key: str) -> None:
    """R04 (A4/E4): a mid-run publication invalidated the pinned revision.

    The ENTIRE batch is discarded - nothing partial is rendered or cached.
    Names the conflict and offers ONE explicit fresh run that re-acquires
    the revision (module-level, per run) and reruns. Never an automatic
    retry loop, never a stale render. ``st.stop`` keeps the rest of the page
    from rendering against an inconsistent snapshot.
    """
    st.error(
        "Dataset updated mid-run — the pinned snapshot no longer matches the "
        "service. No partial data is shown rather than inferred."
    )
    st.markdown(str(exc))
    if st.button("Start fresh run", key=retry_key):
        _clear_read_cache()
        st.rerun()
    st.stop()


def _render_query_failure(exc: Exception, retry_key: str) -> None:
    """Readable context + a BOUNDED recovery path, then stop (U02).

    Names what failed and gives a single recovery instruction (reload, or
    press Retry once). The Retry button clears the read cache and reruns
    ONCE - user-initiated, never an automatic loop. Failures are never
    cached, so a retry always re-fetches. ``st.stop`` keeps the rest of the
    page from rendering against absent data (nothing is inferred).

    R04: a pinned-revision conflict (``DatasetRevisionConflict``, a
    ``QueryServiceError`` subclass) is routed to the distinct fresh-run
    recovery instead of the bounded retry - the snapshot changed, so a
    plain retry of the same pinned read would conflict again.
    """
    if isinstance(exc, DatasetRevisionConflict):
        _render_revision_conflict(exc, f"{retry_key}-fresh")
    st.error("Query service problem — no data is shown rather than inferred.")
    st.markdown(failure_recovery_message(API_URL, exc))
    if st.button("Retry once", key=retry_key):
        _clear_read_cache()
        st.rerun()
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

# R04 (A4/E4): acquire the service's current dataset revision ONCE per run,
# AFTER the health gate and BEFORE the first fetch, then pin it on every list
# read so a mid-run publication can never mix old/new rows. A service that
# does not expose /dataset-revision (older deployments, or the protected
# AppTest mocks that 404 unknown paths) degrades to an UNPINNED legacy run
# (revision=None) - the R02 response-header verification still applies. A
# revision-supporting service whose revision changes mid-run answers 409 ->
# the whole batch is discarded with an explicit fresh-run recovery.
try:
    DATASET_REVISION = client.dataset_revision().get("revision")
except QueryServiceError:
    DATASET_REVISION = None

try:
    with st.spinner("Loading panel data…"):
        countries = fetch_countries(API_URL, revision=DATASET_REVISION)
        indicators = fetch_indicators(API_URL, revision=DATASET_REVISION)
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


def with_badges(rows: list[dict]) -> list[dict]:
    """Decorate the quality_grade column with its badge symbol."""
    return [{**r, "quality_grade": quality_badge(r["quality_grade"])} for r in rows]


# --- table display config (second-round refinement, 2026-11-01) --------------
#
# Display-only: readable header labels and stable column widths for the
# served tables. Underlying field names, values, precision, row order and
# the CSV/JSON downloads are untouched - a column_config label never
# renames the exported field, and NO format strings are used anywhere, so
# no raw observation can be rounded by presentation. Dates stay exactly
# as served (ISO strings); the missing/source distinction stays in the
# value and missing_reason columns, which keep their full content.
_CC = st.column_config

_COUNTRY_TABLE_COLUMNS = {
    "indicator_id": _CC.TextColumn("Indicator code", width="medium"),
    "period": _CC.TextColumn("Period", width="small"),
    "value": _CC.TextColumn("Value", width="medium"),
    "unit": _CC.TextColumn("Unit", width="small"),
    "frequency": _CC.TextColumn("Frequency", width="small"),
    "vintage": _CC.TextColumn("Vintage", width="small"),
    "evidence_label": _CC.TextColumn("Evidence", width="small"),
    "quality_grade": _CC.TextColumn("Quality", width="small"),
    "source": _CC.TextColumn("Source", width="large"),
    "source_role": _CC.TextColumn("Role", width="small"),
    "release_time": _CC.TextColumn("Released", width="medium"),
    "retrieval_time": _CC.TextColumn("Retrieved", width="medium"),
    "missing_reason": _CC.TextColumn("Missing reason", width="medium"),
}

_FRESHNESS_COLUMNS = {
    "country_iso3": _CC.TextColumn("Country", width="small"),
    "indicator_id": _CC.TextColumn("Indicator code", width="medium"),
    "last_observed": _CC.TextColumn("Last observed", width="small"),
    "age_months": _CC.NumberColumn("Age (months)", width="small"),
    "age_steps": _CC.NumberColumn("Age (freq. steps)", width="small"),
    "days_since_retrieval": _CC.NumberColumn("Days since retrieval", width="small"),
    "state": _CC.TextColumn("Freshness", width="small"),
}

_COMPARISON_FRESHNESS_COLUMNS = {
    "country": _CC.TextColumn("Country", width="small"),
    "observed": _CC.NumberColumn("Observed", width="small"),
    "missing": _CC.NumberColumn("Missing", width="small"),
    "source_no_data": _CC.NumberColumn("Source: no value", width="small"),
    "no_record": _CC.NumberColumn("No record", width="small"),
    "total_periods": _CC.NumberColumn("Grid periods", width="small"),
    "last_observed": _CC.TextColumn("Last observed", width="small"),
    "age_steps": _CC.NumberColumn("Age (freq. steps)", width="small"),
    "state": _CC.TextColumn("Freshness", width="small"),
}

_PROVENANCE_COLUMNS = {
    "period": _CC.TextColumn("Period", width="small"),
    "vintage": _CC.TextColumn("Vintage", width="small"),
    "value": _CC.TextColumn("Value", width="medium"),
    "is_latest_vintage": _CC.CheckboxColumn("Latest vintage", width="medium"),
    "quality_grade": _CC.TextColumn("Quality", width="small"),
    "evidence_label": _CC.TextColumn("Evidence", width="small"),
    "source": _CC.TextColumn("Source", width="large"),
    "release_time": _CC.TextColumn("Released", width="medium"),
    "retrieval_time": _CC.TextColumn("Retrieved", width="medium"),
    "missing_reason": _CC.TextColumn("Missing reason", width="medium"),
}

# U09: the revision history table is the text equivalent of the revision bars
# (one row per observation period); the coverage table is the verified
# alternative for disjoint vintages. Display-only headers - the exported CSV
# keeps the pinned field names and full precision; source links are retained.
_REVISION_HISTORY_COLUMNS = {
    "period": _CC.TextColumn("Period", width="small"),
    "unit": _CC.TextColumn("Unit", width="small"),
    "n_vintages": _CC.NumberColumn("Vintages", width="small"),
    "first_stored_vintage": _CC.TextColumn("First stored vintage", width="small"),
    "first_stored_value": _CC.TextColumn("First stored value", width="medium"),
    "latest_stored_vintage": _CC.TextColumn("Latest stored vintage", width="small"),
    "latest_stored_value": _CC.TextColumn("Latest stored value", width="medium"),
    "revision": _CC.TextColumn("Revision", width="medium"),
    "status": _CC.TextColumn("Status", width="small"),
    "source": _CC.TextColumn("Source", width="large"),
    "source_url": _CC.LinkColumn("Source link", width="medium"),
}

_VINTAGE_COVERAGE_COLUMNS = {
    "indicator_id": _CC.TextColumn("Indicator code", width="medium"),
    "vintage": _CC.TextColumn("Vintage", width="small"),
    "n_periods": _CC.NumberColumn("Periods", width="small"),
    "first_period": _CC.TextColumn("First period", width="small"),
    "last_period": _CC.TextColumn("Last period", width="small"),
}

# U10: the historical-replay history table (one row per observation period: the
# selected vintage/value, its CONFIRMED public release date and the replay
# status), the exclusions report (every unverifiable / after-cutoff period named)
# and the Overview latest-releases panel (latest STORED snapshot kept distinct
# from confirmed PUBLIC availability). Display-only headers - the exported CSV
# keeps the pinned field names, full precision and the replay_cutoff/replay_mode
# context; source links are retained.
_REPLAY_HISTORY_COLUMNS = {
    "period": _CC.TextColumn("Period", width="small"),
    "unit": _CC.TextColumn("Unit", width="small"),
    "selected_vintage": _CC.TextColumn("Selected vintage", width="small"),
    "selected_value": _CC.TextColumn("Selected value", width="medium"),
    "confirmed_release": _CC.TextColumn("Confirmed release", width="small"),
    "status": _CC.TextColumn("Status", width="small"),
    "n_confirmed": _CC.NumberColumn("Confirmed releases", width="small"),
    "n_available_at_cutoff": _CC.NumberColumn("Available at cutoff", width="small"),
    "source": _CC.TextColumn("Source", width="large"),
    "source_url": _CC.LinkColumn("Source link", width="medium"),
}

_REPLAY_EXCLUSIONS_COLUMNS = {
    "period": _CC.TextColumn("Period", width="small"),
    "reason": _CC.TextColumn("Reason", width="medium"),
    "detail": _CC.TextColumn("Detail", width="large"),
    "n_vintages": _CC.NumberColumn("Stored vintages", width="small"),
}

_LATEST_RELEASES_COLUMNS = {
    "indicator_id": _CC.TextColumn("Indicator code", width="medium"),
    "title": _CC.TextColumn("Indicator", width="medium"),
    "latest_stored_vintage": _CC.TextColumn("Stored vintage", width="small"),
    "latest_stored_period": _CC.TextColumn("Stored period", width="small"),
    "latest_confirmed_release": _CC.TextColumn(
        "Confirmed public release", width="medium"
    ),
    "public_availability": _CC.TextColumn("Public availability", width="small"),
    "source": _CC.TextColumn("Source", width="large"),
    "source_url": _CC.LinkColumn("Source link", width="medium"),
}

# U14: the vintage marks table (first stored / earliest archive-visible /
# confirmed first release marked SEPARATELY, with value-change vs same-value
# transition counts), the three-point before-release / first-release / revision
# comparison, the ARCHIVE VIEW history (latest STORED vintage visible at a cutoff,
# explicitly NOT confirmed public availability) and the release-evidence table
# (confirmed publication DATES, date precision). Display-only headers; an absent
# confirmed_first_release is rendered "unavailable" (never a fabricated date).
# The archive-history status column + caption name every excluded period, so no
# separate exclusions grid is needed (nothing is silently dropped).
_VINTAGE_MARKS_COLUMNS = {
    "country_iso3": _CC.TextColumn("Country", width="small"),
    "indicator_id": _CC.TextColumn("Indicator code", width="medium"),
    "unit": _CC.TextColumn("Unit", width="small"),
    "period": _CC.TextColumn("Period", width="small"),
    "first_stored": _CC.TextColumn("First stored", width="small"),
    "earliest_archive_visible": _CC.TextColumn(
        "Earliest archive-visible", width="small"
    ),
    "confirmed_first_release": _CC.TextColumn("Confirmed first release", width="small"),
    "n_vintages": _CC.NumberColumn("Vintages", width="small"),
    "n_value_changes": _CC.NumberColumn("Value changes", width="small"),
    "n_same_value_transitions": _CC.NumberColumn(
        "Same-value transitions", width="small"
    ),
}

_THREE_POINT_COLUMNS = {
    "timepoint": _CC.TextColumn("Timepoint", width="medium"),
    "cutoff": _CC.TextColumn("Cutoff (UTC day)", width="small"),
    "status": _CC.TextColumn("Status", width="small"),
    "vintage": _CC.TextColumn("Vintage", width="small"),
    "value": _CC.TextColumn("Value", width="medium"),
    "confirmed_release": _CC.TextColumn("Confirmed release", width="small"),
}

_ARCHIVE_HISTORY_COLUMNS = {
    "period": _CC.TextColumn("Period", width="small"),
    "unit": _CC.TextColumn("Unit", width="small"),
    "selected_vintage": _CC.TextColumn("Selected vintage", width="small"),
    "selected_value": _CC.TextColumn("Selected value", width="medium"),
    "status": _CC.TextColumn("Status", width="small"),
    "n_visible_at_cutoff": _CC.NumberColumn("Visible at cutoff", width="small"),
    "source": _CC.TextColumn("Source", width="large"),
    "source_url": _CC.LinkColumn("Source link", width="medium"),
}

_RELEASE_EVIDENCE_COLUMNS = {
    "period": _CC.TextColumn("Period", width="small"),
    "vintage": _CC.TextColumn("Vintage", width="small"),
    "confirmed_release": _CC.TextColumn("Confirmed release", width="small"),
    "value": _CC.TextColumn("Value", width="medium"),
    "precision": _CC.TextColumn("Precision", width="small"),
}

_BRIEFING_CLAIM_COLUMNS = {
    "claim_text": _CC.TextColumn("Claim", width="large"),
    "validated": _CC.CheckboxColumn("Validated", width="small"),
    "evidence_refs": _CC.NumberColumn("Evidence refs", width="small"),
}

# U11: the thematic evidence table attaches period/source/vintage/calculation to
# each presented (validated-claim) observation; the methodology table audits every
# served claim (validated AND rejected); the conflicting-signals table compares
# directions only across compatible windows. Display-only headers - the view
# helper carries the pinned field names and full precision.
_BRIEFING_THEME_COLUMNS = {
    "theme": _CC.TextColumn("Theme", width="small"),
    "indicator": _CC.TextColumn("Indicator", width="medium"),
    "period": _CC.TextColumn("Period", width="small"),
    "value": _CC.TextColumn("Value", width="small"),
    "unit": _CC.TextColumn("Unit", width="small"),
    "vintage": _CC.TextColumn("Vintage", width="small"),
    "evidence": _CC.TextColumn("Evidence", width="small"),
    "quality": _CC.TextColumn("Quality", width="small"),
    "source": _CC.TextColumn("Source", width="medium"),
    "source_url": _CC.LinkColumn("Source link", width="medium"),
    "change": _CC.TextColumn("Change (reproduced)", width="large"),
}
_BRIEFING_METHOD_COLUMNS = {
    "claim_text": _CC.TextColumn("Claim", width="large"),
    "validated": _CC.CheckboxColumn("Validated", width="small"),
    "indicator_id": _CC.TextColumn("Indicator", width="medium"),
    "country_iso3": _CC.TextColumn("Country", width="small"),
    "period": _CC.TextColumn("Period", width="small"),
    "vintage": _CC.TextColumn("Vintage", width="small"),
    "source_label": _CC.TextColumn("Source", width="medium"),
    "calculation": _CC.TextColumn("Calculation", width="medium"),
    "rejection_reason": _CC.TextColumn("Rejection reason", width="large"),
}
_BRIEFING_CONFLICT_COLUMNS = {
    "indicator_a": _CC.TextColumn("Indicator A", width="medium"),
    "indicator_b": _CC.TextColumn("Indicator B", width="medium"),
    "window": _CC.TextColumn("Window", width="medium"),
    "direction_a": _CC.TextColumn("Direction A", width="small"),
    "direction_b": _CC.TextColumn("Direction B", width="small"),
    "status": _CC.TextColumn("Status", width="small"),
    "note": _CC.TextColumn("Note (descriptive)", width="large"),
}

# U07: the matched-pairs table is the text equivalent of the scatter (one row
# per point); the exclusions table names every dropped candidate. Display-only
# headers - the exported CSV keeps the pinned field names and full precision.
_PAIR_TABLE_COLUMNS = {
    "country_iso3": _CC.TextColumn("Country", width="small"),
    "x_period": _CC.TextColumn("X period", width="small"),
    "y_period": _CC.TextColumn("Y period", width="small"),
    "x_value": _CC.TextColumn("X value", width="medium"),
    "y_value": _CC.TextColumn("Y value", width="medium"),
    "x_unit": _CC.TextColumn("X unit", width="small"),
    "y_unit": _CC.TextColumn("Y unit", width="small"),
    "x_vintage": _CC.TextColumn("X vintage", width="small"),
    "y_vintage": _CC.TextColumn("Y vintage", width="small"),
    "x_evidence_label": _CC.TextColumn("X evidence", width="small"),
    "y_evidence_label": _CC.TextColumn("Y evidence", width="small"),
    "x_quality_grade": _CC.TextColumn("X quality", width="small"),
    "y_quality_grade": _CC.TextColumn("Y quality", width="small"),
}

_EXCLUSION_COLUMNS = {
    "country_iso3": _CC.TextColumn("Country", width="small"),
    "y_period": _CC.TextColumn("Y period", width="small"),
    "x_period": _CC.TextColumn("X period", width="small"),
    "leg": _CC.TextColumn("Leg", width="small"),
    "reason": _CC.TextColumn("Reason", width="medium"),
    "detail": _CC.TextColumn("Detail", width="large"),
}


def _matrix_columns(countries: list[str]) -> dict:
    """Comparison-matrix columns: narrow period column plus one narrow
    value column per selected country (ISO3 headers already identify the
    entity; widths keep a 10-economy matrix from crowding)."""
    cols: dict = {"period": _CC.TextColumn("Period", width="small")}
    for iso3 in countries:
        cols[iso3] = _CC.TextColumn(iso3, width="small")
    return cols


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

# --- U16.5: one-click research cases (inline result through the same engines) ---
# DESIGN.md: native st.tabs cannot safely switch the active tab, so a selected
# case renders INLINE on Overview through the SAME pure engines the Research lab
# / Comparison / Provenance tabs use. Only the ACTIVE case fetches (one deliberate
# action) - the default Overview render adds no query fan-out. Widget keys are
# namespaced per case so switching cases never leaks a stale sample; unrelated
# custom settings (research-lab-*, overview-economy) are untouched. The pure
# builder supplies the finding / metadata / evidence envelope; the chart reuses
# the existing engine + charts.py helpers. No SUMMARY_PREAMBLE here (the Overview
# count-of-4 invariant is preserved); association is never causation.

_RESEARCH_CASES_INTRO = (
    "Four real, reproducible economic questions on the current snapshot. Open one "
    "to see its configured result: sample period, countries, variables, lag, source "
    "and size stay visible. Controls stay editable; Reset restores the case default. "
    "Each result names one descriptive finding, a limitation and its evidence. "
    "Nothing is imputed; association is never causation."
)
_CASE_GDP_COUNTRIES = ["USA", "CHN"]
_GDPC1_INDICATOR = "gdp_real_level_usa"


def _render_research_case(case_id: str) -> None:
    """Render one active research case inline: controls + result + chart.

    The pure descriptor builder shapes the finding / metadata / evidence envelope
    from the fetched rows; the chart reuses the same engine + charts.py helpers the
    existing tabs use (one fetch per active case, pure recomputation, no fan-out).
    """
    desc = CASE_REGISTRY.get(case_id)
    ns = desc.widget_namespace
    st.markdown(f"#### {desc.title}")
    st.caption(desc.question)
    if st.button("Close case", key=f"{ns}-close"):
        st.session_state.pop("research-case-active", None)
        st.rerun()

    # --- fetch the case rows (only the active case fetches) ------------------
    try:
        with st.spinner(f"Loading {desc.title}…"):
            if case_id == "phillips_curve":
                x_obs = fetch_observations(
                    API_URL,
                    "unemployment_rate",
                    None,
                    vintage_mode="latest",
                    revision=DATASET_REVISION,
                )
                y_obs = fetch_observations(
                    API_URL,
                    "cpi_inflation",
                    None,
                    vintage_mode="latest",
                    revision=DATASET_REVISION,
                )
                rows = x_obs + y_obs
            elif case_id == "rates_inflation":
                x_obs = fetch_observations(
                    API_URL,
                    "policy_rate",
                    None,
                    vintage_mode="latest",
                    revision=DATASET_REVISION,
                )
                y_obs = fetch_observations(
                    API_URL,
                    "cpi_inflation",
                    None,
                    vintage_mode="latest",
                    revision=DATASET_REVISION,
                )
                rows = x_obs + y_obs
            elif case_id == "us_china_gdp":
                rows = fetch_observations(
                    API_URL,
                    GDP_INDICATOR_ID,
                    None,
                    vintage_mode="latest",
                    revision=DATASET_REVISION,
                )
            else:  # policymakers_knew — ALL-vintage raw GDPC1 rows
                rows = fetch_observations(
                    API_URL,
                    _GDPC1_INDICATOR,
                    "USA",
                    vintage_mode="all",
                    revision=DATASET_REVISION,
                )
    except QueryServiceError as exc:
        _render_query_failure(exc, f"{ns}-retry")
        return

    # --- editable controls (namespaced, init-once) + Reset -------------------
    params = dict(desc.default_params)
    reset_keys: list[str] = []
    if case_id in ("phillips_curve", "rates_inflation"):
        lag_key = f"{ns}-lag"
        reset_keys.append(lag_key)
        if lag_key not in st.session_state:
            st.session_state[lag_key] = int(desc.default_params.get("lag_steps", 0))
        lag = st.number_input(
            "Lag k (frequency steps)", min_value=0, step=1, key=lag_key, help=LAG_NOTE
        )
        params["lag_steps"] = int(lag)
    elif case_id == "us_china_gdp":
        bases = eligible_common_bases(rows, _CASE_GDP_COUNTRIES)
        base_key = f"{ns}-base"
        reset_keys.append(base_key)
        if bases:
            if st.session_state.get(base_key) not in bases:
                st.session_state[base_key] = bases[0]
            params["base_period"] = st.selectbox(
                "Base period (common, = 100)",
                bases,
                key=base_key,
                help=(
                    "One common base for EVERY selected country: a period where all "
                    "are observed and strictly positive. Default: the earliest "
                    "eligible common base. Proportional change only - never a "
                    "comparison of country sizes."
                ),
            )
    else:  # policymakers_knew
        marks = vintage_marks(rows)
        multi_periods = sorted({m["period"] for m in marks if m["n_vintages"] > 1})
        change_periods = sorted(
            {m["period"] for m in marks if m["n_value_changes"] > 0}
        )
        default_period = (change_periods or multi_periods or [None])[0]
        period_key = f"{ns}-period"
        cutoff_key = f"{ns}-cutoff"
        reset_keys += [period_key, cutoff_key]
        if multi_periods:
            if st.session_state.get(period_key) not in multi_periods:
                st.session_state[period_key] = default_period
            params["period"] = st.selectbox(
                "Revised quarter",
                multi_periods,
                key=period_key,
                help=(
                    "The day before the first confirmed release, the first confirmed "
                    "release, and the first later confirmed release with a different "
                    "value."
                ),
            )
        if cutoff_key not in st.session_state:
            st.session_state[cutoff_key] = date.today()
        cutoff = st.date_input(
            "Knowledge cutoff (UTC day, inclusive)",
            key=cutoff_key,
            help=(
                "What policymakers could have known at or before this UTC day. "
                "Inclusive; a release after the cutoff never appears (no look-ahead). "
                "Unknown release dates stay unknown - never inferred from ingestion."
            ),
        )
        params["cutoff"] = (
            cutoff.isoformat() if hasattr(cutoff, "isoformat") else str(cutoff)
        )

    if st.button("Reset case defaults", key=f"{ns}-reset"):
        for k in reset_keys:
            st.session_state.pop(k, None)
        st.rerun()

    # --- pure builder envelope (finding / metadata / evidence / warnings) ----
    result = desc.builder(rows, indicator_by_id, params=params)
    head = result.values[0] if result.values else {}
    p = result.parameters
    countries = p.get("countries", [])
    st.caption(
        f"Sample: {p.get('sample_period', '—')} · "
        f"{', '.join(countries) if countries else '—'} · "
        f"{p.get('variables', '—')} · lag {p.get('lag', 0)} · "
        f"n={p.get('sample_size', 0)} · source {p.get('source', '—')}"
    )

    # --- chart: consume the builder's ONE computation (R05/A3) ---------------
    # The envelope carries the same sample + fit the finding was computed
    # from - the chart NEVER rebuilds the sample or refits (no duplicate OLS,
    # no divergent projection, no second complete-year filter).
    if case_id in ("phillips_curve", "rates_inflation"):
        comp = result.computation
        if comp is None:
            # The builder's explicit incompatible-frequency rejection state
            # (never silently resampled). Identity-only lookup for the message
            # - no sample/fit recomputation.
            req = request_from_preset(
                "phillips" if case_id == "phillips_curve" else "policy_rate"
            )
            x_freq = indicator_frequency(req.x_indicator)
            y_freq = indicator_frequency(req.y_indicator)
            st.info(
                frequency_incompatibility_message(
                    req.x_indicator, x_freq, req.y_indicator, y_freq
                )
            )
        else:
            sample, fit = comp.sample, comp.fit
            x_ind, y_ind = sample.x_indicator, sample.y_indicator
            x_name = display_name(
                x_ind, indicator_by_id.get(x_ind, {}).get("name", x_ind)
            )
            y_name = display_name(
                y_ind, indicator_by_id.get(y_ind, {}).get("name", y_ind)
            )
            if sample.points:
                fig = scatter_chart(
                    sample.points,
                    wrap_title(f"{x_name} vs {y_name}"),
                    f"{x_name} ({unit_display(sample.x_unit)})",
                    f"{y_name} ({unit_display(sample.y_unit)})",
                )
                fig = add_fit_line(fig, fit, [pt.x_value for pt in sample.points])
                st.plotly_chart(fig, width="stretch", key=f"{ns}-chart")
            else:
                st.info(empty_pair_message(sample))
            st.caption(regression_caption(fit))
            # R05 (E3): the shared sample identity ties this chart, the finding
            # and the Research-lab exports to ONE reproducible sample.
            st.caption(f"Sample ID {sample_identity(sample)[:12]}…")
            if fit.status != "ok":
                st.info(fit_unavailable_message(fit))
            if sample.aggregation is not None:
                st.caption(aggregation_note(sample.aggregation))
            st.caption(REGRESSION_NOTE)
            st.caption(COVARIANCE_NOTE)
            st.caption(ASSUMPTIONS_NOTE)
            st.caption(SAMPLE_POLICY_NOTE)
            st.caption(NO_CAUSAL_NOTE)
    elif case_id == "us_china_gdp":
        bases = eligible_common_bases(rows, _CASE_GDP_COUNTRIES)
        # R05/A3: the builder-resolved base is the SINGLE parameter source
        # (requested base or the earliest eligible common base); the chart
        # mirrors the builder's eligibility guard instead of re-deciding.
        base = head.get("base_period")
        if not bases or base is None or base not in bases:
            st.info(no_eligible_base_message(_CASE_GDP_COUNTRIES))
        else:
            traces = indexed_chart_traces(rows, _CASE_GDP_COUNTRIES, base)
            st.plotly_chart(
                line_chart(
                    traces,
                    wrap_title("US–China real GDP (constant local currency)"),
                    f"Index ({base} = 100)",
                    display_mode=display_mode,
                    indexed_base=base,
                ),
                width="stretch",
                key=f"{ns}-chart",
            )
            st.caption(
                indexed_base_caption(base, base_values(rows, _CASE_GDP_COUNTRIES, base))
            )
            st.caption(GDP_RELATIVE_GROWTH_NOTE)
            st.caption(INDEX_FORMULA_NOTE)
    else:  # policymakers_knew
        marks = vintage_marks(rows)
        # R05/A3: consume the builder-resolved period + cutoff (the builder
        # resolves a default period and parses/validates the cutoff once);
        # the chart never re-decides either parameter.
        period = head.get("period")
        tp_unit = next(
            (m["unit"] for m in marks if m["period"] == period),
            rows[0]["unit"] if rows else "",
        )
        cutoff_raw = head.get("cutoff")
        cutoff_date = date.fromisoformat(cutoff_raw) if cutoff_raw else None
        if period and rows:
            comparison = three_timepoints(
                rows, "USA", _GDPC1_INDICATOR, tp_unit, period
            )
            first_public = comparison.first_release is not None and (
                cutoff_date is None or cutoff_date >= comparison.first_release
            )
            st.caption(THREE_POINT_NOTE)
            # The builder headline is cutoff-gated (never look ahead): the table
            # and the verified-revision metric appear only when BOTH confirmed
            # releases are public at the selected inclusive UTC cutoff.
            if head.get("verified"):
                # st.dataframe(key=...) does not emit a `.st-key-` CSS class in
                # Streamlit 1.68 (unlike st.plotly_chart / st.button), so the
                # verified three-point result region is wrapped in a keyed
                # container to give it a stable, namespaced, locatable identity.
                with st.container(key=f"{ns}-three-point"):
                    st.dataframe(
                        list(comparison.rows),
                        width="stretch",
                        hide_index=True,
                        column_config=_THREE_POINT_COLUMNS,
                    )
                    st.caption(three_point_caption(list(comparison.rows)))
                    st.metric(
                        "Verified revision (first release → revision)",
                        f"{head['delta']:+.3f}",
                        help=(
                            f"{period}: {comparison.first_value} at "
                            f"{comparison.first_release} → {comparison.revision_value} "
                            f"at {comparison.revision_cutoff} (exact delta, both public "
                            f"at cutoff {cutoff_raw})"
                        ),
                    )
            elif first_public:
                st.info(
                    f"At cutoff {cutoff_raw}, only the first confirmed release "
                    f"({comparison.first_release}, value {comparison.first_value}) "
                    f"was public for {period}; the later revision is not yet "
                    f"evidenced, so no revision delta is shown (never look-ahead)."
                )
            else:
                st.info(
                    f"At cutoff {cutoff_raw}, nothing was demonstrably public yet "
                    f"for {period}; no value or delta is reported (never look-ahead)."
                )
        st.caption(f"Knowledge cutoff: {cutoff_raw or '—'} (inclusive, no look-ahead).")
        st.caption(CONFIRMED_RELEASE_NOTE)
        st.caption(REPLAY_NOTE)

    # --- finding + limitation + warnings + evidence (component-free) ---------
    st.markdown(result.text_summary)
    for w in result.warnings:
        st.warning(w)
    ev = head.get("evidence_ref")
    if ev:
        if isinstance(ev, str) and ev.startswith("http"):
            st.markdown(f"[Evidence]({ev})")
        else:
            st.caption(f"Evidence: {ev}")


(
    tab_overview,
    tab_country,
    tab_comparison,
    tab_research,
    tab_provenance,
    tab_briefing,
) = st.tabs(
    [
        "Overview",
        "Country view",
        "Comparison view",
        "Research lab",
        "Provenance view",
        "AI briefing",
    ]
)

# --- Overview (U04): the entry point - headline cards + ten-year trends ------

with tab_overview:
    # U16.3: compact header - the economy picker beside a concise freshness /
    # source status line (rendered after the fetch below). The verbose lead
    # paragraph moved into the "Methodology & reading guide" disclosure so the
    # four headline values + dates sit above the desktop fold.
    overview_countries = list(country_labels)
    pick_col, status_col = st.columns([1, 2])
    with pick_col:
        overview_iso3 = st.selectbox(
            "Economy",
            overview_countries,
            # USA is the only economy covered by all four headline series
            # (policy_rate is USA-only in the catalog); default to it when
            # registered, else the first registered economy.
            index=(
                overview_countries.index("USA") if "USA" in overview_countries else 0
            ),
            format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
            key="overview-economy",
        )
    try:
        with st.spinner(f"Loading {overview_iso3}…"):
            overview_obs = fetch_observations(
                API_URL,
                None,
                overview_iso3,
                vintage_mode="latest",
                revision=DATASET_REVISION,
            )
    except DatasetRevisionConflict as exc:
        # R04: a mid-run publication invalidated the pinned revision. Discard
        # THIS tab's batch (no partial overview); scoped like the U02 recovery
        # below (no st.stop), so the other tabs still render their own fetches.
        st.error(
            "Dataset updated mid-run — the pinned snapshot no longer matches "
            "the service. No partial overview is shown rather than inferred."
        )
        st.markdown(str(exc))
        if st.button("Start fresh run", key="revision-conflict-overview"):
            _clear_read_cache()
            st.rerun()
        overview_obs = None
    except QueryServiceError as exc:
        # U02 recovery pattern scoped to this tab: no st.stop, so the other
        # tabs still render against their own fetches.
        st.error("Query service problem — no overview is shown rather than inferred.")
        st.markdown(failure_recovery_message(API_URL, exc))
        if st.button("Retry once", key="retry-overview"):
            _clear_read_cache()
            st.rerun()
        overview_obs = None
    if overview_obs is not None:
        # U16.3: the Overview is driven by real served data through the shared
        # feature-registration boundary (the existing real adapter fetched the
        # rows above). The loader shapes them via the pinned pure assembler;
        # the envelope adds no new data logic.
        overview_result = FEATURE_REGISTRY.get("overview").loader(
            overview_obs,
            indicator_by_id,
            catalog_by_id,
            economy=overview_iso3,
            vintage_mode="latest",
            data_version=DATA_VERSION,
        )
        cards = overview_result.values
        # U16.3 compact header status: served count, providers and freshness
        # cue (no raw field codes; reuses the pinned freshness convention).
        # Beside the picker on desktop; stacks below it on narrow phones.
        with status_col:
            st.caption(overview_status_line(cards, overview_obs, as_of))
        # U02 component-free fallback FIRST: the headline numbers survive a
        # plotly.js / glide-data-grid static-bundle failure.
        st.caption(SUMMARY_PREAMBLE)
        st.markdown(overview_result.text_summary)
        # 2x2 card grid (two horizontal blocks): four-across ellipsized the
        # longest value+unit ("3.63 % per annum") at desktop width; two-across
        # fits every card, and narrow screens stack the columns (verified by
        # the u04-overview browser session at 390x844). The keyed container
        # scopes the fold-fix rhythm CSS to this stack only.
        with st.container(key="overview-cards"):
            cols = st.columns(2) + st.columns(2)
            # U16: the headline value, period, change and source stay above
            # the fold; the per-card frequency/vintage/evidence/quality detail
            # and the reading guide move into collapsed expanders (plan:
            # long/repeated technical text goes into expandable detail).
            # Nothing is removed.
            card_details: list[str] = []
            for col, card in zip(cols, cards):
                with col:
                    if card["state"] == "unavailable":
                        st.metric(card["title"], "Unavailable")
                        st.caption(card["unavailable_reason"])
                        continue
                    latest = card["latest"]
                    st.metric(
                        card["title"],
                        f"{latest['value_display']} {latest['unit_display']}",
                    )
                    # No st.metric delta (arrow-glyph lesson): direction,
                    # change and prior period live in the caption.
                    if card["change"] is not None:
                        ch = card["change"]
                        st.caption(
                            f"{latest['period']} · {ch['change_display']} vs "
                            f"{ch['prior_period']} ({ch['direction']})"
                        )
                    else:
                        st.caption(f"{latest['period']} · {card['change_reason']}")
                    # U16: a decorative unicode trajectory hint over the
                    # served ten-year window - TEXT, not a fifth Plotly figure
                    # (the four trend charts stay exactly four). The metric
                    # and the native summary remain authoritative; a missing
                    # observation is a gap marker, never interpolated or
                    # zero-filled.
                    spark_rows = [
                        o
                        for o in overview_obs
                        if o["indicator_id"] == card["indicator_id"]
                    ]
                    spark_window = ten_year_range(spark_rows)
                    spark = ""
                    if spark_window is not None:
                        w_start, w_end = spark_window
                        win_values = [
                            o["value"]
                            for o in sorted(spark_rows, key=lambda o: o["period"])
                            if w_start <= o["period"] <= w_end
                        ]
                        # 14 glyphs x 14px = 196px fit the half-width footer
                        # column on one line at both fold targets (measured:
                        # 239px at 1440, 221px at 1366). Annual cards have
                        # <= 11 points; the monthly policy trajectory is
                        # downsampled by the pinned pure sparkline function
                        # (first and last positions always kept).
                        spark = sparkline(win_values, width=14)
                    # U16.3 fold fix: the trajectory hint and the provider
                    # link share ONE row - the sparkline stays a pure-glyph
                    # caption and the link stays visible on the card face
                    # (both pinned by the browser sessions). Equal halves:
                    # the longest source label ("World Bank NY.GDP.MKTP.KD.ZG")
                    # fits one line at the 1440/1366 fold targets, so row 1
                    # stays compact; a wrapped sparkline below the caption
                    # never moves the pinned fold boxes.
                    foot_cols = st.columns(2)
                    with foot_cols[0]:
                        if spark:
                            st.caption(spark)
                    with foot_cols[1]:
                        if latest["source_url"]:
                            st.markdown(
                                f"[{latest['source_label']}]({latest['source_url']})"
                            )
                        else:
                            st.caption(latest["source_label"])
                    card_details.append(
                        f"**{card['title']}** — {latest['frequency']} · vintage "
                        f"{latest['vintage']} · evidence {latest['evidence_label']} · "
                        f"quality {quality_badge(latest['quality_grade'])}"
                    )
        with st.expander("Card details — frequency, vintage, evidence, quality"):
            for detail in card_details:
                st.caption(detail)
        with st.expander("Methodology & reading guide"):
            st.caption(
                "**Values** rounded for display (2 decimals); the observations "
                "behind them are latest-vintage, exactly as served.  \n"
                "**Changes** percentage points (pp), shown only between periods "
                "exactly one frequency step apart - never across a gap.  \n"
                "**Unavailable** cards name the reason; nothing is imputed."
            )
            st.caption(
                "The four verified headline series for one economy: latest "
                "observed value, period, unit, the change from the previous "
                "comparable period (percentage points for rates), and the "
                "provider source. This view needs no key and makes no AI "
                "request."
            )

        st.subheader("Ten-year trends")
        # U04.1: the visual-only-bridge note travels with the charts (the
        # mobile sidebar is collapsed, so the sidebar caption alone would
        # not reach a phone reader).
        if display_mode == "connect_all":
            st.caption(CONNECT_ALL_NOTE)
        trend_cols = st.columns(2)
        plotted = 0
        for card in cards:
            if card["state"] == "unavailable":
                continue
            rows_i = [
                o for o in overview_obs if o["indicator_id"] == card["indicator_id"]
            ]
            traces = chart_traces(rows_i, [overview_iso3])
            if not traces:
                continue
            x_range = ten_year_range(rows_i)
            with trend_cols[plotted % 2]:
                st.plotly_chart(
                    line_chart(
                        traces,
                        wrap_title(card["title"]),
                        unit_display(traces[0]["unit"]),
                        focus=overview_iso3,
                        x_range=x_range,
                        display_mode=display_mode,
                    ),
                    width="stretch",
                    # Unique per indicator (U02): a loop of plotly_chart
                    # elements needs explicit keys to avoid duplicate IDs.
                    key=f"overview-trend-{card['indicator_id']}",
                )
                # Episode bands follow the RENDERED range; the citation
                # travels in the caption exactly as in the Country view.
                if x_range is not None:
                    band_caption = episode_captions(
                        episodes_in_range(
                            MACRO_EPISODES,
                            date.fromisoformat(x_range[0]),
                            date.fromisoformat(x_range[1]),
                        )
                    )
                    if band_caption:
                        st.caption(band_caption)
                state_note = coverage_state_note(rows_i)
                if state_note:
                    st.caption(state_note)
            plotted += 1
        if plotted == 0:
            st.info(
                "No headline series observed for this economy - no trend is "
                "drawn rather than inferred."
            )
        st.caption(
            "Each chart opens on a ten-year window ending at the series' "
            "latest observed period (clamped to the observed span when "
            "shorter). The window is a view default: the trace keeps every "
            "served period, gaps stay gaps, and the Country view carries the "
            "full history and tables."
        )

        # U05: reuse the country-by-time heatmap on Overview. One heatmap per
        # AVAILABLE headline card for the selected economy, built from the
        # ALREADY fetched overview_obs - zero extra API requests (the matrix
        # and figure are pure shaping of rows in hand). Unavailable series get
        # no heatmap; the Unavailable card above names them. The shared
        # encoding note + each heatmap's coverage caption are the accessible
        # text equivalent here (the cards above carry the headline values).
        # NO SUMMARY_PREAMBLE inside: the count-of-4 invariant is preserved.
        with st.expander("Country-by-time heatmaps"):
            st.caption(HEATMAP_ENCODING_NOTE)
            available_cards = [c for c in cards if c["state"] != "unavailable"]
            if not available_cards:
                st.info(
                    "No headline series observed for this economy - no heatmap "
                    "is drawn rather than inferred."
                )
            else:
                # 2x2 grid (two horizontal blocks), matching the card layout;
                # narrow screens stack the columns. Fewer than four available
                # cards fill the first slots (strict=False: the grid is fixed
                # at four, the available set is a subset).
                heat_cols = st.columns(2) + st.columns(2)
                for col, card in zip(heat_cols, available_cards, strict=False):
                    rows_i = [
                        o
                        for o in overview_obs
                        if o["indicator_id"] == card["indicator_id"]
                    ]
                    matrix_i = heatmap_matrix(rows_i, [overview_iso3])
                    with col:
                        st.plotly_chart(
                            heatmap_chart(
                                matrix_i,
                                wrap_title(card["title"]),
                                unit_display(matrix_i["unit"]),
                            ),
                            width="stretch",
                            # Unique per indicator (U02): a loop of
                            # plotly_chart elements needs explicit keys.
                            key=f"overview-heatmap-{card['indicator_id']}",
                        )
                        st.caption(coverage_caption(rows_i))

        # U10: Latest releases panel — ACTUAL confirmed public release dates
        # only, distinguishing the latest STORED snapshot (vintage) from PUBLIC
        # availability. Built from the already-fetched overview_obs (latest
        # vintage) — zero extra API requests. Real data carries no confirmed
        # release dates (release_time is an ingestion proxy; release_calendar
        # unpopulated), so every series honestly reports unavailable public
        # availability. The text summary is a markdown body that STARTS with
        # SUMMARY_PREAMBLE; NO standalone st.caption(SUMMARY_PREAMBLE) — the
        # count-of-4 invariant is preserved.
        st.subheader("Latest releases")
        release_rows = latest_releases_rows(overview_obs, indicator_by_id)
        st.markdown(latest_releases_text_summary(release_rows))
        st.dataframe(
            release_rows,
            width="stretch",
            hide_index=True,
            column_config=_LATEST_RELEASES_COLUMNS,
            key="overview-latest-releases",
        )
        st.caption(latest_releases_caption(release_rows))
        st.caption(
            "**Stored snapshot** (vintage) is when this dashboard last captured "
            "the series; **public availability** is the latest CONFIRMED public "
            "release date. They are distinct: a stored snapshot alone never "
            "establishes a historical release. Without confirmed release "
            "metadata, public availability is reported unavailable - never "
            "inferred from ingestion."
        )

        # U16.7: compact latest-updates feed — "what changed" over the SAME
        # already-fetched overview_obs (ZERO extra requests). Distinct from the
        # "Latest releases" panel above (confirmed PUBLIC availability): this feed
        # projects each group's latest update through the shared pure boundary,
        # labeling a stored update (ingestion) vs a confirmed publication, never
        # ingestion-as-publication. The component-free text summary renders first
        # (survives a rich-component failure); NO standalone SUMMARY_PREAMBLE
        # caption is added — the count-of-4 invariant is preserved.
        st.subheader("Latest updates")
        updates = build_latest_updates(
            overview_obs, indicator_by_id, catalog_by_id, limit=8
        )
        st.markdown(updates.text_summary)
        update_rows = [
            {
                "Indicator": u["title"],
                "Period": u["period"],
                "Update type": (
                    "confirmed release"
                    if u["update_type"] == "confirmed_release"
                    else "stored update"
                ),
                "Latest value": "missing" if u["value"] is None else u["value"],
                "Revision": u["revision_display"] or "—",
                "Stored vintage": u["stored_vintage"],
                "Confirmed publication": (
                    u["confirmed_publication"]
                    or "unavailable (no confirmed release date)"
                ),
                "Public availability": u["public_availability"],
                "Source": u["source"],
                "Evidence path": u["evidence_path"],
            }
            for u in updates.values
        ]
        with st.container(key="overview-latest-updates"):
            st.dataframe(update_rows, width="stretch", hide_index=True)
        st.caption(
            "**Latest updates** shows each series' most recent change over the "
            "already-loaded Overview data (no extra request). A **stored update** "
            "is ingestion only, never a confirmed publication; a **confirmed "
            "release** requires a release date distinct from retrieval. Missing "
            "values are named, never zero-filled; each row links to its evidence."
        )

        # U11: a READ-ONLY preview of an EXISTING matching verified briefing for
        # this economy (never a generation request). Hidden when the stored
        # briefing's context (as-of / data version) no longer matches; a different
        # economy simply shows no preview. Each Generate press on the AI briefing
        # tab is the only paid action.
        briefing_result = st.session_state.get("briefing_result")
        if (
            briefing_result is not None
            and briefing_result.get("country_iso3") == overview_iso3
        ):
            overview_fp = briefing_fingerprint(
                overview_iso3, as_of.isoformat() if as_of else None, DATA_VERSION
            )
            if briefing_is_stale(briefing_result, overview_fp):
                st.caption(BRIEFING_STALE_NOTE)
            else:
                preview = briefing_preview(briefing_result, overview_iso3)
                if preview is not None:
                    st.subheader("Briefing preview")
                    st.caption(BRIEFING_PREVIEW_NOTE)
                    st.markdown(preview["summary_line"])
                    st.caption(
                        f"model: {preview['model']} · status: {preview['status']} "
                        f"· run #{preview['run_id']} · {preview['n_validated']} "
                        f"validated / {preview['n_rejected']} rejected"
                    )

        # U16.5: one-click research cases — four real economic questions launched
        # directly from Overview. Each card opens a configured result INLINE (the
        # native st.tabs API cannot safely switch the active tab; DESIGN.md permits
        # inline rendering through the same assembler). Only the ACTIVE case fetches
        # (one deliberate action) — the default Overview render adds no fan-out. The
        # card grid is dynamic: a registered fifth case needs no navigation-core edit.
        st.subheader("Research questions")
        st.caption(_RESEARCH_CASES_INTRO)
        case_descs = CASE_REGISTRY.ordered()
        for row_start in range(0, len(case_descs), 2):
            row_cols = st.columns(2)
            for col, desc in zip(row_cols, case_descs[row_start : row_start + 2]):
                with col:
                    st.markdown(f"**{desc.title}**")
                    st.caption(desc.question)
                    if st.button("Open case", key=f"research-case-open-{desc.id}"):
                        st.session_state["research-case-active"] = desc.id
                        st.rerun()
        active_case = st.session_state.get("research-case-active")
        if active_case and CASE_REGISTRY.has(active_case):
            _render_research_case(active_case)

        st.markdown(
            "**Where to go next**  \n"
            "- **Explore** — *Country view*: the full table, freshness and "
            "methodology for this economy; *Comparison view*: one indicator "
            "across economies.  \n"
            "- **Research** — *Provenance view*: the vintage chain behind any "
            "series.  \n"
            "- **Briefing** — *AI briefing* tab: choose this economy and press "
            "**Generate briefing** (on demand; each press is one paid LLM "
            "generation - this view never requests one).  \n"
            "- **Methodology** — the *Labels legend* above the tabs and each "
            "view's *Indicator methodology and limitations* expander."
        )
        # U16.3: the duplicate "use the tab bar" navigation sentence was removed;
        # the "Where to go next" path above is the one clear route into
        # Comparison / Research (the pinned group map above the tabs is the
        # compact index). No fake buttons - Streamlit tabs are clicked.

# --- U16.6 Country Profile: one economy's dated snapshot + same-basis peer -----


def _render_profile_card(row: dict) -> None:
    """One snapshot indicator card: raw latest value + unit, comparable change,
    freshness flag, survey note, a TEXT sparkline (gaps stay gaps) and the source
    link. Missing / unavailable name their reason - never a fabricated figure.
    Display rounding only (display_value); the table below carries full precision.
    """
    name = row["name"]
    if row["status"] in ("missing", "unavailable"):
        st.metric(name, "Missing" if row["status"] == "missing" else "Unavailable")
        st.caption(row["reason"])
        return
    st.metric(name, f"{display_value(row['latest_value'])} {unit_display(row['unit'])}")
    change = row["change"]
    if change is not None:
        basis = "prior wave" if change["basis"] == "wave" else "prior period"
        st.caption(
            f"{row['latest_period']} · {change['display']} vs {change['prior_period']} "
            f"({change['direction']}, {basis})"
        )
    else:
        st.caption(f"{row['latest_period']} · {row['change_reason']}")
    if row["status"] == "stale":
        st.caption(f"Stale — {row['reason']}")
    if row["survey_note"]:
        st.caption(row["survey_note"])
    # Decorative TEXT trajectory over the last served periods (no extra Plotly
    # figure); a NULL gap renders a middle-dot marker, never interpolated.
    spark = sparkline([v["value"] for v in row["recent_values"]], width=14)
    foot = st.columns(2)
    with foot[0]:
        if spark:
            st.caption(spark)
    with foot[1]:
        if row["source_url"]:
            st.markdown(f"[{row['source']}]({row['source_url']})")
        else:
            st.caption(row["source"])


def _render_profile_comparison(economy: str, peer: str, indicator_id: str) -> None:
    """Render ONE same-basis peer comparison inline (the pure builder's envelope).

    Drawn at ONE common date only (never a ranking on different dates); a
    cross-currency level / mixed units / no common period / self-peer is refused
    with a named reason + a supported alternative (empty values, never fabricated).
    Stable per-country colors ride bar_chart's entity palette; text labels carry
    ISO3 + name. The "Open comparison" handoff pre-seeds the full Comparison tab
    (incl. the indexed path for constant-LCU GDP) for the interactive view.

    Bounded query: the comparison needs BOTH economies' rows, so it fetches the
    ONE indicator across all countries - the SAME cached call the Comparison tab
    uses (a cache hit when that tab already fetched it), only when active. The
    single-economy profile fetch cannot drive a peer comparison.
    """
    ns = "country-profile"
    try:
        with st.spinner(f"Loading {indicator_id} comparison…"):
            comp_obs = fetch_observations(
                API_URL,
                indicator_id,
                None,
                vintage_mode="latest",
                revision=DATASET_REVISION,
            )
    except QueryServiceError as exc:
        _render_query_failure(exc, f"{ns}-compare-retry")
        return
    result = build_peer_comparison(
        comp_obs,
        indicator_by_id,
        catalog_by_id,
        economy=economy,
        peer=peer,
        indicator_id=indicator_id,
        as_of=as_of,
    )
    with st.container(key=f"{ns}-comparison-result"):
        st.markdown(
            f"**{economy} — {country_labels.get(economy, economy)}** vs "
            f"**{peer} — {country_labels.get(peer, peer)}** · "
            f"{option_labels.get(indicator_id, indicator_id)}"
        )
        # Component-free summary FIRST (survives a plotly.js bundle failure).
        st.caption(result.text_summary)
        if result.values:
            p = result.parameters
            common = p.get("common_period")
            basis = (
                f"common annual mean {common} (12-month mean)"
                if p.get("transform") == "annual_mean"
                else f"common period {common}"
            )
            st.plotly_chart(
                bar_chart(
                    result.values,
                    wrap_title(f"{economy} vs {peer} · {basis}"),
                    unit_display(result.values[0]["unit"]),
                    show_periods=False,
                ),
                width="stretch",
                key=f"{ns}-comparison-chart",
            )
            st.caption(
                f"Same basis for both economies at {common}; descriptive, not a "
                "ranking or score of merit. Missing is named, never zero-filled."
            )
            for warning in result.warnings:
                st.caption(warning)
        else:
            # Refused: no common period / cross-currency / mixed units / identity.
            # The reason + the supported alternative are named, never a figure.
            for warning in result.warnings:
                st.info(warning)


def _render_country_profile(economy: str) -> None:
    """U16.6 structured Country Profile for ONE economy (the shared boundary).

    Reuses the ONE cached country fetch (a cache hit with the detailed view below);
    the pure assembler shapes the dated snapshot / coverage / comparison envelope
    and this renders it thin (mirrors _render_research_case + the Overview cards).
    Changing country recomputes the whole profile atomically - no previous values
    under a new name. Missing / stale / unavailable are named, never imputed; the
    sections share no single reference date (each indicator carries its own latest).
    """
    ns = "country-profile"
    # Atomic country change: drop a stale peer comparison and a colliding peer so
    # no previous economy's comparison leaks under the new name (state isolation).
    last_key = f"{ns}-last-economy"
    if st.session_state.get(last_key) != economy:
        st.session_state[last_key] = economy
        st.session_state.pop(f"{ns}-compare-active", None)
        if st.session_state.get(f"{ns}-peer") == economy:
            st.session_state.pop(f"{ns}-peer", None)

    try:
        with st.spinner(f"Loading {economy} profile…"):
            obs = fetch_observations(
                API_URL, None, economy, vintage_mode="latest", revision=DATASET_REVISION
            )
    except QueryServiceError as exc:
        _render_query_failure(exc, f"{ns}-retry")
        return

    adapter = CountryProfileAdapter()
    peer_options = [c for c in country_labels if c != economy]
    peer_key = f"{ns}-peer"
    if st.session_state.get(peer_key) not in peer_options:
        st.session_state[peer_key] = peer_options[0] if peer_options else None
    # Only REGISTERED comparable indicators are offered: the query service may
    # serve a subset of the catalog, so intersect the adapter's supported pool
    # with the served option_labels (format_func then never yields a None label).
    compare_pool = [
        i for i in adapter.comparable_indicators(economy) if i in option_labels
    ]
    compare_key = f"{ns}-compare-indicator"
    if st.session_state.get(compare_key) not in compare_pool:
        st.session_state[compare_key] = compare_pool[0] if compare_pool else None
    # The profile envelope is the single-economy snapshot + coverage (bounded
    # query). The peer comparison renders separately when active, fetching the
    # one indicator across countries - these single-economy rows cannot drive a
    # two-economy comparison (that would falsely report "no common period").
    result = build_country_profile(
        obs,
        indicator_by_id,
        catalog_by_id,
        economy=economy,
        as_of=as_of,
        data_version=DATA_VERSION,
    )
    p = result.parameters
    st.markdown(f"#### {economy} — {country_labels.get(economy, economy)}")
    st.caption(
        f"Dated snapshot as of {as_of.isoformat()} · data version {DATA_VERSION} · "
        f"{p['n_served']} indicators served, {p['n_unavailable']} missing/unavailable. "
        "Sections share no single reference date — each indicator carries its own "
        "latest observed period."
    )
    # Component-free fallback FIRST (the headline survives a rich-component
    # failure). The Country tab keeps exactly ONE standalone SUMMARY_PREAMBLE
    # caption — rendered by the preserved detailed view below (the app-wide
    # count-of-4 invariant); the profile reuses it rather than adding a second.
    st.markdown(result.text_summary)

    # --- dated snapshot by section (output / prices / labour / monetary / structural)
    snapshot = [r for r in result.values if "status" in r and "latest_value" in r]
    section_labels = {s.id: s.label for s in adapter.sections_for(economy)}
    by_section: dict[str, list] = {}
    for row in snapshot:
        by_section.setdefault(row["section"], []).append(row)
    with st.container(key=f"{ns}-snapshot"):
        for section_id, section_label in section_labels.items():
            rows = by_section.get(section_id, [])
            if not rows:
                continue
            st.markdown(f"##### {section_label}")
            cols = st.columns(2)
            for i, row in enumerate(rows):
                with cols[i % 2]:
                    _render_profile_card(row)

    # --- coverage panel (observed vs the two kinds of missing, per indicator) ---
    coverage = [r for r in result.values if "observed" in r and "status" not in r]
    with st.expander("Coverage — observed vs named gaps"):
        with st.container(key=f"{ns}-coverage"):
            st.dataframe(coverage, width="stretch", hide_index=True)
        st.caption(
            "**Observed** values served; **source_no_data** a confirmed provider "
            "gap (e.g. a non-survey year); **no_record** a retrieval gap. Missing "
            "is named, never imputed or zero-filled."
        )

    # --- definitions (catalog metadata for the supported indicators) -----------
    with st.expander("Definitions — indicator methodology and limitations"):
        for section in adapter.sections_for(economy):
            for indicator_id in section.indicator_ids:
                entry = catalog_by_id.get(indicator_id)
                if entry is None:
                    continue
                st.markdown(f"**{entry.name}** [{entry.indicator_id}]")
                st.markdown(
                    f"- unit: {entry.unit} · frequency: {entry.frequency} · "
                    f"seasonal adjustment: {entry.seasonal_adjustment}"
                )
                st.markdown(
                    f"- primary source: {entry.primary_source.system} "
                    f"`{entry.primary_source.code}` ({entry.primary_source.verified})"
                )
                st.markdown(f"- comparability: {entry.comparability_notes}")
                st.markdown(f"- limitations: {entry.limitations}")

    # --- evidence (provenance: source link, served rows, latest vintage) -------
    with st.expander("Evidence — provenance per indicator"):
        with st.container(key=f"{ns}-evidence"):
            st.dataframe(result.provenance, width="stretch", hide_index=True)
        st.caption(
            "Every figure is latest-vintage, exactly as served, with its provider "
            "source and evidence label. No value is imputed; nothing is forecast."
        )

    # --- peer comparison: same indicator / economies / common period / basis ---
    st.markdown("##### Peer comparison")
    st.caption(
        "Compare this economy to a peer on ONE indicator at a common date (the "
        "same basis for both). Cross-currency GDP levels are never compared as "
        "size; no common period is explained, never fabricated."
    )
    if peer_options and compare_pool:
        peer_sel = st.selectbox(
            "Peer economy",
            peer_options,
            key=peer_key,
            format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
        )
        compare_sel = st.selectbox(
            "Compare indicator",
            compare_pool,
            key=compare_key,
            format_func=option_labels.get,
            help=INDICATOR_HELP,
        )
        if st.button("Open comparison", key=f"{ns}-compare", type="primary"):
            # Handoff to the full Comparison tab (sanctioned pre-seed pattern: the
            # Country tab renders first, so assigning these widget keys before the
            # Comparison widgets instantiate is legal). st.tabs cannot be switched
            # programmatically (DESIGN.md), so the same-basis result ALSO renders
            # inline below; the Comparison tab is consistent when opened manually.
            st.session_state["comparison-countries"] = [economy, peer_sel]
            st.session_state["comparison-indicator"] = compare_sel
            st.session_state[f"{ns}-compare-active"] = True
            st.rerun()
        if st.session_state.get(f"{ns}-compare-active"):
            _render_profile_comparison(economy, peer_sel, compare_sel)


# --- Country view: the current picture of one country ------------------------

with tab_country:
    selected_iso3 = st.selectbox(
        "Country",
        list(country_labels),
        format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
        # U16.6: stable identity for the shared country selector (the label
        # "Country" is unchanged, so existing label-based locators still work).
        # The structured profile below and the preserved detailed view both
        # read this one selection; changing it recomputes the whole profile
        # atomically from the new economy's rows (no stale values under a new name).
        key="country-view-economy",
    )
    # U16.6: the structured Country Profile (dated snapshot by section, coverage,
    # definitions, evidence + a same-basis peer comparison). It reads this ONE
    # selection and the SAME cached fetch the detailed view below uses (one network
    # fetch per country, a cache hit on rerun). The detailed chart / full-history
    # table / freshness table / methodology expander below are preserved unchanged.
    _render_country_profile(selected_iso3)
    selected_indicators = st.multiselect(
        "Indicators (one for the chart; several for the table)",
        list(option_labels),
        default=list(option_labels)[:1],
        format_func=option_labels.get,
        help=INDICATOR_HELP,
    )
    if not selected_indicators:
        st.info("Select at least one indicator.")
    else:
        with st.spinner(f"Loading {selected_iso3}…"):
            obs = [
                o
                for o in fetch_observations(
                    API_URL,
                    None,
                    selected_iso3,
                    vintage_mode="latest",
                    revision=DATASET_REVISION,
                )
                if o["indicator_id"] in selected_indicators
            ]
        if not obs:
            st.info(
                f"No observations for {selected_iso3} under the selected indicators."
            )
        else:
            # U02 component-free fallback: native markdown text rendered
            # FIRST, so the headline values + provenance survive a plotly.js
            # / glide-data-grid static-bundle failure (no exception, no JS).
            st.caption(SUMMARY_PREAMBLE)
            st.markdown(country_text_summary(obs, indicator_by_id))
            units = {o["unit"] for o in obs}
            if len(selected_indicators) == 1 and len(units) == 1:
                meta = indicator_by_id[selected_indicators[0]]
                # U03: the chart opens on the first-to-last VALID observation
                # so a sparse series is legible on first visit; "Show full
                # history" expands the window to the full served grid. The
                # range is a VIEW default only - the table and export below
                # always carry every served period with its named gaps.
                grid = grid_span(obs)
                default_range = default_chart_range(obs)
                full_history = st.checkbox(
                    "Show full history",
                    value=False,
                    # Stable identity keyed to the selection: changing country
                    # or indicator resets the window to the new observed span
                    # (no stale range carried across selections).
                    key=(
                        f"country-full-history-{selected_iso3}-{selected_indicators[0]}"
                    ),
                    help=(
                        "The chart opens on the first-to-last observed period "
                        "so a sparse series is legible; tick to span the full "
                        "served grid. The table and export always carry every "
                        "served period."
                    ),
                )
                x_range = grid if full_history else default_range
                state = coverage_state(obs)
                state_note = coverage_state_note(obs)
                # An all-missing (or empty) selection renders a blank chart by
                # design - say so explicitly BEFORE it, never a silent blank.
                if state_note and state in ("no_data", "empty"):
                    st.info(state_note)
                st.plotly_chart(
                    line_chart(
                        chart_traces(obs, [selected_iso3]),
                        wrap_title(display_name(meta["indicator_id"], meta["name"])),
                        unit_display(next(iter(units))),
                        x_range=x_range,
                        display_mode=display_mode,
                    ),
                    width="stretch",
                    # Stable identity (U02): an explicit key prevents a
                    # StreamlitDuplicateElementId crash when this figure is
                    # identical to the comparison chart (e.g. comparison
                    # narrowed to the same single country + indicator).
                    key="country-view-chart",
                )
                if display_mode == "connect_all":
                    st.caption(CONNECT_ALL_NOTE)
                # Episode bands follow the RENDERED range, so a band never
                # claims an episode outside the window actually shown.
                if x_range is not None:
                    band_caption = episode_captions(
                        episodes_in_range(
                            MACRO_EPISODES,
                            date.fromisoformat(x_range[0]),
                            date.fromisoformat(x_range[1]),
                        )
                    )
                    if band_caption:
                        st.caption(band_caption)
                # U03 coverage headline: observed count/span vs the served
                # grid, source-confirmed gaps kept apart from retrieval gaps.
                st.caption(coverage_caption(obs))
                if state_note and state == "single":
                    st.caption(state_note)
                # Survey label ONLY when the catalog metadata supports it.
                entry = catalog_by_id.get(selected_indicators[0])
                if entry is not None:
                    survey_note = survey_wave_note(
                        {
                            "coverage": entry.primary_source.coverage,
                            "comparability_notes": entry.comparability_notes,
                            "limitations": entry.limitations,
                        }
                    )
                    if survey_note:
                        st.caption(survey_note)
                st.caption(chart_caption(obs))
                note = missingness_note(obs)
                if note:
                    st.caption(note)
            elif len(units) > 1:
                st.warning(
                    "Several indicators selected with different units "
                    f"({', '.join(sorted(unit_display(u) for u in units))}) - a "
                    "shared chart axis would mislead, so only the table is shown."
                )
            st.dataframe(
                with_badges(country_view_rows(obs)),
                width="stretch",
                hide_index=True,
                column_config=_COUNTRY_TABLE_COLUMNS,
            )
            st.dataframe(
                freshness_summary(obs, as_of),
                width="stretch",
                hide_index=True,
                column_config=_FRESHNESS_COLUMNS,
            )
            st.caption(
                "**Tables** latest vintage per period, exactly as served "
                "(no rounding).  \n"
                "**Missing** values are named with their reason - never "
                "imputed.  \n"
                f"**Freshness** computed against {as_of.isoformat()}."
            )
            with st.expander("Indicator methodology and limitations"):
                for indicator_id in selected_indicators:
                    entry = catalog_by_id.get(indicator_id)
                    if entry is None:
                        st.markdown(
                            f"**{indicator_id}** — no catalog entry "
                            "(unknown indicator)."
                        )
                        continue
                    st.markdown(f"**{entry.name}** [{entry.indicator_id}]")
                    st.markdown(f"- unit: {entry.unit}")
                    st.markdown(f"- frequency: {entry.frequency}")
                    st.markdown(f"- seasonal adjustment: {entry.seasonal_adjustment}")
                    st.markdown(f"- fallback status: {entry.fallback_status}")
                    st.markdown(
                        f"- primary source: {entry.primary_source.system} "
                        f"`{entry.primary_source.code}` "
                        f"({entry.primary_source.verified})"
                    )
                    if entry.fallback_source is not None:
                        st.markdown(
                            f"- fallback source: {entry.fallback_source.system} "
                            f"`{entry.fallback_source.code}` "
                            f"({entry.fallback_source.verified})"
                        )
                    st.markdown(f"- comparability: {entry.comparability_notes}")
                    st.markdown(f"- limitations: {entry.limitations}")

# --- Comparison view: one indicator across countries --------------------------

with tab_comparison:
    # U16.6: stable key (init-once, NO default param) so the Country profile's
    # "Open comparison" handoff can pre-seed the SAME indicator before this
    # widget instantiates (the sanctioned comparison-countries pre-seed pattern
    # below). The default stays the first option, so existing behavior is
    # unchanged; the handoff assigns the key in the Country tab (which renders
    # first) then reruns, exactly like the preset row assigns comparison-countries.
    if "comparison-indicator" not in st.session_state:
        st.session_state["comparison-indicator"] = next(iter(option_labels))
    comparison_indicator = st.selectbox(
        "Indicator",
        list(option_labels),
        key="comparison-indicator",
        format_func=option_labels.get,
        help=INDICATOR_HELP,
    )
    # U05 step 2: fetch ALL latest-vintage observations for the indicator
    # BEFORE the country widgets - coverage drives the default selection.
    # This is the existing cached fetch; neither the chart view nor the
    # latest-available flag is a cache-key dimension, so switching views
    # costs ZERO extra API requests. Spinner kept; failure behavior unchanged.
    with st.spinner("Loading comparison…"):
        all_obs = fetch_observations(
            API_URL,
            comparison_indicator,
            None,
            vintage_mode="latest",
            revision=DATASET_REVISION,
        )
    covered = covered_countries(all_obs, list(country_labels))
    presets = comparison_presets(covered, list(country_labels))
    # U05 step 4: documented presets (only the available ones). On press, set
    # the stable selection key and rerun; the multiselect below has NO default
    # param, so the session-state value is authoritative (a widget created
    # with a default AND set via session_state would raise).
    if presets:
        preset_cols = st.columns(len(presets))
        for col, preset in zip(preset_cols, presets, strict=True):
            with col:
                if st.button(
                    preset["label"],
                    key=f"comparison-preset-{preset['key']}",
                    help=preset["help"],
                ):
                    st.session_state["comparison-countries"] = preset["countries"]
                    st.rerun()
    st.caption(
        "**Default selection** the first three covered economies in "
        "registration order (at most three). Presets: "
        + " ".join(f"**{p['label']}** — {p['help']}" for p in presets)
    )
    # U05 step 5: stable key, NO default param; initialize ONCE. The fallback
    # (zero coverage -> first three registered) shows an honest no-data state
    # instead of an empty widget, still at most three. The selection persists
    # across indicator AND view changes (the key never changes).
    if "comparison-countries" not in st.session_state:
        st.session_state["comparison-countries"] = (
            covered[:3] or list(country_labels)[:3]
        )
    comparison_countries = st.multiselect(
        "Countries",
        list(country_labels),
        key="comparison-countries",
        format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
    )
    if not comparison_countries:
        # U05 step 6: empty selection -> explicit recovery, nothing else.
        st.info(empty_selection_message())
    else:
        # U05 step 7: focus applies to the LINE view only, but renders in every
        # view so its identity (exact label + options, no key) stays stable.
        # Entity color per country (S18 palette) distinguishes every selected
        # country; the matrix table below carries the numbers and hover
        # carries per-point provenance on every mark.
        comparison_focus = st.selectbox(
            "Focus country (heavier line + direct label)",
            comparison_countries,
            index=0,
            format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
            help=(
                "Applies to the Line view only: a heavier line and a direct "
                "end label. The bar and heatmap color every country by its "
                "fixed panel color instead."
            ),
        )
        # U05 step 8: filter the already-fetched rows to the selection.
        obs = [o for o in all_obs if o["country_iso3"] in comparison_countries]
        if not obs:
            st.info(
                empty_comparison_message(
                    all_obs, comparison_countries, comparison_indicator
                )
            )
            # U16.4: prominent one-click recovery IN the empty state. Names
            # the count and the covered economies so the action is explicit;
            # the selection changes ONLY on this click (no silent replacement).
            # The preset row above is unchanged; this is the in-message path.
            if covered:
                # on_click runs BEFORE the next rerun instantiates the
                # multiselect, so assigning its widget-keyed session state
                # here is legal (assigning it AFTER instantiation, as the
                # preset row above can because it renders first, would raise
                # StreamlitWidgetAlreadyInstantiatedError). The click itself
                # triggers the rerun; the chart redraws from the new selection.
                def _recover_covered() -> None:
                    st.session_state["comparison-countries"] = list(covered)

                st.button(
                    f"Select {len(covered)} covered: {', '.join(covered)}",
                    key="comparison-recover-covered",
                    type="primary",
                    on_click=_recover_covered,
                )
        else:
            meta = indicator_by_id.get(comparison_indicator, {})
            indicator_name = display_name(
                comparison_indicator, meta.get("name", comparison_indicator)
            )
            units = {o["unit"] for o in obs}
            mixed_units = len(units) > 1
            # U05 step 9: a shared axis/color scale across units would mislead.
            if mixed_units:
                st.warning(mixed_units_message(units))
            # U05 step 10: full-history renders in ALL views so its state
            # survives view switches. It chooses the LINE window only; the
            # heatmap always spans the full served grid, the bar ignores it.
            grid = grid_span(obs)
            default_range = default_chart_range(obs)
            full_history = st.checkbox(
                "Show full history",
                value=False,
                key=f"comparison-full-history-{comparison_indicator}",
                help=(
                    "Chooses the Line view's window: the first-to-last observed "
                    "period across the selected countries, or the full served "
                    "grid when ticked. The heatmap always spans the full grid; "
                    "the bar ignores it. The tables always carry every period."
                ),
            )
            x_range = grid if full_history else default_range
            # U05 step 11: the view radio (Line is the safe default).
            view_label = st.radio(
                "Chart view",
                list(COMPARISON_VIEW_LABELS.values()),
                horizontal=True,
                key="comparison-view",
                index=0,
            )
            view = comparison_view_for_label(view_label)
            # U06: value mode (Raw / Indexed) renders in every non-mixed-unit
            # view so its identity stays stable across view switches; it is
            # effective in the LINE view only (bar/heatmap stay raw). Raw is
            # the safe default. Indexed is a view-only transform computed
            # upstream (views.indexing); neither the value mode nor the base
            # period is a fetch cache-key dimension, so toggling costs ZERO
            # extra API requests.
            value_mode = "raw"
            if not mixed_units:
                value_mode_label = st.radio(
                    "Value mode",
                    list(VALUE_MODE_LABELS.values()),
                    horizontal=True,
                    key="comparison-value-mode",
                    index=0,
                    help=(
                        "Indexed applies to the Line view only; the tables stay "
                        "raw. I(t) = 100 × X(t) / X(base) from one common base "
                        "period shared by every selected country."
                    ),
                )
                value_mode = value_mode_for_label(value_mode_label)
            # Prepare the view's data. The bar-only latest-available control
            # renders with the other controls (before the text summary, which
            # needs the mode/entries it determines); re-entering the bar view
            # starts at the safe common-period default (value=False).
            entries: list[dict] = []
            bar_mode = "common"
            bar_period: str | None = None
            annual_year: int | None = None
            matrix: dict | None = None
            # U06: the indexed state for the LINE view is prepared here too -
            # the base selectbox is a control the text summary depends on, so
            # it renders before the summary (U05 latest-available precedent).
            # indexed_state is None when raw mode or an indexed guard fired;
            # index_info carries the explicit unavailable message in that case.
            indexed_state: dict | None = None
            index_info: str | None = None
            if view == "line" and value_mode == "indexed" and not mixed_units:
                elig = index_eligibility(comparison_indicator)
                if not elig["eligible"]:
                    index_info = index_exclusion_message(
                        comparison_indicator, elig["reason"]
                    )
                else:
                    bases = eligible_common_bases(obs, comparison_countries)
                    if not bases:
                        index_info = no_eligible_base_message(comparison_countries)
                    else:
                        index_base = st.selectbox(
                            "Base period (common, = 100)",
                            bases,
                            index=0,
                            key=f"comparison-index-base-{comparison_indicator}",
                            help=(
                                "One common base for EVERY selected country: a "
                                "period where all are observed and strictly "
                                "positive. Default: the earliest eligible common "
                                "base (the longest growth window). Only eligible "
                                "bases are offered; a zero, negative or missing "
                                "base can never draw a curve."
                            ),
                        )
                        indexed_state = {
                            "base_period": index_base,
                            "base_values": base_values(
                                obs, comparison_countries, index_base
                            ),
                            "series": indexed_series(
                                obs, comparison_countries, index_base
                            ),
                            "traces": indexed_chart_traces(
                                obs, comparison_countries, index_base
                            ),
                        }
            if view == "common_period_bar" and not mixed_units:
                latest_available = st.checkbox(
                    "Latest available per country (shows each bar's own date)",
                    value=False,
                    key=f"comparison-latest-available-{comparison_indicator}",
                    help=(
                        "Off (default): one common period observed for every "
                        "selected country. On: each country's OWN latest "
                        "observed period - the dates differ and every bar "
                        "shows its own. This is not a common-period comparison."
                    ),
                )
                # U16: a SEPARATE, opt-in common-annual basis for MONTHLY rate
                # indicators only. The month-end latest/common behavior above is
                # the default and is never mixed with an annual mean. The control
                # appears only when the indicator is monthly and latest-available
                # is off (latest is a different, per-country basis). Default off
                # preserves every existing month-end comparison.
                annual_basis = False
                if (
                    not latest_available
                    and indicator_frequency(comparison_indicator) == "monthly"
                ):
                    annual_basis = st.checkbox(
                        "Common annual mean (only years with all 12 months observed)",
                        value=False,
                        key=f"comparison-annual-basis-{comparison_indicator}",
                        help=(
                            "Monthly indicators only. Compares economies on the "
                            "latest calendar year with all 12 months observed for "
                            "EVERY selected economy, using the arithmetic mean of "
                            "the 12 month-end values. An incomplete year is "
                            "excluded - never partial-averaged or zero-filled. "
                            "Month-end values are never mixed with annual means."
                        ),
                    )
                if latest_available:
                    bar_mode = "latest"
                    entries = latest_available_bars(obs, comparison_countries)
                elif annual_basis:
                    bar_mode = "annual"
                    annual_year = latest_common_complete_year(obs, comparison_countries)
                    entries = (
                        common_annual_bars(obs, comparison_countries, annual_year)
                        if annual_year is not None
                        else []
                    )
                else:
                    bar_period = latest_common_period(obs, comparison_countries)
                    entries = (
                        common_period_bars(obs, comparison_countries, bar_period)
                        if bar_period
                        else []
                    )
            elif view == "heatmap":
                matrix = heatmap_matrix(obs, comparison_countries)
            # U05 step 12: component-free fallback FIRST (U02 pattern). With
            # mixed units the per-country line summary is the honest fallback
            # (it names each country's own unit); no chart is drawn.
            st.caption(SUMMARY_PREAMBLE)
            if mixed_units or view == "line":
                if indexed_state is not None:
                    st.markdown(
                        indexed_text_summary(
                            indicator_name,
                            comparison_countries,
                            indexed_state["base_period"],
                            indexed_state["base_values"],
                            indexed_state["series"],
                        )
                    )
                else:
                    st.markdown(
                        comparison_text_summary(
                            obs, comparison_countries, indicator_by_id
                        )
                    )
            elif view == "common_period_bar":
                if bar_mode == "annual":
                    st.markdown(
                        annual_bar_text_summary(entries, indicator_name, annual_year)
                    )
                else:
                    st.markdown(
                        bar_text_summary(
                            entries,
                            bar_mode,
                            {"name": indicator_name, "period": bar_period},
                        )
                    )
            else:
                st.markdown(heatmap_text_summary(matrix))
            # U05 step 13: the view branch. Bar/heatmap draw NO episode bands
            # and take NO display mode (excluded chart types, U04.1 policy).
            if mixed_units:
                pass  # no chart in any view; the tables below still render
            elif view == "line":
                # U06: an indexed guard (ineligible indicator / no common base)
                # shows an explicit unavailable state and draws NO curve; the
                # raw tables below still render and Raw mode is one click away.
                if index_info is not None:
                    st.info(index_info)
                else:
                    if indexed_state is not None:
                        base_period = indexed_state["base_period"]
                        traces = indexed_state["traces"]
                        chart_title = (
                            wrap_title(indicator_name)
                            + f" · indexed (base {base_period} = 100)"
                        )
                        yaxis_title = f"Index ({base_period} = 100)"
                        st.caption(
                            indexed_base_caption(
                                base_period, indexed_state["base_values"]
                            )
                        )
                        st.caption(INDEX_FORMULA_NOTE)
                    else:
                        # EXISTING raw chart code unchanged (traces, x_range,
                        # display_mode, key, connect-all note, episode bands,
                        # no-data/single notes). indexed_base=None keeps the
                        # figure byte-identical to the verified U04.1/U05 pin.
                        base_period = None
                        traces = chart_traces(obs, comparison_countries)
                        chart_title = wrap_title(indicator_name)
                        yaxis_title = unit_display(traces[0]["unit"]) if traces else ""
                    if traces:
                        state = coverage_state(obs)
                        state_note = coverage_state_note(obs)
                        if state_note and state in ("no_data", "empty"):
                            st.info(state_note)
                        st.plotly_chart(
                            line_chart(
                                traces,
                                chart_title,
                                yaxis_title,
                                focus=comparison_focus,
                                x_range=x_range,
                                display_mode=display_mode,
                                indexed_base=base_period,
                            ),
                            width="stretch",
                            # Stable identity (U02): distinct from the country
                            # chart even when the two figures are identical
                            # (single-country comparison) - no
                            # StreamlitDuplicateElementId. The same key serves
                            # raw and indexed line (one identity, two modes).
                            key="comparison-view-chart",
                        )
                        if display_mode == "connect_all":
                            st.caption(CONNECT_ALL_NOTE)
                        if x_range is not None:
                            band_caption = episode_captions(
                                episodes_in_range(
                                    MACRO_EPISODES,
                                    date.fromisoformat(x_range[0]),
                                    date.fromisoformat(x_range[1]),
                                )
                            )
                            if band_caption:
                                st.caption(band_caption)
                        if state_note and state == "single":
                            st.caption(state_note)
                    if indexed_state is not None:
                        # U06: the indexed matrix is the text equivalent of the
                        # indexed chart; the labeled CSV export carries raw +
                        # indexed + base disclosure on every row. The RAW
                        # matrix + freshness tables below are unchanged.
                        ib = indexed_state["base_period"]
                        st.caption(
                            f"Indexed values (base {ib} = 100), full precision; "
                            "missing named. Raw observations below are unchanged."
                        )
                        st.dataframe(
                            indexed_matrix_rows(obs, comparison_countries, ib),
                            width="stretch",
                            hide_index=True,
                            column_config=_matrix_columns(comparison_countries),
                            key="comparison-indexed-matrix",
                        )
                        _note_export_revision("comparison-indexed-export")
                        st.download_button(
                            f"Download indexed CSV (base {ib})",
                            data=indexed_export_csv(
                                obs, comparison_countries, ib, comparison_indicator
                            ),
                            file_name=(
                                f"macropulse-indexed-{comparison_indicator}"
                                f"-base-{ib}.csv"
                            ),
                            mime="text/csv",
                            key="comparison-indexed-export",
                        )
            elif view == "common_period_bar":
                if bar_mode == "latest":
                    if not entries:
                        st.info(
                            "No observed value for any selected country - no "
                            "bars are drawn (missing is never zero). Recover: "
                            "select a covered country, press a preset, or "
                            "choose another indicator."
                        )
                    else:
                        st.plotly_chart(
                            bar_chart(
                                entries,
                                wrap_title(indicator_name)
                                + " · latest available per country",
                                unit_display(entries[0]["unit"]),
                                show_periods=True,
                            ),
                            width="stretch",
                            key="comparison-bar-chart",
                        )
                        st.caption(LATEST_AVAILABLE_NOTE)
                        # U16: name the SPECIFIC differing latest dates, so a
                        # latest-available comparison across different dates is
                        # explicitly not a common-period comparison.
                        mixed_dates = mixed_latest_dates_message(entries)
                        if mixed_dates:
                            st.caption(mixed_dates)
                        drawn = {e["country"] for e in entries}
                        no_value = [c for c in comparison_countries if c not in drawn]
                        if no_value:
                            st.caption(
                                "No observed value (no bar drawn - never zero): "
                                + ", ".join(no_value)
                                + "."
                            )
                elif bar_mode == "annual":
                    # U16: the conversion definition is ALWAYS disclosed before
                    # any annual-mean bar; month-end is never mixed with a mean.
                    st.caption(ANNUAL_MEAN_DEFINITION)
                    if annual_year is None or not entries:
                        st.info(no_common_annual_message(obs, comparison_countries))
                    else:
                        st.plotly_chart(
                            bar_chart(
                                entries,
                                wrap_title(indicator_name)
                                + f" · common annual mean {annual_year} (12-month mean)",
                                unit_display(entries[0]["unit"]),
                                show_periods=False,
                            ),
                            width="stretch",
                            key="comparison-bar-chart",
                        )
                        st.caption(
                            f"Common annual mean {annual_year}: the arithmetic "
                            "mean of the 12 observed month-end values, complete "
                            "for every selected economy. A derived value, not a "
                            "single served observation."
                        )
                    # Incompatible coverage is named explicitly (excluded years).
                    coverage_note = annual_coverage_note(
                        annual_incompatible_coverage(obs, comparison_countries)
                    )
                    if coverage_note:
                        st.caption(coverage_note)
                elif bar_period is None:
                    st.info(no_common_period_message(obs, comparison_countries))
                else:
                    st.plotly_chart(
                        bar_chart(
                            entries,
                            wrap_title(indicator_name)
                            + f" · common period {bar_period}",
                            unit_display(entries[0]["unit"]),
                            show_periods=False,
                        ),
                        width="stretch",
                        key="comparison-bar-chart",
                    )
                    st.caption(common_period_caption(bar_period))
            else:  # heatmap
                st.plotly_chart(
                    heatmap_chart(
                        matrix,
                        wrap_title(indicator_name),
                        unit_display(matrix["unit"]),
                    ),
                    width="stretch",
                    key="comparison-heatmap-chart",
                )
                st.caption(HEATMAP_ENCODING_NOTE)
                st.caption(
                    "The matrix table below is the text equivalent of the heatmap."
                )
                if matrix["periods"]:
                    st.caption(
                        f"Grid span: {matrix['periods'][0]} to "
                        f"{matrix['periods'][-1]} ({len(matrix['periods'])} "
                        "served periods, including missing cells)."
                    )
            # U16.4: when SOME selected economies are covered and some are
            # not, name the unsupported ones explicitly (requirement 3: no
            # silent drop). They stay in the selection; nothing is inferred.
            # Renders below every view; the zero-coverage case above already
            # carries its own recovery message + button.
            unsupported = [c for c in comparison_countries if c not in covered]
            if unsupported and len(unsupported) < len(comparison_countries):
                st.caption(
                    "Not covered for this indicator: "
                    + ", ".join(unsupported)
                    + " (kept in selection; no values inferred)."
                )
            # Data-level captions describe the DATA, not the chart, so they
            # render below EVERY view (U05 step 13).
            st.caption(coverage_caption(obs))
            entry = catalog_by_id.get(comparison_indicator)
            if entry is not None:
                survey_note = survey_wave_note(
                    {
                        "coverage": entry.primary_source.coverage,
                        "comparability_notes": entry.comparability_notes,
                        "limitations": entry.limitations,
                    }
                )
                if survey_note:
                    st.caption(survey_note)
            st.caption(chart_caption(obs))
            note = missingness_note(obs)
            if note:
                st.caption(note)
            # U15: indicator-specific governance notes render below EVERY view
            # (data-level, like coverage_caption). GDP levels carry the
            # relative-growth legend VERBATIM - the common-base index measures
            # each economy's OWN growth, never cross-country size in different
            # local currencies. The international rate pilot carries the
            # time-convention distinction (month-end vs monthly-average are
            # never one measure); full definitions + coverage are in the
            # expander below the tables. Gated on the two NEW indicators, so
            # every existing indicator's render stays byte-identical.
            if comparison_indicator == GDP_INDICATOR_ID:
                st.caption(GDP_RELATIVE_GROWTH_NOTE)
            elif comparison_indicator == "policy_rate_international":
                groups = convention_groups(comparison_countries)
                if len(groups) == 1 and next(iter(groups)) not in (
                    "unclassified",
                    "unverified",
                ):
                    st.caption(
                        "Time convention: "
                        + convention_label(next(iter(groups)))
                        + " for every selected economy (BIS WS_CBPOL TITLE)."
                    )
                rate_warn = convention_warning(comparison_countries)
                if rate_warn:
                    st.warning(rate_warn)
            # U05 step 14: matrix + coverage/freshness tables under EVERY view;
            # content is byte-identical across views (it never depends on the
            # view or the latest-available flag).
            st.dataframe(
                comparison_matrix(obs, comparison_countries),
                width="stretch",
                hide_index=True,
                column_config=_matrix_columns(comparison_countries),
            )
            freshness_rows = [
                f
                for f in freshness_summary(obs, as_of)
                if f["indicator_id"] == comparison_indicator
            ]
            st.dataframe(
                merge_freshness(
                    coverage_counts(obs, comparison_countries), freshness_rows
                ),
                width="stretch",
                hide_index=True,
                column_config=_COMPARISON_FRESHNESS_COLUMNS,
            )
            # U15: per-indicator coverage table + definition notes, collapsible
            # so the existing matrix/freshness layout is unchanged. GDP levels:
            # World Bank constant-LCU coverage (observed vs served years, span,
            # source-NULL vs no-record gaps kept distinct - never zero-filled).
            # International rates: the source-verified pilot coverage plus each
            # economy's definition (instrument, target/effective, convention,
            # central bank, breaks, jurisdiction; the DEU euro-area note; BIS US
            # is the target mid-point, not FEDFUNDS). No nested expanders.
            if comparison_indicator == GDP_INDICATOR_ID:
                with st.expander("GDP-level coverage — World Bank constant LCU"):
                    st.caption(
                        "Annual real GDP levels (NY.GDP.MKTP.KN). Observed years "
                        "count non-missing values at the latest vintage; served "
                        "years include source-confirmed NULLs. Missing (source "
                        "NULL) and no-record (grid gap) years stay distinct - "
                        "never zero-filled. Raw LCU is not a cross-country size "
                        "measure; use the common-base index for relative growth."
                    )
                    st.dataframe(
                        [
                            {
                                "Country": r["country"],
                                "Source": r["source_code"],
                                "Unit": r["unit"],
                                "Observed years": r["observed_years"],
                                "First observed": r["first_observed"] or "—",
                                "Last observed": r["last_observed"] or "—",
                                "Served years": r["served_years"],
                                "Missing (source NULL)": len(r["missing_years"]),
                                "No record (grid gap)": len(r["no_record_years"]),
                            }
                            for r in gdp_level_coverage_rows(obs, comparison_countries)
                        ],
                        width="stretch",
                        hide_index=True,
                    )
            elif comparison_indicator == "policy_rate_international":
                with st.expander(
                    "International rate pilot — coverage, conventions and definitions"
                ):
                    for pilot_note in PILOT_NOTES:
                        st.caption(pilot_note)
                    st.dataframe(
                        [
                            {
                                "Country": r["country_iso3"],
                                "Ref area": r["ref_area"],
                                "Instrument": r["instrument"],
                                "Target/effective": r["target_or_effective"],
                                "Convention": r["convention_label"],
                                "Central bank": r["central_bank"],
                                "Jurisdiction": r["jurisdiction"],
                                "Observed months": r["n_observed"],
                                "First": r["first_period"] or "—",
                                "Last": r["last_period"] or "—",
                                "Source-verified": (
                                    "yes" if r["source_verified"] else "no"
                                ),
                                "Gap": r["gap_reason"] or "—",
                            }
                            for r in rate_coverage_rows(obs, comparison_countries)
                        ],
                        width="stretch",
                        hide_index=True,
                    )
                    st.markdown(
                        "**Per-economy definitions** — source-verified from the "
                        "live BIS series attributes; never spliced."
                    )
                    for note in definition_notes(comparison_countries):
                        st.markdown(
                            f"**{note['country_name']} ({note['country_iso3']})** "
                            f"— {note['convention_label']}"
                        )
                        # Hard line breaks keep the verbatim multi-line note
                        # readable AND wrapping on mobile (st.text would not).
                        st.markdown(note["note"].replace("\n", "  \n"))
            st.caption(
                "**Reading the chart** three views share one selection. "
                "**Line** every country wears its fixed panel color and a "
                "legend entry; the focus country adds a heavier line and a "
                "direct end label, and ZAF/MEX also a dash and marker shape "
                "(palette relief); the sidebar Display Mode applies. "
                "**Common-period bar** one bar per country at the latest "
                "period observed for EVERY selected country (no dates mixed); "
                "the latest-available option instead shows each country's own "
                "latest date on every bar. **Country-by-time heatmap** rows "
                "are countries, columns every served period; colored cells "
                "are observed, blank cells missing - never zero. Presets "
                "(Default / US–China / All covered) set the selection. Hover "
                "any mark for per-point provenance; the matrix carries every "
                "value.  \n"
                "**Tables** latest vintage per period. Cells without an "
                "observation are named missing (with reason when recorded) "
                "- never blank, zero, or interpolated; the chart leaves "
                "gaps rather than drawing through missing periods.  \n"
                f"**Freshness** computed against {as_of.isoformat()}."
            )

# --- Research lab (U07): an auditable paired sample + scatter ----------------
#
# X/Y selectors, economy, transforms, calendar lag, sample mode and an optional
# Y window. Transforms run BEFORE pairing on exact calendar keys (views.pairing);
# a positive lag k pairs X at t-k with Y at t. Compatible frequencies pair
# directly; incompatible frequencies need the DOCUMENTED annual-mean aggregation
# (disclosed, never a raw observation). Association is not causation - U07 draws
# NO fit line and makes NO estimate (U08 owns regression). Every control below
# except the X/Y indicator is a pure client-side dimension: it is NOT part of any
# fetch cache key, so changing mode/economy/transform/lag/window/aggregation costs
# ZERO extra API requests (the U05/U06 cache-neutrality precedent).

_RESEARCH_FULL_RANGE = "(full range)"

with tab_research:
    st.subheader("Research lab — paired sample and scatter")
    st.caption(
        "Build an auditable paired sample: each scatter point is one X/Y pair "
        "with matched dates, units, vintages, evidence labels and quality. "
        "Transforms are applied before pairing on exact calendar keys; missing "
        "legs are excluded, never filled. Association is not causation - this "
        "view draws no fit line and makes no estimate (regression is U08). No "
        "key and no AI request."
    )
    # Documented presets (U05 comparison precedent): on press, set the stable
    # control keys and rerun. Every widget below is created with a key and NO
    # default/index/value param, so the session-state value is authoritative
    # (a widget created with a default AND set via session_state would raise).
    preset_cols = st.columns(len(PAIR_PRESETS))
    for col, preset in zip(preset_cols, PAIR_PRESETS, strict=True):
        with col:
            if st.button(
                preset["label"],
                key=f"research-lab-preset-{preset['key']}",
                help=preset["description"],
            ):
                st.session_state["research-lab-mode"] = SAMPLE_MODE_LABELS[
                    preset["mode"]
                ]
                st.session_state["research-lab-x"] = preset["x_indicator"]
                st.session_state["research-lab-y"] = preset["y_indicator"]
                st.session_state["research-lab-x-transform"] = PAIR_TRANSFORM_LABELS[
                    preset["x_transform"]
                ]
                st.session_state["research-lab-y-transform"] = PAIR_TRANSFORM_LABELS[
                    preset["y_transform"]
                ]
                st.session_state["research-lab-lag"] = preset["lag_steps"]
                st.session_state["research-lab-aggregate"] = (
                    preset["aggregation"] == AGGREGATION_ANNUAL_MEAN
                )
                if preset["mode"] == "time_series":
                    st.session_state["research-lab-economy"] = (
                        "USA" if "USA" in country_labels else next(iter(country_labels))
                    )
                else:
                    st.session_state["research-lab-economies"] = list(country_labels)
                st.session_state["research-lab-start"] = _RESEARCH_FULL_RANGE
                st.session_state["research-lab-end"] = _RESEARCH_FULL_RANGE
                st.rerun()
    st.caption(
        "Presets: "
        + " ".join(f"**{p['label']}** — {p['description']}" for p in PAIR_PRESETS)
    )
    # Sample mode (time_series default). Stable key, NO index param; init ONCE.
    if "research-lab-mode" not in st.session_state:
        st.session_state["research-lab-mode"] = SAMPLE_MODE_LABELS["time_series"]
    mode_label = st.radio(
        "Sample mode",
        list(SAMPLE_MODE_LABELS.values()),
        horizontal=True,
        key="research-lab-mode",
        help=(
            "Within-country time series: one economy, X at t-k paired with Y at "
            "t across periods. Cross-sectional: one pair per economy at a single "
            "common observed period (lag forced to 0)."
        ),
    )
    mode = sample_mode_for_label(mode_label)
    # X/Y indicators (the ONLY fetch cache-key dimensions). Default = Phillips.
    if "research-lab-x" not in st.session_state:
        st.session_state["research-lab-x"] = "unemployment_rate"
    if "research-lab-y" not in st.session_state:
        st.session_state["research-lab-y"] = "cpi_inflation"
    x_indicator = st.selectbox(
        "X indicator",
        list(option_labels),
        format_func=option_labels.get,
        key="research-lab-x",
        help=INDICATOR_HELP,
    )
    y_indicator = st.selectbox(
        "Y indicator",
        list(option_labels),
        format_func=option_labels.get,
        key="research-lab-y",
        help=INDICATOR_HELP,
    )
    # Fetch ALL latest-vintage observations for X and Y (every country) so that
    # mode/economy/economies/transform/lag/window/aggregation are all pure
    # client-side filters - switching any of them costs ZERO extra requests.
    try:
        with st.spinner("Loading paired-sample observations…"):
            x_obs_all = fetch_observations(
                API_URL,
                x_indicator,
                None,
                vintage_mode="latest",
                revision=DATASET_REVISION,
            )
            y_obs_all = fetch_observations(
                API_URL,
                y_indicator,
                None,
                vintage_mode="latest",
                revision=DATASET_REVISION,
            )
    except QueryServiceError as exc:
        _render_query_failure(exc, "retry-research")
    x_freq = indicator_frequency(x_indicator)
    y_freq = indicator_frequency(y_indicator)
    compatible = frequencies_compatible(x_freq, y_freq)
    # Economy (time_series) / economies (cross_section). Stable keys, NO default.
    if mode == "time_series":
        if "research-lab-economy" not in st.session_state:
            st.session_state["research-lab-economy"] = (
                "USA" if "USA" in country_labels else next(iter(country_labels))
            )
        economy = st.selectbox(
            "Economy",
            list(country_labels),
            format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
            key="research-lab-economy",
        )
        country_order = [economy]
    else:
        covered_xy = sorted(
            {o["country_iso3"] for o in x_obs_all}
            & {o["country_iso3"] for o in y_obs_all}
        )
        if "research-lab-economies" not in st.session_state:
            st.session_state["research-lab-economies"] = covered_xy or list(
                country_labels
            )
        economies = st.multiselect(
            "Economies",
            list(country_labels),
            key="research-lab-economies",
            format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
        )
        country_order = economies
    # Calendar lag k (frequency steps). Stable key, NO value param; init ONCE.
    if "research-lab-lag" not in st.session_state:
        st.session_state["research-lab-lag"] = 0
    lag = st.number_input(
        "Lag k (frequency steps)",
        min_value=0,
        step=1,
        key="research-lab-lag",
        help=LAG_NOTE,
    )
    # Transforms (applied BEFORE pairing). Stable keys, NO index param; init ONCE.
    if "research-lab-x-transform" not in st.session_state:
        st.session_state["research-lab-x-transform"] = PAIR_TRANSFORM_LABELS["level"]
    if "research-lab-y-transform" not in st.session_state:
        st.session_state["research-lab-y-transform"] = PAIR_TRANSFORM_LABELS["level"]
    x_transform = pair_transform_for_label(
        st.selectbox(
            "X transform",
            list(PAIR_TRANSFORM_LABELS.values()),
            key="research-lab-x-transform",
        )
    )
    y_transform = pair_transform_for_label(
        st.selectbox(
            "Y transform",
            list(PAIR_TRANSFORM_LABELS.values()),
            key="research-lab-y-transform",
        )
    )
    # Optional inclusive Y window from the served Y grid (full range by default).
    # Sanitize the stable keys against the current options so an indicator switch
    # (which changes the grid) resets the window rather than raising.
    y_periods = sorted(
        {o["period"] for o in y_obs_all if o["country_iso3"] in country_order}
    )
    range_options = [_RESEARCH_FULL_RANGE, *y_periods]
    for range_key in ("research-lab-start", "research-lab-end"):
        if st.session_state.get(range_key) not in range_options:
            st.session_state[range_key] = _RESEARCH_FULL_RANGE
    start_sel = st.selectbox(
        "Y window start (inclusive)", range_options, key="research-lab-start"
    )
    end_sel = st.selectbox(
        "Y window end (inclusive)", range_options, key="research-lab-end"
    )
    dr_start = None if start_sel == _RESEARCH_FULL_RANGE else start_sel
    dr_end = None if end_sel == _RESEARCH_FULL_RANGE else end_sel
    if dr_start is None and dr_end is None:
        date_range = None
    elif y_periods:
        date_range = (dr_start or y_periods[0], dr_end or y_periods[-1])
    else:
        date_range = None
    # Incompatible frequencies: ONLY the documented annual-mean bridge (when one
    # side is annual) can pair; otherwise an explicit unavailable state, no chart.
    aggregation = None
    if not compatible and "annual" in (x_freq, y_freq):
        agg_on = st.checkbox(
            "Apply documented annual-mean aggregation",
            key="research-lab-aggregate",
            help=(
                "Mean of the OBSERVED members of each calendar year on the "
                "higher-frequency side; missing months are never counted and "
                "never filled. The aggregate is not a raw observation "
                "(quality ungraded); the contributing member count travels on "
                "every pair and export row."
            ),
        )
        if agg_on:
            aggregation = AGGREGATION_ANNUAL_MEAN
    # Compatible frequencies pair directly; the documented annual-mean bridge
    # pairs incompatible frequencies. Anything else is an explicit unavailable
    # state (no chart, no export) - never an inferred pair.
    can_pair = compatible or aggregation is not None
    if not can_pair:
        st.info(
            frequency_incompatibility_message(x_indicator, x_freq, y_indicator, y_freq)
        )
    if can_pair:
        if date_range is not None and date_range[0] > date_range[1]:
            st.warning(
                "The Y window start is after its end - no pairs are drawn. "
                "Recover: set the start on or before the end, or reset both to "
                f"{_RESEARCH_FULL_RANGE}."
            )
        else:
            # R05/A3: ONE shared computation per render - the same sample and
            # fit feed the summary, scatter, tables, windows and every export.
            # annual_policy=None: the lab keeps the documented partial-observed
            # annual-mean bridge (the rates CASE explicitly uses complete_12).
            request = ResearchRequest(
                x_indicator=x_indicator,
                y_indicator=y_indicator,
                mode=mode,
                lag_steps=int(lag),
                x_transform=x_transform,
                y_transform=y_transform,
                date_range=date_range,
                aggregation=aggregation,
                country_order=tuple(country_order),
                annual_policy=None,
            )
            comp = compute_pair_research(request, x_obs_all, y_obs_all)
            sample, fit = comp.sample, comp.fit
            x_meta = indicator_by_id.get(x_indicator, {})
            y_meta = indicator_by_id.get(y_indicator, {})
            x_name = display_name(x_indicator, x_meta.get("name", x_indicator))
            y_name = display_name(y_indicator, y_meta.get("name", y_indicator))
            # U02 component-free fallback FIRST. pair_text_summary EMBEDS
            # SUMMARY_PREAMBLE as its first line, so NO separate preamble caption
            # is added here (unlike U02-U06).
            st.markdown(pair_text_summary(sample))
            st.caption(PAIRING_NOTE)
            st.caption(LAG_NOTE)
            if mode == "cross_section":
                st.caption(CROSS_SECTION_NOTE)
            if sample.aggregation is not None:
                st.caption(aggregation_note(sample.aggregation))
            st.caption(pair_caption(sample))
            chart_title = wrap_title(f"{x_name} vs {y_name}")
            if mode == "cross_section" and sample.matched_y_periods:
                chart_title += f" · cross-section {sample.matched_y_periods[0]}"
            # U08: descriptive OLS fit on the U07 paired sample (pure client-side;
            # no extra API request). Undefined estimates are labeled, never filled.
            # R05: the fit comes from the ONE shared computation above - never a
            # second fit on the same sample.
            if sample.points:
                fig = scatter_chart(
                    sample.points,
                    chart_title,
                    f"{x_name} ({unit_display(sample.x_unit)})",
                    f"{y_name} ({unit_display(sample.y_unit)})",
                )
                # The fitted line is a regression ANNOTATION trace - NOT a display
                # mode and NOT a layout.shape. The markers traces stay untouched,
                # so the U07 markers-only count / zero-shapes pins hold unchanged.
                fig = add_fit_line(fig, fit, [p.x_value for p in sample.points])
                st.plotly_chart(
                    fig,
                    width="stretch",
                    # Stable identity (U02): distinct from every other chart.
                    key="research-lab-chart",
                )
            else:
                st.info(empty_pair_message(sample))
            # --- U16: regression RESULTS first (n / slope / 95% CI / R²) -------
            # Pure client-side on the U07 sample: fit/window edits cost ZERO extra
            # API requests. No causal claim; undefined estimates labeled, never
            # fabricated; significance is never inferred from slope differences.
            # The model answer precedes the long matched-pairs / exclusions tables
            # so the result is readable before the sample detail (plan §U16:
            # question -> parameters -> scatter & fit -> n/slope/CI/R² -> samples).
            st.subheader("Regression results")
            # U02 component-free fallback FIRST (embeds SUMMARY_PREAMBLE).
            st.markdown(regression_text_summary(sample, fit))
            st.caption(REGRESSION_NOTE)
            st.caption(COVARIANCE_NOTE)
            st.caption(ASSUMPTIONS_NOTE)
            st.caption(SAMPLE_POLICY_NOTE)
            st.caption(NO_CAUSAL_NOTE)
            st.caption(regression_caption(fit))
            fit_rows = [
                {
                    "n": fit.n,
                    "slope": _fmt_value(fit.slope, fit.status),
                    "intercept": _fmt_value(fit.intercept, fit.status),
                    "Pearson r": _fmt_value(fit.pearson_r, fit.status),
                    "R²": _fmt_value(fit.r_squared, fit.status),
                    "slope SE": _fmt_value(fit.slope_std_err, fit.status),
                    "95% CI low": _fmt_value(fit.slope_ci_low, fit.status),
                    "95% CI high": _fmt_value(fit.slope_ci_high, fit.status),
                    "df": fit.df,
                    "status": fit.status,
                }
            ]
            st.dataframe(
                fit_rows,
                width="stretch",
                hide_index=True,
                key="research-lab-fit-table",
            )
            if fit.status != "ok":
                st.info(fit_unavailable_message(fit))

            # --- U16: sample & exclusion records AFTER the results ------------
            # The matched-pairs table is the text equivalent of the scatter: ONE
            # row per point (visible count == exported rows). Exclusions name every
            # dropped candidate with the closed reason vocabulary.
            st.caption(
                "Matched pairs - one row per scatter point, full precision; "
                "missing named, never zero. The CSV export carries exactly these "
                "rows plus the pairing metadata."
            )
            # An empty row list would render a column-less frame; pass an empty
            # column dict instead so the headers (and the table's identity) stay
            # visible even at zero pairs / zero exclusions.
            pair_rows = pair_matrix_rows(sample)
            st.dataframe(
                pair_rows or {k: [] for k in _PAIR_TABLE_COLUMNS},
                width="stretch",
                hide_index=True,
                column_config=_PAIR_TABLE_COLUMNS,
                key="research-lab-pairs-table",
            )
            st.caption(
                "Exclusions - every candidate that did not become a pair, with "
                "the reason (closed vocabulary). Missing legs are never filled."
            )
            excl_rows = exclusion_rows(sample)
            st.dataframe(
                excl_rows or {k: [] for k in _EXCLUSION_COLUMNS},
                width="stretch",
                hide_index=True,
                column_config=_EXCLUSION_COLUMNS,
                key="research-lab-exclusions-table",
            )
            # R05/E3: capture each legacy CSV text ONCE; the manifest records
            # their exact SHA-256 hashes alongside the shared sample identity.
            pairs_csv = pair_export_csv(sample)
            _note_export_revision("research-lab-export")
            st.download_button(
                "Download pairs CSV",
                data=pairs_csv,
                file_name=f"macropulse-pairs-{x_indicator}-{y_indicator}.csv",
                mime="text/csv",
                key="research-lab-export",
            )

            # --- U08: period comparison (editable historical windows) ---------
            st.subheader("Period comparison")
            # Editable historical windows: compatible annual within-country data
            # only. Membership by Y observation year; actual coverage is reported
            # and may be narrower than the nominal window.
            if (
                sample.frequency == "annual"
                and sample.mode == "time_series"
                and sample.points
            ):
                latest_year = int(sample.matched_y_periods[-1][:4])
                wins = []
                for i, w in enumerate(default_windows()):
                    end_default = latest_year if w.end_year is None else w.end_year
                    wc1, wc2 = st.columns(2)
                    with wc1:
                        s_year = st.number_input(
                            f"Window {i + 1} start year",
                            min_value=1800,
                            max_value=2200,
                            value=w.start_year,
                            step=1,
                            key=f"research-lab-window-{i}-start",
                        )
                    with wc2:
                        e_year = st.number_input(
                            f"Window {i + 1} end year",
                            min_value=1800,
                            max_value=2200,
                            value=end_default,
                            step=1,
                            key=f"research-lab-window-{i}-end",
                        )
                    wins.append(
                        Window(f"{int(s_year)}-{int(e_year)}", int(s_year), int(e_year))
                    )
                # An editable window can be reversed (start year after end year):
                # a user may type it, or sticky number-input state can leave the
                # "latest" end year below the start after a transient Y window
                # (the panel is skipped while the Y window is reversed, so the
                # widgets are cleaned up and re-default to a smaller latest_year).
                # compare_windows guards this with ValueError; the caller renders
                # an honest recovery state FIRST (mirrors U07's reversed Y-window
                # warning) - never crashing, never fabricating a window fit.
                reversed_wins = [
                    w
                    for w in wins
                    if w.end_year is not None and w.start_year > w.end_year
                ]
                if reversed_wins:
                    window_fits = ()
                    names = ", ".join(w.label for w in reversed_wins)
                    st.warning(
                        f"Historical window {names} is reversed (start year after "
                        "end year) - no window comparison is drawn. Recover: set "
                        "each window's start year on or before its end year, or "
                        "reset the Y date window to the full range."
                    )
                else:
                    window_fits = compare_windows(sample, wins)
                    st.markdown(window_comparison_summary(sample, window_fits))
                    st.caption(WINDOW_NOTE)
                    win_rows = [
                        {
                            "window": wf.window.label,
                            "nominal": f"{wf.nominal_start_year}-{wf.nominal_end_year}",
                            "actual coverage": (
                                f"{wf.actual_start_year}-{wf.actual_end_year}"
                                if wf.actual_start_year is not None
                                else "none"
                            ),
                            "n": wf.fit.n,
                            "slope": _fmt_value(wf.fit.slope, wf.fit.status),
                            "95% CI low": _fmt_value(
                                wf.fit.slope_ci_low, wf.fit.status
                            ),
                            "95% CI high": _fmt_value(
                                wf.fit.slope_ci_high, wf.fit.status
                            ),
                            "R²": _fmt_value(wf.fit.r_squared, wf.fit.status),
                            "status": wf.fit.status,
                        }
                        for wf in window_fits
                    ]
                    st.dataframe(
                        win_rows,
                        width="stretch",
                        hide_index=True,
                        key="research-lab-window-table",
                    )
                    for wf in window_fits:
                        st.caption(window_caption(wf))
            else:
                window_fits = ()
                if sample.frequency == "annual" and sample.mode == "time_series":
                    # Compatible annual time series but ZERO pairs (e.g. a
                    # reversed Y window): nothing to compare. window_unavailable_
                    # message is for INCOMPATIBLE frequency/mode only (it raises
                    # for a compatible sample), so name the empty state honestly.
                    st.info(
                        "No pairs in the current Y window - nothing to compare "
                        "across historical windows. Recover: widen the Y date "
                        "window or reset it to the full range."
                    )
                else:
                    st.info(window_unavailable_message(sample))
            regression_csv = regression_export_csv(sample, fit, window_fits)
            _note_export_revision("research-lab-regression-export")
            st.download_button(
                "Download regression CSV",
                data=regression_csv,
                file_name=f"macropulse-regression-{x_indicator}-{y_indicator}.csv",
                mime="text/csv",
                key="research-lab-regression-export",
            )
            # R05/E3: companion manifest - canonical sorted JSON tying the two
            # legacy CSVs to ONE reproducible sample (normalized parameters,
            # ordered row identities + values, both indicator IDs, units,
            # sources, transformations, aggregation, lag, range, exclusions,
            # snapshot, algorithm version, code SHA and CSV hashes recorded
            # separately). Legacy CSV schemas/precision stay unchanged.
            _note_export_revision("research-lab-manifest-export")
            st.download_button(
                "Download research manifest (JSON)",
                data=research_export_manifest(
                    sample,
                    fit,
                    window_fits,
                    snapshot=DATASET_REVISION,
                    code_sha=_code_sha(),
                    pairs_csv=pairs_csv,
                    regression_csv=regression_csv,
                    aggregation_facts=comp.aggregation_facts,
                    annual_policy_facts=comp.annual_policy_facts,
                    x_sources=comp.x_sources,
                    y_sources=comp.y_sources,
                ),
                file_name=f"macropulse-manifest-{x_indicator}-{y_indicator}.json",
                mime="application/json",
                key="research-lab-manifest-export",
            )

# --- Provenance view: the vintage chain behind one series --------------------

with tab_provenance:
    prov_iso3 = st.selectbox(
        "Country (provenance)",
        list(country_labels),
        format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
        key="provenance-country",
    )
    prov_indicator = st.selectbox(
        "Indicator (provenance)",
        list(option_labels),
        format_func=option_labels.get,
        help=INDICATOR_HELP,
        key="provenance-indicator",
    )
    with st.spinner("Loading provenance…"):
        obs = fetch_observations(
            API_URL,
            prov_indicator,
            prov_iso3,
            vintage_mode="all",
            revision=DATASET_REVISION,
        )
    if not obs:
        st.info(f"No observations (any vintage) for {prov_iso3} / {prov_indicator}.")
    else:
        st.caption(SUMMARY_PREAMBLE)
        st.markdown(provenance_text_summary(obs))
        rows = provenance_rows(obs)
        periods = {r["period"] for r in rows}
        with_revisions = sum(
            1 for p in periods if sum(1 for r in rows if r["period"] == p) > 1
        )
        st.metric("Rows (all vintages)", len(rows))
        st.metric("Periods with >1 vintage", with_revisions)
        # U16: the long full-vintage dump is collapsed so the page leads with the
        # version changes (Revision explorer) and replay conditions (Historical
        # replay) below; the complete row-level table stays one click away. The
        # native summary + the two counts above remain the accessible first screen.
        with st.expander(
            "Full vintage table — every stored row (all periods × vintages)"
        ):
            st.dataframe(
                with_badges(rows),
                width="stretch",
                hide_index=True,
                column_config=_PROVENANCE_COLUMNS,
            )
            st.caption(
                "**Rows** every stored vintage, sorted by period then vintage; "
                "the newest vintage per period is flagged.  \n"
                "**Revisions** superseded vintages are retained for "
                "transparency (RQ4) - nothing is overwritten."
            )

        # --- U09 Revision explorer: first stored vs latest stored -------------
        # Pure client-side over the SAME all-vintage obs fetched above (no extra
        # API request). Reveals the effect of revisions WITHOUT implying
        # unavailable history: a single vintage is UNAVAILABLE, never zero;
        # identical repeated values are a genuine zero revision; disjoint
        # vintages are separate stored coverage spans, never a fabricated chain.
        # Source rows are only read - nothing here overwrites them.
        st.subheader("Revision explorer")
        chains = build_revision_chains(obs)
        st.markdown(revision_text_summary(chains))
        st.caption(REVISION_NOTE)
        st.caption(FIRST_STORED_NOTE)
        if any(c.timestamp_conflict for c in chains):
            st.caption(CONFLICTING_TIMESTAMP_NOTE)
        hist = revision_history_rows(chains)
        st.dataframe(
            hist,
            width="stretch",
            hide_index=True,
            column_config=_REVISION_HISTORY_COLUMNS,
            key="provenance-revision-history",
        )
        st.caption(revision_history_caption(hist))
        # Enrich the bar rows with the history table's source so the chart hover
        # matches the table (revision_bar_rows is pinned to 4 keys; the caller
        # adds the source, never invents one).
        bar_rows = revision_bar_rows(chains)
        for br, hr in zip(bar_rows, hist):
            br["source"] = hr["source"]
        rev_unit = chains[0].unit if chains else obs[0]["unit"]
        delta_unit = "pp" if rev_unit in PERCENT_UNITS else unit_display(rev_unit)
        fig = revision_bar(
            bar_rows,
            title=(
                "Revisions — "
                f"{display_name(prov_indicator, indicator_by_id.get(prov_indicator, {}).get('name', prov_indicator))}"
                f" ({prov_iso3})"
            ),
            unit_title=f"Revision ({delta_unit})",
        )
        st.plotly_chart(fig, width="stretch", key="provenance-revision-chart")
        st.caption(revision_bar_caption(bar_rows))
        if not any(c.n_vintages > 1 for c in chains):
            # Honest unavailable state: no period has >1 stored vintage, so no
            # revision can be computed. Offer only the verified alternative
            # (separate stored coverage spans), never a fabricated chain.
            st.info(NO_MULTIVINTAGE_NOTE)
            st.caption(no_multivintage_message(obs))
            st.caption(SINGLE_VINTAGE_NOTE)
            cov = vintage_coverage(obs)
            if cov:
                st.markdown("**Stored vintage coverage (verified alternative)**")
                st.dataframe(
                    cov,
                    width="stretch",
                    hide_index=True,
                    column_config=_VINTAGE_COVERAGE_COLUMNS,
                    key="provenance-vintage-coverage",
                )
        _note_export_revision("provenance-revision-export")
        st.download_button(
            "Download revision CSV",
            data=revision_export_csv(chains),
            file_name=f"macropulse-revisions-{prov_indicator}-{prov_iso3}.csv",
            mime="text/csv",
            key="provenance-revision-export",
        )

        # --- U10 Historical replay: which observations were demonstrably ------
        # available at a chosen cutoff. Pure client-side over the SAME all-vintage
        # obs fetched above (vintage_mode="all" — a DISTINCT cache key from the
        # latest-only read; zero extra API requests). Selection is by CONFIRMED
        # PUBLIC RELEASE (release_time only when distinct from retrieval_time),
        # never by stored vintage or ingestion alone, so no future revision can
        # appear before its release. The cutoff is SEPARATE from the sidebar
        # freshness as-of date. Most selections carry no confirmed release dates
        # (release_time is an ingestion proxy), so history is honestly UNAVAILABLE
        # and every period is excluded + reported. The U14 GDPC1 pilot
        # (gdp_real_level_usa) is the EXCEPTION: its 2023+ vintages map to official
        # release-53 calendar dates, so replay selects by confirmed public release
        # (see "Confirmed releases & archive view" below).
        # The text summary is a markdown body STARTING with SUMMARY_PREAMBLE; NO
        # standalone st.caption(SUMMARY_PREAMBLE) — count-of-4 invariant preserved.
        st.subheader("Historical replay")
        replay_mode_label = st.radio(
            "Replay mode",
            ["Latest available", "Historical cutoff"],
            key="replay-mode",
            help=(
                "Latest available shows the latest confirmed public release per "
                "period. Historical cutoff restricts to releases at or before a "
                "chosen UTC day - separate from the freshness as-of date."
            ),
        )
        replay_cutoff = None
        if replay_mode_label == "Historical cutoff":
            replay_cutoff = st.date_input(
                "Historical cutoff (UTC day, inclusive)",
                value=date.today(),
                key="replay-cutoff",
                help=(
                    "Only observations with a CONFIRMED public release on or "
                    "before this UTC day are available. Unverifiable rows are "
                    "excluded and reported."
                ),
            )
        result = replay_at_cutoff(obs, replay_cutoff)
        st.markdown(replay_text_summary(result))
        st.caption(REPLAY_NOTE)
        st.caption(REPLAY_TIMEZONE_NOTE)
        if result.mode == "latest":
            st.caption(REPLAY_LATEST_NOTE)
        if result.archive_state == "unavailable":
            st.info(REPLAY_UNAVAILABLE_NOTE)
        elif result.archive_state == "incomplete":
            st.info(REPLAY_INCOMPLETE_NOTE)
        history_rows = replay_history_rows(result)
        st.dataframe(
            history_rows,
            width="stretch",
            hide_index=True,
            column_config=_REPLAY_HISTORY_COLUMNS,
            key="provenance-replay-history",
        )
        st.caption(replay_history_caption(history_rows))
        exclusion_rows = replay_exclusions_rows(result)
        if exclusion_rows:
            st.markdown("**Excluded periods (reported, never silently dropped)**")
            st.dataframe(
                exclusion_rows,
                width="stretch",
                hide_index=True,
                column_config=_REPLAY_EXCLUSIONS_COLUMNS,
                key="provenance-replay-exclusions",
            )
            st.caption(replay_exclusions_caption(exclusion_rows))
            st.caption(REPLAY_NO_RELEASE_NOTE)
        # Replay chart REUSES the frozen line_chart over the selected rows (the
        # observations demonstrably available at the cutoff). The cutoff travels
        # in the title so the replay context is visible in the chart. Empty-safe:
        # on real data selected_rows is empty and line_chart([]) draws an honest
        # empty figure rather than inferring a series.
        replay_traces = chart_traces(list(result.selected_rows), [prov_iso3])
        cutoff_label = (
            replay_cutoff.isoformat() if replay_cutoff is not None else "latest"
        )
        replay_title = wrap_title(
            "Historical replay — "
            f"{display_name(prov_indicator, indicator_by_id.get(prov_indicator, {}).get('name', prov_indicator))}"
            f" ({prov_iso3}) · cutoff {cutoff_label}"
        )
        replay_unit = (
            result.selected_rows[0]["unit"] if result.selected_rows else obs[0]["unit"]
        )
        st.plotly_chart(
            line_chart(
                replay_traces,
                replay_title,
                unit_display(replay_unit),
                focus=prov_iso3,
                display_mode=display_mode,
            ),
            width="stretch",
            key="provenance-replay-chart",
        )
        _note_export_revision("provenance-replay-export")
        st.download_button(
            "Download replay CSV",
            data=replay_export_csv(result),
            file_name=f"macropulse-replay-{prov_indicator}-{prov_iso3}.csv",
            mime="text/csv",
            key="provenance-replay-export",
        )

        # --- U14: confirmed release evidence, vintage marks, three-point ------
        # comparison and the explicitly-labeled ARCHIVE VIEW. Pure client-side
        # over the SAME all-vintage obs fetched above (zero extra API requests).
        # The GDPC1 pilot (gdp_real_level_usa) carries CONFIRMED release-53
        # calendar mappings; other selections may have none (honest unavailable).
        # The archive view selects by the latest STORED vintage (ALFRED archive
        # visibility) and is NEVER a public-availability claim - official replay
        # above selects by confirmed public release. Four date kinds stay separate.
        st.subheader("Confirmed releases & archive view")
        marks = vintage_marks(obs)
        if any(m["confirmed_first_release"] is not None for m in marks):
            st.caption(CONFIRMED_RELEASE_NOTE)
        st.caption(FIRST_RELEASE_MARKS_NOTE)
        marks_display = [
            {
                **m,
                "confirmed_first_release": (
                    m["confirmed_first_release"]
                    if m["confirmed_first_release"] is not None
                    else "unavailable"
                ),
            }
            for m in marks
        ]
        st.dataframe(
            marks_display,
            width="stretch",
            hide_index=True,
            column_config=_VINTAGE_MARKS_COLUMNS,
            key="provenance-vintage-marks",
        )
        st.caption(vintage_marks_caption(marks))
        if any(m["n_same_value_transitions"] > 0 for m in marks):
            st.caption(SAME_VALUE_NOTE)

        # Three-point comparison for one period (default: the earliest period
        # with a genuine multi-vintage value change; else the earliest multi-
        # vintage period). Every verdict is the UNCHANGED U10 replay engine's.
        multi_periods = sorted({m["period"] for m in marks if m["n_vintages"] > 1})
        if multi_periods:
            change_periods = sorted(
                {m["period"] for m in marks if m["n_value_changes"] > 0}
            )
            default_period = (change_periods or multi_periods)[0]
            tp_period = st.selectbox(
                "Three-point comparison period",
                multi_periods,
                index=multi_periods.index(default_period),
                key="provenance-threepoint-period",
                help=(
                    "The day before the first confirmed release, the first "
                    "confirmed release, and the first later confirmed release "
                    "with a different value."
                ),
            )
            tp_unit = next(
                (m["unit"] for m in marks if m["period"] == tp_period),
                obs[0]["unit"],
            )
            comparison = three_timepoints(
                obs, prov_iso3, prov_indicator, tp_unit, tp_period
            )
            st.caption(THREE_POINT_NOTE)
            st.dataframe(
                list(comparison.rows),
                width="stretch",
                hide_index=True,
                column_config=_THREE_POINT_COLUMNS,
                key="provenance-three-point",
            )
            st.caption(three_point_caption(list(comparison.rows)))
            if comparison.verified:
                st.metric(
                    "Verified revision (first release → revision)",
                    f"{comparison.delta:+.3f}",
                    help=(
                        f"{tp_period}: {comparison.first_value} at "
                        f"{comparison.first_release} → {comparison.revision_value} "
                        f"at {comparison.revision_cutoff} (exact delta)"
                    ),
                )
            else:
                st.info(
                    "No verified revision for this period (fewer than two "
                    "confirmed releases, or a missing endpoint) - named, never "
                    "zero-filled."
                )

        # Archive view: the latest STORED vintage visible at a chosen UTC day
        # (ALFRED archive visibility) - explicitly NOT confirmed public release.
        st.markdown("**Archive view (stored-vintage visibility, not public release)**")
        archive_cutoff = st.date_input(
            "Archive cutoff (UTC day, inclusive)",
            value=date.today(),
            key="provenance-archive-cutoff",
            help=(
                "The latest STORED vintage at or before this UTC day (ALFRED "
                "archive visibility). This is an archive view, NOT confirmed "
                "public availability - official replay above selects by "
                "confirmed public release."
            ),
        )
        archive_result = archive_at_cutoff(obs, archive_cutoff)
        st.caption(ARCHIVE_VIEW_NOTE)
        archive_rows = archive_history_rows(archive_result)
        st.dataframe(
            archive_rows,
            width="stretch",
            hide_index=True,
            column_config=_ARCHIVE_HISTORY_COLUMNS,
            key="provenance-archive-history",
        )
        st.caption(archive_history_caption(archive_rows))

        # Release evidence: confirmed publication DATES (date precision only).
        evidence_rows = release_evidence_rows(obs)
        with st.expander(f"Release evidence ({len(evidence_rows)} confirmed vintages)"):
            if evidence_rows:
                st.dataframe(
                    evidence_rows,
                    width="stretch",
                    hide_index=True,
                    column_config=_RELEASE_EVIDENCE_COLUMNS,
                    key="provenance-release-evidence",
                )
            else:
                st.info(
                    "No confirmed public release dates for this selection "
                    "(release_time is an ingestion proxy) - archive-only."
                )

        # --- U16.7: chronological economic timeline + three-cutoff replay ------
        # Pure client-side over the SAME all-vintage obs fetched above (ZERO extra
        # API requests). The timeline merges confirmed releases + revisions +
        # stored updates through the shared pure boundary; the FOUR date kinds
        # (observation period / confirmed publication / stored vintage / retrieval
        # time) stay distinct in display AND ordering. Filters (event type / date
        # window) + reset; each entry links to a SPECIFIC evidence view. The
        # three-cutoff replay control reuses the UNCHANGED three_timepoints +
        # replay_at_cutoff at the selected inclusive UTC day; timeline + chart +
        # export re-derive from the SAME obs + cutoff (history == chart == CSV).
        # NO look-ahead; retrieval-proxy series are archive-only. The component-free
        # text summaries render first; NO standalone SUMMARY_PREAMBLE caption is
        # added — the count-of-4 invariant is preserved.
        st.subheader("Economic timeline")
        if "timeline-event-types" not in st.session_state:
            st.session_state["timeline-event-types"] = list(TIMELINE_EVENT_TYPES)
        if "timeline-date-from" not in st.session_state:
            st.session_state["timeline-date-from"] = None
        if "timeline-date-to" not in st.session_state:
            st.session_state["timeline-date-to"] = None
        tl_event_types = st.multiselect(
            "Event types",
            list(TIMELINE_EVENT_TYPES),
            key="timeline-event-types",
            help=(
                "Confirmed release / revision / stored update (ingestion, never "
                "publication) / contextual band (sourced, non-causal)."
            ),
        )
        tl_from_col, tl_to_col = st.columns(2)
        with tl_from_col:
            tl_date_from = st.date_input(
                "From (UTC day, inclusive)",
                key="timeline-date-from",
                help=(
                    "Lower bound on the ordering date: confirmed publication when "
                    "present, else stored vintage. Retrieval never orders a release."
                ),
            )
        with tl_to_col:
            tl_date_to = st.date_input(
                "To (UTC day, inclusive)", key="timeline-date-to"
            )

        # on_click runs BEFORE the next rerun instantiates the widgets, so
        # assigning their widget-keyed session state here is legal (the proven
        # comparison-recover idiom). The click triggers the rerun.
        def _reset_timeline_filters() -> None:
            st.session_state["timeline-event-types"] = list(TIMELINE_EVENT_TYPES)
            st.session_state["timeline-date-from"] = None
            st.session_state["timeline-date-to"] = None

        st.button(
            "Reset filters", key="timeline-reset", on_click=_reset_timeline_filters
        )
        timeline = build_timeline(
            obs,
            indicator_by_id,
            catalog_by_id,
            economy=prov_iso3,
            indicator_id=prov_indicator,
            date_from=tl_date_from,
            date_to=tl_date_to,
            event_types=tl_event_types or None,
        )
        st.markdown(timeline.text_summary)
        tl_rows = [
            {
                "Type": e["event_type"],
                "Indicator": e["indicator_title"],
                "Observation period": e["observation_period"] or "—",
                "Confirmed publication": e["confirmed_publication"] or "unavailable",
                "Stored vintage": e["stored_vintage"],
                "Retrieval time": e["retrieval_time"] or "—",
                "Value": "missing" if e["value"] is None else e["value"],
                "Delta": "—" if e["delta"] is None else e["delta"],
                "Source": f"{e['source_system']}/{e['source_code']}".strip("/"),
                "Order": "uncertain" if e["uncertain_order"] else "ok",
                "Confirmation": "missing" if e["missing_confirmation"] else "confirmed",
                "Evidence path": e["evidence_path"],
            }
            for e in timeline.values
        ]
        with st.container(key="timeline-list"):
            st.dataframe(tl_rows, width="stretch", hide_index=True)
        st.caption(
            "**Four date kinds stay distinct**: observation period, confirmed "
            "publication, stored vintage and retrieval time. Ordering uses the "
            "confirmed publication when present, else the stored vintage; retrieval "
            "never promotes an event to a publication. A stored update is ingestion "
            "only. Missing values are named, never zero-filled; each row links to "
            "its evidence view."
        )
        for w in timeline.warnings[:4]:
            st.caption(w)
        for x in timeline.exclusions[:4]:
            st.caption(x)

        # Three-cutoff replay: pick before / after-first / after-revision and see
        # the synchronized replay (headline gated at the selected cutoff, history
        # == chart == CSV). The cutoffs are derived by the UNCHANGED three_timepoints.
        st.markdown("**Three-cutoff replay (first release → revision, no look-ahead)**")
        tl_marks = vintage_marks(obs)
        tl_multi = sorted({m["period"] for m in tl_marks if m["n_vintages"] > 1})
        if not tl_multi:
            st.info(
                "No multi-vintage period for this selection — a three-cutoff "
                "revision comparison is unavailable (named, never fabricated)."
            )
        else:
            tl_change = sorted(
                {m["period"] for m in tl_marks if m["n_value_changes"] > 0}
            )
            tl_default = (tl_change or tl_multi)[0]
            tl_period = st.selectbox(
                "Replay period",
                tl_multi,
                index=tl_multi.index(tl_default),
                key="timeline-replay-period",
                help="The observation period whose first release and revision are replayed.",
            )
            tl_unit = next(
                (m["unit"] for m in tl_marks if m["period"] == tl_period),
                obs[0]["unit"],
            )
            tl_tp = three_timepoints(obs, prov_iso3, prov_indicator, tl_unit, tl_period)
            tl_modes = []
            if tl_tp.before_cutoff is not None:
                tl_modes.append(("before_release", tl_tp.before_cutoff))
            if tl_tp.first_release is not None:
                tl_modes.append(("after_first_release", tl_tp.first_release))
            if tl_tp.revision_cutoff is not None:
                tl_modes.append(("after_revision", tl_tp.revision_cutoff))
            if not tl_modes:
                st.info(
                    "No confirmed public release for this period (release_time is "
                    "an ingestion proxy) — archive-only, never enters replay. The "
                    "archive view above shows stored vintages, not public availability."
                )
            else:
                # Stable option LABELS (no format_func): Streamlit's react-aria
                # radio tracks its visual selection by option label, so labels
                # that change with the replay period would leave the group
                # showing NOTHING selected after a period switch even though
                # the server-side value persists (verified in-browser). The
                # period's actual cutoff dates render on the line below and in
                # the chart title instead — no information is lost.
                tl_mode_labels = {
                    "before_release": "Before first release",
                    "after_first_release": "After first release",
                    "after_revision": "After revision",
                }
                tl_mode_keys = [m[0] for m in tl_modes]
                tl_sel_label = st.radio(
                    "Cutoff",
                    [tl_mode_labels[k] for k in tl_mode_keys],
                    key="timeline-cutoff-mode",
                    horizontal=True,
                    help=(
                        "Before the first confirmed release nothing is public; after "
                        "the first release the advance value is public; after the "
                        "revision the revised value (and the exact delta) is public."
                    ),
                )
                tl_sel_mode = next(
                    k for k in tl_mode_keys if tl_mode_labels[k] == tl_sel_label
                )
                st.markdown(
                    f"Cutoffs for **{tl_period}** (UTC days, inclusive): "
                    + " · ".join(
                        f"{tl_mode_labels[k]} = {dict(tl_modes)[k]}"
                        for k in tl_mode_keys
                    )
                )
                tl_sel_cutoff = dict(tl_modes)[tl_sel_mode]
                replay_tl = build_replay_timeline(
                    obs,
                    indicator_by_id,
                    country_iso3=prov_iso3,
                    indicator_id=prov_indicator,
                    unit=tl_unit,
                    period=tl_period,
                    cutoff=tl_sel_cutoff,
                )
                st.markdown(replay_tl.text_summary)
                rp = replay_tl.parameters
                m1, m2, m3 = st.columns(3)
                m1.metric(
                    "First release value (gated)",
                    "unavailable"
                    if rp["first_release_value"] is None
                    else rp["first_release_value"],
                )
                m2.metric(
                    "Revision value (gated)",
                    "not yet public"
                    if rp["revision_value"] is None
                    else rp["revision_value"],
                )
                m3.metric(
                    "Verified revision delta",
                    "unavailable" if rp["delta"] is None else f"{rp['delta']:+.3f}",
                )
                # Synchronized replay: history == chart == CSV, all re-derived from
                # the SAME period rows + selected cutoff (the UNCHANGED U10 engine).
                tl_period_rows = [
                    o
                    for o in obs
                    if o["period"] == tl_period
                    and o["country_iso3"] == prov_iso3
                    and o["indicator_id"] == prov_indicator
                    and o["unit"] == tl_unit
                ]
                tl_sel_result = replay_at_cutoff(tl_period_rows, tl_sel_cutoff)
                tl_history = replay_history_rows(tl_sel_result)
                with st.container(key="timeline-replay-history"):
                    st.dataframe(
                        tl_history,
                        width="stretch",
                        hide_index=True,
                        column_config=_REPLAY_HISTORY_COLUMNS,
                    )
                tl_exclusions = replay_exclusions_rows(tl_sel_result)
                if tl_exclusions:
                    st.markdown("**Excluded (reported, never silently dropped)**")
                    with st.container(key="timeline-replay-exclusions"):
                        st.dataframe(
                            tl_exclusions,
                            width="stretch",
                            hide_index=True,
                            column_config=_REPLAY_EXCLUSIONS_COLUMNS,
                        )
                tl_traces = chart_traces(list(tl_sel_result.selected_rows), [prov_iso3])
                tl_title = wrap_title(
                    "Three-cutoff replay — "
                    f"{display_name(prov_indicator, indicator_by_id.get(prov_indicator, {}).get('name', prov_indicator))}"
                    f" ({prov_iso3}) · {tl_period} · cutoff {tl_sel_cutoff.isoformat()}"
                )
                st.plotly_chart(
                    line_chart(
                        tl_traces,
                        tl_title,
                        unit_display(tl_unit),
                        focus=prov_iso3,
                        display_mode=display_mode,
                    ),
                    width="stretch",
                    key="timeline-replay-chart",
                )
                _note_export_revision("timeline-replay-export")
                st.download_button(
                    "Download three-cutoff replay CSV",
                    data=replay_export_csv(tl_sel_result),
                    file_name=f"macropulse-timeline-replay-{prov_indicator}-{prov_iso3}-{tl_period}.csv",
                    mime="text/csv",
                    key="timeline-replay-export",
                )

    # --- U16.2: sanitized database sentinel (additive, read-only) -------------
    # Branch-identity panel at the BOTTOM of the Provenance tab: non-secret
    # alias/branch labels, host TAIL only, dbname, alembic head, row count and
    # (when cheap) the preserved-subset md5. Never renders passwords, URLs or
    # full hosts; any failure degrades to a note naming only the error class.
    with st.expander("Database sentinel"):
        st.caption(
            "Sanitized DB identity for local / staging / website branch "
            "verification - read-only queries, no secrets."
        )
        # R04 (A4 companion): the diagnostic is SERVICE-SIDE and CLICK-GATED.
        # The dashboard builds no UI engine and touches no database directly;
        # it asks the query service for its OWN allowlisted identity + sentinel
        # (the unchanged ops/db_sentinel contract, rendered by the service).
        # No connection is opened on render - only on an explicit button press.
        st.caption(f"Source: query service {API_URL}")
        if st.button("Load service diagnostic", key="load-service-diagnostic"):
            try:
                diagnostic = QueryServiceClient(API_URL).diagnostics()
                st.json(diagnostic)
            except QueryServiceError as exc:
                st.info(f"Service diagnostic unavailable ({type(exc).__name__}).")

# --- AI briefing: on-demand structured document for one country ----------------

with tab_briefing:
    st.caption(
        "On demand, one country at a time.  \n"
        "**Data basis** validated observations (evidence: real) only.  \n"
        "**Checks** every claim is adjudicated against that data and "
        "screened for banned phrasing and fabricated numbers; each "
        "generation appends an audit run.  \n"
        "**If generation fails** the deterministic template document is "
        "served instead, with a warning naming the reason.  \n"
        "No forecasts, no causal claims, no investment advice."
    )
    briefing_iso3 = st.selectbox(
        "Country (briefing)",
        list(country_labels),
        # Default to the headline economy (USA) when registered, mirroring the
        # Overview, so a generated briefing matches the read-only Overview
        # preview by default; else the first registered economy.
        index=(list(country_labels).index("USA") if "USA" in country_labels else 0),
        format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
        key="briefing-country",
    )
    # U11: the briefing context is the economy + the sidebar freshness as-of +
    # the data version. A stored briefing is stamped with this fingerprint at
    # generation time; any change invalidates it (no stale output is shown).
    as_of_iso = as_of.isoformat() if as_of else None
    if st.button("Generate briefing", type="primary"):
        # R03 (S1): mint ONE idempotency key per deliberate click, inside the
        # button branch only (never on rerender), so a repeated submit of the
        # same intent deduplicates server-side into one paid reservation. A
        # new click mints a new key (a new intent). No generation on rerender.
        idempotency_key = uuid.uuid4().hex
        try:
            with st.spinner("Generating briefing (LLM call may take a minute)..."):
                generated = QueryServiceClient(API_URL).generate_briefing(
                    briefing_iso3, idempotency_key=idempotency_key
                )
            # One explicit action -> one POST /briefing (never retried/cached).
            generated["context_fingerprint"] = briefing_fingerprint(
                briefing_iso3, as_of_iso, DATA_VERSION
            )
            st.session_state["briefing_result"] = generated
        except QueryServiceError as exc:
            st.error(f"Briefing generation failed: {exc}")

    result = st.session_state.get("briefing_result")
    current_fp = briefing_fingerprint(briefing_iso3, as_of_iso, DATA_VERSION)
    if result is None:
        st.info(
            "No briefing generated yet. Choose a country and press "
            "**Generate briefing** - each press is one real generation "
            "(nothing here is cached or replayed)."
        )
    elif briefing_is_stale(result, current_fp):
        # U11: invalidate output when its context changes - the stored briefing
        # is for a different economy / as-of / data version. Nothing stale shown.
        st.warning(BRIEFING_STALE_NOTE)
    else:
        result_iso3 = result.get("country_iso3")
        claims = result.get("claims", [])
        if result.get("warning"):
            st.warning(f"Served by the deterministic fallback - {result['warning']}")

        # Latest-vintage rows for the briefing country (cached fetch, pure
        # shaping in the view helpers - no value computed/converted/zero-filled).
        try:
            tile_obs = fetch_observations(
                API_URL,
                None,
                result_iso3,
                vintage_mode="latest",
                revision=DATASET_REVISION,
            )
        except QueryServiceError as exc:
            tile_obs = []
            st.caption(f"Could not load observations for the briefing: {exc}")

        # U11: lead with the component-free thematic summary (U02 fallback FIRST),
        # built ONLY from observations cited by VALIDATED claims. The preamble is
        # added exactly once by briefing_text_summary; rendered as st.markdown
        # (NOT st.caption) so the count-of-4 SUMMARY_PREAMBLE invariant holds.
        sections = briefing_themes(tile_obs, claims, indicator_by_id)
        st.markdown(briefing_text_summary(sections, briefing_summary(sections, claims)))
        st.caption(BRIEFING_THEMATIC_NOTE)

        # Thematic evidence: period/source/vintage/calculation attached to each
        # presented observation (the reproduced arithmetic, exact Decimal).
        theme_rows = []
        for section in sections:
            for e in section["entries"]:
                calc = e["calculation"]
                theme_rows.append(
                    {
                        "theme": section["label"],
                        "indicator": e["title"],
                        "period": e["period"],
                        "value": e["value_display"],
                        "unit": e["unit_display"],
                        "vintage": e["vintage"],
                        "evidence": e["evidence_label"],
                        "quality": quality_badge(e["quality_grade"]),
                        "source": e["source_label"],
                        "source_url": e["source_url"],
                        "change": (
                            f"{calc['delta_display']} = {calc['formula']} "
                            f"({calc['direction']})"
                            if calc
                            else e["change_reason"]
                        ),
                    }
                )
        if theme_rows:
            st.subheader("Thematic evidence")
            st.dataframe(
                theme_rows,
                width="stretch",
                hide_index=True,
                column_config=_BRIEFING_THEME_COLUMNS,
                key="briefing-thematic-evidence",
            )

        # U11: conflicting signals - directions compared ONLY across compatible
        # windows (equal frequency, aligned consecutive periods); descriptive,
        # no causal claim. Incompatible windows are named, never compared.
        conflicts = conflicting_signals(tile_obs, claims, indicator_by_id)
        st.subheader("Conflicting signals")
        st.caption(BRIEFING_CONFLICT_NOTE)
        conflict_rows = [
            {
                "indicator_a": r["label_a"] or "-",
                "indicator_b": r["label_b"] or "-",
                "window": (
                    f"{r['prior_period']} -> {r['period']}"
                    if r["period"]
                    else "no compatible window"
                ),
                "direction_a": r["direction_a"] or "-",
                "direction_b": r["direction_b"] or "-",
                "status": r["status"],
                "note": r["note"],
            }
            for r in conflicts
        ]
        if conflict_rows:
            st.dataframe(
                conflict_rows,
                width="stretch",
                hide_index=True,
                column_config=_BRIEFING_CONFLICT_COLUMNS,
                key="briefing-conflicting-signals",
            )

        # Headline tiles + small multiples (the existing visuals), from the same
        # latest-vintage rows - no value is computed, converted, or zero-filled.
        highlights = briefing_highlights(tile_obs)
        if highlights:
            st.subheader("Headline figures")
            for row_start in range(0, len(highlights), 4):
                cols = st.columns(4)
                for col, h in zip(cols, highlights[row_start : row_start + 4]):
                    with col:
                        meta = indicator_by_id.get(h["indicator_id"])
                        st.metric(
                            display_name(
                                h["indicator_id"],
                                meta["name"] if meta else h["indicator_id"],
                            ),
                            f"{display_value(h['value'])} {unit_display(h['unit'])}",
                        )
                        # No st.metric delta: Streamlit draws an arrow glyph
                        # for ANY text delta, and a directionless "from 2.8"
                        # would wear an up-arrow. Direction (house wording),
                        # rounded prior, and prior period go in the caption.
                        if h["direction"] is not None:
                            st.caption(
                                f"{h['period']} · {h['direction']} from "
                                f"{display_value(h['prior_value'])} "
                                f"({h['prior_period']})"
                            )
                        else:
                            st.caption(f"{h['period']} · no consecutive prior period")
            st.caption(
                "**Values** tiles rounded for display (2 decimals); the "
                "observations behind them are latest-vintage, "
                "real-evidence, exactly as served.  \n"
                "**Priors** shown only when the two periods are exactly "
                "one frequency step apart - no comparison across gaps, "
                "matching the briefing's change-claim rule."
            )

            st.subheader("Indicator trends")
            chart_cols = st.columns(2)
            for i, h in enumerate(highlights):
                with chart_cols[i % 2]:
                    try:
                        obs_i = fetch_observations(
                            API_URL,
                            h["indicator_id"],
                            result_iso3,
                            vintage_mode="latest",
                            revision=DATASET_REVISION,
                        )
                    except QueryServiceError as exc:
                        st.caption(f"Trend unavailable for {h['indicator_id']}: {exc}")
                        continue
                    traces = chart_traces(obs_i, [result_iso3])
                    if traces:
                        meta = indicator_by_id.get(h["indicator_id"])
                        st.plotly_chart(
                            line_chart(
                                traces,
                                wrap_title(
                                    display_name(
                                        h["indicator_id"],
                                        meta["name"] if meta else h["indicator_id"],
                                    )
                                ),
                                unit_display(traces[0]["unit"]),
                                focus=result_iso3,
                            ),
                            width="stretch",
                            # Unique per indicator: a loop of plotly_chart
                            # elements with identical auto-generated IDs is a
                            # StreamlitDuplicateElementId error.
                            key=f"briefing-trend-{h['indicator_id']}",
                        )
            st.caption(
                "One chart per indicator: the full latest-vintage series for "
                "this country. Gaps stay gaps (never interpolated, never "
                "zero-filled); sparse survey series stay discrete points. "
                "Provenance on hover; documented episodes as neutral bands."
            )

        # U11: verification details live in an expandable methodology section -
        # the full auditable document, per-claim period/source/vintage/calculation,
        # every adjudicated claim (validated AND rejected), and the run identity.
        with st.expander("Methodology and verification"):
            st.caption(BRIEFING_METHODOLOGY_NOTE)
            st.markdown(result.get("prose", ""))
            st.caption(
                f"model: {result.get('model')} · prompt: "
                f"{result.get('prompt_version')} · status: {result.get('status')} "
                f"· run #{result.get('id')} · country: {result_iso3}"
            )
            st.dataframe(
                methodology_rows(claims, tile_obs),
                width="stretch",
                hide_index=True,
                column_config=_BRIEFING_METHOD_COLUMNS,
                key="briefing-methodology-rows",
            )
            st.caption(
                "Per-claim period, source, vintage and the reproduced calculation; "
                "a rejected claim is recorded with its honest status (the specific "
                "reason lives in the run audit, never invented here)."
            )
            st.dataframe(
                [
                    {
                        "claim_text": c["claim_text"],
                        "validated": c["validated"],
                        "evidence_refs": len(c.get("evidence_refs", [])),
                    }
                    for c in claims
                ],
                width="stretch",
                hide_index=True,
                column_config=_BRIEFING_CLAIM_COLUMNS,
            )
            st.caption(
                "Every candidate claim - passed and rejected - as persisted "
                "with the run; rejected text never reaches the document."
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
