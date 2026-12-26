"""U16 presentation tests: the decorative sparkline + the chrome CSS density pass.

Grouped as:

1. Sparkline glyph mapping - independently computed block indices for
   known series; gaps, flat/single, negatives, non-finite values.
2. Sparkline width downsampling - deterministic evenly spaced positions,
   endpoints included, gaps kept positional.
3. Sparkline purity - no streamlit/plotly import, no I/O.
4. Chrome CSS - pure deterministic string builder; every first-round
   layout hook and local display fallback preserved; the U16 density hooks present; nothing
   native hidden; colors only from the six imported theme tokens;
   caption leading and metric-value legibility floors.
"""

from __future__ import annotations

import inspect
import re

import macropulse.views.chrome_css as chrome_css_mod
import macropulse.views.sparkline as sparkline_mod
from macropulse.views.chrome_css import dashboard_css
from macropulse.views.sparkline import sparkline
from macropulse.views.theme import (
    ACCENT,
    ACCENT_HOVER,
    BORDER,
    INK,
    INK_SECONDARY,
    SELECTED,
)

# --- sparkline: glyph mapping ------------------------------------------------------


def test_ascending_series_maps_to_independently_computed_blocks() -> None:
    # [1,2,3,4]: lo=1 hi=4 span=3; index = int(7*(v-1)/3 + 0.5):
    #   1 -> int(0.5)=0 (▁), 2 -> int(2.833)=2 (▃),
    #   3 -> int(5.167)=5 (▆), 4 -> int(7.5)=7 (█)
    assert sparkline([1, 2, 3, 4]) == "▁▃▆█"


def test_descending_and_two_point_series() -> None:
    assert sparkline([4, 3, 2, 1]) == "█▆▃▁"
    assert sparkline([0, 1]) == "▁█"
    assert sparkline([1, 0]) == "█▁"


def test_empty_and_all_missing_render_nothing() -> None:
    # no observed value -> the hint stays silent; the card names the reason
    assert sparkline([]) == ""
    assert sparkline([None, None, None]) == ""
    assert sparkline([None, float("nan"), float("inf")]) == ""


def test_single_observed_value_is_the_flat_mid_block() -> None:
    assert sparkline([7.5]) == "▄"
    assert sparkline([None, 2.0, None]) == "·▄·"


def test_flat_series_is_constant_without_division_by_zero() -> None:
    assert sparkline([3.0, 3.0, 3.0]) == "▄▄▄"
    assert sparkline([-2.0, -2.0]) == "▄▄"
    assert sparkline([0.0, 0.0]) == "▄▄"


def test_negative_values_scale_between_observed_extremes() -> None:
    # lo=-4 hi=0 span=4: -4 -> ▁, -2 -> int(7*0.5+0.5)=4 (▅), 0 -> █
    assert sparkline([-4.0, -2.0, 0.0]) == "▁▅█"
    assert sparkline([-1.0, None, 1.0]) == "▁·█"


def test_none_gap_marker_is_present_and_distinct_from_blocks() -> None:
    # a gap is an explicit middle dot at its position - never a block,
    # never an interpolated segment
    line = sparkline([1.0, None, 2.0])
    assert line == "▁·█"
    assert line[1] == "·"
    assert line[1] not in "▁▂▃▄▅▆▇█"  # the gap glyph is never a block


def test_non_finite_values_are_gaps_never_blocks() -> None:
    nan, inf = float("nan"), float("inf")
    assert sparkline([1.0, nan, inf, -inf, 2.0]) == "▁···█"


def test_extreme_float_span_does_not_crash() -> None:
    # hi - lo overflows to inf; the guard must still return a glyph string
    line = sparkline([-1e308, 1e308])
    assert len(line) == 2
    assert all(ch in "▁▂▃▄▅▆▇█" for ch in line)


def test_accepts_any_sequence_of_floats_or_none() -> None:
    assert sparkline((1.0, 2.0)) == "▁█"
    assert sparkline([1, 2]) == "▁█"


# --- sparkline: width downsampling --------------------------------------------------


def test_width_downsamples_evenly_including_endpoints() -> None:
    # n=4: width=2 -> positions 0,3 ([1,4]); width=3 -> 0,2,3 ([1,3,4])
    assert sparkline([1, 2, 3, 4], width=2) == "▁█"
    assert sparkline([1, 2, 3, 4], width=3) == "▁▆█"


def test_width_one_takes_the_middle_position() -> None:
    # n=4 -> index n//2 = 2 (value 3); a single observed value is flat
    assert sparkline([1, 2, 3, 4], width=1) == "▄"


def test_width_at_least_length_keeps_every_position() -> None:
    assert sparkline([1, 2, 3, 4], width=4) == "▁▃▆█"
    assert sparkline([1, 2, 3, 4], width=99) == "▁▃▆█"
    assert sparkline([1, 2, 3, 4], width=None) == "▁▃▆█"


def test_non_positive_width_is_empty() -> None:
    assert sparkline([1, 2, 3], width=0) == ""
    assert sparkline([1, 2, 3], width=-2) == ""


def test_downsampling_is_deterministic_and_keeps_gaps_positional() -> None:
    series = [1.0, None, None, 4.0]
    # width=3 -> positions 0,2,3: the sampled None stays a gap marker
    assert sparkline(series, width=3) == sparkline(series, width=3) == "▁·█"
    assert sparkline(series, width=2) == "▁█"


def test_long_series_downsample_is_stable_across_calls() -> None:
    series = [float(i) for i in range(40)]
    a = sparkline(series, width=10)
    b = sparkline(series, width=10)
    assert a == b
    assert len(a) == 10
    assert a[0] == "▁" and a[-1] == "█"  # endpoints included


# --- sparkline: purity ---------------------------------------------------------------


def test_sparkline_module_is_pure() -> None:
    src = inspect.getsource(sparkline_mod)
    assert "import streamlit" not in src
    assert "import plotly" not in src
    assert "open(" not in src
    assert "requests" not in src


# --- chrome CSS: builder contract -----------------------------------------------------


def test_dashboard_css_returns_a_nonempty_str_deterministically() -> None:
    css = dashboard_css()
    assert isinstance(css, str)
    assert css.strip()
    assert dashboard_css() == css


def test_chrome_css_module_is_pure() -> None:
    src = inspect.getsource(chrome_css_mod)
    assert "import streamlit" not in src
    assert "import plotly" not in src
    assert "open(" not in src
    assert "requests" not in src


def test_first_round_hooks_and_rules_are_preserved() -> None:
    css = dashboard_css()
    for hook in (
        ".stMainBlockContainer",
        '[data-testid="stVerticalBlock"]',
        '[data-testid="stCaptionContainer"]',
        '.stTabs [role="tablist"]',
        '[data-testid="stTab"]',
        '[data-testid="stTab"][aria-selected="true"]',
        '[data-testid="stMultiSelectTagsContainer"] [data-tag]',
        '[data-testid="stSidebar"]',
        '[data-testid="stPlotlyChart"]',
        "font-family: Spectral, Georgia, 'Times New Roman', serif !important;",
        "@media (max-width: 480px)",
    ):
        assert hook in css
    # The local dashboard must never fetch a webfont. Keep the exact H1
    # stack, density and layout contracts independently testable.
    assert re.search(
        r"h1\s*\{\s*font-family: Spectral, Georgia, 'Times New Roman', serif !important;",
        css,
    )
    assert "@import" not in css.lower()
    assert not re.search(r"url\s*\(\s*['\"]?(?:https?:)?//", css, re.IGNORECASE)
    assert "gap: 0.75rem;" in css
    assert "line-height: 1.55;" in css
    assert "padding-top: 2rem;" in css
    assert "background-color: rgba(36, 87, 167, 0.12);" in css


# --- chrome CSS: U16 density hooks ------------------------------------------------------


def test_u16_density_hooks_are_present() -> None:
    css = dashboard_css()
    for hook in (
        '[data-testid="stMetricLabel"]',
        '[data-testid="stMetricValue"]',
        '[data-testid="stMetricDelta"]',
        '[data-testid="stExpander"] summary',
        '[data-testid="stExpanderDetails"]',
    ):
        assert hook in css
    # the tighter rhythm wins by cascade order (the original kept above it)
    assert css.index("gap: 0.75rem;") < css.index("gap: 0.5rem;")
    # the mobile block carries the U16 card / chart-mode-entry comfort rules
    mobile = css.split("@media (max-width: 480px)")[1]
    assert '[data-testid="stMetricValue"]' in mobile
    assert '[data-testid="stRadio"]' in mobile
    assert '[role="radiogroup"]' in mobile


def test_expander_details_have_a_compact_token_separator() -> None:
    css = dashboard_css()
    m = re.search(r'\[data-testid="stExpanderDetails"\]\s*\{([^}]*)\}', css)
    assert m is not None
    body = m.group(1)
    assert "border-top" in body
    assert BORDER in body
    assert "padding" in body


def test_caption_leading_stays_readable() -> None:
    # every caption rule (first-round and U16) keeps line-height >= 1.4
    css = dashboard_css()
    blocks = re.findall(r'\[data-testid="stCaptionContainer"\]\s*\{([^}]*)\}', css)
    assert blocks
    for block in blocks:
        m = re.search(r"line-height:\s*([0-9.]+)", block)
        if m:
            assert float(m.group(1)) >= 1.4


def test_metric_value_stays_legible() -> None:
    # compact, never tiny: >= 1.2rem (18px at the 15px root) in every
    # stMetricValue rule, desktop and mobile alike
    css = dashboard_css()
    blocks = re.findall(r'\[data-testid="stMetricValue"\]\s*\{([^}]*)\}', css)
    assert blocks
    sizes = []
    for block in blocks:
        m = re.search(r"font-size:\s*([0-9.]+)rem", block)
        if m:
            sizes.append(float(m.group(1)))
    assert sizes
    assert min(sizes) >= 1.2


# --- chrome CSS: nothing hidden, policy intact -------------------------------------------


def test_nothing_native_is_hidden() -> None:
    css = dashboard_css()
    compact = re.sub(r"\s+", "", css).lower()
    assert "display:none" not in compact
    assert "visibility:hidden" not in compact


def test_selector_policy_is_respected() -> None:
    css = dashboard_css()
    assert "nth-child" not in css
    assert "nth-of-type" not in css


def test_every_hex_color_is_an_imported_theme_token() -> None:
    css = dashboard_css()
    hexes = set(re.findall(r"#[0-9a-fA-F]{6}\b", css))
    assert hexes  # the tokens are actually used
    assert hexes <= {ACCENT, ACCENT_HOVER, BORDER, INK, INK_SECONDARY, SELECTED}
