"""GDP-level (constant LCU) view helpers (unit U15, GDP data line).

Pure view-model builders for the ``gdp_real_level`` indicator (World Bank
``NY.GDP.MKTP.KN``, "GDP (constant LCU)", annual, not seasonally adjusted):
a per-economy coverage table, the relative-growth legend note and a
same-base sample CSV. Everything here is a deterministic function of the
served observation records - no I/O, no clock reads, no streamlit/plotly
imports - so it tests as data, like the rest of the view layer.

The indexing MATH stays the frozen U06 engine (``views.indexing``): ONE
common base period for every selected country, each economy rebased to its
OWN value there (= 100.0 EXACTLY), I(t) = 100 * X(t) / X(base) at full
precision, missing raw stays None, duplicates resolve by max vintage. This
module REUSES that engine (``indexed_export_csv`` verbatim; the same
latest-vintage resolution for coverage) and never reimplements it.

Governance carried into the GDP-level structures:

- ``gdp_real_level`` is DISTINCT from ``gdp_real_growth`` (WB annual %
  change) and ``gdp_real_level_usa`` (U14 FRED GDPC1 quarterly SAAR
  chained-2017 USD) - levels, growth rates and the US-only pilot are three
  different measures and never interchangeable;
- raw constant-LCU levels are in DIFFERENT national currencies and are NOT
  comparable across countries as economy size; only the common-base index
  measures each economy's OWN relative growth (``GDP_RELATIVE_GROWTH_NOTE``);
- the constant-price reference year may differ by economy (WB rebases
  constant-price series periodically); the INDEX base year is COMMON;
- a missing year stays missing - named with its reason, never zero-filled,
  never interpolated; source-confirmed NULL rows (``wb_missing_value``)
  and grid periods with no row at all (``no_record``) stay distinct facts;
- the source code and unit are catalog-anchored (single source of truth),
  and countries outside ``country_order`` are ignored.

Input contract (mirrors ``views.indexing`` / ``views.assembly``): the
client's ``observations(..., latest_vintage=True)`` payload for ONE
indicator (``gdp_real_level``), shaped like the service's ObservationOut.
"""

from __future__ import annotations

from macropulse.catalog import CATALOG
from macropulse.views.indexing import _resolve_latest, indexed_export_csv

GDP_INDICATOR_ID = "gdp_real_level"

_GDP_INDICATOR = next(i for i in CATALOG if i.indicator_id == GDP_INDICATOR_ID)
# Catalog-anchored indicator facts (never re-typed): WB NY.GDP.MKTP.KN and
# the constant_local_currency unit token.
GDP_SOURCE_CODE = _GDP_INDICATOR.primary_source.code
GDP_UNIT = _GDP_INDICATOR.unit

# The legend note (U15 contract): the index measures RELATIVE GROWTH from a
# common base; comparing economy size across different local currencies is
# forbidden. The dashboard renders this verbatim next to the GDP-level
# chart; the tests pin it word-for-word.
GDP_RELATIVE_GROWTH_NOTE = (
    "Relative growth, not economy size: each curve is that economy's OWN "
    "real GDP (constant LCU) indexed to 100 at one COMMON base year - "
    "I(t) = 100 × GDP(t) / GDP(base) - so the chart compares relative growth "
    "paths from a shared reference, not levels. Raw constant-LCU levels are "
    "in DIFFERENT national currencies and MUST NOT be compared across "
    "countries as economy size. The constant-price reference year may differ "
    "by economy, but the INDEX base year is common to every selected economy. "
    "Missing years stay missing - never zero-filled."
)


def gdp_level_coverage_rows(
    observations: list[dict], country_order: list[str]
) -> list[dict]:
    """Per-economy GDP-level coverage, one row per country in ``country_order``.

    Row keys (deterministic, country_order order; a selected country with
    no rows keeps its row - never silently dropped):

    - ``country``: the ISO3 code;
    - ``source_code`` / ``unit``: the catalog-anchored indicator facts
      (``NY.GDP.MKTP.KN`` / ``constant_local_currency``);
    - ``observed_years``: count of distinct periods with a non-None value
      (latest-vintage resolution - duplicates resolve by MAX vintage, the
      engine's rule);
    - ``first_observed`` / ``last_observed``: the observed year span
      (ISO period strings), None when nothing is observed;
    - ``served_years``: count of distinct served periods (NULL rows included);
    - ``missing_years``: ``[{"period", "reason"}]`` for every served NULL
      row, sorted by period; reason is the row's ``missing_reason`` or
      ``"no reason recorded"`` - a source-confirmed gap, never zero;
    - ``no_record_years``: the union-grid periods (across the SELECTED
      countries) where this country has NO row at all, sorted - a
      retrieval/recording gap, kept distinct from source-confirmed NULLs.

    Countries outside ``country_order`` are ignored (their periods never
    extend the grid). Pure: no value is rounded, converted, imputed or
    zero-filled; the served records are never mutated.
    """
    latest = _resolve_latest(observations)
    selected = set(country_order)
    by_country: dict[str, list[dict]] = {c: [] for c in country_order}
    for (country, _period), o in latest.items():
        if country in selected:
            by_country[country].append(o)
    for rows in by_country.values():
        rows.sort(key=lambda o: o["period"])
    grid = sorted({o["period"] for rows in by_country.values() for o in rows})

    coverage = []
    for country in country_order:
        rows = by_country[country]
        observed = [o for o in rows if o["value"] is not None]
        recorded = {o["period"] for o in rows}
        coverage.append(
            {
                "country": country,
                "source_code": GDP_SOURCE_CODE,
                "unit": GDP_UNIT,
                "observed_years": len(observed),
                "first_observed": observed[0]["period"] if observed else None,
                "last_observed": observed[-1]["period"] if observed else None,
                "served_years": len(rows),
                "missing_years": [
                    {
                        "period": o["period"],
                        "reason": o["missing_reason"] or "no reason recorded",
                    }
                    for o in rows
                    if o["value"] is None
                ],
                "no_record_years": [p for p in grid if p not in recorded],
            }
        )
    return coverage


def gdp_indexed_sample_csv(
    observations: list[dict], country_order: list[str], base_period: str
) -> str:
    """Same-base GDP-level sample CSV - the U06 export, indicator pinned.

    REUSES ``indexed_export_csv`` verbatim with ``indicator_id`` fixed to
    ``gdp_real_level`` (the math is never reimplemented here): long format,
    one row per (selected country with served rows, served period) sorted
    country_order then period; raw and indexed values at full precision;
    the constant ``base_period`` and each country's OWN ``base_value``
    (repr) on every row; missing named with its reason, never blank or
    zero; full provenance. Raises ValueError when ``base_period`` is not
    an eligible common base (every selected country observed and strictly
    positive there) - the engine's guard, unchanged.
    """
    return indexed_export_csv(
        observations, country_order, base_period, GDP_INDICATOR_ID
    )
