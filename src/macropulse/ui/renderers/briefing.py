"""Briefing page renderer (R06 decomposition).

The page body migrated verbatim from app/dashboard.py. Shared context
is passed explicitly as keyword dependencies (names mirror the entry
globals they bind); no reverse import of the entry, no god-context.
"""

from __future__ import annotations

import uuid
from datetime import date

import streamlit as st

from macropulse.briefing.prose import display_value

# R04 (A4 companion): the dashboard NEVER builds a UI database engine. The
# sanitized branch-identity diagnostic is SERVICE-SIDE and click-gated below
# (the query service exposes its own allowlisted identity + sentinel); the
# former direct make_engine()/build_sentinel() imports are removed.
# U16.3 foundation boundary: features register explicitly through a shared
# result + registry (pure import, no Streamlit). The Overview below is driven
# by real served data through this boundary; a second feature registers the
# same way without editing the macro calculation, navigation core or schema.
from macropulse.ui.renderers import (
    _BRIEFING_CLAIM_COLUMNS,
    _BRIEFING_CONFLICT_COLUMNS,
    _BRIEFING_METHOD_COLUMNS,
    _BRIEFING_THEME_COLUMNS,
)
from macropulse.ui.state import briefing_context_key, briefing_is_current
from macropulse.views import client as _views_client
from macropulse.views.assembly import (
    briefing_highlights,
    chart_traces,
)
from macropulse.views.briefing_view import (
    briefing_fingerprint,
    briefing_summary,
    briefing_themes,
    conflicting_signals,
    methodology_rows,
)
from macropulse.views.charts import (
    line_chart,
)
from macropulse.views.client import QueryServiceError
from macropulse.views.fetch import (
    DATA_VERSION,
    fetch_observations,
)
from macropulse.views.labels import (
    BRIEFING_CONFLICT_NOTE,
    BRIEFING_METHODOLOGY_NOTE,
    BRIEFING_STALE_NOTE,
    BRIEFING_THEMATIC_NOTE,
    quality_badge,
)
from macropulse.views.naming import (
    display_name,
    unit_display,
    wrap_title,
)
from macropulse.views.summary import (
    briefing_text_summary,
)


def render_briefing(
    *,
    API_URL: str,
    DATASET_REVISION: str | None,
    as_of: date,
    country_labels: dict[str, str],
    indicator_by_id: dict[str, dict],
) -> None:
    st.caption(
        "On demand, one country at a time.  \n"
        "**Data basis** validated observations (evidence: real) only.  \n"
        "**Checks** every claim is adjudicated against that data and "
        "screened for banned phrasing and fabricated numbers; each "
        "generation appends an audit run.  \n"
        "**If generation fails** the deterministic template document is "
        "served instead, with a warning naming the reason.  \n"
        "No forecasts, no causal claims, no investment advice."
    )
    briefing_iso3 = st.selectbox(
        "Country (briefing)",
        list(country_labels),
        # Default to the headline economy (USA) when registered, mirroring the
        # Overview, so a generated briefing matches the read-only Overview
        # preview by default; else the first registered economy.
        index=(list(country_labels).index("USA") if "USA" in country_labels else 0),
        format_func=lambda iso3: f"{iso3} — {country_labels[iso3]}",
        key="briefing-country",
    )
    # U11: the briefing context is the economy + the sidebar freshness as-of +
    # the data version. A stored briefing is stamped with this fingerprint at
    # generation time; any change invalidates it (no stale output is shown).
    as_of_iso = as_of.isoformat() if as_of else None
    if st.button("Generate briefing", type="primary"):
        # R03 (S1): mint ONE idempotency key per deliberate click, inside the
        # button branch only (never on rerender), so a repeated submit of the
        # same intent deduplicates server-side into one paid reservation. A
        # new click mints a new key (a new intent). No generation on rerender.
        idempotency_key = uuid.uuid4().hex
        try:
            with st.spinner("Generating briefing (LLM call may take a minute)..."):
                service = _views_client.QueryServiceClient(API_URL)
                generated = service.generate_briefing(
                    briefing_iso3, idempotency_key=idempotency_key
                )
            # The POST has no server pin. Bracket it with the dashboard's
            # initial read and this uncached check before publishing the result.
            if DATASET_REVISION is not None:
                try:
                    verified = (
                        service.dataset_revision()["revision"] == DATASET_REVISION
                    )
                except QueryServiceError:
                    verified = False
                if not verified:
                    st.session_state.pop("briefing_result", None)
                    st.warning(
                        "Briefing generated but withheld because the dataset changed "
                        "or its revision could not be verified. No automatic retry."
                    )
                    return
            # One explicit action -> one POST /briefing (never retried/cached).
            generated["context_fingerprint"] = briefing_fingerprint(
                briefing_iso3, as_of_iso, DATA_VERSION
            )
            # R06 §9.4: also bind the CLIENT-OBSERVED service identity + dataset
            # revision at generation. DATA_VERSION alone is a static schema label
            # and cannot distinguish snapshots; the generation API returns no
            # server-side snapshot, so this is a UI validity binding (not a claim
            # that server-side evidence is pinned). Shared with the Overview
            # preview through briefing_is_current; a revision/service change
            # isolates this text instead of mixing it into new charts.
            generated["ui_context_key"] = briefing_context_key(
                API_URL, briefing_iso3, as_of_iso, DATA_VERSION, DATASET_REVISION
            )
            st.session_state["briefing_result"] = generated
        except QueryServiceError as exc:
            st.error(f"Briefing generation failed: {exc}")

    result = st.session_state.get("briefing_result")
    if result is None:
        st.info(
            "No briefing generated yet. Choose a country and press "
            "**Generate briefing** - each press is one real generation "
            "(nothing here is cached or replayed)."
        )
    elif not briefing_is_current(
        result,
        api_url=API_URL,
        country_iso3=briefing_iso3,
        as_of_iso=as_of_iso,
        data_version=DATA_VERSION,
        revision=DATASET_REVISION,
    ):
        # U11 / R06 §9.4: invalidate output when its context changes - a different
        # economy / as-of / data version, OR a different dataset revision / service
        # (shared validity with the Overview preview). Nothing stale is shown and
        # no generation is triggered; the only paid action is an explicit press.
        st.warning(BRIEFING_STALE_NOTE)
    else:
        result_iso3 = result.get("country_iso3")
        claims = result.get("claims", [])
        if result.get("warning"):
            st.warning(f"Served by the deterministic fallback - {result['warning']}")

        # Latest-vintage rows for the briefing country (cached fetch, pure
        # shaping in the view helpers - no value computed/converted/zero-filled).
        try:
            tile_obs = fetch_observations(
                API_URL,
                None,
                result_iso3,
                vintage_mode="latest",
                revision=DATASET_REVISION,
            )
        except QueryServiceError as exc:
            tile_obs = []
            st.caption(f"Could not load observations for the briefing: {exc}")

        # U11: lead with the component-free thematic summary (U02 fallback FIRST),
        # built ONLY from observations cited by VALIDATED claims. The preamble is
        # added exactly once by briefing_text_summary; rendered as st.markdown
        # (NOT st.caption) so the count-of-4 SUMMARY_PREAMBLE invariant holds.
        sections = briefing_themes(tile_obs, claims, indicator_by_id)
        st.markdown(briefing_text_summary(sections, briefing_summary(sections, claims)))
        st.caption(BRIEFING_THEMATIC_NOTE)

        # Thematic evidence: period/source/vintage/calculation attached to each
        # presented observation (the reproduced arithmetic, exact Decimal).
        theme_rows = []
        for section in sections:
            for e in section["entries"]:
                calc = e["calculation"]
                theme_rows.append(
                    {
                        "theme": section["label"],
                        "indicator": e["title"],
                        "period": e["period"],
                        "value": e["value_display"],
                        "unit": e["unit_display"],
                        "vintage": e["vintage"],
                        "evidence": e["evidence_label"],
                        "quality": quality_badge(e["quality_grade"]),
                        "source": e["source_label"],
                        "source_url": e["source_url"],
                        "change": (
                            f"{calc['delta_display']} = {calc['formula']} "
                            f"({calc['direction']})"
                            if calc
                            else e["change_reason"]
                        ),
                    }
                )
        if theme_rows:
            st.subheader("Thematic evidence")
            st.dataframe(
                theme_rows,
                width="stretch",
                hide_index=True,
                column_config=_BRIEFING_THEME_COLUMNS,
                key="briefing-thematic-evidence",
            )

        # U11: conflicting signals - directions compared ONLY across compatible
        # windows (equal frequency, aligned consecutive periods); descriptive,
        # no causal claim. Incompatible windows are named, never compared.
        conflicts = conflicting_signals(tile_obs, claims, indicator_by_id)
        st.subheader("Conflicting signals")
        st.caption(BRIEFING_CONFLICT_NOTE)
        conflict_rows = [
            {
                "indicator_a": r["label_a"] or "-",
                "indicator_b": r["label_b"] or "-",
                "window": (
                    f"{r['prior_period']} -> {r['period']}"
                    if r["period"]
                    else "no compatible window"
                ),
                "direction_a": r["direction_a"] or "-",
                "direction_b": r["direction_b"] or "-",
                "status": r["status"],
                "note": r["note"],
            }
            for r in conflicts
        ]
        if conflict_rows:
            st.dataframe(
                conflict_rows,
                width="stretch",
                hide_index=True,
                column_config=_BRIEFING_CONFLICT_COLUMNS,
                key="briefing-conflicting-signals",
            )

        # Headline tiles + small multiples (the existing visuals), from the same
        # latest-vintage rows - no value is computed, converted, or zero-filled.
        highlights = briefing_highlights(tile_obs)
        if highlights:
            st.subheader("Headline figures")
            for row_start in range(0, len(highlights), 4):
                cols = st.columns(4)
                for col, h in zip(cols, highlights[row_start : row_start + 4]):
                    with col:
                        meta = indicator_by_id.get(h["indicator_id"])
                        st.metric(
                            display_name(
                                h["indicator_id"],
                                meta["name"] if meta else h["indicator_id"],
                            ),
                            f"{display_value(h['value'])} {unit_display(h['unit'])}",
                        )
                        # No st.metric delta: Streamlit draws an arrow glyph
                        # for ANY text delta, and a directionless "from 2.8"
                        # would wear an up-arrow. Direction (house wording),
                        # rounded prior, and prior period go in the caption.
                        if h["direction"] is not None:
                            st.caption(
                                f"{h['period']} · {h['direction']} from "
                                f"{display_value(h['prior_value'])} "
                                f"({h['prior_period']})"
                            )
                        else:
                            st.caption(f"{h['period']} · no consecutive prior period")
            st.caption(
                "**Values** tiles rounded for display (2 decimals); the "
                "observations behind them are latest-vintage, "
                "real-evidence, exactly as served.  \n"
                "**Priors** shown only when the two periods are exactly "
                "one frequency step apart - no comparison across gaps, "
                "matching the briefing's change-claim rule."
            )

            st.subheader("Indicator trends")
            chart_cols = st.columns(2)
            for i, h in enumerate(highlights):
                with chart_cols[i % 2]:
                    try:
                        obs_i = fetch_observations(
                            API_URL,
                            h["indicator_id"],
                            result_iso3,
                            vintage_mode="latest",
                            revision=DATASET_REVISION,
                        )
                    except QueryServiceError as exc:
                        st.caption(f"Trend unavailable for {h['indicator_id']}: {exc}")
                        continue
                    traces = chart_traces(obs_i, [result_iso3])
                    if traces:
                        meta = indicator_by_id.get(h["indicator_id"])
                        st.plotly_chart(
                            line_chart(
                                traces,
                                wrap_title(
                                    display_name(
                                        h["indicator_id"],
                                        meta["name"] if meta else h["indicator_id"],
                                    )
                                ),
                                unit_display(traces[0]["unit"]),
                                focus=result_iso3,
                            ),
                            width="stretch",
                            # Unique per indicator: a loop of plotly_chart
                            # elements with identical auto-generated IDs is a
                            # StreamlitDuplicateElementId error.
                            key=f"briefing-trend-{h['indicator_id']}",
                        )
            st.caption(
                "One chart per indicator: the full latest-vintage series for "
                "this country. Gaps stay gaps (never interpolated, never "
                "zero-filled); sparse survey series stay discrete points. "
                "Provenance on hover; documented episodes as neutral bands."
            )

        # U11: verification details live in an expandable methodology section -
        # the full auditable document, per-claim period/source/vintage/calculation,
        # every adjudicated claim (validated AND rejected), and the run identity.
        with st.expander("Methodology and verification"):
            st.caption(BRIEFING_METHODOLOGY_NOTE)
            st.markdown(result.get("prose", ""))
            st.caption(
                f"model: {result.get('model')} · prompt: "
                f"{result.get('prompt_version')} · status: {result.get('status')} "
                f"· run #{result.get('id')} · country: {result_iso3}"
            )
            st.dataframe(
                methodology_rows(claims, tile_obs),
                width="stretch",
                hide_index=True,
                column_config=_BRIEFING_METHOD_COLUMNS,
                key="briefing-methodology-rows",
            )
            st.caption(
                "Per-claim period, source, vintage and the reproduced calculation; "
                "a rejected claim is recorded with its honest status (the specific "
                "reason lives in the run audit, never invented here)."
            )
            st.dataframe(
                [
                    {
                        "claim_text": c["claim_text"],
                        "validated": c["validated"],
                        "evidence_refs": len(c.get("evidence_refs", [])),
                    }
                    for c in claims
                ],
                width="stretch",
                hide_index=True,
                column_config=_BRIEFING_CLAIM_COLUMNS,
            )
            st.caption(
                "Every candidate claim - passed and rejected - as persisted "
                "with the run; rejected text never reaches the document."
            )
