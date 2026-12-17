"""Centrally managed dashboard chrome CSS (first-round UI refinement).

The single place where Streamlit-layer styling lives; every color is read
from the ``views.theme`` tokens (one source of truth shared with the
charts and ``.streamlit/config.toml``), so a palette change never forks
between CSS and Plotly.

U16 density pass (2026-12-15): a compact financial-research first screen -
tighter block rhythm, compact metric cards (value kept clearly legible),
denser-but-readable captions (leading >= 1.4), a clean collapsible
treatment for technical-info expanders, and comfortable mobile cards /
chart-mode entry at 390px. The pass only ADDS rules: every first-round
rule below is preserved verbatim, and where a value is tightened the
later declaration wins by cascade order (noted inline).

U16.3 DESIGN refresh (2026-12-16, prompts/MacroPulse_Review/DESIGN.md):
the chrome tokens now carry the DESIGN palette and config.toml sets a
16px root. Metric values are 1.75rem (= 28px) with tabular digits, metric
labels 0.875rem (= 14px); at <= 480px every column STACKS to one (metric
cards 1-col, controls/charts full-width, no app-level horizontal scroll)
and tap targets are >= 2.75rem (= 44px). Like the U16 pass, this only
ADDS rules: earlier declarations are preserved verbatim and later ones
win by cascade order. No st.metric/st.caption DOM or values change -
CSS only restyles what Streamlit already renders. The Overview card
stack (st.container(key="overview-cards")) gets a tighter 0.25rem rhythm
so the four dated cards stay above the 1440x900 fold at the 16px root;
the global rules are untouched.

Selector policy (user constraints, 2026-11-01):

- Only stable hooks: Streamlit ``data-testid`` attributes (including the
  ``[data-tag]`` chips of the multiselect tags container), ARIA roles and
  states, and plain element selectors scoped inside a stable container.
  No generated CSS class names, no ``nth-child``, no unscoped global
  element selectors.
- Nothing native is hidden (toolbars, download/search buttons, alerts,
  messages all stay visible); this module only re-colors, re-spaces, and
  re-sizes what Streamlit already renders.
- What the Streamlit theme config can do natively (colors, radii,
  borders, heading sizes, sidebar palette, dataframe chrome) is done in
  ``.streamlit/config.toml`` and NOT repeated here.

Pure string builder - no I/O, no clock, safe to import in tests.
"""

from __future__ import annotations

from macropulse.views.theme import (
    ACCENT,
    ACCENT_HOVER,
    BORDER,
    INK,
    INK_SECONDARY,
    SELECTED,
)


def _rgba(hex_color: str, alpha: float) -> str:
    """Token hex -> CSS ``rgba()``, so hover washes stay token-derived."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alpha})"


def dashboard_css() -> str:
    """Full chrome stylesheet for ``app/dashboard.py`` (one injection)."""
    return f"""
/* --- typography ------------------------------------------------------- */
/* Existing display face, kept for the page title ONLY (no new external
   font dependency; degrades to Georgia offline). */
@import url('https://fonts.googleapis.com/css2?family=Spectral:wght@500;600&display=swap');

h1 {{
  font-family: Spectral, Georgia, 'Times New Roman', serif !important;
  letter-spacing: -0.01em;
  color: {INK};
}}

/* All other headings, body, controls, tables and chart labels stay the
   system sans that Streamlit's theme already applies. */

/* --- page density: tighter top so filters/charts reach the first screen */
.stMainBlockContainer {{
  padding-top: 2rem;
  padding-bottom: 2rem;
}}

h1 {{
  margin-top: 0.25rem;
  margin-bottom: 0.5rem;
}}

/* Uniform 12px rhythm between related elements inside a block; module
   separation comes from the tab structure, headings and dividers - not
   from card frames. */
[data-testid="stVerticalBlock"] {{
  gap: 0.75rem;
}}

/* Helper text (captions): secondary ink, comfortable line height. Size
   scales with the 15px root to ~13px; only color/leading are set here. */
[data-testid="stCaptionContainer"] {{
  color: {INK_SECONDARY};
  line-height: 1.55;
}}

/* --- tabs --------------------------------------------------------------- */
/* Consistent tab sizing and spacing; the active tab wears the ink-blue
   text and the thin ink-blue underline (primaryColor from config.toml).
   Native keyboard navigation and focus rings are untouched. Selectors
   are the stable testid/ARIA hooks of the current Streamlit tablist. */
.stTabs [role="tablist"] {{
  gap: 0.25rem;
  border-bottom: 1px solid {BORDER};
}}

[data-testid="stTab"] {{
  font-size: 0.9375rem;
  padding: 0.5rem 1rem;
  background-color: transparent;
}}

[data-testid="stTab"]:hover {{
  color: {ACCENT_HOVER};
}}

[data-testid="stTab"][aria-selected="true"] {{
  color: {ACCENT};
}}

/* --- multiselect tags ---------------------------------------------------- */
/* Selected countries/indicators: light-blue chip with ink-blue text and a
   clearly visible remove control - never a row of solid dark blocks.
   Chips are the [data-tag] spans of the tags container; the per-chip
   remove button is identified by its "Remove <value>" ARIA label. */
[data-testid="stMultiSelectTagsContainer"] [data-tag] {{
  background-color: {SELECTED} !important;
  color: {ACCENT} !important;
  border-radius: 0.25rem;
}}

[data-testid="stMultiSelectTagsContainer"] [data-tag] span,
[data-testid="stMultiSelectTagsContainer"] [data-tag] svg {{
  color: {ACCENT};
  fill: {ACCENT};
  background-color: transparent;
}}

[data-testid="stMultiSelectTagsContainer"] button[aria-label^="Remove"]:hover {{
  background-color: rgba(36, 87, 167, 0.12);
}}

/* --- sidebar -------------------------------------------------------------- */
/* The service-address code block becomes compact monospace helper text:
   small, wrapping, low visual weight (background/border come from the
   theme config's code tokens). Status caption keeps its full text. */
[data-testid="stSidebar"] pre {{
  font-size: 0.75rem;
  line-height: 1.45;
  padding: 0.5rem 0.625rem;
  white-space: pre-wrap;
  word-break: break-all;
}}

[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{
  color: {INK_SECONDARY};
}}

/* --- charts ---------------------------------------------------------------- */
/* Plotly figures sit directly on the page; give them the surface-white
   plotting area handled in views.theme.layout_update, and keep a little
   breathing room between stacked elements. */
[data-testid="stPlotlyChart"] {{
  margin: 0.25rem 0;
}}

/* --- U16 density pass: compact financial-research first screen --------------- */
/* Tighter block rhythm (8px) so the four 2x2 cards + their date captions fit
   above the desktop fold. The first-round 0.75rem rule above is preserved;
   this later declaration wins by cascade order. */
[data-testid="stVerticalBlock"] {{
  gap: 0.5rem;
}}

/* Metric cards: compact internal spacing, value kept clearly legible
   (1.375rem ~ 20.6px at the 15px root; the native sans metric face, not the
   display serif). The value markdown inherits the container font
   (Streamlit inheritFont); the label markdown carries its own font-size,
   so it is sized through its stable testid. */
[data-testid="stMetricLabel"] [data-testid="stMarkdownContainer"] {{
  font-size: 0.8125rem;
  line-height: 1.3;
  color: {INK_SECONDARY};
}}

[data-testid="stMetricLabel"] p,
[data-testid="stMetricValue"] p {{
  margin: 0;
}}

[data-testid="stMetricValue"] {{
  font-size: 1.375rem;
  font-weight: 600;
  line-height: 1.25;
  color: {INK};
  padding-bottom: 0.125rem;
}}

[data-testid="stMetricDelta"] {{
  font-size: 0.8125rem;
  padding: 0.0625rem 0.375rem;
}}

/* Captions (card date/change lines): a touch denser; leading stays >= 1.4
   for readability. Overrides the 1.55 above by cascade order. */
[data-testid="stCaptionContainer"] {{
  line-height: 1.45;
}}

/* Expanders (collapsible technical info): compact summary, a hairline
   separator over the details, and a light token wash on hover. The
   container's hairline border and 6px radius already come from the theme
   config (borderColor / baseRadius) and are NOT repeated here. Nothing is
   hidden - the native chevron, summary and content all stay visible. */
[data-testid="stExpander"] summary {{
  padding: 0.5rem 0.75rem;
}}

[data-testid="stExpander"] summary [data-testid="stMarkdownContainer"] {{
  font-size: 0.9375rem;
  font-weight: 600;
  color: {INK};
}}

[data-testid="stExpander"] summary:hover {{
  background-color: {SELECTED};
}}

[data-testid="stExpander"] summary:hover [data-testid="stMarkdownContainer"] {{
  color: {ACCENT_HOVER};
}}

[data-testid="stExpanderDetails"] {{
  padding: 0.5rem 0.75rem 0.625rem;
  border-top: 1px solid {BORDER};
}}

/* --- narrow screens ---------------------------------------------------------- */
/* 390px-class widths: trim container padding and tab padding so nothing
   overlaps or forces horizontal page scroll (wide tables keep scrolling
   inside their own containers, which Streamlit does natively). */
@media (max-width: 480px) {{
  .stMainBlockContainer {{
    padding-top: 1.5rem;
    padding-left: 1rem;
    padding-right: 1rem;
  }}

  [data-testid="stTab"] {{
    font-size: 0.875rem;
    padding: 0.5rem 0.625rem;
  }}

  /* U16: cards and the in-page chart-mode entry stay comfortable at
     390px. The mode radio options wrap and keep a full tap target; long
     unbroken text (sparkline glyphs, source URLs) wraps instead of
     forcing horizontal page scroll. */
  [data-testid="stMetricValue"] {{
    font-size: 1.25rem;
  }}

  [data-testid="stExpander"] summary {{
    padding: 0.5rem 0.625rem;
  }}

  [data-testid="stExpanderDetails"] {{
    padding: 0.5rem 0.625rem 0.625rem;
  }}

  [data-testid="stRadio"] [role="radiogroup"] {{
    flex-wrap: wrap;
    gap: 0.375rem 0.75rem;
  }}

  [data-testid="stRadio"] [role="radiogroup"] label {{
    min-height: 2.25rem;
    padding: 0.25rem 0.375rem;
  }}

  [data-testid="stCaptionContainer"],
  [data-testid="stMarkdownContainer"] {{
    overflow-wrap: anywhere;
  }}
}}

/* --- U16.3 DESIGN refresh: 16px root, tabular values, 1-col mobile ------------ */
/* DESIGN.md metric values are 28-36px: 1.75rem = 28px at the 16px root
   (config.toml baseFontSize). Tabular digits keep value columns aligned.
   The U16 1.375rem rule above is preserved verbatim; this later
   declaration wins by cascade order. The native sans metric face and
   all st.metric DOM / values are untouched - CSS only restyles. */
[data-testid="stMetricValue"] {{
  font-size: 1.75rem;
  font-variant-numeric: tabular-nums;
}}

/* DESIGN.md labels are 14px: 0.875rem at the 16px root. Overrides the
   U16 0.8125rem above by cascade order. */
[data-testid="stMetricLabel"] [data-testid="stMarkdownContainer"] {{
  font-size: 0.875rem;
}}

/* The Remove-chip hover wash follows the refreshed ACCENT token (the
   first-round rgba above is preserved verbatim; this later declaration
   wins by cascade order). */
[data-testid="stMultiSelectTagsContainer"] button[aria-label^="Remove"]:hover {{
  background-color: {_rgba(ACCENT, 0.12)};
}}

/* --- U16.3 narrow screens: stack columns, full-width controls/charts ---------- */
/* DESIGN.md mobile contract: metric cards STACK to one column, controls
   and charts go full-width, and the app never scrolls horizontally.
   Streamlit columns are flex children of stHorizontalBlock; stacking the
   block and giving each column a full basis/max-width does it through
   stable testid hooks only (no positional selectors, no generated
   classes, nothing hidden). The U16 480px block above is preserved;
   this later block wins where they overlap. Wide labeled tables keep
   their native local scroll. */
@media (max-width: 480px) {{
  [data-testid="stHorizontalBlock"] {{
    flex-direction: column;
  }}

  [data-testid="stColumn"] {{
    flex-basis: 100%;
    max-width: 100%;
  }}

  /* 28px metric values hold on mobile - the stacked full-width cards
     have the room (DESIGN floor is 28px). Overrides the U16 1.25rem
     shrink above by cascade order. */
  [data-testid="stMetricValue"] {{
    font-size: 1.75rem;
  }}

  /* >=44px tap targets (2.75rem at the 16px root) on radio options and
     the other native controls; nothing is hidden or re-DOMed. */
  [data-testid="stRadio"] [role="radiogroup"] label {{
    min-height: 2.75rem;
    align-items: center;
  }}

  [data-testid="stButton"] button,
  [data-testid="stDownloadButton"] button,
  [data-testid="stSelectbox"] [role="combobox"],
  [data-testid="stMultiSelect"] [role="combobox"],
  [data-testid="stTab"],
  [data-testid="stExpander"] summary {{
    min-height: 2.75rem;
  }}

  /* Long unbroken text (metric values, sparkline glyphs, source URLs)
     wraps instead of forcing horizontal page scroll. */
  [data-testid="stMetricValue"],
  [data-testid="stMetricLabel"],
  [data-testid="stCaptionContainer"],
  [data-testid="stMarkdownContainer"] {{
    overflow-wrap: anywhere;
  }}
}}

/* --- U16.3 fold fix: compact Overview card stack (add-only) ------------------ */
/* The DESIGN 16px root + 28px tabular values are taller than the U16 15px
   chrome. The Overview snapshot keeps all four cards + date captions above
   the 1440x900 fold by tightening ONLY the keyed card container's rhythm
   (0.25rem = 4px); the global 0.5rem rule above is preserved verbatim and
   every other page keeps it. The sparkline + provider link share one row
   inside each card (dashboard.py), so the stack is metric / date caption /
   spark+link. Stable keyed-container hook only - no positional selectors,
   nothing hidden. */
.st-key-overview-cards[data-testid="stVerticalBlock"],
.st-key-overview-cards [data-testid="stVerticalBlock"] {{
  gap: 0.25rem;
}}

.st-key-overview-cards [data-testid="stHorizontalBlock"] {{
  gap: 0.5rem;
}}
"""


__all__ = ["dashboard_css"]
