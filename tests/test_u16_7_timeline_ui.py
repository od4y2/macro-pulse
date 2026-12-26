"""U16.7 Releases and Economic Timeline — headless dashboard wiring (AppTest, main).

Runs ``app/dashboard.py`` headlessly over the ISOLATED SYNTHETIC GDPC1-shaped panel
from tests/test_u14_dashboard.py (every served row ``evidence_label="synthetic"``).
This pins the UI WIRING of the new Overview latest-updates feed, the Provenance
chronological timeline (filters + reset, four distinct date kinds) and the
three-cutoff replay control (no look-ahead; history == chart == CSV). The pure
module's contract is pinned independently by tests/test_u16_7_releases_timeline.py
(Agent B). Every expectation here is HAND-DERIVED from the served panel rows and the
pinned presentation contract — never read back from the wiring under test.

Critical invariant preserved: the app-wide standalone ``SUMMARY_PREAMBLE`` caption
count stays exactly FOUR (Overview / Country / Comparison / Provenance). The new
timeline sections embed their component-free summaries in markdown and add NO
standalone preamble caption.
"""

from __future__ import annotations

import json
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest
from test_replay_lab import _HIST_COLS, _plotted_y
from test_research_lab import _download_spy, _fig
from test_u14_dashboard import (
    _gdpc1_obs,
    _info_text,
    _metric_value,
    _run_provenance,
    gdpc1_chain,
    no_confirmed_rows,
)
from test_u14_dashboard import dash_env as _u14_dash_env  # noqa: F401  (pytest fixture)

from macropulse.views.summary import SUMMARY_PREAMBLE


@pytest.fixture
def dash_env(request):
    """Reuse the U14 GDPC1 synthetic-panel environment verbatim (no drift)."""
    return request.getfixturevalue("_u14_dash_env")


# The chronological timeline grid's display columns (four date kinds DISTINCT).
_TL_COLS = [
    "Type",
    "Indicator",
    "Observation period",
    "Confirmed publication",
    "Stored vintage",
    "Retrieval time",
    "Value",
    "Delta",
    "Source",
    "Order",
    "Confirmation",
    "Evidence path",
]
_UPDATE_COLS = [
    "Indicator",
    "Period",
    "Update type",
    "Latest value",
    "Revision",
    "Stored vintage",
    "Confirmed publication",
    "Public availability",
    "Source",
    "Evidence path",
]


def _timeline_df(at: AppTest):
    # An empty filtered timeline renders a column-less dataframe, so absence is
    # a legitimate empty state (return None rather than raising StopIteration).
    return next((df for df in at.dataframe if list(df.value.columns) == _TL_COLS), None)


def _updates_df(at: AppTest):
    return next(df for df in at.dataframe if list(df.value.columns) == _UPDATE_COLS)


def _has_widget(at: AppTest, kind: str, key: str) -> bool:
    return key in [getattr(e, "key", None) for e in getattr(at, kind)]


def _markdown_text(at: AppTest) -> str:
    return "\n".join(m.value or "" for m in at.markdown)


def _three_cutoff_history(at: AppTest, period: str):
    """The U16.7 three-cutoff history grid (single period), distinguished from the
    U10 historical-replay grid (which carries EVERY period in latest mode)."""
    return next(
        df
        for df in at.dataframe
        if list(df.value.columns) == _HIST_COLS and set(df.value["period"]) == {period}
    )


def _select_period(at: AppTest, period: str) -> AppTest:
    return at.selectbox(key="timeline-replay-period").select(period).run()


# The cutoff radio uses STABLE labels (no format_func): react-aria tracks the
# visual selection by option label, so period-dependent labels would show no
# selection after a period switch. The period's dates render on a markdown line.
_CUTOFF_LABELS = {
    "before_release": "Before first release",
    "after_first_release": "After first release",
    "after_revision": "After revision",
}


def _select_cutoff(at: AppTest, mode: str) -> AppTest:
    return at.radio(key="timeline-cutoff-mode").set_value(_CUTOFF_LABELS[mode]).run()


def _proxy_multivintage() -> list[dict]:
    """Two stored vintages whose release_time IS the retrieval proxy (equal stamps
    -> no confirmed public release -> archive-only, never enters replay)."""
    return [
        _gdpc1_obs(
            period="2024-01-01",
            vintage="2026-12-15",
            value=22768.866,
            release_time="2026-12-16T10:00:00Z",
            retrieval_time="2026-12-16T10:00:00Z",
        ),
        _gdpc1_obs(
            period="2024-01-01",
            vintage="2026-12-16",
            value=22749.846,
            release_time="2026-12-16T10:00:00Z",
            retrieval_time="2026-12-16T10:00:00Z",
        ),
    ]


# --- the count-of-4 invariant survives the new sections ------------------------


def test_timeline_preamble_count_of_four_preserved(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    assert not at.exception
    # The new Overview feed + Provenance timeline + three-cutoff control add NO
    # standalone SUMMARY_PREAMBLE caption: the app-wide count stays exactly four.
    assert len([c for c in at.caption if c.value == SUMMARY_PREAMBLE]) == 4


# --- the chronological timeline: confirmed events, four distinct date kinds ----


def test_timeline_confirmed_events_four_date_kinds_distinct(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    assert not at.exception
    df = _timeline_df(at).value
    types = set(df["Type"])
    assert "confirmed_release" in types
    assert "revision" in types
    # GDPC1 carries confirmed releases, so no stored-update-only row here.
    assert "stored_update" not in types
    # The four date kinds are SEPARATE columns (never conflated).
    for col in (
        "Observation period",
        "Confirmed publication",
        "Stored vintage",
        "Retrieval time",
    ):
        assert col in df.columns
    # A confirmed-release row carries a real publication DATE distinct from its
    # observation period and from the single ingestion retrieval stamp.
    conf = df[df["Type"] == "confirmed_release"].iloc[0]
    assert conf["Confirmed publication"] != "unavailable"
    assert conf["Observation period"] != conf["Confirmed publication"]
    assert conf["Retrieval time"] == "2026-12-16T10:00:00Z"
    assert conf["Confirmation"] == "confirmed"
    # Every entry has a type, a source and a specific evidence path.
    for _, row in df.iterrows():
        assert row["Type"]
        assert row["Source"]
        assert (
            "Provenance →" in row["Evidence path"]
            or "Contextual band →" in row["Evidence path"]
        )


def test_timeline_revision_row_carries_exact_delta(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    at = _select_period(at, "2024-01-01")
    df = _timeline_df(at).value
    rev = df[(df["Type"] == "revision") & (df["Observation period"] == "2024-01-01")]
    assert len(rev) == 1
    # The revision delta is the exact latest-minus-first stored difference
    # (23115.975 - 22768.866 = 347.109), never zero-filled.
    assert abs(float(rev.iloc[0]["Delta"]) - 347.109) < 1e-9


def test_timeline_numeric_sort_preserves_precision_and_missing_cells(dash_env) -> None:
    rows = gdpc1_chain()
    high = 10.000000123456
    for row, value in zip(rows, (0.0, 2.0, 0.0, high, high, high), strict=True):
        row["value"] = value
    rows.append(
        _gdpc1_obs(
            period="2025-01-01",
            vintage="2025-04-25",
            release_time="2025-04-25T00:00:00Z",
            value=None,
            missing_reason="source_no_data",
        )
    )
    at = _run_provenance(dash_env, rows)
    grid = _timeline_df(at)
    df = grid.value  # Round-trip through the Arrow payload actually sent to the grid.
    assert df["Value"].dtype.kind == df["Delta"].dtype.kind == "f"
    assert df["Value"].dropna().sort_values().unique().tolist() == [0.0, 2.0, high]
    assert df["Delta"].dropna().sort_values().tolist() == [2.0, high]
    missing = df[df["Observation period"] == "2025-01-01"]
    assert len(missing) == 1 and missing[["Value", "Delta"]].isna().all().all()
    updates = _updates_df(at)
    latest = updates.value["Latest value"]
    assert latest.dtype.kind == "f"
    assert latest.isna().sum() == 1
    assert latest.dropna().sort_values().tolist() == [2.0, high]
    for table, keys in ((grid, ("Value", "Delta")), (updates, ("Latest value",))):
        assert table.proto.placeholder == "missing"
        columns = json.loads(table.proto.columns)
        for key in keys:
            config = columns[key]["type_config"]
            assert config["type"] == "number" and config["format"] == "plain"


# --- three-cutoff replay: NO look-ahead ----------------------------------------


def test_three_cutoff_before_release_shows_nothing(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    at = _select_period(at, "2024-01-01")
    assert not at.exception
    # Default cutoff is before_release (2024-04-24): nothing was public yet.
    assert at.radio(key="timeline-cutoff-mode").value == "Before first release"
    # The period's three cutoff DATES render on the dedicated markdown line
    # (the radio labels themselves are stable across periods).
    md = _markdown_text(at)
    assert "Cutoffs for **2024-01-01** (UTC days, inclusive)" in md
    assert "Before first release = 2024-04-24" in md
    assert "After first release = 2024-04-25" in md
    assert "After revision = 2024-05-30" in md
    assert _metric_value(at, "First release value (gated)") == "unavailable"
    assert _metric_value(at, "Revision value (gated)") == "not yet public"
    assert _metric_value(at, "Verified revision delta") == "unavailable"
    # The synchronized history names the period after_cutoff; the chart is empty.
    hist = _three_cutoff_history(at, "2024-01-01").value
    assert hist.iloc[0]["status"] == "after_cutoff"
    fig = _fig(at, "timeline-replay-chart")
    assert len(fig["data"]) == 0


def test_three_cutoff_after_first_release_only_advance_public(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    at = _select_period(at, "2024-01-01")
    at = _select_cutoff(at, "after_first_release")
    assert not at.exception
    # The advance estimate 22768.866 is public; the later revision is NOT yet.
    assert _metric_value(at, "First release value (gated)") == "22768.866"
    assert _metric_value(at, "Revision value (gated)") == "not yet public"
    assert _metric_value(at, "Verified revision delta") == "unavailable"
    hist = _three_cutoff_history(at, "2024-01-01").value
    assert hist.iloc[0]["status"] == "ok"
    assert float(hist.iloc[0]["selected_value"]) == 22768.866


def test_three_cutoff_after_revision_verified_exact_delta(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    at = _select_period(at, "2024-01-01")
    at = _select_cutoff(at, "after_revision")
    assert not at.exception
    assert _metric_value(at, "First release value (gated)") == "22768.866"
    assert _metric_value(at, "Revision value (gated)") == "22749.846"
    # advance 22768.866 -> second estimate 22749.846 = -19.020 exact.
    assert _metric_value(at, "Verified revision delta") == "-19.020"


def test_three_cutoff_history_chart_csv_identity(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    at = _select_period(at, "2024-01-01")
    at = _select_cutoff(at, "after_revision")
    assert not at.exception
    hist = _three_cutoff_history(at, "2024-01-01").value
    selected = float(hist.iloc[0]["selected_value"])
    assert selected == 22749.846
    # The chart plots exactly the history's selected value at the period.
    fig = _fig(at, "timeline-replay-chart")
    assert _plotted_y(fig, "2024-01-01") == {selected}
    # The export CSV carries the same selected value (history == chart == CSV).
    captured: list = []
    with _download_spy(captured):
        at.run()
    data = next(
        c["data"]
        for c in captured
        if (c["file_name"] or "").startswith("macropulse-timeline-replay-")
    )
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    lines = data.splitlines()
    row = next(ln.split(",") for ln in lines[1:] if ln.split(",")[3] == "2024-01-01")
    assert float(row[7]) == selected  # selected_value column
    assert row[10] == "ok"


# --- filters + reset -----------------------------------------------------------


def test_timeline_event_type_filter_and_reset(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    assert not at.exception
    full_n = len(_timeline_df(at).value)
    assert full_n > 0
    # GDPC1 has no stored updates: filtering to stored_update yields an empty list.
    at = at.multiselect(key="timeline-event-types").set_value(["stored_update"]).run()
    assert not at.exception
    empty = _timeline_df(at)
    assert empty is None or len(empty.value) == 0
    assert "0 timeline event(s)" in _markdown_text(at)
    # Reset restores the full event-type selection and the full list.
    at = at.button(key="timeline-reset").click().run()
    assert not at.exception
    assert len(_timeline_df(at).value) == full_n
    assert set(at.session_state["timeline-event-types"]) == {
        "confirmed_release",
        "revision",
        "stored_update",
        "contextual_event",
    }


def test_timeline_date_window_filter_and_reset(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    full_n = len(_timeline_df(at).value)
    # A window before every confirmed release excludes all data events.
    at = at.date_input(key="timeline-date-from").set_value(date(2020, 1, 1)).run()
    at = at.date_input(key="timeline-date-to").set_value(date(2020, 12, 31)).run()
    assert not at.exception
    empty = _timeline_df(at)
    assert empty is None or len(empty.value) == 0
    at = at.button(key="timeline-reset").click().run()
    assert not at.exception
    assert len(_timeline_df(at).value) == full_n
    assert at.session_state["timeline-date-from"] is None
    assert at.session_state["timeline-date-to"] is None


# --- retrieval-proxy series are archive-only, never enter replay ---------------


def test_proxy_multivintage_timeline_stored_update_only(dash_env) -> None:
    at = _run_provenance(dash_env, _proxy_multivintage())
    assert not at.exception
    df = _timeline_df(at).value
    # Equal release/retrieval stamps -> stored updates, never confirmed releases.
    assert set(df["Type"]) <= {"stored_update", "revision"}
    assert "confirmed_release" not in set(df["Type"])
    stored = df[df["Type"] == "stored_update"]
    assert len(stored) > 0
    assert (stored["Confirmation"] == "missing").all()
    assert (stored["Confirmed publication"] == "unavailable").all()


def test_proxy_multivintage_replay_archive_only(dash_env) -> None:
    at = _run_provenance(dash_env, _proxy_multivintage())
    at = _select_period(at, "2024-01-01")
    assert not at.exception
    # No confirmed release -> no cutoff radio; the honest archive-only note renders.
    assert not _has_widget(at, "radio", "timeline-cutoff-mode")
    assert "archive-only, never enters replay" in _info_text(at)
    assert _metric_value(at, "Verified revision delta") is None


def test_single_vintage_no_three_cutoff_comparison(dash_env) -> None:
    at = _run_provenance(dash_env, no_confirmed_rows())
    assert not at.exception
    # A single vintage has no multi-vintage period -> no replay period selectbox.
    assert not _has_widget(at, "selectbox", "timeline-replay-period")
    assert "No multi-vintage period" in _info_text(at)


# --- the Overview latest-updates feed ------------------------------------------


def test_overview_latest_updates_feed_confirmed(dash_env) -> None:
    at = _run_provenance(dash_env, gdpc1_chain())
    assert not at.exception
    # The component-free feed summary renders (the "Latest updates" subheader is a
    # heading element; the markdown body carries the hand-derived finding).
    assert "latest update(s)" in _markdown_text(at)
    df = _updates_df(at).value
    assert len(df) > 0
    # GDPC1 confirmed releases are labeled confirmed, never ingestion-as-publication.
    assert (df["Update type"] == "confirmed release").all()
    assert (df["Public availability"] == "confirmed").all()
    assert (
        df["Confirmed publication"] != "unavailable (no confirmed release date)"
    ).all()


def test_overview_latest_updates_feed_proxy_stored(dash_env) -> None:
    at = _run_provenance(dash_env, _proxy_multivintage())
    assert not at.exception
    df = _updates_df(at).value
    assert len(df) > 0
    # A proxy series' latest update is a STORED update, never a publication.
    assert (df["Update type"] == "stored update").all()
    assert (df["Public availability"] == "unavailable").all()
    assert (
        df["Confirmed publication"] == "unavailable (no confirmed release date)"
    ).all()
