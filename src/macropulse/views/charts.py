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
- line segments join CONSECUTIVE observed periods only (``connectgaps`` is
  False, unconditionally); an observed point both of whose grid neighbours
  are missing also gets an explicit marker so a real observation is never
  invisible (the survey-wave shape);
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
from macropulse.views.assembly import isolated_point_indices
from macropulse.views.theme import (
    ACCENT,
    INK,
    MARKER_OUTLINE_WIDTH,
    MARKER_SIZE_ISOLATED,
    SURFACE,
    focus_label_point,
    layout_update,
    marker_symbol,
    series_style,
)


def line_chart(
    traces: list[dict],
    title: str,
    yaxis_title: str,
    focus: str | None = None,
    x_range: tuple[str, str] | None = None,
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

    Line segments join CONSECUTIVE observed periods only (``connectgaps``
    is False, unconditionally - there is no toggle): an observed period
    separated from the next observed period by even one missing period
    is never bridged, so "observed - missing - observed" renders
    disconnected and sparse survey waves stay discrete points. The
    join rule is pinned as tested data in
    ``assembly.connected_observed_pairs``; a former opt-in connector
    (2026-11-01) was withdrawn on 2026-11-02 because its only permissible
    effect under that rule - joining consecutive observed periods - is
    exactly what the baseline already draws, while its implemented
    effect (bridging gaps) contradicted "missing intervals stay
    disconnected".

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
        fig.add_trace(
            go.Scatter(
                x=t["xs"],
                y=t["ys"],
                mode="lines",  # no markers on 60+ point series; hover
                # carries point inspection without visual clutter
                name=t["country"],
                # Never bridge a missing period: segments join consecutive
                # observed periods only (assembly.connected_observed_pairs
                # pins the rule); observed-missing-observed stays
                # disconnected, nothing interpolated or zero-filled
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
                    showlegend=False,  # identity already carried by the line trace
                    marker={
                        "size": MARKER_SIZE_ISOLATED,
                        "color": style["color"],
                        "symbol": symbol,  # relief shape where no line renders
                        "line": {"color": SURFACE, "width": MARKER_OUTLINE_WIDTH},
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


__all__ = ["line_chart"]
