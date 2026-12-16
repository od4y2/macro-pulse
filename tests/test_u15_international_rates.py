"""Tests for the source-verified BIS rate definitions registry (unit U15).

Pure view-layer tests: no network, no DB, no clock. Expectations are
independent literals transcribed from the live BIS attributes fetched by
scripts/u15_bis_probe.py on 2026-12-16 (evidence/U15/rates-definitions.md),
never derived from the module under test.
"""

from __future__ import annotations

import copy
import inspect

import macropulse.views.international_rates as ir
from macropulse.connectors.bis import ISO3_TO_REF_AREA
from macropulse.scope import COUNTRIES
from macropulse.views.international_rates import (
    CONVENTIONS,
    EURO_AREA_DEFINITION,
    RATE_DEFINITIONS,
    REQUIRED_FIELDS,
    convention_groups,
    convention_label,
    convention_warning,
    definition_note,
    definition_notes,
    rate_coverage_rows,
    source_verified_countries,
    validate_rate_definitions,
)

PANEL = tuple(c.iso3 for c in COUNTRIES)
NAMES = {c.iso3: c.name for c in COUNTRIES}


def _obs(country: str, period: str, value: float | None) -> dict:
    return {
        "country_iso3": country,
        "period": period,
        "value": value,
        "missing_reason": None if value is not None else "bis_missing_value",
    }


# --- registry shape + source verification --------------------------------------


def test_registry_covers_exactly_the_panel() -> None:
    assert set(RATE_DEFINITIONS) == set(PANEL)
    assert len(RATE_DEFINITIONS) == 10


def test_validate_rate_definitions_has_no_problems() -> None:
    assert validate_rate_definitions() == []


def test_all_ten_economies_source_verified_complete() -> None:
    assert source_verified_countries() == PANEL
    for iso3 in PANEL:
        d = RATE_DEFINITIONS[iso3]
        assert d["source_verified"] is True
        for f in REQUIRED_FIELDS:
            assert isinstance(d[f], str) and d[f].strip(), (iso3, f)
        assert d["bis_attributes"]["COMPILATION"]
        assert d["bis_attributes"]["TITLE"]
        assert d["bis_attributes"]["SOURCE_REF"]
        assert d["provenance"]


def test_at_least_two_non_us_complete_definitions() -> None:
    # Independent completeness recomputation (not the module's helper).
    complete_non_us = [
        iso3
        for iso3 in PANEL
        if iso3 != "USA"
        and RATE_DEFINITIONS[iso3]["source_verified"] is True
        and all(RATE_DEFINITIONS[iso3][f].strip() for f in REQUIRED_FIELDS)
    ]
    assert len(complete_non_us) >= 2
    # Unambiguous target-rate economies pinned from their COMPILATION wording.
    for iso3 in ("BRA", "KOR", "MEX", "JPN"):
        assert "target" in RATE_DEFINITIONS[iso3]["target_or_effective"].lower()


def test_ref_areas_match_the_probe_verified_connector_map() -> None:
    for iso3 in PANEL:
        assert RATE_DEFINITIONS[iso3]["ref_area"] == ISO3_TO_REF_AREA[iso3]
    assert RATE_DEFINITIONS["KOR"]["ref_area"] == "KR"


def test_native_frequency_and_available_frequencies() -> None:
    for iso3 in PANEL:
        assert RATE_DEFINITIONS[iso3]["native_frequency"] == "M"
        assert RATE_DEFINITIONS[iso3]["available_frequencies"] == ("D", "M")


# --- convention distinction (never silently mixed) -------------------------------


def test_convention_labels_are_distinct() -> None:
    assert convention_label("end_of_period") == "Month-end (end of period)"
    assert convention_label("monthly_average") == "Monthly average"
    assert convention_label("end_of_period") != convention_label("monthly_average")
    assert "unclassified" in convention_label("something_else").lower()


def test_every_panel_convention_is_end_of_period_backed_by_title() -> None:
    # Live finding: every panel TITLE says "End of period". Re-derive the
    # convention from the verbatim TITLE independently of the registry field.
    for iso3 in PANEL:
        d = RATE_DEFINITIONS[iso3]
        assert d["convention"] == "end_of_period"
        assert "end of period" in d["bis_attributes"]["TITLE"].lower()
        assert d["convention"] in CONVENTIONS
    assert "monthly_average" in CONVENTIONS  # vocabulary stays closed + complete


def test_convention_warning_fires_on_mixed_selection() -> None:
    synthetic = {
        "AAA": {"convention": "end_of_period"},
        "BBB": {"convention": "monthly_average"},
    }
    warning = convention_warning(["AAA", "BBB"], definitions=synthetic)
    assert warning is not None
    assert "Month-end (end of period)" in warning
    assert "Monthly average" in warning
    assert "AAA" in warning and "BBB" in warning
    assert "never the same" in warning


def test_convention_warning_silent_only_for_one_stated_convention() -> None:
    assert convention_warning(list(PANEL)) is None  # all end_of_period (live)
    synthetic = {"AAA": {"convention": "monthly_average"}}
    assert convention_warning(["AAA"], definitions=synthetic) is None
    # Unestablished conventions must surface, never pass silently.
    assert convention_warning(["CCC"], definitions={}) is not None
    unclassified = {"AAA": {"convention": "unclassified"}}
    assert convention_warning(["AAA"], definitions=unclassified) is not None
    assert convention_warning([]) is None


def test_convention_groups_keep_order_and_isolate_unknowns() -> None:
    groups = convention_groups(["USA", "CHN", "ZZZ"])
    assert groups == {"end_of_period": ["USA", "CHN"], "unverified": ["ZZZ"]}


# --- DEU jurisdiction: euro area (ECB), never spliced -----------------------------


def test_deu_jurisdiction_labels_euro_area_ecb() -> None:
    deu = RATE_DEFINITIONS["DEU"]
    jur = deu["jurisdiction"].lower()
    assert "euro area" in jur and "ecb" in jur and "1999" in jur
    assert "bundesbank" in jur
    assert deu["ref_area"] == "DE"
    assert "European Central Bank" in deu["central_bank"]
    assert "Deutsche Bundesbank" in deu["central_bank"]


def test_deu_discontinuation_is_verbatim_and_gap_recorded() -> None:
    deu = RATE_DEFINITIONS["DEU"]
    assert deu["bis_attributes"]["COMPILATION"] == (
        "From 1 Jan 1999 onwards: the series is discontinued as Germany joined "
        "the euro area; from 1 Jan 1985 to 31 Dec 1998: repo rate; from 1 Jan "
        "1979 to 31 Dec 1984: Lombard rate; prior to 31 Dec 1978: discount rate."
    )
    assert deu["source_coverage"]["last_period"] == "1998-12"
    assert deu["source_coverage"]["first_period"] == "1948-07"
    assert deu["source_coverage"]["n_obs"] == 606
    assert "1998-12" in deu["gap_reason"]
    assert "never spliced" in deu["gap_reason"].lower()
    assert "DISCONTINUED" in deu["instrument"]


def test_euro_area_reference_definition() -> None:
    xa = EURO_AREA_DEFINITION
    assert xa["ref_area"] == "XM"
    assert xa["central_bank"] == "European Central Bank"
    assert xa["convention"] == "end_of_period"
    assert xa["source_coverage"]["first_period"] == "1999-01"
    assert xa["source_coverage"]["last_period"] == "2026-11"
    assert xa["source_coverage"]["n_obs"] == 335
    assert "deposit facility rate" in xa["instrument"]
    assert "main refinancing operations" in xa["instrument"]
    assert "2024-09-18" in xa["breaks"]
    assert xa["bis_attributes"]["COMPILATION"].startswith(
        "From 18 Sep 2024 onwards: official central bank steering rate is the "
        "deposit facility rate, fixed rate;"
    )


def test_deu_note_documents_euro_area_without_splicing() -> None:
    note = definition_note("DEU")
    assert "euro area" in note.lower()
    assert "NEVER spliced" in note
    assert "deposit facility rate" in note  # XM reference surfaced, not merged
    assert "Coverage gap:" in note
    assert "Verbatim BIS COMPILATION:" in note


# --- USA: target mid-point, never the FEDFUNDS effective rate ---------------------


def test_us_compilation_verbatim_and_distinct_from_fedfunds() -> None:
    usa = RATE_DEFINITIONS["USA"]
    assert usa["bis_attributes"]["COMPILATION"] == (
        "From 19 Dec 1985 onwards: mid-point of the Federal Reserve target "
        "rate; from 1 Jul 1954 to 18 Dec 1985: US Fed Funds effective rate."
    )
    assert "mid-point" in usa["instrument"].lower()
    assert "target" in usa["target_or_effective"]
    assert "effective" in usa["target_or_effective"]
    assert "1985-12-19" in usa["breaks"]
    note = definition_note("USA")
    assert "never interchangeable" in note
    assert "FEDFUNDS" in note


def test_verbatim_attribute_quirks_preserved() -> None:
    # TITLE leading space, India's 'oank rate' [sic], China's double space,
    # Korea's BIS name - transcription fidelity, never cleaned up silently.
    assert RATE_DEFINITIONS["USA"]["bis_attributes"]["TITLE"] == (
        " Central bank policy rates - United States - Monthly - End of period"
    )
    assert "oank rate" in RATE_DEFINITIONS["IND"]["bis_attributes"]["COMPILATION"]
    assert (
        "Loan Prime Rate  (1 year)"
        in RATE_DEFINITIONS["CHN"]["bis_attributes"]["COMPILATION"]
    )
    assert "Korea" in RATE_DEFINITIONS["KOR"]["bis_attributes"]["TITLE"]
    assert RATE_DEFINITIONS["USA"]["bis_attributes"]["UNIT_MEASURE"] == ""
    assert RATE_DEFINITIONS["USA"]["bis_attributes"]["DECIMALS_ID"] == "4"


def test_verified_source_spans_pinned() -> None:
    # Independent expectations from the live probe (2026-12-16 snapshot).
    expected = {
        "USA": ("1954-07", "2026-11", 869),
        "CHN": ("1996-01", "2026-11", 371),
        "JPN": ("1946-01", "2026-11", 855),
        "DEU": ("1948-07", "1998-12", 606),
        "GBR": ("1946-01", "2026-11", 971),
        "IND": ("1946-01", "2026-09", 969),
        "BRA": ("1986-06", "2026-11", 486),
        "KOR": ("1999-05", "2026-11", 331),
        "ZAF": ("1980-12", "2026-11", 552),
        "MEX": ("1998-11", "2026-11", 337),
    }
    for iso3, (first, last, n) in expected.items():
        cov = RATE_DEFINITIONS[iso3]["source_coverage"]
        assert (cov["first_period"], cov["last_period"], cov["n_obs"]) == (
            first,
            last,
            n,
        )
        assert cov["n_missing"] == 0
        assert cov["as_of"] == "2026-12-16"
    assert "2026-09" in RATE_DEFINITIONS["IND"]["gap_reason"]


# --- coverage rows -----------------------------------------------------------------


def test_coverage_rows_registry_only() -> None:
    rows = rate_coverage_rows()
    assert [r["country_iso3"] for r in rows] == list(PANEL)
    usa = rows[0]
    assert usa["country_name"] == "United States"
    assert usa["ref_area"] == "US"
    assert usa["convention"] == "end_of_period"
    assert usa["convention_label"] == "Month-end (end of period)"
    assert usa["source_verified"] is True
    assert usa["served_coverage"] is False
    assert usa["n_observed"] is None
    assert usa["gap_reason"] is None
    assert usa["source_first_period"] == "1954-07"
    deu = next(r for r in rows if r["country_iso3"] == "DEU")
    assert "1998-12" in deu["gap_reason"]
    assert "euro area" in deu["jurisdiction"].lower()


def test_coverage_rows_with_served_observations() -> None:
    observations = [
        _obs("USA", "2024-01-01", 5.375),
        _obs("USA", "2024-02-01", None),
        _obs("USA", "2024-03-01", 5.375),
        _obs("CHN", "2024-01-01", 3.45),
        _obs("ZZZ", "2024-01-01", 1.0),  # outside the selection: ignored
    ]
    before = copy.deepcopy(observations)
    rows = rate_coverage_rows(observations, country_order=["USA", "CHN", "JPN", "DEU"])
    assert observations == before  # input never mutated
    assert [r["country_iso3"] for r in rows] == ["USA", "CHN", "JPN", "DEU"]
    usa, chn, jpn, deu = rows
    assert usa["served_coverage"] is True
    assert usa["n_observed"] == 2
    assert usa["n_missing"] == 1
    assert usa["first_period"] == "2024-01-01"
    assert usa["last_period"] == "2024-03-01"
    assert usa["gap_reason"] is None
    assert chn["n_observed"] == 1
    assert jpn["n_observed"] is None
    assert jpn["gap_reason"] == "no observations served for this economy"
    # Registry gap and served gap merge honestly for DEU.
    assert "1998-12" in deu["gap_reason"]
    assert "no observations served" in deu["gap_reason"]


def test_coverage_rows_empty_observations_is_a_measurement() -> None:
    rows = rate_coverage_rows([], country_order=["USA"])
    assert rows[0]["served_coverage"] is True
    assert rows[0]["gap_reason"] == "no observations served for this economy"


def test_coverage_rows_unknown_economy_never_dropped() -> None:
    rows = rate_coverage_rows(country_order=["USA", "XYZ"])
    assert len(rows) == 2
    xyz = rows[1]
    assert xyz["source_verified"] is False
    assert xyz["gap_reason"] == "no source-verified BIS definition for XYZ"
    assert xyz["convention"] == "unverified"


# --- definition notes ---------------------------------------------------------------


def test_definition_notes_cover_panel_with_citations() -> None:
    notes = definition_notes()
    assert [n["country_iso3"] for n in notes] == list(PANEL)
    for n in notes:
        assert n["source_verified"] is True
        assert n["convention_label"] == "Month-end (end of period)"
        assert "BIS WS_CBPOL" in n["note"]
        assert NAMES[n["country_iso3"]] in n["note"]
        assert "Verbatim BIS COMPILATION:" in n["note"]
        assert "Instrument:" in n["note"]
        assert "Jurisdiction:" in n["note"]
        assert "Breaks:" in n["note"]
        assert "Source:" in n["note"]


def test_definition_note_unknown_is_honest() -> None:
    note = definition_note("XYZ")
    assert "No source-verified" in note
    assert "never guessed" in note
    rows = definition_notes(["XYZ"])
    assert rows[0]["source_verified"] is False


def test_definition_notes_respect_custom_order() -> None:
    notes = definition_notes(["MEX", "USA"])
    assert [n["country_iso3"] for n in notes] == ["MEX", "USA"]


# --- purity ----------------------------------------------------------------------------


def test_helpers_never_mutate_the_registry_or_inputs() -> None:
    registry_before = copy.deepcopy(RATE_DEFINITIONS)
    euro_before = copy.deepcopy(EURO_AREA_DEFINITION)
    observations = [_obs("USA", "2024-01-01", 5.375), _obs("DEU", "1998-12-01", 3.0)]
    obs_before = copy.deepcopy(observations)
    order = ["USA", "DEU", "ZZZ"]
    order_before = list(order)

    rate_coverage_rows(observations, country_order=order)
    rate_coverage_rows()
    definition_notes(order)
    definition_note("DEU")
    convention_groups(order)
    convention_warning(order)
    convention_warning(
        ["USA", "DEU"], definitions={"USA": {"convention": "monthly_average"}}
    )
    source_verified_countries()
    validate_rate_definitions()

    assert RATE_DEFINITIONS == registry_before
    assert EURO_AREA_DEFINITION == euro_before
    assert observations == obs_before
    assert order == order_before


def test_module_is_pure_no_io_no_clock_no_ui() -> None:
    source = inspect.getsource(ir)
    for banned in (
        "import streamlit",
        "import plotly",
        "import httpx",
        "datetime.now",
        "open(",
        "requests.",
    ):
        assert banned not in source, banned
