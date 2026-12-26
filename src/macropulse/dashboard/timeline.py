"""Economic timeline and replay controls over an already fetched vintage chain."""

from __future__ import annotations

import streamlit as st

from macropulse.features import (
    TIMELINE_EVENT_TYPES,
    build_replay_timeline,
    build_timeline,
)
from macropulse.views.assembly import chart_traces
from macropulse.views.charts import line_chart
from macropulse.views.fetch import dataset_revision
from macropulse.views.naming import display_name, unit_display, wrap_title
from macropulse.views.replay import (
    replay_at_cutoff,
    replay_exclusions_rows,
    replay_export_csv,
    replay_history_rows,
)
from macropulse.views.vintage_archive import three_timepoints, vintage_marks

from .columns import _REPLAY_EXCLUSIONS_COLUMNS, _REPLAY_HISTORY_COLUMNS
from .context import DashboardContext


def render_timeline(
    ctx: DashboardContext, obs: list[dict], prov_iso3: str, prov_indicator: str
) -> None:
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
        tl_date_to = st.date_input("To (UTC day, inclusive)", key="timeline-date-to")

    # on_click runs BEFORE the next rerun instantiates the widgets, so
    # assigning their widget-keyed session state here is legal (the proven
    # comparison-recover idiom). The click triggers the rerun.
    def _reset_timeline_filters() -> None:
        st.session_state["timeline-event-types"] = list(TIMELINE_EVENT_TYPES)
        st.session_state["timeline-date-from"] = None
        st.session_state["timeline-date-to"] = None

    st.button("Reset filters", key="timeline-reset", on_click=_reset_timeline_filters)
    timeline = build_timeline(
        obs,
        ctx.indicator_by_id,
        ctx.catalog_by_id,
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
            "Value": e["value"],
            "Delta": e["delta"],
            "Source": f"{e['source_system']}/{e['source_code']}".strip("/"),
            "Order": "uncertain" if e["uncertain_order"] else "ok",
            "Confirmation": "missing" if e["missing_confirmation"] else "confirmed",
            "Evidence path": e["evidence_path"],
        }
        for e in timeline.values
    ]
    with st.container(key="timeline-list"):
        # Text sentinels coerce the entire Arrow column to strings, making
        # interactive sorting lexical. Keep nulls and format only in the grid.
        st.dataframe(
            tl_rows,
            width="stretch",
            hide_index=True,
            placeholder="missing",
            column_config={
                key: st.column_config.NumberColumn(format="plain")
                for key in ("Value", "Delta")
            },
        )
    st.caption(
        "**Four date kinds stay distinct**: observation period, confirmed "
        "publication, stored vintage and retrieval time. Ordering uses the "
        "confirmed publication when present, else the stored vintage; retrieval "
        "never promotes an event to a publication. A stored update is ingestion "
        "only. A missing Value means no observation. A missing Delta means no "
        "comparable revision. Neither counts as zero. Each row links to its evidence."
    )
    for w in timeline.warnings[:4]:
        st.caption(w)
    for x in timeline.exclusions[:4]:
        st.caption(x)

    _replay_period(ctx, obs, prov_iso3, prov_indicator)


def _replay_period(
    ctx: DashboardContext, obs: list[dict], prov_iso3: str, prov_indicator: str
) -> None:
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
        tl_change = sorted({m["period"] for m in tl_marks if m["n_value_changes"] > 0})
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
                    f"{tl_mode_labels[k]} = {dict(tl_modes)[k]}" for k in tl_mode_keys
                )
            )
            tl_sel_cutoff = dict(tl_modes)[tl_sel_mode]
            replay_tl = build_replay_timeline(
                obs,
                ctx.indicator_by_id,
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
                f"{display_name(prov_indicator, ctx.indicator_by_id.get(prov_indicator, {}).get('name', prov_indicator))}"
                f" ({prov_iso3}) · {tl_period} · cutoff {tl_sel_cutoff.isoformat()}"
            )
            st.plotly_chart(
                line_chart(
                    tl_traces,
                    tl_title,
                    unit_display(tl_unit),
                    focus=prov_iso3,
                    display_mode=ctx.display_mode,
                ),
                width="stretch",
                key="timeline-replay-chart",
            )
            st.download_button(
                "Download three-cutoff replay CSV",
                data=replay_export_csv(tl_sel_result),
                file_name=f"macropulse-timeline-replay-{prov_indicator}-{prov_iso3}-{tl_period}.csv",
                mime="text/csv",
                disabled=not dataset_revision.get(),
                key="timeline-replay-export",
            )
