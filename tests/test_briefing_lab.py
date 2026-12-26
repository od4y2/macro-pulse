"""U11 Evidence-Linked AI Briefing — headless dashboard wiring (AppTest).

Runs ``app/dashboard.py`` headlessly over an ISOLATED SYNTHETIC panel, reusing
the U07 MockTransport / dash_env / _panel_handler / _obs machinery (imported, no
drift) and adding a MOCKED ``POST /briefing`` branch with a request counter. The
briefing flow is exercised ONLY against the mocked/offline provider — the real
"Generate briefing" button is clicked here against the mock (never a paid call);
the browser smoke NEVER clicks it.

Every expectation is a HAND-DERIVED constant from the served rows and the pinned
contract strings — never read back from the wiring or ``views.briefing_view``
under test (this module does NOT import briefing_view).

Evidence isolation: the base U07 panel rows are ``evidence_label="synthetic"``.
The briefing presentation presents ONLY real-evidence observations cited by
VALIDATED claims, so the USA headline acceptance rows are relabeled "real"
(real-shaped SYNTHETIC test payloads exercising the validated/real-evidence
branch — the S16 engine test convention, test_briefing.py:57). The mocked claims'
6-field evidence_refs (indicator/country/period/vintage/source system+code) MATCH
those served rows exactly. A synthetic row cited by a validated claim is STILL
never presented (test_briefing_lab_synthetic_cited_never_presented).

Acceptance pins (hand-derived):
  * one explicit Generate -> exactly ONE POST /briefing; navigation / preview /
    rerun add ZERO paid calls (request counter).
  * gdp_real_growth 2.1 (2024-01-01) -> 2.4 (2025-01-01), annual, percent_per_year
    -> thematic entry value "2.4", change "+0.3 pp = 2.4 - 2.1 (up)"; methodology
    calculation "+0.3 pp = 2.4 - 2.1"; the SAME 2.4 in entry / methodology / claim.
  * growth up (+0.3 pp) & unemployment up (+0.2 pp) over the SAME annual window ->
    conflicting status "aligned" (descriptive direction-vector reading).
  * a rejected claim is recorded in the methodology audit (honest generic reason)
    but NEVER presented as a thematic entry.
  * country / as-of change invalidates the stored briefing (stale warning, no
    stale content); the Overview preview is read-only and hidden when stale.
  * the count-of-4 SUMMARY_PREAMBLE caption invariant is preserved.
"""

from __future__ import annotations

from datetime import date

import httpx
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from test_research_lab import (
    COUNTRY_NAMES,
    DASHBOARD,
    PANEL_COUNTRIES,
    PANEL_INDICATORS,
    _caption_text,
    _info_text,
    _markdown_text,
    _obs,
    _panel_handler,
    _panel_rows,
)
from test_research_lab import dash_env as _u07_dash_env  # noqa: F401  (pytest fixture)

from macropulse.briefing.prose import check_prose
from macropulse.views.labels import (
    BRIEFING_CONFLICT_NOTE,
    BRIEFING_METHODOLOGY_NOTE,
    BRIEFING_PREVIEW_NOTE,
    BRIEFING_STALE_NOTE,
    BRIEFING_THEMATIC_NOTE,
)
from macropulse.views.naming import unit_display
from macropulse.views.summary import SUMMARY_PREAMBLE


@pytest.fixture
def dash_env(request):
    """Reuse the U07 synthetic-panel environment verbatim (no drift)."""
    return request.getfixturevalue("_u07_dash_env")


# --- hand-derived pins (independent of the view under test) --------------------

# display_value strips a trailing ".0" (5.0 -> "5"), so the reproduced formula
# for the unemployment endpoint is "5.2 - 5" (hand-derived from prose.display_value).
_GDP_CHANGE = "+0.3 pp = 2.4 - 2.1 (up)"
_GDP_CALC = "+0.3 pp = 2.4 - 2.1"
_UNEMP_CHANGE = "+0.2 pp = 5.2 - 5 (up)"
_UNEMP_CALC = "+0.2 pp = 5.2 - 5"
_WB_GDP_LABEL = "World Bank NY.GDP.MKTP.KD.ZG"
_WB_GDP_URL = "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG"
_FRED_UNEMP_LABEL = "FRED UNRATE"
_REJECTED_REASON = "rejected during validation (reason recorded in the run audit)"
_WINDOW = "2024-01-01 -> 2025-01-01"

_THEME_COLS = [
    "theme",
    "indicator",
    "period",
    "value",
    "unit",
    "vintage",
    "evidence",
    "quality",
    "source",
    "source_url",
    "change",
]
_METHOD_COLS = [
    "claim_text",
    "validated",
    "indicator_id",
    "country_iso3",
    "period",
    "vintage",
    "source_label",
    "calculation",
    "rejection_reason",
]
_CONFLICT_COLS = [
    "indicator_a",
    "indicator_b",
    "window",
    "direction_a",
    "direction_b",
    "status",
    "note",
]
_CLAIM_COLS = ["claim_text", "validated", "evidence_refs"]


def _real_obs(ind, c, period, value, system, code) -> dict:
    """A real-shaped SYNTHETIC test payload (engine convention): the USA headline
    acceptance rows the briefing presents. vintage/release/retrieval stay the
    base-panel 2026-01-25 (distinct from the 2024/2025 observation periods)."""
    o = _obs(ind, c, period, value)
    o["evidence_label"] = "real"
    o["quality_grade"] = "official"
    o["source"] = {
        "system": system,
        "code": code,
        "role": "primary",
        "verified": "confirmed",
        "coverage": "synthetic fixture",
    }
    return o


def _briefing_rows() -> list[dict]:
    """Base U07 panel with the USA gdp/unemployment/cpi series replaced by the
    real-labeled acceptance rows (2.1->2.4 gdp, 5.0->5.2 unemp, 2.5->2.8 cpi).
    Every other row stays synthetic (isolation); USA policy_rate/internet/account
    remain synthetic and are therefore NEVER presented by the briefing."""
    rows = [
        r
        for r in _panel_rows()
        if not (
            r["country_iso3"] == "USA"
            and r["indicator_id"]
            in ("gdp_real_growth", "unemployment_rate", "cpi_inflation")
        )
    ]
    rows += [
        _real_obs(
            "gdp_real_growth",
            "USA",
            "2024-01-01",
            2.1,
            "world_bank",
            "NY.GDP.MKTP.KD.ZG",
        ),
        _real_obs(
            "gdp_real_growth",
            "USA",
            "2025-01-01",
            2.4,
            "world_bank",
            "NY.GDP.MKTP.KD.ZG",
        ),
        _real_obs("unemployment_rate", "USA", "2024-01-01", 5.0, "fred", "UNRATE"),
        _real_obs("unemployment_rate", "USA", "2025-01-01", 5.2, "fred", "UNRATE"),
        _real_obs("cpi_inflation", "USA", "2024-01-01", 2.5, "fred", "CPIAUCSL"),
        _real_obs("cpi_inflation", "USA", "2025-01-01", 2.8, "fred", "CPIAUCSL"),
    ]
    return rows


def _ref(ind, period, system, code, iso3="USA") -> dict:
    return {
        "indicator_id": ind,
        "country_iso3": iso3,
        "period": period,
        "vintage": "2026-01-25",
        "source_system": system,
        "source_code": code,
    }


def _usa_briefing() -> dict:
    """A mocked deterministic-template BriefingGenerateOut: two validated CHANGE
    claims (gdp up, unemployment up — same annual window) and one REJECTED claim
    (a fabricated cpi value 9.9 the served data does not support). used_llm False
    (the no-key default); no paid call. The wire shape cannot grow (S03 pinned)."""
    gdp = {
        "claim_text": "Real GDP growth 2.4 (2025-01-01), up from 2.1 (2024-01-01).",
        "validated": True,
        "evidence_refs": [
            _ref("gdp_real_growth", "2024-01-01", "world_bank", "NY.GDP.MKTP.KD.ZG"),
            _ref("gdp_real_growth", "2025-01-01", "world_bank", "NY.GDP.MKTP.KD.ZG"),
        ],
    }
    unemp = {
        "claim_text": "Unemployment rate 5.2 (2025-01-01), up from 5.0 (2024-01-01).",
        "validated": True,
        "evidence_refs": [
            _ref("unemployment_rate", "2024-01-01", "fred", "UNRATE"),
            _ref("unemployment_rate", "2025-01-01", "fred", "UNRATE"),
        ],
    }
    rejected = {
        "claim_text": "Consumer price inflation 9.9 (2025-01-01).",
        "validated": False,
        "evidence_refs": [_ref("cpi_inflation", "2025-01-01", "fred", "CPIAUCSL")],
    }
    return {
        "id": 1,
        "created_at": "2026-12-16T00:00:00Z",
        "model": "deterministic-template",
        "prompt_version": "s16-v1",
        "status": "completed",
        "country_iso3": "USA",
        "claims": [gdp, unemp, rejected],
        "prose": (
            "# MacroPulse briefing - United States (USA)\n\n"
            "## Headlines\nReal GDP growth 2.4 (2025-01-01).\n\n"
            "## Limitations\nSynthetic fixture; no causal claim is made."
        ),
        "used_llm": False,
        "warning": None,
    }


def _briefing_handler(rows, countries, indicators, counts, response):
    """Wrap the U07 panel handler with a MOCKED POST /briefing branch that counts
    every generation request (the paid-call neutrality counter)."""
    base = _panel_handler(rows, countries, indicators, counts)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/briefing" and request.method == "POST":
            counts["briefing"] = counts.get("briefing", 0) + 1
            return httpx.Response(200, json=response)
        return base(request)

    return handler


def _run_briefing(dash_env, counts=None, response=None, rows=None):
    counts = {} if counts is None else counts
    rows = _briefing_rows() if rows is None else rows
    response = _usa_briefing() if response is None else response
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    dash_env(_briefing_handler(rows, countries, PANEL_INDICATORS, counts, response))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    return at, counts


def _generate(at):
    btn = next(b for b in at.button if b.label == "Generate briefing")
    btn.click().run()
    assert not at.exception
    # The Overview tab renders BEFORE the briefing tab in script order, so on the
    # generate-click rerun it has not yet seen the stored result. A navigation
    # rerun (no widget change, no new POST) lets the read-only preview appear.
    at.run()
    assert not at.exception
    return at


def _theme_df(at):
    return next(df for df in at.dataframe if list(df.value.columns) == _THEME_COLS)


def _method_df(at):
    return next(df for df in at.dataframe if list(df.value.columns) == _METHOD_COLS)


def _conflict_df(at):
    return next(
        (df for df in at.dataframe if list(df.value.columns) == _CONFLICT_COLS), None
    )


def _claim_df(at):
    return next(
        (df for df in at.dataframe if list(df.value.columns) == _CLAIM_COLS), None
    )


def _warning_text(at) -> str:
    return "\n".join(w.value or "" for w in at.warning)


def _subheaders(at) -> set[str]:
    return {s.value for s in at.subheader}


def _briefing_summary_md(at) -> str:
    return next(
        m.value
        for m in at.markdown
        if (m.value or "").startswith(SUMMARY_PREAMBLE)
        and "**Thematic briefing**" in m.value
    )


def _set_as_of(at, value):
    d = next(e for e in at.date_input if "As-of date (freshness)" in (e.label or ""))
    d.set_value(value).run()
    assert not at.exception
    return at


# --- Generate button / one-action-one-request ----------------------------------


def test_briefing_lab_generate_button_exists_default_empty(dash_env) -> None:
    """The explicit Generate action exists; with no stored briefing the tab names
    the empty state honestly and makes NO generation request."""
    at, counts = _run_briefing(dash_env)
    assert any(b.label == "Generate briefing" for b in at.button)
    assert "No briefing generated yet" in _info_text(at)
    assert counts.get("briefing", 0) == 0
    assert not any(list(df.value.columns) == _THEME_COLS for df in at.dataframe)


def test_briefing_lab_one_generate_one_post(dash_env) -> None:
    """ACCEPTANCE: ONE explicit Generate press -> exactly ONE POST /briefing
    (mocked client). A plain rerun (navigation) adds ZERO further paid calls."""
    counts: dict = {}
    at, counts = _run_briefing(dash_env, counts)
    assert counts.get("briefing", 0) == 0
    _generate(at)
    assert counts["briefing"] == 1
    assert at.session_state["briefing_result"]["country_iso3"] == "USA"
    # the context fingerprint is stamped at generation (economy|as-of|version).
    assert "context_fingerprint" in at.session_state["briefing_result"]
    at.run()  # navigation / rerun -> no new paid call
    assert not at.exception
    assert counts["briefing"] == 1
    at.run()
    assert counts["briefing"] == 1


def test_briefing_lab_navigation_and_preview_zero_paid(dash_env) -> None:
    """ACCEPTANCE: NO new paid call on navigation. Switching the Overview economy,
    the briefing economy (and back), and repeated reruns never POST /briefing —
    the Overview preview is read-only over the stored result."""
    counts: dict = {}
    at, counts = _run_briefing(dash_env, counts)
    _generate(at)
    assert counts["briefing"] == 1
    at.selectbox(key="overview-economy").set_value("BRA").run()
    assert not at.exception
    assert counts["briefing"] == 1
    at.selectbox(key="overview-economy").set_value("USA").run()
    assert counts["briefing"] == 1
    at.selectbox(key="briefing-country").set_value("BRA").run()
    assert counts["briefing"] == 1
    at.selectbox(key="briefing-country").set_value("USA").run()
    assert counts["briefing"] == 1
    at.run()
    assert counts["briefing"] == 1


# --- numeric claim end-to-end through the rendered tab -------------------------


def test_briefing_lab_numeric_claim_end_to_end(dash_env) -> None:
    """ACCEPTANCE: gdp 2.1 (2024) -> 2.4 (2025), annual percent_per_year. The SAME
    number 2.4 and the reproduced exact-Decimal arithmetic appear in the thematic
    entry, the methodology row and the served claim text; period/source/vintage
    travel with the entry. unemployment 5.0 -> 5.2 likewise (+0.2 pp)."""
    at, _ = _run_briefing(dash_env)
    _generate(at)
    tdf = _theme_df(at).value
    gdp = tdf[tdf["indicator"] == "Real GDP growth"].iloc[0]
    assert gdp["value"] == "2.4"
    assert gdp["period"] == "2025-01-01"
    assert gdp["vintage"] == "2026-01-25"
    assert gdp["evidence"] == "real"
    assert gdp["quality"] == "● official"
    assert gdp["source"] == _WB_GDP_LABEL
    assert gdp["source_url"] == _WB_GDP_URL
    assert gdp["change"] == _GDP_CHANGE
    unemp = tdf[tdf["indicator"] == "Unemployment rate"].iloc[0]
    assert unemp["value"] == "5.2"
    assert unemp["change"] == _UNEMP_CHANGE
    assert unemp["source"] == _FRED_UNEMP_LABEL
    # methodology reproduces the SAME arithmetic (delta = formula).
    mdf = _method_df(at).value
    gdp_m = mdf[mdf["indicator_id"] == "gdp_real_growth"].iloc[0]
    assert gdp_m["calculation"] == _GDP_CALC
    assert gdp_m["period"] == "2025-01-01"
    assert gdp_m["vintage"] == "2026-01-25"
    assert gdp_m["source_label"] == _WB_GDP_LABEL
    assert gdp_m["validated"]
    assert pd.isna(gdp_m["rejection_reason"]) or gdp_m["rejection_reason"] == ""
    unemp_m = mdf[mdf["indicator_id"] == "unemployment_rate"].iloc[0]
    assert unemp_m["calculation"] == _UNEMP_CALC
    # the served claim text carries the SAME endpoint number.
    assert "2.4" in gdp_m["claim_text"]
    # the component-free thematic summary names the same value + unit + period.
    summary = _briefing_summary_md(at)
    assert (
        f"Real GDP growth 2.4 {unit_display('percent_per_year')} (2025-01-01)"
        in summary
    )
    assert f"Unemployment rate 5.2 {unit_display('percent')} (2025-01-01)" in summary


def test_briefing_lab_summary_preamble_first_single_preamble(dash_env) -> None:
    """The thematic fallback is component-free, preamble-FIRST, and carries
    exactly ONE SUMMARY_PREAMBLE (briefing_summary returns the lead only;
    briefing_text_summary prepends the preamble once). Banned-phrase-free."""
    at, _ = _run_briefing(dash_env)
    _generate(at)
    summary = _briefing_summary_md(at)
    assert summary.startswith(SUMMARY_PREAMBLE)
    assert summary.count(SUMMARY_PREAMBLE) == 1
    assert "**AI briefing** - 1 economy (USA), 2 indicators covered." in summary
    assert "**Validated value statements** 2" in summary
    assert "**rejected claims** 1." in summary
    assert "**Themes with coverage**: Growth (1), Labour (1)." in summary
    assert BRIEFING_THEMATIC_NOTE in summary
    assert check_prose(summary) == []


def test_briefing_lab_preserves_preamble_count_of_four(dash_env) -> None:
    """The U11 thematic summary renders as st.markdown (NOT st.caption), so the
    app-wide count-of-4 SUMMARY_PREAMBLE caption invariant
    (Overview/Country/Comparison/Provenance) is preserved after generation."""
    at, _ = _run_briefing(dash_env)
    _generate(at)
    assert len([c for c in at.caption if c.value == SUMMARY_PREAMBLE]) == 4


# --- conflicting signals (descriptive direction-vector reading) ----------------


def test_briefing_lab_conflicting_signals_aligned(dash_env) -> None:
    """ACCEPTANCE: growth up (+0.3 pp) & unemployment up (+0.2 pp) over the SAME
    annual window 2024->2025 -> status 'aligned' (both up). The note is
    descriptive (passes check_prose); BRIEFING_CONFLICT_NOTE renders."""
    at, _ = _run_briefing(dash_env)
    _generate(at)
    assert "Conflicting signals" in _subheaders(at)
    assert BRIEFING_CONFLICT_NOTE in _caption_text(at)
    cdf = _conflict_df(at).value
    assert len(cdf) == 1
    row = cdf.iloc[0]
    # the table shows the display labels (label_a/label_b), sorted by indicator id
    # (gdp_real_growth < unemployment_rate).
    assert row["indicator_a"] == "Real GDP growth"
    assert row["indicator_b"] == "Unemployment rate"
    assert row["status"] == "aligned"
    assert row["direction_a"] == "up"
    assert row["direction_b"] == "up"
    assert row["window"] == _WINDOW
    assert "directions align (both up)" in row["note"]
    assert check_prose(row["note"]) == []


def test_briefing_lab_conflicting_divergent_opposite_directions(dash_env) -> None:
    """growth up & unemployment DOWN over the same window -> 'divergent' (one up,
    one down) — the authoritative model-free mapping, never an expected
    co-movement / merit judgment."""
    response = _usa_briefing()
    # flip the unemployment claim to a DOWN change (5.2 -> 5.0) and serve it.
    response["claims"][1]["claim_text"] = (
        "Unemployment rate 5.0 (2025-01-01), down from 5.2 (2024-01-01)."
    )
    rows = [
        r
        for r in _briefing_rows()
        if not (r["country_iso3"] == "USA" and r["indicator_id"] == "unemployment_rate")
    ]
    rows += [
        _real_obs("unemployment_rate", "USA", "2024-01-01", 5.2, "fred", "UNRATE"),
        _real_obs("unemployment_rate", "USA", "2025-01-01", 5.0, "fred", "UNRATE"),
    ]
    at, _ = _run_briefing(dash_env, response=response, rows=rows)
    _generate(at)
    row = _conflict_df(at).value.iloc[0]
    assert row["status"] == "divergent"
    assert row["direction_a"] == "up"
    assert row["direction_b"] == "down"
    assert "directions diverge (up vs down)" in row["note"]
    assert check_prose(row["note"]) == []


# --- methodology expander / rejected claims ------------------------------------


def test_briefing_lab_methodology_expander_present(dash_env) -> None:
    """Verification details live in an expandable methodology section: the full
    auditable document, the per-claim audit table (validated AND rejected), the
    adjudicated-claims table and the run identity. BRIEFING_METHODOLOGY_NOTE."""
    at, _ = _run_briefing(dash_env)
    _generate(at)
    assert any(e.label == "Methodology and verification" for e in at.expander)
    assert BRIEFING_METHODOLOGY_NOTE in _caption_text(at)
    # the full document renders inside the expander.
    assert any(
        "MacroPulse briefing - United States (USA)" in (m.value or "")
        for m in at.markdown
    )
    assert any(
        "model: deterministic-template" in (c.value or "")
        and "run #1" in (c.value or "")
        for c in at.caption
    )
    mdf = _method_df(at).value
    assert len(mdf) == 3  # every served claim audited
    cdf = _claim_df(at).value
    assert len(cdf) == 3
    assert set(cdf["validated"].tolist()) == {True, False}


def test_briefing_lab_rejected_recorded_never_presented(dash_env) -> None:
    """ACCEPTANCE: invalid claims rejected. The fabricated cpi claim (9.9) is
    recorded in the methodology audit with the honest generic reason (the wire
    carries no specific reason — never invented) and validated=False, but NEVER
    presented as a thematic entry; the Inflation theme names its empty reason."""
    at, _ = _run_briefing(dash_env)
    _generate(at)
    mdf = _method_df(at).value
    rej = mdf[mdf["indicator_id"] == "cpi_inflation"].iloc[0]
    assert not rej["validated"]
    assert rej["rejection_reason"] == _REJECTED_REASON
    assert "9.9" in rej["claim_text"]  # the refused text is audited...
    # ...but never reaches the thematic presentation.
    tdf = _theme_df(at).value
    assert "Consumer price inflation" not in set(tdf["indicator"])
    assert set(tdf["theme"]) == {"Growth", "Labour"}
    summary = _briefing_summary_md(at)
    assert "No validated Inflation observations in this briefing." in summary
    assert "9.9" not in summary


def test_briefing_lab_synthetic_cited_never_presented(dash_env) -> None:
    """Isolation through the rendered tab: a VALIDATED claim citing a SYNTHETIC
    row (USA internet_users_pct, base panel) presents NOTHING for it — non-real
    evidence is never presented as observed, even when cited by a validated claim."""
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
    at, _ = _run_briefing(dash_env, response=response)
    _generate(at)
    tdf = _theme_df(at).value
    assert "Internet users (% of population)" not in set(tdf["indicator"])
    assert "Digital inclusion" not in set(tdf["theme"])
    # the synthetic row is still audited in the methodology (served claim).
    mdf = _method_df(at).value
    assert "internet_users_pct" in set(mdf["indicator_id"])
    summary = _briefing_summary_md(at)
    assert "No validated Digital inclusion observations in this briefing." in summary


# --- fallback visibility -------------------------------------------------------


def test_briefing_lab_fallback_visible_and_verified(dash_env) -> None:
    """A deterministic-fallback briefing (LLM timed out) names the reason in a
    visible warning, yet IS verified (its claims are validated) so the Overview
    preview still matches. used_llm False — the no-key default, no paid call."""
    response = _usa_briefing()
    response["status"] = "fallback"
    response["warning"] = "LLM timed out after 300s"
    at, counts = _run_briefing(dash_env, response=response)
    _generate(at)
    assert counts["briefing"] == 1
    assert "Served by the deterministic fallback - LLM timed out after 300s" in (
        _warning_text(at)
    )
    # fallback claims are validated -> the thematic presentation still renders.
    assert _theme_df(at).value["value"].tolist() == ["2.4", "5.2"]
    # the Overview preview matches a verified fallback briefing.
    assert "Briefing preview" in _subheaders(at)
    assert any("status fallback" in (m.value or "") for m in at.markdown)


# --- context invalidation (country / as-of) ------------------------------------


def test_briefing_lab_country_change_invalidates(dash_env) -> None:
    """ACCEPTANCE: invalidate output when its context changes. After a USA
    briefing, switching the briefing economy to BRA invalidates the stored result
    (stale warning, NO stale thematic content) and makes NO new paid call."""
    counts: dict = {}
    at, counts = _run_briefing(dash_env, counts)
    _generate(at)
    assert counts["briefing"] == 1
    assert "Thematic evidence" in _subheaders(at)
    at.selectbox(key="briefing-country").set_value("BRA").run()
    assert not at.exception
    assert BRIEFING_STALE_NOTE in _warning_text(at)
    assert "Thematic evidence" not in _subheaders(at)
    assert not any(list(df.value.columns) == _THEME_COLS for df in at.dataframe)
    assert counts["briefing"] == 1  # no new generation on a context change
    # switching back to USA restores the matching context (still no new POST).
    at.selectbox(key="briefing-country").set_value("USA").run()
    assert not at.exception
    assert "Thematic evidence" in _subheaders(at)
    assert counts["briefing"] == 1


def test_briefing_lab_as_of_change_invalidates_and_hides_preview(dash_env) -> None:
    """Changing the sidebar freshness as-of date invalidates the stored briefing
    (its fingerprint embeds the as-of): the briefing tab shows the stale warning
    and the Overview preview is HIDDEN (stale caption, no preview subheader)."""
    at, counts = _run_briefing(dash_env)
    _generate(at)
    assert "Briefing preview" in _subheaders(at)
    _set_as_of(at, date(2020, 1, 1))
    assert BRIEFING_STALE_NOTE in _warning_text(at)
    assert "Thematic evidence" not in _subheaders(at)
    # Overview preview hidden when stale (read-only, never regenerates).
    assert "Briefing preview" not in _subheaders(at)
    assert BRIEFING_STALE_NOTE in _caption_text(at)
    assert counts["briefing"] == 1


# --- Overview preview (read-only match) ----------------------------------------


def test_briefing_lab_overview_preview_read_only_match(dash_env) -> None:
    """ACCEPTANCE: the Overview preview shows an EXISTING matching verified
    briefing only — read-only, NO generation request. A USA briefing matches
    overview USA (preview subheader + note + summary line); a different economy
    (BRA) shows no preview. The preview adds ZERO POST /briefing."""
    counts: dict = {}
    at, counts = _run_briefing(dash_env, counts)
    _generate(at)
    assert counts["briefing"] == 1
    at.selectbox(key="overview-economy").set_value("USA").run()
    assert not at.exception
    assert "Briefing preview" in _subheaders(at)
    assert BRIEFING_PREVIEW_NOTE in _caption_text(at)
    assert any(
        "USA: 2 validated statement(s), 1 rejected claim(s) - status completed."
        in (m.value or "")
        for m in at.markdown
    )
    assert counts["briefing"] == 1  # preview made no paid call
    # a different Overview economy shows no preview (country mismatch).
    at.selectbox(key="overview-economy").set_value("BRA").run()
    assert not at.exception
    assert "Briefing preview" not in _subheaders(at)
    assert counts["briefing"] == 1


def test_briefing_lab_no_preview_without_generation(dash_env) -> None:
    """With no stored briefing the Overview shows NO preview (nothing to match)
    and the briefing tab makes no request — the preview never triggers generation."""
    at, counts = _run_briefing(dash_env)
    assert "Briefing preview" not in _subheaders(at)
    assert counts.get("briefing", 0) == 0
    at.selectbox(key="overview-economy").set_value("USA").run()
    assert "Briefing preview" not in _subheaders(at)
    assert counts.get("briefing", 0) == 0


def test_briefing_lab_zero_validated_no_preview(dash_env) -> None:
    """A result with ZERO validated claims is NOT verified -> no Overview preview
    (the preview shows a verified briefing only), and no thematic entries."""
    response = _usa_briefing()
    for c in response["claims"]:
        c["validated"] = False
    at, counts = _run_briefing(dash_env, response=response)
    _generate(at)
    assert counts["briefing"] == 1
    assert "Briefing preview" not in _subheaders(at)
    assert not any(list(df.value.columns) == _THEME_COLS for df in at.dataframe)
    # every claim is still audited as rejected (the audit records refusals).
    mdf = _method_df(at).value
    assert set(mdf["validated"].tolist()) == {False}
    assert set(mdf["rejection_reason"]) == {_REJECTED_REASON}


# --- thematic notes / no causal phrasing ---------------------------------------


def test_briefing_lab_notes_render_no_causal(dash_env) -> None:
    """The thematic / conflict / methodology notes render verbatim; the rendered
    briefing text carries no causal/forecast/advice/merit phrasing."""
    at, _ = _run_briefing(dash_env)
    _generate(at)
    caps = _caption_text(at)
    assert BRIEFING_THEMATIC_NOTE in caps
    assert BRIEFING_CONFLICT_NOTE in caps
    assert BRIEFING_METHODOLOGY_NOTE in caps
    text = (_markdown_text(at) + "\n" + caps).lower()
    for bad in ("causes", "causal effect identified", "proves that", "drives"):
        assert bad not in text
