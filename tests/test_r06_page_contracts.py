"""R06 page-contract gap-fill — headless dashboard wiring (AppTest, main).

Regression protection for the dashboard decomposition (entry + shared context +
navigation + six page renderers). These pin ONLY critical behaviors that no
existing test or browser-smoke scenario covers, so the renderers can move without
silently changing rendered behavior. Every expectation is asserted through widget
keys / values / rendered output — never source text, line numbers or module
internals — and is HAND-DERIVED from the served synthetic panel. All data is
SYNTHETIC; the mocked ``POST /briefing`` is the only generation and it is offline.

Gaps filled here (verified absent from tests/ and scripts/smoke_browser.js):
  * R04 snapshot-conflict UI at the dashboard level. The client-level 409 tests
    (test_r04_snapshot.py) and the never-downgrade retry test pin detection, but
    nothing rendered the conflict recovery: the shared-panel fresh-run (st.stop,
    no partial page), the Overview-scoped fresh-run (other tabs still render), and
    the per-case namespaced fresh-run.
  * U16.5 "Reset case defaults": restores the case default, keeps the case open,
    and clears ONLY the case's own keys (unrelated research-lab-* / overview
    settings survive); pure recomputation adds zero observation requests.
  * U11 briefing tile-fetch failure: a failed observation read is NOT a context
    invalidation — the verified document still serves from the stored claims with
    honest zero coverage and the per-claim audit intact.

Reuses the U07 synthetic-panel dash_env / _panel_handler machinery (imported, no
drift) exactly as test_briefing_lab.py and test_r05_research_parity.py do.
"""

from __future__ import annotations

import httpx
import pytest
from streamlit.testing.v1 import AppTest
from test_briefing_lab import (
    _THEME_COLS,
    _briefing_handler,
    _briefing_rows,
    _briefing_summary_md,
    _generate,
    _method_df,
    _subheaders,
    _usa_briefing,
    _warning_text,
)
from test_research_lab import (
    COUNTRY_NAMES,
    DASHBOARD,
    PANEL_COUNTRIES,
    PANEL_INDICATORS,
    _caption_text,
    _chart_keys,
    _panel_fixture,
    _panel_handler,
)
from test_research_lab import dash_env as _lab_dash_env  # noqa: F401  (pytest fixture)

from macropulse.views.labels import BRIEFING_STALE_NOTE


@pytest.fixture
def dash_env(request):
    """Reuse the U07 synthetic-panel environment verbatim (no drift)."""
    return request.getfixturevalue("_lab_dash_env")


# --- a revision-pinned panel with a switchable mid-run 409 conflict ------------

_REV1 = "ns-synthetic:1"
_REV2 = "ns-synthetic:2"


def _revision_handler(rows, countries, indicators, counts, state):
    """Wrap the U07 panel handler with a pinned /dataset-revision and a 409 seam.

    ``state`` carries the service's current revision/generation and which read
    conflicts (``panel`` -> /countries, ``overview`` -> the USA all-indicator
    read, ``case`` -> the policy_rate all-country read). Every successful list
    response carries the matching ``X-Dataset-Revision`` header; request pins are
    recorded so a fresh run's re-acquisition is observable.
    """
    base = _panel_handler(rows, countries, indicators, counts)

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        rev = state["revision"]
        if path == "/dataset-revision":
            return httpx.Response(
                200,
                json={
                    "revision": rev,
                    "namespace": "ns-synthetic",
                    "generation": state["generation"],
                },
            )
        if path in ("/countries", "/indicators", "/observations"):
            state.setdefault("pins", []).append(
                request.headers.get("X-Dataset-Revision-Pin")
            )
            params = request.url.params
            conflict = state["conflict"]
            if conflict == "panel" and path == "/countries":
                return httpx.Response(409, json={"error": "dataset revision conflict"})
            if (
                conflict == "overview"
                and path == "/observations"
                and params.get("country_iso3") == "USA"
                and not params.get("indicator_id")
            ):
                return httpx.Response(409, json={"error": "dataset revision conflict"})
            if (
                conflict == "case"
                and path == "/observations"
                and params.get("indicator_id") == "policy_rate"
                and not params.get("country_iso3")
            ):
                return httpx.Response(409, json={"error": "dataset revision conflict"})
            response = base(request)
            response.headers["X-Dataset-Revision"] = rev
            return response
        return base(request)

    return handler


def _error_text(at: AppTest) -> str:
    return "\n".join(e.value or "" for e in at.error)


# --- R04: the shared-panel conflict discards the whole batch (st.stop) ---------


def test_r06_panel_revision_conflict_stops_page_and_fresh_run_recovers(
    dash_env,
) -> None:
    """A 409 on the shared panel fetch names the conflict, offers ONE fresh run
    (never the bounded "Retry once"), and renders NO partial page (st.stop). One
    fresh-run press re-acquires the settled revision and renders all six tabs."""
    rows, countries, indicators = _panel_fixture()
    counts: dict = {}
    state = {"revision": _REV1, "generation": 1, "conflict": "panel"}
    dash_env(_revision_handler(rows, countries, indicators, counts, state))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    errors = _error_text(at)
    assert "Dataset updated mid-run" in errors
    assert "No partial data is shown" in errors
    fresh = at.button(key="retry-panel-fresh")
    assert fresh is not None and fresh.label == "Start fresh run"
    # st.stop: nothing renders against the inconsistent snapshot, and a conflict
    # routes to the fresh-run recovery rather than the bounded retry.
    assert len(at.tabs) == 0
    assert not any(b.label == "Retry once" for b in at.button)
    # Recovery: the service settles at a NEW revision; the fresh run re-acquires
    # it (the read pin advances) and renders the full six-tab page.
    state.update(revision=_REV2, generation=2, conflict=None)
    fresh.click().run()
    assert not at.exception
    assert len(at.tabs) == 6
    assert not at.error
    assert _REV2 in state["pins"]


# --- R04: the Overview conflict is scoped (other tabs still render) ------------


def test_r06_overview_revision_conflict_is_scoped_other_tabs_render(dash_env) -> None:
    """A 409 on the Overview's own fetch discards ONLY the Overview batch: its
    data sections are absent, but there is no st.stop — the other five tabs still
    render their own fetches. The fresh run restores the Overview."""
    rows, countries, indicators = _panel_fixture()
    counts: dict = {}
    state = {"revision": _REV1, "generation": 1, "conflict": "overview"}
    dash_env(_revision_handler(rows, countries, indicators, counts, state))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    assert "No partial overview is shown rather than inferred" in _error_text(at)
    fresh = at.button(key="revision-conflict-overview")
    assert fresh is not None and fresh.label == "Start fresh run"
    # Scoped: the other tabs render (six tabs; the briefing action is present).
    assert len(at.tabs) == 6
    assert any(b.label == "Generate briefing" for b in at.button)
    # The Overview's own data sections are absent (no partial overview).
    subs = _subheaders(at)
    assert "Research questions" not in subs
    assert "Latest updates" not in subs
    # Recovery restores the Overview content.
    state.update(revision=_REV2, generation=2, conflict=None)
    fresh.click().run()
    assert not at.exception
    assert "Research questions" in _subheaders(at)
    assert not at.error


# --- R04: a case-fetch conflict uses the case's namespaced fresh-run key -------


def test_r06_case_revision_conflict_namespaced_fresh_run_and_stop(dash_env) -> None:
    """Only the ACTIVE case fetches. A 409 on that fetch routes to the case's own
    namespaced fresh-run key and stops the script before the later tabs; the fresh
    run re-renders the case."""
    rows, countries, indicators = _panel_fixture()
    counts: dict = {}
    state = {"revision": _REV1, "generation": 1, "conflict": None}
    dash_env(_revision_handler(rows, countries, indicators, counts, state))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    # Arm a conflict on the rates-case policy_rate read (a key the boot never
    # fetched), then open the case: the active case's fetch is the one that 409s.
    state["conflict"] = "case"
    at.button(key="research-case-open-rates_inflation").click().run()
    assert not at.exception
    assert "Dataset updated mid-run" in _error_text(at)
    fresh = at.button(key="research-case-rates_inflation-retry-fresh")
    assert fresh is not None and fresh.label == "Start fresh run"
    # The case renders inside Overview (its intro precedes the stop), but the
    # script stops before the briefing tab.
    assert "Research questions" in _subheaders(at)
    assert not any(b.label == "Generate briefing" for b in at.button)
    # Recovery: the case re-renders (its Close action is present).
    state.update(revision=_REV2, generation=2, conflict=None)
    fresh.click().run()
    assert not at.exception
    assert at.button(key="research-case-rates_inflation-close") is not None
    assert not at.error


# --- U16.5: Reset restores the case default, clearing ONLY the case's keys -----


def test_r06_case_reset_restores_defaults_without_touching_lab_settings(
    dash_env,
) -> None:
    """Reset case defaults pops ONLY the case's namespaced control keys: the case
    lag returns to its default (0), the case stays OPEN, and unrelated settings
    (research-lab-lag, overview-economy) survive. Open / lag / reset are pure
    recomputation — zero extra observation requests."""
    rows, countries, indicators = _panel_fixture()
    counts: dict = {}
    dash_env(_panel_handler(rows, countries, indicators, counts))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    baseline = counts.get("observations", 0)
    at.button(key="research-case-open-phillips_curve").click().run()
    assert not at.exception
    assert at.number_input(key="research-case-phillips_curve-lag").value == 0
    assert "research-case-phillips_curve-chart" in _chart_keys(at)
    at.number_input(key="research-case-phillips_curve-lag").set_value(1).run()
    assert not at.exception
    assert at.number_input(key="research-case-phillips_curve-lag").value == 1
    # An UNRELATED Research-lab control is customized; reset must not touch it.
    at.number_input(key="research-lab-lag").set_value(2).run()
    assert not at.exception
    at.button(key="research-case-phillips_curve-reset").click().run()
    assert not at.exception
    # The case default is restored, the case stays open, unrelated settings survive.
    assert at.number_input(key="research-case-phillips_curve-lag").value == 0
    assert at.number_input(key="research-lab-lag").value == 2
    assert at.selectbox(key="overview-economy").value == "USA"
    assert at.button(key="research-case-phillips_curve-close") is not None
    assert "research-case-phillips_curve-chart" in _chart_keys(at)
    assert counts.get("observations", 0) == baseline


# --- U11: a briefing tile-fetch failure still serves the verified document -----


def test_r06_briefing_tile_fetch_failure_still_serves_verified_document(
    dash_env,
) -> None:
    """A failed observation read for the briefing country is NOT a context
    invalidation: no stale warning, the component-free thematic summary still
    serves from the stored validated claims with honest zero coverage, and the
    per-claim audit is intact. No thematic entry is fabricated from absent rows."""
    rows = _briefing_rows()
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    counts: dict = {}
    base = _briefing_handler(rows, countries, PANEL_INDICATORS, counts, _usa_briefing())

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/observations":
            params = request.url.params
            if params.get("country_iso3") == "USA" and not params.get("indicator_id"):
                return httpx.Response(500, text="observations unavailable")
        return base(request)

    dash_env(handler)
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    _generate(at)
    assert counts["briefing"] == 1
    assert "Could not load observations for the briefing" in _caption_text(at)
    # A fetch failure is not a fingerprint change: the stored briefing is not stale.
    assert BRIEFING_STALE_NOTE not in _warning_text(at)
    # The verified document still serves (honest zero coverage) and the audit holds.
    assert "0 indicators covered" in _briefing_summary_md(at)
    mdf = _method_df(at).value
    assert len(mdf) == 3
    assert set(mdf["validated"].tolist()) == {True, False}
    assert "Conflicting signals" in _subheaders(at)
    assert not any(list(df.value.columns) == _THEME_COLS for df in at.dataframe)


# --- R06 §9.4: a dataset-revision bump isolates the old briefing (no mixing) ----


def test_r06_briefing_revision_bump_isolates_old_text_no_paid_retry(dash_env) -> None:
    """DATA_VERSION is a STATIC schema label ("s03-v1"), so the legacy fingerprint
    (economy | as-of | DATA_VERSION) cannot distinguish two data snapshots. A
    briefing generated under revision R1 must NOT be presented as current beside
    charts re-fetched under R2. The Overview preview and the Briefing tab share ONE
    validity judgment binding service identity + economy + as-of + data version +
    dataset revision: on a revision bump the old text is isolated (stale note, no
    stale thematic content, no Overview preview) and NO new paid generation fires.
    The same context keeps reusing the stored briefing (zero extra POST). The
    generation API returns no server-side snapshot, so this binds the CLIENT-
    OBSERVED revision at generation — a UI validity binding, not a server pin."""
    rows = _briefing_rows()
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    counts: dict = {}
    state = {"revision": _REV1, "generation": 1, "conflict": None}
    base = _briefing_handler(rows, countries, PANEL_INDICATORS, counts, _usa_briefing())

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        rev = state["revision"]
        if path == "/dataset-revision":
            return httpx.Response(
                200,
                json={
                    "revision": rev,
                    "namespace": "ns-synthetic",
                    "generation": state["generation"],
                },
            )
        if path in ("/countries", "/indicators", "/observations"):
            state.setdefault("pins", []).append(
                request.headers.get("X-Dataset-Revision-Pin")
            )
            response = base(request)
            response.headers["X-Dataset-Revision"] = rev
            return response
        return base(request)

    dash_env(handler)
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    _generate(at)
    assert counts["briefing"] == 1
    # Under R1 the stored briefing is current: preview + thematic content present.
    assert "Briefing preview" in _subheaders(at)
    assert "Thematic evidence" in _subheaders(at)
    assert BRIEFING_STALE_NOTE not in _warning_text(at)
    # Same-context rerun reuses the stored briefing (no new paid call).
    at.run()
    assert not at.exception
    assert counts["briefing"] == 1
    assert "Briefing preview" in _subheaders(at)
    # The service settles at a NEW revision; a plain rerun re-acquires it (the
    # entry re-reads /dataset-revision every run) so charts advance to R2 while
    # the stored briefing was generated under R1.
    state.update(revision=_REV2, generation=2)
    at.run()
    assert not at.exception
    assert _REV2 in state["pins"]
    # The old R1 briefing is isolated on BOTH surfaces (shared validity): stale
    # note, no stale thematic content, no Overview preview — and NO auto retry.
    assert BRIEFING_STALE_NOTE in _warning_text(at)
    assert BRIEFING_STALE_NOTE in _caption_text(at)
    assert "Briefing preview" not in _subheaders(at)
    assert "Thematic evidence" not in _subheaders(at)
    assert not any(list(df.value.columns) == _THEME_COLS for df in at.dataframe)
    assert counts["briefing"] == 1


@pytest.mark.parametrize("fault", ["bump", "unavailable"])
def test_generation_revision_race(dash_env, fault):
    rows = _briefing_rows()
    countries = [{"iso3": c, "name": COUNTRY_NAMES[c]} for c in PANEL_COUNTRIES]
    counts = {}
    base = _briefing_handler(rows, countries, PANEL_INDICATORS, counts, _usa_briefing())

    def handler(request):
        path = request.url.path
        if path == "/dataset-revision":
            if counts.get("briefing") and fault == "unavailable":
                return httpx.Response(503)
            gen = 2 if counts.get("briefing") else 1
            return httpx.Response(
                200,
                json={
                    "revision": f"ns-synthetic:{gen}",
                    "namespace": "ns-synthetic",
                    "generation": gen,
                },
            )
        response = base(request)
        if path in ("/countries", "/indicators", "/observations"):
            response.headers["X-Dataset-Revision"] = _REV1
        return response

    dash_env(handler)
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    next(b for b in at.button if b.label == "Generate briefing").click().run()
    assert not at.exception
    assert counts["briefing"] == 1
    assert "briefing_result" not in at.session_state
    assert "Thematic evidence" not in _subheaders(at)
    assert "withheld" in _warning_text(at)
    at.run()
    assert counts["briefing"] == 1
    assert "Briefing preview" not in _subheaders(at)
