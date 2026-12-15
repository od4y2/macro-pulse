"""U09 revision-engine tests (subagent B: views/revisions.py).

ISOLATED SYNTHETIC fixtures ONLY (every row evidence_label="synthetic"),
per evidence/U09/contract.md: the live DB has ZERO multi-vintage groups,
so the revision MATH is pinned on hand-derived synthetic chains and the
real-data shape (gdp_real_growth's two DISJOINT vintages) is pinned as the
honest unavailable state + the verified coverage-span alternative. No
live API calls, no DB, no numpy/scipy - the independent reference is hand
Decimal arithmetic. Assertions are EXACT (== on every pinned string and
delta); nothing is weakened to pass.

Run:
  env -u NEON_DATABASE_URL -u FRED_API_KEY PYTHONPATH=src \
    ~/venvs/mp-dev/bin/python -m pytest tests/test_revisions.py -q -p no:cacheprovider
"""

from __future__ import annotations

import ast
import copy
import csv
import dataclasses
import io
import math
from decimal import Decimal
from pathlib import Path

import pytest

from macropulse.views import revisions
from macropulse.views.overview import PERCENT_UNITS

# --- synthetic fixture helpers (every row evidence_label="synthetic") -----------

PERIOD = "2024-01-01"
WB_CPI_CODE = "FP.CPI.TOTL.ZG"


def _obs(
    value: float | None,
    vintage: str,
    *,
    period: str = PERIOD,
    indicator_id: str = "cpi_inflation",
    country_iso3: str = "USA",
    unit: str = "percent",
    release_time: str | None = None,
    retrieval_time: str | None = None,
    source_system: str = "world_bank",
    source_code: str = WB_CPI_CODE,
    evidence_label: str = "synthetic",
    quality_grade: str = "official",
    missing_reason: str | None = None,
) -> dict:
    """One raw ObservationOut-shaped dict (ISO strings, nested source)."""
    stamp = f"{vintage}T00:00:00"
    return {
        "indicator_id": indicator_id,
        "country_iso3": country_iso3,
        "period": period,
        "value": value,
        "unit": unit,
        "frequency": "annual",
        "seasonal_adjustment": "not_seasonally_adjusted",
        "source": {
            "system": source_system,
            "code": source_code,
            "role": "primary",
            "verified": "confirmed",
            "coverage": "synthetic fixture",
        },
        "release_time": release_time if release_time is not None else stamp,
        "retrieval_time": retrieval_time if retrieval_time is not None else stamp,
        "vintage": vintage,
        "evidence_label": evidence_label,
        "quality_grade": quality_grade,
        "missing_reason": missing_reason,
    }


def _chain(obs: list[dict]) -> revisions.RevisionChain:
    chains = revisions.build_revision_chains(obs)
    assert len(chains) == 1
    return chains[0]


# Hand pins (contract "B tests"): unit "percent", USA, cpi_inflation,
# period 2024-01-01, evidence_label="synthetic".
OUT_OF_ORDER = [
    _obs(2.8, "2026-03-01"),
    _obs(2.1, "2026-01-01"),
    _obs(2.4, "2026-02-01"),
]
SINGLE = [_obs(2.1, "2026-01-01")]
IDENTICAL = [_obs(2.1, "2026-01-01"), _obs(2.1, "2026-02-01")]
DOWNWARD = [_obs(2.8, "2026-01-01"), _obs(2.1, "2026-02-01")]
CONFLICT = [
    _obs(2.1, "2026-01-01", release_time="2026-03-01T00:00:00"),
    _obs(2.4, "2026-02-01", release_time="2026-02-01T00:00:00"),
    _obs(2.8, "2026-03-01", release_time="2026-01-01T00:00:00"),
]


def _gdp_disjoint_obs() -> list[dict]:
    """The verified real-data SHAPE, synthetic: gdp_real_growth USA with
    vintage 2026-09-01 covering 2015-2025 (n11) and vintage 2026-09-10
    covering 1960-2014 (n55) - DISJOINT periods, never a revision chain."""
    rows = [
        _obs(
            round(2.0 + (year - 2015) * 0.1, 1),
            "2026-09-01",
            indicator_id="gdp_real_growth",
            period=f"{year}-01-01",
            source_code="NY.GDP.MKTP.KD.ZG",
        )
        for year in range(2015, 2026)
    ]
    rows += [
        _obs(
            round(3.0 + (year - 1960) * 0.05, 2),
            "2026-09-10",
            indicator_id="gdp_real_growth",
            period=f"{year}-01-01",
            source_code="NY.GDP.MKTP.KD.ZG",
        )
        for year in range(1960, 2015)
    ]
    return rows


# --- constants + frozen structures (exact per the contract) ----------------------


def test_revision_statuses_exact_tuple() -> None:
    assert revisions.REVISION_STATUSES == (
        "ok",
        "single_vintage",
        "no_comparable",
        "empty",
    )


def test_revision_csv_header_exact_15_cols() -> None:
    assert revisions.REVISION_CSV_HEADER == (
        "country_iso3",
        "indicator_id",
        "unit",
        "period",
        "vintage",
        "value",
        "release_time",
        "retrieval_time",
        "source_system",
        "source_code",
        "evidence_label",
        "quality_grade",
        "missing_reason",
        "n_vintages",
        "revision_delta",
    )
    assert len(revisions.REVISION_CSV_HEADER) == 15


def test_vintage_point_fields_exact_and_frozen() -> None:
    assert [f.name for f in dataclasses.fields(revisions.VintagePoint)] == [
        "vintage",
        "value",
        "release_time",
        "retrieval_time",
        "source_system",
        "source_code",
        "evidence_label",
        "quality_grade",
        "missing_reason",
    ]
    p = revisions.VintagePoint(
        "2026-01-01",
        2.1,
        "2026-01-01T00:00:00",
        "2026-01-01T00:00:00",
        "world_bank",
        WB_CPI_CODE,
        "synthetic",
        "official",
        None,
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        p.value = 9.9


def test_revision_chain_fields_exact_and_frozen() -> None:
    assert [f.name for f in dataclasses.fields(revisions.RevisionChain)] == [
        "country_iso3",
        "indicator_id",
        "unit",
        "period",
        "points",
        "first_stored",
        "latest_stored",
        "n_vintages",
        "status",
        "delta",
        "timestamp_conflict",
    ]
    chain = _chain(SINGLE)
    with pytest.raises(dataclasses.FrozenInstanceError):
        chain.delta = 0.0


# --- HAND PIN: out-of-order vintages ------------------------------------------------


def test_out_of_order_points_ordered_by_vintage() -> None:
    chain = _chain(OUT_OF_ORDER)
    assert [p.value for p in chain.points] == [2.1, 2.4, 2.8]
    assert [p.vintage for p in chain.points] == [
        "2026-01-01",
        "2026-02-01",
        "2026-03-01",
    ]
    assert chain.first_stored is chain.points[0]
    assert chain.latest_stored is chain.points[-1]
    assert chain.first_stored.value == 2.1
    assert chain.latest_stored.value == 2.8
    # input order never matters: the reversed shuffle builds the SAME chain.
    assert _chain(list(reversed(OUT_OF_ORDER))) == chain


def test_out_of_order_n_status_delta_exact() -> None:
    chain = _chain(OUT_OF_ORDER)
    assert chain.n_vintages == 3
    assert chain.status == "ok"
    assert chain.delta == 0.7  # EXACT: Decimal("2.8") - Decimal("2.1")
    assert isinstance(chain.delta, float)
    assert chain.country_iso3 == "USA"
    assert chain.indicator_id == "cpi_inflation"
    assert chain.unit == "percent"
    assert chain.period == PERIOD


def test_out_of_order_display_plus_07_pp() -> None:
    assert revisions.revision_delta_display(_chain(OUT_OF_ORDER)) == "+0.7 pp"


def test_out_of_order_provenance_preserved() -> None:
    chain = _chain(OUT_OF_ORDER)
    for p, source_row in zip(
        chain.points, sorted(OUT_OF_ORDER, key=lambda o: o["vintage"]), strict=True
    ):
        assert p.release_time == source_row["release_time"]
        assert p.retrieval_time == source_row["retrieval_time"]
        assert p.source_system == "world_bank"
        assert p.source_code == WB_CPI_CODE
        assert p.evidence_label == "synthetic"
        assert p.quality_grade == "official"
        assert p.missing_reason is None


def test_input_rows_never_mutated() -> None:
    obs = copy.deepcopy(OUT_OF_ORDER)
    before = copy.deepcopy(obs)
    revisions.build_revision_chains(obs)
    revisions.revision_history_rows(revisions.build_revision_chains(obs))
    revisions.revision_export_csv(revisions.build_revision_chains(obs))
    revisions.vintage_coverage(obs)
    revisions.no_multivintage_message(obs)
    assert obs == before


# --- HAND PIN: single vintage is UNAVAILABLE, never zero ---------------------------


def test_single_vintage_status_n_first_is_latest() -> None:
    chain = _chain(SINGLE)
    assert chain.status == "single_vintage"
    assert chain.n_vintages == 1
    assert chain.first_stored is chain.latest_stored
    assert chain.first_stored.value == 2.1


def test_single_vintage_delta_none_not_zero() -> None:
    chain = _chain(SINGLE)
    assert chain.delta is None
    assert chain.delta != 0.0


def test_single_vintage_display_unavailable_not_zero() -> None:
    display = revisions.revision_delta_display(_chain(SINGLE))
    assert display == "unavailable (single vintage)"
    assert display != "0"
    assert display != "0 pp"
    assert "0" not in display.replace("single vintage", "")


def test_single_vintage_history_row() -> None:
    row = revisions.revision_history_rows([_chain(SINGLE)])[0]
    assert row["n_vintages"] == 1
    assert row["first_stored_vintage"] == "2026-01-01"
    assert row["latest_stored_vintage"] == "2026-01-01"
    assert row["first_stored_value"] == "2.1"
    assert row["latest_stored_value"] == "2.1"
    assert row["revision"] == "unavailable (single vintage)"
    assert row["status"] == "single_vintage"


# --- HAND PIN: identical repeated values are a GENUINE zero ------------------------


def test_identical_repeated_ok_delta_zero_display_0_pp() -> None:
    chain = _chain(IDENTICAL)
    assert chain.status == "ok"
    assert chain.n_vintages == 2
    assert chain.delta == 0.0
    assert isinstance(chain.delta, float)
    assert revisions.revision_delta_display(chain) == "0 pp"


# --- HAND PIN: downward correction --------------------------------------------------


def test_downward_correction_minus_07_pp() -> None:
    chain = _chain(DOWNWARD)
    assert chain.status == "ok"
    assert chain.delta == -0.7
    assert revisions.revision_delta_display(chain) == "-0.7 pp"


# --- HAND PIN: conflicting timestamps (flagged, NEVER reordered) --------------------


def test_conflict_flagged_chain_still_vintage_ordered() -> None:
    chain = _chain(CONFLICT)
    assert chain.timestamp_conflict is True
    assert [p.vintage for p in chain.points] == [
        "2026-01-01",
        "2026-02-01",
        "2026-03-01",
    ]
    assert [p.value for p in chain.points] == [2.1, 2.4, 2.8]
    assert chain.delta == 0.7
    assert revisions.revision_delta_display(chain) == "+0.7 pp"


def test_conflict_release_times_preserved_not_reordered() -> None:
    chain = _chain(CONFLICT)
    assert [p.release_time for p in chain.points] == [
        "2026-03-01T00:00:00",
        "2026-02-01T00:00:00",
        "2026-01-01T00:00:00",
    ]


@pytest.mark.parametrize(
    ("releases", "expected"),
    [
        # vintage asc, release desc -> conflict.
        (["2026-03-01T00:00:00", "2026-02-01T00:00:00", "2026-01-01T00:00:00"], True),
        # a single adjacent swap in release order -> conflict.
        (["2026-02-01T00:00:00", "2026-01-01T00:00:00", "2026-03-01T00:00:00"], True),
        # release asc agrees with vintage asc -> no conflict.
        (["2026-01-01T00:00:00", "2026-02-01T00:00:00", "2026-03-01T00:00:00"], False),
    ],
)
def test_timestamp_conflict_scenarios(releases: list[str], expected: bool) -> None:
    obs = [
        _obs(v, f"2026-0{i}-01", release_time=rt)
        for i, (v, rt) in enumerate(
            zip([2.1, 2.4, 2.8], releases, strict=True), start=1
        )
    ]
    assert _chain(obs).timestamp_conflict is expected


def test_tied_release_times_are_not_a_conflict() -> None:
    obs = [
        _obs(2.1, "2026-01-01", release_time="2026-05-01T00:00:00"),
        _obs(2.8, "2026-02-01", release_time="2026-05-01T00:00:00"),
    ]
    chain = _chain(obs)
    assert chain.timestamp_conflict is False
    assert [p.value for p in chain.points] == [2.1, 2.8]


# --- missing endpoints: no_comparable, delta None ------------------------------------


@pytest.mark.parametrize("missing_side", ["first", "latest", "both"])
def test_missing_endpoint_no_comparable_delta_none(missing_side: str) -> None:
    first = None if missing_side in ("first", "both") else 2.1
    latest = None if missing_side in ("latest", "both") else 2.8
    chain = _chain(
        [
            _obs(first, "2026-01-01", missing_reason="source_no_data"),
            _obs(latest, "2026-02-01", missing_reason="source_no_data"),
        ]
    )
    assert chain.status == "no_comparable"
    assert chain.delta is None
    assert (
        revisions.revision_delta_display(chain) == "not comparable (missing endpoint)"
    )


def test_missing_endpoint_history_names_missing_with_reason() -> None:
    with_reason = _chain(
        [
            _obs(None, "2026-01-01", missing_reason="source_no_data"),
            _obs(2.8, "2026-02-01"),
        ]
    )
    row = revisions.revision_history_rows([with_reason])[0]
    assert row["first_stored_value"] == "missing (source_no_data)"
    assert row["latest_stored_value"] == "2.8"
    assert row["revision"] == "not comparable (missing endpoint)"
    without_reason = _chain([_obs(None, "2026-01-01"), _obs(2.8, "2026-02-01")])
    row2 = revisions.revision_history_rows([without_reason])[0]
    assert row2["first_stored_value"] == "missing (no reason recorded)"


def test_missing_middle_point_endpoints_still_comparable() -> None:
    chain = _chain(
        [
            _obs(2.1, "2026-01-01"),
            _obs(None, "2026-02-01", missing_reason="source_no_data"),
            _obs(2.8, "2026-03-01"),
        ]
    )
    assert chain.status == "ok"
    assert chain.delta == 0.7
    assert chain.points[1].value is None  # never interpolated or zero-filled
    assert chain.points[1].missing_reason == "source_no_data"
    assert revisions.revision_delta_display(chain) == "+0.7 pp"


# --- non-finite endpoints: no_comparable, never a number ------------------------------


@pytest.mark.parametrize(
    ("bad", "side"),
    [
        (float("nan"), "first"),
        (float("nan"), "latest"),
        (float("inf"), "first"),
        (float("-inf"), "latest"),
    ],
)
def test_non_finite_endpoint_no_comparable(bad: float, side: str) -> None:
    first = bad if side == "first" else 2.1
    latest = bad if side == "latest" else 2.8
    chain = _chain([_obs(first, "2026-01-01"), _obs(latest, "2026-02-01")])
    assert chain.status == "no_comparable"
    assert chain.delta is None
    assert (
        revisions.revision_delta_display(chain) == "not comparable (missing endpoint)"
    )
    stored = chain.first_stored.value if side == "first" else chain.latest_stored.value
    assert math.isnan(stored) if math.isnan(bad) else math.isinf(stored)


# --- grouping + deterministic ordering ------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("unit", "percent_per_year"),
        ("period", "2024-02-01"),
        ("country_iso3", "DEU"),
        ("indicator_id", "unemployment_rate"),
    ],
)
def test_grouping_different_key_separate_chains(field: str, value: str) -> None:
    base = [_obs(2.1, "2026-01-01"), _obs(2.8, "2026-02-01")]
    other = _obs(3.0, "2026-01-01", **{field: value})
    chains = revisions.build_revision_chains([*base, other])
    assert len(chains) == 2
    merged = next(c for c in chains if c.n_vintages == 2)
    assert merged.delta == 0.7
    assert merged.status == "ok"
    solo = next(c for c in chains if c.n_vintages == 1)
    assert solo.status == "single_vintage"
    assert getattr(solo, field) == value


def test_grouping_same_key_one_chain() -> None:
    chains = revisions.build_revision_chains(
        [_obs(2.1, "2026-01-01"), _obs(2.8, "2026-02-01")]
    )
    assert len(chains) == 1
    assert chains[0].n_vintages == 2


def test_chains_sorted_by_period_country_indicator() -> None:
    obs = [
        _obs(1.0, "2026-09-10", period="2024-02-01"),
        _obs(
            1.0,
            "2026-09-10",
            period="2024-01-01",
            country_iso3="USA",
            indicator_id="unemployment_rate",
        ),
        _obs(1.0, "2026-09-10", period="2023-12-01"),
        _obs(1.0, "2026-09-10", period="2024-01-01", country_iso3="DEU"),
    ]
    chains = revisions.build_revision_chains(obs)
    assert [(c.period, c.country_iso3, c.indicator_id) for c in chains] == [
        ("2023-12-01", "USA", "cpi_inflation"),
        ("2024-01-01", "DEU", "cpi_inflation"),
        ("2024-01-01", "USA", "unemployment_rate"),
        ("2024-02-01", "USA", "cpi_inflation"),
    ]


def test_same_vintage_tie_breaks_release_then_retrieval() -> None:
    by_release = _chain(
        [
            _obs(2.8, "2026-01-01", release_time="2026-01-01T05:00:00"),
            _obs(2.1, "2026-01-01", release_time="2026-01-01T01:00:00"),
        ]
    )
    assert [p.value for p in by_release.points] == [2.1, 2.8]
    by_retrieval = _chain(
        [
            _obs(2.8, "2026-01-01", retrieval_time="2026-01-01T05:00:00"),
            _obs(2.1, "2026-01-01", retrieval_time="2026-01-01T01:00:00"),
        ]
    )
    assert [p.value for p in by_retrieval.points] == [2.1, 2.8]


def test_empty_input_build_and_shapers() -> None:
    assert revisions.build_revision_chains([]) == []
    assert revisions.revision_history_rows([]) == []
    assert revisions.revision_bar_rows([]) == []
    assert revisions.vintage_coverage([]) == []
    assert revisions.revision_export_csv([]) == (
        ",".join(revisions.REVISION_CSV_HEADER) + "\r\n"
    )
    assert revisions.no_multivintage_message([]) == (
        "No stored observations for this selection: 0 stored vintages "
        "across 0 observation period groups. A revision needs at least 2 "
        "stored vintages of the SAME economy, indicator, unit and observation "
        "period, so no revision can be computed - unavailable, not zero."
    )


# --- history rows (exact keys + full-precision cells + source links) ------------------


def test_history_keys_exact() -> None:
    chains = revisions.build_revision_chains(
        [*OUT_OF_ORDER, _obs(2.1, "2026-01-01", period="2024-02-01")]
    )
    rows = revisions.revision_history_rows(chains)
    assert len(rows) == len(chains) == 2
    for row in rows:
        assert list(row) == [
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


def test_history_ok_row_exact() -> None:
    row = revisions.revision_history_rows([_chain(OUT_OF_ORDER)])[0]
    assert row == {
        "period": PERIOD,
        "unit": "percent",
        "n_vintages": 3,
        "first_stored_vintage": "2026-01-01",
        "first_stored_value": "2.1",
        "latest_stored_vintage": "2026-03-01",
        "latest_stored_value": "2.8",
        "revision": "+0.7 pp",
        "status": "ok",
        "source": "World Bank FP.CPI.TOTL.ZG",
        "source_url": "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG",
    }


def test_history_values_full_precision_repr() -> None:
    chain = _chain(
        [_obs(3.141592653589793, "2026-01-01"), _obs(2.718281828459045, "2026-02-01")]
    )
    row = revisions.revision_history_rows([chain])[0]
    assert row["first_stored_value"] == repr(3.141592653589793)
    assert row["latest_stored_value"] == repr(2.718281828459045)


@pytest.mark.parametrize(
    ("system", "code", "label", "url"),
    [
        (
            "fred",
            "FEDFUNDS",
            "FRED FEDFUNDS",
            "https://fred.stlouisfed.org/series/FEDFUNDS",
        ),
        ("ilostat", "UNE_TUNE_A", "ILOSTAT UNE_TUNE_A", ""),
        ("unknown_system", "X1", "unknown_system X1", ""),
    ],
)
def test_history_source_label_and_url(
    system: str, code: str, label: str, url: str
) -> None:
    chain = _chain([_obs(2.1, "2026-01-01", source_system=system, source_code=code)])
    row = revisions.revision_history_rows([chain])[0]
    assert row["source"] == label
    assert row["source_url"] == url


def test_history_empty_chain_row_names_absence() -> None:
    empty = revisions.RevisionChain(
        country_iso3="USA",
        indicator_id="cpi_inflation",
        unit="percent",
        period=PERIOD,
        points=(),
        first_stored=None,
        latest_stored=None,
        n_vintages=0,
        status="empty",
        delta=None,
        timestamp_conflict=False,
    )
    row = revisions.revision_history_rows([empty])[0]
    assert row["revision"] == "unavailable (no stored vintage)"
    assert row["status"] == "empty"
    assert row["n_vintages"] == 0
    assert row["first_stored_vintage"] == "missing"
    assert row["first_stored_value"] == "missing"
    assert row["latest_stored_vintage"] == "missing"
    assert row["latest_stored_value"] == "missing"
    assert row["source_url"] == ""


# --- bar rows (None for unavailable; chart matches the history table) -----------------


def test_bar_keys_exact_and_ok_delta() -> None:
    rows = revisions.revision_bar_rows([_chain(OUT_OF_ORDER)])
    assert list(rows[0]) == ["period", "delta", "status", "unit"]
    assert rows[0] == {
        "period": PERIOD,
        "delta": 0.7,
        "status": "ok",
        "unit": "percent",
    }


def test_bar_unavailable_delta_none_never_zero() -> None:
    no_comparable = _chain([_obs(None, "2026-01-01"), _obs(2.8, "2026-02-01")])
    empty = revisions.RevisionChain(
        "USA",
        "cpi_inflation",
        "percent",
        PERIOD,
        (),
        None,
        None,
        0,
        "empty",
        None,
        False,
    )
    for chain in (_chain(SINGLE), no_comparable, empty):
        row = revisions.revision_bar_rows([chain])[0]
        assert row["delta"] is None
        assert row["delta"] != 0.0
        assert row["status"] == chain.status


def test_bar_matches_history_table() -> None:
    chains = revisions.build_revision_chains(
        [
            *OUT_OF_ORDER,
            _obs(2.1, "2026-01-01", period="2024-02-01"),
            _obs(None, "2026-01-01", period="2024-03-01"),
            _obs(2.8, "2026-02-01", period="2024-03-01"),
        ]
    )
    bars = revisions.revision_bar_rows(chains)
    history = revisions.revision_history_rows(chains)
    assert len(bars) == len(history) == len(chains) == 3
    for bar, row in zip(bars, history, strict=True):
        assert bar["period"] == row["period"]
        assert bar["status"] == row["status"]
        if bar["status"] == "ok":
            # Independent path: re-derive the delta from the TABLE's repr cells.
            assert bar["delta"] == float(
                Decimal(row["latest_stored_value"]) - Decimal(row["first_stored_value"])
            )
        else:
            assert bar["delta"] is None


# --- export CSV (one row PER POINT; exact header; repr; \r\n; QUOTE_MINIMAL) ----------


def test_export_one_row_per_point_repr_values_crlf() -> None:
    text = revisions.revision_export_csv([_chain(OUT_OF_ORDER)])
    assert text.split("\r\n")[0] == ",".join(revisions.REVISION_CSV_HEADER)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == list(revisions.REVISION_CSV_HEADER)
    assert len(rows) == 1 + 3  # header + one row PER VINTAGE POINT
    assert [r[5] for r in rows[1:]] == ["2.1", "2.4", "2.8"]  # repr, vintage order
    assert [r[4] for r in rows[1:]] == ["2026-01-01", "2026-02-01", "2026-03-01"]
    assert [r[13] for r in rows[1:]] == ["3", "3", "3"]
    assert [r[14] for r in rows[1:]] == ["0.7", "0.7", "0.7"]  # repeated per point
    assert text.count("\r\n") == 4
    assert "\n" not in text.replace("\r\n", "")
    assert text.endswith("\r\n")


def test_export_full_row_exact() -> None:
    text = revisions.revision_export_csv([_chain(OUT_OF_ORDER)])
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[1] == [
        "USA",
        "cpi_inflation",
        "percent",
        PERIOD,
        "2026-01-01",
        "2.1",
        "2026-01-01T00:00:00",
        "2026-01-01T00:00:00",
        "world_bank",
        WB_CPI_CODE,
        "synthetic",
        "official",
        "",
        "3",
        "0.7",
    ]


def test_export_unavailable_delta_empty() -> None:
    for obs in (SINGLE, [_obs(None, "2026-01-01"), _obs(2.8, "2026-02-01")]):
        text = revisions.revision_export_csv([_chain(obs)])
        rows = list(csv.reader(io.StringIO(text)))
        for row in rows[1:]:
            assert row[14] == ""  # None delta -> empty, never "0" or "None"


def test_export_missing_value_empty_reason_named() -> None:
    chain = _chain(
        [
            _obs(None, "2026-01-01", missing_reason="source_no_data"),
            _obs(2.8, "2026-02-01"),
        ]
    )
    rows = list(csv.reader(io.StringIO(revisions.revision_export_csv([chain]))))
    assert rows[1][5] == ""  # missing never zero-filled
    assert rows[1][12] == "source_no_data"
    assert rows[2][5] == "2.8"
    assert rows[2][12] == ""


def test_export_quote_minimal() -> None:
    chain = _chain(
        [
            _obs(None, "2026-01-01", missing_reason="source, no data"),
            _obs(2.8, "2026-02-01"),
        ]
    )
    text = revisions.revision_export_csv([chain])
    assert '"source, no data"' in text  # only the field that needs quoting
    assert '"2.8"' not in text
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[1][12] == "source, no data"


def test_export_multi_chain_full_audit_order() -> None:
    obs = [
        *OUT_OF_ORDER,
        _obs(5.0, "2026-09-10", period="2023-12-01"),
    ]
    chains = revisions.build_revision_chains(obs)
    rows = list(csv.reader(io.StringIO(revisions.revision_export_csv(chains))))
    assert len(rows) == 1 + 3 + 1  # every point of every chain
    # chains sort by period: the 2023-12-01 single-vintage chain comes FIRST.
    assert [r[3] for r in rows[1:]] == ["2023-12-01", PERIOD, PERIOD, PERIOD]
    assert rows[1][3] == "2023-12-01"
    assert rows[1][13] == "1"
    assert rows[1][14] == ""
    assert [r[3] for r in rows[2:]] == [PERIOD, PERIOD, PERIOD]
    assert [r[14] for r in rows[2:]] == ["0.7", "0.7", "0.7"]


# --- vintage coverage (the verified alternative for disjoint vintages) ----------------


def test_coverage_disjoint_gdp_spans_exact() -> None:
    assert revisions.vintage_coverage(_gdp_disjoint_obs()) == [
        {
            "indicator_id": "gdp_real_growth",
            "vintage": "2026-09-01",
            "n_periods": 11,
            "first_period": "2015-01-01",
            "last_period": "2025-01-01",
        },
        {
            "indicator_id": "gdp_real_growth",
            "vintage": "2026-09-10",
            "n_periods": 55,
            "first_period": "1960-01-01",
            "last_period": "2014-01-01",
        },
    ]


def test_coverage_sorted_by_indicator_vintage() -> None:
    obs = [
        _obs(1.0, "2026-09-10", indicator_id="gdp_real_growth"),
        _obs(1.0, "2026-09-10"),
        _obs(1.0, "2026-09-01"),
    ]
    coverage = revisions.vintage_coverage(obs)
    assert [(c["indicator_id"], c["vintage"]) for c in coverage] == [
        ("cpi_inflation", "2026-09-01"),
        ("cpi_inflation", "2026-09-10"),
        ("gdp_real_growth", "2026-09-10"),
    ]
    for c in coverage:
        assert list(c) == [
            "indicator_id",
            "vintage",
            "n_periods",
            "first_period",
            "last_period",
        ]


def test_coverage_counts_stored_missing_rows() -> None:
    obs = [
        _obs(None, "2026-09-10", period="2024-01-01", missing_reason="source_no_data"),
        _obs(2.1, "2026-09-10", period="2024-02-01"),
    ]
    assert revisions.vintage_coverage(obs) == [
        {
            "indicator_id": "cpi_inflation",
            "vintage": "2026-09-10",
            "n_periods": 2,
            "first_period": "2024-01-01",
            "last_period": "2024-02-01",
        }
    ]


def test_gdp_disjoint_vintages_never_form_a_revision_chain() -> None:
    chains = revisions.build_revision_chains(_gdp_disjoint_obs())
    assert len(chains) == 66  # 11 + 55 disjoint periods, one vintage each
    assert all(c.n_vintages == 1 for c in chains)
    assert all(c.status == "single_vintage" for c in chains)
    assert all(c.delta is None for c in chains)
    assert all(
        revisions.revision_delta_display(c) == "unavailable (single vintage)"
        for c in chains
    )


# --- no_multivintage_message (honest coverage explanation) -----------------------------


def test_message_single_vintage_names_count_and_rule() -> None:
    msg = revisions.no_multivintage_message(SINGLE)
    assert "No observation period has more than one stored vintage" in msg
    assert "1 stored vintage (2026-01-01)" in msg
    assert "at least 2 stored vintages of the SAME" in msg
    assert "unavailable - not zero" in msg


def test_message_real_shape_names_vintages_and_gdp_disjoint_spans() -> None:
    obs = [
        *_gdp_disjoint_obs(),
        _obs(
            4.0,
            "2026-09-01",
            indicator_id="policy_rate",
            source_system="fred",
            source_code="FEDFUNDS",
        ),
    ]
    msg = revisions.no_multivintage_message(obs)
    assert "2 stored vintages (2026-09-01, 2026-09-10)" in msg
    assert "No observation period has more than one stored vintage" in msg
    assert "gdp_real_growth stores two disjoint coverage spans" in msg
    assert "a verified alternative, never a revision chain" in msg
    assert "vintage 2026-09-01 covers 2015-01-01 to 2025-01-01 (11 periods)" in msg
    assert "vintage 2026-09-10 covers 1960-01-01 to 2014-01-01 (55 periods)" in msg
    assert "unavailable - not zero" in msg


def test_message_with_multivintage_present_stays_honest() -> None:
    msg = revisions.no_multivintage_message(OUT_OF_ORDER)
    assert "No observation period has more than one stored vintage" not in msg
    assert (
        "More than one stored vintage exists for 1 of 1 observation period group" in msg
    )
    assert "3 stored vintages: 2026-01-01, 2026-02-01, 2026-03-01" in msg


# --- units: pp for the percent family, the unit's own text otherwise -------------------


def test_percent_family_units_all_render_pp() -> None:
    for unit in sorted(PERCENT_UNITS):
        chain = _chain(
            [_obs(2.1, "2026-01-01", unit=unit), _obs(2.8, "2026-02-01", unit=unit)]
        )
        assert chain.delta == 0.7
        assert revisions.revision_delta_display(chain) == "+0.7 pp"


def test_non_percent_unit_suffix_is_the_unit_not_pp() -> None:
    for unit, expected in (
        ("index", "+0.7 index"),
        ("per_100_people", "+0.7 per 100 people"),
    ):
        chain = _chain(
            [_obs(2.1, "2026-01-01", unit=unit), _obs(2.8, "2026-02-01", unit=unit)]
        )
        assert chain.delta == 0.7  # the math is unit-independent
        assert revisions.revision_delta_display(chain) == expected
        assert "pp" not in revisions.revision_delta_display(chain)


# --- independent reference: hand Decimal deltas (no scipy/numpy) -----------------------


@pytest.mark.parametrize(
    ("first", "latest", "delta", "display"),
    [
        (2.1, 2.8, 0.7, "+0.7 pp"),
        (3.9, 4.1, 0.2, "+0.2 pp"),
        (0.1, 0.3, 0.2, "+0.2 pp"),
    ],
)
def test_hand_decimal_reference(
    first: float, latest: float, delta: float, display: str
) -> None:
    chain = _chain([_obs(first, "2026-01-01"), _obs(latest, "2026-02-01")])
    assert chain.delta == delta  # hand-derived exact Decimal result
    assert Decimal(str(chain.delta)) == Decimal(repr(latest)) - Decimal(repr(first))
    assert revisions.revision_delta_display(chain) == display


def test_decimal_math_beats_binary_float_subtraction() -> None:
    for first, latest in ((0.1, 0.3), (3.9, 4.1)):
        chain = _chain([_obs(first, "2026-01-01"), _obs(latest, "2026-02-01")])
        assert chain.delta == 0.2
        assert chain.delta != latest - first  # binary artifacts never reach the delta


def test_tiny_nonzero_revision_keeps_display_honesty() -> None:
    chain = _chain([_obs(2.1, "2026-01-01"), _obs(2.104, "2026-02-01")])
    assert chain.delta == 0.004
    assert revisions.revision_delta_display(chain) == "+<0.01 pp"  # never a fake "0 pp"


# --- engine purity + ownership boundary -------------------------------------------------


def test_module_source_has_no_forbidden_imports() -> None:
    source = Path(revisions.__file__).read_text(encoding="utf-8")
    assert "import streamlit" not in source
    assert "import plotly" not in source
    assert "import numpy" not in source
    forbidden = {"streamlit", "plotly", "numpy", "scipy"}
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & forbidden


def test_engine_defines_no_ui_prose_notes() -> None:
    # The UI disclosures belong to the frontend labels module (subagent A).
    for name in (
        "REVISION_NOTE",
        "FIRST_STORED_NOTE",
        "SINGLE_VINTAGE_NOTE",
        "NO_MULTIVINTAGE_NOTE",
        "CONFLICTING_TIMESTAMP_NOTE",
    ):
        assert not hasattr(revisions, name)
