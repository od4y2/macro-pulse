"""UI01 uses the same synthetic S14 API fixtures as the Overview tests."""

import base64
import re

from streamlit.testing.v1 import AppTest
from test_overview import (
    DASHBOARD,
    _cards,
    _overview_handler,
    bra_fixture,
    dash_env,  # noqa: F401
    usa_fixture,
)
from test_research_lab import _fig

from macropulse.dashboard.overview_focus import _mini, choose_focus, headline
from macropulse.views.overview_theme import PANEL, SERIES


def test_default_focus_prefers_a_comparison_but_never_crosses_a_gap():
    cards = _cards(usa_fixture())
    assert choose_focus(cards, None) is cards[0]
    assert headline(cards[0]) == "Real GDP growth rose"
    assert headline(cards[3]) == "Short-term policy rate held steady"
    assert headline(_cards(bra_fixture())[0]) == "Real GDP growth slowed"
    cards[0]["change"] = None
    assert headline(cards[0]) == "Real GDP growth"
    assert choose_focus(cards, None) is cards[1]
    assert choose_focus(cards, "gdp_real_growth") is cards[0]
    assert (
        choose_focus(_cards(bra_fixture()), "policy_rate")["indicator_id"]
        == "gdp_real_growth"
    )
    assert choose_focus(_cards([]), "policy_rate") is None


def test_mini_breaks_at_missing_values_and_preserves_isolated_observations():
    img = _mini([1, 2, None, 3, None, 1], "cpi_inflation")
    svg = base64.b64decode(img.split("base64,")[1].split('"')[0]).decode()
    path = re.search(r'<path d="([^"]+)"', svg)[1]
    assert path.count("M") == 3 and path.count("L") == 1
    assert svg.count("<circle") == 2
    assert SERIES["cpi_inflation"][1] in svg
    assert _mini([None, None], "policy_rate") == ""
    assert _mini([1], "policy_rate")


def test_focus_selection_keeps_observations_and_recovers_after_country_change(dash_env):  # noqa: F811
    state = {}
    dash_env(_overview_handler(state))
    at = AppTest.from_file(DASHBOARD, default_timeout=60).run()
    assert not at.exception
    plots = [
        e.key
        for e in at.get("plotly_chart")
        if (e.key or "").startswith("overview-trend-")
    ]
    assert len(plots) == 4
    main = _fig(at, "overview-trend-gdp_real_growth")
    assert main["layout"]["plot_bgcolor"] == PANEL
    assert main["data"][0]["connectgaps"] is False
    assert main["data"][0]["line"]["color"] == SERIES["gdp_real_growth"][0]
    assert main["layout"]["annotations"][-1]["text"] == "4.1%"
    policy = _fig(at, "overview-trend-policy_rate")["data"][0]

    def count():
        return sum(p == "/observations" for m, p, _ in state["requests"])

    before = count()
    at.button(key="focus-policy_rate").click().run()
    assert not at.exception
    new = _fig(at, "overview-trend-policy_rate")
    assert new["layout"]["plot_bgcolor"] == PANEL
    for field in ("x", "y", "customdata"):
        assert new["data"][0][field] == policy[field]
    assert count() == before
    at.selectbox(key="overview-economy").select("BRA").run()
    assert not at.exception
    assert _fig(at, "overview-trend-gdp_real_growth")["layout"]["plot_bgcolor"] == PANEL
    assert not any(e.key == "focus-policy_rate" for e in at.button)
    at.selectbox(key="overview-economy").select("USA").run()
    assert not at.exception
    assert _fig(at, "overview-trend-policy_rate")["layout"]["plot_bgcolor"] == PANEL
    assert all(m == "GET" for m, _, _ in state["requests"])
