"""Overview cards, historical trends, releases and briefing preview."""

from __future__ import annotations

import streamlit as st

from macropulse.features import build_default_registry, build_latest_updates
from macropulse.views.assembly import heatmap_matrix
from macropulse.views.briefing_view import (
    briefing_fingerprint,
    briefing_is_stale,
    briefing_preview,
)
from macropulse.views.charts import heatmap_chart
from macropulse.views.client import QueryServiceError
from macropulse.views.fetch import fetch_observations
from macropulse.views.header import overview_status_line
from macropulse.views.labels import (
    BRIEFING_PREVIEW_NOTE,
    BRIEFING_STALE_NOTE,
    HEATMAP_ENCODING_NOTE,
    coverage_caption,
    latest_releases_caption,
)
from macropulse.views.naming import unit_display, wrap_title
from macropulse.views.replay import latest_releases_rows
from macropulse.views.summary import (
    SUMMARY_PREAMBLE,
    failure_recovery_message,
    latest_releases_text_summary,
)

from .cases import render_cases
from .columns import _LATEST_RELEASES_COLUMNS
from .context import DashboardContext
from .overview_focus import render_focus

FEATURE_REGISTRY = build_default_registry()


def render(ctx: DashboardContext) -> None:
    # U16.3: compact header - the economy picker beside a concise freshness /
    # source status line (rendered after the fetch below). The verbose lead
    # paragraph moved into the "Methodology & reading guide" disclosure so the
    # four headline values + dates sit above the desktop fold.
    overview_countries = list(ctx.country_labels)
    with st.container(key="mp-snapshot", horizontal=True, vertical_alignment="center"):
        overview_iso3 = st.selectbox(
            "Economy",
            overview_countries,
            index=overview_countries.index("USA") if "USA" in overview_countries else 0,
            format_func=lambda iso3: f"{iso3} — {ctx.country_labels[iso3]}",
            key="overview-economy",
            label_visibility="collapsed",
            width=235,
        )
        status_col = st.container()
        summary = st.popover("Text summary", icon=":material/subject:")
    try:
        with st.spinner(f"Loading {overview_iso3}…"):
            overview_obs = fetch_observations(
                ctx.api_url, None, overview_iso3, vintage_mode="latest"
            )
    except QueryServiceError as exc:
        # U02 recovery pattern scoped to this tab: no st.stop, so the other
        # tabs still render against their own fetches.
        st.error("Query service problem — no overview is shown rather than inferred.")
        st.markdown(failure_recovery_message(ctx.api_url, exc))
        if st.button("Retry once", key="retry-overview"):
            st.rerun()
        overview_obs = None
    if overview_obs is not None:
        # U16.3: the Overview is driven by real served data through the shared
        # feature-registration boundary (the existing real adapter fetched the
        # rows above). The loader shapes them via the pinned pure assembler;
        # the envelope adds no new data logic.
        overview_result = FEATURE_REGISTRY.get("overview").loader(
            overview_obs,
            ctx.indicator_by_id,
            ctx.catalog_by_id,
            economy=overview_iso3,
            vintage_mode="latest",
            data_version=ctx.data_version,
        )
        cards = overview_result.values
        # U16.3 compact header status: served count, providers and freshness
        # cue (no raw field codes; reuses the pinned freshness convention).
        # Beside the picker on desktop; stacks below it on narrow phones.
        with status_col:
            st.caption(overview_status_line(cards, overview_obs, ctx.as_of))
        with summary:
            st.caption(SUMMARY_PREAMBLE)
            st.markdown(overview_result.text_summary)
        with st.container(key="mp-overview"):
            render_focus(cards, overview_obs, overview_iso3, ctx.display_mode)
        _reading_guide()
        _render_heatmaps(
            cards=cards, overview_iso3=overview_iso3, overview_obs=overview_obs
        )
        _render_updates(ctx, overview_obs)
        _render_preview(ctx, overview_iso3)
        render_cases(ctx)

        st.markdown(
            "**Where to go next**  \n"
            "- **Explore** — *Country view*: the full table, freshness and "
            "methodology for this economy; *Comparison view*: one indicator "
            "across economies.  \n"
            "- **Research** — *Provenance view*: the vintage chain behind any "
            "series.  \n"
            "- **Briefing** — *AI briefing* tab: choose this economy and press "
            "**Generate briefing**. This view only displays saved results.  \n"
            "- **Methodology** — the *Labels legend* above the tabs and each "
            "view's *Indicator methodology and limitations* expander."
        )
        # U16.3: the duplicate "use the tab bar" navigation sentence was removed;
        # the "Where to go next" path above is the one clear route into
        # Comparison / Research (the pinned group map above the tabs is the
        # compact index). No fake buttons - Streamlit tabs are clicked.


def _render_heatmaps(
    *, cards: list[dict], overview_iso3: str, overview_obs: list[dict]
) -> None:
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
                    o for o in overview_obs if o["indicator_id"] == card["indicator_id"]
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


def _reading_guide() -> None:
    with st.expander("Methodology & reading guide"):
        st.caption(
            "Select an indicator title to move it into focus. The initial view "
            "uses the first comparable indicator in dashboard order. Each window "
            "ends at the last observation for that series. See Card details for "
            "sources and the dates behind shaded event bands."
        )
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


def _render_updates(ctx: DashboardContext, overview_obs: list[dict]) -> None:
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
    release_rows = latest_releases_rows(overview_obs, ctx.indicator_by_id)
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
        overview_obs, ctx.indicator_by_id, ctx.catalog_by_id, limit=8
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
            "Latest value": u["value"],
            "Revision": u["revision_display"] or "—",
            "Stored vintage": u["stored_vintage"],
            "Confirmed publication": (
                u["confirmed_publication"] or "unavailable (no confirmed release date)"
            ),
            "Public availability": u["public_availability"],
            "Source": u["source"],
            "Evidence path": u["evidence_path"],
        }
        for u in updates.values
    ]
    with st.container(key="overview-latest-updates"):
        st.dataframe(
            update_rows,
            width="stretch",
            hide_index=True,
            placeholder="missing",
            column_config={
                "Latest value": st.column_config.NumberColumn(format="plain")
            },
        )
    st.caption(
        "**Latest updates** shows each series' most recent change over the "
        "already-loaded Overview data (no extra request). A **stored update** "
        "is ingestion only, never a confirmed publication; a **confirmed "
        "release** requires a release date distinct from retrieval. Missing "
        "values are named, never zero-filled; each row links to its evidence."
    )


def _render_preview(ctx: DashboardContext, overview_iso3: str) -> None:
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
            overview_iso3,
            ctx.as_of.isoformat() if ctx.as_of else None,
            ctx.data_version,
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
