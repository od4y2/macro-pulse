"""One selectable Overview chart, backed by the same rows as its three peers."""

from __future__ import annotations

from base64 import b64encode
from datetime import date
from html import escape

import streamlit as st

from macropulse.case_study.macro_episodes import MACRO_EPISODES
from macropulse.views.annotations import episode_captions, episodes_in_range
from macropulse.views.assembly import chart_traces, observed_span
from macropulse.views.chart_spec import format_period
from macropulse.views.charts import CONNECT_ALL_NOTE, line_chart
from macropulse.views.labels import coverage_state_note, quality_badge
from macropulse.views.naming import unit_display, wrap_title
from macropulse.views.overview import PERCENT_UNITS, ten_year_range
from macropulse.views.overview_theme import SERIES, style_focus
from macropulse.views.sparkline import sparkline


def choose_focus(cards: list[dict], preferred: str | None) -> dict | None:
    """Prefer the reader's selection, then a comparable card in catalog order."""
    available = [card for card in cards if card["latest"]]
    for card in available:
        if card["indicator_id"] == preferred:
            return card
    return next(
        (c for c in available if c["change"]), available[0] if available else None
    )


def _select(indicator: str) -> None:
    st.session_state["overview-focus"] = indicator


def _window(rows: list[dict], years: int | None) -> tuple[str, str]:
    span = ten_year_range(rows, years) if years else observed_span(rows)
    assert span is not None  # only called for cards with a known observation
    return span


def _values(rows: list[dict], span: tuple[str, str]) -> list[float | None]:
    return [
        r["value"]
        for r in sorted(rows, key=lambda r: r["period"])
        if span[0] <= r["period"] <= span[1]
    ]


def _mini(values: list[float | None], indicator: str) -> str:
    """Non-interactive trend hint. A null breaks the path, isolated points stay visible."""
    observed = [v for v in values if v is not None]
    if not observed:
        return ""
    lo, hi = min(observed), max(observed)
    path, points = [], []
    for i, value in enumerate(values):
        if value is None:
            continue
        x = 2 + 236 * i / (len(values) - 1) if len(values) > 1 else 120
        y = 28 - 24 * (value - lo) / (hi - lo) if hi > lo else 16
        linked = i > 0 and values[i - 1] is not None
        path.append(f"{'L' if linked else 'M'}{x:.2f} {y:.2f}")
        if i == len(values) - 1 or (not linked and values[i + 1] is None):
            points.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2" fill="currentColor"/>'
            )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" color="{SERIES[indicator][1]}" viewBox="0 0 240 32" preserveAspectRatio="none">'
        f'<path d="{" ".join(path)}" fill="none" stroke="currentColor" '
        'stroke-width="1.8" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>'
        + "".join(points)
        + "</svg>"
    )
    # Render the numeric SVG as a decorative image. Streamlit sanitises inline SVG.
    data = b64encode(svg.encode()).decode("ascii")
    return f'<img alt="" class="mp-trajectory" src="data:image/svg+xml;base64,{data}">'


def _period(latest: dict, at: str | None = None) -> str:
    stamp = at or latest["period"]
    try:
        return format_period(stamp, latest["frequency"])
    except ValueError:
        return stamp


def _source(latest: dict) -> str:
    if latest["source_url"]:
        return f"[{latest['source_label']}]({latest['source_url']})"
    return latest["source_label"]


def _peer(card: dict, rows: list[dict], years: int | None) -> None:
    indicator = card["indicator_id"]
    latest = card["latest"]
    with st.container(key=f"mp-side-{indicator}"):
        if not latest:
            st.metric(card["title"], "Unavailable")
            st.caption(card["unavailable_reason"])
            return
        st.button(
            card["title"],
            type="tertiary",
            icon=":material/arrow_outward:",
            icon_position="right",
            width="stretch",
            key=f"focus-{indicator}",
            on_click=_select,
            args=(indicator,),
        )
        st.metric(
            card["title"],
            f"{latest['value_display']} {latest['unit_display']}",
            label_visibility="collapsed",
        )
        st.html(_mini(_values(rows, _window(rows, years)), indicator))
        change = card["change"]
        note = ""
        if change:
            note = f"<b>{escape(change['change_display'])}</b> vs {escape(_period(latest, change['prior_period']))}"
        st.html(
            f'<div class="mp-facts"><span>{escape(_period(latest))}</span><span>{note}</span></div>'
        )
        if not change:
            st.caption(card["change_reason"])
        if latest["evidence_label"] != "real":
            st.caption(f"Evidence · {latest['evidence_label']}")


def _trend(
    card: dict,
    rows: list[dict],
    economy: str,
    mode: str,
    years: int | None,
    *,
    main: bool,
) -> str:
    traces = chart_traces(rows, [economy])
    span = _window(rows, years)
    fig = line_chart(
        traces,
        wrap_title(card["title"]),
        unit_display(traces[0]["unit"]),
        focus=economy,
        x_range=span,
        display_mode=mode,
    )
    if main:
        style_focus(fig, card, span)
    st.plotly_chart(
        fig,
        width="stretch",
        key=f"overview-trend-{card['indicator_id']}",
        theme=None if main else "streamlit",
    )
    if main:
        latest = card["latest"]
        st.caption(
            f"{_source(latest)} · {_period(latest, span[0])} – {_period(latest, span[1])}"
        )
    if note := coverage_state_note(rows):
        st.caption(note)
    return episode_captions(
        episodes_in_range(
            MACRO_EPISODES, date.fromisoformat(span[0]), date.fromisoformat(span[1])
        )
    )


def headline(card: dict) -> str:
    """Name only the adjacent-period change verified by the Overview assembler."""
    change = card["change"]
    direction = change and change["direction"]
    if not direction:
        return card["title"]
    verb = {"up": "rose", "down": "fell", "unchanged": "held steady"}[direction]
    if card["indicator_id"] == "gdp_real_growth" and direction == "down":
        verb = "slowed"
    return f"{card['title']} {verb}"


def _lead(
    card: dict, rows: list[dict], economy: str, mode: str
) -> tuple[int | None, str]:
    latest = card["latest"]
    with st.container(key=f"mp-main-{card['indicator_id']}"):
        with st.container(key="mp-time", horizontal=True, vertical_alignment="center"):
            label = f"{_period(latest)} · {latest['frequency']}"
            if latest["evidence_label"] != "real":
                label += f" · {latest['evidence_label']}"
            st.caption(label)
            selected = st.segmented_control(
                "Trend window",
                ["5Y", "10Y", "All"],
                required=True,
                default="10Y",
                label_visibility="collapsed",
                key="overview-window",
            )
        years = {"5Y": 5, "10Y": 10, "All": None}[selected]
        st.html(f'<h2 class="mp-headline">{escape(headline(card))}</h2>')
        st.metric(
            card["title"],
            f"{latest['value_display']} {latest['unit_display']}",
            label_visibility="collapsed",
        )
        if ch := card["change"]:
            prior = _period(latest, ch["prior_period"])
            unit = (
                "%" if latest["unit"] in PERCENT_UNITS else " " + latest["unit_display"]
            )
            with st.container(key="mp-delta"):
                st.markdown(
                    f"**{ch['change_display']}**  ·  vs {ch['prior_value_display']}{unit} in {prior}"
                )
        else:
            st.caption(card["change_reason"])
        if mode == "connect_all":
            st.caption(CONNECT_ALL_NOTE)
        citation = _trend(card, rows, economy, mode, years, main=True)
    return years, citation


def render_focus(
    cards: list[dict], observations: list[dict], economy: str, mode: str
) -> None:
    by_id = {c["indicator_id"]: [] for c in cards}
    for row in observations:
        if row["indicator_id"] in by_id:
            by_id[row["indicator_id"]].append(row)
    preference = st.session_state.get("overview-focus")
    lead = choose_focus(cards, preference)
    if not lead:
        st.info(
            "No headline series observed for this economy - no trend is drawn rather than inferred."
        )
        for card in cards:
            _peer(card, [], 10)
        return
    if preference and preference != lead["indicator_id"]:
        missing = next(
            (card for card in cards if card["indicator_id"] == preference), None
        )
        if missing:
            st.caption(
                f"{missing['title']} is unavailable for {economy}. Showing {lead['title']}."
            )
    peers = [card for card in cards if card is not lead]
    with st.container(key="mp-panes"):
        left, right = st.columns([2.05, 1], vertical_alignment="top")
        with left:
            years, citation = _lead(lead, by_id[lead["indicator_id"]], economy, mode)
        with right:
            for card in peers:
                _peer(card, by_id[card["indicator_id"]], years)
    with st.expander("Card details — frequency, vintage, evidence, quality"):
        for card in cards:
            if not (latest := card["latest"]):
                continue
            st.caption(
                f"**{card['title']}** — {latest['frequency']} · vintage "
                f"{latest['vintage']} · evidence {latest['evidence_label']} · "
                f"quality {quality_badge(latest['quality_grade'])}"
            )
            if ch := card["change"]:
                st.caption(
                    f"{latest['period']} · {ch['change_display']} vs "
                    f"{ch['prior_period']} ({ch['direction']})"
                )
            rows = by_id[card["indicator_id"]]
            st.caption(sparkline(_values(rows, _window(rows, years)), width=14))
            st.markdown(_source(latest))
        if citation:
            st.caption(citation)
    others = [c for c in peers if c["latest"]]
    if others:
        with st.expander("Other trends · full charts"):
            if mode == "connect_all":
                st.caption(CONNECT_ALL_NOTE)
            for card in others:
                if note := _trend(
                    card, by_id[card["indicator_id"]], economy, mode, years, main=False
                ):
                    st.caption(note)
