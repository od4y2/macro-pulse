"""All-vintage provenance with revisions, replay and the confirmed release archive."""

from __future__ import annotations

from datetime import UTC, datetime

import streamlit as st

from macropulse.selection import source_of
from macropulse.views.assembly import chart_traces, provenance_rows
from macropulse.views.charts import line_chart, revision_bar
from macropulse.views.fetch import dataset_revision, fetch_observations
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
from macropulse.views.naming import display_name, unit_display, wrap_title
from macropulse.views.overview import PERCENT_UNITS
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

from .columns import (
    _ARCHIVE_HISTORY_COLUMNS,
    _PROVENANCE_COLUMNS,
    _RELEASE_EVIDENCE_COLUMNS,
    _REPLAY_EXCLUSIONS_COLUMNS,
    _REPLAY_HISTORY_COLUMNS,
    _REVISION_HISTORY_COLUMNS,
    _THREE_POINT_COLUMNS,
    _VINTAGE_COVERAGE_COLUMNS,
    _VINTAGE_MARKS_COLUMNS,
    with_badges,
)
from .context import DashboardContext
from .timeline import render_timeline


def render(ctx: DashboardContext) -> None:
    prov_iso3 = st.selectbox(
        "Country (provenance)",
        list(ctx.country_labels),
        format_func=lambda iso3: f"{iso3} — {ctx.country_labels[iso3]}",
        key="provenance-country",
    )
    prov_indicator = st.selectbox(
        "Indicator (provenance)",
        list(ctx.option_labels),
        format_func=ctx.option_labels.get,
        help=ctx.indicator_help,
        key="provenance-indicator",
    )
    with st.spinner("Loading provenance…"):
        obs = fetch_observations(
            ctx.api_url, prov_indicator, prov_iso3, vintage_mode="all"
        )
    if not obs:
        st.info(f"No observations (any vintage) for {prov_iso3} / {prov_indicator}.")
    else:
        st.caption(SUMMARY_PREAMBLE)
        st.markdown(provenance_text_summary(obs))
        rows = provenance_rows(obs)
        with_revisions = len({r["period"] for r in rows if not r["is_latest_vintage"]})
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
                "**Rows** include every stored vintage. For each source, "
                "the newest vintage per period is flagged.  \n"
                "**Revisions** superseded vintages are retained for "
                "transparency (RQ4) - nothing is overwritten."
            )

        sources = sorted({source_of(row) for row in obs})
        if len(sources) > 1:
            chosen = st.selectbox(
                "Source for analysis",
                sources,
                index=None,
                format_func=lambda ref: " / ".join(ref),
                key=f"provenance-source-{prov_iso3}-{prov_indicator}",
            )
            if chosen is None:
                st.info("Multiple sources are stored. Select one to compare vintages.")
                return
            obs = [row for row in obs if source_of(row) == chosen]
        _revisions(ctx, obs, prov_iso3, prov_indicator)
        _replay(ctx, obs, prov_iso3, prov_indicator)
        _archive(obs, prov_iso3, prov_indicator)
        render_timeline(ctx, obs, prov_iso3, prov_indicator)
    _database_diagnostics()


def _revisions(
    ctx: DashboardContext, obs: list[dict], prov_iso3: str, prov_indicator: str
) -> None:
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
            f"{display_name(prov_indicator, ctx.indicator_by_id.get(prov_indicator, {}).get('name', prov_indicator))}"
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
    st.download_button(
        "Download revision CSV",
        data=revision_export_csv(chains),
        file_name=f"macropulse-revisions-{prov_indicator}-{prov_iso3}.csv",
        mime="text/csv",
        disabled=not dataset_revision.get(),
        key="provenance-revision-export",
    )


def _replay(
    ctx: DashboardContext, obs: list[dict], prov_iso3: str, prov_indicator: str
) -> None:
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
            value=datetime.now(UTC).date(),
            key="replay-cutoff",
            help=(
                "Only observations with a CONFIRMED public release on or "
                "before this UTC day are available. Unverifiable rows are "
                "excluded and reported."
            ),
        )
        if replay_cutoff is None:
            st.info("Select a historical cutoff to run the replay.")
            return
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
    cutoff_label = replay_cutoff.isoformat() if replay_cutoff is not None else "latest"
    replay_title = wrap_title(
        "Historical replay — "
        f"{display_name(prov_indicator, ctx.indicator_by_id.get(prov_indicator, {}).get('name', prov_indicator))}"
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
            display_mode=ctx.display_mode,
        ),
        width="stretch",
        key="provenance-replay-chart",
    )
    st.download_button(
        "Download replay CSV",
        data=replay_export_csv(result),
        file_name=f"macropulse-replay-{prov_indicator}-{prov_iso3}.csv",
        mime="text/csv",
        disabled=not dataset_revision.get(),
        key="provenance-replay-export",
    )


def _archive(obs: list[dict], prov_iso3: str, prov_indicator: str) -> None:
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
        value=datetime.now(UTC).date(),
        key="provenance-archive-cutoff",
        help=(
            "The latest STORED vintage at or before this UTC day (ALFRED "
            "archive visibility). This is an archive view, NOT confirmed "
            "public availability - official replay above selects by "
            "confirmed public release."
        ),
    )
    if archive_cutoff is None:
        st.info("Select an archive cutoff to view stored vintages.")
    else:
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


def _database_diagnostics() -> None:
    with st.expander("Database sentinel"):
        st.caption(
            "This checks the dashboard process's database configuration. "
            "A separately hosted query service may use another database."
        )
        if st.button("Check configured database", key="database-sentinel-check"):
            try:
                from macropulse.ops.db_sentinel import configured_sentinel

                st.json(configured_sentinel())
            except Exception as exc:  # noqa: BLE001 - optional diagnostic, never expose credentials
                st.info(f"Database sentinel unavailable ({type(exc).__name__}).")
