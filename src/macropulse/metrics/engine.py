"""Derived-metric engine (unit S08).

Glue between the normalized store and the derived store:
- ``latest_vintage_series`` reads one (indicator, country) series at its
  LATEST vintage per period (S07 superseded semantics) as transform input;
- ``persist_derived`` writes computed values to ``derived_metrics`` with
  full lineage (input observation ids in the ``inputs`` JSON) and records
  the formula definition in ``metric_versions``.

Metric key convention: ``{indicator_id}.{formula_name}`` e.g.
``cpi_inflation.yoy``. Identity is (metric_key, country, period) per the
S03 contract; a derived value is written only when computable (the
schema's NOT NULL value). Missing outputs stay in the returned list with
their reasons - the derived layer never fabricates a row for them, and
whether a value should exist is derivable from source coverage.
"""

from __future__ import annotations

from datetime import date

from macropulse.db.models import (
    DerivedMetric,
    MetricVersion,
    NormalizedObservation,
    SourceCatalogEntry,
)
from macropulse.metrics.transforms import FORMULAS, DerivedPoint, SeriesPoint
from macropulse.selection import select_observations


class DeriveError(RuntimeError):
    """Raised when derived persistence violates the rules."""


def latest_vintage_records(
    session, indicator_id: str, country_iso3: str
) -> list[NormalizedObservation]:
    """Latest-vintage ORM rows for one (indicator, country), period order.

    Same current-view semantics as ``latest_vintage_series`` but returns
    the full rows (evidence_label, vintage, quality_grade) for consumers
    that need them - e.g. the S09 publication gates.
    """
    return [
        entry["record"]
        for entry in selected_inputs(session, indicator_id, country_iso3)
    ]


def selected_inputs(session, indicator_id: str, country_iso3: str) -> list[dict]:
    """One read supplies computation, gate checks and exact observation lineage."""
    obs = NormalizedObservation
    pairs = (
        session.query(obs, SourceCatalogEntry)
        .join(SourceCatalogEntry, obs.source_id == SourceCatalogEntry.id)
        .populate_existing()
        .filter(obs.indicator_id == indicator_id, obs.country_iso3 == country_iso3)
    )
    return select_observations(
        {
            "indicator_id": indicator_id,
            "country_iso3": country_iso3,
            "period": r.period.isoformat(),
            "vintage": r.vintage.isoformat(),
            "source": {"system": ref.system, "code": ref.code, "role": ref.role},
            "unit": r.unit,
            "frequency": r.frequency,
            "seasonal_adjustment": r.seasonal_adjustment,
            "record": r,
        }
        for r, ref in pairs
    )


def series_points(records):
    return [
        SeriesPoint(
            period=row.period,
            value=float(row.value) if row.value is not None else None,
            missing_reason=row.missing_reason,
        )
        for row in records
    ]


def latest_vintage_series(
    session, indicator_id: str, country_iso3: str
) -> list[SeriesPoint]:
    """Latest-vintage points for one (indicator, country), period order.

    Reads all vintages and keeps, per period, the newest one (revision
    transparency: superseded vintages stay in the store; transforms
    consume the current view). NULL values pass through with their
    missing_reason so transforms surface them honestly.
    """
    return series_points(latest_vintage_records(session, indicator_id, country_iso3))


def observation_id_map(
    session, indicator_id: str, country_iso3: str
) -> dict[date, int]:
    """Latest-vintage observation id per period (for lineage recording)."""
    return {
        r.period: r.id
        for r in latest_vintage_records(session, indicator_id, country_iso3)
    }


def persist_derived(
    session,
    metric_key: str,
    country_iso3: str,
    derived: list[DerivedPoint],
    formula_name: str,
    id_map: dict[date, int],
    version: str = "v1",
) -> list[DerivedMetric]:
    """Write computable derived points to ``derived_metrics``.

    ``id_map`` maps input periods to normalized observation ids (lineage).
    Only points with a value are written; missing points are skipped by
    design (the schema forbids NULL derived values and we never fabricate
    one). Each written row also gets a ``metric_versions`` row carrying
    the formula definition text (idempotent per (metric, version)).
    """
    if formula_name not in FORMULAS:
        raise DeriveError(
            f"unknown formula {formula_name!r}; definitions live in FORMULAS"
        )

    written: list[DerivedMetric] = []
    for point in derived:
        if point.value is None:
            continue  # explicit non-fabrication: no row for missing outputs
        if any(p not in id_map for p in point.input_periods):
            raise DeriveError("Missing input observation identity")
        input_ids = sorted(id_map[p] for p in point.input_periods)
        row = DerivedMetric(
            metric_key=metric_key,
            country_iso3=country_iso3,
            period=point.period,
            value=point.value,
            formula_ref=formula_name,
            inputs={"observation_ids": input_ids},
        )
        row.versions.append(
            MetricVersion(
                version=version,
                definition=FORMULAS[formula_name],
            )
        )
        session.add(row)
        written.append(row)
    session.flush()
    return written


__all__ = [
    "DeriveError",
    "latest_vintage_records",
    "latest_vintage_series",
    "observation_id_map",
    "persist_derived",
    "selected_inputs",
    "series_points",
]
