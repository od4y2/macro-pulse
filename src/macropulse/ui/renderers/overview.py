"""Overview page renderer (R06 decomposition).

The page body migrated verbatim from app/dashboard.py. Shared context
is passed explicitly as keyword dependencies (names mirror the entry
globals they bind); no reverse import of the entry, no god-context.
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from macropulse.analysis.research import (
    request_from_preset,
    sample_identity,
)
from macropulse.case_study.macro_episodes import MACRO_EPISODES

# R04 (A4 companion): the dashboard NEVER builds a UI database engine. The
# sanitized branch-identity diagnostic is SERVICE-SIDE and click-gated below
# (the query service exposes its own allowlisted identity + sentinel); the
# former direct make_engine()/build_sentinel() imports are removed.
# U16.3 foundation boundary: features register explicitly through a shared
# result + registry (pure import, no Streamlit). The Overview below is driven
# by real served data through this boundary; a second feature registers the
# same way without editing the macro calculation, navigation core or schema.
from macropulse.features import (
    build_latest_updates,
)
from macropulse.features.registry import FeatureRegistry
from macropulse.features.research_cases import ResearchCaseRegistry
from macropulse.ui.renderers import (
    _LATEST_RELEASES_COLUMNS,
    _THREE_POINT_COLUMNS,
    _clear_read_cache,
    _render_query_failure,
)
from macropulse.ui.state import briefing_is_current
from macropulse.views.annotations import (
    episode_captions,
    episodes_in_range,
)
from macropulse.views.assembly import (
    chart_traces,
    heatmap_matrix,
)
from macropulse.views.briefing_view import briefing_preview
from macropulse.views.charts import (
    CONNECT_ALL_NOTE,
    add_fit_line,
    heatmap_chart,
    line_chart,
    scatter_chart,
)
from macropulse.views.client import (
    DatasetRevisionConflict,
    QueryServiceError,
)
from macropulse.views.fetch import (
    DATA_VERSION,
    fetch_observations,
)
from macropulse.views.gdp_levels import (
    GDP_INDICATOR_ID,
    GDP_RELATIVE_GROWTH_NOTE,
)
from macropulse.views.header import overview_status_line
from macropulse.views.indexing import (
    base_values,
    eligible_common_bases,
    indexed_chart_traces,
)
from macropulse.views.labels import (
    ASSUMPTIONS_NOTE,
    BRIEFING_PREVIEW_NOTE,
    BRIEFING_STALE_NOTE,
    CONFIRMED_RELEASE_NOTE,
    COVARIANCE_NOTE,
    HEATMAP_ENCODING_NOTE,
    INDEX_FORMULA_NOTE,
    LAG_NOTE,
    NO_CAUSAL_NOTE,
    REGRESSION_NOTE,
    REPLAY_NOTE,
    SAMPLE_POLICY_NOTE,
    THREE_POINT_NOTE,
    aggregation_note,
    coverage_caption,
    coverage_state_note,
    empty_pair_message,
    fit_unavailable_message,
    frequency_incompatibility_message,
    indexed_base_caption,
    latest_releases_caption,
    no_eligible_base_message,
    quality_badge,
    regression_caption,
    three_point_caption,
)
from macropulse.views.naming import (
    display_name,
    unit_display,
    wrap_title,
)
from macropulse.views.overview import (
    ten_year_range,
)
from macropulse.views.pairing import (
    indicator_frequency,
)
from macropulse.views.replay import (
    latest_releases_rows,
)
from macropulse.views.sparkline import sparkline
from macropulse.views.summary import (
    SUMMARY_PREAMBLE,
    failure_recovery_message,
    latest_releases_text_summary,
)
from macropulse.views.vintage_archive import (
    three_timepoints,
    vintage_marks,
)

_RESEARCH_CASES_INTRO = (
    "Four real, reproducible economic questions on the current snapshot. Open one "
    "to see its configured result: sample period, countries, variables, lag, source "
    "and size stay visible. Controls stay editable; Reset restores the case default. "
    "Each result names one descriptive finding, a limitation and its evidence. "
    "Nothing is imputed; association is never causation."
)
_CASE_GDP_COUNTRIES = ["USA", "CHN"]
_GDPC1_INDICATOR = "gdp_real_level_usa"


def render_overview(
    *,
    API_URL: str,
    DATASET_REVISION: str | None,
    as_of: date,
    display_mode: str,
    country_labels: dict[str, str],
    indicator_by_id: dict[str, dict],
    catalog_by_id: dict,
    FEATURE_REGISTRY: FeatureRegistry,
    CASE_REGISTRY: ResearchCaseRegistry,
) -> None:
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
            _render_query_failure(exc, f"{ns}-retry", API_URL)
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
                "Lag k (frequency steps)",
                min_value=0,
                step=1,
                key=lag_key,
                help=LAG_NOTE,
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
                    indexed_base_caption(
                        base, base_values(rows, _CASE_GDP_COUNTRIES, base)
                    )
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
            st.caption(
                f"Knowledge cutoff: {cutoff_raw or '—'} (inclusive, no look-ahead)."
            )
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
            # R06 §9.4: the SAME shared validity as the Briefing tab — binds
            # service identity + economy + as-of + data version + dataset revision
            # so a revision/service change hides the preview (stale caption)
            # instead of mixing old text into the new-snapshot Overview charts.
            if not briefing_is_current(
                briefing_result,
                api_url=API_URL,
                country_iso3=overview_iso3,
                as_of_iso=as_of.isoformat() if as_of else None,
                data_version=DATA_VERSION,
                revision=DATASET_REVISION,
            ):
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
