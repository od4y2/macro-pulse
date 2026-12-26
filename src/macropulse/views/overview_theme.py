"""Overview-specific colours and layout. Country hues in comparisons stay independent."""

from __future__ import annotations

from html import escape
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from plotly.graph_objects import Figure

from macropulse.views.overview import PERCENT_UNITS

PANEL = "#142C3D"
TEXT = "#F5FAFC"
MUTED = "#BDCEDB"
GRID = "#334E60"
# Paired inks for dark plot / light indicator button, keyed by series, never sign.
SERIES = {
    "gdp_real_growth": ("#6EE6C2", "#007B68"),
    "cpi_inflation": ("#FFAE87", "#AB4823"),
    "unemployment_rate": ("#D1B5FF", "#7045A2"),
    "policy_rate": ("#91C8FF", "#205EA0"),
}


def style_focus(fig: Figure, card: dict, span: tuple[str, str]) -> None:
    """Restyle the standard single-series chart without rebuilding its traces."""
    ink = SERIES[card["indicator_id"]][0]
    latest = card["latest"]
    fig.update_layout(
        height=263,
        title_text="",
        margin={"l": 6, "r": 56, "t": 14, "b": 30},
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font_color=MUTED,
        hoverlabel={"bgcolor": "#FFFFFF", "font_color": PANEL},
        modebar={"color": MUTED, "activecolor": TEXT, "bgcolor": PANEL},
    )
    # Cite historical bands in the adjacent details instead of printing long
    # event names over a narrow chart. Retain the calendar shapes themselves.
    fig.layout.annotations = ()
    fig.update_shapes(fillcolor="rgba(189,206,219,0.11)")
    fig.update_xaxes(
        showgrid=False,
        tickfont={"color": MUTED, "size": 12},
        linecolor=GRID,
        nticks=6,
        automargin=True,
        tickformat="%Y",
    )
    fig.update_yaxes(
        title_text="",
        gridcolor=GRID,
        zerolinecolor="#7994A3",
        linecolor=GRID,
        tickfont={"color": MUTED, "size": 12},
        nticks=6,
        automargin=True,
        ticksuffix="%" if latest["unit"] in PERCENT_UNITS else "",
    )
    for trace in fig.data:
        if trace.mode == "markers":
            trace.update(marker_color=ink, marker_line_color=PANEL)
        else:
            trace.update(line_color=ink)
    line = fig.data[0]
    if line.mode == "lines":
        line.line.width = 3
        # Sparse annual observations are easy to count, without adding
        # hundreds of markers to dense monthly series or changing gaps.
        if latest["frequency"] == "annual":
            line.update(mode="lines+markers", marker={"color": ink, "size": 6})
    if span[0] == span[1]:
        fig.update_xaxes(range=None, autorange=True)
        return
    fig.add_annotation(
        x=latest["period"],
        y=latest["value"],
        xanchor="left",
        xshift=4,
        text=escape(latest["value_display"])
        + ("%" if latest["unit"] in PERCENT_UNITS else ""),
        font={"size": 12, "color": ink, "weight": 600},
        showarrow=False,
    )
    if int(span[1][:4]) - int(span[0][:4]) < 4:
        fig.update_xaxes(
            tickformat="%b %Y" if latest["frequency"] == "monthly" else "%Y", nticks=3
        )
        if latest["frequency"] == "annual":
            fig.update_xaxes(dtick="M12")
    # Plotly otherwise scales a 5Y window to decades of off-screen extrema.
    # Keep the full trace for hover, zoom and the All view.
    visible = [
        v
        for t, v in zip(line.x, line.y, strict=True)
        if span[0] <= t <= span[1] and v is not None
    ]
    if visible:
        low, high = min(visible), max(visible)
        pad = (high - low) * 0.18 or max(abs(high) * 0.1, 0.1)
        fig.update_yaxes(range=[low - pad, high + pad])


def focus_css() -> str:
    rules = [
        f"""
.st-key-mp-overview {{
  --panel: {PANEL}; --main-text: {TEXT}; --dim: {MUTED};
  container: mpOverview / inline-size;
}}
"""
    ]
    for name, (light, dark) in SERIES.items():
        rules.append(f"""
.st-key-mp-side-{name} {{ --tone: {dark}; }}
.st-key-mp-main-{name} {{ --tone: {light}; }}
""")
    return (
        "".join(rules)
        + """
/* Keep the entire navigation hit area below Streamlit's fixed 60px toolbar. */
.stMainBlockContainer:has(.st-key-mp-top) { padding-top: 3.75rem; }
.st-key-mp-top {
  align-items: center;
  gap: .5rem;
}
.st-key-mp-top h1 { margin: 0; padding: .35rem 0; letter-spacing: -.045em; }
.st-key-mp-top [data-testid="stHeading"] { min-width: 190px; }
.st-key-mp-top a.mp-daily-link {
  display: inline-flex; align-items: center; justify-content: center;
  min-height: 40px; padding: 0 .9rem; border-radius: .5rem;
  background: #142c3d; color: #f5fafc; text-decoration: none;
  white-space: nowrap; font-size: .9375rem; font-weight: 600;
}
.st-key-mp-top a.mp-daily-link:hover { background: #20516a; color: white; }
.st-key-mp-top a.mp-daily-link:focus-visible { outline: 3px solid #007b68; outline-offset: 3px; }
/* These are toolbar rows, not the chart columns stacked by the mobile theme. */
.st-key-mp-top[data-testid="stHorizontalBlock"],
.st-key-mp-snapshot[data-testid="stHorizontalBlock"],
.st-key-mp-time[data-testid="stHorizontalBlock"] {
  flex-direction: row; flex-wrap: wrap; gap: .4rem .5rem;
}
@media (max-width: 620px) {
  .st-key-mp-top > [data-testid="stElementContainer"]:has(h1) { flex: 1 0 calc(100% - 9rem); }
  .st-key-mp-top [data-testid="stHeading"] { min-width: 0; }
  .st-key-mp-top [data-testid="stHeaderActionElements"] { display: none; }
  .st-key-mp-top h1 { font-size: clamp(1.65rem, 8.6vw, 2.125rem); }
  .st-key-mp-top a.mp-daily-link { min-height: 44px; padding: 0 .7rem; }
  .st-key-mp-snapshot > [data-testid="stElementContainer"] { flex: 1 1 45%; }
  .st-key-mp-snapshot > [data-testid="stLayoutWrapper"]:has([data-testid="stCaptionContainer"]) {
    flex: 1 0 100%; order: 1;
  }
  .st-key-mp-snapshot [data-testid="stCaptionContainer"] p { font-size: .8rem; }
  .st-key-mp-top button, .st-key-mp-snapshot button { min-height: 44px; }
}
.st-key-mp-snapshot [data-testid="stCaptionContainer"] { font-size: .9rem; }
.st-key-mp-snapshot [data-testid="stSelectbox"] [data-baseweb="select"] > div {
  background: white; font-weight: 600;
}
.st-key-mp-overview [class*="st-key-mp-main-"] {
  background: var(--panel);
  border-radius: 16px;
  padding: 19px 23px 16px;
  gap: .38rem;
  color: var(--main-text);
}
.st-key-mp-overview [class*="st-key-mp-main-"] [data-testid="stCaptionContainer"],
.st-key-mp-overview [class*="st-key-mp-main-"] [data-testid="stCaptionContainer"] p {
  color: var(--dim);
}
.st-key-mp-overview [class*="st-key-mp-main-"] a { color: #c4e7ff; }
.st-key-mp-overview [class*="st-key-mp-main-"] [data-testid="stMetricValue"] {
  font: 600 clamp(1.7rem,3.3cqw,2.75rem)/1.15 system-ui,sans-serif;
  letter-spacing: -.04em; color: var(--tone);
}
.st-key-mp-overview .mp-headline {
  margin: 0; padding: 0;
  color: var(--main-text);
  font: 600 clamp(1.1rem,2.1cqw,1.55rem)/1.25 system-ui,sans-serif;
  letter-spacing: -.025em;
}
.st-key-mp-overview [data-testid="stMetricLabel"],
.st-key-mp-overview [data-testid="stMetricValue"] > div {
  height: auto; white-space: normal; overflow-wrap: anywhere;
}

.st-key-mp-overview .st-key-mp-delta {
  color: #e3eef5; font-size: .96rem; font-variant-numeric: tabular-nums;
}
.st-key-mp-overview .st-key-mp-delta strong { color: var(--tone); }
.st-key-mp-overview .st-key-mp-time {
  align-items: center; gap: .4rem;
}
.st-key-mp-overview .st-key-mp-time [data-testid="stCaptionContainer"] {
  letter-spacing: .085em; text-transform: uppercase; font-weight: 600;
}
.st-key-mp-overview .st-key-mp-time button {
  border-color: #658193; color: #e5f0f7; background: #203f52;
  font-size: .83rem; min-height: 2rem;
}
.st-key-mp-overview .st-key-mp-time button:hover { background: #35586b; }
.st-key-mp-overview .st-key-mp-time button[aria-checked="true"] {
  background: #e6f3f6; color: #142c3d;
}
.st-key-mp-overview .st-key-mp-time button:focus-visible {
  outline: 2px solid var(--tone); outline-offset: 2px;
}
.st-key-mp-overview [class*="st-key-mp-side-"] {
  padding: 8px 18px 12px;
  background: white; border: 1px solid #dce4e8; border-radius: 14px;
  box-shadow: 0 2px 4px rgba(20,44,61,.025);
  gap: .22rem; flex: 1 1 auto; justify-content: center;
}
.st-key-mp-panes [data-testid="stLayoutWrapper"]:has(> [class*="st-key-mp-side-"]) {
  flex-grow: 1;
}
.st-key-mp-overview [class*="st-key-mp-side-"]:has(button:hover) {
  border-color: var(--tone); background: color-mix(in srgb, var(--tone) 4%, white);
}
.st-key-mp-overview [class*="st-key-mp-side-"] button {
  padding: 0; min-height: 2.2rem; color: var(--tone);
  justify-content: space-between; text-align: left;
}
.st-key-mp-overview [class*="st-key-mp-side-"] button p { font-weight: 600; }
.st-key-mp-overview [class*="st-key-mp-side-"] [data-testid="stMetricValue"] {
  font-size: clamp(1.25rem,2.1cqw,1.65rem);
  font-weight: 580; letter-spacing: -.035em;
}
.st-key-mp-overview .mp-trajectory {
  color: var(--tone); width: 100%; height: 28px; display: block;
}
.st-key-mp-overview .mp-facts {
  font-variant-numeric: tabular-nums; display: flex; gap: 4px 10px;
  align-items: center; justify-content: space-between; flex-wrap: wrap;
  color: #465b6a; font-size: .875rem;
}
.st-key-mp-overview .mp-facts b { color: var(--tone); font-weight: 600; }
@container mpOverview (max-width: 800px) {
  .st-key-mp-panes > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] { flex-direction: column; }
  .st-key-mp-panes > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    width: 100%; min-width: 100%; max-width: 100%; flex-basis: auto;
  }
  .st-key-mp-overview [class*="st-key-mp-main-"] { padding: 15px 13px; }
  .st-key-mp-overview [class*="st-key-mp-side-"] { padding: 8px 14px 12px; }
  .st-key-mp-overview [class*="st-key-mp-side-"] button,
  .st-key-mp-overview .st-key-mp-time button { min-height: 44px; }
}
"""
    )
