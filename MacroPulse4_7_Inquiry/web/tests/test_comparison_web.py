"""F06 web adapters. Fixtures label every value as synthetic."""

import copy
import json
from types import SimpleNamespace

import pytest

from macropulse.views import annual_comparison, assembly, indexing
from web.comparison import handle
from web.tests.test_snapshot import GDP, sample


def fixture(*rows):
    return SimpleNamespace(
        meta={r["indicator_id"]: {k: r[k] for k in GDP} for r in rows},
        rows=list(rows),
        countries={"USA": "United States", "BRA": "Brazil", "CHN": "China"},
        retrieved="2026-12-19T10:00:00Z",
        revision=None,
        batch_id="synthetic-only",
    )


def compare(data, **params):
    return handle(
        data,
        {
            "view": "comparison",
            "country": "USA",
            "countries": "USA,BRA",
            "metric": data.rows[0]["indicator_id"],
            "range": "All",
            **params,
        },
    )


def profile(data, **params):
    return handle(
        data,
        {
            "view": "country",
            "country": "USA",
            "peer": "BRA",
            "metric": data.rows[0]["indicator_id"],
            "range": "All",
            **params,
        },
    )


def level(iso, year, value):
    return {
        **sample(iso, year, value),
        "indicator_id": "gdp_real_level",
        "unit": "constant_local_currency",
    }


def rate(iso, month):
    return {
        **sample(iso, 2025, month / 10),
        "indicator_id": "policy_rate_international",
        "frequency": "monthly",
        "unit": "percent_per_annum",
        "period": f"2025-{month:02}-01",
    }


def test_common_date_alignment_and_profile_change():
    data = fixture(
        sample("USA", 2024, 2),
        sample("USA", 2025, 0),
        sample("BRA", 2024, -2.5),
        sample("BRA", 2025, None),
    )
    before = copy.deepcopy(data)
    got = compare(data)
    assert got["common"] == ["2024-01-01"]
    assert got["bars"] == assembly.common_period_bars(
        data.rows, ["USA", "BRA"], "2024-01-01"
    )
    assert got["cells"][0][1]["state"] == "observed"
    assert got["cells"][0][1]["value"] == 0
    assert got["cells"][1][1]["state"] == "source_no_data"
    assert not got["eligible"]
    result = profile(data)
    assert result["bars"] == got["bars"]
    assert result["served"] == 1
    focus = next(r for r in result["items"] if r["indicator_id"] == "gdp_real_growth")
    assert focus["change"]["display"] == "-2 pp"
    assert result["history"][0]["evidence_label"] == "synthetic"
    assert data == before
    json.dumps([got, result], allow_nan=False)


def test_cross_currency_allows_index_only_and_rejects_zero_or_missing_base():
    data = fixture(
        level("USA", 2022, 0),
        level("USA", 2023, None),
        level("USA", 2024, 1.23),
        level("USA", 2025, 2),
        level("BRA", 2022, 1),
        level("BRA", 2023, 1),
        level("BRA", 2024, 2.34),
        level("BRA", 2025, 2.35),
    )
    assert profile(data)["bars"] == []
    got = compare(data)
    assert got["cross_currency"] and not got["bars"] and not got["common"]
    assert got["bases"] == ["2024-01-01", "2025-01-01"]
    for bad in ("2022-01-01", "2023-01-01", "2026-01-01"):
        with pytest.raises(ValueError):
            compare(data, base=bad)
    for base in got["bases"]:
        case = compare(data, base=base)
        old = indexing.indexed_series(data.rows, ["USA", "BRA"], base)
        for k, iso in enumerate(case["countries"]):
            assert [p["indexed"] for p in case["cells"][k]] == [
                p["indexed"] for p in old[iso]
            ]
    assert compare(data, countries="USA,BRA,CHN")["bases"] == []


def test_monthly_annual_mean_needs_all_twelve_months_after_latest_resolution():
    rows = [rate(iso, month) for iso in ("USA", "BRA") for month in range(1, 13)]
    got = compare(fixture(*rows), annual="1")
    assert got["common"] == ["2025"]
    assert got["bars"] == annual_comparison.common_annual_bars(
        rows, ["USA", "BRA"], 2025
    )
    revised = fixture(*rows, {**rows[-1], "vintage": "2026-02-01", "value": None})
    failed = compare(revised, annual="1")
    assert not failed["common"] and not failed["bars"]
    assert failed["incomplete"][0]["missing_months"] == (12,)
    assert not profile(revised)["bars"]
    assert compare(revised)["bars"][0]["period"] == "2025-11-01"


def test_no_record_and_excluded_window_are_distinct():
    data = fixture(
        sample("USA", 1990, 3),
        sample("BRA", 1990, 2),
        sample("USA", 2020, 3),
        sample("USA", 2025, 2),
        sample("USA", 2026, None),
    )
    got = compare(data, range="5Y")
    assert got["periods"] == ["1990-01-01", "2020-01-01", "2025-01-01", "2026-01-01"]
    assert not got["common"] and not got["bars"]
    assert got["cells"][0][0]["state"] == "outside_window"
    assert got["cells"][1][1]["state"] == "no_record"
    assert got["cells"][0][-1]["state"] == "source_no_data"
    assert got["coverage"][0]["outside_window"] == 1
    assert len(profile(data, range="5Y")["history"]) == 3


@pytest.mark.parametrize(
    "field,value", [("unit", "percent"), ("frequency", "quarterly")]
)
def test_heterogeneous_dimensions_block_comparison(field, value):
    data = fixture(sample("USA", 2025, 3), {**sample("BRA", 2025, 4), field: value})
    assert "blocked" in compare(data)
    assert not profile(data)["bars"]


def test_bad_parameters_and_out_of_scope_country():
    data = fixture(sample("USA", 2025, 1))
    for params in (
        {"countries": "USA,USA"},
        {"countries": ""},
        {"countries": "CAN"},
        {"metric": "other"},
        {"annual": "1"},
        {"period": "2011-01-01"},
        {"range": "99Y"},
        {"base": "2025-01-01"},
    ):
        with pytest.raises(ValueError):
            compare(data, **params)
    for params in ({"peer": "USA"}, {"peer": "CAN"}, {"indicators": "unknown"}):
        with pytest.raises(ValueError):
            profile(data, **params)
    got = compare(data, countries="BRA")
    assert got["coverage"][0]["observed"] == 0
    assert not got["periods"] and not got["bars"]


def test_history_multiple_series_and_common_period_selection():
    data = fixture(
        sample("USA", 2024, 1),
        sample("USA", 2025, 2),
        sample("BRA", 2024, 9),
        sample("BRA", 2025, 4),
        level("USA", 2025, 5),
    )
    assert compare(data, period="2024-01-01")["bars"][1]["value"] == 9
    default = profile(data)
    assert len(default["history"]) == 2
    panel = profile(data, indicators="gdp_real_growth,gdp_real_level")
    assert len(panel["history"]) == 3
    assert panel["served"] == 2


def exact(data, **params):
    return handle(data, {
        "view": "comparison", "country": "USA", "countries": "BRA,USA",
        "metric": data.rows[0]["indicator_id"], **params,
    })


def test_exact_years_filter_before_common_periods_and_leave_missing_years_empty():
    data = fixture(
        sample("USA", 2021, 2), sample("BRA", 2021, 3),
        sample("BRA", 2023, 4.67), sample("USA", 2023, 2.6),
        sample("BRA", 2024, 0), sample("USA", 2024, None),
        sample("BRA", 2025, 4.615), sample("USA", 2025, 2.451),
    )
    single = exact(data, cmp_from="2023", cmp_through="2023")
    assert single["common"] == single["periods"] == ["2023-01-01"]
    assert single["countries"] == ["BRA", "USA"]
    assert [row[0]["value"] for row in single["cells"]] == [4.67, 2.6]
    assert {bar["period"] for bar in single["bars"]} == {"2023-01-01"}
    window = exact(data, cmp_from="2022", cmp_through="2024")
    assert window["common"] == ["2023-01-01"]
    assert window["periods"] == ["2022-01-01", "2023-01-01", "2024-01-01"]
    assert window["coverage"][1]["source_no_data"] == 1
    assert window["coverage"][1]["no_record"] == 1
    assert window["cells"][0][2]["value"] == 0
    empty = exact(data, cmp_from="2026", cmp_through="2026")
    assert empty["periods"] == ["2026-01-01"]
    assert not empty["common"] and not empty["bars"]
    assert all(row[0]["value"] is None for row in empty["cells"])
    with pytest.raises(ValueError, match="Invalid common period"):
        exact(data, cmp_from="2023", cmp_through="2023", period="2025-01-01")


def test_calendar_precedes_index_base_and_preserves_raw_values():
    data = fixture(
        level("USA", 2022, 10), level("BRA", 2022, 4),
        level("USA", 2023, 20), level("BRA", 2023, 8),
        level("USA", 2024, 22), level("BRA", 2024, 9),
    )
    window = exact(data, cmp_from="2023", cmp_through="2024")
    assert window["base"] == "2023-01-01"
    assert window["bases"] == ["2023-01-01", "2024-01-01"]
    assert all(row[0]["indexed"] == 100 for row in window["cells"])
    assert [row[0]["value"] for row in window["cells"]] == [8, 20]
    with pytest.raises(ValueError, match="Invalid common base"):
        exact(data, cmp_from="2023", cmp_through="2024", base="2022-01-01")


@pytest.mark.parametrize("missing", [None, "USA", "CHN"])
def test_cross_currency_calendar_keeps_shared_index_years_without_raw_bars(missing):
    data = fixture(*(
        level(iso, year, 0 if year == 2020 else year - 2000)
        for iso in ("USA", "CHN")
        for year in range(2019, 2024)
        if (iso, year) != (missing, 2021)
    ))
    args = {"countries": "USA,CHN", "cmp_from": "2019", "cmp_through": "2023"}
    window = exact(data, **args)
    assert window["cross_currency"] and not window["bars"] and not window["common"]
    assert window["base"] == "2019-01-01" and len(window["periods"]) == 5
    shared = [
        period for period, *column in zip(window["periods"], *window["cells"], strict=True)
        if all(cell["indexed"] is not None for cell in column)
    ]
    assert len(shared) == (4 if missing else 5)
    assert "2020-01-01" in shared
    with pytest.raises(ValueError, match="Invalid common period"):
        exact(data, **args, period="2019-01-01")


@pytest.mark.parametrize("dates", [
    {"cmp_from": "2020"}, {"cmp_through": "2020"},
    {"cmp_from": "2021", "cmp_through": "2020"},
    {"cmp_from": "1800", "cmp_through": "2020"},
    {"cmp_from": "2000", "cmp_through": "2201"},
    {"cmp_from": "２０２０", "cmp_through": "2020"},
    {"cmp_from": "2000", "cmp_through": "2020", "range": "10Y"},
    {"cmp_from": "2000", "cmp_through": "2020", "opt_interval": "2000,2020"},
])
def test_invalid_calendar_never_uses_fallback_window(dates):
    with pytest.raises(ValueError):
        exact(fixture(sample("BRA", 2020, 2)), **dates)


def test_calendar_is_annual_and_comparison_only():
    dates = {"cmp_from": "2025", "cmp_through": "2025"}
    with pytest.raises(ValueError):
        exact(fixture(rate("BRA", 1), rate("USA", 1)), **dates)
    with pytest.raises(ValueError):
        profile(fixture(sample("BRA", 2025, 2)), **dates)


def test_profile_window_retains_legacy_and_calendar_without_backfill():
    data = fixture(*(sample(k, y, y-2021) for k in ("USA","BRA") for y in range(2015,2026)
                     if (k,y) != ("USA",2025)))
    legacy = profile(data, range="10Y")
    assert len(legacy["history"]) == 10
    selected = profile(data, range="10Y", calendar="2016-2025")
    assert len(selected["history"]) == 9 and selected["history"][-1]["period"][:4] == "2016"
    with pytest.raises(ValueError):
        profile(data, range="10Y", calendar="2015-2025")
