"""Plotly figure builders for the dashboard (unit U03).

``line_chart`` lived in ``app/dashboard.py`` until U03 moved it here so the
figure it returns - including the initial x-axis range - is directly
unit-testable against an isolated synthetic fixture. This module imports
plotly and the pure view helpers (theme/annotations/assembly) but NOT
streamlit, and runs no app code at import: rendering stays thin and the
range decision is tested as data, like the rest of the view layer.

Governance carried into the figure (unchanged from S14/S15/S18):

- values are never rounded, converted, interpolated or zero-filled; a
  missing period stays ``None`` so the chart draws a gap;
- the ANALYTICAL line joins CONSECUTIVE observed periods only
  (``connectgaps`` False on the analytical trace in every display mode);
  an observed point both of whose grid neighbours are missing also gets
  an explicit marker so a real observation is never invisible (the
  survey-wave shape);
- U04.1: ``display_mode`` is a view-only preference. ``connect_all`` adds
  separate dashed bridges between genuine observed endpoints across
  missing intervals - visual reference only, never interpolation and
  never a data change (the caller shows ``CONNECT_ALL_NOTE``);
- provenance travels on hover exactly as the tables carry it;
- U03: the caller may pass ``x_range`` to choose the initial window from the
  first/last VALID observation (sparse-series legibility) while full-history
  access stays one toggle away. Episode bands follow the RENDERED range so a
  caption never claims a band outside the view.
"""

from __future__ import annotations

from datetime import date

import plotly.graph_objects as go

from macropulse.case_study.macro_episodes import MACRO_EPISODES
from macropulse.views.annotations import apply_overlays, episode_overlays
from macropulse.views.assembly import bridge_pairs, isolated_point_indices
from macropulse.views.theme import (
    ACCENT,
    BRIDGE_DASH,
    BRIDGE_WIDTH,
    INK,
    MARKER_OUTLINE_WIDTH,
    MARKER_SIZE_ISOLATED,
    SURFACE,
    focus_label_point,
    layout_update,
    marker_symbol,
    series_style,
)

# --- U04.1 display-mode vocabulary (view-only; never a data change) -----------
#
# Keys are the internal contract; labels are the exact sidebar option texts.
# Insertion order of DISPLAY_MODE_LABELS is the UI order. The default mode
# reproduces the verified U04 figure exactly.
DISPLAY_MODES = ("observed_points", "continuous_segments", "connect_all")
DISPLAY_MODE_LABELS = {
    "observed_points": "Observed Points",
    "continuous_segments": "Continuous Segments",
    "connect_all": "Connect All Observations",
}
CONNECT_ALL_NOTE = (
    "Dashed lines connect available observations for visual reference only. "
    "Missing values remain unobserved and are excluded from calculations."
)


def display_mode_for_label(label: str) -> str:
    """UI option label -> mode key; an unknown label raises (never guessed)."""
    for key, text in DISPLAY_MODE_LABELS.items():
        if text == label:
            return key
    raise ValueError(f"unknown display-mode label {label!r}")


def line_chart(
    traces: list[dict],
    title: str,
    yaxis_title: str,
    focus: str | None = None,
    x_range: tuple[str, str] | None = None,
    display_mode: str = "continuous_segments",
) -> go.Figure:
    """One line per country in the editorial visual language.

    Every series wears its entity color and a legend entry, so a
    comparison reads country-by-country on the chart itself (comparison
    fix, 2026-11-01: the earlier one-hue-plus-uniform-grey display left
    non-focus countries indistinguishable on the chart). ``focus`` is
    emphasis, not exclusive color: a heavier line plus a direct label on
    its last observed point. Countries the palette validation flagged
    also carry a hue-independent texture (``RELIEF_DASH`` on the line,
    ``RELIEF_SYMBOL`` on isolated markers - see views.theme). A chart
    with exactly ONE series (Country view, briefing small multiples)
    draws the observation in the brand accent ink blue with no texture
    instead - entity hue and relief carry no information when nothing is
    being compared. Gaps stay gaps (missing periods are never interpolated);
    provenance travels on hover exactly as before (S15). Documented
    episodes overlapping the rendered range draw as neutral bands with
    a citation in the caller's caption (S18).

    The ANALYTICAL join rule is unchanged: line segments join CONSECUTIVE
    observed periods only (``connectgaps`` is False on the analytical line
    in every mode), so "observed - missing - observed" renders
    disconnected and sparse survey waves stay discrete points. The rule
    is pinned as tested data in ``assembly.connected_observed_pairs``; a
    former opt-in connector (2026-11-01) was withdrawn on 2026-11-02
    because its implemented effect (bridging gaps) contradicted "missing
    intervals stay disconnected".

    U04.1 policy revision - ``display_mode`` is an explicit user-controlled
    VIEW preference, never a data change:

    - ``"observed_points"``: markers only, no lines; every served period
      stays on the trace (missing ones as ``None``).
    - ``"continuous_segments"`` (default): exactly the verified behavior
      above - the figure is identical to the pre-U04.1 default.
    - ``"connect_all"``: the analytical lines and isolated markers stay
      EXACTLY as in the default mode, plus separate dashed visual-only
      bridges (``assembly.bridge_pairs``) between consecutive GENUINE
      observed endpoints across missing intervals. A bridge never
      interpolates, never replaces a NULL, never extends beyond the
      first/last observation, carries no hover (``hoverinfo="skip"``) and
      no legend entry. The caller labels the mode with
      ``CONNECT_ALL_NOTE``; tables, exports and every calculation are
      untouched.

    Survey-wave series (e.g. Findex account ownership: five observed
    years, every neighbour a source-recorded gap) would draw NO line at
    all under ``mode="lines"`` + ``connectgaps=False`` - the real
    observations would be invisible. An observed point both of whose
    grid neighbours are missing therefore also gets an explicit marker
    in the series color (``isolated_point_indices``); the gaps around it
    stay gaps, and nothing is interpolated or zero-filled.

    U03 ``x_range``: when given, the initial x-axis window is pinned to
    ``(start, end)`` - the caller passes the first/last VALID observation
    so a sparse series is legible on first visit, or the full served grid
    for full-history access. The trace data still carries EVERY served
    period (missing ones as ``None``); the range only chooses the window,
    it never drops, fills or invents an observation. Episode overlays use
    the rendered range (``x_range`` when set, else the data extent).
    """
    hovertemplate = (
        "%{x}<br>value: %{y}<br>"
        "vintage: %{customdata[0]}<br>"
        "evidence: %{customdata[1]}<br>"
        "quality: %{customdata[2]}"
        "<extra>%{fullData.name}</extra>"
    )
    if display_mode not in DISPLAY_MODES:
        raise ValueError(
            f"unknown display mode {display_mode!r}; expected one of {DISPLAY_MODES}"
        )
    fig = go.Figure()
    first_period: str | None = None
    last_period: str | None = None
    single_series = len(traces) == 1
    for t in traces:
        is_focus = focus is None or t["country"] == focus
        style = series_style(t["country"], is_focus)
        if single_series and is_focus:
            # One country on screen (Country view, briefing small
            # multiples): the observation wears the brand ink blue with
            # no relief texture - the entity hue and its dash/symbol are
            # identity carriers for comparisons and carry no information
            # when nothing is being compared.
            style = {**style, "color": ACCENT, "dash": "solid"}
            symbol = "circle"
        else:
            symbol = marker_symbol(t["country"])
        if display_mode == "observed_points":
            # Markers only: the FULL grid travels on the trace (None kept)
            # so the figure's data identity with the API stays exact; no
            # line segment is drawn and no separate isolated-marker trace
            # is needed (every observed point is already marked).
            fig.add_trace(
                go.Scatter(
                    x=t["xs"],
                    y=t["ys"],
                    mode="markers",
                    name=t["country"],
                    connectgaps=False,
                    marker={
                        "size": MARKER_SIZE_ISOLATED,
                        "color": style["color"],
                        "symbol": symbol,
                        "line": {"color": SURFACE, "width": MARKER_OUTLINE_WIDTH},
                    },
                    showlegend=style["showlegend"] and len(traces) > 1,
                    customdata=[
                        [h["vintage"], h["evidence_label"], h["quality_grade"]]
                        for h in t["hover"]
                    ],
                    hovertemplate=hovertemplate,
                )
            )
        else:
            fig.add_trace(
                go.Scatter(
                    x=t["xs"],
                    y=t["ys"],
                    mode="lines",  # no markers on 60+ point series; hover
                    # carries point inspection without visual clutter
                    name=t["country"],
                    # Never bridge a missing period on the ANALYTICAL line:
                    # segments join consecutive observed periods only
                    # (assembly.connected_observed_pairs pins the rule);
                    # observed-missing-observed stays disconnected, nothing
                    # interpolated or zero-filled.
                    connectgaps=False,
                    line={
                        "color": style["color"],
                        "width": style["width"],
                        "dash": style["dash"],  # relief texture, solid for most
                    },
                    showlegend=style["showlegend"] and len(traces) > 1,
                    customdata=[
                        [h["vintage"], h["evidence_label"], h["quality_grade"]]
                        for h in t["hover"]
                    ],
                    hovertemplate=hovertemplate,
                )
            )
            if display_mode == "connect_all":
                # U04.1 visual-only bridges: separate thin dashed traces
                # between GENUINE observed endpoints across missing
                # intervals (assembly.bridge_pairs). Two real points per
                # bridge - no intermediate value, no NULL replacement, no
                # extension beyond the first/last observation. No hover,
                # no legend entry: identity stays with the analytical line.
                for i, j in bridge_pairs(t["ys"]):
                    fig.add_trace(
                        go.Scatter(
                            x=[t["xs"][i], t["xs"][j]],
                            y=[t["ys"][i], t["ys"][j]],
                            mode="lines",
                            name=t["country"],
                            showlegend=False,
                            hoverinfo="skip",
                            connectgaps=False,
                            line={
                                "color": style["color"],
                                "width": BRIDGE_WIDTH,
                                "dash": BRIDGE_DASH,
                            },
                        )
                    )
            isolated = isolated_point_indices(t["xs"], t["ys"])
            if isolated:
                # Markers only where a line cannot reach: the actual survey
                # years, highlighted; hover provenance identical to the line.
                fig.add_trace(
                    go.Scatter(
                        x=[t["xs"][i] for i in isolated],
                        y=[t["ys"][i] for i in isolated],
                        mode="markers",
                        name=t["country"],
                        showlegend=False,  # identity carried by the line trace
                        marker={
                            "size": MARKER_SIZE_ISOLATED,
                            "color": style["color"],
                            "symbol": symbol,  # relief shape, no line here
                            "line": {
                                "color": SURFACE,
                                "width": MARKER_OUTLINE_WIDTH,
                            },
                        },
                        customdata=[
                            [
                                t["hover"][i]["vintage"],
                                t["hover"][i]["evidence_label"],
                                t["hover"][i]["quality_grade"],
                            ]
                            for i in isolated
                        ],
                        hovertemplate=hovertemplate,
                    )
                )
        if t["xs"]:
            first_period = (
                t["xs"][0] if first_period is None else min(first_period, t["xs"][0])
            )
            last_period = (
                t["xs"][-1] if last_period is None else max(last_period, t["xs"][-1])
            )

    fig.update_layout(**layout_update(title, yaxis_title))

    # Direct label on the focus line's last observed point: identity for
    # the colored series without reading a legend (text wears ink, the
    # colored line carries the hue).
    if focus is not None and len(traces) > 1:
        focus_trace = next((t for t in traces if t["country"] == focus), None)
        if focus_trace is not None:
            label_point = focus_label_point(focus_trace["xs"], focus_trace["ys"])
            if label_point is not None:
                fig.add_annotation(
                    x=label_point[0],
                    y=label_point[1],
                    xanchor="left",
                    yanchor="middle",
                    text=focus_trace["country"],
                    showarrow=False,
                    font={"size": 11, "color": INK},
                )

    # U03: pin the initial window to the caller's range (observed span by
    # default, full grid for full-history access). The trace data keeps every
    # served period; the range only chooses what is visible on first visit.
    if x_range is not None:
        fig.update_xaxes(range=[x_range[0], x_range[1]])
        render_first, render_last = x_range
    else:
        render_first, render_last = first_period, last_period

    # Episode bands follow the RENDERED range so a band (and the caller's
    # caption) never claims an episode outside the window actually shown.
    if render_first is not None and render_last is not None:
        apply_overlays(
            fig,
            episode_overlays(
                MACRO_EPISODES,
                date.fromisoformat(render_first),
                date.fromisoformat(render_last),
            ),
        )
    return fig


__all__ = [
    "CONNECT_ALL_NOTE",
    "DISPLAY_MODES",
    "DISPLAY_MODE_LABELS",
    "display_mode_for_label",
    "line_chart",
]
