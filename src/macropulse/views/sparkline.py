"""U16 presentation: a decorative unicode trajectory hint for metric cards.

The sparkline is TEXT - eight unicode block glyphs - not a chart
component: NO streamlit/plotly import, no I/O, no clock, no network (a
pure view helper, pinned by tests). Rendered beside an overview headline
metric, it lets the served ten-year window read as a shape at a glance
without adding a fifth Plotly figure to the four trend charts.

Accessibility: the sparkline is DECORATIVE. The authoritative values live
in the metric itself and in the component-free native text summary
(``views.overview.overview_text_summary``); no number is readable only
from the glyphs. A missing observation renders as an explicit gap marker
(a middle dot) at its position - never a block, never interpolated: a gap
is never implied to be bridged (the U04 missing-is-not-zero rule, in
miniature).

Determinism: the same input always yields the same string - no
randomness, no clock, no locale, no formatted floats (a glyph is a
clamped integer index, never a rendered number).
"""

from __future__ import annotations

import math
from collections.abc import Sequence

# Eight bottom-anchored blocks, low -> high (U+2581 .. U+2588).
_BLOCKS = "▁▂▃▄▅▆▇█"

# Gap marker: a middle dot (U+00B7). Visually distinct from every block
# (small, centered, no full-cell fill), so a missing period is never read
# as a low value or as an interpolated segment; a plain space would be
# indistinguishable from padding.
_GAP = "·"

# Flat / single-observation block: the lower-middle of the eight glyphs.
# A level series has no shape to convey; a mid block says "observed,
# level" without fabricating a position inside a nonexistent range.
_FLAT = "▄"


def _observed(value: float | None) -> float | None:
    """The value as a finite float, or None for anything gap-like.

    None, nan, +inf and -inf (and non-numeric junk) are all gaps: a
    non-finite value is never scaled and never rendered as a block.
    """
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def sparkline(values: Sequence[float | None], *, width: int | None = None) -> str:
    """Unicode-block trajectory hint for one series (decorative, pure).

    Observed values map to ``▁▂▃▄▅▆▇█`` scaled between the min and max of
    the OBSERVED values of the rendered positions: glyph index
    ``int(7 * (v - lo) / (hi - lo) + 0.5)`` (half-up; the fraction is
    clamped to [0, 1], so the index always lands in 0..7). Gaps (None or
    non-finite) render ``·`` at their position - never a block, never
    interpolated. A flat series (min == max, including a single
    observation) renders the constant mid block ``▄`` - no division by
    zero. Empty input, or no observed value at all, returns ``""`` (the
    card names the reason; the hint stays silent).

    ``width`` downsamples deterministically when the input is longer:
    ``width >= 2`` picks evenly spaced positions INCLUDING the first and
    the last (index ``int(i * (n - 1) / (width - 1) + 0.5)`` for
    ``i`` in ``0 .. width - 1``); ``width == 1`` picks the middle position
    (``n // 2``); ``width <= 0`` returns ``""``; ``width is None`` or
    ``width >= len(values)`` keeps every position. Scaling then uses the
    observed values of the sampled positions.
    """
    items = list(values)
    if not items:
        return ""
    if width is not None and width <= 0:
        return ""
    n = len(items)
    if width is not None and width < n:
        if width == 1:
            items = [items[n // 2]]
        else:
            items = [items[int(i * (n - 1) / (width - 1) + 0.5)] for i in range(width)]
    parsed = [_observed(v) for v in items]
    observed = [v for v in parsed if v is not None]
    if not observed:
        return ""
    lo, hi = min(observed), max(observed)
    span = hi - lo
    glyphs: list[str] = []
    for v in parsed:
        if v is None:
            glyphs.append(_GAP)
        elif span == 0:
            glyphs.append(_FLAT)
        else:
            frac = (v - lo) / span
            # Extreme floats can overflow the span to inf (frac -> nan);
            # fall back to the middle glyph rather than crash.
            if not 0.0 <= frac <= 1.0:
                frac = 0.5
            glyphs.append(_BLOCKS[int(frac * 7 + 0.5)])
    return "".join(glyphs)


__all__ = ["sparkline"]
