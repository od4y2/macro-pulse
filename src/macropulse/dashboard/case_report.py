"""Native controls for the currently displayed case."""

import streamlit as st

from macropulse.report.case_export import build_report


def render_case_downloads(desc, result, revision, code_sha, rows):
    report = build_report(
        desc, result, revision=revision, code_sha=code_sha, observations=rows
    )
    key = desc.widget_namespace
    preview_key = "research-case-preview-id"
    if st.session_state.get(preview_key) != report.report_id:
        st.session_state.pop(preview_key, None)
    with st.container(border=True, key=key + "-export"):
        st.markdown("**Take this analysis offline**")
        st.caption(
            f"Report {report.report_id[:12]} · Same case, dates and data as above. Open the HTML offline or print to PDF."
        )
        preview, html, sample = st.columns(3)
        opened = preview_key in st.session_state
        if preview.button(
            "Hide preview" if opened else "Preview report",
            key=key + "-preview",
            width="stretch",
        ):
            if opened:
                st.session_state.pop(preview_key, None)
            else:
                st.session_state[preview_key] = report.report_id
            st.rerun()
        name = f"macropulse-{desc.id}-{report.report_id[:12]}"
        html.download_button(
            "Download HTML",
            report.html,
            file_name=name + ".html",
            mime="text/html",
            key=key + "-html",
            on_click="ignore",
            width="stretch",
        )
        sample.download_button(
            "Sample JSON",
            report.sample_json,
            file_name=name + ".json",
            mime="application/json",
            key=key + "-json",
            on_click="ignore",
            width="stretch",
        )
        if opened:
            if hasattr(st, "iframe"):
                st.iframe(
                    report.html,
                    height=620,
                    alt=desc.title + " report preview",
                    tab_index=0,
                )
            else:
                from streamlit.components.v1 import html as frame

                frame(report.html, height=620, scrolling=True)
