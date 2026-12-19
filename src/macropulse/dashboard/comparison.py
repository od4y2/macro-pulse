"""Cross-country selection, coverage, methodology and raw comparison tables."""

from __future__ import annotations

import streamlit as st

from macropulse.views.assembly import (
    comparison_matrix,
    comparison_presets,
    coverage_counts,
    covered_countries,
)
from macropulse.views.fetch import fetch_observations
from macropulse.views.gdp_levels import (
    GDP_INDICATOR_ID,
    GDP_RELATIVE_GROWTH_NOTE,
    gdp_level_coverage_rows,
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
    chart_caption,
    coverage_caption,
    empty_selection_message,
    freshness_summary,
    merge_freshness,
    missingness_note,
    survey_wave_note,
)
from macropulse.views.summary import empty_comparison_message

from .columns import _COMPARISON_FRESHNESS_COLUMNS, _matrix_columns
from .comparison_charts import render_chart
from .context import DashboardContext


def render(ctx: DashboardContext) -> None:
    # U16.6: stable key (init-once, NO default param) so the Country profile's
    # "Open comparison" handoff can pre-seed the SAME indicator before this
    # widget instantiates (the sanctioned comparison-countries pre-seed pattern
    # below). The default stays the first option, so existing behavior is
    # unchanged; the handoff assigns the key in the Country tab (which renders
    # first) then reruns, exactly like the preset row assigns comparison-countries.
    if "comparison-indicator" not in st.session_state:
        st.session_state["comparison-indicator"] = next(iter(ctx.option_labels))
    comparison_indicator = st.selectbox(
        "Indicator",
        list(ctx.option_labels),
        key="comparison-indicator",
        format_func=ctx.option_labels.get,
        help=ctx.indicator_help,
    )
    # U05 step 2: fetch ALL latest-vintage observations for the indicator
    # BEFORE the country widgets - coverage drives the default selection.
    # This is the existing cached fetch; neither the chart view nor the
    # latest-available flag is a cache-key dimension, so switching views
    # costs ZERO extra API requests. Spinner kept; failure behavior unchanged.
    with st.spinner("Loading comparison…"):
        all_obs = fetch_observations(
            ctx.api_url, comparison_indicator, None, vintage_mode="latest"
        )
    covered = covered_countries(all_obs, list(ctx.country_labels))
    presets = comparison_presets(covered, list(ctx.country_labels))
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
            covered[:3] or list(ctx.country_labels)[:3]
        )
    comparison_countries = st.multiselect(
        "Countries",
        list(ctx.country_labels),
        key="comparison-countries",
        format_func=lambda iso3: f"{iso3} — {ctx.country_labels[iso3]}",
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
            format_func=lambda iso3: f"{iso3} — {ctx.country_labels[iso3]}",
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
            render_chart(
                ctx, obs, comparison_countries, comparison_indicator, comparison_focus
            )
            _tables(ctx, obs, comparison_countries, comparison_indicator, covered)


def _tables(
    ctx: DashboardContext,
    obs: list[dict],
    comparison_countries: list[str],
    comparison_indicator: str,
    covered: list[str],
) -> None:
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
    entry = ctx.catalog_by_id.get(comparison_indicator)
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
        for f in freshness_summary(obs, ctx.as_of)
        if f["indicator_id"] == comparison_indicator
    ]
    st.dataframe(
        merge_freshness(coverage_counts(obs, comparison_countries), freshness_rows),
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
                        "Source-verified": ("yes" if r["source_verified"] else "no"),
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
        f"**Freshness** computed against {ctx.as_of.isoformat()}."
    )
