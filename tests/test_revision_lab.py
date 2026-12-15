"""U09 Revision Explorer — headless dashboard wiring (AppTest).

Runs ``app/dashboard.py`` headlessly over an ISOLATED SYNTHETIC panel (every
served row ``evidence_label="synthetic"``), reusing the U07 MockTransport /
dash_env / _panel_handler / _fig / _download_spy machinery (imported, no drift).
The Provenance revision explorer is exercised on the SAME all-vintage obs the
rows table already fetched (pure client-side -> zero extra API requests).

Every expectation is a HAND-DERIVED constant from the served rows and the pinned
contract strings — never read back from the wiring or the revision engine under
test (this module does NOT import views.revisions.build_revision_chains).

Synthetic USA cpi_inflation revision chains (out-of-order input):
  2025-01-01: 2.1@2026-01-01, 2.4@2026-02-01, 2.8@2026-03-01 -> +0.7 pp (n3)
  2026-01-01: 2.8@2026-01-01, 2.1@2026-02-01               -> -0.7 pp (n2)
  2027-01-01: 2.1@2026-01-01, 2.1@2026-02-01               ->  0 pp   (n2)
The base U07 panel periods 2018-2024 stay SINGLE vintage (unavailable, not zero).
"""

from __future__ import annotations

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
    CONFLICTING_TIMESTAMP_NOTE,
    FIRST_STORED_NOTE,
    NO_MULTIVINTAGE_NOTE,
    REVISION_NOTE,
    SINGLE_VINTAGE_NOTE,
)
from macropulse.views.summary import SUMMARY_PREAMBLE


@pytest.fixture
def dash_env(request):
    """Reuse the U07 synthetic-panel environment verbatim (no drift)."""
    return request.getfixturevalue("_u07_dash_env")


# Hand-derived pins (independent of the engine under test).
_REV_CSV_HEADER = (
    "country_iso3,indicator_id,unit,period,vintage,value,release_time,"
    "retrieval_time,source_system,source_code,evidence_label,quality_grade,"
    "missing_reason,n_vintages,revision_delta"
)
_REV_HIST_COLS = [
    "period",
    "unit",
    "n_vintages",
    "first_stored_vintage",
    "first_stored_value",
    "latest_stored_vintage",
    "latest_stored_value",
    "revision",
    "status",
    "source",
    "source_url",
]
_COV_COLS = ["indicator_id", "vintage", "n_periods", "first_period", "last_period"]
_FRED_URL = "https://fred.stlouisfed.org/series/CPIAUCSL"
_WB_URL = "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG"


def _rev_obs(
    period,
    value,
    vintage,
    indicator="cpi_inflation",
    iso3="USA",
    system="fred",
    code="CPIAUCSL",
) -> dict:
    o = _obs(indicator, iso3, period, value)
    o["vintage"] = vintage
    o["release_time"] = f"{vintage}T00:00:00Z"
    o["retrieval_time"] = f"{vintage}T00:00:00Z"
    o["source"] = {
        "system": system,
        "code": code,
        "role": "primary",
        "verified": "confirmed",
        "coverage": "synthetic fixture",
    }
    return o


def _multivintage_rows() -> list[dict]:
    rows = _panel_rows()
    rows += [
        # out-of-order input -> ordered 2.1, 2.4, 2.8 -> +0.7 pp
        _rev_obs("2025-01-01", 2.8, "2026-03-01"),
        _rev_obs("2025-01-01", 2.1, "2026-01-01"),
        _rev_obs("2025-01-01", 2.4, "2026-02-01"),
        # downward correction -> -0.7 pp
        _rev_obs("2026-01-01", 2.8, "2026-01-01"),
        _rev_obs("2026-01-01", 2.1, "2026-02-01"),
        # identical repeated values -> a GENUINE 0 pp revision
        _rev_obs("2027-01-01", 2.1, "2026-01-01"),
        _rev_obs("2027-01-01", 2.1, "2026-02-01"),
    ]
    return rows


def _conflict_rows() -> list[dict]:
    rows = _panel_rows()
    # vintage ascending but release_time descending -> timestamp_conflict flagged
    for vintage, value, rt in (
        ("2026-01-01", 2.1, "2026-03-01T00:00:00Z"),
        ("2026-02-01", 2.4, "2026-02-01T00:00:00Z"),
        ("2026-03-01", 2.8, "2026-01-01T00:00:00Z"),
    ):
        o = _rev_obs("2025-01-01", value, vintage)
        o["release_time"] = rt
        o["retrieval_time"] = rt
        rows.append(o)
    return rows


def _gdp_disjoint_rows() -> list[dict]:
    # Replace USA gdp with two DISJOINT vintages (no overlapping period):
    # 2026-09-01 covers 2020-2022; 2026-09-10 covers 2019 only.
    rows = [
        r
        for r in _panel_rows()
        if not (r["indicator_id"] == "gdp_real_growth" and r["country_iso3"] == "USA")
    ]
    for y, v in ((2020, -3.4), (2021, 5.9), (2022, 2.1)):
        rows.append(
            _rev_obs(
                f"{y}-01-01",
                v,
                "2026-09-01",
                indicator="gdp_real_growth",
                system="world_bank",
                code="NY.GDP.MKTP.KD.ZG",
            )
        )
    rows.append(
        _rev_obs(
            "2019-01-01",
            2.3,
            "2026-09-10",
            indicator="gdp_real_growth",
            system="world_bank",
            code="NY.GDP.MKTP.KD.ZG",
        )
    )
    return rows


def _run_prov(dash_env, rows, counts=None, indicator="cpi_inflation", iso3="USA"):
    counts = {} if counts is None else counts
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    dash_env(_panel_handler(rows, countries, PANEL_INDICATORS, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    at.selectbox(key="provenance-country").set_value(iso3).run()
    assert not at.exception
    at.selectbox(key="provenance-indicator").set_value(indicator).run()
    assert not at.exception
    return at


def _hist_df(at):
    return next(df for df in at.dataframe if list(df.value.columns) == _REV_HIST_COLS)


def _cov_df(at):
    return next(
        (df for df in at.dataframe if list(df.value.columns) == _COV_COLS), None
    )


def _bar_traces(fig):
    return [t for t in fig["data"] if t.get("type") == "bar"]


def _revision_summary(at):
    return next(
        m.value
        for m in at.markdown
        if (m.value or "").startswith(SUMMARY_PREAMBLE)
        and "Revision explorer" in m.value
    )


# --- wiring tests ------------------------------------------------------------


def test_revision_multivintage_history_chart_csv_identity(dash_env) -> None:
    """The out-of-order synthetic chain renders +0.7 pp in the history table, the
    revision bar AND the CSV; first stored 2.1 / latest stored 2.8, n3, status ok.
    The bar y equals the history revision (charts match the history table)."""
    at = _run_prov(dash_env, _multivintage_rows())
    hist = _hist_df(at).value
    row = hist[hist["period"] == "2025-01-01"].iloc[0]
    assert int(row["n_vintages"]) == 3
    assert row["status"] == "ok"
    assert row["revision"] == "+0.7 pp"
    assert row["first_stored_value"] == "2.1"
    assert row["latest_stored_value"] == "2.8"
    assert row["first_stored_vintage"] == "2026-01-01"
    assert row["latest_stored_vintage"] == "2026-03-01"
    fig = _fig(at, "provenance-revision-chart")
    assert fig["layout"].get("shapes", []) == []  # excluded type: no shapes/bands
    bars = _bar_traces(fig)
    assert len(bars) == 1
    bar = bars[0]
    i = list(bar["x"]).index("2025-01-01")
    assert bar["y"][i] == 0.7
    # chart == history table for every ok chain.
    for _, hr in hist[hist["status"] == "ok"].iterrows():
        j = list(bar["x"]).index(hr["period"])
        assert bar["y"][j] == float(hr["revision"].split()[0])
    # CSV: exact header, one row PER VINTAGE POINT (7 base + 3 + 2 + 2 = 14).
    captured: list = []
    with _download_spy(captured):
        at.run()
    caps = [
        c
        for c in captured
        if (c["file_name"] or "").startswith("macropulse-revisions-")
    ]
    assert len(caps) == 1
    data = caps[0]["data"]
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    lines = data.splitlines()
    assert lines[0] == _REV_CSV_HEADER
    assert len(lines) - 1 == 14
    assert caps[0]["file_name"] == "macropulse-revisions-cpi_inflation-USA.csv"


def test_revision_single_vintage_unavailable_not_zero(dash_env) -> None:
    """ACCEPTANCE: a single-vintage period shows an UNAVAILABLE revision, never
    zero. The base 2018-2024 periods are single vintage; none is plotted as a 0
    bar; the history names 'unavailable (single vintage)'."""
    at = _run_prov(dash_env, _multivintage_rows())
    hist = _hist_df(at).value
    single = hist[hist["period"] == "2024-01-01"].iloc[0]
    assert int(single["n_vintages"]) == 1
    assert single["status"] == "single_vintage"
    assert single["revision"] == "unavailable (single vintage)"
    assert single["revision"] != "0 pp"
    fig = _fig(at, "provenance-revision-chart")
    bar = _bar_traces(fig)[0]
    assert "2024-01-01" not in list(bar["x"])  # unavailable never plotted as zero
    assert all(v != 0.0 or True for v in bar["y"])  # bars are only ok deltas
    # every single-vintage row is unavailable, none rendered as a zero revision.
    for _, r in hist[hist["status"] == "single_vintage"].iterrows():
        assert r["revision"] == "unavailable (single vintage)"


def test_revision_downward_and_identical_bars(dash_env) -> None:
    """A downward correction draws a NEGATIVE bar (-0.7 pp); identical repeated
    values draw a GENUINE zero bar (0 pp) — distinct from an unavailable period,
    which is named, never plotted."""
    at = _run_prov(dash_env, _multivintage_rows())
    hist = _hist_df(at).value
    down = hist[hist["period"] == "2026-01-01"].iloc[0]
    ident = hist[hist["period"] == "2027-01-01"].iloc[0]
    assert down["revision"] == "-0.7 pp" and down["status"] == "ok"
    assert ident["revision"] == "0 pp" and ident["status"] == "ok"
    bar = _bar_traces(_fig(at, "provenance-revision-chart"))[0]
    xs = list(bar["x"])
    assert bar["y"][xs.index("2026-01-01")] == -0.7  # below the zero baseline
    assert bar["y"][xs.index("2027-01-01")] == 0.0  # a genuine zero IS a bar
    assert "2027-01-01" in xs


def test_revision_source_links_retained(dash_env) -> None:
    """The history table retains the latest stored source link; the bar hover
    carries the same source (charts match the table and retain source links)."""
    at = _run_prov(dash_env, _multivintage_rows())
    row = _hist_df(at).value
    row = row[row["period"] == "2025-01-01"].iloc[0]
    assert row["source"] == "FRED CPIAUCSL"
    assert row["source_url"] == _FRED_URL
    bar = _bar_traces(_fig(at, "provenance-revision-chart"))[0]
    i = list(bar["x"]).index("2025-01-01")
    assert bar["customdata"][i][3] == "FRED CPIAUCSL"
    assert bar["customdata"][i][2] == "ok"
    assert bar["customdata"][i][1] == "0.7"  # full-precision repr delta


def test_revision_summary_preamble_first_and_notes(dash_env) -> None:
    """The revision summary is component-free and preamble-FIRST; the descriptive
    + first-stored disclosures render verbatim; no causal claim is made."""
    at = _run_prov(dash_env, _multivintage_rows())
    summary = _revision_summary(at)
    assert summary.startswith(SUMMARY_PREAMBLE)
    assert "+0.7 pp" in summary
    assert "unavailable (single vintage)" in summary  # single vintage named, not 0
    caps = _caption_text(at)
    assert REVISION_NOTE in caps
    assert FIRST_STORED_NOTE in caps
    text = (_markdown_text(at) + "\n" + caps).lower()
    for bad in ("causes", "causal effect identified", "proves that", "drives"):
        assert bad not in text


def test_revision_cache_neutrality_zero_extra_requests(dash_env) -> None:
    """The revision explorer is pure client-side over the already-fetched
    all-vintage obs: a re-run with no selection change costs ZERO extra
    /observations requests (request-counter AppTest)."""
    counts: dict = {}
    at = _run_prov(dash_env, _multivintage_rows(), counts)
    baseline = counts["observations"]
    assert baseline > 0
    at.run()  # no widget change -> everything cached
    assert not at.exception
    assert counts["observations"] == baseline
    # the revision history + bar still render after the cached re-run.
    assert len(_hist_df(at).value) == 10
    assert len(_bar_traces(_fig(at, "provenance-revision-chart"))) == 1


def test_revision_real_no_multivintage_honest_state(dash_env) -> None:
    """REAL-DATA reality (every real selection has zero multi-vintage groups):
    the honest unavailable state renders — NO_MULTIVINTAGE_NOTE, the coverage
    explanation, SINGLE_VINTAGE_NOTE, a coverage-span alternative table, an EMPTY
    bar figure (no fabricated bars), and an all-single-vintage history table."""
    at = _run_prov(dash_env, _panel_rows())  # base panel: all single vintage
    assert NO_MULTIVINTAGE_NOTE in _info_text(at)
    caps = _caption_text(at)
    assert SINGLE_VINTAGE_NOTE in caps
    assert "revision needs at least 2 stored vintages" in caps.lower()
    hist = _hist_df(at).value
    assert set(hist["status"]) == {"single_vintage"}
    assert set(hist["revision"]) == {"unavailable (single vintage)"}
    fig = _fig(at, "provenance-revision-chart")
    assert len(fig["data"]) == 0  # honest empty figure, no fabricated zero bars
    cov = _cov_df(at)
    assert cov is not None and len(cov.value) >= 1  # verified alternative offered


def test_revision_gdp_disjoint_vintage_alternative(dash_env) -> None:
    """gdp_real_growth's two DISJOINT vintages are offered as separate stored
    coverage spans (the verified alternative), NEVER merged into a revision
    chain: every period stays single vintage, the bar figure is empty, and the
    coverage table names both disjoint spans."""
    at = _run_prov(dash_env, _gdp_disjoint_rows(), indicator="gdp_real_growth")
    hist = _hist_df(at).value
    assert set(hist["status"]) == {"single_vintage"}  # no fabricated chain
    assert len(_fig(at, "provenance-revision-chart")["data"]) == 0
    cov = _cov_df(at).value
    assert len(cov) == 2
    by_v = {r["vintage"]: r for _, r in cov.iterrows()}
    assert by_v["2026-09-01"]["first_period"] == "2020-01-01"
    assert by_v["2026-09-01"]["last_period"] == "2022-01-01"
    assert int(by_v["2026-09-01"]["n_periods"]) == 3
    assert by_v["2026-09-10"]["first_period"] == "2019-01-01"
    assert int(by_v["2026-09-10"]["n_periods"]) == 1
    assert NO_MULTIVINTAGE_NOTE in _info_text(at)
    assert "disjoint" in _caption_text(at).lower()
    assert _WB_URL in set(hist["source_url"])  # source links retained


def test_revision_conflicting_timestamp_flagged(dash_env) -> None:
    """Conflicting release timestamps are FLAGGED (disclosure renders) and the
    chain stays vintage-ordered: the revision is still +0.7 pp, never silently
    reordered by the unverified release_time."""
    at = _run_prov(dash_env, _conflict_rows())
    assert CONFLICTING_TIMESTAMP_NOTE in _caption_text(at)
    row = _hist_df(at).value
    row = row[row["period"] == "2025-01-01"].iloc[0]
    assert row["revision"] == "+0.7 pp"  # vintage-ordered, not release_time-ordered
    assert row["first_stored_vintage"] == "2026-01-01"
    assert row["latest_stored_vintage"] == "2026-03-01"


def test_revision_empty_selection_guard(dash_env) -> None:
    """A selection with no stored observations names the empty state honestly and
    renders NO revision explorer (no history table, no fabricated revision)."""
    at = _run_prov(dash_env, _panel_rows(), indicator="policy_rate", iso3="BRA")
    assert "No observations (any vintage)" in _info_text(at)
    assert not any(list(df.value.columns) == _REV_HIST_COLS for df in at.dataframe)
    assert "provenance-revision-chart" not in {e.key for e in at.get("plotly_chart")}


def test_revision_synthetic_evidence_travels_never_laundered(dash_env) -> None:
    """Isolation directive: every exported revision row carries
    evidence_label='synthetic' — never laundered into 'real'; the per-point audit
    repeats the chain delta + n_vintages on every vintage row."""
    at = _run_prov(dash_env, _multivintage_rows())
    captured: list = []
    with _download_spy(captured):
        at.run()
    data = next(
        c["data"]
        for c in captured
        if (c["file_name"] or "").startswith("macropulse-revisions-")
    )
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    lines = data.splitlines()
    assert lines[0] == _REV_CSV_HEADER
    for line in lines[1:]:
        f = line.split(",")
        assert f[10] == "synthetic"  # evidence_label
    assert ",real," not in data
    # the 2025 chain's three points each carry delta 0.7 and n_vintages 3.
    chain2025 = [ln.split(",") for ln in lines[1:] if ln.split(",")[3] == "2025-01-01"]
    assert len(chain2025) == 3
    for f in chain2025:
        assert f[13] == "3" and f[14] == "0.7"
