"""U16.4 worker B — the NEW pure ``views.chart_spec`` module (requirement 5).

Pins the contract's shared presentation spec against hand-derived constants:
``validate_unit`` (identical / mixed / empty), ``format_value`` /
``format_change`` / ``format_period`` (the pinned examples, small-nonzero,
negative-zero, None-missing, pp vs unit suffix), macro BYTE-EQUALITY
``traces_from_spec == assembly.chart_traces`` on a 3-country monthly fixture
with a gap, and the TSTX second-series reuse fed through the EXISTING
``views.charts.line_chart`` (session adjacency, latest-vintage-wins, no
weekend / after-close grid position, no forward/back-fill, hover provenance).

The TSTX sessions are imported from ``test_u16_3_market_adapter`` (the U16.3
fictional-instrument fixture, reused verbatim — never re-implemented). The
session rows are normalised into the SAME served-observation schema the macro
path uses (period=date, value=close, quality_grade="ungraded",
missing_reason=None): the contract pins the OUTPUT trace/hover shape but not
the session INPUT row schema, and this is the only schema consistent with the
pinned four-field hover provenance (reported as a contract ambiguity).

``views.chart_spec`` is Worker A's NEW module, landing concurrently. Until it
exists every test here fails with an explicit pending-A signal (the module is
imported guarded; an autouse fixture names the dependency) — never a lowered
assertion.
"""

from __future__ import annotations

import json

import pytest
from test_u16_3_market_adapter import (
    NON_TRADING_DATES,
    SYNTHETIC_SESSIONS,
    load_market_test,
)

from macropulse.views import assembly
from macropulse.views.charts import line_chart
from macropulse.views.naming import unit_display
from macropulse.views.overview import PERCENT_UNITS
from macropulse.views.theme import ACCENT

try:
    from macropulse.views import chart_spec as cs
except ModuleNotFoundError:  # Worker A's module is landing concurrently.
    cs = None


@pytest.fixture(autouse=True)
def _chart_spec_landed():
    """Fail (not skip) with an explicit pending-A signal until A's module lands."""
    if cs is None:
        pytest.fail("pending-A: macropulse.views.chart_spec has not landed yet")


# --- validate_unit -------------------------------------------------------------


def test_validate_unit_identical_returns_the_token() -> None:
    assert cs.validate_unit(["percent", "percent", "percent"]) == "percent"
    assert cs.validate_unit(["index_points"]) == "index_points"
    assert cs.validate_unit(iter(["percent_per_year", "percent_per_year"])) == (
        "percent_per_year"
    )


def test_validate_unit_mixed_raises_naming_the_distinct_units() -> None:
    with pytest.raises(cs.IncompatibleUnitsError) as exc:
        cs.validate_unit(["percent", "index_points", "percent"])
    # IncompatibleUnitsError IS a ValueError (contract) and names BOTH units.
    assert isinstance(exc.value, ValueError)
    message = str(exc.value)
    assert "percent" in message
    assert "index_points" in message


def test_validate_unit_empty_raises_no_units_supplied() -> None:
    with pytest.raises(ValueError, match="no units supplied"):
        cs.validate_unit([])


# --- format_value --------------------------------------------------------------


def test_format_value_rounds_two_decimals_and_strips_trailing_zeros() -> None:
    assert cs.format_value(4.213, "percent") == "4.21"
    assert cs.format_value(4.20, "percent") == "4.2"
    assert cs.format_value(4.00, "percent") == "4"


def test_format_value_small_nonzero_and_negative_zero() -> None:
    # A nonzero value that rounds to 0.00 keeps enough decimals to stay nonzero.
    assert cs.format_value(0.001, "percent") == "0.001"
    # Negative zero renders as a plain "0" (never "-0").
    assert cs.format_value(-0.0, "percent") == "0"


def test_format_value_none_missing_with_and_without_reason() -> None:
    assert cs.format_value(None, "percent") == "missing (no record)"
    assert (
        cs.format_value(None, "percent", missing_reason="synthetic_missing_value")
        == "missing (synthetic_missing_value)"
    )


# --- format_change -------------------------------------------------------------


def test_format_change_percent_family_pp_signed_and_zero() -> None:
    assert "percent" in PERCENT_UNITS  # the closed pp family boundary
    assert cs.format_change(0.20, "percent") == "+0.20 pp"
    assert cs.format_change(-0.63, "percent_per_year") == "-0.63 pp"
    # Zero carries NO sign and exactly two decimals.
    assert cs.format_change(0.0, "percent") == "0.00 pp"


def test_format_change_small_nonzero_and_non_percent_unit_suffix() -> None:
    # Small-nonzero override mirrors format_value, with the explicit sign.
    assert cs.format_change(0.001, "percent") == "+0.001 pp"
    # A non-percent unit shows naming.unit_display(unit), never "pp".
    assert "index_points" not in PERCENT_UNITS
    assert cs.format_change(1.5, "index_points") == (
        f"+1.50 {unit_display('index_points')}"
    )
    assert cs.format_change(1.5, "index_points") == "+1.50 index points"


def test_format_change_none_is_na() -> None:
    assert cs.format_change(None, "percent") == "n/a"
    assert cs.format_change(None, "index_points") == "n/a"


# --- format_period -------------------------------------------------------------


def test_format_period_pinned_examples_per_frequency() -> None:
    assert cs.format_period("2025-01-01", "annual") == "2025"
    assert cs.format_period("2026-09-01", "monthly") == "Sep 2026"
    assert cs.format_period("2025-04-01", "quarterly") == "2025 Q2"
    assert cs.format_period("2026-12-14", "session") == "14 Dec 2026"


def test_format_period_malformed_period_or_frequency_raises() -> None:
    with pytest.raises(ValueError):
        cs.format_period("not-a-date", "monthly")
    with pytest.raises(ValueError):
        cs.format_period("2025-13-01", "annual")  # month 13 is not a date
    with pytest.raises(ValueError):
        cs.format_period("2025-01-01", "decadal")  # unknown frequency token


# --- macro byte-equality with assembly.chart_traces ----------------------------


def _mrow(
    country: str,
    period: str,
    value: float | None,
    *,
    vintage: str = "2026-04-25",
    missing: str | None = None,
) -> dict:
    """One served macro observation row (the schema assembly.chart_traces reads).

    ``country_iso3`` is required by assembly.chart_traces (it groups the flat
    served rows by that field); traces_from_spec keys by ``order`` instead and
    ignores the extra field, so carrying it keeps the byte-equality fixture
    valid for BOTH consumers.
    """
    return {
        "country_iso3": country,
        "period": period,
        "value": value,
        "unit": "percent_per_annum",
        "vintage": vintage,
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": missing,
    }


_MACRO_GRID = ("2026-01-01", "2026-02-01", "2026-03-01", "2026-04-01")
_MACRO_ORDER = ["USA", "BRA", "CHN"]


def _macro_obs_by_series() -> dict[str, list[dict]]:
    """3-country monthly fixture: BRA has NO 2026-02 row (a served-row gap) and
    a NULL 2026-03 row; USA/CHN are dense. Hand-derived, never read back."""
    return {
        "USA": [
            _mrow("USA", "2026-01-01", 5.01),
            _mrow("USA", "2026-02-01", 5.02),
            _mrow("USA", "2026-03-01", 5.03),
            _mrow("USA", "2026-04-01", 5.04),
        ],
        "BRA": [
            _mrow("BRA", "2026-01-01", 8.0),
            # 2026-02: no served row at all -> OMITTED from xs.
            _mrow("BRA", "2026-03-01", None, missing="synthetic_missing_value"),
            _mrow("BRA", "2026-04-01", 8.4),
        ],
        "CHN": [
            _mrow("CHN", "2026-01-01", 2.0),
            _mrow("CHN", "2026-02-01", 2.1),
            _mrow("CHN", "2026-03-01", 2.2),
            _mrow("CHN", "2026-04-01", 2.3),
        ],
    }


def _macro_spec() -> object:
    return cs.SeriesSpec(
        series_id="policy_rate",
        unit="percent_per_annum",
        frequency="monthly",
        calendar="macro",
        grid=_MACRO_GRID,
    )


def test_macro_traces_from_spec_byte_equal_assembly_with_gap() -> None:
    obs_by = _macro_obs_by_series()
    flat = [row for rows in obs_by.values() for row in rows]
    traces = cs.traces_from_spec(_macro_spec(), obs_by, _MACRO_ORDER)
    expected = assembly.chart_traces(flat, _MACRO_ORDER)
    # Full dict equality AND byte-equal JSON (the contract's byte-equality pin).
    assert traces == expected
    assert json.dumps(traces, sort_keys=True) == json.dumps(expected, sort_keys=True)
    # The gap is a OMITTED grid position; the NULL row keeps None in ys.
    bra = next(t for t in traces if t["country"] == "BRA")
    assert bra["xs"] == ["2026-01-01", "2026-03-01", "2026-04-01"]
    assert bra["ys"] == [8.0, None, 8.4]
    assert bra["hover"][1]["missing_reason"] == "synthetic_missing_value"


def test_macro_traces_latest_vintage_per_period_wins() -> None:
    obs_by = _macro_obs_by_series()
    # An OLDER vintage for USA 2026-03 must lose to the served latest (5.03).
    obs_by["USA"].append(_mrow("USA", "2026-03-01", 5.99, vintage="2026-02-25"))
    traces = cs.traces_from_spec(_macro_spec(), obs_by, _MACRO_ORDER)
    # assembly.chart_traces takes the latest-vintage payload (one row per cell).
    latest_flat = [row for rows in _macro_obs_by_series().values() for row in rows]
    assert traces == assembly.chart_traces(latest_flat, _MACRO_ORDER)
    usa = next(t for t in traces if t["country"] == "USA")
    march = usa["xs"].index("2026-03-01")
    assert usa["ys"][march] == 5.03
    assert usa["hover"][march]["vintage"] == "2026-04-25"


# --- TSTX second-series reuse (session grid) through the EXISTING line_chart ---


def _session_row(s: dict) -> dict:
    """Normalise a fictional TSTX session into the served-observation schema."""
    return {
        "period": s["date"],
        "value": s["close"],
        "unit": "index points",
        "vintage": s["vintage"],
        "evidence_label": s["evidence_label"],
        "quality_grade": "ungraded",
        "missing_reason": None,
    }


_TSTX_GRID = ("2026-12-14", "2026-12-15")


def _tstx_spec() -> object:
    return cs.SeriesSpec(
        series_id="TSTX",
        unit="index points",
        frequency="session",
        calendar="sessions",
        grid=_TSTX_GRID,
    )


def _tstx_traces() -> list[dict]:
    obs_by = {"TSTX": [_session_row(s) for s in SYNTHETIC_SESSIONS]}
    return cs.traces_from_spec(_tstx_spec(), obs_by, ["TSTX"])


def test_tstx_session_spec_grid_latest_vintage_and_no_imputation() -> None:
    traces = _tstx_traces()
    assert len(traces) == 1
    t = traces[0]
    assert t["country"] == "TSTX"
    assert t["unit"] == "index points"
    assert t["xs"] == list(_TSTX_GRID)
    # Latest-vintage-wins: the 2026-12-16 revision (100.25) beats 100.0;
    # independently cross-checked against the U16.3 adapter envelope.
    result = load_market_test([dict(s) for s in SYNTHETIC_SESSIONS])
    assert t["ys"] == [v["close"] for v in result.values] == [100.25, 101.5]
    # Weekend non-trading dates are NOT grid positions (no fabricated gap).
    for date in NON_TRADING_DATES:
        assert date not in t["xs"]
    # The after-close release vintage (2026-12-16) creates NO new grid position.
    assert "2026-12-16" not in t["xs"]
    assert len(t["xs"]) == 2
    # No back-fill (12-15 stays 101.5) and no forward-fill (12-14 is 100.25).
    assert t["ys"][1] == 101.5
    assert t["ys"][0] == 100.25
    # Four-field hover provenance preserved; the revision vintage travels.
    assert t["hover"][0] == {
        "vintage": "2026-12-16",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    assert t["hover"][1]["vintage"] == "2026-12-15"


def test_tstx_line_chart_three_display_modes_segments_and_bridges() -> None:
    traces = _tstx_traces()
    ys = traces[0]["ys"]
    # Two adjacent observed sessions -> exactly ONE analytical segment, and
    # NO bridge (bridge_pairs needs a missing interval between observed ends).
    assert assembly.connected_observed_pairs(ys) == [(0, 1)]
    assert assembly.bridge_pairs(ys) == []
    assert assembly.isolated_point_indices(traces[0]["xs"], ys) == []

    def _fig(mode: str) -> dict:
        return line_chart(
            traces, "TEST Equity Index (TSTX)", "index points", display_mode=mode
        ).to_plotly_json()

    def _analytical(j: dict) -> list[dict]:
        return [
            t
            for t in j["data"]
            if t.get("mode") == "lines" and t.get("hoverinfo") != "skip"
        ]

    def _bridges(j: dict) -> list[dict]:
        return [t for t in j["data"] if t.get("hoverinfo") == "skip"]

    continuous = _fig("continuous_segments")
    assert len(_analytical(continuous)) == 1
    assert _analytical(continuous)[0]["connectgaps"] is False
    assert _bridges(continuous) == []
    assert len(continuous["data"]) == 1  # no isolated-marker trace either

    connect_all = _fig("connect_all")
    assert _bridges(connect_all) == []  # no separated observations to bridge
    assert len(connect_all["data"]) == 1
    # The analytical line is unchanged from the default mode.
    assert _analytical(connect_all)[0]["x"] == _analytical(continuous)[0]["x"]
    assert _analytical(connect_all)[0]["y"] == _analytical(continuous)[0]["y"]

    observed = _fig("observed_points")
    assert len(observed["data"]) == 1
    assert observed["data"][0]["mode"] == "markers"
    assert observed["data"][0]["x"] == list(_TSTX_GRID)
    assert observed["data"][0]["y"] == [100.25, 101.5]
    assert not any(t.get("mode") == "lines" for t in observed["data"])


def test_tstx_line_chart_hover_provenance_preserved() -> None:
    traces = _tstx_traces()
    j = line_chart(traces, "TEST Equity Index (TSTX)", "index points").to_plotly_json()
    # Single series wears the brand accent (entity hue carries no information
    # when nothing is compared) and no legend entry.
    assert j["data"][0]["line"]["color"] == ACCENT
    assert j["data"][0]["showlegend"] is False
    # Raw-mode customdata is the pinned three-column provenance row; the value
    # rides on y at FULL precision (never display-rounded).
    assert j["data"][0]["customdata"] == [
        ["2026-12-16", "synthetic", "ungraded"],
        ["2026-12-15", "synthetic", "ungraded"],
    ]
    assert j["data"][0]["y"] == [100.25, 101.5]
