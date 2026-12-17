"""Provenance page renderer (R06 decomposition).

The page body migrated verbatim from app/dashboard.py. Shared context
is passed explicitly as keyword dependencies (names mirror the entry
globals they bind); no reverse import of the entry, no god-context.
"""

from __future__ import annotations

from datetime import date

import streamlit as st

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
    build_replay_timeline,
    build_timeline,
)
from macropulse.ui.renderers import (
    _ARCHIVE_HISTORY_COLUMNS,
    _PROVENANCE_COLUMNS,
    _RELEASE_EVIDENCE_COLUMNS,
    _REPLAY_EXCLUSIONS_COLUMNS,
    _REPLAY_HISTORY_COLUMNS,
    _REVISION_HISTORY_COLUMNS,
    _THREE_POINT_COLUMNS,
    _VINTAGE_COVERAGE_COLUMNS,
    _VINTAGE_MARKS_COLUMNS,
    _note_export_revision,
    with_badges,
)
from macropulse.views import client as _views_client
from macropulse.views.assembly import (
    chart_traces,
    provenance_rows,
)
from macropulse.views.charts import (
    line_chart,
    revision_bar,
)
from macropulse.views.client import QueryServiceError
from macropulse.views.fetch import (
    fetch_observations,
)
from macropulse.views.labels import (
    ARCHIVE_VIEW_NOTE,
    CONFIRMED_RELEASE_NOTE,
    CONFLICTING_TIMESTAMP_NOTE,
    FIRST_RELEASE_MARKS_NOTE,
    FIRST_STORED_NOTE,
    NO_MULTIVINTAGE_NOTE,
    REPLAY_INCOMPLETE_NOTE,
    REPLAY_LATEST_NOTE,
    REPLAY_NO_RELEASE_NOTE,
    REPLAY_NOTE,
    REPLAY_TIMEZONE_NOTE,
    REPLAY_UNAVAILABLE_NOTE,
    REVISION_NOTE,
    SAME_VALUE_NOTE,
    SINGLE_VINTAGE_NOTE,
    THREE_POINT_NOTE,
    archive_history_caption,
    replay_exclusions_caption,
    replay_history_caption,
    revision_bar_caption,
    revision_history_caption,
    three_point_caption,
    vintage_marks_caption,
)
from macropulse.views.naming import (
    display_name,
    unit_display,
    wrap_title,
)
from macropulse.views.overview import (
    PERCENT_UNITS,
)
from macropulse.views.replay import (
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
from macropulse.views.summary import (
    SUMMARY_PREAMBLE,
    provenance_text_summary,
    replay_text_summary,
    revision_text_summary,
)
from macropulse.views.vintage_archive import (
    archive_at_cutoff,
    archive_history_rows,
    release_evidence_rows,
    three_timepoints,
    vintage_marks,
)


def render_provenance(
    *,
    API_URL: str,
    DATASET_REVISION: str | None,
    display_mode: str,
    country_labels: dict[str, str],
    indicator_by_id: dict[str, dict],
    option_labels: dict[str, str],
    INDICATOR_HELP: str,
    catalog_by_id: dict,
) -> None:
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
        _note_export_revision("provenance-revision-export", DATASET_REVISION)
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
        _note_export_revision("provenance-replay-export", DATASET_REVISION)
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
                _note_export_revision("timeline-replay-export", DATASET_REVISION)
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
                diagnostic = _views_client.QueryServiceClient(API_URL).diagnostics()
                st.json(diagnostic)
            except QueryServiceError as exc:
                st.info(f"Service diagnostic unavailable ({type(exc).__name__}).")
