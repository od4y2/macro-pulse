"""Render stored editions only. Never acquire data within a Streamlit session."""

from pathlib import Path

from macropulse.daily import archive, page


def show(directory: Path, *, icon: Path):
    import streamlit as st

    st.set_page_config(page_title="每日宏观观察 · MacroPulse", layout="wide", page_icon=icon)
    st.html(
        '<a href="?daily=0" style="display:inline-flex;align-items:center;'
        'min-height:44px">← 返回 MacroPulse</a>'
    )
    try:
        current = archive.latest(directory)
        if not current:
            st.info("还没有本地日报。请先运行每日更新任务。")
            return
        choices = {i["file"][:-5]: i["label"] for i in current["history"]}
        selected = st.sidebar.selectbox(
            "存档时间 · 上海", list(choices), format_func=choices.get
        )
        issue = (
            current
            if selected == current["edition"]
            else archive.read(directory, selected)
        )
        if selected == current["edition"]:
            attempt = directory / "last-check.json"
            if attempt.exists():
                import json

                check = json.loads(attempt.read_text(encoding="utf8"))
                if not check["ok"] and check["time"] >= issue["cutoff"]:
                    st.warning("最近一次更新未完成，以下保留上次成功内容。")
        html = page.render(issue, [])
    except (OSError, KeyError, ValueError):
        st.error("本地存档暂时无法读取，保留原文件以便核对。")
        return
    st.sidebar.download_button(
        "另存离线版", html, file_name=f"Daily-{selected}.html", mime="text/html"
    )
    if hasattr(st, "iframe"):
        st.iframe(html, height=980, alt="每日宏观观察")
    else:
        import streamlit.components.v1 as components

        components.html(html, height=980, scrolling=True)
