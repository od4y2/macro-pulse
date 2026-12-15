"""U07 Research Lab — scatter figure pins + pairing labels/summary exact strings.

Phase 1 pins ``scatter_chart`` on an ISOLATED SYNTHETIC sample
(evidence_label="synthetic"): raw paired values, one trace per country in
entity color + relief symbol, the pinned nine-column customdata audit row,
a full-pair hover (both legs' period/value/unit/vintage/evidence/quality at
FULL precision), empty-raises, and the EXCLUDED-chart-type policy (no
``display_mode`` parameter, no episode bands - contrasted against
``line_chart``, which does band the same calendar window).

Phase 2 pins the labels/summary appends verbatim: PAIRING_NOTE / LAG_NOTE /
CROSS_SECTION_NOTE (exact contract strings), pair_caption,
frequency_incompatibility_message, aggregation_note, empty_pair_message and
pair_text_summary (SUMMARY_PREAMBLE first, honest zero-pair naming, full
precision, association-not-causation + serial-correlation caveat).

Independence: the pairing engine (views.pairing) is built concurrently and
tested in tests/test_pairing.py; NOTHING here imports it. The stand-ins are
``types.SimpleNamespace`` objects exposing the EXACT pinned
PairedPoint/PairExclusion/PairSample fields (evidence/U07/contract.md), so
these pins hold regardless of the engine's progress. Every expectation is
calculated independently from the fixture values and the pinned contract
strings - never read back from the code under test.
"""

from __future__ import annotations

import inspect
from collections import Counter
from types import SimpleNamespace

import pytest

import macropulse.views.charts as charts_mod
import macropulse.views.labels as labels_mod
import macropulse.views.summary as summary_mod
from macropulse.views.charts import line_chart, scatter_chart
from macropulse.views.labels import (
    CROSS_SECTION_NOTE,
    LAG_NOTE,
    PAIRING_NOTE,
    aggregation_note,
    empty_pair_message,
    frequency_incompatibility_message,
    pair_caption,
)
from macropulse.views.summary import SUMMARY_PREAMBLE, pair_text_summary
from macropulse.views.theme import (
    COUNTRY_COLORS,
    MARKER_OUTLINE_WIDTH,
    MARKER_SIZE_ISOLATED,
    SURFACE,
    marker_symbol,
    series_style,
)

# --- synthetic stand-ins (EXACT pinned PairedPoint/PairSample fields) ----------


def _point(**overrides: object) -> SimpleNamespace:
    """One PairedPoint-shaped stand-in. Both legs observed (a pair exists
    only then); every provenance field synthetic and isolated."""
    base: dict[str, object] = {
        "country_iso3": "USA",
        "x_period": "2019-01-01",
        "y_period": "2020-01-01",
        "x_value": 5.25,
        "y_value": 2.125,
        "x_unit": "percent",
        "y_unit": "percent_per_year",
        "x_vintage": "2026-01-25",
        "y_vintage": "2026-01-25",
        "x_evidence_label": "synthetic",
        "y_evidence_label": "synthetic",
        "x_quality_grade": "ungraded",
        "y_quality_grade": "ungraded",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 1,
        "frequency": "annual",
        "mode": "time_series",
        "aggregation": None,
        "x_aggregation_n": None,
        "y_aggregation_n": None,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _exclusion(**overrides: object) -> SimpleNamespace:
    """One PairExclusion-shaped stand-in (closed reason vocabulary)."""
    base: dict[str, object] = {
        "country_iso3": "USA",
        "y_period": "2021-01-01",
        "x_period": "2020-01-01",
        "leg": "x",
        "reason": "x_no_record",
        "detail": "X period 2020-01-01 has no record (synthetic fixture)",
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _sample(**overrides: object) -> SimpleNamespace:
    """A PairSample-shaped stand-in: USA annual unemployment (X, level) vs
    CPI inflation (Y, level), k=1, two pairs (2020 and 2021 Y periods)."""
    base: dict[str, object] = {
        "mode": "time_series",
        "x_indicator": "unemployment_rate",
        "y_indicator": "cpi_inflation",
        "x_transform": "level",
        "y_transform": "level",
        "lag_steps": 1,
        "frequency": "annual",
        "vintage_policy": "latest",
        "aggregation": None,
        "x_unit": "percent",
        "y_unit": "percent_per_year",
        "date_range": ("2020-01-01", "2021-01-01"),
        "countries": ("USA",),
        "points": (
            _point(),
            _point(
                x_period="2020-01-01", y_period="2021-01-01", x_value=4.5, y_value=1.75
            ),
        ),
        "exclusions": (),
        "matched_y_periods": ("2020-01-01", "2021-01-01"),
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _two_points() -> list[SimpleNamespace]:
    return [
        _point(),
        _point(x_period="2020-01-01", y_period="2021-01-01", x_value=4.5, y_value=1.75),
    ]


# --- phase 1: scatter_chart figure pins ----------------------------------------


def test_scatter_empty_points_raises() -> None:
    with pytest.raises(ValueError, match="at least one paired point"):
        scatter_chart([], "T", "X", "Y")


def test_scatter_single_country_figure_identity() -> None:
    fig = scatter_chart(
        _two_points(),
        "Phillips curve · USA",
        "Unemployment rate (%)",
        "Consumer price inflation (% per year)",
    )
    j = fig.to_plotly_json()
    assert len(j["data"]) == 1
    t = j["data"][0]
    assert t["type"] == "scatter"
    assert t["mode"] == "markers"
    assert t["name"] == "USA"
    # RAW paired values, in sample order, never rounded or converted.
    assert t["x"] == [5.25, 4.5]
    assert t["y"] == [2.125, 1.75]
    # One country: no legend box (identity rides the trace name + caption).
    assert t["showlegend"] is False
    assert t["marker"]["color"] == COUNTRY_COLORS["USA"]
    assert t["marker"]["color"] == series_style("USA", False)["color"]
    assert t["marker"]["symbol"] == marker_symbol("USA") == "circle"
    assert t["marker"]["size"] == MARKER_SIZE_ISOLATED
    assert t["marker"]["line"] == {
        "color": SURFACE,
        "width": MARKER_OUTLINE_WIDTH,
    }
    layout = j["layout"]
    assert layout["title"]["text"] == "Phillips curve · USA"
    assert layout["yaxis"]["title"]["text"] == "Consumer price inflation (% per year)"
    assert layout["xaxis"]["title"]["text"] == "Unemployment rate (%)"
    assert layout["plot_bgcolor"] == SURFACE


def test_scatter_multi_country_entity_colors_symbols_legend() -> None:
    # Interleaved input: traces group by country in FIRST-APPEARANCE order
    # and keep each country's point order.
    points = [
        _point(country_iso3="USA"),
        _point(country_iso3="ZAF", x_value=6.5, y_value=3.25),
        _point(
            country_iso3="USA",
            x_period="2020-01-01",
            y_period="2021-01-01",
            x_value=4.5,
            y_value=1.75,
        ),
        _point(country_iso3="MEX", x_value=7.0, y_value=4.0),
        _point(
            country_iso3="ZAF",
            x_period="2020-01-01",
            y_period="2021-01-01",
            x_value=6.0,
            y_value=2.5,
        ),
    ]
    fig = scatter_chart(points, "T", "X", "Y")
    j = fig.to_plotly_json()
    assert [t["name"] for t in j["data"]] == ["USA", "ZAF", "MEX"]
    usa, zaf, mex = j["data"]
    assert usa["x"] == [5.25, 4.5]
    assert zaf["x"] == [6.5, 6.0]
    assert mex["x"] == [7.0]
    for t in j["data"]:
        assert t["mode"] == "markers"
        assert t["showlegend"] is True  # legend when >1 country
        assert t["marker"]["color"] == COUNTRY_COLORS[t["name"]]
        assert t["marker"]["symbol"] == marker_symbol(t["name"])
    # Relief shapes for the validator-flagged countries (hue-independent).
    assert zaf["marker"]["symbol"] == "diamond"
    assert mex["marker"]["symbol"] == "square"
    # Every customdata row's country column matches its trace.
    for t in j["data"]:
        assert all(row[0] == t["name"] for row in t["customdata"])


def test_scatter_customdata_nine_column_full_pair_audit() -> None:
    p = _point(x_vintage="2025-12-01", y_vintage="2026-01-25")
    fig = scatter_chart([p], "T", "X", "Y")
    row = fig.to_plotly_json()["data"][0]["customdata"][0]
    assert row == [
        "USA",
        "2019-01-01",
        "2020-01-01",
        "2025-12-01",
        "2026-01-25",
        "synthetic",
        "synthetic",
        "ungraded",
        "ungraded",
    ]
    assert len(row) == 9
    # Isolated synthetic fixture: both legs' evidence labels are synthetic.
    assert row[5] == row[6] == "synthetic"


def test_scatter_hover_discloses_full_pair_at_full_precision() -> None:
    xv = 1.0 / 3.0
    yv = 2.0 / 3.0
    fig = scatter_chart([_point(x_value=xv, y_value=yv)], "T", "X", "Y")
    t = fig.to_plotly_json()["data"][0]
    assert t["hovertemplate"] == (
        "%{hovertext}<br>"
        "X period: %{customdata[1]}<br>"
        "Y period: %{customdata[2]}<br>"
        "vintage: X %{customdata[3]} · Y %{customdata[4]}<br>"
        "evidence: X %{customdata[5]} · Y %{customdata[6]}<br>"
        "quality: X %{customdata[7]} · Y %{customdata[8]}"
        "<extra>%{fullData.name}</extra>"
    )
    # Values + units at FULL precision (repr), per point - never rounded.
    assert t["hovertext"][0] == f"X: {xv!r} %<br>Y: {yv!r} % per year"
    assert "0.3333333333333333" in t["hovertext"][0]
    assert "0.6666666666666666" in t["hovertext"][0]
    # Both legs' periods/vintages/evidence/quality ride the customdata audit.
    for i in range(1, 9):
        assert f"%{{customdata[{i}]}}" in t["hovertemplate"]


def test_scatter_takes_no_display_mode() -> None:
    params = list(inspect.signature(scatter_chart).parameters)
    assert params == ["points", "title", "xaxis_title", "yaxis_title"]
    with pytest.raises(TypeError):
        scatter_chart([_point()], "T", "X", "Y", display_mode="observed_points")


def test_scatter_draws_no_episode_bands_where_line_chart_does() -> None:
    xs = ["2019-01-01", "2020-01-01", "2021-01-01"]
    trace = {
        "country": "USA",
        "xs": xs,
        "ys": [5.0, 6.0, 5.5],
        "unit": "percent",
        "hover": [
            {
                "vintage": "2026-01-25",
                "evidence_label": "synthetic",
                "quality_grade": "ungraded",
                "missing_reason": None,
            }
            for _ in xs
        ],
    }
    # Sanity: the SAME calendar window DOES band on the line view (2020
    # episode), so the scatter assertion below detects a real exclusion.
    line_fig = line_chart([trace], "T", "U")
    assert len(line_fig.layout.shapes) > 0
    # Scatter: EXCLUDED chart type - no episode bands, no annotations.
    fig = scatter_chart(_two_points(), "T", "X", "Y")
    assert len(fig.layout.shapes) == 0
    assert len(fig.layout.annotations) == 0


def test_scatter_raw_values_never_rounded_or_converted() -> None:
    xv = 0.1 + 0.2  # 0.30000000000000004 - full precision survives
    yv = -1.0 / 3.0  # negative stays negative, never shifted or clamped
    big = 123456789.123456789
    points = [_point(x_value=xv, y_value=yv), _point(x_value=big, y_value=2.0)]
    t = scatter_chart(points, "T", "X", "Y").to_plotly_json()["data"][0]
    assert t["x"] == [xv, big]
    assert t["y"] == [yv, 2.0]
    assert repr(xv) in t["hovertext"][0]
    assert repr(yv) in t["hovertext"][0]


def test_scatter_visible_point_count_equals_sample_points() -> None:
    points = [
        _point(),
        _point(country_iso3="ZAF", x_value=6.5, y_value=3.25),
        _point(x_period="2020-01-01", y_period="2021-01-01", x_value=4.5, y_value=1.75),
        _point(country_iso3="ZAF", x_value=6.0, y_value=2.5),
    ]
    j = scatter_chart(points, "T", "X", "Y").to_plotly_json()
    visible = [(x, y) for t in j["data"] for x, y in zip(t["x"], t["y"], strict=True)]
    assert len(visible) == len(points)
    assert Counter(visible) == Counter((p.x_value, p.y_value) for p in points)


def test_scatter_dict_and_object_points_build_identical_figures() -> None:
    p = _point()
    fig_obj = scatter_chart([p], "T", "X", "Y")
    fig_dict = scatter_chart([vars(p).copy()], "T", "X", "Y")
    assert fig_obj.to_plotly_json() == fig_dict.to_plotly_json()


def test_charts_module_does_not_import_streamlit() -> None:
    src = inspect.getsource(charts_mod)
    assert "import streamlit" not in src


# --- phase 2: labels exact-string pins ------------------------------------------


def test_pairing_note_exact() -> None:
    assert PAIRING_NOTE == (
        "Each point is one auditable pair: X at t-k paired with Y at t (positive k). "
        "Transforms are applied before pairing on exact calendar keys; missing legs "
        "are excluded, never filled. Association is not causation; time-series pairs "
        "are serially correlated, so treat any pattern as descriptive, not inference."
    )


def test_lag_note_exact() -> None:
    assert LAG_NOTE == (
        "Lag k (frequency steps): X is taken k steps before Y. k=0 pairs the same "
        "period. Calendar keys are exact (a missing month breaks the pair); pairs "
        "never shift by row number across a gap."
    )


def test_cross_section_note_exact() -> None:
    assert CROSS_SECTION_NOTE == (
        "Cross-sectional sample: one pair per economy at a single common observed "
        "period (lag forced to 0). This is not a within-country time series."
    )


def test_pair_caption_exact_lines() -> None:
    text = pair_caption(_sample())
    assert text.split("  \n") == [
        "**Mode** Within-country time series",
        "**X** Unemployment rate (%) — transform Level (raw)",
        "**Y** Consumer price inflation (% per year) — transform Level (raw)",
        "**Lag** k=1 annual step — X at t-k paired with Y at t",
        "**Frequency** annual · **Vintage policy** latest",
        "**Aggregation** none",
        "**Y window** 2020-01-01 to 2021-01-01 (inclusive)",
        (
            "**Pairs** 2 pairs across 1 economy · matched Y periods "
            "2020-01-01 to 2021-01-01 (2 periods)"
        ),
    ]


def test_pair_caption_cross_section_exact_lines() -> None:
    sample = _sample(
        mode="cross_section",
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        x_unit="percent",
        y_unit="percent_of_adults",
        lag_steps=0,
        date_range=None,
        countries=("BRA", "CHN"),
        points=(
            _point(
                country_iso3="BRA",
                x_period="2021-01-01",
                y_period="2021-01-01",
                x_value=81.0,
                y_value=74.0,
                x_unit="percent",
                y_unit="percent_of_adults",
                lag_steps=0,
                mode="cross_section",
            ),
            _point(
                country_iso3="CHN",
                x_period="2021-01-01",
                y_period="2021-01-01",
                x_value=73.0,
                y_value=80.0,
                x_unit="percent",
                y_unit="percent_of_adults",
                lag_steps=0,
                mode="cross_section",
            ),
        ),
        matched_y_periods=("2021-01-01",),
    )
    assert pair_caption(sample).split("  \n") == [
        "**Mode** Cross-sectional (one period)",
        "**X** Internet users (%) — transform Level (raw)",
        (
            "**Y** Account ownership (financial or mobile-money) (% of adults) — "
            "transform Level (raw)"
        ),
        "**Lag** k=0 annual steps — X at t-k paired with Y at t",
        "**Frequency** annual · **Vintage policy** latest",
        "**Aggregation** none",
        "**Y window** full served range",
        (
            "**Pairs** 2 pairs across 2 economies · matched Y periods "
            "2021-01-01 (1 period)"
        ),
    ]


def test_pair_caption_aggregation_transforms_and_zero_pairs() -> None:
    aggregated = _sample(
        x_indicator="policy_rate",
        x_unit="percent_per_annum",
        x_transform="yoy",
        y_transform="pp_change",
        aggregation="annual_mean",
        date_range=None,
        lag_steps=0,
        points=(_point(x_aggregation_n=12),),
        matched_y_periods=("2024-01-01",),
    )
    lines = pair_caption(aggregated).split("  \n")
    assert (
        "**X** Short-term policy rate (% per annum) — transform Year-over-year % change"
        in lines
    )
    assert (
        "**Y** Consumer price inflation (% per year) — transform "
        "Percentage-point change (1 step)" in lines
    )
    assert "**Aggregation** annual_mean" in lines
    assert "**Y window** full served range" in lines
    assert "**Lag** k=0 annual steps — X at t-k paired with Y at t" in lines
    assert (
        "**Pairs** 1 pair across 1 economy · matched Y periods 2024-01-01 (1 period)"
        in lines
    )
    zero = _sample(points=(), matched_y_periods=())
    assert pair_caption(zero).split("  \n")[-1] == (
        "**Pairs** 0 pairs across 1 economy · matched Y periods no matched Y period"
    )


def test_pair_caption_unknown_mode_and_transform_render_as_themselves() -> None:
    lines = pair_caption(_sample(mode="unknown_mode", x_transform="weird")).split(
        "  \n"
    )
    assert "**Mode** unknown_mode" in lines
    assert "**X** Unemployment rate (%) — transform weird" in lines


def test_frequency_incompatibility_message_exact() -> None:
    assert frequency_incompatibility_message(
        "policy_rate", "monthly", "cpi_inflation", "annual"
    ) == (
        "Incompatible frequencies: Short-term policy rate (policy_rate) is monthly; "
        "Consumer price inflation (cpi_inflation) is annual. No pairing is possible "
        "without compatible frequencies or a documented aggregation. Enable the "
        "documented annual-mean aggregation (mean of observed members, disclosed on "
        "every pair) or choose indicators with a common frequency."
    )
    # Unknown indicator ids keep their codes - never a guessed name.
    msg = frequency_incompatibility_message("x_ind", "monthly", "y_ind", "annual")
    assert "x_ind (x_ind) is monthly" in msg
    assert "y_ind (y_ind) is annual" in msg


def test_aggregation_note_exact_and_unknown_raises() -> None:
    assert aggregation_note("annual_mean") == (
        "Documented aggregation (annual_mean): each aggregated value is the "
        "arithmetic mean of the OBSERVED members of its calendar year. Missing "
        "months are never counted and never filled. The aggregate is not a raw "
        "observation; its quality grade is ungraded (an aggregate is not "
        "individually graded). The count of contributing observed members "
        "travels on every pair and export row."
    )
    with pytest.raises(ValueError, match="unknown aggregation method"):
        aggregation_note("median")


def test_empty_pair_message_no_common_period_exact() -> None:
    sample = _sample(
        mode="cross_section",
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        x_unit="percent",
        y_unit="percent_of_adults",
        lag_steps=0,
        date_range=None,
        countries=("BRA", "CHN"),
        points=(),
        matched_y_periods=(),
        exclusions=(
            _exclusion(
                country_iso3="BRA",
                y_period="2024-01-01",
                x_period=None,
                leg="y",
                reason="no_common_period",
                detail="no common observed Y period across the selected economies",
            ),
            _exclusion(
                country_iso3="CHN",
                y_period="2024-01-01",
                x_period=None,
                leg="y",
                reason="no_common_period",
                detail="no common observed Y period across the selected economies",
            ),
        ),
    )
    assert empty_pair_message(sample).split("  \n") == [
        (
            "**No pairs** — Internet users (internet_users_pct) vs Account ownership "
            "(financial or mobile-money) (account_ownership_pct) produced 0 auditable "
            "pairs; nothing is interpolated or zero-filled."
        ),
        (
            "**No common period** (2) - the selected economies share no observed "
            "Y period, so no cross-sectional pair exists."
        ),
        (
            "**Recover:** widen the Y date window, reduce the lag (a positive k "
            "shifts X before the served grid), choose covered economies or "
            "indicators, or switch a transform to Level (raw)."
        ),
    ]


def test_empty_pair_message_out_of_range_and_missing_legs_exact() -> None:
    sample = _sample(
        y_transform="yoy",
        points=(),
        matched_y_periods=(),
        exclusions=(
            _exclusion(
                reason="out_of_range",
                y_period="2019-01-01",
                x_period=None,
                leg="y",
                detail="Y period 2019-01-01 is outside the requested window",
            ),
            _exclusion(reason="x_no_record", y_period="2020-01-01"),
            _exclusion(reason="x_no_record", y_period="2021-01-01"),
            _exclusion(
                reason="transform_missing",
                y_period="2021-01-01",
                detail="yoy produced no value (insufficient_history)",
            ),
        ),
    )
    assert empty_pair_message(sample).split("  \n") == [
        (
            "**No pairs** — Unemployment rate (unemployment_rate) vs Consumer price "
            "inflation (cpi_inflation) produced 0 auditable pairs; nothing is "
            "interpolated or zero-filled."
        ),
        (
            "**Out of range** (1) - candidate Y periods fall outside "
            "2020-01-01 to 2021-01-01."
        ),
        (
            "**Missing legs** x_no_record x2, transform_missing x1 - a pair requires "
            "BOTH legs observed, never filled (x_no_record: no row at the exact X "
            "calendar period; transform_missing: transform produced no value, e.g. "
            "insufficient history)."
        ),
        (
            "**Recover:** widen the Y date window, reduce the lag (a positive k "
            "shifts X before the served grid), choose covered economies or "
            "indicators, or switch a transform to Level (raw)."
        ),
    ]


def test_empty_pair_message_missing_only_and_no_rows_exact() -> None:
    missing_only = _sample(
        points=(),
        matched_y_periods=(),
        exclusions=(
            _exclusion(reason="x_missing"),
            _exclusion(reason="y_missing", leg="y", x_period=None),
        ),
    )
    lines = empty_pair_message(missing_only).split("  \n")
    assert lines[1] == (
        "**Missing legs** x_missing x1, y_missing x1 - a pair requires BOTH legs "
        "observed, never filled (x_missing: X row present, value missing; "
        "y_missing: Y row present, value missing)."
    )
    no_rows = _sample(points=(), matched_y_periods=(), exclusions=())
    assert empty_pair_message(no_rows).split("  \n")[1] == (
        "No candidate rows were served for this selection - there is nothing "
        "to pair (no record, never a value of zero)."
    )


# --- phase 2: pair_text_summary exact-string pins --------------------------------


def test_pair_text_summary_exact_lines() -> None:
    text = pair_text_summary(_sample())
    assert text.startswith(SUMMARY_PREAMBLE)
    assert text.split("\n") == [
        SUMMARY_PREAMBLE,
        (
            "**Paired sample** — Within-country time series: X = Unemployment rate (%), "
            "Y = Consumer price inflation (% per year)."
        ),
        (
            "- **Transforms** X: Level (raw) · Y: Level (raw) — applied before pairing "
            "on exact calendar keys"
        ),
        "- **Lag** k=1 annual step — X at t-k paired with Y at t",
        "- **Frequency** annual · **Vintage policy** latest",
        "- **Aggregation** none",
        "- **Pairs** 2 pairs · matched Y periods 2020-01-01 to 2021-01-01 (2 periods)",
        (
            "- **Exclusions** 0 — named in the exclusions table; a pair requires both "
            "legs observed, missing is never filled"
        ),
        (
            "- **USA**: X 4.5 (2020-01-01) · Y 1.75 (2021-01-01) — vintage X 2026-01-25 "
            "/ Y 2026-01-25, evidence X synthetic / Y synthetic, quality X ◌ ungraded "
            "/ Y ◌ ungraded"
        ),
        (
            "Association is not causation; time-series pairs are serially correlated, "
            "so treat any pattern as descriptive, not inference."
        ),
    ]
    # The caveat is the exact PAIRING_NOTE closing sentence (one vocabulary).
    assert text.split("\n")[-1] in PAIRING_NOTE


def test_pair_text_summary_zero_pairs_named_honestly() -> None:
    sample = _sample(
        points=(),
        matched_y_periods=(),
        exclusions=(
            _exclusion(),
            _exclusion(reason="x_missing", y_period="2022-01-01"),
        ),
    )
    text = pair_text_summary(sample)
    lines = text.split("\n")
    assert "- **Pairs** 0 pairs · matched Y periods no matched Y period" in lines
    assert (
        "- **Exclusions** 2 — named in the exclusions table; a pair requires both "
        "legs observed, missing is never filled" in lines
    )
    assert (
        "- **No pairs** — this sample is empty by design; no value is inferred, "
        "interpolated or zero-filled." in lines
    )
    assert (
        "- **USA**: no pair — every candidate excluded (see the exclusions table)"
        in lines
    )
    assert "5.25" not in text  # no fabricated headline value
    assert "2.125" not in text
    assert lines[-1] == (
        "Association is not causation; time-series pairs are serially correlated, "
        "so treat any pattern as descriptive, not inference."
    )


def test_pair_text_summary_cross_section_names_unpaired_country() -> None:
    sample = _sample(
        mode="cross_section",
        x_indicator="internet_users_pct",
        y_indicator="account_ownership_pct",
        x_unit="percent",
        y_unit="percent_of_adults",
        lag_steps=0,
        date_range=None,
        countries=("BRA", "CHN", "DEU"),
        points=(
            _point(
                country_iso3="BRA",
                x_period="2021-01-01",
                y_period="2021-01-01",
                x_value=81.0,
                y_value=74.0,
                lag_steps=0,
                mode="cross_section",
            ),
            _point(
                country_iso3="CHN",
                x_period="2021-01-01",
                y_period="2021-01-01",
                x_value=73.0,
                y_value=80.0,
                lag_steps=0,
                mode="cross_section",
            ),
        ),
        matched_y_periods=("2021-01-01",),
    )
    lines = pair_text_summary(sample).split("\n")
    assert lines[1].startswith(
        "**Paired sample** — Cross-sectional (one period): X = Internet users (%)"
    )
    assert "- **Pairs** 2 pairs · matched Y periods 2021-01-01 (1 period)" in lines
    assert (
        "- **BRA**: X 81.0 (2021-01-01) · Y 74.0 (2021-01-01) — vintage X "
        "2026-01-25 / Y 2026-01-25, evidence X synthetic / Y synthetic, quality X "
        "◌ ungraded / Y ◌ ungraded" in lines
    )
    assert (
        "- **CHN**: X 73.0 (2021-01-01) · Y 80.0 (2021-01-01) — vintage X "
        "2026-01-25 / Y 2026-01-25, evidence X synthetic / Y synthetic, quality X "
        "◌ ungraded / Y ◌ ungraded" in lines
    )
    assert (
        "- **DEU**: no pair — every candidate excluded (see the exclusions table)"
        in lines
    )


def test_pair_text_summary_aggregation_member_count_disclosed() -> None:
    sample = _sample(
        x_indicator="policy_rate",
        x_unit="percent_per_annum",
        aggregation="annual_mean",
        date_range=None,
        lag_steps=0,
        points=(
            _point(
                x_period="2024-01-01",
                y_period="2024-01-01",
                x_value=3.5625,
                x_aggregation_n=12,
            ),
        ),
        matched_y_periods=("2024-01-01",),
    )
    text = pair_text_summary(sample)
    assert "- **Aggregation** annual_mean" in text.split("\n")
    assert "X 3.5625 (2024-01-01) (annual mean of 12 observed members)" in text
    y_aggregated = _sample(
        aggregation="annual_mean",
        points=(_point(y_aggregation_n=4),),
        matched_y_periods=("2020-01-01",),
    )
    assert "Y 2.125 (2020-01-01) (annual mean of 4 observed members)" in (
        pair_text_summary(y_aggregated)
    )


def test_pair_text_summary_full_precision_and_deterministic() -> None:
    xv = 60.0 + 1.0 / 7.0
    yv = 100.0 / 3.0
    sample = _sample(points=(_point(x_value=xv, y_value=yv),))
    text = pair_text_summary(sample)
    assert repr(xv) in text
    assert repr(yv) in text
    assert text == pair_text_summary(sample)


def test_summary_and_labels_modules_component_free() -> None:
    for mod in (summary_mod, labels_mod):
        src = inspect.getsource(mod)
        assert "import streamlit" not in src
        assert "import plotly" not in src
