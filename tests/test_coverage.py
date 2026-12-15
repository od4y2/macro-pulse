"""U03 coverage and date-default tests: sparse-series legibility.

All inputs are ISOLATED SYNTHETIC fixtures (evidence_label="synthetic",
never presented as observed). The acceptance fixture is an annual
1960-2025 grid (66 periods) with values ONLY in the five Findex survey
years 2011/2014/2017/2021/2024 (5 observed, 61 source-confirmed gaps).
Every expectation below is independently calculated from that shape, not
read back from the code under test (data skill: compare a fixture to an
independently calculated expectation).

Layers covered:
- pure range/coverage/state helpers (views.assembly) tested as data;
- pure presentation (views.labels): coverage caption, explicit states,
  metadata-gated survey label;
- the Plotly figure (views.charts.line_chart): the initial x-range is the
  first/last VALID observation, full-history access expands it, gaps stay
  gaps (connectgaps=False), survey waves render as discrete markers, and
  NO annual observation is invented;
- headless dashboard wiring (AppTest.from_file) over a mocked service
  serving the synthetic fixture: coverage caption + full-history toggle +
  explicit no-data state, no exception, no paid generation.
"""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import macropulse.views.client as client_mod
import macropulse.views.fetch as fetch_mod
from macropulse.views.assembly import (
    chart_traces,
    connected_observed_pairs,
    country_view_rows,
    coverage_counts,
    coverage_state,
    default_chart_range,
    filter_by_period,
    grid_span,
    isolated_point_indices,
    observed_span,
)
from macropulse.views.charts import line_chart
from macropulse.views.client import QueryServiceClient
from macropulse.views.labels import (
    coverage_caption,
    coverage_state_note,
    survey_supported,
    survey_wave_note,
)

DASHBOARD = str(Path(__file__).resolve().parent.parent / "app" / "dashboard.py")

SURVEY_YEARS = (2011, 2014, 2017, 2021, 2024)
GRID_START, GRID_END = 1960, 2025
# Independently calculated: 2025 - 1960 + 1 = 66 periods; 5 observed; 61 gaps.
N_PERIODS = GRID_END - GRID_START + 1  # 66
N_OBSERVED = len(SURVEY_YEARS)  # 5
N_GAPS = N_PERIODS - N_OBSERVED  # 61


def obs(**overrides: object) -> dict:
    """One synthetic observation shaped like the service's ObservationOut."""
    base: dict[str, object] = {
        "indicator_id": "account_ownership_pct",
        "country_iso3": "USA",
        "period": "2011-01-01",
        "value": 60.0,
        "unit": "percent_of_adults",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": {
            "system": "world_bank",
            "code": "FX.OWN.TOTL.ZS",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": "2026-01-25T13:30:00Z",
        "retrieval_time": "2026-01-25T14:00:00Z",
        "vintage": "2026-01-25",
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def survey_fixture() -> list[dict]:
    """The acceptance fixture: 66 annual rows 1960-2025, values only in the
    five survey years; every other year a source-confirmed NULL gap."""
    rows = []
    for year in range(GRID_START, GRID_END + 1):
        if year in SURVEY_YEARS:
            rows.append(obs(period=f"{year}-01-01", value=60.0 + (year - 2011)))
        else:
            rows.append(
                obs(
                    period=f"{year}-01-01",
                    value=None,
                    missing_reason="wb_missing_value",
                )
            )
    return rows


def all_missing_fixture() -> list[dict]:
    return [
        obs(period=f"{y}-01-01", value=None, missing_reason="wb_missing_value")
        for y in range(GRID_START, GRID_END + 1)
    ]


# --- pure range helpers ---------------------------------------------------------


def test_observed_span_is_first_last_valid_not_grid() -> None:
    assert observed_span(survey_fixture()) == ("2011-01-01", "2024-01-01")


def test_grid_span_is_full_served_grid() -> None:
    assert grid_span(survey_fixture()) == ("1960-01-01", "2025-01-01")


def test_default_chart_range_is_observed_span() -> None:
    # U03 core: the initial window is the first/last VALID observation.
    assert default_chart_range(survey_fixture()) == ("2011-01-01", "2024-01-01")


def test_default_chart_range_falls_back_to_grid_when_all_missing() -> None:
    rows = all_missing_fixture()
    assert observed_span(rows) is None
    assert default_chart_range(rows) == ("1960-01-01", "2025-01-01")


def test_spans_on_single_observation() -> None:
    rows = [obs(period="2017-01-01", value=70.0)]
    assert observed_span(rows) == ("2017-01-01", "2017-01-01")
    assert grid_span(rows) == ("2017-01-01", "2017-01-01")
    assert default_chart_range(rows) == ("2017-01-01", "2017-01-01")


def test_spans_on_empty_input() -> None:
    assert observed_span([]) is None
    assert grid_span([]) is None
    assert default_chart_range([]) is None


def test_spans_ignore_missing_rows_for_observed_but_not_grid() -> None:
    rows = [
        obs(period="1960-01-01", value=None, missing_reason="wb_missing_value"),
        obs(period="2011-01-01", value=60.0),
        obs(period="2025-01-01", value=None, missing_reason="wb_missing_value"),
    ]
    assert observed_span(rows) == ("2011-01-01", "2011-01-01")
    assert grid_span(rows) == ("1960-01-01", "2025-01-01")


# --- unsorted order is irrelevant (order-independent) ---------------------------


def test_unsorted_order_yields_same_spans_and_counts() -> None:
    fixture = survey_fixture()
    expected_span = observed_span(fixture)
    expected_grid = grid_span(fixture)
    expected_counts = coverage_counts(fixture, ["USA"])
    for scrambled in (list(reversed(fixture)), fixture[33:] + fixture[:33]):
        assert observed_span(scrambled) == expected_span
        assert grid_span(scrambled) == expected_grid
        assert default_chart_range(scrambled) == expected_span
        assert coverage_counts(scrambled, ["USA"]) == expected_counts


# --- coverage counts on the acceptance fixture ----------------------------------


def test_coverage_counts_fixture_5_observed_66_periods_61_gaps() -> None:
    row = coverage_counts(survey_fixture(), ["USA"])[0]
    assert row["observed"] == N_OBSERVED == 5
    assert row["total_periods"] == N_PERIODS == 66
    assert row["missing"] == N_GAPS == 61
    assert row["source_no_data"] == 61  # every gap is a source-confirmed NULL row
    assert row["no_record"] == 0  # no retrieval gaps: the grid is fully served
    assert row["missing"] == row["source_no_data"] + row["no_record"]
    assert row["first_observed"] == "2011-01-01"
    assert row["last_observed"] == "2024-01-01"


def test_country_view_rows_expose_all_66_periods_with_named_gaps() -> None:
    rows = country_view_rows(survey_fixture())
    assert len(rows) == 66  # full history preserved in the table/export
    named_gaps = [r for r in rows if r["value"].startswith("missing")]
    assert len(named_gaps) == 61
    assert all(r["missing_reason"] == "wb_missing_value" for r in named_gaps)
    # No invented annual observation: a gap is named missing, never 0/blank.
    assert all(r["value"] != "0.0" for r in named_gaps)


# --- coverage_state + explicit state notes --------------------------------------


def test_coverage_state_vocabulary() -> None:
    assert coverage_state(survey_fixture()) == "ok"
    assert coverage_state(all_missing_fixture()) == "no_data"
    assert coverage_state([obs(period="2017-01-01", value=70.0)]) == "single"
    assert coverage_state([]) == "empty"


def test_coverage_state_note_none_for_normal() -> None:
    assert coverage_state_note(survey_fixture()) is None


def test_coverage_state_note_single_names_the_period() -> None:
    note = coverage_state_note([obs(period="2017-01-01", value=70.0)])
    assert note is not None
    assert "Single observation" in note
    assert "2017-01-01" in note
    assert "no trend" in note


def test_coverage_state_note_no_data_is_explicit() -> None:
    note = coverage_state_note(all_missing_fixture())
    assert note is not None
    assert "No observed values" in note
    assert "66 served periods" in note
    assert "nothing is interpolated or zero-filled" in note


def test_coverage_state_note_empty() -> None:
    assert coverage_state_note([]) == "No observations served for this selection."


# --- coverage caption: observed vs grid, source gaps vs retrieval gaps ----------


def test_coverage_caption_fixture_acceptance_numbers() -> None:
    caption = coverage_caption(survey_fixture())
    assert "**Observed** 5 values (2011-01-01 to 2024-01-01)" in caption
    assert "**Grid** 66 periods (1960-01-01 to 2025-01-01)" in caption
    assert "**Source-confirmed gaps** 61" in caption
    assert "**No record** 0" in caption


def test_coverage_caption_separates_source_gaps_from_no_record() -> None:
    # USA: 2011 observed, 2012 a source NULL gap; BRA's 2013 row puts 2013 on
    # the grid where USA has NO row -> a retrieval gap, counted separately.
    rows = [
        obs(country_iso3="USA", period="2011-01-01", value=60.0),
        obs(
            country_iso3="USA",
            period="2012-01-01",
            value=None,
            missing_reason="wb_missing_value",
        ),
        obs(country_iso3="BRA", period="2013-01-01", value=55.0),
    ]
    # Per-country split (independently calculated): USA has 1 source gap
    # (2012) and 1 retrieval gap (2013, on the grid via BRA, no USA row);
    # BRA has 2 retrieval gaps (2011, 2012). The caption aggregates these.
    by_country = {r["country"]: r for r in coverage_counts(rows, ["USA", "BRA"])}
    assert by_country["USA"]["source_no_data"] == 1
    assert by_country["USA"]["no_record"] == 1
    assert by_country["BRA"]["no_record"] == 2
    caption = coverage_caption(rows)
    assert "**Source-confirmed gaps** 1" in caption  # USA 2012 only
    assert "**No record** 3" in caption  # USA 2013 + BRA 2011/2012
    assert "not retrieval failures" in caption
    assert "retrieval/recording gap" in caption


def test_coverage_caption_all_missing_reports_zero_observed() -> None:
    # all_missing_fixture is 66 NULL rows (every served period is a source
    # gap), so the source-gap count is 66 - not the survey fixture's 61.
    caption = coverage_caption(all_missing_fixture())
    assert "**Observed** 0 values" in caption
    assert "**Grid** 66 periods" in caption
    assert "**Source-confirmed gaps** 66" in caption
    assert "**No record** 0" in caption


def test_coverage_caption_empty_input() -> None:
    assert coverage_caption([]) == "No observations."


# --- date filter (filter_by_period) ---------------------------------------------


def test_date_filter_excluding_every_value_yields_no_data() -> None:
    # 1960-2000 excludes all five survey years (2011-2024): only missing rows
    # remain, nothing observed, nothing invented.
    filtered = filter_by_period(survey_fixture(), "1960-01-01", "2000-01-01")
    assert len(filtered) == 41  # 1960..2000 inclusive
    assert all(o["value"] is None for o in filtered)
    assert coverage_state(filtered) == "no_data"
    assert observed_span(filtered) is None


def test_date_filter_after_last_observation_yields_no_data() -> None:
    filtered = filter_by_period(survey_fixture(), "2025-01-01", "2025-01-01")
    assert len(filtered) == 1
    assert filtered[0]["value"] is None
    assert coverage_state(filtered) == "no_data"


def test_date_filter_entirely_outside_grid_is_empty() -> None:
    filtered = filter_by_period(survey_fixture(), "1900-01-01", "1950-01-01")
    assert filtered == []
    assert coverage_state(filtered) == "empty"


def test_date_filter_inclusive_bounds_keep_observed() -> None:
    filtered = filter_by_period(survey_fixture(), "2011-01-01", "2024-01-01")
    assert len(filtered) == 14  # 2011..2024 inclusive
    assert sum(1 for o in filtered if o["value"] is not None) == 5
    assert coverage_state(filtered) == "ok"


def test_date_filter_single_period_is_single_observation() -> None:
    filtered = filter_by_period(survey_fixture(), "2011-01-01", "2011-01-01")
    assert len(filtered) == 1
    assert coverage_state(filtered) == "single"


def test_date_filter_start_after_end_is_empty_not_invented() -> None:
    # Invalid window: no period satisfies start <= p <= end -> empty, never a
    # fabricated row to fill the gap.
    assert filter_by_period(survey_fixture(), "2024-01-01", "2011-01-01") == []


def test_date_filter_unbounded_keeps_everything() -> None:
    assert filter_by_period(survey_fixture(), None, None) == survey_fixture()


def test_date_filter_preserves_every_provenance_field() -> None:
    fixture = survey_fixture()
    filtered = filter_by_period(fixture, "2011-01-01", "2011-01-01")
    original = next(o for o in fixture if o["period"] == "2011-01-01")
    assert filtered[0] == original  # all fields travel; nothing dropped/rounded


# --- metadata-gated survey label ------------------------------------------------


def test_survey_supported_reads_catalog_metadata() -> None:
    findex = {
        "coverage": "Global Findex survey years only (2011/2014/2017/2021/2024)",
        "comparability_notes": "Findex is survey-based and triennial",
        "limitations": "Survey years only - large temporal gaps by design",
    }
    assert survey_supported(findex) is True
    # Each field alone can support the label.
    for field in ("coverage", "comparability_notes", "limitations"):
        assert survey_supported({field: "a survey series"}) is True


def test_survey_not_supported_for_dense_annual_metadata() -> None:
    gdp = {
        "coverage": "All ten panel economies; annual",
        "comparability_notes": "WB national-accounts rebasing caveats apply",
        "limitations": "revisions",
    }
    assert survey_supported(gdp) is False
    assert survey_supported({}) is False
    assert survey_supported({"coverage": ""}) is False


def test_survey_supported_is_case_insensitive() -> None:
    assert survey_supported({"limitations": "SURVEY waves"}) is True


def test_survey_wave_note_gated_on_metadata() -> None:
    # Negative input must NOT contain the substring "survey" anywhere, or
    # the gate (correctly) treats it as survey-supported.
    assert survey_wave_note({"coverage": "annual; dense series"}) is None
    assert survey_wave_note({}) is None
    note = survey_wave_note({"coverage": "Global Findex survey years only"})
    assert note is not None
    assert "Survey waves" in note
    assert "source-confirmed gaps" in note
    assert "nothing is interpolated between waves" in note


# --- the Plotly figure: initial range, gaps, markers, no invented values --------


def test_line_chart_initial_range_is_observed_span() -> None:
    fixture = survey_fixture()
    fig = line_chart(
        chart_traces(fixture, ["USA"]),
        "Account ownership",
        "% of adults",
        x_range=default_chart_range(fixture),
    )
    assert list(fig.layout.xaxis.range) == ["2011-01-01", "2024-01-01"]


def test_line_chart_full_history_range_is_grid() -> None:
    fixture = survey_fixture()
    fig = line_chart(
        chart_traces(fixture, ["USA"]),
        "Account ownership",
        "% of adults",
        x_range=grid_span(fixture),
    )
    assert list(fig.layout.xaxis.range) == ["1960-01-01", "2025-01-01"]


def test_line_chart_without_range_auto_ranges() -> None:
    # Backward compatible: no x_range -> Plotly auto-range (range unset).
    fig = line_chart(chart_traces(survey_fixture(), ["USA"]), "t", "u")
    assert fig.layout.xaxis.range is None


def test_line_chart_keeps_every_period_and_invents_nothing() -> None:
    fixture = survey_fixture()
    traces = chart_traces(fixture, ["USA"])
    assert len(traces[0]["xs"]) == 66  # every served period on the trace
    ys = traces[0]["ys"]
    assert sum(1 for y in ys if y is not None) == 5
    assert sum(1 for y in ys if y is None) == 61
    assert 0.0 not in ys  # gaps are None, never zero-filled
    fig = line_chart(traces, "t", "u", x_range=default_chart_range(fixture))
    # The line trace carries all 66 points; the range only chooses the window.
    assert len(fig.data[0].x) == 66
    assert fig.data[0].connectgaps is False


def test_line_chart_survey_waves_render_as_discrete_markers() -> None:
    fixture = survey_fixture()
    traces = chart_traces(fixture, ["USA"])
    # No consecutive observed pair -> no bridging line; all 5 points isolated.
    assert connected_observed_pairs(traces[0]["ys"]) == []
    assert isolated_point_indices(traces[0]["xs"], traces[0]["ys"]) == [
        i for i, y in enumerate(traces[0]["ys"]) if y is not None
    ]
    fig = line_chart(traces, "t", "u", x_range=default_chart_range(fixture))
    marker_traces = [t for t in fig.data if t.mode == "markers"]
    assert len(marker_traces) == 1
    assert len(marker_traces[0].x) == 5  # the five survey years, marked
    assert list(marker_traces[0].x) == [f"{y}-01-01" for y in SURVEY_YEARS]


def test_line_chart_all_missing_has_no_observed_points() -> None:
    traces = chart_traces(all_missing_fixture(), ["USA"])
    fig = line_chart(traces, "t", "u", x_range=grid_span(all_missing_fixture()))
    assert all(y is None for y in fig.data[0].y)
    assert not [t for t in fig.data if t.mode == "markers"]  # nothing to mark


# --- headless dashboard wiring (AppTest.from_file, mocked synthetic service) ----


@pytest.fixture
def dash_env(monkeypatch):
    """No-op the cloud bootstrap and install a mocked service (U02 pattern)."""
    import macropulse.cloud_runtime as cr

    monkeypatch.setenv("MACROPULSE_API_URL", "http://test")
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    monkeypatch.setattr(cr, "boot", lambda: True)
    st.cache_data.clear()

    def install(handler) -> None:
        class MockClient(QueryServiceClient):
            def __init__(self, base_url: str = "http://test", **kw: object) -> None:
                super().__init__(base_url, transport=httpx.MockTransport(handler), **kw)

            @classmethod
            def from_env(cls, **kw: object) -> MockClient:
                return cls("http://test", **kw)

        monkeypatch.setattr(client_mod, "QueryServiceClient", MockClient)
        monkeypatch.setattr(fetch_mod, "QueryServiceClient", MockClient)

    yield install
    st.cache_data.clear()


def _page(rows: list[dict], total: int) -> httpx.Response:
    response = httpx.Response(200, json=rows)
    response.headers["X-Total-Count"] = str(total)
    return response


def _survey_handler(rows: list[dict]):
    """Serve one country (USA) + one indicator (account_ownership_pct) so the
    default selection renders the synthetic fixture; the real catalog supplies
    the survey metadata for the gated label."""

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/health":
            return httpx.Response(200, json={"status": "ok", "data_mode": "database"})
        if path == "/countries":
            return _page([{"iso3": "USA", "name": "United States"}], 1)
        if path == "/indicators":
            return _page(
                [
                    {
                        "indicator_id": "account_ownership_pct",
                        "name": "Account ownership (% of adults)",
                        "unit": "percent_of_adults",
                        "module": "digital-inclusion",
                        "frequency": "annual",
                        "seasonal_adjustment": "not_seasonally_adjusted",
                        "fallback_status": "primary-and-fallback",
                    }
                ],
                1,
            )
        if path == "/observations":
            return _page(rows, len(rows))
        return httpx.Response(404, text="not found")

    return handler


def _caption_text(at: AppTest) -> str:
    return "\n".join(c.value or "" for c in at.caption)


def test_dashboard_fixture_shows_coverage_and_full_history_toggle(dash_env) -> None:
    dash_env(_survey_handler(survey_fixture()))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    text = _caption_text(at)
    # Acceptance: 5 observations over 2011-2024, 66 grid periods, 61 gaps.
    assert "**Observed** 5 values (2011-01-01 to 2024-01-01)" in text
    assert "**Grid** 66 periods (1960-01-01 to 2025-01-01)" in text
    assert "**Source-confirmed gaps** 61" in text
    # Survey label renders because the real catalog metadata supports it.
    assert "Survey waves" in text
    # Full-history access is a native, stable-key checkbox.
    cb = at.checkbox(key="country-full-history-USA-account_ownership_pct")
    assert cb is not None
    assert cb.value is False  # opens on the observed span by default


def test_dashboard_full_history_toggle_reruns_without_exception(dash_env) -> None:
    dash_env(_survey_handler(survey_fixture()))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    cb = at.checkbox(key="country-full-history-USA-account_ownership_pct")
    cb.check().run()
    assert not at.exception
    assert cb.value is True
    # Coverage headline survives the toggle (the table/export are unchanged).
    assert "**Grid** 66 periods" in _caption_text(at)


def test_dashboard_all_missing_shows_explicit_no_data_state(dash_env) -> None:
    dash_env(_survey_handler(all_missing_fixture()))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    # The blank chart is explained explicitly, never silent.
    info_text = "\n".join(i.value or "" for i in at.info)
    assert "No observed values" in info_text
    assert "66 served periods" in info_text
