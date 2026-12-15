"""U09 Revision Explorer — frontend view pins (subagent A).

Phase 1 pins ``revision_bar`` on ISOLATED SYNTHETIC fixtures
(evidence_label="synthetic"): ONE go.Bar trace of the OK deltas only
(delta is not None), unavailable periods NEVER plotted as a fabricated 0
(named in an annotation instead), ZERO layout.shapes, no display-mode
parameter (EXCLUDED chart type), customdata hover carrying period / delta /
status / source, and an honest EMPTY figure (no bars, no raise) for
zero-row / all-unavailable input. Theme tokens only.

Phase 2 pins the labels/summary appends verbatim: REVISION_NOTE /
FIRST_STORED_NOTE / SINGLE_VINTAGE_NOTE / NO_MULTIVINTAGE_NOTE /
CONFLICTING_TIMESTAMP_NOTE (exact contract strings, ASCII " - " hyphens),
revision_bar_caption / revision_history_caption (exact pinned lines), and
revision_text_summary (SUMMARY_PREAMBLE first, full precision, single
vintage named unavailable - never zero, no-causal/no-forecast caveat last).

Phase 3 pins the acceptance "charts match the history table": chains built
via B's ``build_revision_chains`` from a synthetic OUT-OF-ORDER 2.1/2.4/2.8
fixture give delta +0.7 pp; the bar y for that period equals the numeric
delta of the history row's "revision" string, and the hover source equals
the history row's source.

Independence: B's revision engine (views.revisions) is built concurrently
and tested in tests/test_revisions.py. Here chains are the REAL pinned
RevisionChain/VintagePoint dataclasses (constructed directly for
deterministic full-precision text) or built from raw synthetic observation
dicts shaped like the service's ObservationOut. Every expectation is
hand-derived from the fixture values and the pinned contract strings -
never read back from the view code under test.
"""

from __future__ import annotations

import inspect

import pytest

import macropulse.views.charts as charts_mod
import macropulse.views.labels as labels_mod
import macropulse.views.summary as summary_mod
from macropulse.views.annotations import CALLOUT_Y
from macropulse.views.charts import COMPARISON_VIEWS, DISPLAY_MODES, revision_bar
from macropulse.views.labels import (
    CONFLICTING_TIMESTAMP_NOTE,
    FIRST_STORED_NOTE,
    NO_MULTIVINTAGE_NOTE,
    REVISION_NOTE,
    SINGLE_VINTAGE_NOTE,
    revision_bar_caption,
    revision_history_caption,
)
from macropulse.views.revisions import (
    RevisionChain,
    VintagePoint,
    build_revision_chains,
    revision_bar_rows,
    revision_history_rows,
)
from macropulse.views.summary import SUMMARY_PREAMBLE, revision_text_summary
from macropulse.views.theme import ACCENT, GRID, INK, INK_SECONDARY, SURFACE

# --- synthetic bar rows (EXACT pinned revision_bar_rows keys) --------------------


def _bar_row(period: str, delta: float | None, status: str = "ok", **extra) -> dict:
    row = {"period": period, "delta": delta, "status": status, "unit": "percent"}
    row.update(extra)
    return row


def _mixed_rows() -> list[dict]:
    """Two OK deltas (+0.7, -0.7) and two unavailable periods (never zero)."""
    return [
        _bar_row("2024-01-01", 0.7, source="FRED CPIAUCSL"),
        _bar_row("2024-02-01", None, status="single_vintage"),
        _bar_row("2024-03-01", -0.7, source="FRED CPIAUCSL"),
        _bar_row("2024-04-01", None, status="no_comparable"),
    ]


# --- synthetic RevisionChain fixtures (real pinned dataclasses) ------------------


def _vpoint(**overrides: object) -> VintagePoint:
    base: dict[str, object] = {
        "vintage": "2026-01-01",
        "value": 2.1,
        "release_time": "2026-01-15T13:30:00Z",
        "retrieval_time": "2026-01-15T14:00:00Z",
        "source_system": "fred",
        "source_code": "CPIAUCSL",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return VintagePoint(**base)


def _chain(**overrides: object) -> RevisionChain:
    """An 'ok' chain: 2.1 @ 2026-01-01 -> 2.8 @ 2026-03-01, delta +0.7."""
    p1 = _vpoint()
    p2 = _vpoint(
        vintage="2026-03-01",
        value=2.8,
        release_time="2026-03-15T13:30:00Z",
        retrieval_time="2026-03-15T14:00:00Z",
    )
    base: dict[str, object] = {
        "country_iso3": "USA",
        "indicator_id": "cpi_inflation",
        "unit": "percent",
        "period": "2024-01-01",
        "points": (p1, p2),
        "first_stored": p1,
        "latest_stored": p2,
        "n_vintages": 2,
        "status": "ok",
        "delta": 0.7,
        "timestamp_conflict": False,
    }
    base.update(overrides)
    return RevisionChain(**base)


def _single_chain(period: str = "2024-02-01") -> RevisionChain:
    p = _vpoint()
    return _chain(
        period=period,
        points=(p,),
        first_stored=p,
        latest_stored=p,
        n_vintages=1,
        status="single_vintage",
        delta=None,
    )


# --- raw synthetic observations (ObservationOut shape; for B's builder) ----------


def _obs(**overrides: object) -> dict:
    base: dict[str, object] = {
        "indicator_id": "cpi_inflation",
        "country_iso3": "USA",
        "period": "2024-01-01",
        "value": 2.1,
        "unit": "percent",
        "frequency": "annual",
        "seasonal_adjustment": "varies",
        "source": {
            "system": "fred",
            "code": "CPIAUCSL",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "test",
        },
        "release_time": "2026-01-15T13:30:00Z",
        "retrieval_time": "2026-01-15T14:00:00Z",
        "vintage": "2026-01-01",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def _out_of_order_obs() -> list[dict]:
    """The contract's shuffled [2.8@2026-03-01, 2.1@2026-01-01, 2.4@2026-02-01]."""
    return [
        _obs(
            value=2.8,
            vintage="2026-03-01",
            release_time="2026-03-15T13:30:00Z",
            retrieval_time="2026-03-15T14:00:00Z",
        ),
        _obs(value=2.1, vintage="2026-01-01"),
        _obs(
            value=2.4,
            vintage="2026-02-01",
            release_time="2026-02-15T13:30:00Z",
            retrieval_time="2026-02-15T14:00:00Z",
        ),
    ]


# --- phase 1: revision_bar figure pins -------------------------------------------


def test_revision_bar_signature_and_no_display_mode() -> None:
    params = list(inspect.signature(revision_bar).parameters)
    assert params == ["rows", "title", "unit_title"]
    with pytest.raises(TypeError):
        revision_bar(_mixed_rows(), "T", "U", display_mode="observed_points")


def test_revision_bar_ok_deltas_plotted_in_row_order() -> None:
    fig = revision_bar(_mixed_rows(), "Revisions", "pp")
    assert len(fig.data) == 1
    bar = fig.data[0]
    assert bar.type == "bar"
    # Only the OK deltas, in row order; raw values, never rounded or shifted.
    assert list(bar.x) == ["2024-01-01", "2024-03-01"]
    assert list(bar.y) == [0.7, -0.7]
    assert bar.showlegend is False


def test_revision_bar_unavailable_never_plotted_as_zero() -> None:
    fig = revision_bar(_mixed_rows(), "Revisions", "pp")
    xs = list(fig.data[0].x)
    assert "2024-02-01" not in xs
    assert "2024-04-01" not in xs
    # No fabricated zero bar stands in for an unavailable period.
    assert list(fig.data[0].y) == [0.7, -0.7]
    assert len(fig.data[0].y) == 2


def test_revision_bar_zero_shapes_in_every_state() -> None:
    cases = [
        _mixed_rows(),
        [],
        [_bar_row("2024-02-01", None, status="single_vintage")],
        [_bar_row("2024-01-01", 0.7)],
    ]
    for rows in cases:
        fig = revision_bar(rows, "Revisions", "pp")
        assert len(fig.layout.shapes) == 0
    # An all-OK figure carries no annotation at all (no episode callouts).
    fig = revision_bar([_bar_row("2024-01-01", 0.7)], "Revisions", "pp")
    assert len(fig.layout.annotations) == 0


def test_revision_bar_customdata_carries_period_delta_status_source() -> None:
    fig = revision_bar(_mixed_rows(), "Revisions", "pp")
    bar = fig.data[0]
    assert [list(r) for r in bar.customdata] == [
        ["2024-01-01", "0.7", "ok", "FRED CPIAUCSL"],
        ["2024-03-01", "-0.7", "ok", "FRED CPIAUCSL"],
    ]
    ht = bar.hovertemplate
    for i in range(4):
        assert f"%{{customdata[{i}]}}" in ht
    assert "revision:" in ht and "status:" in ht and "source:" in ht
    # A row without a caller-supplied source names "not provided", never
    # an invented one.
    fig2 = revision_bar([_bar_row("2024-01-01", 0.7)], "Revisions", "pp")
    assert fig2.data[0].customdata[0][3] == "not provided"


def test_revision_bar_empty_rows_honest_empty_figure() -> None:
    fig = revision_bar([], "Revisions", "pp")  # no raise
    assert len(fig.data) == 0  # no bars
    assert len(fig.layout.shapes) == 0
    assert len(fig.layout.annotations) == 1
    assert fig.layout.annotations[0].text == (
        "No revision bars to draw - no stored<br>revision chains."
    )
    assert fig.layout.title.text == "Revisions"


def test_revision_bar_all_unavailable_honest_empty_figure() -> None:
    rows = [
        _bar_row("2024-02-01", None, status="single_vintage"),
        _bar_row("2024-03-01", None, status="no_comparable"),
    ]
    fig = revision_bar(rows, "Revisions", "pp")  # no raise
    assert len(fig.data) == 0  # no fabricated zero bars
    assert len(fig.layout.shapes) == 0
    assert len(fig.layout.annotations) == 1
    text = fig.layout.annotations[0].text
    assert text.replace("<br>", " ") == (
        "Unavailable revision (named, never zero): 2024-02-01; 2024-03-01"
    )


def test_revision_bar_unavailable_annotation_exact_text() -> None:
    fig = revision_bar(_mixed_rows(), "Revisions", "pp")
    assert len(fig.layout.annotations) == 1
    ann = fig.layout.annotations[0]
    # Hand-derived wrap (TITLE_LINE_CHARS=40) of the exact note.
    assert ann.text == (
        "Unavailable revision (named, never<br>zero): 2024-02-01; 2024-04-01"
    )
    assert ann.xref == "paper" and ann.yref == "paper"
    assert ann.y == CALLOUT_Y
    assert ann.showarrow is False
    assert ann.font.color == INK_SECONDARY
    assert ann.font.size == 11


def test_revision_bar_many_unavailable_counted() -> None:
    rows = [
        _bar_row(f"2024-{m:02d}-01", None, status="single_vintage")
        for m in range(1, 12)
    ]
    fig = revision_bar(rows, "Revisions", "pp")
    assert len(fig.data) == 0
    text = fig.layout.annotations[0].text.replace("<br>", " ")
    assert text == (
        "Unavailable revision (named, never zero): 11 periods "
        "(each named in the history table)"
    )
    assert "2024-01-01" not in text


def test_revision_bar_theme_tokens_and_layout() -> None:
    fig = revision_bar(_mixed_rows(), "Revisions", "pp")
    assert fig.data[0].marker.color == ACCENT
    assert fig.layout.plot_bgcolor == SURFACE
    assert fig.layout.yaxis.gridcolor == GRID
    assert fig.layout.title.text == "Revisions"
    assert fig.layout.title.font.color == INK
    assert fig.layout.yaxis.title.text == "pp"
    assert fig.layout.yaxis.tickfont.color == INK_SECONDARY
    assert fig.layout.hoverlabel.bgcolor == SURFACE


def test_revision_bar_zero_baseline_and_category_axis() -> None:
    fig = revision_bar(_mixed_rows(), "Revisions", "pp")
    # Downward corrections cross zero: the baseline is visible, not guessed.
    assert fig.layout.yaxis.zeroline is True
    assert fig.layout.xaxis.type == "category"


def test_revision_bar_negative_delta_and_genuine_zero_plotted() -> None:
    rows = [
        _bar_row("2024-01-01", -0.7),  # downward correction
        _bar_row("2024-02-01", 0.0),  # identical repeated values: a REAL zero
    ]
    fig = revision_bar(rows, "Revisions", "pp")
    assert list(fig.data[0].y) == [-0.7, 0.0]
    assert fig.data[0].customdata[1][1] == "0.0"
    # A genuine zero revision is plotted; an unavailable period is not.
    assert len(fig.data[0].x) == 2


def test_revision_bar_public_surface_and_frozen_vocab() -> None:
    assert "revision_bar" in charts_mod.__all__
    assert DISPLAY_MODES == ("observed_points", "continuous_segments", "connect_all")
    assert COMPARISON_VIEWS == ("line", "common_period_bar", "heatmap")
    for name in ("scatter_chart", "add_fit_line", "bar_chart", "heatmap_chart"):
        assert name in charts_mod.__all__


def test_charts_module_does_not_import_streamlit() -> None:
    src = inspect.getsource(charts_mod)
    assert "import streamlit" not in src


# --- phase 2: labels exact-string pins -------------------------------------------


def test_revision_note_exact() -> None:
    assert REVISION_NOTE == (
        "Revisions are descriptive: the latest stored value minus the earliest "
        "comparable stored value for the same economy, indicator, unit and observation "
        "period. A revision is not a causal effect and implies no forecast."
    )


def test_first_stored_note_exact() -> None:
    assert FIRST_STORED_NOTE == (
        "First stored is the earliest vintage held in the database - not a confirmed "
        "first release. The release calendar is unpopulated and release_time is a "
        "retrieval proxy, so no confirmed first-release date is claimed."
    )


def test_single_vintage_note_exact() -> None:
    assert SINGLE_VINTAGE_NOTE == (
        "Only one stored vintage for this period - a revision is unavailable, not zero."
    )


def test_no_multivintage_note_exact() -> None:
    assert NO_MULTIVINTAGE_NOTE == (
        "No observation period has more than one stored vintage for this selection, so "
        "no revision can be computed. Stored vintages are shown as separate coverage "
        "spans (a verified alternative), never merged into a revision chain."
    )


def test_conflicting_timestamp_note_exact() -> None:
    assert CONFLICTING_TIMESTAMP_NOTE == (
        "Release timestamps disagree with vintage order for some periods; chains are "
        "ordered by the verified vintage date and the conflict is flagged, not silently "
        "reordered."
    )


def test_revision_bar_caption_exact_lines() -> None:
    text = revision_bar_caption(_mixed_rows())
    assert text.split("  \n") == [
        (
            "**Revision bars** latest stored minus earliest comparable stored "
            "value per period (same economy, indicator, unit and observation "
            "period)."
        ),
        "**Plotted** 2 periods with a comparable revision",
        (
            "**Unavailable** 2 periods - named, never plotted as zero "
            "(2024-02-01, 2024-04-01)"
        ),
    ]


def test_revision_bar_caption_empty_and_singular() -> None:
    assert revision_bar_caption([]).split("  \n") == [
        (
            "**Revision bars** latest stored minus earliest comparable stored "
            "value per period (same economy, indicator, unit and observation "
            "period)."
        ),
        "**Plotted** 0 periods with a comparable revision",
    ]
    text = revision_bar_caption([_bar_row("2024-01-01", 0.7)])
    assert "**Plotted** 1 period with a comparable revision" in text.split("  \n")
    assert "**Unavailable**" not in text
    single = revision_bar_caption(
        [_bar_row("2024-02-01", None, status="single_vintage")]
    )
    assert single.split("  \n")[-1] == (
        "**Unavailable** 1 period - named, never plotted as zero (2024-02-01)"
    )


def test_revision_bar_caption_many_unavailable() -> None:
    rows = [
        _bar_row(f"2024-{m:02d}-01", None, status="single_vintage")
        for m in range(1, 12)
    ]
    lines = revision_bar_caption(rows).split("  \n")
    assert lines[-1] == (
        "**Unavailable** 11 periods - named, never plotted as zero "
        "(each named in the history table)"
    )
    assert "2024-01-01" not in lines[-1]


def test_revision_history_caption_exact_lines() -> None:
    rows = [
        {"period": "2024-01-01", "n_vintages": 3},
        {"period": "2024-02-01", "n_vintages": 1},
    ]
    assert revision_history_caption(rows).split("  \n") == [
        (
            "**Revision history** one row per observation period: first stored "
            "and latest stored vintage with their values, the stored-vintage "
            "count, the revision and its status."
        ),
        "**Coverage** 2 periods · 4 stored vintages",
        (
            "**Sources** each row links the latest stored vintage's source; "
            "every stored vintage is retained, never overwritten (the full "
            "per-vintage audit is the CSV export)."
        ),
    ]


def test_revision_history_caption_empty_and_singular() -> None:
    assert "**Coverage** 0 periods · 0 stored vintages" in revision_history_caption([])
    text = revision_history_caption([{"period": "2024-01-01", "n_vintages": 1}])
    assert "**Coverage** 1 period · 1 stored vintage" in text.split("  \n")


# --- phase 2: summary pins --------------------------------------------------------


def test_revision_text_summary_preamble_first_selection_counts() -> None:
    text = revision_text_summary([_chain(), _single_chain()])
    lines = text.split("\n")
    assert lines[0] == SUMMARY_PREAMBLE
    assert lines[1] == "**Revision explorer** — USA · Consumer price inflation (%):"
    assert lines[2] == (
        "- **Chains** 2 period chains · 1 with a comparable revision (status ok)"
    )
    assert text == revision_text_summary([_chain(), _single_chain()])  # deterministic


def test_revision_text_summary_exact_bullets_full_precision() -> None:
    text = revision_text_summary([_chain(), _single_chain()])
    lines = text.split("\n")
    assert lines[3] == (
        "- **2024-01-01** (%, 2 vintages): first stored 2026-01-01 2.1 -> "
        "latest stored 2026-03-01 2.8 · revision +0.7 pp"
    )
    assert lines[4] == (
        "- **2024-02-01** (%, 1 vintage): first stored 2026-01-01 2.1 -> "
        "latest stored 2026-01-01 2.1 · revision unavailable (single vintage)"
    )
    # Full precision: a long-repr value is never display-rounded.
    p1 = _vpoint(value=2.1234567890123456)
    p2 = _vpoint(
        vintage="2026-03-01",
        value=2.8765432109876543,
        release_time="2026-03-15T13:30:00Z",
        retrieval_time="2026-03-15T14:00:00Z",
    )
    chain = _chain(points=(p1, p2), first_stored=p1, latest_stored=p2)
    text2 = revision_text_summary([chain])
    assert repr(2.1234567890123456) in text2
    assert repr(2.8765432109876543) in text2


def test_revision_text_summary_single_vintage_named_not_zero() -> None:
    text = revision_text_summary([_single_chain()])
    assert text.split("\n")[0] == SUMMARY_PREAMBLE
    assert "unavailable (single vintage)" in text
    assert "**2024-02-01**" in text
    # The unavailable revision is NEVER rendered as a zero.
    assert "revision 0" not in text
    assert "0 pp" not in text


def test_revision_text_summary_missing_endpoint_named() -> None:
    p1 = _vpoint(value=None, missing_reason="source_no_data")
    p2 = _vpoint(
        vintage="2026-03-01",
        value=2.8,
        release_time="2026-03-15T13:30:00Z",
        retrieval_time="2026-03-15T14:00:00Z",
    )
    chain = _chain(
        points=(p1, p2),
        first_stored=p1,
        latest_stored=p2,
        status="no_comparable",
        delta=None,
    )
    text = revision_text_summary([chain])
    assert "missing (source_no_data)" in text
    assert "not comparable (missing endpoint)" in text


def test_revision_text_summary_empty_status_named() -> None:
    chain = _chain(
        period="2024-03-01",
        points=(),
        first_stored=None,
        latest_stored=None,
        n_vintages=0,
        status="empty",
        delta=None,
    )
    text = revision_text_summary([chain])
    assert (
        "- **2024-03-01** (%): no stored vintage - revision unavailable (no stored vintage)"
        in text.split("\n")
    )


def test_revision_text_summary_closes_with_revision_note() -> None:
    text = revision_text_summary([_chain()])
    assert text.split("\n")[-1] == REVISION_NOTE
    assert "not a causal effect and implies no forecast" in text


def test_revision_text_summary_timestamp_conflict_disclosed() -> None:
    text = revision_text_summary([_chain(timestamp_conflict=True)])
    lines = text.split("\n")
    assert lines[-2] == CONFLICTING_TIMESTAMP_NOTE
    assert lines[-1] == REVISION_NOTE
    assert CONFLICTING_TIMESTAMP_NOTE not in revision_text_summary([_chain()])


def test_revision_text_summary_empty_chains() -> None:
    text = revision_text_summary([])
    lines = text.split("\n")
    assert lines[0] == SUMMARY_PREAMBLE
    assert lines[1] == (
        "**Revision explorer** — no stored vintages for this selection; "
        "no revision can be computed (unavailable, never zero)."
    )
    assert "no stored vintages" in text
    assert lines[-1] == REVISION_NOTE


def test_summary_and_labels_modules_component_free() -> None:
    for mod in (summary_mod, labels_mod):
        src = inspect.getsource(mod)
        assert "import streamlit" not in src
        assert "import plotly" not in src


# --- phase 3: chart == history table (B's engine, synthetic out-of-order) ----------


def test_chart_matches_history_table_out_of_order() -> None:
    chains = build_revision_chains(_out_of_order_obs())
    assert len(chains) == 1
    assert chains[0].status == "ok"
    assert chains[0].delta == 0.7  # exact Decimal(repr) arithmetic
    bar_rows = revision_bar_rows(chains)
    assert bar_rows == [
        {"period": "2024-01-01", "delta": 0.7, "status": "ok", "unit": "percent"}
    ]
    history = revision_history_rows(chains)
    assert history[0]["revision"] == "+0.7 pp"
    assert history[0]["source"] == "FRED CPIAUCSL"
    assert history[0]["source_url"] == "https://fred.stlouisfed.org/series/CPIAUCSL"
    # The caller enriches the bar rows with the history source so the hover
    # matches the table; the bar y IS the table's numeric revision.
    rows = [
        {**r, "source": h["source"]} for r, h in zip(bar_rows, history, strict=True)
    ]
    fig = revision_bar(rows, "Revisions", "pp")
    assert len(fig.data) == 1
    assert list(fig.data[0].x) == ["2024-01-01"]
    assert list(fig.data[0].y) == [0.7]
    assert fig.data[0].y[0] == float(history[0]["revision"].split(" ")[0])
    assert fig.data[0].customdata[0][3] == history[0]["source"]
    assert len(fig.layout.shapes) == 0


def test_chart_matches_table_mixed_ok_and_single_vintage() -> None:
    obs = _out_of_order_obs() + [_obs(period="2024-02-01", value=2.1)]
    chains = build_revision_chains(obs)
    assert [c.period for c in chains] == ["2024-01-01", "2024-02-01"]
    bar_rows = revision_bar_rows(chains)
    history = revision_history_rows(chains)
    assert [h["revision"] for h in history] == [
        "+0.7 pp",
        "unavailable (single vintage)",
    ]
    fig = revision_bar(bar_rows, "Revisions", "pp")
    # Only the ok chain is plotted; its y equals the table's numeric delta.
    assert list(fig.data[0].x) == ["2024-01-01"]
    assert list(fig.data[0].y) == [0.7]
    assert fig.data[0].y[0] == float(history[0]["revision"].split(" ")[0])
    # The single-vintage period is named in the annotation, never a zero bar.
    assert "2024-02-01" in fig.layout.annotations[0].text
    assert "2024-02-01" not in list(fig.data[0].x)
    assert len(fig.layout.shapes) == 0
