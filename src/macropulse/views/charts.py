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
- U05: ``bar_chart`` (one common-period or latest-available bar per country)
  and ``heatmap_chart`` (country-by-time matrix) join the line view. Both
  are EXCLUDED chart types for the U04.1 display modes (they never take a
  ``display_mode`` and draw no bridges) and for episode bands (a categorical
  single-period axis / a full-grid matrix has no rendered time window to
  band). Values stay raw; a missing heatmap cell is ``None`` (blank), never
  zero; provenance travels on hover exactly as the tables carry it.
- U06: ``line_chart`` accepts ``indexed_base`` for the Indexed value mode
  (``views.indexing`` computes I(t) = 100 × X(t) / X(base) upstream; the
  builder never transforms values itself). When set, hover labels the y
  value "index" and adds the RAW value as a fourth customdata column so a
  tooltip always discloses the original observation. When None (default)
  the figure is byte-identical to the verified U04.1/U05 default.
- U07: ``scatter_chart`` (Research lab paired sample) is another EXCLUDED
  chart type - no ``display_mode``, no episode bands (its axes are two
  indicators' value spaces, not a rendered time window). One marker per
  auditable pair at RAW X/Y values; the FULL pair (both legs' period,
  value, unit, vintage, evidence, quality) travels on hover; a zero-pair
  sample raises (an explicit caller state). No fit line and no causal
  claim: U07 is the paired sample + scatter only (U08 owns any estimate).
"""

from __future__ import annotations

from datetime import date

import plotly.graph_objects as go

from macropulse.case_study.macro_episodes import MACRO_EPISODES
from macropulse.views.annotations import CALLOUT_Y, apply_overlays, episode_overlays
from macropulse.views.assembly import _fmt_value, bridge_pairs, isolated_point_indices
from macropulse.views.labels import OBSERVED_PERIODS_LIST_MAX
from macropulse.views.naming import TITLE_LINE_CHARS, unit_display, wrap_lines
from macropulse.views.regression import fitted_line
from macropulse.views.theme import (
    ACCENT,
    BRIDGE_DASH,
    BRIDGE_WIDTH,
    HEATMAP_COLORSCALE,
    INK,
    INK_SECONDARY,
    LINE_WIDTH_FOCUS,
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

# --- U16.4 shared height token (presentation only; never a data change) --------
#
# One height for the line/bar/scatter/revision builders so every chart in
# the comparison and country views seats the same horizontal legend
# (theme.layout_update) at the same scale. The heatmap is the exception:
# its height grows with the country-row count at its own call site.
CHART_HEIGHT = 420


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
    indexed_base: str | None = None,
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

    U06 ``indexed_base``: when set (the common base period string), the
    caller has passed INDEXED ys (``views.indexing.indexed_chart_traces``;
    I(t) = 100 × X(t) / X(base), computed upstream - this builder never
    transforms values). Hover then labels the y value "index" and adds the
    RAW observation as a fourth customdata column (``hover["raw_value"]``,
    missing named) so a tooltip always discloses the original value next
    to the index. Gaps, isolated markers, bridges and display modes operate
    on the indexed ys exactly as on raw ones (the observed structure is
    invariant under indexing). When None (default) the figure is
    byte-identical to the verified U04.1/U05 default - the raw-mode pin.
    """
    if indexed_base is None:
        hovertemplate = (
            "%{x}<br>value: %{y}<br>"
            "vintage: %{customdata[0]}<br>"
            "evidence: %{customdata[1]}<br>"
            "quality: %{customdata[2]}"
            "<extra>%{fullData.name}</extra>"
        )
    else:
        hovertemplate = (
            "%{x}<br>index: %{y}<br>"
            "raw: %{customdata[3]}<br>"
            "vintage: %{customdata[0]}<br>"
            "evidence: %{customdata[1]}<br>"
            "quality: %{customdata[2]}"
            "<extra>%{fullData.name}</extra>"
        )
    if display_mode not in DISPLAY_MODES:
        raise ValueError(
            f"unknown display mode {display_mode!r}; expected one of {DISPLAY_MODES}"
        )

    def _point_customdata(h: dict) -> list:
        """One hover point's customdata row. Raw mode: the exact U04.1/U05
        three-column row. Indexed mode: a fourth column carrying the RAW
        value (full precision repr; missing named, never blank/zero)."""
        row = [h["vintage"], h["evidence_label"], h["quality_grade"]]
        if indexed_base is not None:
            raw = h.get("raw_value")
            row.append(
                repr(raw)
                if raw is not None
                else f"missing ({h.get('missing_reason') or 'no reason recorded'})"
            )
        return row

    fig = go.Figure()
    first_period: str | None = None
    last_period: str | None = None
    single_series = len(traces) == 1
    for t in traces:
        is_focus = focus is None or t["country"] == focus
        if single_series and is_focus:
            # One series on screen (Country view, briefing small multiples,
            # or a future second-series adapter such as the in-memory market
            # test): the observation wears the brand ink blue with no relief
            # texture - the entity hue and its dash/symbol are identity
            # carriers for COMPARISONS and carry no information when nothing
            # is being compared. The closed country panel is therefore not
            # consulted, so a non-panel series id renders without needing a
            # color token (U16.4 requirement 5 reuse). Width/showlegend match
            # the focused panel style exactly and showlegend is gated off for
            # a single trace below, so panel-id figures stay byte-identical.
            style = {
                "color": ACCENT,
                "width": LINE_WIDTH_FOCUS,
                "dash": "solid",
                "showlegend": True,
            }
            symbol = "circle"
        else:
            style = series_style(t["country"], is_focus)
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
                    customdata=[_point_customdata(h) for h in t["hover"]],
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
                    customdata=[_point_customdata(h) for h in t["hover"]],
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
                        customdata=[_point_customdata(t["hover"][i]) for i in isolated],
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

    fig.update_layout(**layout_update(title, yaxis_title, height=CHART_HEIGHT))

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


# --- U05 comparison-view vocabulary (view-only; never a data change) -----------
#
# Keys are the internal contract; labels are the exact radio option texts.
# Insertion order of COMPARISON_VIEW_LABELS is the UI order. The line view
# keeps the U04.1 display-mode vocabulary above (single source of truth);
# bar and heatmap are EXCLUDED chart types - they never take display modes.
COMPARISON_VIEWS = ("line", "common_period_bar", "heatmap")
COMPARISON_VIEW_LABELS = {
    "line": "Line",
    "common_period_bar": "Common-period bar",
    "heatmap": "Country-by-time heatmap",
}


def comparison_view_for_label(label: str) -> str:
    """UI option label -> view key; an unknown label raises (never guessed)."""
    for key, text in COMPARISON_VIEW_LABELS.items():
        if text == label:
            return key
    raise ValueError(f"unknown comparison-view label {label!r}")


def bar_chart(
    entries: list[dict],
    title: str,
    yaxis_title: str,
    show_periods: bool = False,
) -> go.Figure:
    """One bar per country: raw values on a zero baseline, entity colors.

    ``entries`` are the caller's bar entries (``assembly.common_period_bars``
    or ``assembly.latest_available_bars`` shape: country, period, value,
    unit, vintage, evidence_label, quality_grade - value never None). Empty
    input raises: an explicit empty/recovery state is the caller's job, never
    a silently blank figure.

    Governance:

    - x = country ISO3 in ENTRY order (the caller's country order, never
      re-sorted); y = RAW values - a negative value draws below the zero
      baseline, never shifted, rounded or zero-filled;
    - marker color = the entity palette (``series_style(country, False)``):
      color follows the entity, never its rank; the relief dash is a line
      texture and does not apply to bars (identity also rides the x ticks);
    - ``show_periods`` (latest-available mode) prints each bar's OWN period
      outside the bar - the dates differ across countries and are disclosed
      on every bar; the common-period default carries no per-bar text
      (one shared period, named by the caller's caption);
    - provenance travels on hover exactly as the line contract: period,
      vintage, evidence label, quality grade per bar (``customdata``);
    - NO episode bands: a categorical single-period axis has no rendered
      time window to band (documented exclusion, U05).
    """
    if not entries:
        raise ValueError(
            "bar_chart requires at least one entry; an empty comparison is "
            "an explicit caller state (recovery message), never a blank figure"
        )
    countries = [e["country"] for e in entries]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=countries,
            y=[e["value"] for e in entries],  # raw values; negatives below zero
            marker={
                "color": [series_style(c, False)["color"] for c in countries],
            },
            text=[e["period"] for e in entries] if show_periods else None,
            textposition="outside" if show_periods else None,
            customdata=[
                [e["period"], e["vintage"], e["evidence_label"], e["quality_grade"]]
                for e in entries
            ],
            hovertemplate=(
                "%{x}<br>period: %{customdata[0]}<br>"
                "value: %{y}<br>"
                "vintage: %{customdata[1]}<br>"
                "evidence: %{customdata[2]}<br>"
                "quality: %{customdata[3]}"
                "<extra></extra>"
            ),
            # One trace, one series: identity rides the ISO3 x ticks and the
            # entity colors, so no legend box (a legend always present for
            # >=2 series; this is a single series over categories).
            showlegend=False,
        )
    )
    fig.update_layout(**layout_update(title, yaxis_title, height=CHART_HEIGHT))
    # The zero baseline must be visible, not guessed, when bars cross zero
    # (theme mark spec); color/width come from layout_update's tokens.
    fig.update_yaxes(zeroline=True)
    return fig


def heatmap_chart(matrix: dict, title: str, unit_title: str) -> go.Figure:
    """Country-by-time heatmap: raw values, blank missing cells, provenance.

    ``matrix`` is the caller's heatmap matrix (``assembly.heatmap_matrix``
    shape: periods, countries, z, cells, unit). Raises when there are no
    periods or no countries - an explicit empty state is the caller's job.

    Governance:

    - x = the exact served period strings (categorical axis: one uniform
      cell per served period, column identity with the matrix table);
      y = the country ISO3 codes (ticks are the codes; registration order
      reads top-down);
    - z = raw values with ``None`` PRESERVED: a missing cell renders BLANK,
      a real 0.0 renders COLORED - missing is never zero. No zmin/zmax
      override: the scale auto-ranges over the observed values only;
    - colorscale = ``theme.HEATMAP_COLORSCALE`` (sequential, muted, built
      from the validated tokens); the unit lives on the colorbar title and
      the caller's captions, never on a second axis;
    - xgap = ygap = 1 (a surface hairline between cells) and
      ``hoverongaps=True`` so a blank cell is inspectable too;
    - per-cell hover comes from ``matrix["cells"]``: observed ->
      ``repr(value)`` + vintage/evidence/quality (the table's own value
      formatting); source_no_data -> "missing (<reason>)"; no_record ->
      "missing (no record)". A missing cell's hover NEVER carries a value;
    - NO episode bands and NO display mode (excluded chart types, U05).
    """
    periods = matrix["periods"]
    countries = matrix["countries"]
    if not periods or not countries:
        raise ValueError(
            "heatmap_chart requires at least one period and one country; "
            "an empty comparison is an explicit caller state, never a blank "
            "figure"
        )
    hovertext: list[list[str]] = []
    for country, cellrow in zip(countries, matrix["cells"], strict=True):
        row: list[str] = []
        for period, cell in zip(periods, cellrow, strict=True):
            header = f"{country} · {period}<br>"
            state = cell["state"]
            if state == "observed":
                row.append(
                    header + f"value: {cell['value']!r}<br>"
                    f"vintage: {cell['vintage']}<br>"
                    f"evidence: {cell['evidence_label']}<br>"
                    f"quality: {cell['quality_grade']}"
                )
            elif state == "source_no_data":
                reason = cell["missing_reason"] or "no reason recorded"
                row.append(header + f"missing ({reason})")
            elif state == "no_record":
                row.append(header + "missing (no record)")
            else:
                raise ValueError(
                    f"unknown heatmap cell state {state!r}; expected "
                    "'observed', 'source_no_data' or 'no_record'"
                )
        hovertext.append(row)
    fig = go.Figure()
    fig.add_trace(
        go.Heatmap(
            x=periods,
            y=countries,
            z=matrix["z"],  # None preserved -> blank cell; real 0.0 colored
            colorscale=HEATMAP_COLORSCALE,
            colorbar={"title": {"text": unit_title}},
            xgap=1,
            ygap=1,
            hoverongaps=True,
            hovertext=hovertext,
            hovertemplate="%{hovertext}<extra></extra>",
        )
    )
    # U16.4 heatmap height: 28px per country row plus 140px of chrome
    # (title headroom, axis ticks, the below-plot legend), floored at 300
    # so a small matrix never collapses. Row count = the z matrix's rows.
    fig.update_layout(
        **layout_update(title, "", height=max(300, 28 * len(matrix["z"]) + 140))
    )
    # Categorical x: one uniform cell per exact served period string. The y
    # ticks are the ISO3 codes; registration order reads top-down.
    fig.update_xaxes(type="category")
    fig.update_yaxes(autorange="reversed", tickvals=countries, ticktext=countries)
    return fig


# --- U07: paired-sample scatter (Research lab; EXCLUDED chart type) -------------


def _pair_field(point, name: str):
    """Read one PairedPoint field: attribute access on objects (the pairing
    engine's frozen dataclass or any stand-in exposing the same fields), item
    access on a dict of the same shape. Nothing is defaulted or guessed - a
    missing field raises, so an incomplete pair can never reach the figure."""
    if isinstance(point, dict):
        return point[name]
    return getattr(point, name)


def scatter_chart(
    points: list,
    title: str,
    xaxis_title: str,
    yaxis_title: str,
) -> go.Figure:
    """One marker per auditable pair: raw X/Y values, entity colors, full hover.

    ``points`` are PairedPoint-shaped objects (``views.pairing.PairedPoint``
    or any object exposing the same fields; dicts of the same shape are also
    accepted). x = ``x_value``, y = ``y_value`` - the RAW paired values,
    never rounded, converted, interpolated or zero-filled. A pair exists
    only when BOTH legs were observed (the pairing engine excludes missing
    legs with named reasons), so no marker ever stands for a fabricated
    value. Every point maps to exactly one auditable pair: the visible
    point count equals ``len(points)`` equals the exported CSV row count.

    Governance:

    - one trace per country in first-appearance order (the sample's
      (country_iso3, y_period, x_period) sort), each in its entity color
      (``series_style(country, False)``) with the relief marker symbol
      (``marker_symbol(country)``) and the surface-outline mark spec; a
      legend when more than one country is present (identity otherwise
      rides the trace name and the caller's caption);
    - ``customdata`` carries the pinned nine-column provenance row per
      point: country_iso3, X/Y periods, X/Y vintages, X/Y evidence labels,
      X/Y quality grades - the pair's audit trail as data;
    - hover discloses the FULL pair: X and Y periods from ``customdata``,
      both values at FULL precision (``repr``) with their readable units in
      per-point ``hovertext`` (the heatmap precedent - a value is never
      display-rounded in an audit), plus both legs' vintage/evidence/
      quality from ``customdata``;
    - empty ``points`` raises ValueError: a zero-pair sample is an explicit
      caller state (``labels.empty_pair_message``), never a blank figure;
    - EXCLUDED chart type (U04.1/U05 policy, carried into U07): NO
      ``display_mode`` parameter and NO episode bands - the axes are two
      indicators' value spaces, not a rendered time window, so display
      modes and time bands carry no meaning here. NO fit line / regression
      is drawn and no causal claim is made: U07 is the paired sample +
      scatter only (U08 owns any estimate); association is never causation.
    """
    if not points:
        raise ValueError(
            "scatter_chart requires at least one paired point; a zero-pair "
            "sample is an explicit caller state (empty_pair_message), never "
            "a blank figure"
        )
    by_country: dict[str, list] = {}
    for p in points:
        by_country.setdefault(_pair_field(p, "country_iso3"), []).append(p)
    multi_country = len(by_country) > 1
    hovertemplate = (
        "%{hovertext}<br>"
        "X period: %{customdata[1]}<br>"
        "Y period: %{customdata[2]}<br>"
        "vintage: X %{customdata[3]} · Y %{customdata[4]}<br>"
        "evidence: X %{customdata[5]} · Y %{customdata[6]}<br>"
        "quality: X %{customdata[7]} · Y %{customdata[8]}"
        "<extra>%{fullData.name}</extra>"
    )
    fig = go.Figure()
    for country, pts in by_country.items():
        style = series_style(country, False)
        fig.add_trace(
            go.Scatter(
                x=[_pair_field(p, "x_value") for p in pts],  # raw, never rounded
                y=[_pair_field(p, "y_value") for p in pts],
                mode="markers",
                name=country,
                marker={
                    "size": MARKER_SIZE_ISOLATED,
                    "color": style["color"],
                    "symbol": marker_symbol(country),  # relief shape
                    "line": {"color": SURFACE, "width": MARKER_OUTLINE_WIDTH},
                },
                showlegend=multi_country,
                customdata=[
                    [
                        _pair_field(p, "country_iso3"),
                        _pair_field(p, "x_period"),
                        _pair_field(p, "y_period"),
                        _pair_field(p, "x_vintage"),
                        _pair_field(p, "y_vintage"),
                        _pair_field(p, "x_evidence_label"),
                        _pair_field(p, "y_evidence_label"),
                        _pair_field(p, "x_quality_grade"),
                        _pair_field(p, "y_quality_grade"),
                    ]
                    for p in pts
                ],
                hovertext=[
                    f"X: {_pair_field(p, 'x_value')!r} "
                    f"{unit_display(_pair_field(p, 'x_unit'))}<br>"
                    f"Y: {_pair_field(p, 'y_value')!r} "
                    f"{unit_display(_pair_field(p, 'y_unit'))}"
                    for p in pts
                ],
                hovertemplate=hovertemplate,
            )
        )
    fig.update_layout(**layout_update(title, yaxis_title, height=CHART_HEIGHT))
    fig.update_xaxes(title_text=xaxis_title)
    return fig


# --- U08: regression fit-line annotation trace ---------------------------------


def add_fit_line(
    fig: go.Figure,
    fit,
    x_values: list[float],
    *,
    name: str = "OLS fit",
) -> go.Figure:
    """Append ONE regression fit-line TRACE to a paired-sample scatter (U08).

    The fit line is an ANNOTATION trace - a separate ``go.Scatter(mode="lines")``
    spanning ``regression.fitted_line(fit, x_values)`` (the OLS prediction at the
    min/max of ``x_values``). It is NOT a display mode and NOT a ``layout.shape``:
    ``scatter_chart`` stays markers-only with zero shapes (the U07 pins are
    preserved), and the U07 markers-filter assertions ignore this additive line.

    Governance:

    - drawn ONLY when ``fit.slope`` AND ``fit.intercept`` are not None and the
      fitted line is defined (``x_values`` non-empty); otherwise ``fig`` is
      returned UNCHANGED (no trace, no shape, no layout edit). An undefined fit
      (constant_x / insufficient_n / empty) never fabricates a line;
    - ``fit`` is B's ``RegressionFit`` (duck-typed: ``.slope`` / ``.intercept`` /
      ``.r_squared`` / ``.n`` / ``.status``). A constant-Y fit (slope 0) draws a
      horizontal line at the intercept; an insufficient-df fit (n=2) draws its
      defined line even though SE/CI are suppressed upstream;
    - theme-neutral annotation ink (``INK_SECONDARY`` - a validated chrome token,
      not an entity hue or the accent), dashed, width 2, with a legend entry
      (``showlegend=True``); the dash is a hue-independent channel so the line
      never relies on color alone;
    - hover names slope / intercept / R² / n at FULL precision (``repr``); an
      undefined R² (constant_y) is named by status, never fabricated. hoverinfo
      is NOT "skip" - this is an analytical line, not a visual-only bridge;
    - plotly only, NO streamlit; no causal claim (the line is descriptive
      association, U08). The caller labels it with REGRESSION_NOTE / NO_CAUSAL_NOTE.
    """
    if fit.slope is None or fit.intercept is None:
        return fig
    endpoints = fitted_line(fit, x_values)
    if endpoints is None:
        return fig
    (x0, y0), (x1, y1) = endpoints
    r2_text = _fmt_value(fit.r_squared, f"undefined: {fit.status}")
    fig.add_trace(
        go.Scatter(
            x=[x0, x1],
            y=[y0, y1],
            mode="lines",
            name=name,
            line={"dash": "dash", "width": 2, "color": INK_SECONDARY},
            showlegend=True,
            hovertemplate=(
                f"{name}<br>"
                f"slope: {fit.slope!r}<br>"
                f"intercept: {fit.intercept!r}<br>"
                f"R²: {r2_text}<br>"
                f"n: {fit.n}"
                "<extra></extra>"
            ),
        )
    )
    return fig


__all__ = [
    "COMPARISON_VIEWS",
    "COMPARISON_VIEW_LABELS",
    "CONNECT_ALL_NOTE",
    "DISPLAY_MODES",
    "DISPLAY_MODE_LABELS",
    "add_fit_line",
    "bar_chart",
    "comparison_view_for_label",
    "display_mode_for_label",
    "heatmap_chart",
    "line_chart",
    "scatter_chart",
]


# --- U09: revision bars (Provenance revision explorer; EXCLUDED chart type) ------


def revision_bar(rows: list[dict], title: str, unit_title: str) -> go.Figure:
    """One bar per period with a comparable revision: latest minus earliest.

    ``rows`` are ``revisions.revision_bar_rows`` output (period, delta,
    status, unit). The caller may add the history table's ``source`` to a
    row so the hover matches the table; a row without one names "not
    provided" - a source is never invented.

    Governance:

    - ONE go.Bar trace of the OK deltas only (``delta is not None``):
      x = period in row order (categorical axis), y = the RAW delta - a
      downward correction draws below the zero baseline, never shifted,
      rounded or zero-filled; a genuine 0.0 revision (identical repeated
      values) IS a bar, distinct from an unavailable period;
    - an unavailable period (delta None: single_vintage / no_comparable /
      empty) is NEVER plotted as a fabricated 0 - the periods are named in
      an annotation above the plot (and in the caller's caption/history
      table); beyond ``OBSERVED_PERIODS_LIST_MAX`` they are counted and
      named in the history table instead;
    - customdata carries period / full-precision delta (``repr``) / status /
      source per bar, so the chart matches the history table;
    - zero-row or all-unavailable input returns an honest EMPTY figure (no
      bars, no raise) - the caller renders the unavailable note;
    - EXCLUDED chart type (the U04.1/U05 policy, carried into U09): NO
      display-mode parameter, NO episode bands and NO ``layout.shapes`` -
      a categorical period axis of revision deltas has no rendered time
      window to band. Single-series accent ink (the ``line_chart``
      single-series precedent); validated theme tokens only.
    """
    ok = [r for r in rows if r["delta"] is not None]
    unavailable = [r for r in rows if r["delta"] is None]
    fig = go.Figure()
    if ok:
        fig.add_trace(
            go.Bar(
                x=[r["period"] for r in ok],
                y=[r["delta"] for r in ok],  # raw deltas; negatives below zero
                marker={"color": ACCENT},
                customdata=[
                    [
                        r["period"],
                        repr(r["delta"]),
                        r["status"],
                        r.get("source") or "not provided",
                    ]
                    for r in ok
                ],
                hovertemplate=(
                    "%{customdata[0]}<br>"
                    "revision: %{customdata[1]}<br>"
                    "status: %{customdata[2]}<br>"
                    "source: %{customdata[3]}"
                    "<extra></extra>"
                ),
                # One trace over periods: identity rides the title and the
                # caller's caption, so no legend box (the bar_chart precedent).
                showlegend=False,
            )
        )
    fig.update_layout(**layout_update(title, unit_title, height=CHART_HEIGHT))
    fig.update_xaxes(type="category")
    # Revisions cross zero (downward corrections): the zero baseline must be
    # visible, not guessed (the bar_chart mark spec).
    fig.update_yaxes(zeroline=True)
    if not rows:
        note = "No revision bars to draw - no stored revision chains."
    elif unavailable:
        if len(unavailable) <= OBSERVED_PERIODS_LIST_MAX:
            named = "; ".join(r["period"] for r in unavailable)
        else:
            named = f"{len(unavailable)} periods (each named in the history table)"
        note = f"Unavailable revision (named, never zero): {named}"
    else:
        note = None
    if note is not None:
        # Word-wrapped here because Plotly does not wrap long lines.
        wrapped = "<br>".join(wrap_lines(note, TITLE_LINE_CHARS))
        if ok:
            # Bars present: name the unavailable periods ABOVE the plot in the
            # top-margin headroom (the episode-callout placement), clear of the
            # bars themselves.
            fig.add_annotation(
                x=0.01,
                y=CALLOUT_Y,
                xref="paper",
                yref="paper",
                xanchor="left",
                yanchor="bottom",
                text=wrapped,
                showarrow=False,
                font={"size": 11, "color": INK_SECONDARY},
            )
        else:
            # EMPTY figure (no comparable revision): center the honest note in
            # the plot area so it can never cross the title. Capture review
            # caught the multi-line note at CALLOUT_Y colliding with the title
            # on the real single-vintage / disjoint-vintage screens; an empty
            # plot has no bars to overlap, so the center is the clear place.
            fig.add_annotation(
                x=0.5,
                y=0.5,
                xref="paper",
                yref="paper",
                xanchor="center",
                yanchor="middle",
                text=wrapped,
                showarrow=False,
                font={"size": 11, "color": INK_SECONDARY},
            )
    return fig


# U09: the revision builder joins the public surface additively - the frozen
# __all__ literal above stays byte-unchanged.
__all__ += ["revision_bar"]

# U16.4: the shared height token joins the public surface additively - the
# frozen __all__ literal above stays byte-unchanged.
__all__ += ["CHART_HEIGHT"]


def rolling_stability_chart(rows, focus):
    dates = [r["end"] for r in rows]
    fig = go.Figure()
    for field, label in (("ci_low", "Lower 95% limit"), ("ci_high", "Upper 95% limit")):
        fig.add_scatter(
            x=dates,
            y=[r[field] for r in rows],
            mode="lines",
            name=label,
            connectgaps=False,
            line={"color": "#638bb7", "width": 1, "dash": "dot"},
            fill="tonexty" if field == "ci_high" else None,
            fillcolor="rgba(25,86,163,.10)",
        )
    fig.add_scatter(
        x=dates,
        y=[r["slope"] for r in rows],
        mode="lines+markers",
        name="OLS slope",
        connectgaps=False,
        marker={"size": 6},
        line={"color": "#087569", "width": 2.5},
    )
    fig.add_vline(x=focus, line_dash="dot", line_color="#925100")
    fig.add_hline(y=0, line_width=1, line_color="#43566d")
    fig.update_layout(
        height=320,
        margin={"l": 12, "r": 10, "t": 15, "b": 20},
        hovermode="x unified",
        showlegend=False,
        xaxis_title="Last year of each 10-year window",
        yaxis_title="Slope",
        xaxis={"tickformat": "d", "nticks": 6},
    )
    return fig
