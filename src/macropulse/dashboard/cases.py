"""Research questions and the active inline case on Overview."""

from __future__ import annotations

from datetime import UTC, datetime

import streamlit as st

from macropulse.analysis.research import PairResearch
from macropulse.features import ResearchCaseDescriptor, build_default_case_registry
from macropulse.features.research_cases import CaseResult
from macropulse.views.charts import add_fit_line, line_chart, scatter_chart
from macropulse.views.client import QueryServiceError
from macropulse.views.fetch import fetch_observations
from macropulse.views.gdp_levels import GDP_RELATIVE_GROWTH_NOTE
from macropulse.views.indexing import (
    base_values,
    eligible_common_bases,
    indexed_chart_traces,
)
from macropulse.views.labels import (
    ASSUMPTIONS_NOTE,
    CONFIRMED_RELEASE_NOTE,
    COVARIANCE_NOTE,
    INDEX_FORMULA_NOTE,
    LAG_NOTE,
    NO_CAUSAL_NOTE,
    REGRESSION_NOTE,
    REPLAY_NOTE,
    SAMPLE_POLICY_NOTE,
    THREE_POINT_NOTE,
    aggregation_note,
    empty_pair_message,
    fit_unavailable_message,
    indexed_base_caption,
    no_eligible_base_message,
    regression_caption,
    three_point_caption,
)
from macropulse.views.naming import display_name, unit_display, wrap_title
from macropulse.views.vintage_archive import vintage_marks

from .case_report import render_case_downloads
from .columns import _THREE_POINT_COLUMNS
from .context import DashboardContext, code_sha, show_query_failure

CASE_REGISTRY = build_default_case_registry()

_RESEARCH_CASES_INTRO = (
    "Reproducible economic questions on the current snapshot. Open one "
    "to see its configured result: sample period, countries, variables, lag, source "
    "and size stay visible. Controls stay editable; Reset restores the case default. "
    "Each result names one descriptive finding, a limitation and its evidence. "
    "Nothing is imputed; association is never causation."
)


def _render_research_case(ctx: DashboardContext, case_id: str) -> None:
    """Render one active research case inline: controls + result + chart.

    The pure descriptor builder shapes the finding / metadata / evidence envelope
    from the fetched rows; the chart reuses the same engine + charts.py helpers the
    existing tabs use. Only the active case fetches its declared series.
    """
    desc = CASE_REGISTRY.get(case_id)
    ns = desc.widget_namespace
    st.markdown(f"#### {desc.title}")
    st.caption(desc.question)
    if st.button("Close case", key=f"{ns}-close"):
        st.session_state.pop("research-case-active", None)
        st.rerun()

    if not desc.queries:
        st.info("No data adapter is configured for this research case.")
        return

    try:
        with st.spinner(f"Loading {desc.title}…"):
            rows = []
            for query in desc.queries:
                rows.extend(
                    fetch_observations(
                        ctx.api_url,
                        query.indicator_id,
                        query.country,
                        vintage_mode=query.vintage_mode,
                    )
                )
    except QueryServiceError as exc:
        show_query_failure(ctx.api_url, exc, f"{ns}-retry")
        return

    params = _controls(desc, rows)
    if params is None:
        return
    result = desc.builder(rows, ctx.indicator_by_id, params=params)
    head = result.values[0] if result.values else {}
    p = result.parameters
    countries = p.get("countries", [])
    st.caption(
        f"Sample: {p.get('sample_period', '—')} · "
        f"{', '.join(countries) if countries else '—'} · "
        f"{p.get('variables', '—')} · lag {p.get('lag', 0)} · "
        f"n={p.get('sample_size', 0)} · source {p.get('source', '—')}"
    )

    if isinstance(result, CaseResult) and result.computation is not None:
        _scatter(ctx, ns, result.computation)
    elif "indexed_paths" in desc.capabilities:
        _indexed(ctx, ns, rows, countries, params)
    elif "vintage_replay" in desc.capabilities and isinstance(result, CaseResult):
        _revision(ns, result)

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

    if isinstance(result, CaseResult) and ctx.client.revision:
        render_case_downloads(desc, result, ctx.client.revision, code_sha(), rows)


def _controls(desc: ResearchCaseDescriptor, rows: list[dict]) -> dict | None:
    ns = desc.widget_namespace
    params = dict(desc.default_params)
    reset_keys: list[str] = []
    if "scatter_fit" in desc.capabilities:
        lag_key = f"{ns}-lag"
        reset_keys.append(lag_key)
        if lag_key not in st.session_state:
            st.session_state[lag_key] = int(desc.default_params.get("lag_steps", 0))
        lag = st.number_input(
            "Lag k (frequency steps)", min_value=0, step=1, key=lag_key, help=LAG_NOTE
        )
        params["lag_steps"] = int(lag)
    elif "indexed_paths" in desc.capabilities:
        bases = eligible_common_bases(rows, params["country_order"])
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
    elif "vintage_replay" in desc.capabilities:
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
            st.session_state[cutoff_key] = datetime.now(UTC).date()
        cutoff = st.date_input(
            "Knowledge cutoff (UTC day, inclusive)",
            key=cutoff_key,
            help=(
                "What policymakers could have known at or before this UTC day. "
                "Inclusive; a release after the cutoff never appears (no look-ahead). "
                "Unknown release dates stay unknown - never inferred from ingestion."
            ),
        )
        params["cutoff"] = cutoff.isoformat() if cutoff is not None else None

    if st.button("Reset case defaults", key=f"{ns}-reset"):
        for k in reset_keys:
            st.session_state.pop(k, None)
        st.rerun()

    if "vintage_replay" in desc.capabilities and params.get("cutoff") is None:
        st.info("Select a knowledge cutoff or reset the case to continue.")
        return None
    return params


def _scatter(ctx: DashboardContext, ns: str, analysis: PairResearch) -> None:
    sample, fit = analysis.sample, analysis.fit
    x_ind, y_ind = sample.x_indicator, sample.y_indicator
    x_name = display_name(x_ind, ctx.indicator_by_id.get(x_ind, {}).get("name", x_ind))
    y_name = display_name(y_ind, ctx.indicator_by_id.get(y_ind, {}).get("name", y_ind))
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
    if fit.status != "ok":
        st.info(fit_unavailable_message(fit))
    if sample.aggregation is not None:
        st.caption(aggregation_note(sample.aggregation))
    st.caption(REGRESSION_NOTE)
    st.caption(COVARIANCE_NOTE)
    st.caption(ASSUMPTIONS_NOTE)
    st.caption(SAMPLE_POLICY_NOTE)
    st.caption(NO_CAUSAL_NOTE)


def _indexed(
    ctx: DashboardContext, ns: str, rows: list[dict], countries: list[str], params: dict
) -> None:
    bases = eligible_common_bases(rows, countries)
    base = params.get("base_period")
    if not bases or base is None:
        st.info(no_eligible_base_message(countries))
    else:
        traces = indexed_chart_traces(rows, countries, base)
        st.plotly_chart(
            line_chart(
                traces,
                wrap_title("US–China real GDP (constant local currency)"),
                f"Index ({base} = 100)",
                display_mode=ctx.display_mode,
                indexed_base=base,
            ),
            width="stretch",
            key=f"{ns}-chart",
        )
        st.caption(indexed_base_caption(base, base_values(rows, countries, base)))
        st.caption(GDP_RELATIVE_GROWTH_NOTE)
        st.caption(INDEX_FORMULA_NOTE)


def _revision(ns: str, result: CaseResult) -> None:
    head = result.values[0]
    cutoff_raw = head["cutoff"]
    period = head["period"]
    comparison = result.verified_comparison
    st.caption(THREE_POINT_NOTE)
    if comparison is not None:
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
    elif period:
        st.info(head["finding"])
    st.caption(f"Knowledge cutoff: {cutoff_raw} (inclusive, no look-ahead).")
    st.caption(CONFIRMED_RELEASE_NOTE)
    st.caption(REPLAY_NOTE)


def render_cases(ctx: DashboardContext) -> None:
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
        _render_research_case(ctx, active_case)
