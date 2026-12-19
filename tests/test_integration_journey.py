"""U12 Integration and Rollback Rehearsal - END-TO-END first-visit journey (AppTest).

A VERIFICATION unit: no new feature, no src/app change. This module drives the
COMPLETE first-visit journey across every dashboard tab in ONE AppTest session
and RECONCILES the shared values and shared filters between the tabs, so a single
mocked dataset is proven to render the SAME underlying observation everywhere it
appears (Overview headline == Country table == Comparison matrix cell == Research
paired observation == Provenance row == Revision history == Replay history ==
Briefing thematic entry), and a filter set on one tab (economy / indicator / as-of)
propagates and persists across the others.

Seven required scenarios:
  1. complete healthy journey - shared value + shared filters reconciled across
     tabs (synthetic panel), plus the briefing leg on the real-evidence branch;
  2. cold start - first visit renders the first interpretable observation with
     NO AI request and no exception (full panel and a single-observation economy);
  3. sparse data - survey-wave series renders the observed-span default window and
     the coverage / missingness captions; gaps stay gaps; reconciled across tabs;
  4. API outage - bounded, user-initiated recovery (scoped Overview failure that
     does NOT st.stop the other tabs, and a full service failure that does);
  5. stale cache - context change (country / as-of / data-version) invalidates the
     stored briefing; TTL-bounded fetch cache; paid generation never cached;
  6. unavailable vintages - revision / replay honest unavailable states, no
     fabricated vintage, no implied release from ingestion alone;
  7. invalid AI response - fabricated / invalid claims rejected (audited, never
     presented), deterministic fallback visible, synthetic-cited observation never
     presented, navigation + Overview preview add ZERO paid calls.

Reuse, no drift: the U07 MockTransport / dash_env / _panel_handler / _obs machinery
and the U09/U10/U11 lab helpers are IMPORTED (read-only) from the sibling test
modules. Every paid service is mocked with httpx.MockTransport; the "Generate
briefing" button is clicked ONLY against the mock (the established AppTest
pattern) - never a real provider call. A non-GET request counter proves navigation
and the read-only Overview preview are paid-call neutral.

Evidence isolation: product flows / exports use evidence_label="synthetic". The
briefing real-evidence branch is exercised with real-labeled SYNTHETIC payloads
(the S16 engine convention, mirrored from U11) - never a live or real dataset.

Every expectation is a HAND-DERIVED constant from the served rows and the pinned
contract strings - never read back from the wiring under test. Observation period,
publication (release_time), ingestion (retrieval_time) and the freshness as-of date
are kept DISTINCT; missing values are named, never zero-filled or interpolated.
"""

from __future__ import annotations

from datetime import date

import httpx
import pytest
from streamlit.testing.v1 import AppTest
from test_briefing_lab import (
    _GDP_CALC,
    _GDP_CHANGE,
    _REJECTED_REASON,
    _THEME_COLS,
    _briefing_handler,
    _briefing_rows,
    _briefing_summary_md,
    _generate,
    _method_df,
    _ref,
    _set_as_of,
    _subheaders,
    _theme_df,
    _usa_briefing,
    _warning_text,
)
from test_display_modes import (
    GRID_END,
    GRID_START,
    N_GAPS,
    N_OBSERVED,
    N_PERIODS,
    SURVEY_YEARS,
    _selectbox,
    survey_fixture,
)
from test_overview import _overview_metrics, _overview_text
from test_replay_lab import (
    _NO_RELEASE_DISPLAY,
    _proxyize,
    _release_df,
)
from test_replay_lab import _excl_df as _replay_excl_df
from test_replay_lab import (
    _hist_df as _replay_hist_df,
)
from test_research_lab import (
    COUNTRY_NAMES,
    DASHBOARD,
    PANEL_COUNTRIES,
    PANEL_INDICATORS,
    _caption_text,
    _fig,
    _info_text,
    _markdown_text,
    _obs,
    _pairs_df,
    _panel_handler,
    _panel_rows,
    _scatter_markers,
)
from test_research_lab import dash_env as _u07_dash_env  # noqa: F401  (pytest fixture)
from test_revision_lab import _cov_df
from test_revision_lab import _hist_df as _rev_hist_df

from macropulse.views.fetch import CACHE_TTL, DATA_VERSION
from macropulse.views.labels import (
    BRIEFING_PREVIEW_NOTE,
    BRIEFING_STALE_NOTE,
    NO_MULTIVINTAGE_NOTE,
    REPLAY_NO_RELEASE_NOTE,
    REPLAY_UNAVAILABLE_NOTE,
)
from macropulse.views.summary import SUMMARY_PREAMBLE


@pytest.fixture
def dash_env(request):
    """Reuse the U07 synthetic-panel environment verbatim (no drift)."""
    return request.getfixturevalue("_u07_dash_env")


# --- hand-derived column signatures (AppTest dataframes expose NO key) ---------

_COUNTRY_COLS = [
    "indicator_id",
    "period",
    "value",
    "unit",
    "frequency",
    "vintage",
    "evidence_label",
    "quality_grade",
    "source",
    "source_role",
    "release_time",
    "retrieval_time",
    "missing_reason",
]
_FRESHNESS_COLS = [
    "country_iso3",
    "indicator_id",
    "last_observed",
    "age_months",
    "age_steps",
    "days_since_retrieval",
    "state",
]
_COMP_FRESH_COLS = [
    "country",
    "observed",
    "missing",
    "source_no_data",
    "no_record",
    "total_periods",
    "first_observed",
    "last_observed",
    "age_steps",
    "state",
]
_PROV_COLS = [
    "period",
    "vintage",
    "value",
    "is_latest_vintage",
    "quality_grade",
    "evidence_label",
    "source",
    "release_time",
    "retrieval_time",
    "missing_reason",
]

# The base synthetic panel's USA real GDP growth endpoint (hand-derived from
# test_research_lab.GDP USA {2024: 2.8}); the SAME value must appear on every tab.
_GDP_2024 = "2.8"
_GDP_PERIOD = "2024-01-01"
# The U11 real-labeled synthetic acceptance endpoint (gdp 2025 = 2.4).
_GDP_2025 = "2.4"
_GDP_PERIOD_2025 = "2025-01-01"
_VINTAGE = "2026-01-25"
_RELEASE = "2026-01-25T13:30:00Z"
_RETRIEVAL = "2026-01-25T14:00:00Z"
# Findex survey-wave observed values (60.0 + (year - 2011)); 2024 wave = 73.0.
_SURVEY_VALUES = [60.0, 63.0, 66.0, 70.0, 73.0]
_ACCOUNT_2024 = "73.0"


# --- small local helpers -------------------------------------------------------


def _countries() -> list[dict]:
    return [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]


def _df(at: AppTest, cols: list[str]):
    """The unique dataframe whose EXACT column signature is ``cols``."""
    return next(df for df in at.dataframe if list(df.value.columns) == cols)


def _row(df, **match):
    v = df.value
    for col, val in match.items():
        v = v[v[col] == val]
    return v.iloc[0]


def _multiselect(at: AppTest, label: str):
    return next(m for m in at.multiselect if m.label == label)


def _guard(base, counts: dict):
    """Count every non-GET request (the paid-call neutrality counter). The only
    non-GET route in the dashboard is POST /briefing, so non_get == briefing."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method != "GET":
            counts["non_get"] = counts.get("non_get", 0) + 1
        return base(request)

    return handler


def _guarded_panel(counts: dict, rows: list[dict] | None = None):
    rows = _panel_rows() if rows is None else rows
    return _guard(_panel_handler(rows, _countries(), PANEL_INDICATORS, counts), counts)


def _run(dash_env, handler) -> AppTest:
    dash_env(handler)
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    return at


def _sparse_rows() -> list[dict]:
    """Base synthetic panel with the USA account-ownership series replaced by the
    66-period survey-wave fixture (5 observed waves, 61 source-confirmed gaps)."""
    rows = [
        r
        for r in _panel_rows()
        if not (
            r["country_iso3"] == "USA" and r["indicator_id"] == "account_ownership_pct"
        )
    ]
    return rows + survey_fixture("USA")


# --- scenario 1: complete healthy journey (shared value + shared filters) ------


def test_journey_healthy_shared_value_and_filters(dash_env) -> None:
    """ONE session walks Overview -> Country -> Comparison -> Research ->
    Provenance (revisions) -> Replay -> Briefing on a SINGLE synthetic panel and
    reconciles the SAME USA real-GDP-growth 2024 value (2.8) on every surface, plus
    the shared filters (economy USA, indicator gdp, as-of 2026-03-01) propagating
    and persisting. No Streamlit exception and ZERO paid calls on navigation."""
    counts: dict = {}
    at = _run(dash_env, _guarded_panel(counts))
    assert [t.label for t in at.tabs] == [
        "Overview",
        "Country view",
        "Comparison view",
        "Research lab",
        "Provenance view",
        "AI briefing",
    ]

    # Shared freshness filter: pin the as-of date FIRST so every tab computes
    # freshness against the SAME date (distinct from observation/publication/
    # ingestion timestamps, which stay 2024-01-01 / 2026-01-25).
    _set_as_of(at, date(2026, 3, 1))
    assert at.selectbox(key="overview-economy").value == "USA"

    # Overview headline latest == 2.8 (% per year), +0.3 pp vs 2023-01-01 (up).
    metrics = _overview_metrics(at)
    assert metrics["Real GDP growth"] == "2.8 % per year"
    assert "2.8" in _overview_text(at, "markdown")
    assert SUMMARY_PREAMBLE in _overview_text(at, "caption")

    # Country view: economy USA + indicator gdp (shared filters).
    _selectbox(at, "Country").set_value("USA").run()
    assert not at.exception
    _multiselect(at, "Indicators (one for the chart; several for the table)").set_value(
        ["gdp_real_growth"]
    ).run()
    assert not at.exception
    country = _row(_df(at, _COUNTRY_COLS), period=_GDP_PERIOD)
    assert country["value"] == _GDP_2024
    assert country["vintage"] == _VINTAGE
    assert country["evidence_label"] == "synthetic"
    assert country["quality_grade"] == "◌ ungraded"
    assert country["source"] == "synthetic · SYN"
    # observation / publication / ingestion stay DISTINCT.
    assert country["release_time"] == _RELEASE
    assert country["retrieval_time"] == _RETRIEVAL
    assert country["period"] != country["vintage"]
    # shared as-of propagates to Country freshness: 26 calendar months, and an
    # annual step is 12 months, so age_steps == 26 / 12 (>= 2 -> lagging).
    fresh = _row(
        _df(at, _FRESHNESS_COLS), country_iso3="USA", indicator_id="gdp_real_growth"
    )
    assert fresh["last_observed"] == _GDP_PERIOD
    assert int(fresh["age_months"]) == 26
    assert float(fresh["age_steps"]) == 26 / 12
    assert int(fresh["days_since_retrieval"]) == 35
    assert fresh["state"] == "lagging"
    assert "**Freshness** computed against 2026-03-01." in _caption_text(at)

    # Comparison view: same indicator, USA + CHN; matrix cell USA 2024 == 2.8.
    _selectbox(at, "Indicator").set_value("gdp_real_growth").run()
    assert not at.exception
    at.multiselect(key="comparison-countries").set_value(["USA", "CHN"]).run()
    assert not at.exception
    matrix = _df(at, ["period", "USA", "CHN"])
    assert _row(matrix, period=_GDP_PERIOD)["USA"] == _GDP_2024
    assert _row(matrix, period=_GDP_PERIOD)["CHN"] == "5.0"
    assert "**Freshness** computed against 2026-03-01." in _caption_text(at)
    comp_fresh = _row(_df(at, _COMP_FRESH_COLS), country="USA")
    assert int(comp_fresh["observed"]) == 6
    assert int(comp_fresh["missing"]) == 0
    assert float(comp_fresh["age_steps"]) == 26 / 12
    assert comp_fresh["state"] == "lagging"

    # Research lab: paired observation X=gdp Y=unemployment, economy USA, lag 0.
    at.selectbox(key="research-lab-x").set_value("gdp_real_growth").run()
    assert not at.exception
    at.selectbox(key="research-lab-y").set_value("unemployment_rate").run()
    assert not at.exception
    assert at.selectbox(key="research-lab-economy").value == "USA"
    pairs = _pairs_df(at).value
    assert len(pairs) == 6  # 2019-2024 (2018 unemployment NULL excluded)
    pair = _row(_pairs_df(at), country_iso3="USA", x_period=_GDP_PERIOD)
    assert pair["x_value"] == _GDP_2024
    assert pair["y_value"] == "4.0"
    assert pair["x_evidence_label"] == "synthetic"

    # Provenance (all vintages) + revision history: same 2.8, single vintage.
    at.selectbox(key="provenance-country").set_value("USA").run()
    assert not at.exception
    at.selectbox(key="provenance-indicator").set_value("gdp_real_growth").run()
    assert not at.exception
    prov = _row(_df(at, _PROV_COLS), period=_GDP_PERIOD)
    assert prov["value"] == _GDP_2024
    assert prov["is_latest_vintage"]
    rev = _row(_rev_hist_df(at), period=_GDP_PERIOD)
    assert rev["latest_stored_value"] == _GDP_2024
    assert int(rev["n_vintages"]) == 1
    assert rev["status"] == "single_vintage"
    assert rev["revision"] == "unavailable (single vintage)"

    # Replay (latest available): same 2.8, confirmed release 2026-01-25, status ok.
    replay = _row(_replay_hist_df(at), period=_GDP_PERIOD)
    assert replay["selected_value"] == _GDP_2024
    assert replay["confirmed_release"] == _VINTAGE
    assert replay["status"] == "ok"

    # Briefing tab: nothing generated yet, ZERO paid calls so far.
    assert "No briefing generated yet" in _info_text(at)
    assert counts.get("briefing", 0) == 0
    assert counts.get("non_get", 0) == 0

    # RECONCILE: the SAME underlying value on every surface (one consistent dataset).
    shared = {
        "overview": metrics["Real GDP growth"].split(" ")[0],
        "country": country["value"],
        "comparison": _row(matrix, period=_GDP_PERIOD)["USA"],
        "research": pair["x_value"],
        "provenance": prov["value"],
        "revision": rev["latest_stored_value"],
        "replay": replay["selected_value"],
    }
    assert set(shared.values()) == {_GDP_2024}

    # Shared filters PERSIST across other-tab interactions and pure reruns, and
    # navigation adds ZERO extra fetches (TTL-bounded cache) and ZERO paid calls.
    at.multiselect(key="comparison-countries").set_value(["BRA"]).run()
    at.selectbox(key="research-lab-economy").set_value("BRA").run()
    at.multiselect(key="comparison-countries").set_value(["USA", "CHN"]).run()
    at.selectbox(key="research-lab-economy").set_value("USA").run()
    assert not at.exception
    baseline = counts["observations"]
    at.run()
    assert not at.exception
    assert counts["observations"] == baseline  # cache hit, no refetch on rerun
    assert _selectbox(at, "Country").value == "USA"
    assert _multiselect(
        at, "Indicators (one for the chart; several for the table)"
    ).value == ["gdp_real_growth"]
    assert at.selectbox(key="overview-economy").value == "USA"
    assert at.selectbox(key="provenance-country").value == "USA"
    assert at.selectbox(key="provenance-indicator").value == "gdp_real_growth"
    as_of = next(
        e for e in at.date_input if "As-of date (freshness)" in (e.label or "")
    )
    assert as_of.value == date(2026, 3, 1)
    assert counts.get("non_get", 0) == 0


def test_journey_healthy_briefing_leg_real_evidence(dash_env) -> None:
    """The briefing leg of the healthy journey on the real-evidence branch (U11
    S16 convention: real-labeled SYNTHETIC payloads). ONE mocked Generate reconciles
    the SAME gdp 2025 value (2.4) across all seven surfaces PLUS the thematic entry,
    methodology calculation and the read-only Overview preview; navigation keeps the
    paid-call counter at exactly one."""
    counts: dict = {}
    response = _usa_briefing()
    handler = _guard(_briefing_rows_handler(counts, response), counts)
    at = _run(dash_env, handler)

    # Overview headline latest gdp 2025 == 2.4.
    metrics = _overview_metrics(at)
    assert metrics["Real GDP growth"] == "2.4 % per year"

    # Country USA gdp 2025 == 2.4, real evidence, official quality, WB source.
    _selectbox(at, "Country").set_value("USA").run()
    _multiselect(at, "Indicators (one for the chart; several for the table)").set_value(
        ["gdp_real_growth"]
    ).run()
    assert not at.exception
    country = _row(_df(at, _COUNTRY_COLS), period=_GDP_PERIOD_2025)
    assert country["value"] == _GDP_2025
    assert country["evidence_label"] == "real"
    assert country["quality_grade"] == "● official"
    assert country["source"] == "world_bank · NY.GDP.MKTP.KD.ZG"

    # Comparison USA 2025 == 2.4; CHN has no 2025 row -> named missing, never zero.
    _selectbox(at, "Indicator").set_value("gdp_real_growth").run()
    at.multiselect(key="comparison-countries").set_value(["USA", "CHN"]).run()
    assert not at.exception
    matrix = _df(at, ["period", "USA", "CHN"])
    assert _row(matrix, period=_GDP_PERIOD_2025)["USA"] == _GDP_2025
    assert _row(matrix, period=_GDP_PERIOD_2025)["CHN"] == "missing"

    # Research paired observation X=gdp Y=unemp USA: 2025 pair (2.4, 5.2), real.
    at.selectbox(key="research-lab-x").set_value("gdp_real_growth").run()
    at.selectbox(key="research-lab-y").set_value("unemployment_rate").run()
    assert not at.exception
    pairs = _pairs_df(at).value
    assert len(pairs) == 2  # 2024, 2025
    pair = _row(_pairs_df(at), country_iso3="USA", x_period=_GDP_PERIOD_2025)
    assert pair["x_value"] == _GDP_2025
    assert pair["y_value"] == "5.2"
    assert pair["x_evidence_label"] == "real"

    # Provenance + revision + replay all carry 2.4 for 2025.
    at.selectbox(key="provenance-country").set_value("USA").run()
    at.selectbox(key="provenance-indicator").set_value("gdp_real_growth").run()
    assert not at.exception
    prov = _row(_df(at, _PROV_COLS), period=_GDP_PERIOD_2025)
    assert prov["value"] == _GDP_2025
    rev = _row(_rev_hist_df(at), period=_GDP_PERIOD_2025)
    assert rev["latest_stored_value"] == _GDP_2025
    replay = _row(_replay_hist_df(at), period=_GDP_PERIOD_2025)
    assert replay["selected_value"] == _GDP_2025
    assert replay["confirmed_release"] == _VINTAGE
    assert replay["status"] == "ok"

    # ONE explicit Generate against the MOCK -> exactly one paid call.
    assert counts.get("briefing", 0) == 0
    _generate(at)
    assert counts["briefing"] == 1
    assert counts["non_get"] == 1
    tdf = _theme_df(at).value
    gdp_entry = tdf[tdf["indicator"] == "Real GDP growth"].iloc[0]
    assert gdp_entry["value"] == _GDP_2025
    assert gdp_entry["change"] == _GDP_CHANGE
    mdf = _method_df(at).value
    gdp_method = mdf[mdf["indicator_id"] == "gdp_real_growth"].iloc[0]
    assert gdp_method["calculation"] == _GDP_CALC
    # Read-only Overview preview matches the verified briefing (no new POST).
    assert "Briefing preview" in _subheaders(at)
    assert BRIEFING_PREVIEW_NOTE in _caption_text(at)
    assert any(
        "USA: 2 validated statement(s), 1 rejected claim(s) - status completed."
        in (m.value or "")
        for m in at.markdown
    )

    shared = {
        "overview": metrics["Real GDP growth"].split(" ")[0],
        "country": country["value"],
        "comparison": _row(matrix, period=_GDP_PERIOD_2025)["USA"],
        "research": pair["x_value"],
        "provenance": prov["value"],
        "revision": rev["latest_stored_value"],
        "replay": replay["selected_value"],
        "briefing": gdp_entry["value"],
    }
    assert set(shared.values()) == {_GDP_2025}

    # Navigation / preview reruns add ZERO paid calls.
    at.selectbox(key="overview-economy").set_value("BRA").run()
    at.selectbox(key="overview-economy").set_value("USA").run()
    at.run()
    assert not at.exception
    assert counts["briefing"] == 1
    assert counts["non_get"] == 1


def _briefing_rows_handler(counts: dict, response: dict):
    return _briefing_handler(
        _briefing_rows(), _countries(), PANEL_INDICATORS, counts, response
    )


# --- scenario 2: cold start ----------------------------------------------------


def test_journey_cold_start_first_visit(dash_env) -> None:
    """First visit (no interaction) renders the first interpretable observation -
    the Overview USA headline cards - with NO AI request and no exception."""
    counts: dict = {}
    at = _run(dash_env, _guarded_panel(counts))
    assert len(at.tabs) == 6
    assert at.selectbox(key="overview-economy").value == "USA"
    metrics = _overview_metrics(at)
    assert metrics == {
        "Real GDP growth": "2.8 % per year",
        "Consumer price inflation": "2.9 % per year",
        "Unemployment rate": "4 %",
        "Short-term policy rate": "5.12 % per annum",
    }
    # The component-free text summary renders the headline before any chart.
    assert "2.8" in _overview_text(at, "markdown")
    assert "2024-01-01" in _overview_text(at, "markdown")
    assert SUMMARY_PREAMBLE in _overview_text(at, "caption")
    # No AI request on a cold visit; every request was a GET.
    assert counts.get("briefing", 0) == 0
    assert counts.get("non_get", 0) == 0
    assert "No briefing generated yet" in _info_text(at)


def test_journey_cold_start_single_observation(dash_env) -> None:
    """A first visit to an economy with ONE served observation still renders that
    first interpretable value (no trend invented), names the other headline series
    Unavailable, and makes NO AI request and no exception."""
    counts: dict = {}
    rows = [_obs("gdp_real_growth", "USA", "2024-01-01", 2.8)]
    at = _run(dash_env, _guarded_panel(counts, rows))
    metrics = _overview_metrics(at)
    assert metrics["Real GDP growth"] == "2.8 % per year"
    assert metrics["Consumer price inflation"] == "Unavailable"
    assert metrics["Unemployment rate"] == "Unavailable"
    assert metrics["Short-term policy rate"] == "Unavailable"
    assert "No observations served for this economy." in _overview_text(at, "caption")
    assert counts.get("briefing", 0) == 0
    assert counts.get("non_get", 0) == 0


# --- scenario 3: sparse survey-wave data ---------------------------------------


def test_journey_sparse_survey_waves(dash_env) -> None:
    """A survey-wave series (account ownership, isolated points) renders the
    observed-span default window and the coverage / missingness captions; gaps stay
    gaps (never interpolated / zero-filled); the observed 2024 wave (73.0) is
    reconciled across Country table, Comparison matrix and the Research pair."""
    counts: dict = {}
    at = _run(dash_env, _guarded_panel(counts, _sparse_rows()))

    _selectbox(at, "Country").set_value("USA").run()
    _multiselect(at, "Indicators (one for the chart; several for the table)").set_value(
        ["account_ownership_pct"]
    ).run()
    assert not at.exception

    # Default window is the OBSERVED span, not the full served grid.
    fig = _fig(at, "country-view-chart")
    assert fig["layout"]["xaxis"]["range"] == ["2011-01-01", "2024-01-01"]
    # The analytical line keeps every served period (None at gaps), never bridges.
    line = next(
        t
        for t in fig["data"]
        if t.get("mode") == "lines" and t.get("hoverinfo") != "skip"
    )
    assert line["connectgaps"] is False
    assert len(line["x"]) == N_PERIODS
    assert sum(1 for y in line["y"] if y is None) == N_GAPS
    # Isolated observed points get explicit markers (the five survey waves).
    markers = _scatter_markers(fig)
    iso = next(
        t for t in markers if list(t["x"]) == [f"{y}-01-01" for y in SURVEY_YEARS]
    )
    assert list(iso["y"]) == _SURVEY_VALUES

    # Coverage + missingness + survey-wave captions (hand-derived).
    cap = _caption_text(at)
    assert "**Observed** 5 values (2011-01-01 to 2024-01-01)" in cap
    assert "**Grid** 66 periods (1960-01-01 to 2025-01-01)" in cap
    assert "**Source-confirmed gaps** 61" in cap
    assert "**No record** 0" in cap
    assert "**Source-confirmed gaps** 61 periods" in cap
    assert "wb_missing_value x61" in cap
    assert "Nothing is interpolated or zero-filled." in cap
    assert "**Survey waves** this indicator is survey-based" in cap

    # Country table: 66 rows, 5 observed values, 61 named missing, never zero-filled.
    table = _df(at, _COUNTRY_COLS).value
    assert len(table) == N_PERIODS
    observed = table[table["value"] != "missing (wb_missing_value)"]
    assert len(observed) == N_OBSERVED
    assert set(observed["value"]) == {"60.0", "63.0", "66.0", "70.0", "73.0"}
    assert (table["value"] == "missing (wb_missing_value)").sum() == N_GAPS
    assert "0.0" not in set(table["value"])
    assert _row(_df(at, _COUNTRY_COLS), period="2024-01-01")["value"] == _ACCOUNT_2024

    # Full-history access widens the window to the served grid; table unchanged.
    at.checkbox(key="country-full-history-USA-account_ownership_pct").check().run()
    assert not at.exception
    full = _fig(at, "country-view-chart")
    assert full["layout"]["xaxis"]["range"] == [
        f"{GRID_START}-01-01",
        f"{GRID_END}-01-01",
    ]
    assert len(_df(at, _COUNTRY_COLS).value) == N_PERIODS

    # Comparison matrix (USA only) reconciles the 2024 wave and names a gap.
    _selectbox(at, "Indicator").set_value("account_ownership_pct").run()
    at.multiselect(key="comparison-countries").set_value(["USA"]).run()
    assert not at.exception
    matrix = _df(at, ["period", "USA"])
    assert _row(matrix, period="2024-01-01")["USA"] == _ACCOUNT_2024
    assert _row(matrix, period="2021-01-01")["USA"] == "70.0"
    assert _row(matrix, period="2022-01-01")["USA"] == "missing (wb_missing_value)"

    # Research financial-inclusion cross-section: USA pair (internet 93.0, account
    # 73.0) at the latest common observed wave 2024 - the SAME 73.0.
    at.button(key="research-lab-preset-financial_inclusion").click().run()
    assert not at.exception
    pair = _row(_pairs_df(at), country_iso3="USA", y_period="2024-01-01")
    assert pair["y_value"] == _ACCOUNT_2024
    assert pair["x_value"] == "93.0"
    assert counts.get("non_get", 0) == 0


# --- scenario 4: API outage (bounded recovery) ---------------------------------


def test_journey_api_outage_overview_scoped_recovery(dash_env) -> None:
    """A scoped Overview fetch failure renders a bounded recovery (error + readable
    message + ONE user-initiated Retry) WITHOUT st.stop crashing the other tabs; the
    retry re-fetches and the headline renders. No automatic retry loop."""
    counts: dict = {}
    state = {"fail_overview": True}
    base = _panel_handler(_panel_rows(), _countries(), PANEL_INDICATORS, counts)

    def handler(request: httpx.Request) -> httpx.Response:
        p = request.url.params
        if (
            state["fail_overview"]
            and request.url.path == "/observations"
            and p.get("country_iso3") == "USA"
            and p.get("indicator_id") is None
        ):
            counts["overview_attempts"] = counts.get("overview_attempts", 0) + 1
            return httpx.Response(500, text="synthetic outage")
        return base(request)

    at = _run(dash_env, _guard(handler, counts))
    # Other tabs survive (no st.stop): all six tabs still render.
    assert len(at.tabs) == 6
    assert not at.exception
    err = "\n".join(e.value or "" for e in at.error)
    assert "no overview is shown rather than inferred" in err
    recovery = _markdown_text(at)
    assert "Recover" in recovery
    assert "no automatic retry loop" in recovery
    assert any(b.key == "retry-overview" for b in at.button)
    # Bounded: exactly ONE attempt for the failing fetch (non-200 is not retried).
    assert counts["overview_attempts"] == 1
    # A plain rerun does not auto-loop; it re-attempts once more, still bounded.
    at.run()
    assert counts["overview_attempts"] == 2
    # The other tabs still show data while Overview is down.
    assert _df(at, ["period", "BRA", "CHN", "DEU"]) is not None

    # User-initiated retry after recovery -> the headline renders.
    state["fail_overview"] = False
    next(b for b in at.button if b.key == "retry-overview").click().run()
    assert not at.exception
    assert _overview_metrics(at)["Real GDP growth"] == "2.8 % per year"
    assert counts.get("non_get", 0) == 0


def test_journey_api_outage_full_service_retry(dash_env) -> None:
    """A full service outage (connection refused) renders the bounded recovery path
    and st.stop (no tabs); the single user-initiated Retry once restores the whole
    dashboard. The client's bounded retry (2 attempts) is not an automatic loop."""
    counts: dict = {}
    state = {"down": True}
    base = _panel_handler(_panel_rows(), _countries(), PANEL_INDICATORS, counts)

    def handler(request: httpx.Request) -> httpx.Response:
        if state["down"]:
            counts["attempts"] = counts.get("attempts", 0) + 1
            raise httpx.ConnectError("connection refused")
        return base(request)

    at = _run(dash_env, _guard(handler, counts))
    assert len(at.tabs) == 0  # st.stop on a full service failure
    err = "\n".join(e.value or "" for e in at.error)
    assert "no data is shown rather than inferred" in err
    recovery = _markdown_text(at)
    assert "Recover" in recovery
    assert "no automatic retry loop" in recovery
    assert any(b.label == "Retry once" for b in at.button)
    # Bounded client retry: health() makes exactly 2 attempts, not a loop.
    assert counts["attempts"] == 2

    state["down"] = False
    next(b for b in at.button if b.label == "Retry once").click().run()
    assert not at.exception
    assert len(at.tabs) == 6
    assert _overview_metrics(at)["Real GDP growth"] == "2.8 % per year"
    assert counts.get("non_get", 0) == 0


# --- scenario 5: stale cache / context invalidation ----------------------------


def test_journey_stale_cache_context_invalidates_briefing(dash_env) -> None:
    """A stored briefing is invalidated when its context changes - economy, as-of
    date, or data version (the fingerprint embeds all three): stale warning, no
    stale thematic content, and the read-only Overview preview hidden. Each context
    change adds ZERO paid calls; restoring the context restores the preview."""
    counts: dict = {}
    at = _run(dash_env, _guard(_briefing_rows_handler(counts, _usa_briefing()), counts))
    _set_as_of(at, date(2026, 3, 1))
    _generate(at)
    assert counts["briefing"] == 1
    # Hand-derived fingerprint: country|as-of|data-version.
    assert (
        at.session_state["briefing_result"]["context_fingerprint"]
        == "USA|2026-03-01|s03-v1:synthetic-v1"
    )
    assert "Briefing preview" in _subheaders(at)
    assert "Thematic evidence" in _subheaders(at)

    # Economy change invalidates (no new POST); switching back restores.
    at.selectbox(key="briefing-country").set_value("BRA").run()
    assert not at.exception
    assert BRIEFING_STALE_NOTE in _warning_text(at)
    assert "Thematic evidence" not in _subheaders(at)
    assert counts["briefing"] == 1
    at.selectbox(key="briefing-country").set_value("USA").run()
    assert "Thematic evidence" in _subheaders(at)
    assert counts["briefing"] == 1

    # As-of change invalidates AND hides the Overview preview (no new POST).
    _set_as_of(at, date(2020, 1, 1))
    assert BRIEFING_STALE_NOTE in _warning_text(at)
    assert "Thematic evidence" not in _subheaders(at)
    assert "Briefing preview" not in _subheaders(at)
    assert BRIEFING_STALE_NOTE in _caption_text(at)
    assert counts["briefing"] == 1
    _set_as_of(at, date(2026, 3, 1))
    assert "Briefing preview" in _subheaders(at)
    assert counts["briefing"] == 1

    # Data-version change invalidates: simulate a version bump in the stored
    # fingerprint (the third context dimension), then restore it.
    stored = at.session_state["briefing_result"]
    at.session_state["briefing_result"] = {
        **stored,
        "context_fingerprint": "USA|2026-03-01|s03-v1:synthetic-v2",
    }
    at.run()
    assert not at.exception
    assert BRIEFING_STALE_NOTE in _warning_text(at)
    assert "Briefing preview" not in _subheaders(at)
    assert counts["briefing"] == 1
    at.session_state["briefing_result"] = {
        **stored,
        "context_fingerprint": "USA|2026-03-01|s03-v1:synthetic-v1",
    }
    at.run()
    assert "Briefing preview" in _subheaders(at)
    assert counts["briefing"] == 1
    assert counts["non_get"] == 1


def test_journey_stale_cache_ttl_and_paid_never_cached(dash_env) -> None:
    """TTL-bounded fetch cache: reruns / view switches / as-of changes add ZERO
    /observations (as-of is NOT a fetch cache key), a NEW economy DOES fetch, and a
    second explicit Generate is a second real generation (paid never cached)."""
    assert CACHE_TTL == 60
    assert DATA_VERSION == "s03-v1"
    counts: dict = {}
    at = _run(dash_env, _guard(_briefing_rows_handler(counts, _usa_briefing()), counts))
    _set_as_of(at, date(2026, 3, 1))
    _generate(at)
    assert counts["briefing"] == 1

    baseline = counts["observations"]
    at.run()
    at.run()
    assert not at.exception
    assert counts["observations"] == baseline  # TTL-bounded cache hit on rerun

    # As-of is a freshness filter, NOT a fetch cache key: changing it refetches nothing.
    _set_as_of(at, date(2020, 1, 1))
    assert counts["observations"] == baseline
    _set_as_of(at, date(2026, 3, 1))
    assert counts["observations"] == baseline

    # A NEW economy is a new cache key -> it DOES fetch; switching back is a hit.
    # CHN is not yet fetched (Overview served USA, Country view served BRA), so
    # (None, CHN, latest) is a genuinely new key, unlike BRA which is already cached.
    at.selectbox(key="overview-economy").set_value("CHN").run()
    assert not at.exception
    assert counts["observations"] > baseline
    after_new = counts["observations"]
    at.selectbox(key="overview-economy").set_value("USA").run()
    assert counts["observations"] == after_new  # USA still cached
    assert counts["briefing"] == 1

    # Paid generation is NEVER cached/replayed: a second press is a second POST.
    _generate(at)
    assert counts["briefing"] == 2
    assert counts["non_get"] == 2
    assert "Briefing preview" in _subheaders(at)


# --- scenario 6: unavailable vintages ------------------------------------------


def test_journey_unavailable_vintages_honest_states(dash_env) -> None:
    """With release_time == retrieval_time (an ingestion proxy, never a confirmed
    publication) and a single stored vintage per period, revision and replay render
    honest UNAVAILABLE states - no fabricated vintage, no implied historical release
    from ingestion alone. Overview names stored vintage but public availability
    unavailable; replay stays unavailable even at a historical cutoff."""
    counts: dict = {}
    at = _run(dash_env, _guarded_panel(counts, _proxyize(_panel_rows())))

    # Overview latest-releases: stored vintage named, public availability unavailable.
    rel = _release_df(at).value
    assert set(rel["public_availability"]) == {"unavailable"}
    assert set(rel["latest_confirmed_release"]) == {_NO_RELEASE_DISPLAY}
    assert set(rel["latest_stored_vintage"]) == {_VINTAGE}

    # Provenance USA cpi: single vintage -> no revision chain, coverage alternative.
    at.selectbox(key="provenance-country").set_value("USA").run()
    at.selectbox(key="provenance-indicator").set_value("cpi_inflation").run()
    assert not at.exception
    assert NO_MULTIVINTAGE_NOTE in _info_text(at)
    hist = _rev_hist_df(at).value
    assert set(hist["status"]) == {"single_vintage"}
    assert set(hist["revision"]) == {"unavailable (single vintage)"}
    assert len(_fig(at, "provenance-revision-chart")["data"]) == 0
    assert _cov_df(at) is not None  # verified coverage alternative

    # Replay: UNAVAILABLE, every period excluded + named, empty chart, no fabrication.
    assert REPLAY_UNAVAILABLE_NOTE in _info_text(at)
    rhist = _replay_hist_df(at).value
    assert set(rhist["status"]) == {"no_confirmed_release"}
    assert set(rhist["confirmed_release"]) == {"unavailable"}
    assert set(rhist["selected_value"]) == {"missing (no reason recorded)"}
    assert set(rhist["selected_vintage"]) == {"missing"}
    assert len(_fig(at, "provenance-replay-chart")["data"]) == 0
    excl = _replay_excl_df(at).value
    assert len(excl) == len(rhist)
    assert set(excl["reason"]) == {"no_confirmed_release"}
    assert REPLAY_NO_RELEASE_NOTE in (
        _caption_text(at) + _info_text(at) + _markdown_text(at)
    )

    # A historical cutoff never implies a release from ingestion alone.
    at.radio(key="replay-mode").set_value("Historical cutoff").run()
    at.date_input(key="replay-cutoff").set_value(date(2026, 12, 16)).run()
    assert not at.exception
    assert REPLAY_UNAVAILABLE_NOTE in _info_text(at)
    assert set(_replay_hist_df(at).value["status"]) == {"no_confirmed_release"}
    assert counts.get("non_get", 0) == 0


# --- scenario 7: invalid AI response -------------------------------------------


def test_journey_invalid_ai_fabricated_rejected_fallback(dash_env) -> None:
    """A mocked invalid briefing: the fabricated cpi claim (9.9) is REJECTED -
    recorded in the methodology audit, NEVER presented; the deterministic fallback
    is visible yet verified (preview shows). Navigation + preview add ZERO paid calls."""
    counts: dict = {}
    response = _usa_briefing()
    response["status"] = "fallback"
    response["warning"] = "LLM timed out after 300s"
    at = _run(dash_env, _guard(_briefing_rows_handler(counts, response), counts))
    _generate(at)
    assert counts["briefing"] == 1
    assert counts["non_get"] == 1
    assert (
        "Served by the deterministic fallback - LLM timed out after 300s"
        in _warning_text(at)
    )
    # Only the validated real-evidence claims are presented.
    tdf = _theme_df(at).value
    assert tdf["value"].tolist() == ["2.4", "5.2"]
    assert set(tdf["theme"]) == {"Growth", "Labour"}
    assert "Consumer price inflation" not in set(tdf["indicator"])
    # The fabricated claim is audited (rejected) but never reaches the presentation.
    mdf = _method_df(at).value
    rej = mdf[mdf["indicator_id"] == "cpi_inflation"].iloc[0]
    assert not rej["validated"]
    assert rej["rejection_reason"] == _REJECTED_REASON
    assert "9.9" in rej["claim_text"]
    summary = _briefing_summary_md(at)
    assert "No validated Inflation observations in this briefing." in summary
    assert "9.9" not in summary
    # A verified fallback still matches the read-only Overview preview.
    assert "Briefing preview" in _subheaders(at)
    assert any("status fallback" in (m.value or "") for m in at.markdown)
    assert any(
        "USA: 2 validated statement(s), 1 rejected claim(s) - status fallback."
        in (m.value or "")
        for m in at.markdown
    )
    # Navigation / preview reruns keep the paid counter at exactly one.
    at.selectbox(key="overview-economy").set_value("BRA").run()
    at.selectbox(key="overview-economy").set_value("USA").run()
    at.selectbox(key="briefing-country").set_value("BRA").run()
    at.selectbox(key="briefing-country").set_value("USA").run()
    at.run()
    assert not at.exception
    assert counts["briefing"] == 1
    assert counts["non_get"] == 1


def test_journey_invalid_ai_synthetic_cited_never_presented(dash_env) -> None:
    """A VALIDATED claim citing a SYNTHETIC observation (USA internet users) presents
    NOTHING for it - non-real evidence is never presented as observed even when cited
    by a validated claim - yet it is still audited. Navigation adds ZERO paid calls."""
    counts: dict = {}
    response = _usa_briefing()
    response["claims"].append(
        {
            "claim_text": "Internet users 93.0 (2024-01-01).",
            "validated": True,
            "evidence_refs": [
                _ref("internet_users_pct", "2024-01-01", "synthetic", "SYN")
            ],
        }
    )
    at = _run(dash_env, _guard(_briefing_rows_handler(counts, response), counts))
    _generate(at)
    assert counts["briefing"] == 1
    tdf = _theme_df(at).value
    assert "Digital inclusion" not in set(tdf["theme"])
    assert tdf["value"].tolist() == ["2.4", "5.2"]
    mdf = _method_df(at).value
    assert "internet_users_pct" in set(mdf["indicator_id"])  # audited...
    summary = _briefing_summary_md(at)
    assert "No validated Digital inclusion observations in this briefing." in summary
    # The synthetic-cited validated claim is counted in the preview line but presents
    # no observation; the preview is read-only (no new POST).
    assert any(
        "USA: 3 validated statement(s), 1 rejected claim(s) - status completed."
        in (m.value or "")
        for m in at.markdown
    )
    at.selectbox(key="overview-economy").set_value("BRA").run()
    at.selectbox(key="overview-economy").set_value("USA").run()
    at.run()
    assert not at.exception
    assert counts["briefing"] == 1
    assert counts["non_get"] == 1


def test_journey_invalid_ai_all_rejected_no_preview(dash_env) -> None:
    """When EVERY claim is invalid (validated=False), nothing is presented: no
    thematic table, no Overview preview (not verified), and every claim is audited as
    rejected with the honest generic reason. One Generate, ZERO extra paid calls."""
    counts: dict = {}
    response = _usa_briefing()
    for claim in response["claims"]:
        claim["validated"] = False
    at = _run(dash_env, _guard(_briefing_rows_handler(counts, response), counts))
    _generate(at)
    assert counts["briefing"] == 1
    assert "Thematic evidence" not in _subheaders(at)
    assert not any(list(df.value.columns) == _THEME_COLS for df in at.dataframe)
    assert "Briefing preview" not in _subheaders(at)
    mdf = _method_df(at).value
    assert len(mdf) == 3
    assert not mdf["validated"].any()
    assert set(mdf["rejection_reason"]) == {_REJECTED_REASON}
    at.run()
    assert not at.exception
    assert counts["briefing"] == 1
    assert counts["non_get"] == 1
