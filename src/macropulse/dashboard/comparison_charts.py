"""Comparison chart controls, text fallback and rendering by chart type."""

from __future__ import annotations

from datetime import date

import streamlit as st

from macropulse.case_study.macro_episodes import MACRO_EPISODES
from macropulse.views.annotations import episode_captions, episodes_in_range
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
    chart_traces,
    common_period_bars,
    coverage_state,
    default_chart_range,
    grid_span,
    heatmap_matrix,
    latest_available_bars,
    latest_common_period,
)
from macropulse.views.charts import (
    COMPARISON_VIEW_LABELS,
    CONNECT_ALL_NOTE,
    bar_chart,
    comparison_view_for_label,
    heatmap_chart,
    line_chart,
)
from macropulse.views.fetch import dataset_revision
from macropulse.views.indexing import (
    base_values,
    eligible_common_bases,
    index_eligibility,
    indexed_chart_traces,
    indexed_export_csv,
    indexed_matrix_rows,
    indexed_series,
)
from macropulse.views.labels import (
    HEATMAP_ENCODING_NOTE,
    INDEX_FORMULA_NOTE,
    LATEST_AVAILABLE_NOTE,
    VALUE_MODE_LABELS,
    common_period_caption,
    coverage_state_note,
    index_exclusion_message,
    indexed_base_caption,
    mixed_units_message,
    no_eligible_base_message,
    value_mode_for_label,
)
from macropulse.views.naming import display_name, unit_display, wrap_title
from macropulse.views.pairing import indicator_frequency
from macropulse.views.summary import (
    SUMMARY_PREAMBLE,
    bar_text_summary,
    comparison_text_summary,
    heatmap_text_summary,
    indexed_text_summary,
    no_common_period_message,
)

from .columns import _matrix_columns
from .context import DashboardContext


def render_chart(
    ctx: DashboardContext,
    obs: list[dict],
    comparison_countries: list[str],
    comparison_indicator: str,
    comparison_focus: str,
) -> None:
    meta = ctx.indicator_by_id.get(comparison_indicator, {})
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
            index_info = index_exclusion_message(comparison_indicator, elig["reason"])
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
                    "base_values": base_values(obs, comparison_countries, index_base),
                    "series": indexed_series(obs, comparison_countries, index_base),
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
                comparison_text_summary(obs, comparison_countries, ctx.indicator_by_id)
            )
    elif view == "common_period_bar":
        if bar_mode == "annual":
            st.markdown(annual_bar_text_summary(entries, indicator_name, annual_year))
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
        _line(
            ctx,
            obs,
            comparison_countries,
            comparison_indicator,
            comparison_focus,
            indicator_name,
            x_range,
            indexed_state,
            index_info,
        )
    elif view == "common_period_bar":
        _bars(
            obs,
            comparison_countries,
            indicator_name,
            entries,
            bar_mode,
            bar_period,
            annual_year,
        )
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
        st.caption("The matrix table below is the text equivalent of the heatmap.")
        if matrix["periods"]:
            st.caption(
                f"Grid span: {matrix['periods'][0]} to "
                f"{matrix['periods'][-1]} ({len(matrix['periods'])} "
                "served periods, including missing cells)."
            )


def _line(
    ctx: DashboardContext,
    obs: list[dict],
    comparison_countries: list[str],
    comparison_indicator: str,
    comparison_focus: str,
    indicator_name: str,
    x_range: tuple | None,
    indexed_state: dict | None,
    index_info: str | None,
) -> None:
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
                wrap_title(indicator_name) + f" · indexed (base {base_period} = 100)"
            )
            yaxis_title = f"Index ({base_period} = 100)"
            st.caption(indexed_base_caption(base_period, indexed_state["base_values"]))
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
                    display_mode=ctx.display_mode,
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
            if ctx.display_mode == "connect_all":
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
            st.download_button(
                f"Download indexed CSV (base {ib})",
                data=indexed_export_csv(
                    obs, comparison_countries, ib, comparison_indicator
                ),
                file_name=(f"macropulse-indexed-{comparison_indicator}-base-{ib}.csv"),
                mime="text/csv",
                disabled=not dataset_revision.get(),
                key="comparison-indexed-export",
            )


def _bars(
    obs: list[dict],
    comparison_countries: list[str],
    indicator_name: str,
    entries: list[dict],
    bar_mode: str,
    bar_period: str | None,
    annual_year: int | None,
) -> None:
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
                    wrap_title(indicator_name) + " · latest available per country",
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
                wrap_title(indicator_name) + f" · common period {bar_period}",
                unit_display(entries[0]["unit"]),
                show_periods=False,
            ),
            width="stretch",
            key="comparison-bar-chart",
        )
        st.caption(common_period_caption(bar_period))
