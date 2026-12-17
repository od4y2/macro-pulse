"""U15 GDP-level (constant LCU) tests: coverage table, legend note, CSV.

All inputs are ISOLATED SYNTHETIC fixtures (evidence_label="synthetic",
never presented as observed). Every expectation is independently
calculated from the fixture's shape (statistics skill), never read back
from the code under test. The real-data-shaped pin mirrors the REAL
World Bank NY.GDP.MKTP.KN values fetched read-only by
scripts/u15_gdp_probe.py on 2026-12-16 (evidence/U15/gdp-coverage.md):
the USA/CHN base-1960 values and the hand-computed indexed values at
1970/2000/2025 (cross-checked against exact rational AND 50-digit
Decimal arithmetic, independently of the indexing engine). The fixture
rows stay evidence_label="synthetic" while the pinned numbers are
real-shaped.

Layers covered:
- gdp_level_coverage_rows: observed spans/counts, missing years with
  reasons, no_record grid gaps (the two missing kinds stay distinct),
  rowless selected countries, max-vintage duplicate resolution,
  country_order, catalog-anchored source code/unit, all 10 economies;
- GDP_RELATIVE_GROWTH_NOTE: exact pinned text - RELATIVE GROWTH from a
  COMMON base (= 100), DIFFERENT national currencies MUST NOT be
  compared as economy size, constant-price reference year vs index base
  year, missing never zero-filled;
- gdp_indexed_sample_csv: exact header, row order, base columns, missing
  naming (mirrors tests/test_indexing.py export tests), identity with
  indexed_export_csv(..., "gdp_real_level"), ineligible bases raise
  ValueError via the engine (zero/negative/missing/unavailable years),
  switching countries, the real-shaped USA/CHN pin (both == 100.0
  EXACTLY at the common base);
- purity: no streamlit/plotly import, no input mutation, reproducibility,
  input-order independence, exact public signatures.
"""

from __future__ import annotations

import copy
import csv
import inspect
import io

import pytest

import macropulse.views.gdp_levels as gdp_levels_mod
from macropulse.analysis.vintage import VintageConflictError
from macropulse.catalog import CATALOG
from macropulse.scope import COUNTRIES
from macropulse.views.gdp_levels import (
    GDP_INDICATOR_ID,
    GDP_RELATIVE_GROWTH_NOTE,
    GDP_SOURCE_CODE,
    GDP_UNIT,
    gdp_indexed_sample_csv,
    gdp_level_coverage_rows,
)
from macropulse.views.indexing import (
    INDEX_ELIGIBLE,
    INDEX_EXCLUSIONS,
    base_values,
    eligible_common_bases,
    indexed_export_csv,
    indexed_series,
)

# Registration order (the served /countries panel), from the locked scope.
PANEL = [c.iso3 for c in COUNTRIES]
BASE = "1960-01-01"
VINTAGE = "2026-12-16"

# Real-data pins (evidence/U15/gdp-coverage.md, probe run 2026-12-16):
# USA/CHN constant-LCU GDP at the earliest eligible COMMON base year 1960
# and three later common years. The indexed expectations were hand-computed
# as 100 * GDP(t) / GDP(base) INDEPENDENTLY of the engine (exact Fraction
# cross-check, max relative difference 0.0; 50-digit Decimal cross-check).
REAL_BASE_PERIOD = "1960-01-01"
REAL_BASE = {"USA": 3715459348000.0, "CHN": 1116839236334.34}
REAL_RAW = {
    "USA": {
        1960: 3715459348000.0,
        1970: 5602275212000.0,
        2000: 14854034675000.0,
        2025: 25146527796000.0,
    },
    "CHN": {
        1960: 1116839236334.34,
        1970: 1630987830630.96,
        2000: 19593804064500.0,
        2025: 134568798262700.0,
    },
}
REAL_INDEXED = {
    "USA": {
        1970: 150.7828423695621,
        2000: 399.7899932075909,
        2025: 676.808045539138,
    },
    "CHN": {
        1970: 146.03604328803354,
        2000: 1754.3978960490554,
        2025: 12049.075093777876,
    },
}
# The REAL full-history common-year count (probe: both 66/66 non-null
# 1960-2025); the contract requires >= 10. The synthetic pin fixture below
# serves only the four pinned years - this constant is the evidenced fact.
REAL_COMMON_YEARS = 66
MIN_COMMON_YEARS = 10

CSV_HEADER = (
    "indicator_id,country_iso3,period,raw_value,indexed_value,base_period,"
    "base_value,unit,missing_reason,vintage,evidence_label,quality_grade"
)


def obs(**overrides: object) -> dict:
    """One synthetic observation shaped like the service's ObservationOut."""
    base: dict[str, object] = {
        "indicator_id": "gdp_real_level",
        "country_iso3": "USA",
        "period": "1960-01-01",
        "value": 100.0,
        "unit": "constant_local_currency",
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": {
            "system": "world_bank",
            "code": "NY.GDP.MKTP.KN",
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        # Snapshot semantics (S06): release_time is the retrieval proxy -
        # never a claimed official release. Synthetic here regardless.
        "release_time": "2026-12-16T00:00:00Z",
        "retrieval_time": "2026-12-16T00:00:00Z",
        "vintage": VINTAGE,
        "evidence_label": "synthetic",
        "quality_grade": "ungraded",
        "missing_reason": None,
    }
    base.update(overrides)
    return base


def null_row(country: str, year: int, reason: str | None = "wb_missing_value") -> dict:
    return obs(
        country_iso3=country,
        period=f"{year}-01-01",
        value=None,
        missing_reason=reason,
    )


def coverage_fixture() -> list[dict]:
    """USA/CHN dense-with-gaps + a rowless selected country (BRA).

    USA: observed 1960/1961/1963, NULL 1962. CHN: observed
    1960/1962/1963/1964, NULL 1961. ZAF 1965 is OUTSIDE the order and
    must not extend the grid. The union grid of the SELECTED countries
    is therefore 1960-1964 (5 periods), independently derived.
    """
    return [
        obs(country_iso3="USA", period="1960-01-01", value=100.0),
        obs(country_iso3="USA", period="1961-01-01", value=110.0),
        null_row("USA", 1962),
        obs(country_iso3="USA", period="1963-01-01", value=130.0),
        obs(country_iso3="CHN", period="1960-01-01", value=50.0),
        null_row("CHN", 1961),
        obs(country_iso3="CHN", period="1962-01-01", value=60.0),
        obs(country_iso3="CHN", period="1963-01-01", value=65.0),
        obs(country_iso3="CHN", period="1964-01-01", value=70.0),
        obs(country_iso3="ZAF", period="1965-01-01", value=1.0),
    ]


def export_fixture() -> list[dict]:
    """BRA/CHN export shape (mirrors test_indexing.export_fixture).

    BRA: 80.0 at base 1960, NULL 1961, 100.0 in 1963 -> indexed 125.0
    (100 * 100 / 80, exact). CHN: 50.0 at base, 60.0 in 1963 -> 120.0
    (100 * 60 / 50, exact). 1962 is served for NEITHER country.
    """
    return [
        obs(country_iso3="BRA", period="1960-01-01", value=80.0),
        null_row("BRA", 1961),
        obs(country_iso3="BRA", period="1963-01-01", value=100.0),
        obs(country_iso3="CHN", period="1960-01-01", value=50.0),
        obs(country_iso3="CHN", period="1963-01-01", value=60.0),
    ]


def real_pin_rows() -> list[dict]:
    """USA/CHN rows carrying the pinned REAL-shaped values (synthetic label).

    Only the four pinned common years are served; every row stays
    evidence_label="synthetic" - the numbers are real-shaped pins from
    evidence/U15/gdp-coverage.md, never presented as observed here.
    """
    return [
        obs(country_iso3=c, period=f"{y}-01-01", value=REAL_RAW[c][y])
        for c in ("USA", "CHN")
        for y in (1960, 1970, 2000, 2025)
    ]


def parse_csv(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


# --- catalog anchoring + distinct ids ------------------------------------------------


def test_gdp_constants_catalog_anchored_and_ids_distinct() -> None:
    ind = next(i for i in CATALOG if i.indicator_id == GDP_INDICATOR_ID)
    assert GDP_INDICATOR_ID == "gdp_real_level"
    assert GDP_SOURCE_CODE == ind.primary_source.code == "NY.GDP.MKTP.KN"
    assert GDP_UNIT == ind.unit == "constant_local_currency"
    assert ind.primary_source.system == "world_bank"
    assert ind.frequency == "annual"
    assert ind.seasonal_adjustment == "not_seasonally_adjusted"
    assert ind.primary_source.countries is None  # all ten panel economies
    # The level id is INDEX_ELIGIBLE; the growth rate and the US-only pilot
    # stay DISTINCT ids and stay excluded from cross-country indexing.
    assert GDP_INDICATOR_ID in INDEX_ELIGIBLE
    assert GDP_INDICATOR_ID not in INDEX_EXCLUSIONS
    assert "gdp_real_growth" in INDEX_EXCLUSIONS
    assert "gdp_real_level_usa" in INDEX_EXCLUSIONS
    assert len({GDP_INDICATOR_ID, "gdp_real_growth", "gdp_real_level_usa"}) == 3
    assert {"gdp_real_growth", "gdp_real_level_usa"} <= {
        i.indicator_id for i in CATALOG
    }


def test_panel_is_the_ten_locked_economies() -> None:
    assert PANEL == [
        "USA",
        "CHN",
        "JPN",
        "DEU",
        "GBR",
        "IND",
        "BRA",
        "KOR",
        "ZAF",
        "MEX",
    ]


# --- gdp_level_coverage_rows ----------------------------------------------------------


def test_coverage_exact_rows_for_fixture() -> None:
    rows = gdp_level_coverage_rows(coverage_fixture(), ["USA", "CHN", "BRA"])
    assert rows == [
        {
            "country": "USA",
            "source_code": "NY.GDP.MKTP.KN",
            "unit": "constant_local_currency",
            "observed_years": 3,
            "first_observed": "1960-01-01",
            "last_observed": "1963-01-01",
            "served_years": 4,
            "missing_years": [{"period": "1962-01-01", "reason": "wb_missing_value"}],
            "no_record_years": ["1964-01-01"],
        },
        {
            "country": "CHN",
            "source_code": "NY.GDP.MKTP.KN",
            "unit": "constant_local_currency",
            "observed_years": 4,
            "first_observed": "1960-01-01",
            "last_observed": "1964-01-01",
            "served_years": 5,
            "missing_years": [{"period": "1961-01-01", "reason": "wb_missing_value"}],
            "no_record_years": [],
        },
        {
            "country": "BRA",
            "source_code": "NY.GDP.MKTP.KN",
            "unit": "constant_local_currency",
            "observed_years": 0,
            "first_observed": None,
            "last_observed": None,
            "served_years": 0,
            "missing_years": [],
            "no_record_years": [
                "1960-01-01",
                "1961-01-01",
                "1962-01-01",
                "1963-01-01",
                "1964-01-01",
            ],
        },
    ]


def test_coverage_rowless_selected_country_kept_never_dropped() -> None:
    rows = gdp_level_coverage_rows(coverage_fixture(), ["BRA", "USA"])
    assert [r["country"] for r in rows] == ["BRA", "USA"]  # country_order kept
    assert rows[0]["observed_years"] == 0
    assert rows[0]["first_observed"] is None
    assert rows[0]["last_observed"] is None


def test_coverage_ignores_countries_outside_order() -> None:
    # ZAF 1965 is served but ZAF is not selected: no ZAF row, and 1965
    # never extends the no_record grid of the selected countries.
    rows = gdp_level_coverage_rows(coverage_fixture(), ["USA", "CHN"])
    assert [r["country"] for r in rows] == ["USA", "CHN"]
    assert all("1965-01-01" not in r["no_record_years"] for r in rows)
    assert rows[0]["no_record_years"] == ["1964-01-01"]


def test_coverage_missing_without_reason_named_not_blank() -> None:
    rows = coverage_fixture() + [null_row("USA", 1964, reason=None)]
    usa = gdp_level_coverage_rows(rows, ["USA"])[0]
    assert usa["missing_years"] == [
        {"period": "1962-01-01", "reason": "wb_missing_value"},
        {"period": "1964-01-01", "reason": "no reason recorded"},
    ]
    assert usa["no_record_years"] == []  # 1964 now has a (NULL) row
    assert usa["observed_years"] == 3
    assert usa["served_years"] == 5


def test_coverage_duplicate_max_vintage_null_then_observed() -> None:
    older = null_row("USA", 1962) | {"vintage": "2026-12-15"}
    newer = obs(country_iso3="USA", period="1962-01-01", value=120.0)
    for rows in ([older, newer], [newer, older]):
        usa = gdp_level_coverage_rows(rows, ["USA"])[0]
        assert usa["observed_years"] == 1
        assert usa["missing_years"] == []
        assert usa["first_observed"] == usa["last_observed"] == "1962-01-01"


def test_coverage_duplicate_max_vintage_observed_then_null() -> None:
    older = obs(country_iso3="USA", period="1962-01-01", value=120.0) | {
        "vintage": "2026-12-15"
    }
    newer = null_row("USA", 1962)
    for rows in ([older, newer], [newer, older]):
        usa = gdp_level_coverage_rows(rows, ["USA"])[0]
        assert usa["observed_years"] == 0
        assert usa["served_years"] == 1
        assert usa["missing_years"] == [
            {"period": "1962-01-01", "reason": "wb_missing_value"}
        ]
        assert usa["first_observed"] is None


def test_coverage_duplicate_equal_vintage_conflict_rejected() -> None:
    # R04/E4 amendment (declared integration duty): GDP-level coverage resolves
    # through indexing._resolve_latest -> the shared selector. A conflicting
    # same-source equal-vintage duplicate (observed vs missing) is no longer
    # order-dependent first-wins; it is rejected with a named conflict under
    # BOTH input orders (shuffle-invariant). Such duplicates cannot exist in
    # the governed store (uq_observation_identity); this is the defensive path.
    first = obs(period="1960-01-01", value=100.0)
    second = null_row("USA", 1960)
    for rows in ([first, second], [second, first]):
        with pytest.raises(VintageConflictError) as excinfo:
            gdp_level_coverage_rows(rows, ["USA"])
        assert excinfo.value.reason == "conflicting_values"


def test_coverage_all_ten_economies_one_row_each() -> None:
    rows = [
        obs(country_iso3=c, period=f"{y}-01-01", value=100.0 + y)
        for c in PANEL
        for y in (1960, 1961, 1962)
    ]
    coverage = gdp_level_coverage_rows(rows, PANEL)
    assert [r["country"] for r in coverage] == PANEL
    for r in coverage:
        assert r["observed_years"] == 3
        assert r["served_years"] == 3
        assert r["first_observed"] == "1960-01-01"
        assert r["last_observed"] == "1962-01-01"
        assert r["missing_years"] == []
        assert r["no_record_years"] == []
        assert r["source_code"] == GDP_SOURCE_CODE
        assert r["unit"] == GDP_UNIT


def test_coverage_empty_input_and_empty_order() -> None:
    rows = gdp_level_coverage_rows([], ["USA", "CHN"])
    assert [r["country"] for r in rows] == ["USA", "CHN"]
    for r in rows:
        assert r["observed_years"] == 0
        assert r["served_years"] == 0
        assert r["first_observed"] is None
        assert r["last_observed"] is None
        assert r["missing_years"] == []
        assert r["no_record_years"] == []
    assert gdp_level_coverage_rows(coverage_fixture(), []) == []
    assert gdp_level_coverage_rows([], []) == []


def test_coverage_null_only_country_is_no_data_not_zero() -> None:
    rows = [null_row("USA", 1960), null_row("USA", 1961)]
    usa = gdp_level_coverage_rows(rows, ["USA"])[0]
    assert usa["observed_years"] == 0
    assert usa["served_years"] == 2
    assert usa["first_observed"] is None
    assert len(usa["missing_years"]) == 2
    assert usa["no_record_years"] == []


def test_coverage_input_order_independent() -> None:
    rows = coverage_fixture()
    order = ["USA", "CHN", "BRA"]
    assert gdp_level_coverage_rows(list(reversed(rows)), order) == (
        gdp_level_coverage_rows(rows, order)
    )


# --- GDP_RELATIVE_GROWTH_NOTE ----------------------------------------------------------


def test_relative_growth_note_exact_text() -> None:
    assert GDP_RELATIVE_GROWTH_NOTE == (
        "Relative growth, not economy size: each curve is that economy's OWN "
        "real GDP (constant LCU) indexed to 100 at one COMMON base year - "
        "I(t) = 100 × GDP(t) / GDP(base) - so the chart compares relative growth "
        "paths from a shared reference, not levels. Raw constant-LCU levels are "
        "in DIFFERENT national currencies and MUST NOT be compared across "
        "countries as economy size. The constant-price reference year may differ "
        "by economy, but the INDEX base year is common to every selected economy. "
        "Missing years stay missing - never zero-filled."
    )


def test_relative_growth_note_required_content() -> None:
    note = GDP_RELATIVE_GROWTH_NOTE
    assert isinstance(note, str)
    # RELATIVE GROWTH from a COMMON base = 100 (the legend requirement).
    assert "Relative growth" in note
    assert "COMMON base year" in note
    assert "indexed to 100" in note
    assert "I(t) = 100 × GDP(t) / GDP(base)" in note
    # The size-comparison prohibition across different local currencies.
    assert "DIFFERENT national currencies" in note
    assert "MUST NOT be compared across countries as economy size" in note
    # Reference year may differ by economy; the INDEX base year is common.
    assert "constant-price reference year may differ by economy" in note
    assert "INDEX base year is common" in note
    # Missing-data governance.
    assert "never zero-filled" in note


# --- gdp_indexed_sample_csv: header / order / base columns / missing -------------------


def test_csv_header_exact() -> None:
    text = gdp_indexed_sample_csv(export_fixture(), ["BRA", "CHN"], BASE)
    assert text.splitlines()[0] == CSV_HEADER
    assert parse_csv(text)[0] == [
        "indicator_id",
        "country_iso3",
        "period",
        "raw_value",
        "indexed_value",
        "base_period",
        "base_value",
        "unit",
        "missing_reason",
        "vintage",
        "evidence_label",
        "quality_grade",
    ]


def test_csv_rows_exact_order_values_and_provenance() -> None:
    text = gdp_indexed_sample_csv(export_fixture(), ["BRA", "CHN"], BASE)
    rows = parse_csv(text)
    assert len(rows) == 1 + 5  # header + one row per served (country, period)
    assert rows[1:] == [
        [
            "gdp_real_level",
            "BRA",
            "1960-01-01",
            "80.0",
            "100.0",
            "1960-01-01",
            "80.0",
            "constant_local_currency",
            "",
            VINTAGE,
            "synthetic",
            "ungraded",
        ],
        [
            "gdp_real_level",
            "BRA",
            "1961-01-01",
            "missing (wb_missing_value)",
            "missing (wb_missing_value)",
            "1960-01-01",
            "80.0",
            "constant_local_currency",
            "wb_missing_value",
            VINTAGE,
            "synthetic",
            "ungraded",
        ],
        [
            "gdp_real_level",
            "BRA",
            "1963-01-01",
            "100.0",
            "125.0",
            "1960-01-01",
            "80.0",
            "constant_local_currency",
            "",
            VINTAGE,
            "synthetic",
            "ungraded",
        ],
        [
            "gdp_real_level",
            "CHN",
            "1960-01-01",
            "50.0",
            "100.0",
            "1960-01-01",
            "50.0",
            "constant_local_currency",
            "",
            VINTAGE,
            "synthetic",
            "ungraded",
        ],
        [
            "gdp_real_level",
            "CHN",
            "1963-01-01",
            "60.0",
            "120.0",
            "1960-01-01",
            "50.0",
            "constant_local_currency",
            "",
            VINTAGE,
            "synthetic",
            "ungraded",
        ],
    ]


def test_csv_country_order_then_period() -> None:
    text = gdp_indexed_sample_csv(export_fixture(), ["CHN", "BRA"], BASE)
    rows = parse_csv(text)[1:]
    assert [(r[1], r[2]) for r in rows] == [
        ("CHN", "1960-01-01"),
        ("CHN", "1963-01-01"),
        ("BRA", "1960-01-01"),
        ("BRA", "1961-01-01"),
        ("BRA", "1963-01-01"),
    ]


def test_csv_base_columns_on_every_row() -> None:
    text = gdp_indexed_sample_csv(export_fixture(), ["BRA", "CHN"], BASE)
    for row in parse_csv(text)[1:]:
        assert row[0] == "gdp_real_level"
        assert row[5] == BASE
        assert row[6] == repr({"BRA": 80.0, "CHN": 50.0}[row[1]])
        assert row[7] == "constant_local_currency"


def test_csv_missing_named_never_blank_or_zero() -> None:
    rows = [
        obs(period="1960-01-01", value=80.0),
        null_row("USA", 1961, reason=None),
    ]
    text = gdp_indexed_sample_csv(rows, ["USA"], BASE)
    missing_row = parse_csv(text)[2]
    assert missing_row[3] == "missing (no reason recorded)"
    assert missing_row[4] == "missing (no reason recorded)"
    assert missing_row[8] == ""  # reason column: the row's reason or ''
    assert all("0.0" not in cell for cell in missing_row[3:5])


def test_csv_unserved_year_never_appears() -> None:
    # 1962 is served for neither BRA nor CHN: no fabricated row for it.
    text = gdp_indexed_sample_csv(export_fixture(), ["BRA", "CHN"], BASE)
    assert "1962-01-01" not in text


def test_csv_quotes_fields_with_commas() -> None:
    rows = [
        obs(period="1960-01-01", value=80.0),
        null_row("USA", 1961, reason="gap, confirmed by source"),
    ]
    text = gdp_indexed_sample_csv(rows, ["USA"], BASE)
    assert '"gap, confirmed by source"' in text
    parsed = parse_csv(text)
    assert parsed[2][8] == "gap, confirmed by source"
    assert parsed[2][3] == "missing (gap, confirmed by source)"
    assert parsed[2][4] == "missing (gap, confirmed by source)"


def test_csv_duplicate_max_vintage_row() -> None:
    older = obs(period="1960-01-01", value=0.0, vintage="2026-12-15")
    newer = obs(period="1960-01-01", value=5.0)
    later = obs(period="1963-01-01", value=10.0)
    text = gdp_indexed_sample_csv([older, newer, later], ["USA"], BASE)
    parsed = parse_csv(text)
    assert len(parsed) == 3  # header + 2 distinct periods
    assert parsed[1][3] == "5.0"
    assert parsed[1][6] == "5.0"
    assert parsed[1][9] == VINTAGE
    assert parsed[2][4] == "200.0"  # 100 * 10 / 5, exact


def test_csv_identity_with_engine_export() -> None:
    # The wrapper REUSES indexed_export_csv verbatim - byte-identical.
    # R04/E4 integration duty: export_fixture and real_pin_rows overlap on
    # gdp_real_level CHN 1960 at the SAME default vintage with different
    # values - a genuine same-identity conflict the shared selector now
    # rejects (impossible in the governed store, uq_observation_identity).
    # Give the export rows a NEWER vintage so the overlap resolves by max
    # vintage (no equal-vintage tie); the byte-identity assertion is unchanged.
    rows = [r | {"vintage": "2026-12-17"} for r in export_fixture()] + real_pin_rows()
    for order, base in (
        (["BRA", "CHN"], BASE),
        (["USA", "CHN"], REAL_BASE_PERIOD),
        (["CHN", "BRA"], BASE),
    ):
        assert gdp_indexed_sample_csv(rows, order, base) == indexed_export_csv(
            rows, order, base, "gdp_real_level"
        )


def test_csv_ignores_countries_outside_order() -> None:
    rows = export_fixture() + [obs(country_iso3="ZAF", period="1960-01-01", value=70.0)]
    text = gdp_indexed_sample_csv(rows, ["BRA", "CHN"], BASE)
    parsed = parse_csv(text)
    assert len(parsed) == 1 + 5
    assert {r[1] for r in parsed[1:]} == {"BRA", "CHN"}
    assert "ZAF" not in text


# --- unavailable years + missing/invalid bases (ValueError via the engine) -------------

INELIGIBLE_CASES = [
    pytest.param(
        [obs(period="1960-01-01", value=0.0), obs(period="1963-01-01", value=5.0)],
        ["USA"],
        "1960-01-01",
        id="zero-base",
    ),
    pytest.param(
        [obs(period="1960-01-01", value=-2.0), obs(period="1963-01-01", value=5.0)],
        ["USA"],
        "1960-01-01",
        id="negative-base",
    ),
    pytest.param(
        [
            null_row("BRA", 1960),
            obs(country_iso3="CHN", period="1960-01-01", value=50.0),
            obs(country_iso3="BRA", period="1963-01-01", value=60.0),
            obs(country_iso3="CHN", period="1963-01-01", value=70.0),
        ],
        ["BRA", "CHN"],
        "1960-01-01",
        id="missing-base",
    ),
    pytest.param(export_fixture(), ["BRA", "CHN"], "1959-01-01", id="year-not-served"),
    pytest.param(export_fixture(), ["BRA", "CHN", "DEU"], BASE, id="rowless-country"),
    pytest.param(export_fixture(), [], BASE, id="empty-country-order"),
    pytest.param([], ["USA"], BASE, id="empty-observations"),
]


@pytest.mark.parametrize(("rows", "order", "base"), INELIGIBLE_CASES)
def test_ineligible_base_raises_value_error(rows, order, base) -> None:
    with pytest.raises(ValueError, match="not an eligible common base"):
        gdp_indexed_sample_csv(rows, order, base)


def test_unavailable_year_stays_none_in_series_and_named_in_csv() -> None:
    rows = export_fixture()
    series = indexed_series(rows, ["BRA", "CHN"], BASE)
    bra_1961 = next(r for r in series["BRA"] if r["period"] == "1961-01-01")
    assert bra_1961["raw"] is None
    assert bra_1961["indexed"] is None  # never zero-filled
    assert bra_1961["missing_reason"] == "wb_missing_value"
    text = gdp_indexed_sample_csv(rows, ["BRA", "CHN"], BASE)
    row = next(r for r in parse_csv(text)[1:] if r[1] == "BRA" and r[2] == "1961-01-01")
    assert row[3] == row[4] == "missing (wb_missing_value)"


def test_all_null_country_has_no_eligible_base() -> None:
    rows = export_fixture() + [null_row("DEU", 1960), null_row("DEU", 1963)]
    assert eligible_common_bases(rows, ["BRA", "CHN", "DEU"]) == []
    with pytest.raises(ValueError, match="not an eligible common base"):
        gdp_indexed_sample_csv(rows, ["BRA", "CHN", "DEU"], BASE)


# --- switching countries ---------------------------------------------------------------


def test_switching_countries_changes_rows_and_bases() -> None:
    rows = export_fixture() + [
        obs(country_iso3="DEU", period="1960-01-01", value=40.0),
        obs(country_iso3="DEU", period="1963-01-01", value=44.0),
    ]
    # Two countries: DEU never appears.
    two = gdp_indexed_sample_csv(rows, ["BRA", "CHN"], BASE)
    assert "DEU" not in two
    # Three countries: DEU joins with its OWN base value 40.0; 1963 is
    # 100 * 44 / 40 = 110.0 exactly.
    three = gdp_indexed_sample_csv(rows, ["BRA", "CHN", "DEU"], BASE)
    parsed = parse_csv(three)
    assert len(parsed) == 1 + 7
    deu_rows = [r for r in parsed[1:] if r[1] == "DEU"]
    assert [(r[2], r[3], r[4], r[6]) for r in deu_rows] == [
        ("1960-01-01", "40.0", "100.0", "40.0"),
        ("1963-01-01", "44.0", "110.0", "40.0"),
    ]
    assert eligible_common_bases(rows, ["BRA", "CHN", "DEU"]) == [
        "1960-01-01",
        "1963-01-01",
    ]


def test_switching_to_a_country_missing_at_base_moves_the_base() -> None:
    # IND is NULL at 1960: the old base becomes ineligible; the first
    # common observed strictly-positive year is 1963 (BRA 100, CHN 60,
    # IND 5 - independently derived intersection).
    rows = export_fixture() + [
        null_row("IND", 1960),
        obs(country_iso3="IND", period="1963-01-01", value=5.0),
    ]
    order = ["BRA", "CHN", "IND"]
    assert eligible_common_bases(rows, order) == ["1963-01-01"]
    with pytest.raises(ValueError, match="not an eligible common base"):
        gdp_indexed_sample_csv(rows, order, BASE)
    text = gdp_indexed_sample_csv(rows, order, "1963-01-01")
    parsed = parse_csv(text)
    # One row per SERVED (country, period): BRA 3 + CHN 2 + IND 2
    # (IND's NULL 1960 row is served and stays named-missing).
    assert len(parsed) == 1 + 7
    by_key = {(r[1], r[2]): r for r in parsed[1:]}
    assert by_key[("BRA", "1963-01-01")][4] == "100.0"
    assert by_key[("CHN", "1963-01-01")][4] == "100.0"
    assert by_key[("IND", "1963-01-01")][4] == "100.0"
    # Earlier years rebased to the NEW base: BRA 1960 = 100*80/100 = 80.0
    # exactly; CHN 1960 = 100*50/60 (full precision, expression-checked).
    assert by_key[("BRA", "1960-01-01")][4] == "80.0"
    assert by_key[("CHN", "1960-01-01")][4] == repr(100.0 * 50.0 / 60.0)
    assert by_key[("IND", "1960-01-01")][3] == "missing (wb_missing_value)"
    assert by_key[("BRA", "1960-01-01")][6] == "100.0"
    assert by_key[("CHN", "1960-01-01")][6] == "60.0"
    assert by_key[("IND", "1963-01-01")][6] == "5.0"


# --- real-data-shaped USA/CHN pin (hand-computed expectations) -------------------------


def test_real_pin_common_bases_and_base_values() -> None:
    rows = real_pin_rows()
    order = ["USA", "CHN"]
    assert eligible_common_bases(rows, order) == [
        "1960-01-01",
        "1970-01-01",
        "2000-01-01",
        "2025-01-01",
    ]
    values = base_values(rows, order, REAL_BASE_PERIOD)
    assert list(values) == order
    assert values == REAL_BASE
    for c in order:
        assert repr(values[c]) == repr(REAL_BASE[c])  # full precision
        assert values[c] > 0
    # The evidenced REAL full-history common-year count satisfies the gate.
    assert REAL_COMMON_YEARS >= MIN_COMMON_YEARS
    assert REAL_COMMON_YEARS == 66


def test_real_pin_both_exactly_100_at_base_and_hand_indexed_values() -> None:
    rows = real_pin_rows()
    order = ["USA", "CHN"]
    series = indexed_series(rows, order, REAL_BASE_PERIOD)
    for c in order:
        base_row = next(r for r in series[c] if r["period"] == REAL_BASE_PERIOD)
        assert base_row["raw"] == REAL_BASE[c]
        assert base_row["indexed"] == 100.0  # EXACT, not approx
        assert repr(base_row["indexed"]) == "100.0"
        for y, expected in REAL_INDEXED[c].items():
            row = next(r for r in series[c] if r["period"] == f"{y}-01-01")
            assert row["raw"] == REAL_RAW[c][y]
            # The hand-computed literal pin ...
            assert row["indexed"] == expected
            # ... and the independently evaluated formula agree exactly.
            assert row["indexed"] == 100.0 * REAL_RAW[c][y] / REAL_BASE[c]
            assert repr(row["indexed"]) == repr(expected)


def test_real_pin_csv_full_precision_and_base_columns() -> None:
    rows = real_pin_rows()
    order = ["USA", "CHN"]
    text = gdp_indexed_sample_csv(rows, order, REAL_BASE_PERIOD)
    parsed = parse_csv(text)
    assert len(parsed) == 1 + 8  # header + 4 years x 2 countries
    for c in order:
        base_row = next(r for r in parsed[1:] if r[1] == c and r[2] == REAL_BASE_PERIOD)
        assert base_row[3] == repr(REAL_BASE[c])
        assert base_row[4] == "100.0"
        assert base_row[6] == repr(REAL_BASE[c])
        for y, expected in REAL_INDEXED[c].items():
            row = next(r for r in parsed[1:] if r[1] == c and r[2] == f"{y}-01-01")
            assert row[0] == "gdp_real_level"
            assert row[3] == repr(REAL_RAW[c][y])
            assert row[4] == repr(expected)
            assert row[5] == REAL_BASE_PERIOD
            assert row[6] == repr(REAL_BASE[c])
            assert row[7] == "constant_local_currency"
            assert row[10] == "synthetic"  # never presented as observed


def test_real_pin_coverage_rows() -> None:
    coverage = gdp_level_coverage_rows(real_pin_rows(), ["USA", "CHN"])
    assert [r["country"] for r in coverage] == ["USA", "CHN"]
    for r in coverage:
        assert r["observed_years"] == 4
        assert r["served_years"] == 4
        assert r["first_observed"] == "1960-01-01"
        assert r["last_observed"] == "2025-01-01"
        assert r["missing_years"] == []
        assert r["no_record_years"] == []


def test_real_pin_missing_year_stays_missing_never_zero() -> None:
    # A NULL 1970 for CHN: the gap stays a gap in series, CSV and coverage.
    rows = [
        r
        for r in real_pin_rows()
        if not (r["country_iso3"] == "CHN" and r["period"] == "1970-01-01")
    ]
    rows.append(null_row("CHN", 1970))
    series = indexed_series(rows, ["USA", "CHN"], REAL_BASE_PERIOD)
    chn_1970 = next(r for r in series["CHN"] if r["period"] == "1970-01-01")
    assert chn_1970["indexed"] is None
    assert chn_1970["missing_reason"] == "wb_missing_value"
    text = gdp_indexed_sample_csv(rows, ["USA", "CHN"], REAL_BASE_PERIOD)
    row = next(r for r in parse_csv(text)[1:] if r[1] == "CHN" and r[2] == "1970-01-01")
    assert row[3] == row[4] == "missing (wb_missing_value)"
    coverage = gdp_level_coverage_rows(rows, ["CHN"])[0]
    assert coverage["observed_years"] == 3
    assert coverage["missing_years"] == [
        {"period": "1970-01-01", "reason": "wb_missing_value"}
    ]


# --- purity: no rich imports, no mutation, reproducibility, signatures -----------------


def test_gdp_levels_module_does_not_import_streamlit_or_plotly() -> None:
    src = inspect.getsource(gdp_levels_mod)
    assert "import streamlit" not in src
    assert "import plotly" not in src


def test_gdp_levels_builders_do_not_mutate_inputs() -> None:
    # R04/E4 integration duty: the three concatenated fixtures overlap on
    # gdp_real_level USA/CHN 1960 and CHN 1963 at the same default vintage with
    # different values (same-identity conflicts the selector now rejects).
    # Distinct vintages (coverage < export < real_pin) make every overlap
    # resolve by max vintage; the non-mutation assertions are unchanged.
    rows = (
        coverage_fixture()
        + [r | {"vintage": "2026-12-17"} for r in export_fixture()]
        + [r | {"vintage": "2026-12-18"} for r in real_pin_rows()]
    )
    order = ["USA", "CHN", "BRA"]
    rows_before = copy.deepcopy(rows)
    order_before = order[:]
    gdp_level_coverage_rows(rows, order)
    gdp_indexed_sample_csv(rows, ["USA", "CHN"], REAL_BASE_PERIOD)
    gdp_indexed_sample_csv(rows, ["BRA", "CHN"], BASE)
    assert rows == rows_before
    assert order == order_before


def test_gdp_levels_outputs_reproducible() -> None:
    # R04/E4 integration duty: coverage_fixture CHN 1963 (65.0) and
    # export_fixture CHN 1963 (60.0) share the default vintage - a same-identity
    # conflict the selector now rejects. A newer export vintage resolves the
    # overlap by max vintage; the reproducibility assertions are unchanged.
    rows = coverage_fixture() + [
        r | {"vintage": "2026-12-17"} for r in export_fixture()
    ]
    order = ["USA", "CHN", "BRA"]
    assert gdp_level_coverage_rows(rows, order) == gdp_level_coverage_rows(rows, order)
    assert gdp_indexed_sample_csv(rows, ["BRA", "CHN"], BASE) == (
        gdp_indexed_sample_csv(rows, ["BRA", "CHN"], BASE)
    )


def test_gdp_levels_outputs_input_order_independent() -> None:
    # No duplicate (country, period) keys here: equal-vintage ties never
    # arise, so scrambling the input cannot change the output. (Conflicting
    # equal-vintage duplicates are rejected with a named conflict under any
    # order - R04/E4, covered by
    # test_coverage_duplicate_equal_vintage_conflict_rejected.)
    for rows, order, base in (
        (real_pin_rows(), ["USA", "CHN"], REAL_BASE_PERIOD),
        (export_fixture(), ["BRA", "CHN"], BASE),
    ):
        scrambled = list(reversed(rows))
        assert gdp_level_coverage_rows(scrambled, order) == (
            gdp_level_coverage_rows(rows, order)
        )
        assert gdp_indexed_sample_csv(scrambled, order, base) == (
            gdp_indexed_sample_csv(rows, order, base)
        )


def test_public_signatures_exact() -> None:
    assert list(inspect.signature(gdp_level_coverage_rows).parameters) == [
        "observations",
        "country_order",
    ]
    assert list(inspect.signature(gdp_indexed_sample_csv).parameters) == [
        "observations",
        "country_order",
        "base_period",
    ]
