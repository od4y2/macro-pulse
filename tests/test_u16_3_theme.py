"""U16.3 theme tests: the DESIGN.md chrome refresh (scoped, pure).

Grouped as:

1. Chrome tokens - the DESIGN.md hexes, GRID/BASELINE hairlines kept,
   mirrored in .streamlit/config.toml at a 16px root.
2. The frozen layer - the validated entity palette (COUNTRY_COLORS /
   relief) unchanged; the heatmap ramp token-derived, strictly
   light-to-dark, lowest stop tinted (missing != zero).
3. Chrome CSS - 28px tabular metric values, 14px labels, the <=480px
   one-column stack, >=44px tap targets, add-only cascade, selector
   policy intact.
4. WCAG AA - computed contrast ratios >= 4.5:1 for ink / secondary /
   accent on the page and on the white surface.
5. Purity - importing theme/chrome_css pulls in no streamlit/plotly
   (fresh subprocess, sys.modules check).

No Streamlit, no Plotly, no I/O beyond reading config.toml and the
purity subprocess - safe to run anywhere the package imports.
"""

from __future__ import annotations

import itertools
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from macropulse.scope import COUNTRIES
from macropulse.views import theme
from macropulse.views.chrome_css import dashboard_css

ROOT = Path(__file__).resolve().parents[1]

# DESIGN.md palette (prompts/MacroPulse_Review/DESIGN.md), verbatim.
DESIGN_TOKENS = {
    "ACCENT": "#1956A3",
    "ACCENT_HOVER": "#134A8C",
    "PAGE": "#F6F8FB",
    "SURFACE": "#FFFFFF",
    "INK": "#14283F",
    "INK_SECONDARY": "#43566D",
    "SELECTED": "#E7EEF7",
    "BORDER": "#D8DEE7",
}


# --- color math (computed here, never eyeballed) ------------------------------------


def _relative_luminance(hex_color: str) -> float:
    """WCAG relative luminance of a #RRGGBB hex."""
    h = hex_color.lstrip("#")
    channels = []
    for i in (0, 2, 4):
        c = int(h[i : i + 2], 16) / 255.0
        channels.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast_ratio(a: str, b: str) -> float:
    la, lb = _relative_luminance(a), _relative_luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def _config() -> dict:
    with (ROOT / ".streamlit" / "config.toml").open("rb") as fh:
        return tomllib.load(fh)


def _mobile_blocks(css: str) -> list[str]:
    # Inner rules close indented; the media block's own brace sits at
    # column 0, so this captures each 480px block whole.
    return re.findall(r"@media \(max-width: 480px\) \{(.*?)\n\}", css, flags=re.DOTALL)


# --- 1. chrome tokens: DESIGN hexes --------------------------------------------------


@pytest.mark.parametrize(("token", "expected"), sorted(DESIGN_TOKENS.items()))
def test_chrome_tokens_match_design(token: str, expected: str) -> None:
    assert getattr(theme, token) == expected


def test_grid_and_baseline_keep_cool_hairlines() -> None:
    # explicitly NOT part of the refresh: the chart hairlines stay put
    assert theme.GRID == "#E7EBF0"
    assert theme.BASELINE == "#DCE2EA"


@pytest.mark.parametrize(
    ("keys", "expected"),
    [
        (("theme", "primaryColor"), DESIGN_TOKENS["ACCENT"]),
        (("theme", "linkColor"), DESIGN_TOKENS["ACCENT"]),
        (("theme", "backgroundColor"), DESIGN_TOKENS["PAGE"]),
        (("theme", "textColor"), DESIGN_TOKENS["INK"]),
        (("theme", "secondaryBackgroundColor"), "#EEF2F7"),
        (("theme", "borderColor"), DESIGN_TOKENS["BORDER"]),
        (("theme", "codeTextColor"), DESIGN_TOKENS["INK_SECONDARY"]),
        (("theme", "sidebar", "backgroundColor"), "#EEF2F7"),
        (("theme", "sidebar", "textColor"), DESIGN_TOKENS["INK"]),
        (("theme", "sidebar", "borderColor"), DESIGN_TOKENS["BORDER"]),
    ],
)
def test_config_mirrors_chrome_tokens(keys: tuple[str, ...], expected: str) -> None:
    node: object = _config()
    for key in keys:
        assert isinstance(node, dict)
        node = node[key]
    assert node == expected


def test_config_16px_root_light_headless_heading_sizes_kept() -> None:
    cfg = _config()
    assert cfg["theme"]["baseFontSize"] == 16
    assert cfg["theme"]["base"] == "light"
    assert cfg["server"]["headless"] is True
    assert cfg["theme"]["headingFontSizes"] == ["34px", "19px", "18px"]


# --- 2. the frozen layer: entity palette + heatmap ramp ------------------------------


def test_country_colors_unchanged_ten_validated_hues() -> None:
    assert len(theme.COUNTRY_COLORS) == 10
    assert set(theme.COUNTRY_COLORS) == {c.iso3 for c in COUNTRIES}
    # spot-checks against the recorded S18 validation sequence
    assert theme.COUNTRY_COLORS["USA"] == "#9d2244"  # claret
    assert theme.COUNTRY_COLORS["CHN"] == "#0e95a6"  # teal
    assert theme.COUNTRY_COLORS["ZAF"] == "#b8912a"  # amber
    assert theme.COUNTRY_COLORS["MEX"] == "#17a6b3"  # teal-light
    assert len(set(theme.COUNTRY_COLORS.values())) == 10


def test_relief_texture_unchanged() -> None:
    assert theme.RELIEF_DASH == {"ZAF": "dash", "MEX": "dot"}
    assert theme.RELIEF_SYMBOL == {"ZAF": "diamond", "MEX": "square"}


def test_heatmap_stops_are_current_chrome_tokens() -> None:
    allowed = {
        theme.SURFACE,
        theme.PAGE,
        theme.SELECTED,
        theme.BORDER,
        theme.GRID,
        theme.BASELINE,
        theme.INK,
        theme.INK_SECONDARY,
        theme.ACCENT,
        theme.ACCENT_HOVER,
    }
    positions = [p for p, _c in theme.HEATMAP_COLORSCALE]
    assert positions == sorted(set(positions))
    assert positions[0] == 0.0
    assert positions[-1] == 1.0
    for _p, color in theme.HEATMAP_COLORSCALE:
        assert color in allowed  # no new hexes / hue families
    # the U16.3 verified ramp: INK_SECONDARY is now darker than ACCENT,
    # so the dark end runs ACCENT -> ACCENT_HOVER (still one blue family)
    assert [c for _p, c in theme.HEATMAP_COLORSCALE] == [
        theme.SELECTED,
        theme.BORDER,
        theme.ACCENT,
        theme.ACCENT_HOVER,
    ]


def test_heatmap_lightness_strictly_monotonic_light_to_dark() -> None:
    luminances = [_relative_luminance(c) for _p, c in theme.HEATMAP_COLORSCALE]
    assert all(a > b for a, b in itertools.pairwise(luminances))


def test_heatmap_lowest_stop_is_tinted_not_white() -> None:
    # missing != zero: a real 0.0 must never render the white of a blank cell
    lowest = theme.HEATMAP_COLORSCALE[0][1]
    assert lowest != "#FFFFFF"
    assert lowest != theme.SURFACE
    assert _relative_luminance(lowest) < _relative_luminance(theme.SURFACE)


# --- 3. chrome CSS: DESIGN typography + mobile stack ---------------------------------


def test_metric_value_is_28px_with_tabular_digits() -> None:
    css = dashboard_css()
    assert "1.75rem" in css
    assert "tabular-nums" in css
    blocks = re.findall(r'\[data-testid="stMetricValue"\]\s*\{([^}]*)\}', css)
    assert any(
        "font-size: 1.75rem" in b and "font-variant-numeric: tabular-nums" in b
        for b in blocks
    )
    # every metric-value rule stays legible (>= 1.2rem), desktop and mobile
    for b in blocks:
        m = re.search(r"font-size:\s*([0-9.]+)rem", b)
        if m:
            assert float(m.group(1)) >= 1.2


def test_metric_label_is_14px() -> None:
    css = dashboard_css()
    blocks = re.findall(
        r'\[data-testid="stMetricLabel"\] \[data-testid="stMarkdownContainer"\]'
        r"\s*\{([^}]*)\}",
        css,
    )
    assert any("font-size: 0.875rem" in b for b in blocks)


def test_mobile_stacks_columns_to_one_without_hiding_anything() -> None:
    css = dashboard_css()
    blocks = _mobile_blocks(css)
    assert blocks
    stack = "\n".join(b for b in blocks if '[data-testid="stHorizontalBlock"]' in b)
    m = re.search(r'\[data-testid="stHorizontalBlock"\]\s*\{([^}]*)\}', stack)
    assert m is not None
    assert "flex-direction: column" in m.group(1)
    m = re.search(r'\[data-testid="stColumn"\]\s*\{([^}]*)\}', stack)
    assert m is not None
    assert "flex-basis: 100%" in m.group(1)
    assert "max-width: 100%" in m.group(1)
    # the stack is flex-based, never display:none / visibility:hidden
    compact = re.sub(r"\s+", "", css).lower()
    assert "display:none" not in compact
    assert "visibility:hidden" not in compact


def test_mobile_tap_targets_at_least_44px() -> None:
    css = dashboard_css()
    mobile = "\n".join(_mobile_blocks(css))
    rules = re.findall(
        r'\[data-testid="stRadio"\] \[role="radiogroup"\] label\s*\{([^}]*)\}',
        mobile,
    )
    assert rules
    # the cascade winner is the LAST radio-label rule: >= 44px at the 16px root
    size = re.search(r"min-height:\s*([0-9.]+)rem", rules[-1])
    assert size is not None
    assert float(size.group(1)) * 16 >= 44  # 2.75rem at the 16px root
    # the later U16.3 rule wins over the preserved U16 2.25rem rule
    assert css.index("min-height: 2.25rem;") < css.index("min-height: 2.75rem;")


def test_mobile_overflow_wrap_anywhere() -> None:
    mobile = "\n".join(_mobile_blocks(dashboard_css()))
    assert "overflow-wrap: anywhere" in mobile


def test_selector_policy_no_nth_child_no_generated_classes() -> None:
    css = dashboard_css()
    assert "nth-child" not in css
    assert "nth-of-type" not in css
    assert re.search(r"\.css-[0-9a-z]+", css) is None  # emotion css-xxxx
    assert re.search(r"\.e[0-9a-z]{6,}", css) is None  # emotion e1xxxx


def test_first_round_declarations_preserved_overrides_win_by_cascade() -> None:
    css = dashboard_css()
    for literal in (
        "gap: 0.75rem;",
        "line-height: 1.55;",
        "padding-top: 2rem;",
        "background-color: rgba(36, 87, 167, 0.12);",  # old accent, verbatim
    ):
        assert literal in css
    assert css.index("gap: 0.75rem;") < css.index("gap: 0.5rem;")
    # the refreshed accent wash is ADDED later (token-derived), never edited in
    r, g, b = (int(theme.ACCENT[i : i + 2], 16) for i in (1, 3, 5))
    new_wash = f"background-color: rgba({r}, {g}, {b}, 0.12);"
    assert new_wash in css
    assert css.index("rgba(36, 87, 167, 0.12)") < css.index(new_wash)


def test_css_hexes_only_from_the_imported_chrome_tokens() -> None:
    css = dashboard_css()
    hexes = set(re.findall(r"#[0-9a-fA-F]{6}\b", css))
    assert hexes  # the tokens are actually used
    assert hexes <= {
        theme.ACCENT,
        theme.ACCENT_HOVER,
        theme.BORDER,
        theme.INK,
        theme.INK_SECONDARY,
        theme.SELECTED,
    }


# --- 4. WCAG AA contrast (computed) ---------------------------------------------------


@pytest.mark.parametrize(
    ("foreground", "background"),
    [
        ("INK", "PAGE"),
        ("INK_SECONDARY", "PAGE"),
        ("ACCENT", "PAGE"),  # links wear linkColor == ACCENT
        ("INK", "SURFACE"),
        ("INK_SECONDARY", "SURFACE"),  # chart ticks/captions on the white plot
        ("ACCENT", "SURFACE"),
        ("ACCENT", "SELECTED"),  # multiselect chip text
        ("ACCENT_HOVER", "SELECTED"),  # expander hover summary text
    ],
)
def test_wcag_aa_contrast_at_least_4_5(foreground: str, background: str) -> None:
    ratio = _contrast_ratio(getattr(theme, foreground), getattr(theme, background))
    assert ratio >= 4.5, f"{foreground} on {background}: {ratio:.2f} < 4.5"


# --- 5. import purity (fresh subprocess) ----------------------------------------------


def test_importing_theme_and_chrome_css_pulls_no_streamlit_or_plotly() -> None:
    code = (
        "import sys\n"
        "import macropulse.views.theme\n"
        "import macropulse.views.chrome_css\n"
        "bad = [m for m in sys.modules if m.split('.')[0] in ('streamlit', 'plotly')]\n"
        "assert not bad, bad\n"
        "print('PURE')\n"
    )
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "PURE" in proc.stdout
