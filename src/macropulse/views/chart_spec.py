"""Pure chart-spec helpers: one series contract for macro AND market (U16.4).

Requirement 5 of the U16.4 chart-system refresh: the trace-shaping and
display-formatting rules the dashboard's line view already honors, lifted
into a module with NO plotly, NO streamlit, NO I/O and NO network - so a
future market series (sessions calendar) reuses the exact same governance
as the macro panel instead of re-deriving it in a second renderer.

Governance carried here (unchanged from S14/S15/U04.1):

- the calendar/adjacency is supplied by SERIES METADATA (``SeriesSpec.
  grid``), never inferred from date arithmetic: a session grid simply
  omits weekend/non-trading dates, so two consecutive sessions are
  adjacent grid positions and no gap is fabricated between them; a macro
  grid carries every served period, so a source-recorded gap stays a gap;
- values are positioned on the grid and stay RAW (no rounding, no
  conversion, no interpolation, no zero-fill): a grid position with no
  served row for that series is OMITTED from ``xs`` (the macro served-row
  semantics of ``assembly.chart_traces``), while a served row whose value
  is ``None`` keeps ``None`` in ``ys`` so the chart draws a gap;
- the latest vintage per (series, period) wins - a revision replaces the
  earlier value explicitly, never silently, and an after-close release
  vintage never creates a new grid position;
- provenance travels per point exactly as the tables carry it (vintage,
  evidence label, quality grade, missing reason);
- mixed units on one axis are an explicit error (``IncompatibleUnitsError``),
  never a silent first-unit pick;
- display formatting (``format_value`` / ``format_change`` /
  ``format_period``) is a RENDER-time decision only: a small nonzero value
  never displays as an exact zero, and full raw precision stays available
  separately (``repr`` on hover/exports) - never lost.

For a macro full-grid fixture ``traces_from_spec`` reproduces
``assembly.chart_traces`` exactly (same dict shape AND values), so the
EXISTING ``views.charts.line_chart`` consumes its traces unchanged - the
module is genuinely reusable, not a parallel rendering path. Nothing here
is wired into the dashboard by this unit (main owns wiring).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from macropulse.views.naming import unit_display
from macropulse.views.overview import PERCENT_UNITS


class IncompatibleUnitsError(ValueError):
    """Mixed unit tokens on one chart axis: an explicit caller error.

    A comparison chart shares ONE y-scale; plotting percent against index
    points on it would fabricate comparability. The message names the
    distinct units so the caller can split the chart or fix the selection.
    """


@dataclass(frozen=True)
class SeriesSpec:
    """One charted series' display contract, supplied by series metadata.

    ``grid`` is the ordered period/session labels FROM METADATA - the
    calendar authority. Adjacency on the chart is grid adjacency: a
    sessions grid omits non-trading dates (consecutive sessions touch,
    no fabricated weekend gap); a macro grid carries the served periods
    (a recorded missing period stays a gap). Frozen: a spec is a value,
    never mutated into a different series mid-render.
    """

    series_id: str
    unit: str  # canonical unit token
    frequency: str  # "annual"|"quarterly"|"monthly"|"session"
    calendar: str  # "macro"|"sessions"
    grid: tuple[str, ...]  # ordered period/session labels FROM METADATA


def validate_unit(units: Iterable[str]) -> str:
    """The single shared unit token, or an explicit error.

    All identical -> return it. Mixed -> ``IncompatibleUnitsError`` naming
    the distinct units (sorted, deterministic). Empty -> ``ValueError``
    ("no units supplied"): nothing to validate is a caller state, never a
    silently unitless axis.
    """
    distinct = sorted(set(units))
    if not distinct:
        raise ValueError("no units supplied")
    if len(distinct) > 1:
        raise IncompatibleUnitsError(
            f"incompatible units on one axis: {', '.join(distinct)}"
        )
    return distinct[0]


def traces_from_spec(
    spec: SeriesSpec,
    observations_by_series: dict[str, list[dict]],
    order: list[str],
) -> list[dict]:
    """Plotly-ready traces positioned on ``spec.grid`` - the assembly shape.

    SAME trace dict shape (and key order) as ``assembly.chart_traces``:
    ``{country, xs, ys, unit, hover:[{vintage, evidence_label,
    quality_grade, missing_reason}]}`` - so the existing ``line_chart``
    consumes the output unchanged. ``country`` carries the series id from
    ``order`` (the macro panel's ISO3; the field name is the assembly
    contract, kept for byte-equality).

    Rules (macro served-row semantics, generalized by the metadata grid):

    - one trace per series in ``order``; a series with no served row on
      the grid is skipped (the assembly empty-country rule);
    - the latest vintage per (series, period) wins (ISO date strings
      compare chronologically; a tie keeps the first row, deterministic);
    - values are positioned on ``spec.grid`` in grid order: a grid
      position with no served row is OMITTED from ``xs``, a served row
      with value ``None`` keeps ``None`` in ``ys`` (a gap, never a zero);
      a served row off the grid is not a chart position (an after-close
      release vintage revises its period's value, never adds a position);
    - raw values, no rounding; ``unit`` is the served rows' single unit
      (``validate_unit`` - mixed units raise, never a silent first pick);
    - hover provenance per point, exactly as the tables carry it.

    For a macro full-grid fixture this equals ``assembly.chart_traces
    (obs, order)`` exactly. For a sessions grid, consecutive sessions are
    adjacent positions - the renderer joins them with no fabricated gap.
    """
    traces: list[dict] = []
    for series_id in order:
        latest: dict[str, dict] = {}
        for row in observations_by_series.get(series_id, []):
            period = row["period"]
            current = latest.get(period)
            if current is None or (row["vintage"] or "") > (current["vintage"] or ""):
                latest[period] = row
        xs: list[str] = []
        ys: list[float | None] = []
        units: list[str] = []
        hover: list[dict] = []
        for period in spec.grid:
            row = latest.get(period)
            if row is None:
                continue  # no served row: the grid position is not on the trace
            xs.append(period)
            ys.append(row["value"])  # raw; a served None stays None (a gap)
            units.append(row["unit"])
            hover.append(
                {
                    "vintage": row["vintage"],
                    "evidence_label": row["evidence_label"],
                    "quality_grade": row["quality_grade"],
                    "missing_reason": row["missing_reason"],
                }
            )
        if not xs:
            continue
        traces.append(
            {
                "country": series_id,
                "xs": xs,
                "ys": ys,
                "unit": validate_unit(units),
                "hover": hover,
            }
        )
    return traces


def format_value(
    value: float | None, unit: str, *, missing_reason: str | None = None
) -> str:
    """Readable value: 2 decimals, trailing zeros stripped, never a fake 0.

    Pinned examples: 4.20 -> "4.2", 4.00 -> "4", 0.001 -> "0.001",
    -0.0 -> "0". ``None`` is named, never blank or zero: "missing
    (<reason>)" with the served reason, else "missing (no record)".

    A small nonzero value (nonzero, but rounds to 0.00 at 2 decimals)
    expands to enough decimals to stay nonzero (max 6) - a real movement
    never displays as an exact zero. The number stays BARE: ``unit`` is
    carried for signature symmetry with ``format_change`` and disclosed
    by the caller's axis title/caption, never suffixed here. Display-only:
    full raw precision stays on hover/exports (``repr``).
    """
    if value is None:
        return (
            f"missing ({missing_reason})" if missing_reason else "missing (no record)"
        )
    decimals = 2
    rounded = round(value, 2)
    if rounded == 0 and value != 0:
        # Small nonzero: expand decimals until the rounding is nonzero
        # (max 6 - the contract's cap; 0.001 -> "0.001").
        for decimals in range(3, 7):
            rounded = round(value, decimals)
            if rounded != 0:
                break
    if rounded == 0:
        return "0"  # true zero, and -0.0 normalized (never "-0")
    text = f"{rounded:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def format_change(delta: float | None, unit: str) -> str:
    """Signed change: always 2 decimals, "pp" for the percent family.

    Pinned examples: +0.20 pp / -0.63 pp; delta == 0 -> "0.00 pp" (no
    sign); a small nonzero delta keeps the ``format_value`` override
    (+0.001 pp). ``None`` -> "n/a" (no comparable prior, never a fabricated
    zero). The suffix is "pp" for the closed ``PERCENT_UNITS`` family (a
    difference between two rates is percentage points), else the unit's
    readable text (``naming.unit_display``). Display-only: full raw
    precision remains available separately (``repr``) - never lost.
    """
    if delta is None:
        return "n/a"
    suffix = "pp" if unit in PERCENT_UNITS else unit_display(unit)
    if delta == 0:
        return f"0.00 {suffix}"  # includes -0.0: an exact zero, unsigned
    decimals = 2
    rounded = round(delta, 2)
    if rounded == 0:
        # Small nonzero override (delta != 0 here): enough decimals to
        # stay nonzero, max 6 - same honesty rule as format_value.
        for decimals in range(3, 7):
            rounded = round(delta, decimals)
            if rounded != 0:
                break
    sign = "+" if rounded > 0 else "-"
    return f"{sign}{abs(rounded):.{decimals}f} {suffix}"


# Month abbreviations and lengths for the pure period parser below - no
# locale, no datetime import: the served stamps are ISO strings and the
# formatting rules are string arithmetic (the contract's "pure string
# parsing"). February's leap rule is the Gregorian one.
_MONTH_ABBR = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
_MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_FREQUENCIES = ("annual", "quarterly", "monthly", "session")


def _days_in_month(year: int, month: int) -> int:
    """Gregorian month length (February 29 on leap years)."""
    if month == 2 and year % 4 == 0 and (year % 100 != 0 or year % 400 == 0):
        return 29
    return _MONTH_DAYS[month - 1]


def format_period(period: str, frequency: str) -> str:
    """Readable period label per frequency, from the served ISO stamp.

    Pinned examples: annual "2025-01-01" -> "2025"; monthly "2026-09-01"
    -> "Sep 2026"; quarterly "2025-04-01" -> "2025 Q2"; session
    "2026-12-14" -> "14 Dec 2026". The served stamp is always YYYY-MM-DD
    (the annual/quarterly/monthly rows carry the period-start date); a
    malformed stamp (shape, or not a real calendar date) or an unknown
    frequency raises ``ValueError`` - a label is never guessed. Pure
    string parsing: no datetime, no locale, no clock.
    """
    if frequency not in _FREQUENCIES:
        raise ValueError(
            f"unknown frequency {frequency!r}; expected one of {_FREQUENCIES}"
        )
    parts = period.split("-")
    if (
        len(parts) != 3
        or len(parts[0]) != 4
        or len(parts[1]) != 2
        or len(parts[2]) != 2
        or not all(p.isascii() and p.isdigit() for p in parts)
    ):
        raise ValueError(f"malformed period {period!r}: expected YYYY-MM-DD")
    year, month, day = (int(p) for p in parts)
    if not 1 <= month <= 12 or not 1 <= day <= _days_in_month(year, month):
        raise ValueError(f"malformed period {period!r}: not a calendar date")
    if frequency == "annual":
        return parts[0]
    if frequency == "quarterly":
        return f"{year} Q{(month - 1) // 3 + 1}"
    if frequency == "monthly":
        return f"{_MONTH_ABBR[month - 1]} {year}"
    return f"{day} {_MONTH_ABBR[month - 1]} {year}"  # session: day month year


__all__ = [
    "IncompatibleUnitsError",
    "SeriesSpec",
    "format_change",
    "format_period",
    "format_value",
    "traces_from_spec",
    "validate_unit",
]
