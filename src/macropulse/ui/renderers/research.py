"""Research page renderer (R06 decomposition).

The page body migrated verbatim from app/dashboard.py. Shared context
is passed explicitly as keyword dependencies (names mirror the entry
globals they bind); no reverse import of the entry, no god-context.
"""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from macropulse.analysis.research import (
    ResearchRequest,
    compute_pair_research,
)

# R04 (A4 companion): the dashboard NEVER builds a UI database engine. The
# sanitized branch-identity diagnostic is SERVICE-SIDE and click-gated below
# (the query service exposes its own allowlisted identity + sentinel); the
# former direct make_engine()/build_sentinel() imports are removed.
# U16.3 foundation boundary: features register explicitly through a shared
# result + registry (pure import, no Streamlit). The Overview below is driven
# by real served data through this boundary; a second feature registers the
# same way without editing the macro calculation, navigation core or schema.
from macropulse.ui.renderers import (
    _EXCLUSION_COLUMNS,
    _PAIR_TABLE_COLUMNS,
    _note_export_revision,
    _render_query_failure,
)
from macropulse.views.assembly import (
    _fmt_value,
)
from macropulse.views.charts import (
    add_fit_line,
    scatter_chart,
)
from macropulse.views.client import (
    QueryServiceError,
)
from macropulse.views.fetch import (
    fetch_observations,
)
from macropulse.views.labels import (
    ASSUMPTIONS_NOTE,
    COVARIANCE_NOTE,
    CROSS_SECTION_NOTE,
    LAG_NOTE,
    NO_CAUSAL_NOTE,
    PAIRING_NOTE,
    REGRESSION_NOTE,
    SAMPLE_POLICY_NOTE,
    WINDOW_NOTE,
    aggregation_note,
    empty_pair_message,
    fit_unavailable_message,
    frequency_incompatibility_message,
    pair_caption,
    regression_caption,
    window_caption,
    window_unavailable_message,
)
from macropulse.views.naming import (
    display_name,
    unit_display,
    wrap_title,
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
from macropulse.views.summary import (
    pair_text_summary,
    regression_text_summary,
    window_comparison_summary,
)

_RESEARCH_FULL_RANGE = "(full range)"


def render_research(
    *,
    API_URL: str,
    DATASET_REVISION: str | None,
    country_labels: dict[str, str],
    indicator_by_id: dict[str, dict],
    option_labels: dict[str, str],
    INDICATOR_HELP: str,
    code_sha_fn: Callable[[], str | None],
) -> None:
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
        _render_query_failure(exc, "retry-research", API_URL)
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
            _note_export_revision("research-lab-export", DATASET_REVISION)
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
            _note_export_revision("research-lab-regression-export", DATASET_REVISION)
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
            _note_export_revision("research-lab-manifest-export", DATASET_REVISION)
            st.download_button(
                "Download research manifest (JSON)",
                data=research_export_manifest(
                    sample,
                    fit,
                    window_fits,
                    snapshot=DATASET_REVISION,
                    code_sha=code_sha_fn(),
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
