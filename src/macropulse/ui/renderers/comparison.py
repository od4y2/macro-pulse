"""Comparison page renderer (R06 decomposition).

The page body migrated verbatim from app/dashboard.py. Shared context
is passed explicitly as keyword dependencies (names mirror the entry
globals they bind); no reverse import of the entry, no god-context.
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from macropulse.case_study.macro_episodes import MACRO_EPISODES

# R04 (A4 companion): the dashboard NEVER builds a UI database engine. The
# sanitized branch-identity diagnostic is SERVICE-SIDE and click-gated below
# (the query service exposes its own allowlisted identity + sentinel); the
# former direct make_engine()/build_sentinel() imports are removed.
# U16.3 foundation boundary: features register explicitly through a shared
# result + registry (pure import, no Streamlit). The Overview below is driven
# by real served data through this boundary; a second feature registers the
# same way without editing the macro calculation, navigation core or schema.
from macropulse.ui.renderers import (
    _CC,
    _COMPARISON_FRESHNESS_COLUMNS,
    _note_export_revision,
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
    chart_traces,
    common_period_bars,
    comparison_matrix,
    comparison_presets,
    coverage_counts,
    coverage_state,
    covered_countries,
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
from macropulse.views.fetch import (
    fetch_observations,
)
from macropulse.views.gdp_levels import (
    GDP_INDICATOR_ID,
    GDP_RELATIVE_GROWTH_NOTE,
    gdp_level_coverage_rows,
)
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
    HEATMAP_ENCODING_NOTE,
    INDEX_FORMULA_NOTE,
    LATEST_AVAILABLE_NOTE,
    VALUE_MODE_LABELS,
    chart_caption,
    common_period_caption,
    coverage_caption,
    coverage_state_note,
    empty_selection_message,
    freshness_summary,
    index_exclusion_message,
    indexed_base_caption,
    merge_freshness,
    missingness_note,
    mixed_units_message,
    no_eligible_base_message,
    survey_wave_note,
    value_mode_for_label,
)
from macropulse.views.naming import (
    display_name,
    unit_display,
    wrap_title,
)
from macropulse.views.pairing import (
    indicator_frequency,
)
from macropulse.views.summary import (
    SUMMARY_PREAMBLE,
    bar_text_summary,
    comparison_text_summary,
    empty_comparison_message,
    heatmap_text_summary,
    indexed_text_summary,
    no_common_period_message,
)


def _matrix_columns(countries: list[str]) -> dict:
    """Comparison-matrix columns: narrow period column plus one narrow
    value column per selected country (ISO3 headers already identify the
    entity; widths keep a 10-economy matrix from crowding)."""
    cols: dict = {"period": _CC.TextColumn("Period", width="small")}
    for iso3 in countries:
        cols[iso3] = _CC.TextColumn(iso3, width="small")
    return cols


def render_comparison(
    *,
    API_URL: str,
    DATASET_REVISION: str | None,
    as_of: date,
    display_mode: str,
    country_labels: dict[str, str],
    indicator_by_id: dict[str, dict],
    option_labels: dict[str, str],
    INDICATOR_HELP: str,
    catalog_by_id: dict,
) -> None:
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
                        _note_export_revision(
                            "comparison-indexed-export", DATASET_REVISION
                        )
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
