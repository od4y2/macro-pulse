"""Single-country observations, quality, coverage and methodology."""

from __future__ import annotations

from datetime import date

import streamlit as st

from macropulse.case_study.macro_episodes import MACRO_EPISODES
from macropulse.views.annotations import episode_captions, episodes_in_range
from macropulse.views.assembly import (
    chart_traces,
    country_view_rows,
    coverage_state,
    default_chart_range,
    grid_span,
)
from macropulse.views.charts import CONNECT_ALL_NOTE, line_chart
from macropulse.views.fetch import fetch_observations
from macropulse.views.labels import (
    chart_caption,
    coverage_caption,
    coverage_state_note,
    freshness_summary,
    missingness_note,
    survey_wave_note,
)
from macropulse.views.naming import display_name, unit_display, wrap_title
from macropulse.views.summary import SUMMARY_PREAMBLE, country_text_summary

from .columns import _COUNTRY_TABLE_COLUMNS, _FRESHNESS_COLUMNS, with_badges
from .context import DashboardContext
from .profile import render_country_profile


def render(ctx: DashboardContext) -> None:
    selected_iso3 = st.selectbox(
        "Country",
        list(ctx.country_labels),
        format_func=lambda iso3: f"{iso3} — {ctx.country_labels[iso3]}",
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
    render_country_profile(ctx, selected_iso3)
    selected_indicators = st.multiselect(
        "Indicators (one for the chart; several for the table)",
        list(ctx.option_labels),
        default=list(ctx.option_labels)[:1],
        format_func=ctx.option_labels.get,
        help=ctx.indicator_help,
    )
    if not selected_indicators:
        st.info("Select at least one indicator.")
    else:
        with st.spinner(f"Loading {selected_iso3}…"):
            obs = [
                o
                for o in fetch_observations(
                    ctx.api_url, None, selected_iso3, vintage_mode="latest"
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
            st.markdown(country_text_summary(obs, ctx.indicator_by_id))
            units = {o["unit"] for o in obs}
            if len(selected_indicators) == 1 and len(units) == 1:
                meta = ctx.indicator_by_id[selected_indicators[0]]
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
                        display_mode=ctx.display_mode,
                    ),
                    width="stretch",
                    # Stable identity (U02): an explicit key prevents a
                    # StreamlitDuplicateElementId crash when this figure is
                    # identical to the comparison chart (e.g. comparison
                    # narrowed to the same single country + indicator).
                    key="country-view-chart",
                )
                if ctx.display_mode == "connect_all":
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
                entry = ctx.catalog_by_id.get(selected_indicators[0])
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
                freshness_summary(obs, ctx.as_of),
                width="stretch",
                hide_index=True,
                column_config=_FRESHNESS_COLUMNS,
            )
            st.caption(
                "**Tables** latest vintage per period, exactly as served "
                "(no rounding).  \n"
                "**Missing** values are named with their reason - never "
                "imputed.  \n"
                f"**Freshness** computed against {ctx.as_of.isoformat()}."
            )
            with st.expander("Indicator methodology and limitations"):
                for indicator_id in selected_indicators:
                    entry = ctx.catalog_by_id.get(indicator_id)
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
