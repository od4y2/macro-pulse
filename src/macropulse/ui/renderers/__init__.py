"""Shared rendering helpers + display-only table column configs (R06).

Used by the entry chrome and the six page renderers. Display-only: header
labels and column widths never rename exported fields, round values or
change row order. Helper signatures take the run context explicitly
(revision / api_url) instead of reading entry globals.
"""

from __future__ import annotations

import streamlit as st

from macropulse.views.client import DatasetRevisionConflict
from macropulse.views.fetch import (
    fetch_countries,
    fetch_indicators,
    fetch_observations,
)
from macropulse.views.labels import quality_badge
from macropulse.views.summary import failure_recovery_message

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


def with_badges(rows: list[dict]) -> list[dict]:
    """Decorate the quality_grade column with its badge symbol."""
    return [{**r, "quality_grade": quality_badge(r["quality_grade"])} for r in rows]


def _clear_read_cache() -> None:
    """R04: SCOPED read-cache invalidation (never a global clear).

    Each cached fetch function owns its ``.clear()`` seam; the retry paths
    clear ONLY the three read caches, leaving any unrelated cached
    computation untouched. The "Retry once" labels/keys are unchanged.
    """
    fetch_countries.clear()
    fetch_indicators.clear()
    fetch_observations.clear()


def _note_export_revision(export_key: str, revision: str | None) -> None:
    """R04: stamp the dataset revision behind an export (filenames UNCHANGED).

    Records the revision in ``st.session_state["export-revisions"]`` keyed by
    the export widget key, and renders a caption so a downloaded CSV is
    traceable to the exact snapshot it was built from. An unpinned legacy run
    (a service without /dataset-revision) records None and says so.
    """
    revisions = st.session_state.setdefault("export-revisions", {})
    revisions[export_key] = revision
    label = revision if revision is not None else "unpinned (legacy service)"
    st.caption(f"Dataset revision: {label}")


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


def _render_query_failure(exc: Exception, retry_key: str, api_url: str) -> None:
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
    st.markdown(failure_recovery_message(api_url, exc))
    if st.button("Retry once", key=retry_key):
        _clear_read_cache()
        st.rerun()
    st.stop()
