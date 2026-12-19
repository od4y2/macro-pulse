"""A predeclared US Phillips split, with a separate five-year stress check."""

from __future__ import annotations

from dataclasses import asdict, replace

import streamlit as st

from macropulse.analysis.inference import infer
from macropulse.analysis.lag_comparison import inference_record
from macropulse.analysis.research import canonical_json, compute_pair_research
from macropulse.features.stability import FEATURE_ID, eligible, research_tools
from macropulse.views.charts import rolling_stability_chart

from .context import note_export_revision


def _rolling_panel(rows):
    options = [r["end"] for r in rows][::-1]
    if st.session_state.get("stability-end") not in options:
        st.session_state["stability-end"] = options[0]
    year = st.selectbox("Inspect a window ending in", options, key="stability-end")
    r = next(w for w in rows if w["end"] == year)
    label = f"{r['start']}–{year} · n={r['n']}"
    if r["status"] == "ok":
        st.markdown(
            f"**{label}** · Slope {r['slope']:+.5g} · 95% HAC interval [{r['ci_low']:+.5g}, {r['ci_high']:+.5g}]"
        )
    else:
        st.caption(f"{label} · No estimate · {r['status']}")
    if any(w["status"] == "ok" for w in rows):
        st.plotly_chart(
            rolling_stability_chart(rows, year), width="stretch", key="stability-chart"
        )
        st.caption(
            "Dots show slopes. The shaded band is a 95% HAC interval. The dotted vertical marks your selected window. Blank spans lack ten valid years or an estimable fit."
        )
    with st.expander("Dates, estimates and reasons for gaps"):
        st.dataframe(rows, hide_index=True, width="stretch")


def _p(value):
    return "below 0.0001" if value < 0.0001 else f"= {value:.4f}"


def _split_panel(s):
    st.markdown("##### Before 2008 vs 2008 onward")
    st.caption(
        f"Coverage · {s['n_before']} earlier pairs and {s['n_after']} later pairs · At least five pairs in each group."
    )
    if s["status"] != "ok":
        st.info(
            f"Descriptive only · {s['status']}. A short span cannot establish a break."
        )
        return
    st.markdown(
        f"**Earlier slope {s['before_slope']:+.5g}**　→　**Later slope {s['after_slope']:+.5g}**"
    )
    st.markdown(
        f"**1 · Joint change**　Chow F(2, {s['df_den']}) = {s['chow_f']:.5g} · p {_p(s['chow_p'])}"
    )
    st.caption(
        f"Tests intercept and slope together. Restricted RSS {s['rss_restricted']:.6g}, unrestricted RSS {s['rss_unrestricted']:.6g}. Classical F calibration assumes independent errors of equal variance. Serial dependence can distort this p-value."
    )
    st.markdown(
        f"**2 · Slope change alone**　{s['interaction']:+.5g} · 95% HAC interval [{s['ci_low']:+.5g}, {s['ci_high']:+.5g}] · p {_p(s['interaction_p'])}"
    )
    st.caption(
        f"Post-period interaction with its own intercept shift. Bartlett HAC bandwidth {s['bandwidth']}, SE {s['interaction_se']:.5g}, approximate t reference ({s['df_den']} df)."
    )
    joint = "reject" if s["chow_p"] < 0.05 else "do not reject"
    slope = "reject" if s["interaction_p"] < 0.05 else "do not reject"
    st.write(
        f"At 5% we {joint} joint stability. For the slope alone we {slope} a constant slope. These are separate tests without multiplicity correction. Failure to reject does not establish stability. The fixed split cannot identify a cause."
    )


def render_stability(run, x_rows, y_rows, revision, code_sha):
    if not eligible(run.sample):
        return
    desc = research_tools().get(FEATURE_ID)
    if not st.checkbox(desc.nav_label, key="stability-enable"):
        return
    with st.container(key="stability-panel", border=True):
        st.markdown("#### Did the US Phillips relationship change around 2008?")
        st.caption(
            "Annual unemployment and CPI inflation, in percentage points per point of unemployment. Lag 0 · latest vintages · no gap filling."
        )
        short = st.radio(
            "Study period",
            ["Current selection", "2020–2024 only"],
            horizontal=True,
            key="stability-period",
        ).startswith("2020")
        if short:
            years = run.sample.date_range or ("2020-01-01", "2024-12-31")
            span = (max("2020-01-01", years[0]), min("2024-12-31", years[1]))
            if span[0] > span[1]:
                st.info("No overlap with 2020–2024. Reset the Y date range to recover.")
                return
            run = compute_pair_research(
                replace(run.request, date_range=span), x_rows, y_rows
            )
        sample = run.sample
        result = desc.loader([asdict(p) for p in sample.points], run=run)
        if result.parameters["exploratory"]:
            st.caption(
                "Exploratory date range. The primary specification uses all available pairs."
            )
        st.write(result.text_summary)
        _split_panel(result.parameters["split"])
        descriptive = short or len(sample.points) < 10
        if descriptive:
            st.dataframe(
                [
                    {
                        "Year": p.y_period[:4],
                        "Unemployment (%)": p.x_value,
                        "CPI inflation (%)": p.y_value,
                    }
                    for p in sample.points
                ],
                hide_index=True,
                width="stretch",
            )
        elif result.values:
            _rolling_panel(result.values)
        st.caption(result.warnings[0])
        doc = inference_record(
            run, infer(sample, covariance="hac", fit=run.fit), revision, code_sha
        )
        if descriptive:
            # A short subset provides context only, never an inferential export.
            doc.pop("fit")
            doc.pop("inference")
        payload = {
            "version": "stability-v1",
            "sample": doc,
            "specification": result.parameters,
            "windows": result.values,
            "warnings": result.warnings,
        }
        note_export_revision("stability-export", revision)
        st.download_button(
            "Download rolling and split study (JSON)",
            canonical_json(payload),
            disabled=not revision,
            file_name="macropulse-stability.json",
            mime="application/json",
            key="stability-export",
            on_click="ignore",
        )
