"""Interactive uncertainty and calendar-based lag sensitivity on the current sample."""

from __future__ import annotations

from dataclasses import replace
from html import escape

import streamlit as st

from macropulse.analysis.inference import infer
from macropulse.analysis.lag_comparison import (
    compare_lags,
    export_inference,
    inference_record,
)
from macropulse.analysis.research import compute_pair_research

from .context import note_export_revision


def _residuals(sample, fit):
    """Calendar position encodes time. Isolated stems never connect across missing periods."""
    from datetime import date

    dates = [date.fromisoformat(p.y_period).toordinal() for p in sample.points]
    extent = max(abs(r) for r in fit.residuals)
    if not extent or dates[0] == dates[-1]:
        return
    stems = []
    for t, p, r in zip(dates, sample.points, fit.residuals, strict=True):
        x = 22 + 696 * (t - dates[0]) / (dates[-1] - dates[0])
        y = 75 - 64 * r / extent
        color = "#087569" if r >= 0 else "#925100"
        stems.append(
            f'<line x1="{x:.2f}" x2="{x:.2f}" y1="75" y2="{y:.2f}" stroke="{color}" stroke-width="2"><title>{escape(p.y_period)} · {r:+.6g}</title></line>'
        )
    first, last = sample.matched_y_periods[0], sample.matched_y_periods[-1]
    graphic = (
        '<!doctype html><html lang="en"><body style="margin:0">'
        f'<svg role="img" aria-label="OLS residuals from {first} to {last}. Stems above zero are positive." viewBox="0 0 740 154" style="max-height:170px;width:100%"><line x1="8" x2="732" y1="75" y2="75" stroke="#8395a7"/>{"".join(stems)}</svg></body></html>'
    )
    if hasattr(st, "iframe"):
        st.iframe(graphic, height=155, alt="OLS residuals by calendar period")
    else:
        from streamlit.components.v1 import html as frame

        frame(graphic, height=155)
    corr = (
        "unavailable"
        if fit.serial_correlation is None
        else f"{fit.serial_correlation:+.3f}"
    )
    st.caption(
        f"Residuals · {first} to {last} · ±{extent:.4g} in transformed Y units · Adjacent-period correlation {corr}. No lines across gaps."
    )


def _estimate(run, mode, bandwidth, revision, code_sha):
    answer = infer(run.sample, fit=run.fit, covariance=mode, bandwidth=bandwidth)
    doc = inference_record(run, answer, revision, code_sha)
    label = (
        f"Lag {run.sample.lag_steps} · n={answer.n} · Sample {doc['sample_id'][:12]}"
    )
    if answer.status == "ok":
        st.markdown(
            f"**{label}**  \nSlope **{answer.slope:+.6g}** · SE {answer.slope_se:.6g} · 95% interval [{answer.ci_low:+.6g}, {answer.ci_high:+.6g}]"
        )
        if mode == "hac":
            st.caption(
                f"Newey–West · Bartlett kernel · bandwidth {answer.bandwidth} calendar steps · n/(n−2) correction · Approximate t reference, {answer.df} df."
            )
        else:
            st.caption(f"Classical OLS · SSE/(n−2) · t reference, {answer.df} df.")
    else:
        st.info(
            f"{label} · Inference unavailable ({answer.status}). Try a longer span with varying X and Y."
        )
    for warning in answer.warnings:
        st.caption(warning)
    return answer, doc


def render_inference(run, x_rows, y_rows, revision, code_sha):
    if run.sample.mode != "time_series":
        st.caption(
            "For calendar-based standard errors, choose one economy in time-series mode."
        )
        return
    with st.container(border=True, key="inference-panel"):
        st.markdown("#### How sensitive is the estimate?")
        st.caption(
            "Keep the same OLS line and change its standard errors. The benchmark table above and the original CSVs always use the full selection and classical intervals."
        )
        mode = st.radio(
            "Standard errors",
            ["Classical", "HAC"],
            horizontal=True,
            key="inference-covariance",
        ).lower()
        common = False
        runs = [run]
        if st.checkbox("Compare a second lag", key="inference-compare"):
            k = run.sample.lag_steps
            if st.session_state.get("inference-other", k) == k:
                st.session_state["inference-other"] = 0 if k else 1
            other = int(
                st.number_input(
                    "Second lag (calendar steps)",
                    min_value=0,
                    step=1,
                    key="inference-other",
                )
            )
            common = st.checkbox(
                "Use common outcome dates", value=True, key="inference-common"
            )
            alt = compute_pair_research(
                replace(run.request, lag_steps=other), x_rows, y_rows
            )
            pair = compare_lags(run, alt, common=common)
            runs = [pair.primary, pair.alternative]
            st.caption(
                "Both estimates use the intersection of valid Y dates. Only this panel and its JSON change."
                if common
                else "Each lag uses every available pair. A change in slope may also reflect a change in dates."
            )
        bandwidth = None
        if mode == "hac":
            st.caption(
                "Default bandwidth is floor(4 × (n/100)^(2/9)), capped at n−1. Missing periods retain their calendar distance."
            )
            if st.checkbox("Set bandwidth manually", key="inference-manual"):
                bandwidth = int(
                    st.number_input(
                        "HAC bandwidth", min_value=0, step=1, key="inference-width"
                    )
                )
                if any(bandwidth >= len(r.sample.points) for r in runs):
                    st.warning(
                        "Bandwidth must be below the number of pairs in each sample."
                    )
                    return
        docs = []
        with st.container(key="inference-result"):
            for i, r in enumerate(runs):
                answer, doc = _estimate(r, mode, bandwidth, revision, code_sha)
                docs.append(doc)
                if not i and answer.status == "ok":
                    with st.expander("Residuals over time"):
                        _residuals(r.sample, answer)
                        st.text(
                            "\n".join(
                                f"{p.y_period}   {e:+.8g}"
                                for p, e in zip(
                                    r.sample.points, answer.residuals, strict=True
                                )
                            )
                        )
        st.caption(
            "HAC accounts for heteroskedasticity and short-range serial dependence. It cannot correct endogeneity or remove spurious relationships between trending series. No stationarity test was applied."
        )
        note_export_revision("inference-export", revision)
        st.download_button(
            "Download inference and samples (JSON)",
            export_inference(
                docs, mode=mode, common=common, automatic=bandwidth is None
            ),
            disabled=not revision,
            file_name="macropulse-inference.json",
            mime="application/json",
            key="inference-export",
            on_click="ignore",
        )
