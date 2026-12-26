"""U11 briefing view tests: the evidence-linked thematic presentation helper.

All inputs are ISOLATED SYNTHETIC fixtures (test payloads, never real
observations). Real-shaped records (``evidence_label="real"``) are synthetic
test payloads shaped like the service's ``ObservationOut`` so the presentation
path can be exercised; rows meant to be EXCLUDED carry a non-real label
(``mocked``/``synthetic``) and must never be presented as observed. Expectations
are independently hand-derived from the fixture shapes, not read back from the
code under test.

Layers covered (every function: normal / boundary / missing / invalid):
- source-level purity (no streamlit/plotly import);
- closed vocabularies + INDICATOR_THEME coverage of the 12 catalog indicators;
- claim_calculation: the exact-Decimal acceptance arithmetic (2.1 -> 2.4 =
  "+0.3 pp"; 4.1 vs 3.9 = "+0.2 pp", never 0.20000000000000018), "0 pp",
  non-finite "not comparable", non-percent units;
- briefing_themes: only validated-claim observations presented, a NULL latest
  row named missing, a mocked/excluded row never presented, unknown indicator
  -> "other", empty theme -> empty_reason, calculation only with a validated
  change claim + consecutive prior;
- briefing_summary: banned-phrase-free lead (NO leading preamble - the wrapper
  adds it once), counts/coverage/themes, empty-safe; composition with
  summary.briefing_text_summary carries exactly ONE SUMMARY_PREAMBLE;
- conflicting_signals: authoritative descriptive mapping (divergent = OPPOSITE
  directions, aligned = SAME), compatible-window gate, insufficient, notes pass
  check_prose;
- methodology_rows: validated + rejected, honest generic rejection reason,
  reproduced calculation, endpoint from evidence_refs[-1];
- briefing_preview: read-only verified match (USA matches, BRA None, zero
  validated None, None result None);
- briefing_fingerprint / briefing_is_stale: USA|latest|s03-v1, context change
  invalidates.
"""

from __future__ import annotations

import inspect

import macropulse.views.briefing_view as bv
from macropulse.briefing.prose import check_prose, display_value
from macropulse.catalog import CATALOG
from macropulse.views.briefing_view import (
    BRIEFING_THEMES,
    CONFLICT_STATUSES,
    INDICATOR_THEME,
    THEME_LABELS,
    briefing_fingerprint,
    briefing_is_stale,
    briefing_preview,
    briefing_summary,
    briefing_themes,
    claim_calculation,
    conflicting_signals,
    methodology_rows,
    theme_for_indicator,
)
from macropulse.views.overview import PERCENT_UNITS
from macropulse.views.summary import SUMMARY_PREAMBLE, briefing_text_summary

# --- isolated synthetic fixtures (ObservationOut / BriefingClaimOut shapes) ------

INDICATOR_BY_ID = {
    i.indicator_id: {
        "name": i.name,
        "unit": i.unit,
        "frequency": i.frequency,
        "module": i.module,
    }
    for i in CATALOG
}

WB_GDP = {
    "system": "world_bank",
    "code": "NY.GDP.MKTP.KD.ZG",
    "role": "primary",
    "verified": "confirmed",
    "coverage": "synthetic fixture",
}
WB_UNEMP = {**WB_GDP, "code": "SL.UEM.TOTL.ZS"}
WB_NEET = {**WB_GDP, "code": "SL.UEM.NEET.ZS"}
WB_CPI = {**WB_GDP, "code": "FP.CPI.TOTL.ZG"}
FRED_POLICY = {**WB_GDP, "system": "fred", "code": "FEDFUNDS"}


def obs(**overrides: object) -> dict:
    """One synthetic observation shaped like the service's ObservationOut.

    Real-shaped (``evidence_label="real"``) so the presentation path can be
    exercised; it is a test payload, never a real observation.
    """
    base: dict[str, object] = {
        "indicator_id": "gdp_real_growth",
        "country_iso3": "USA",
        "period": "2025-01-01",
        "value": 2.4,
        "unit": "percent_per_year",
        "frequency": "annual",
        "seasonal_adjustment": "varies",
        "source": dict(WB_GDP),
        "release_time": "2026-01-25T13:30:00Z",
        "retrieval_time": "2026-01-25T14:00:00Z",
        "vintage": "2026-01-25",
        "evidence_label": "real",
        "quality_grade": "official",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def ref(o: dict) -> dict:
    """The 6-field FactRefOut identity of a served observation."""
    return {
        "indicator_id": o["indicator_id"],
        "country_iso3": o["country_iso3"],
        "period": o["period"],
        "vintage": o["vintage"],
        "source_system": o["source"]["system"],
        "source_code": o["source"]["code"],
    }


def claim(text: str, refs: list[dict], validated: bool = True) -> dict:
    """One served BriefingClaimOut dict."""
    return {"claim_text": text, "evidence_refs": refs, "validated": validated}


def level_claim(o: dict, validated: bool = True) -> dict:
    return claim(f"level {o['indicator_id']} {o['period']}", [ref(o)], validated)


def change_claim(prior: dict, current: dict, validated: bool = True) -> dict:
    return claim(
        f"change {current['indicator_id']} {prior['period']} -> {current['period']}",
        [ref(prior), ref(current)],
        validated,
    )


def availability_claim(o: dict, validated: bool = True) -> dict:
    return claim(f"missing {o['indicator_id']} {o['period']}", [ref(o)], validated)


def gdp_pair() -> tuple[dict, dict]:
    """gdp 2.1 (2024) -> 2.4 (2025), annual percent_per_year: +0.3 pp, up."""
    return (
        obs(period="2024-01-01", value=2.1),
        obs(period="2025-01-01", value=2.4),
    )


def unemp_pair(up: bool = True) -> tuple[dict, dict]:
    """unemployment 3.9 -> 4.1 (up, +0.2 pp) or 4.1 -> 3.9 (down, -0.2 pp)."""
    if up:
        return (
            obs(
                indicator_id="unemployment_rate",
                period="2024-01-01",
                value=3.9,
                unit="percent",
                source=dict(WB_UNEMP),
            ),
            obs(
                indicator_id="unemployment_rate",
                period="2025-01-01",
                value=4.1,
                unit="percent",
                source=dict(WB_UNEMP),
            ),
        )
    return (
        obs(
            indicator_id="unemployment_rate",
            period="2024-01-01",
            value=4.1,
            unit="percent",
            source=dict(WB_UNEMP),
        ),
        obs(
            indicator_id="unemployment_rate",
            period="2025-01-01",
            value=3.9,
            unit="percent",
            source=dict(WB_UNEMP),
        ),
    )


# --- purity ---------------------------------------------------------------------


def test_briefing_view_module_is_pure() -> None:
    src = inspect.getsource(bv)
    assert "import streamlit" not in src
    assert "import plotly" not in src
    assert "from streamlit" not in src
    assert "from plotly" not in src


# --- closed vocabularies --------------------------------------------------------


def test_closed_vocabularies_exact() -> None:
    assert BRIEFING_THEMES == (
        "growth",
        "labour",
        "inflation",
        "monetary",
        "digital",
        "health",
        "other",
    )
    assert THEME_LABELS == {
        "growth": "Growth",
        "labour": "Labour",
        "inflation": "Inflation",
        "monetary": "Monetary conditions",
        "digital": "Digital inclusion",
        "health": "Health and resilience",
        "other": "Other indicators",
    }
    assert CONFLICT_STATUSES == (
        "divergent",
        "aligned",
        "no_compatible_window",
        "insufficient",
    )


def test_indicator_theme_covers_all_15_catalog_indicators() -> None:
    # U15: catalog 13 -> 15 (gdp_real_level joins growth,
    # policy_rate_international joins monetary).
    catalog_ids = {i.indicator_id for i in CATALOG}
    assert len(catalog_ids) == 15
    assert set(INDICATOR_THEME) == catalog_ids
    assert set(INDICATOR_THEME.values()) <= set(BRIEFING_THEMES)


# --- theme_for_indicator --------------------------------------------------------


def test_theme_for_indicator_normal() -> None:
    assert theme_for_indicator("gdp_real_growth") == "growth"
    assert theme_for_indicator("gdp_real_level_usa") == "growth"
    assert theme_for_indicator("gdp_real_level") == "growth"
    assert theme_for_indicator("unemployment_rate") == "labour"
    assert theme_for_indicator("youth_unemployment_rate") == "labour"
    assert theme_for_indicator("neet_rate") == "labour"
    assert theme_for_indicator("tertiary_enrollment") == "labour"
    assert theme_for_indicator("cpi_inflation") == "inflation"
    assert theme_for_indicator("policy_rate") == "monetary"
    assert theme_for_indicator("policy_rate_international") == "monetary"
    assert theme_for_indicator("internet_users_pct") == "digital"
    assert theme_for_indicator("mobile_subscriptions_per100") == "digital"
    assert theme_for_indicator("account_ownership_pct") == "digital"
    assert theme_for_indicator("digital_payments_made_pct") == "digital"
    assert theme_for_indicator("health_expenditure_pct_gdp") == "health"


def test_theme_for_indicator_unknown_is_other_never_guesses() -> None:
    assert theme_for_indicator("not_a_real_indicator") == "other"
    assert theme_for_indicator("") == "other"
    assert theme_for_indicator("GDP_REAL_GROWTH") == "other"  # case-sensitive, no guess


# --- claim_calculation ----------------------------------------------------------


def test_claim_calculation_gdp_acceptance() -> None:
    # gdp 2.1 (2024) -> 2.4 (2025): +0.3 pp, formula "2.4 - 2.1", up.
    assert claim_calculation(2.1, 2.4, "percent_per_year") == {
        "comparable": True,
        "delta_display": "+0.3 pp",
        "formula": "2.4 - 2.1",
        "direction": "up",
    }


def test_claim_calculation_exact_decimal_trap() -> None:
    # 4.1 vs 3.9: the binary-float artifact 0.20000000000000018 never displays.
    calc = claim_calculation(3.9, 4.1, "percent")
    assert calc["delta_display"] == "+0.2 pp"
    assert calc["formula"] == "4.1 - 3.9"
    assert calc["direction"] == "up"
    assert "0.20000000000000018" not in calc["delta_display"]
    # The reverse direction is the negative change.
    down = claim_calculation(4.1, 3.9, "percent")
    assert down["delta_display"] == "-0.2 pp"
    assert down["formula"] == "3.9 - 4.1"
    assert down["direction"] == "down"


def test_claim_calculation_all_percent_units_use_pp() -> None:
    for unit in sorted(PERCENT_UNITS):
        assert claim_calculation(3.9, 4.1, unit)["delta_display"] == "+0.2 pp"


def test_claim_calculation_identical_is_zero_pp() -> None:
    calc = claim_calculation(3.63, 3.63, "percent_per_annum")
    assert calc["comparable"] is True
    assert calc["delta_display"] == "0 pp"
    assert calc["direction"] == "unchanged"
    assert calc["formula"] == "3.63 - 3.63"


def test_claim_calculation_non_finite_not_comparable() -> None:
    for bad in (float("nan"), float("inf"), float("-inf")):
        calc = claim_calculation(2.1, bad, "percent_per_year")
        assert calc["comparable"] is False
        assert calc["delta_display"] == "not comparable (non-finite value)"
        assert calc["direction"] is None
        calc_prior = claim_calculation(bad, 2.4, "percent_per_year")
        assert calc_prior["comparable"] is False
        assert calc_prior["direction"] is None


def test_claim_calculation_non_percent_unit_shows_own_unit() -> None:
    calc = claim_calculation(100.0, 105.0, "per_100_people")
    assert calc["delta_display"] == "+5 per 100 people"
    assert calc["formula"] == "105 - 100"
    assert calc["direction"] == "up"


def test_claim_calculation_small_nonzero_keeps_honesty() -> None:
    # A nonzero difference that rounds to zero keeps "<0.01", never a fake 0.
    calc = claim_calculation(0.0, 0.004, "percent")
    assert calc["comparable"] is True
    assert calc["delta_display"] == "+<0.01 pp"
    assert calc["direction"] == "up"


# --- briefing_themes ------------------------------------------------------------


def _sections_by_theme(sections: list[dict]) -> dict[str, dict]:
    return {s["theme"]: s for s in sections}


def test_briefing_themes_only_validated_cited_presented() -> None:
    gdp_prior, gdp_current = gdp_pair()
    uncited_cpi = obs(
        indicator_id="cpi_inflation",
        period="2025-01-01",
        value=2.5,
        source=dict(WB_CPI),
    )
    observations = [gdp_prior, gdp_current, uncited_cpi]
    claims = [level_claim(gdp_current), change_claim(gdp_prior, gdp_current)]
    sections = _sections_by_theme(
        briefing_themes(observations, claims, INDICATOR_BY_ID)
    )
    growth_ids = [e["indicator_id"] for e in sections["growth"]["entries"]]
    assert growth_ids == ["gdp_real_growth"]
    # cpi is served but NOT cited by any validated claim -> never presented.
    assert sections["inflation"]["entries"] == []
    assert sections["inflation"]["empty_reason"] == (
        "No validated Inflation observations in this briefing."
    )


def test_briefing_themes_calculation_and_provenance() -> None:
    gdp_prior, gdp_current = gdp_pair()
    claims = [level_claim(gdp_current), change_claim(gdp_prior, gdp_current)]
    sections = _sections_by_theme(
        briefing_themes([gdp_prior, gdp_current], claims, INDICATOR_BY_ID)
    )
    entry = sections["growth"]["entries"][0]
    assert entry["indicator_id"] == "gdp_real_growth"
    assert entry["title"] == "Real GDP growth"
    assert entry["period"] == "2025-01-01"
    assert entry["value_display"] == "2.4"
    assert entry["unit"] == "percent_per_year"
    assert entry["unit_display"] == "% per year"
    assert entry["vintage"] == "2026-01-25"
    assert entry["evidence_label"] == "real"
    assert entry["quality_grade"] == "official"
    assert entry["source_label"] == "World Bank NY.GDP.MKTP.KD.ZG"
    assert entry["source_url"] == (
        "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG"
    )
    assert entry["calculation"] == {
        "comparable": True,
        "delta_display": "+0.3 pp",
        "formula": "2.4 - 2.1",
        "direction": "up",
    }
    assert entry["change_reason"] is None


def test_briefing_themes_level_only_names_no_change_claim() -> None:
    gdp_prior, gdp_current = gdp_pair()
    claims = [level_claim(gdp_current)]  # no change claim
    sections = _sections_by_theme(
        briefing_themes([gdp_prior, gdp_current], claims, INDICATOR_BY_ID)
    )
    entry = sections["growth"]["entries"][0]
    assert entry["calculation"] is None
    assert entry["change_reason"] == "no validated change claim"


def test_briefing_themes_change_claim_but_gap_names_no_consecutive_prior() -> None:
    # 2023 -> 2025 with 2024 absent: a 2-ref claim exists but no consecutive prior.
    old = obs(period="2023-01-01", value=1.0)
    current = obs(period="2025-01-01", value=2.4)
    claims = [level_claim(current), change_claim(old, current)]
    sections = _sections_by_theme(
        briefing_themes([old, current], claims, INDICATOR_BY_ID)
    )
    entry = sections["growth"]["entries"][0]
    assert entry["calculation"] is None
    assert entry["change_reason"] == "no consecutive prior period"


def test_briefing_themes_null_latest_named_missing() -> None:
    null_row = obs(
        indicator_id="neet_rate",
        period="2025-01-01",
        value=None,
        unit="percent",
        source=dict(WB_NEET),
        missing_reason="not_observed_at_period",
    )
    claims = [availability_claim(null_row)]
    sections = _sections_by_theme(briefing_themes([null_row], claims, INDICATOR_BY_ID))
    entry = sections["labour"]["entries"][0]
    assert entry["indicator_id"] == "neet_rate"
    assert entry["period"] == "2025-01-01"
    assert entry["value_display"] == "missing (not_observed_at_period)"
    assert entry["calculation"] is None
    assert entry["evidence_label"] == "real"
    # Never zero-filled: the display names the reason, not a number.
    assert "0" != entry["value_display"]


def test_briefing_themes_null_latest_no_reason_recorded() -> None:
    null_row = obs(
        indicator_id="neet_rate",
        period="2025-01-01",
        value=None,
        unit="percent",
        source=dict(WB_NEET),
        missing_reason=None,
    )
    sections = _sections_by_theme(
        briefing_themes([null_row], [availability_claim(null_row)], INDICATOR_BY_ID)
    )
    entry = sections["labour"]["entries"][0]
    assert entry["value_display"] == "missing (no reason recorded)"


def test_briefing_themes_mocked_excluded_never_presented() -> None:
    gdp_prior, gdp_current = gdp_pair()
    mocked = obs(
        indicator_id="digital_payments_made_pct",
        period="2025-01-01",
        value=55.0,
        unit="percent_of_adults",
        evidence_label="mocked",
        quality_grade="ungraded",
    )
    # The mocked row is cited only by a REJECTED claim -> never presented.
    claims = [
        level_claim(gdp_current),
        change_claim(gdp_prior, gdp_current),
        level_claim(mocked, validated=False),
    ]
    sections = _sections_by_theme(
        briefing_themes([gdp_prior, gdp_current, mocked], claims, INDICATOR_BY_ID)
    )
    assert sections["digital"]["entries"] == []
    all_ids = [e["indicator_id"] for s in sections.values() for e in s["entries"]]
    assert "digital_payments_made_pct" not in all_ids


def test_briefing_themes_non_real_cited_by_validated_still_not_presented() -> None:
    # Defensive: even if a non-real row's identity reached the cited set, the
    # real-evidence guard keeps it out of the presentation.
    synthetic = obs(
        indicator_id="internet_users_pct",
        period="2025-01-01",
        value=90.0,
        evidence_label="synthetic",
        quality_grade="ungraded",
    )
    claims = [level_claim(synthetic)]  # validated, but the row is non-real
    sections = _sections_by_theme(briefing_themes([synthetic], claims, INDICATOR_BY_ID))
    assert sections["digital"]["entries"] == []


def test_briefing_themes_unknown_indicator_goes_to_other() -> None:
    mystery = obs(
        indicator_id="mystery_series",
        period="2025-01-01",
        value=7.0,
        unit="percent",
        source=dict(WB_GDP),
    )
    meta = {**INDICATOR_BY_ID, "mystery_series": {"name": "Mystery series"}}
    sections = _sections_by_theme(
        briefing_themes([mystery], [level_claim(mystery)], meta)
    )
    entry = sections["other"]["entries"][0]
    assert entry["indicator_id"] == "mystery_series"
    assert entry["title"] == "Mystery series"
    assert sections["other"]["empty_reason"] is None


def test_briefing_themes_empty_themes_have_empty_reason_and_order() -> None:
    gdp_prior, gdp_current = gdp_pair()
    claims = [level_claim(gdp_current), change_claim(gdp_prior, gdp_current)]
    sections = briefing_themes([gdp_prior, gdp_current], claims, INDICATOR_BY_ID)
    assert [s["theme"] for s in sections] == list(BRIEFING_THEMES)
    by_theme = _sections_by_theme(sections)
    assert by_theme["growth"]["entries"]
    assert by_theme["growth"]["empty_reason"] is None
    for theme in BRIEFING_THEMES:
        if theme == "growth":
            continue
        assert by_theme[theme]["entries"] == []
        assert by_theme[theme]["empty_reason"] == (
            f"No validated {THEME_LABELS[theme]} observations in this briefing."
        )


def test_briefing_themes_entries_sorted_by_indicator() -> None:
    unemp_prior, unemp_current = unemp_pair()
    neet = obs(
        indicator_id="neet_rate",
        period="2025-01-01",
        value=12.0,
        unit="percent",
        source=dict(WB_NEET),
    )
    claims = [
        level_claim(unemp_current),
        change_claim(unemp_prior, unemp_current),
        level_claim(neet),
    ]
    sections = _sections_by_theme(
        briefing_themes([unemp_prior, unemp_current, neet], claims, INDICATOR_BY_ID)
    )
    ids = [e["indicator_id"] for e in sections["labour"]["entries"]]
    assert ids == sorted(ids) == ["neet_rate", "unemployment_rate"]


def test_briefing_themes_empty_inputs_safe() -> None:
    sections = briefing_themes([], [], {})
    assert [s["theme"] for s in sections] == list(BRIEFING_THEMES)
    assert all(s["entries"] == [] for s in sections)
    assert all(s["empty_reason"] for s in sections)


def test_briefing_themes_rejected_claim_observation_not_presented() -> None:
    gdp_prior, gdp_current = gdp_pair()
    # Only a REJECTED claim cites gdp -> nothing presented.
    claims = [level_claim(gdp_current, validated=False)]
    sections = _sections_by_theme(
        briefing_themes([gdp_prior, gdp_current], claims, INDICATOR_BY_ID)
    )
    assert sections["growth"]["entries"] == []


# --- briefing_summary -----------------------------------------------------------


def _summary_fixture() -> tuple[list[dict], list[dict]]:
    gdp_prior, gdp_current = gdp_pair()
    unemp_prior, unemp_current = unemp_pair()
    neet_null = obs(
        indicator_id="neet_rate",
        period="2025-01-01",
        value=None,
        unit="percent",
        source=dict(WB_NEET),
        missing_reason="series_gap",
    )
    observations = [gdp_prior, gdp_current, unemp_prior, unemp_current, neet_null]
    claims = [
        level_claim(gdp_current),
        change_claim(gdp_prior, gdp_current),
        level_claim(unemp_current),
        change_claim(unemp_prior, unemp_current),
        availability_claim(neet_null),
        level_claim(gdp_current, validated=False),  # one rejected
    ]
    sections = briefing_themes(observations, claims, INDICATOR_BY_ID)
    return sections, claims


def test_briefing_summary_passes_check_prose() -> None:
    sections, claims = _summary_fixture()
    assert check_prose(briefing_summary(sections, claims)) == []


def test_briefing_summary_has_no_leading_preamble() -> None:
    sections, claims = _summary_fixture()
    lead = briefing_summary(sections, claims)
    assert not lead.startswith(SUMMARY_PREAMBLE)
    assert SUMMARY_PREAMBLE not in lead


def test_briefing_summary_counts_coverage_themes() -> None:
    sections, claims = _summary_fixture()
    lead = briefing_summary(sections, claims)
    # 2 valued entries (gdp, unemployment), 1 missing (neet), 1 rejected claim.
    assert "value statements** 2" in lead
    assert "recorded missing** 1" in lead
    assert "rejected claims** 1" in lead
    assert "USA" in lead
    assert "3 indicators" in lead
    assert "Growth (1)" in lead
    assert "Labour (2)" in lead


def test_briefing_summary_empty_inputs_safe() -> None:
    lead = briefing_summary([], [])
    assert check_prose(lead) == []
    assert "0" in lead
    empty_sections = briefing_themes([], [], {})
    lead2 = briefing_summary(empty_sections, [])
    assert check_prose(lead2) == []
    assert "none" in lead2


def test_briefing_summary_composed_has_exactly_one_preamble() -> None:
    sections, claims = _summary_fixture()
    composed = briefing_text_summary(sections, briefing_summary(sections, claims))
    assert composed.splitlines()[0] == SUMMARY_PREAMBLE
    assert composed.count(SUMMARY_PREAMBLE) == 1
    assert check_prose(composed) == []


# --- conflicting_signals --------------------------------------------------------


def _conflict_obs_claims(unemp_up: bool = True) -> tuple[list[dict], list[dict]]:
    gdp_prior, gdp_current = gdp_pair()
    unemp_prior, unemp_current = unemp_pair(up=unemp_up)
    observations = [gdp_prior, gdp_current, unemp_prior, unemp_current]
    claims = [
        change_claim(gdp_prior, gdp_current),
        change_claim(unemp_prior, unemp_current),
    ]
    return observations, claims


def test_conflicting_same_direction_aligned() -> None:
    observations, claims = _conflict_obs_claims(unemp_up=True)
    rows = conflicting_signals(observations, claims, INDICATOR_BY_ID)
    assert len(rows) == 1
    row = rows[0]
    assert row["status"] == "aligned"
    assert row["direction_a"] == "up" and row["direction_b"] == "up"
    assert row["period"] == "2025-01-01"
    assert row["prior_period"] == "2024-01-01"
    assert check_prose(row["note"]) == []
    assert "align" in row["note"]


def test_conflicting_opposite_direction_divergent() -> None:
    observations, claims = _conflict_obs_claims(unemp_up=False)
    rows = conflicting_signals(observations, claims, INDICATOR_BY_ID)
    assert len(rows) == 1
    row = rows[0]
    assert row["status"] == "divergent"
    assert {row["direction_a"], row["direction_b"]} == {"up", "down"}
    assert check_prose(row["note"]) == []
    assert "diverge" in row["note"]


def test_conflicting_row_shape() -> None:
    observations, claims = _conflict_obs_claims()
    row = conflicting_signals(observations, claims, INDICATOR_BY_ID)[0]
    assert set(row) == {
        "indicator_a",
        "indicator_b",
        "label_a",
        "label_b",
        "period",
        "prior_period",
        "direction_a",
        "direction_b",
        "status",
        "note",
    }
    assert row["indicator_a"] == "gdp_real_growth"
    assert row["indicator_b"] == "unemployment_rate"
    assert row["label_a"] == "Real GDP growth"
    assert row["label_b"] == "Unemployment rate"


def test_conflicting_monthly_vs_annual_no_compatible_window() -> None:
    gdp_prior, gdp_current = gdp_pair()
    policy_prior = obs(
        indicator_id="policy_rate",
        period="2025-12-01",
        value=3.5,
        unit="percent_per_annum",
        frequency="monthly",
        source=dict(FRED_POLICY),
    )
    policy_current = obs(
        indicator_id="policy_rate",
        period="2026-01-01",
        value=3.6,
        unit="percent_per_annum",
        frequency="monthly",
        source=dict(FRED_POLICY),
    )
    observations = [gdp_prior, gdp_current, policy_prior, policy_current]
    claims = [
        change_claim(gdp_prior, gdp_current),
        change_claim(policy_prior, policy_current),
    ]
    rows = conflicting_signals(observations, claims, INDICATOR_BY_ID)
    assert len(rows) == 1
    assert rows[0]["status"] == "no_compatible_window"
    assert rows[0]["period"] is None and rows[0]["prior_period"] is None
    assert check_prose(rows[0]["note"]) == []
    assert "not compared" in rows[0]["note"]


def test_conflicting_misaligned_periods_no_compatible_window() -> None:
    gdp_prior, gdp_current = gdp_pair()  # window 2024 -> 2025
    unemp_prior = obs(
        indicator_id="unemployment_rate",
        period="2023-01-01",
        value=3.5,
        unit="percent",
        source=dict(WB_UNEMP),
    )
    unemp_current = obs(
        indicator_id="unemployment_rate",
        period="2024-01-01",
        value=3.9,
        unit="percent",
        source=dict(WB_UNEMP),
    )
    observations = [gdp_prior, gdp_current, unemp_prior, unemp_current]
    claims = [
        change_claim(gdp_prior, gdp_current),
        change_claim(unemp_prior, unemp_current),
    ]
    rows = conflicting_signals(observations, claims, INDICATOR_BY_ID)
    assert len(rows) == 1
    assert rows[0]["status"] == "no_compatible_window"
    assert check_prose(rows[0]["note"]) == []


def test_conflicting_insufficient_one_claim() -> None:
    gdp_prior, gdp_current = gdp_pair()
    rows = conflicting_signals(
        [gdp_prior, gdp_current],
        [change_claim(gdp_prior, gdp_current)],
        INDICATOR_BY_ID,
    )
    assert len(rows) == 1
    assert rows[0]["status"] == "insufficient"
    assert rows[0]["indicator_a"] is None and rows[0]["indicator_b"] is None
    assert check_prose(rows[0]["note"]) == []


def test_conflicting_insufficient_zero_claims() -> None:
    rows = conflicting_signals([], [], INDICATOR_BY_ID)
    assert len(rows) == 1
    assert rows[0]["status"] == "insufficient"


def test_conflicting_empty_when_no_cross_indicator_pair() -> None:
    # Two resolved change claims for the SAME indicator -> no cross-indicator pair.
    a = obs(period="2023-01-01", value=1.0)
    b = obs(period="2024-01-01", value=2.1)
    c = obs(period="2025-01-01", value=2.4)
    claims = [change_claim(a, b), change_claim(b, c)]
    rows = conflicting_signals([a, b, c], claims, INDICATOR_BY_ID)
    assert rows == []


def test_conflicting_rejected_change_claims_not_counted() -> None:
    gdp_prior, gdp_current = gdp_pair()
    unemp_prior, unemp_current = unemp_pair()
    observations = [gdp_prior, gdp_current, unemp_prior, unemp_current]
    claims = [
        change_claim(gdp_prior, gdp_current),
        change_claim(unemp_prior, unemp_current, validated=False),  # rejected
    ]
    rows = conflicting_signals(observations, claims, INDICATOR_BY_ID)
    assert len(rows) == 1
    assert rows[0]["status"] == "insufficient"  # only 1 validated change claim


def test_conflicting_deterministic_sorted_order() -> None:
    gdp_prior, gdp_current = gdp_pair()
    unemp_prior, unemp_current = unemp_pair()
    cpi_prior = obs(
        indicator_id="cpi_inflation",
        period="2024-01-01",
        value=2.0,
        source=dict(WB_CPI),
    )
    cpi_current = obs(
        indicator_id="cpi_inflation",
        period="2025-01-01",
        value=2.5,
        source=dict(WB_CPI),
    )
    observations = [
        gdp_prior,
        gdp_current,
        unemp_prior,
        unemp_current,
        cpi_prior,
        cpi_current,
    ]
    claims = [
        change_claim(gdp_prior, gdp_current),
        change_claim(unemp_prior, unemp_current),
        change_claim(cpi_prior, cpi_current),
    ]
    rows = conflicting_signals(observations, claims, INDICATOR_BY_ID)
    pairs = [(r["indicator_a"], r["indicator_b"]) for r in rows]
    assert pairs == sorted(pairs)
    assert pairs == [
        ("cpi_inflation", "gdp_real_growth"),
        ("cpi_inflation", "unemployment_rate"),
        ("gdp_real_growth", "unemployment_rate"),
    ]
    assert all(check_prose(r["note"]) == [] for r in rows)


# --- methodology_rows -----------------------------------------------------------


def test_methodology_validated_and_rejected_rows() -> None:
    gdp_prior, gdp_current = gdp_pair()
    rejected = level_claim(gdp_current, validated=False)
    claims = [change_claim(gdp_prior, gdp_current), rejected]
    rows = methodology_rows(claims, [gdp_prior, gdp_current])
    assert len(rows) == 2
    assert rows[0]["validated"] is True
    assert rows[0]["rejection_reason"] is None
    assert rows[1]["validated"] is False
    assert rows[1]["rejection_reason"] == (
        "rejected during validation (reason recorded in the run audit)"
    )


def test_methodology_rejected_reason_never_invented() -> None:
    gdp_prior, gdp_current = gdp_pair()
    rejected = level_claim(gdp_current, validated=False)
    row = methodology_rows([rejected], [gdp_prior, gdp_current])[0]
    # The wire has no reason field: never a specific invented reason.
    assert row["rejection_reason"] == (
        "rejected during validation (reason recorded in the run audit)"
    )
    for specific in ("value_mismatch", "fact_not_found", "citation_mismatch"):
        assert specific not in row["rejection_reason"]


def test_methodology_calculation_for_change_claim() -> None:
    gdp_prior, gdp_current = gdp_pair()
    row = methodology_rows(
        [change_claim(gdp_prior, gdp_current)], [gdp_prior, gdp_current]
    )[0]
    assert row["calculation"] == "+0.3 pp = 2.4 - 2.1"


def test_methodology_endpoint_from_last_ref() -> None:
    gdp_prior, gdp_current = gdp_pair()
    row = methodology_rows(
        [change_claim(gdp_prior, gdp_current)], [gdp_prior, gdp_current]
    )[0]
    assert row["indicator_id"] == "gdp_real_growth"
    assert row["country_iso3"] == "USA"
    assert row["period"] == "2025-01-01"  # current endpoint, not the prior
    assert row["vintage"] == "2026-01-25"
    assert row["source_label"] == "World Bank NY.GDP.MKTP.KD.ZG"


def test_methodology_level_claim_no_calculation() -> None:
    _prior, current = gdp_pair()
    row = methodology_rows([level_claim(current)], [current])[0]
    assert row["calculation"] is None
    assert row["period"] == "2025-01-01"


def test_methodology_change_claim_unmatched_no_calculation() -> None:
    gdp_prior, gdp_current = gdp_pair()
    # Observations do not include the cited endpoints -> no reproduced calculation.
    row = methodology_rows([change_claim(gdp_prior, gdp_current)], [])[0]
    assert row["calculation"] is None
    assert row["period"] == "2025-01-01"  # endpoint still named from the ref


def test_methodology_empty_refs_safe() -> None:
    empty = claim("uncited claim", [], validated=False)
    row = methodology_rows([empty], [])[0]
    assert row["indicator_id"] is None
    assert row["country_iso3"] is None
    assert row["period"] is None
    assert row["vintage"] is None
    assert row["source_label"] is None
    assert row["calculation"] is None
    assert row["rejection_reason"] == (
        "rejected during validation (reason recorded in the run audit)"
    )


def test_methodology_empty_claims() -> None:
    assert methodology_rows([], []) == []


def test_methodology_order_preserved() -> None:
    gdp_prior, gdp_current = gdp_pair()
    c1 = level_claim(gdp_current)
    c2 = change_claim(gdp_prior, gdp_current)
    c3 = level_claim(gdp_current, validated=False)
    rows = methodology_rows([c1, c2, c3], [gdp_prior, gdp_current])
    assert [r["claim_text"] for r in rows] == [
        c1["claim_text"],
        c2["claim_text"],
        c3["claim_text"],
    ]


# --- briefing_preview -----------------------------------------------------------


def _result(
    country: str = "USA",
    validated: int = 2,
    rejected: int = 1,
    status: str = "completed",
) -> dict:
    _prior, current = gdp_pair()
    claims = [level_claim(current) for _ in range(validated)]
    claims += [level_claim(current, validated=False) for _ in range(rejected)]
    return {
        "id": 42,
        "country_iso3": country,
        "status": status,
        "model": "deterministic-template",
        "prompt_version": "s16-v1",
        "claims": claims,
        "prose": "# MacroPulse briefing",
        "used_llm": False,
        "warning": None,
    }


def test_preview_verified_usa_matches() -> None:
    preview = briefing_preview(_result("USA"), "USA")
    assert preview is not None
    assert set(preview) == {
        "country_iso3",
        "status",
        "model",
        "run_id",
        "n_validated",
        "n_rejected",
        "summary_line",
    }
    assert preview["country_iso3"] == "USA"
    assert preview["status"] == "completed"
    assert preview["model"] == "deterministic-template"
    assert preview["run_id"] == 42
    assert preview["n_validated"] == 2
    assert preview["n_rejected"] == 1
    assert check_prose(preview["summary_line"]) == []


def test_preview_bra_overview_none() -> None:
    assert briefing_preview(_result("USA"), "BRA") is None


def test_preview_zero_validated_none() -> None:
    assert briefing_preview(_result("USA", validated=0, rejected=2), "USA") is None


def test_preview_none_result_none() -> None:
    assert briefing_preview(None, "USA") is None


def test_preview_fallback_is_verified() -> None:
    preview = briefing_preview(_result("USA", status="fallback"), "USA")
    assert preview is not None
    assert preview["status"] == "fallback"
    assert preview["n_validated"] == 2


def test_preview_empty_claims_none() -> None:
    result = _result("USA")
    result["claims"] = []
    assert briefing_preview(result, "USA") is None


# --- briefing_fingerprint / briefing_is_stale -----------------------------------


def test_fingerprint_latest_default() -> None:
    assert briefing_fingerprint("USA", None, "s03-v1") == "USA|latest|s03-v1"


def test_fingerprint_explicit_as_of() -> None:
    assert briefing_fingerprint("USA", "2026-01-01", "s03-v1") == (
        "USA|2026-01-01|s03-v1"
    )


def test_is_stale_stamped_usa_not_stale() -> None:
    fp = briefing_fingerprint("USA", None, "s03-v1")
    result = {"context_fingerprint": fp}
    assert briefing_is_stale(result, fp) is False


def test_is_stale_country_change() -> None:
    result = {"context_fingerprint": "USA|latest|s03-v1"}
    assert (
        briefing_is_stale(result, briefing_fingerprint("BRA", None, "s03-v1")) is True
    )


def test_is_stale_as_of_change() -> None:
    result = {"context_fingerprint": "USA|latest|s03-v1"}
    assert (
        briefing_is_stale(result, briefing_fingerprint("USA", "2026-01-01", "s03-v1"))
        is True
    )


def test_is_stale_data_version_change() -> None:
    result = {"context_fingerprint": "USA|latest|s03-v1"}
    assert (
        briefing_is_stale(result, briefing_fingerprint("USA", None, "s03-v2")) is True
    )


def test_is_stale_none_result_not_stale() -> None:
    assert briefing_is_stale(None, "USA|latest|s03-v1") is False


def test_is_stale_missing_fingerprint_is_stale() -> None:
    assert briefing_is_stale({}, "USA|latest|s03-v1") is True


# --- display rounding parity (the served value matches the entry) ---------------


def test_entry_value_display_matches_prose_display_value() -> None:
    _prior, current = gdp_pair()
    current["value"] = 2.123456789
    sections = _sections_by_theme(
        briefing_themes([current], [level_claim(current)], INDICATOR_BY_ID)
    )
    entry = sections["growth"]["entries"][0]
    assert entry["value_display"] == display_value(2.123456789) == "2.12"
