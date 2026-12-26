"""Country profile and same-basis comparison with a peer."""

from __future__ import annotations

import streamlit as st

from macropulse.briefing.prose import display_value
from macropulse.features import (
    CountryProfileAdapter,
    build_country_profile,
    build_peer_comparison,
)
from macropulse.views.charts import bar_chart
from macropulse.views.client import QueryServiceError
from macropulse.views.fetch import fetch_observations
from macropulse.views.naming import unit_display, wrap_title
from macropulse.views.sparkline import sparkline

from .context import DashboardContext, show_query_failure
from .state import open_comparison, select_profile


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
    st.metric(name, f"{display_value(row['latest_value'])} {unit_display(row['unit'])}")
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


def _render_profile_comparison(
    ctx: DashboardContext, economy: str, peer: str, indicator_id: str
) -> None:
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
                ctx.api_url, indicator_id, None, vintage_mode="latest"
            )
    except QueryServiceError as exc:
        show_query_failure(ctx.api_url, exc, f"{ns}-compare-retry")
        return
    result = build_peer_comparison(
        comp_obs,
        ctx.indicator_by_id,
        ctx.catalog_by_id,
        economy=economy,
        peer=peer,
        indicator_id=indicator_id,
        as_of=ctx.as_of,
    )
    with st.container(key=f"{ns}-comparison-result"):
        st.markdown(
            f"**{economy} — {ctx.country_labels.get(economy, economy)}** vs "
            f"**{peer} — {ctx.country_labels.get(peer, peer)}** · "
            f"{ctx.option_labels.get(indicator_id, indicator_id)}"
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


def render_country_profile(ctx: DashboardContext, economy: str) -> None:
    """U16.6 structured Country Profile for ONE economy (the shared boundary).

    Reuses the ONE cached country fetch (a cache hit with the detailed view below);
    the pure assembler shapes the dated snapshot / coverage / comparison envelope
    and this renders it thin (mirrors _render_research_case + the Overview cards).
    Changing country recomputes the whole profile atomically - no previous values
    under a new name. Missing / stale / unavailable are named, never imputed; the
    sections share no single reference date (each indicator carries its own latest).
    """
    ns = "country-profile"
    select_profile(st.session_state, economy)
    try:
        with st.spinner(f"Loading {economy} profile…"):
            obs = fetch_observations(ctx.api_url, None, economy, vintage_mode="latest")
    except QueryServiceError as exc:
        show_query_failure(ctx.api_url, exc, f"{ns}-retry")
        return

    adapter = CountryProfileAdapter()
    peer_options = [c for c in ctx.country_labels if c != economy]
    peer_key = f"{ns}-peer"
    if st.session_state.get(peer_key) not in peer_options:
        st.session_state[peer_key] = peer_options[0] if peer_options else None
    # Only REGISTERED comparable indicators are offered: the query service may
    # serve a subset of the catalog, so intersect the adapter's supported pool
    # with the served option_labels (format_func then never yields a None label).
    compare_pool = [
        i for i in adapter.comparable_indicators(economy) if i in ctx.option_labels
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
        ctx.indicator_by_id,
        ctx.catalog_by_id,
        economy=economy,
        as_of=ctx.as_of,
        data_version=ctx.data_version,
    )
    p = result.parameters
    st.markdown(f"#### {economy} — {ctx.country_labels.get(economy, economy)}")
    st.caption(
        f"Dated snapshot as of {ctx.as_of.isoformat()} · data version {ctx.data_version} · "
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
                entry = ctx.catalog_by_id.get(indicator_id)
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
            format_func=lambda iso3: f"{iso3} — {ctx.country_labels[iso3]}",
        )
        compare_sel = st.selectbox(
            "Compare indicator",
            compare_pool,
            key=compare_key,
            format_func=ctx.option_labels.get,
            help=ctx.indicator_help,
        )
        if st.button("Open comparison", key=f"{ns}-compare", type="primary"):
            # Handoff to the full Comparison tab (sanctioned pre-seed pattern: the
            # Country tab renders first, so assigning these widget keys before the
            # Comparison widgets instantiate is legal). st.tabs cannot be switched
            # programmatically (DESIGN.md), so the same-basis result ALSO renders
            # inline below; the Comparison tab is consistent when opened manually.
            open_comparison(st.session_state, economy, peer_sel, compare_sel)
            st.rerun()
        if st.session_state.get(f"{ns}-compare-active"):
            _render_profile_comparison(ctx, economy, peer_sel, compare_sel)
