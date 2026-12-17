"""Country page renderer (R06 decomposition).

The page body migrated verbatim from app/dashboard.py. Shared context
is passed explicitly as keyword dependencies (names mirror the entry
globals they bind); no reverse import of the entry, no god-context.
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from macropulse.briefing.prose import display_value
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
    CountryProfileAdapter,
    build_country_profile,
    build_peer_comparison,
)
from macropulse.ui.renderers import (
    _COUNTRY_TABLE_COLUMNS,
    _FRESHNESS_COLUMNS,
    _render_query_failure,
    with_badges,
)
from macropulse.views.annotations import (
    episode_captions,
    episodes_in_range,
)
from macropulse.views.assembly import (
    chart_traces,
    country_view_rows,
    coverage_state,
    default_chart_range,
    grid_span,
)
from macropulse.views.charts import (
    CONNECT_ALL_NOTE,
    bar_chart,
    line_chart,
)
from macropulse.views.client import (
    QueryServiceError,
)
from macropulse.views.fetch import (
    DATA_VERSION,
    fetch_observations,
)
from macropulse.views.labels import (
    chart_caption,
    coverage_caption,
    coverage_state_note,
    freshness_summary,
    missingness_note,
    survey_wave_note,
)
from macropulse.views.naming import (
    display_name,
    unit_display,
    wrap_title,
)
from macropulse.views.sparkline import sparkline
from macropulse.views.summary import (
    SUMMARY_PREAMBLE,
    country_text_summary,
)


def render_country(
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
    def _render_profile_card(row: dict) -> None:
        """One snapshot indicator card: raw latest value + unit, comparable change,
        freshness flag, survey note, a TEXT sparkline (gaps stay gaps) and the source
        link. Missing / unavailable name their reason - never a fabricated figure.
        Display rounding only (display_value); the table below carries full precision.
        """
        name = row["name"]
        if row["status"] in ("missing", "unavailable"):
            st.metric(name, "Missing" if row["status"] == "missing" else "Unavailable")
            st.caption(row["reason"])
            return
        st.metric(
            name, f"{display_value(row['latest_value'])} {unit_display(row['unit'])}"
        )
        change = row["change"]
        if change is not None:
            basis = "prior wave" if change["basis"] == "wave" else "prior period"
            st.caption(
                f"{row['latest_period']} · {change['display']} vs {change['prior_period']} "
                f"({change['direction']}, {basis})"
            )
        else:
            st.caption(f"{row['latest_period']} · {row['change_reason']}")
        if row["status"] == "stale":
            st.caption(f"Stale — {row['reason']}")
        if row["survey_note"]:
            st.caption(row["survey_note"])
        # Decorative TEXT trajectory over the last served periods (no extra Plotly
        # figure); a NULL gap renders a middle-dot marker, never interpolated.
        spark = sparkline([v["value"] for v in row["recent_values"]], width=14)
        foot = st.columns(2)
        with foot[0]:
            if spark:
                st.caption(spark)
        with foot[1]:
            if row["source_url"]:
                st.markdown(f"[{row['source']}]({row['source_url']})")
            else:
                st.caption(row["source"])

    def _render_profile_comparison(economy: str, peer: str, indicator_id: str) -> None:
        """Render ONE same-basis peer comparison inline (the pure builder's envelope).

        Drawn at ONE common date only (never a ranking on different dates); a
        cross-currency level / mixed units / no common period / self-peer is refused
        with a named reason + a supported alternative (empty values, never fabricated).
        Stable per-country colors ride bar_chart's entity palette; text labels carry
        ISO3 + name. The "Open comparison" handoff pre-seeds the full Comparison tab
        (incl. the indexed path for constant-LCU GDP) for the interactive view.

        Bounded query: the comparison needs BOTH economies' rows, so it fetches the
        ONE indicator across all countries - the SAME cached call the Comparison tab
        uses (a cache hit when that tab already fetched it), only when active. The
        single-economy profile fetch cannot drive a peer comparison.
        """
        ns = "country-profile"
        try:
            with st.spinner(f"Loading {indicator_id} comparison…"):
                comp_obs = fetch_observations(
                    API_URL,
                    indicator_id,
                    None,
                    vintage_mode="latest",
                    revision=DATASET_REVISION,
                )
        except QueryServiceError as exc:
            _render_query_failure(exc, f"{ns}-compare-retry", API_URL)
            return
        result = build_peer_comparison(
            comp_obs,
            indicator_by_id,
            catalog_by_id,
            economy=economy,
            peer=peer,
            indicator_id=indicator_id,
            as_of=as_of,
        )
        with st.container(key=f"{ns}-comparison-result"):
            st.markdown(
                f"**{economy} — {country_labels.get(economy, economy)}** vs "
                f"**{peer} — {country_labels.get(peer, peer)}** · "
                f"{option_labels.get(indicator_id, indicator_id)}"
            )
            # Component-free summary FIRST (survives a plotly.js bundle failure).
            st.caption(result.text_summary)
            if result.values:
                p = result.parameters
                common = p.get("common_period")
                basis = (
                    f"common annual mean {common} (12-month mean)"
                    if p.get("transform") == "annual_mean"
                    else f"common period {common}"
                )
                st.plotly_chart(
                    bar_chart(
                        result.values,
                        wrap_title(f"{economy} vs {peer} · {basis}"),
                        unit_display(result.values[0]["unit"]),
                        show_periods=False,
                    ),
                    width="stretch",
                    key=f"{ns}-comparison-chart",
                )
                st.caption(
                    f"Same basis for both economies at {common}; descriptive, not a "
                    "ranking or score of merit. Missing is named, never zero-filled."
                )
                for warning in result.warnings:
                    st.caption(warning)
            else:
                # Refused: no common period / cross-currency / mixed units / identity.
                # The reason + the supported alternative are named, never a figure.
                for warning in result.warnings:
                    st.info(warning)

    def _render_country_profile(economy: str) -> None:
        """U16.6 structured Country Profile for ONE economy (the shared boundary).

        Reuses the ONE cached country fetch (a cache hit with the detailed view below);
        the pure assembler shapes the dated snapshot / coverage / comparison envelope
        and this renders it thin (mirrors _render_research_case + the Overview cards).
        Changing country recomputes the whole profile atomically - no previous values
        under a new name. Missing / stale / unavailable are named, never imputed; the
        sections share no single reference date (each indicator carries its own latest).
        """
        ns = "country-profile"
        # Atomic country change: drop a stale peer comparison and a colliding peer so
        # no previous economy's comparison leaks under the new name (state isolation).
        last_key = f"{ns}-last-economy"
        if st.session_state.get(last_key) != economy:
            st.session_state[last_key] = economy
            st.session_state.pop(f"{ns}-compare-active", None)
            if st.session_state.get(f"{ns}-peer") == economy:
                st.session_state.pop(f"{ns}-peer", None)

        try:
            with st.spinner(f"Loading {economy} profile…"):
                obs = fetch_observations(
                    API_URL,
                    None,
                    economy,
                    vintage_mode="latest",
                    revision=DATASET_REVISION,
                )
        except QueryServiceError as exc:
            _render_query_failure(exc, f"{ns}-retry", API_URL)
            return

        adapter = CountryProfileAdapter()
        peer_options = [c for c in country_labels if c != economy]
        peer_key = f"{ns}-peer"
        if st.session_state.get(peer_key) not in peer_options:
            st.session_state[peer_key] = peer_options[0] if peer_options else None
        # Only REGISTERED comparable indicators are offered: the query service may
        # serve a subset of the catalog, so intersect the adapter's supported pool
        # with the served option_labels (format_func then never yields a None label).
        compare_pool = [
            i for i in adapter.comparable_indicators(economy) if i in option_labels
        ]
        compare_key = f"{ns}-compare-indicator"
        if st.session_state.get(compare_key) not in compare_pool:
            st.session_state[compare_key] = compare_pool[0] if compare_pool else None
        # The profile envelope is the single-economy snapshot + coverage (bounded
        # query). The peer comparison renders separately when active, fetching the
        # one indicator across countries - these single-economy rows cannot drive a
        # two-economy comparison (that would falsely report "no common period").
        result = build_country_profile(
            obs,
            indicator_by_id,
            catalog_by_id,
            economy=economy,
            as_of=as_of,
            data_version=DATA_VERSION,
        )
        p = result.parameters
        st.markdown(f"#### {economy} — {country_labels.get(economy, economy)}")
        st.caption(
            f"Dated snapshot as of {as_of.isoformat()} · data version {DATA_VERSION} · "
            f"{p['n_served']} indicators served, {p['n_unavailable']} missing/unavailable. "
            "Sections share no single reference date — each indicator carries its own "
            "latest observed period."
        )
        # Component-free fallback FIRST (the headline survives a rich-component
        # failure). The Country tab keeps exactly ONE standalone SUMMARY_PREAMBLE
        # caption — rendered by the preserved detailed view below (the app-wide
        # count-of-4 invariant); the profile reuses it rather than adding a second.
        st.markdown(result.text_summary)

        # --- dated snapshot by section (output / prices / labour / monetary / structural)
        snapshot = [r for r in result.values if "status" in r and "latest_value" in r]
        section_labels = {s.id: s.label for s in adapter.sections_for(economy)}
        by_section: dict[str, list] = {}
        for row in snapshot:
            by_section.setdefault(row["section"], []).append(row)
        with st.container(key=f"{ns}-snapshot"):
            for section_id, section_label in section_labels.items():
                rows = by_section.get(section_id, [])
                if not rows:
                    continue
                st.markdown(f"##### {section_label}")
                cols = st.columns(2)
                for i, row in enumerate(rows):
                    with cols[i % 2]:
                        _render_profile_card(row)

        # --- coverage panel (observed vs the two kinds of missing, per indicator) ---
        coverage = [r for r in result.values if "observed" in r and "status" not in r]
        with st.expander("Coverage — observed vs named gaps"):
            with st.container(key=f"{ns}-coverage"):
                st.dataframe(coverage, width="stretch", hide_index=True)
            st.caption(
                "**Observed** values served; **source_no_data** a confirmed provider "
                "gap (e.g. a non-survey year); **no_record** a retrieval gap. Missing "
                "is named, never imputed or zero-filled."
            )

        # --- definitions (catalog metadata for the supported indicators) -----------
        with st.expander("Definitions — indicator methodology and limitations"):
            for section in adapter.sections_for(economy):
                for indicator_id in section.indicator_ids:
                    entry = catalog_by_id.get(indicator_id)
                    if entry is None:
                        continue
                    st.markdown(f"**{entry.name}** [{entry.indicator_id}]")
                    st.markdown(
                        f"- unit: {entry.unit} · frequency: {entry.frequency} · "
                        f"seasonal adjustment: {entry.seasonal_adjustment}"
                    )
                    st.markdown(
                        f"- primary source: {entry.primary_source.system} "
                        f"`{entry.primary_source.code}` ({entry.primary_source.verified})"
                    )
                    st.markdown(f"- comparability: {entry.comparability_notes}")
                    st.markdown(f"- limitations: {entry.limitations}")

        # --- evidence (provenance: source link, served rows, latest vintage) -------
        with st.expander("Evidence — provenance per indicator"):
            with st.container(key=f"{ns}-evidence"):
                st.dataframe(result.provenance, width="stretch", hide_index=True)
            st.caption(
                "Every figure is latest-vintage, exactly as served, with its provider "
                "source and evidence label. No value is imputed; nothing is forecast."
            )

        # --- peer comparison: same indicator / economies / common period / basis ---
        st.markdown("##### Peer comparison")
        st.caption(
            "Compare this economy to a peer on ONE indicator at a common date (the "
            "same basis for both). Cross-currency GDP levels are never compared as "
            "size; no common period is explained, never fabricated."
        )
        if peer_options and compare_pool:
            peer_sel = st.selectbox(
                "Peer economy",
                peer_options,
                key=peer_key,
                format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
            )
            compare_sel = st.selectbox(
                "Compare indicator",
                compare_pool,
                key=compare_key,
                format_func=option_labels.get,
                help=INDICATOR_HELP,
            )
            if st.button("Open comparison", key=f"{ns}-compare", type="primary"):
                # Handoff to the full Comparison tab (sanctioned pre-seed pattern: the
                # Country tab renders first, so assigning these widget keys before the
                # Comparison widgets instantiate is legal). st.tabs cannot be switched
                # programmatically (DESIGN.md), so the same-basis result ALSO renders
                # inline below; the Comparison tab is consistent when opened manually.
                st.session_state["comparison-countries"] = [economy, peer_sel]
                st.session_state["comparison-indicator"] = compare_sel
                st.session_state[f"{ns}-compare-active"] = True
                st.rerun()
            if st.session_state.get(f"{ns}-compare-active"):
                _render_profile_comparison(economy, peer_sel, compare_sel)

    selected_iso3 = st.selectbox(
        "Country",
        list(country_labels),
        format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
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
    _render_country_profile(selected_iso3)
    selected_indicators = st.multiselect(
        "Indicators (one for the chart; several for the table)",
        list(option_labels),
        default=list(option_labels)[:1],
        format_func=option_labels.get,
        help=INDICATOR_HELP,
    )
    if not selected_indicators:
        st.info("Select at least one indicator.")
    else:
        with st.spinner(f"Loading {selected_iso3}…"):
            obs = [
                o
                for o in fetch_observations(
                    API_URL,
                    None,
                    selected_iso3,
                    vintage_mode="latest",
                    revision=DATASET_REVISION,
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
            st.markdown(country_text_summary(obs, indicator_by_id))
            units = {o["unit"] for o in obs}
            if len(selected_indicators) == 1 and len(units) == 1:
                meta = indicator_by_id[selected_indicators[0]]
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
                        display_mode=display_mode,
                    ),
                    width="stretch",
                    # Stable identity (U02): an explicit key prevents a
                    # StreamlitDuplicateElementId crash when this figure is
                    # identical to the comparison chart (e.g. comparison
                    # narrowed to the same single country + indicator).
                    key="country-view-chart",
                )
                if display_mode == "connect_all":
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
                entry = catalog_by_id.get(selected_indicators[0])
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
                freshness_summary(obs, as_of),
                width="stretch",
                hide_index=True,
                column_config=_FRESHNESS_COLUMNS,
            )
            st.caption(
                "**Tables** latest vintage per period, exactly as served "
                "(no rounding).  \n"
                "**Missing** values are named with their reason - never "
                "imputed.  \n"
                f"**Freshness** computed against {as_of.isoformat()}."
            )
            with st.expander("Indicator methodology and limitations"):
                for indicator_id in selected_indicators:
                    entry = catalog_by_id.get(indicator_id)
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
