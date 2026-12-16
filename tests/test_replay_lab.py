"""U10 Historical Replay and Releases — headless dashboard wiring (AppTest).

Runs ``app/dashboard.py`` headlessly over an ISOLATED SYNTHETIC panel (every
served row ``evidence_label="synthetic"``), reusing the U07 MockTransport /
dash_env / _panel_handler / _fig / _download_spy machinery (imported, no drift).
The Provenance historical-replay panel and the Overview latest-releases panel
are exercised on the SAME already-fetched obs (pure client-side -> zero extra
API requests; the replay consumes the Provenance vintage_mode="all" fetch).

Every expectation is a HAND-DERIVED constant from the served rows and the pinned
contract strings — never read back from the wiring or the replay engine under
test (this module does NOT import views.replay).

Synthetic USA cpi_inflation period 2026-01-01, three vintages (out-of-order):
  initial : 2.1 @ vintage 2026-02-10, release 2026-02-10T13:30Z, retrieval 14:00Z
  revision: 2.4 @ vintage 2026-03-15, release 2026-03-15T13:30Z, retrieval 14:00Z
  TRAP    : 2.9 @ vintage 2026-02-01 (stored EARLY), release 2026-04-01T13:30Z
            (published LATE), retrieval 2026-02-01T14:00Z
  proxy   : 1.5 @ 2025-01-01, release == retrieval (ingestion proxy -> excluded)
Pins: Feb 9 -> January NOTHING; Feb 10 -> initial 2.1; Mar 15 -> revision 2.4
(trap STILL excluded); Apr 1 / latest -> trap 2.9. The trap is NEVER selected at
Feb 10 / Mar 15 despite its EARLY vintage (selection by publication, not storage).
"""

from __future__ import annotations

from datetime import date

import pytest
from streamlit.testing.v1 import AppTest
from test_research_lab import (
    COUNTRY_NAMES,
    DASHBOARD,
    PANEL_COUNTRIES,
    PANEL_INDICATORS,
    _caption_text,
    _download_spy,
    _fig,
    _info_text,
    _markdown_text,
    _obs,
    _panel_handler,
    _panel_rows,
)
from test_research_lab import dash_env as _u07_dash_env  # noqa: F401  (pytest fixture)

from macropulse.views.labels import (
    REPLAY_INCOMPLETE_NOTE,
    REPLAY_LATEST_NOTE,
    REPLAY_NO_RELEASE_NOTE,
    REPLAY_NOTE,
    REPLAY_TIMEZONE_NOTE,
    REPLAY_UNAVAILABLE_NOTE,
)
from macropulse.views.summary import SUMMARY_PREAMBLE


@pytest.fixture
def dash_env(request):
    """Reuse the U07 synthetic-panel environment verbatim (no drift)."""
    return request.getfixturevalue("_u07_dash_env")


# Hand-derived pins (independent of the engine under test).
_REPLAY_CSV_HEADER = (
    "country_iso3,indicator_id,unit,period,replay_mode,replay_cutoff,"
    "selected_vintage,selected_value,confirmed_release,retrieval_time,status,"
    "n_vintages,n_confirmed,n_available_at_cutoff,source_system,source_code,"
    "evidence_label,quality_grade,missing_reason"
)
_HIST_COLS = [
    "period",
    "unit",
    "selected_vintage",
    "selected_value",
    "confirmed_release",
    "status",
    "n_confirmed",
    "n_available_at_cutoff",
    "source",
    "source_url",
]
_EXCL_COLS = ["period", "reason", "detail", "n_vintages"]
_RELEASE_COLS = [
    "indicator_id",
    "title",
    "latest_stored_vintage",
    "latest_stored_period",
    "latest_confirmed_release",
    "public_availability",
    "source",
    "source_url",
]
_FRED_URL = "https://fred.stlouisfed.org/series/CPIAUCSL"
_NO_RELEASE_DISPLAY = "unavailable (no confirmed release date)"


def _replay_obs(
    period,
    value,
    vintage,
    release,
    retrieval,
    indicator="cpi_inflation",
    iso3="USA",
    system="fred",
    code="CPIAUCSL",
) -> dict:
    o = _obs(indicator, iso3, period, value)
    o["vintage"] = vintage
    o["release_time"] = release
    o["retrieval_time"] = retrieval
    o["source"] = {
        "system": system,
        "code": code,
        "role": "primary",
        "verified": "confirmed",
        "coverage": "synthetic fixture",
    }
    return o


def _jan_rows() -> list[dict]:
    """USA cpi_inflation reduced to the January acceptance fixture + a proxy
    period (out-of-order input). Other indicators/countries stay base panel."""
    rows = [
        r
        for r in _panel_rows()
        if not (r["indicator_id"] == "cpi_inflation" and r["country_iso3"] == "USA")
    ]
    rows += [
        # LOOK-AHEAD TRAP: stored EARLY (vintage Feb 1) but published LATE (Apr 1).
        _replay_obs(
            "2026-01-01",
            2.9,
            "2026-02-01",
            "2026-04-01T13:30:00Z",
            "2026-02-01T14:00:00Z",
        ),
        # revision: published Mar 15.
        _replay_obs(
            "2026-01-01",
            2.4,
            "2026-03-15",
            "2026-03-15T13:30:00Z",
            "2026-03-15T14:00:00Z",
        ),
        # initial: published Feb 10.
        _replay_obs(
            "2026-01-01",
            2.1,
            "2026-02-10",
            "2026-02-10T13:30:00Z",
            "2026-02-10T14:00:00Z",
        ),
        # proxy period: release == retrieval -> unverifiable -> excluded.
        _replay_obs(
            "2025-01-01",
            1.5,
            "2026-09-10",
            "2026-09-10T00:00:00Z",
            "2026-09-10T00:00:00Z",
        ),
    ]
    return rows


def _proxyize(rows: list[dict]) -> list[dict]:
    """Mirror the verified REAL-data condition: release_time == retrieval_time
    for every row (an ingestion proxy, never a confirmed publication date).
    Evidence stays 'synthetic' (isolated fixture) — never laundered to 'real'."""
    out = []
    for r in rows:
        r2 = dict(r)
        r2["release_time"] = r2["retrieval_time"]
        out.append(r2)
    return out


def _run_prov(
    dash_env, rows, cutoff=None, counts=None, indicator="cpi_inflation", iso3="USA"
):
    counts = {} if counts is None else counts
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    dash_env(_panel_handler(rows, countries, PANEL_INDICATORS, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    at.selectbox(key="provenance-country").set_value(iso3).run()
    assert not at.exception
    at.selectbox(key="provenance-indicator").set_value(indicator).run()
    assert not at.exception
    if cutoff is not None:
        at.radio(key="replay-mode").set_value("Historical cutoff").run()
        assert not at.exception
        at.date_input(key="replay-cutoff").set_value(cutoff).run()
        assert not at.exception
    return at


def _hist_df(at):
    return next(df for df in at.dataframe if list(df.value.columns) == _HIST_COLS)


def _excl_df(at):
    return next(
        (df for df in at.dataframe if list(df.value.columns) == _EXCL_COLS), None
    )


def _release_df(at):
    return next(
        (df for df in at.dataframe if list(df.value.columns) == _RELEASE_COLS), None
    )


def _jan_row(at):
    hist = _hist_df(at).value
    return hist[hist["period"] == "2026-01-01"].iloc[0]


def _replay_summary(at):
    return next(
        m.value
        for m in at.markdown
        if (m.value or "").startswith(SUMMARY_PREAMBLE)
        and "Historical replay" in m.value
    )


def _title(fig):
    return (fig["layout"].get("title", {}).get("text", "") or "").replace("<br>", " ")


def _scatter_traces(fig):
    return [t for t in fig["data"] if t.get("type") == "scatter"]


def _plotted_periods(fig):
    """The set of observation periods actually plotted (a non-None y on any
    scatter trace). line_chart draws a lines trace plus isolated markers, so a
    point may appear on more than one trace — the SET is the honest coverage."""
    return {
        x for t in _scatter_traces(fig) for x, y in zip(t["x"], t["y"]) if y is not None
    }


def _plotted_y(fig, period):
    """The distinct non-None y values plotted at ``period`` across scatter traces
    (the analytical line and its markers carry the same observed value)."""
    return {
        y
        for t in _scatter_traces(fig)
        for x, y in zip(t["x"], t["y"])
        if x == period and y is not None
    }


# --- acceptance: January published Feb 10, revised Mar 15 ----------------------


def test_replay_feb9_shows_nothing_for_january(dash_env) -> None:
    """ACCEPTANCE: at cutoff 2026-02-09 the January period shows NOTHING — every
    confirmed release (Feb 10 / Mar 15 / Apr 1) is after the cutoff, so January is
    after_cutoff, has no selected row, and is absent from the replay chart."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 2, 9))
    row = _jan_row(at)
    assert row["status"] == "after_cutoff"
    assert row["selected_value"] == "missing (no reason recorded)"
    assert row["selected_vintage"] == "missing"
    assert row["confirmed_release"] == "unavailable"
    assert int(row["n_available_at_cutoff"]) == 0
    assert int(row["n_confirmed"]) == 3  # confirmed releases exist, none <= cutoff
    fig = _fig(at, "provenance-replay-chart")
    assert len(fig["data"]) == 0  # nothing demonstrably available -> empty chart
    excl = _excl_df(at).value
    assert "2026-01-01" in set(excl["period"])
    assert "after_cutoff" in set(excl["reason"])


def test_replay_feb10_initial_release(dash_env) -> None:
    """ACCEPTANCE: at cutoff 2026-02-10 the INITIAL release is selected (2.1,
    confirmed 2026-02-10). The revision (Mar 15) and the trap (Apr 1) are NOT
    selected; only the initial release is available at the cutoff."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 2, 10))
    row = _jan_row(at)
    assert row["status"] == "ok"
    assert row["selected_value"] == "2.1"
    assert row["selected_vintage"] == "2026-02-10"
    assert row["confirmed_release"] == "2026-02-10"
    assert int(row["n_available_at_cutoff"]) == 1
    assert row["selected_value"] != "2.4"  # revision not yet released
    assert row["selected_value"] != "2.9"  # trap not yet published
    fig = _fig(at, "provenance-replay-chart")
    assert _plotted_periods(fig) == {"2026-01-01"}  # only the initial release
    assert _plotted_y(fig, "2026-01-01") == {2.1}


def test_replay_mar15_revision_no_lookahead(dash_env) -> None:
    """ACCEPTANCE: at cutoff 2026-03-15 the REVISION is selected (2.4, confirmed
    2026-03-15). The trap (value 2.9, published Apr 1) is STILL excluded despite
    its EARLY stored vintage 2026-02-01 — no future revision appears before its
    release (selection by publication, not storage)."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 3, 15))
    row = _jan_row(at)
    assert row["status"] == "ok"
    assert row["selected_value"] == "2.4"
    assert row["selected_vintage"] == "2026-03-15"
    assert row["confirmed_release"] == "2026-03-15"
    assert int(row["n_available_at_cutoff"]) == 2  # initial + revision <= Mar 15
    assert row["selected_value"] != "2.9"  # look-ahead prevented
    assert _plotted_y(_fig(at, "provenance-replay-chart"), "2026-01-01") == {2.4}


def test_replay_apr1_and_toggle_back_to_latest(dash_env) -> None:
    """At cutoff 2026-04-01 the trap (2.9) is the latest confirmed release.
    Toggling BACK to latest mode (no cutoff) restores the latest confirmed
    release per period (January -> 2.9, confirmed 2026-04-01)."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 4, 1))
    row = _jan_row(at)
    assert row["selected_value"] == "2.9"
    assert row["confirmed_release"] == "2026-04-01"
    assert int(row["n_available_at_cutoff"]) == 3
    # toggle back to latest available (cutoff removed).
    at.radio(key="replay-mode").set_value("Latest available").run()
    assert not at.exception
    row = _jan_row(at)
    assert row["selected_value"] == "2.9"
    assert row["confirmed_release"] == "2026-04-01"
    assert REPLAY_LATEST_NOTE in _caption_text(at)
    assert "latest (no historical cutoff)" in _replay_summary(at)


def test_replay_trap_never_selected_before_publication(dash_env) -> None:
    """The look-ahead trap (stored vintage 2026-02-01, published 2026-04-01) is
    NEVER selected at Feb 10 or Mar 15 — its early STORAGE date never implies an
    early public release. Only at Apr 1 / latest does it become available."""
    for cutoff in (date(2026, 2, 10), date(2026, 3, 15)):
        at = _run_prov(dash_env, _jan_rows(), cutoff=cutoff)
        assert _jan_row(at)["selected_value"] != "2.9"
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 4, 1))
    assert _jan_row(at)["selected_value"] == "2.9"


# --- unknown dates / exclusions / archive states -------------------------------


def test_replay_proxy_period_excluded_and_reported(dash_env) -> None:
    """A period whose release_time == retrieval_time (ingestion proxy) has NO
    confirmed public release -> no_confirmed_release, excluded AND named in the
    exclusions report; REPLAY_NO_RELEASE_NOTE renders. Never shown as a value."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 4, 1))
    hist = _hist_df(at).value
    proxy = hist[hist["period"] == "2025-01-01"].iloc[0]
    assert proxy["status"] == "no_confirmed_release"
    assert proxy["confirmed_release"] == "unavailable"
    excl = _excl_df(at).value
    prow = excl[excl["period"] == "2025-01-01"].iloc[0]
    assert prow["reason"] == "no_confirmed_release"
    assert int(prow["n_vintages"]) == 1
    assert REPLAY_NO_RELEASE_NOTE in _caption_text(at)
    # the proxy period is never plotted (no confirmed release at any cutoff).
    assert "2025-01-01" not in _plotted_periods(_fig(at, "provenance-replay-chart"))


def test_replay_incomplete_archive_labeled(dash_env) -> None:
    """Mixed archive (January ok, proxy excluded) is labeled INCOMPLETE — the
    REPLAY_INCOMPLETE_NOTE info renders and the summary names the incomplete
    archive; excluded periods are named, never silently dropped."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 3, 15))
    assert REPLAY_INCOMPLETE_NOTE in _info_text(at)
    summary = _replay_summary(at)
    assert "Incomplete archive" in summary
    assert "**Archive** incomplete" in summary


def test_replay_real_unavailable_history(dash_env) -> None:
    """REAL-DATA reality (release_time == retrieval_time for every row; release
    calendar unpopulated): history is UNAVAILABLE — REPLAY_UNAVAILABLE_NOTE info,
    every period no_confirmed_release, an EMPTY replay chart (nothing fabricated),
    and every period named in the exclusions report."""
    at = _run_prov(dash_env, _proxyize(_panel_rows()))
    assert REPLAY_UNAVAILABLE_NOTE in _info_text(at)
    hist = _hist_df(at).value
    assert set(hist["status"]) == {"no_confirmed_release"}
    assert set(hist["confirmed_release"]) == {"unavailable"}
    assert len(_fig(at, "provenance-replay-chart")["data"]) == 0
    excl = _excl_df(at).value
    assert len(excl) == len(hist)  # every period excluded + reported
    assert set(excl["reason"]) == {"no_confirmed_release"}
    summary = _replay_summary(at)
    assert "**Archive** unavailable" in summary
    assert "History is UNAVAILABLE" in summary


def test_replay_available_archive_all_confirmed(dash_env) -> None:
    """When every period has a confirmed release (base panel: release != retrieval)
    latest mode replays them all -> archive AVAILABLE; no unavailable/incomplete
    info, and the history is all status ok."""
    at = _run_prov(dash_env, _panel_rows())  # base: confirmed 2026-01-25
    hist = _hist_df(at).value
    assert set(hist["status"]) == {"ok"}
    info = _info_text(at)
    assert REPLAY_UNAVAILABLE_NOTE not in info
    assert REPLAY_INCOMPLETE_NOTE not in info
    assert "**Archive** available" in _replay_summary(at)


# --- cache neutrality / chart reuse / summary / invariant ----------------------


def test_replay_cache_neutrality_zero_extra_requests(dash_env) -> None:
    """The replay is pure client-side over the already-fetched all-vintage obs:
    toggling the cutoff and re-running costs ZERO extra /observations requests
    (request-counter AppTest). The replay context lives in the vintage_mode='all'
    cache-key dimension, not a new fetch."""
    counts: dict = {}
    at = _run_prov(dash_env, _jan_rows(), counts=counts)
    baseline = counts["observations"]
    assert baseline > 0
    at.run()  # no widget change -> everything cached
    assert counts["observations"] == baseline
    # entering historical mode + setting a cutoff: still no extra fetch.
    at.radio(key="replay-mode").set_value("Historical cutoff").run()
    assert counts["observations"] == baseline
    at.date_input(key="replay-cutoff").set_value(date(2026, 2, 10)).run()
    assert counts["observations"] == baseline
    at.date_input(key="replay-cutoff").set_value(date(2026, 3, 15)).run()
    assert counts["observations"] == baseline
    assert _jan_row(at)["selected_value"] == "2.4"


def test_replay_chart_reuses_line_chart_with_cutoff_title(dash_env) -> None:
    """The replay chart REUSES the frozen line_chart (scatter/lines, no new chart
    type, no shapes/bands) and carries the cutoff in its title so the replay
    context is visible in the chart."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 3, 15))
    fig = _fig(at, "provenance-replay-chart")
    assert fig["layout"].get("shapes", []) == []
    assert len(_scatter_traces(fig)) >= 1  # reuses line_chart (scatter), no new type
    assert _plotted_periods(fig) == {"2026-01-01"}
    assert _plotted_y(fig, "2026-01-01") == {2.4}
    title = _title(fig)
    assert "Historical replay" in title
    assert "2026-03-15" in title  # cutoff travels in the chart title
    assert "USA" in title


def test_replay_summary_preamble_first_notes_no_causal(dash_env) -> None:
    """The replay summary is component-free and preamble-FIRST; REPLAY_NOTE and
    the verbatim REPLAY_TIMEZONE_NOTE render; no causal claim is made."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 3, 15))
    summary = _replay_summary(at)
    assert summary.startswith(SUMMARY_PREAMBLE)
    assert "historical cutoff 2026-03-15" in summary
    caps = _caption_text(at)
    assert REPLAY_NOTE in caps
    assert REPLAY_TIMEZONE_NOTE in caps
    assert (
        "Confirmed release timestamps are UTC; the cutoff is a UTC day (inclusive)."
        in caps
    )
    text = (_markdown_text(at) + "\n" + caps).lower()
    for bad in ("causes", "causal effect identified", "proves that", "drives"):
        assert bad not in text


def test_replay_preserves_preamble_count_of_four(dash_env) -> None:
    """The new U10 panels render their text summaries as markdown bodies that
    START with SUMMARY_PREAMBLE — they add NO standalone st.caption(SUMMARY_PREAMBLE),
    so the app-wide count-of-4 invariant (Overview/Country/Comparison/Provenance)
    is preserved."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 3, 15))
    assert len([c for c in at.caption if c.value == SUMMARY_PREAMBLE]) == 4


def test_replay_default_latest_mode(dash_env) -> None:
    """The replay control defaults to 'Latest available' (no cutoff): the cutoff
    date_input is absent, REPLAY_LATEST_NOTE renders, and the summary names latest
    mode. The cutoff is SEPARATE from the sidebar freshness as-of date."""
    at = _run_prov(dash_env, _jan_rows())
    assert at.radio(key="replay-mode").value == "Latest available"
    assert at.radio(key="replay-mode").options == [
        "Latest available",
        "Historical cutoff",
    ]
    assert not any(e.key == "replay-cutoff" for e in at.date_input)
    assert REPLAY_LATEST_NOTE in _caption_text(at)
    # the sidebar freshness as-of control is untouched and distinct.
    assert any("As-of date (freshness)" in (e.label or "") for e in at.date_input)


def test_replay_empty_selection_guard(dash_env) -> None:
    """A selection with no stored observations names the empty state honestly and
    renders NO replay panel (no history table, no fabricated replay chart)."""
    at = _run_prov(dash_env, _panel_rows(), indicator="policy_rate", iso3="BRA")
    assert "No observations (any vintage)" in _info_text(at)
    assert not any(list(df.value.columns) == _HIST_COLS for df in at.dataframe)
    assert "provenance-replay-chart" not in {e.key for e in at.get("plotly_chart")}


# --- export: replay context + evidence isolation -------------------------------


def test_replay_csv_context_header_and_evidence(dash_env) -> None:
    """The replay CSV carries the exact 19-col header, the replay_mode/replay_cutoff
    context on every row, full-precision selected_value, and evidence_label
    'synthetic' VERBATIM (never laundered to 'real'). One row PER GROUP."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 3, 15))
    captured: list = []
    with _download_spy(captured):
        at.run()
    caps = [
        c for c in captured if (c["file_name"] or "").startswith("macropulse-replay-")
    ]
    assert len(caps) == 1
    assert caps[0]["file_name"] == "macropulse-replay-cpi_inflation-USA.csv"
    data = caps[0]["data"]
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    lines = data.splitlines()
    assert lines[0] == _REPLAY_CSV_HEADER
    assert len(lines) - 1 == 2  # one row per group: 2025 proxy + 2026 January
    for line in lines[1:]:
        f = line.split(",")
        assert f[4] == "historical"  # replay_mode
        assert f[5] == "2026-03-15"  # replay_cutoff
        assert f[16] == "synthetic"  # evidence_label, never laundered
    assert ",real," not in data
    # the January row selects the revision 2.4 (full precision), confirmed Mar 15.
    jan = next(ln.split(",") for ln in lines[1:] if ln.split(",")[3] == "2026-01-01")
    assert jan[6] == "2026-03-15"  # selected_vintage
    assert jan[7] == "2.4"  # selected_value repr
    assert jan[8] == "2026-03-15"  # confirmed_release
    assert jan[10] == "ok"
    assert jan[12] == "3"  # n_confirmed
    assert jan[13] == "2"  # n_available_at_cutoff
    # the proxy group exports no fabricated value/vintage/release.
    proxy = next(ln.split(",") for ln in lines[1:] if ln.split(",")[3] == "2025-01-01")
    assert proxy[6] == "" and proxy[7] == "" and proxy[8] == ""
    assert proxy[10] == "no_confirmed_release"


def test_replay_history_chart_csv_identity(dash_env) -> None:
    """history == chart == CSV for the ok selection: the January value/confirmed
    release agree across the history table, the replay chart and the export."""
    at = _run_prov(dash_env, _jan_rows(), cutoff=date(2026, 3, 15))
    row = _jan_row(at)
    fig = _fig(at, "provenance-replay-chart")
    assert _plotted_y(fig, "2026-01-01") == {float(row["selected_value"])}
    captured: list = []
    with _download_spy(captured):
        at.run()
    data = next(
        c["data"]
        for c in captured
        if (c["file_name"] or "").startswith("macropulse-replay-")
    )
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    jan = next(
        ln.split(",")
        for ln in data.splitlines()[1:]
        if ln.split(",")[3] == "2026-01-01"
    )
    assert jan[7] == row["selected_value"]  # CSV value == history value
    assert jan[8] == row["confirmed_release"]  # CSV release == history release
    assert row["source_url"] == _FRED_URL  # source link retained


# --- Overview latest-releases panel --------------------------------------------


def test_overview_latest_releases_real_unavailable(dash_env) -> None:
    """REAL-DATA reality: the Overview latest-releases panel reports public
    availability UNAVAILABLE per headline series (no confirmed release date),
    while still naming the latest STORED snapshot — stored != public. The text
    summary is preamble-first and names the unavailable series."""
    counts: dict = {}
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    dash_env(
        _panel_handler(_proxyize(_panel_rows()), countries, PANEL_INDICATORS, counts)
    )
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    rel = _release_df(at).value
    assert len(rel) == 4  # four headline indicators present for USA
    assert set(rel["public_availability"]) == {"unavailable"}
    assert set(rel["latest_confirmed_release"]) == {_NO_RELEASE_DISPLAY}
    # the stored snapshot is still named (distinct from public availability).
    assert set(rel["latest_stored_vintage"]) == {"2026-01-25"}
    summary = next(
        m.value
        for m in at.markdown
        if (m.value or "").startswith(SUMMARY_PREAMBLE) and "Latest releases" in m.value
    )
    assert "Unavailable series" in summary
    assert "public availability unavailable" in summary


def test_overview_latest_releases_confirmed_distinct_from_stored(dash_env) -> None:
    """With confirmed releases the panel shows public_availability 'confirmed'
    and the ACTUAL latest confirmed release date — DISTINCT from the latest stored
    snapshot. For the January fixture the latest stored cpi vintage is the proxy
    snapshot 2026-09-10, yet the latest CONFIRMED public release is 2026-04-01 (the
    trap published Apr 1): stored != public, never conflated."""
    counts: dict = {}
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    dash_env(_panel_handler(_jan_rows(), countries, PANEL_INDICATORS, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    rel = _release_df(at).value
    cpi = rel[rel["indicator_id"] == "cpi_inflation"].iloc[0]
    assert cpi["public_availability"] == "confirmed"
    assert cpi["latest_confirmed_release"] == "2026-04-01"  # actual release date
    assert cpi["latest_stored_vintage"] == "2026-09-10"  # DISTINCT stored snapshot
    assert cpi["latest_stored_vintage"] != cpi["latest_confirmed_release"]
    assert cpi["source_url"] == _FRED_URL
    # the other headline indicators keep their base confirmed release 2026-01-25.
    gdp = rel[rel["indicator_id"] == "gdp_real_growth"].iloc[0]
    assert gdp["public_availability"] == "confirmed"
    assert gdp["latest_confirmed_release"] == "2026-01-25"
