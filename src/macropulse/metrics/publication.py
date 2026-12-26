"""Publish a single robust-z window and archive every transition."""

from sqlalchemy.orm import selectinload

from macropulse.db.models import DerivedMetric, MetricPublication, MetricVersion
from macropulse.metrics.engine import persist_derived
from macropulse.metrics.transforms import FORMULAS


def _record(session, row, status, reasons=()):
    session.add(
        MetricPublication(
            metric_key=row.metric_key,
            country_iso3=row.country_iso3,
            period=row.period,
            status=status,
            snapshot={
                "value": str(row.value),
                "formula": row.formula_ref,
                "inputs": row.inputs,
                "definitions": [
                    {"version": v.version, "definition": v.definition}
                    for v in row.versions
                ],
                "reasons": list(reasons),
            },
        )
    )


def publish_series(session, metric_key, country_iso3, standardized, selected, reasons):
    """Replace only the selected window. Preserve the last valid input on hold."""
    rows = (
        session.query(DerivedMetric)
        .options(selectinload(DerivedMetric.versions))
        .filter_by(metric_key=metric_key, country_iso3=country_iso3)
        .populate_existing()
        .all()
    )
    existing = {r.period: r for r in rows}
    inputs = {e["record"].period: e for e in selected}
    id_map = {d: e["record"].id for d, e in inputs.items()}
    # A robust window can include unobserved calendar slots. Record each
    # absence explicitly, and require an ID for every observation used.
    to_insert = [
        p
        for p in standardized
        if p.value is not None and p.period not in existing
    ]
    additions = {
        r.period: r
        for r in persist_derived(
            session, metric_key, country_iso3, to_insert, "robust_z", id_map
        )
    }
    valid = set()
    missing = {}
    new = unchanged = replaced = 0
    for point in standardized:
        if point.value is None:
            missing[point.period] = point.missing_reason
            continue
        valid.add(point.period)
        lineage = []
        for d in point.window_periods or point.input_periods:
            if d not in inputs:
                lineage.append(
                    {"period": d.isoformat(), "missing_reason": "period_absent"}
                )
                continue
            evidence = inputs[d]
            record = evidence["record"]
            lineage.append(
                {k: v for k, v in evidence.items() if k != "record"}
                | {
                    "value": None if record.value is None else str(record.value),
                    "missing_reason": record.missing_reason,
                    "evidence_label": record.evidence_label,
                    "release_time": record.release_time.isoformat(),
                    "retrieval_time": record.retrieval_time.isoformat(),
                    "quality_grade": record.quality_grade,
                }
            )
        prior = existing.get(point.period)
        if prior is not None:
            current=max(prior.versions,key=lambda v:(v.created_at,v.version),default=None)
            definition_matches=current is not None and current.definition==FORMULAS["robust_z"]
            if (
                prior.published
                and definition_matches
                and float(prior.value) == point.value
                and prior.inputs.get("observations") == lineage
                and prior.formula_ref == "robust_z"
                and prior.inputs.get("definition") == FORMULAS["robust_z"]
            ):
                unchanged += 1
                continue
            if "observations" not in prior.inputs:
                _record(session, prior, "legacy")
            # The previous point is already archived. Keep the current row ID
            # and all existing formula definitions when refreshing its value.
            if not definition_matches:
                versions = {v.version for v in prior.versions}
                n = len(versions) + 1
                while f"v{n}" in versions:
                    n += 1
                prior.versions.append(
                    MetricVersion(version=f"v{n}", definition=FORMULAS["robust_z"])
                )
            prior.value = point.value
            prior.formula_ref = "robust_z"
            prior.published = True
            row = prior
            replaced += 1
        else:
            row = additions[point.period]
            new += 1
        row.inputs = {
            "observation_ids": sorted(
                id_map[p] for p in point.input_periods
            ),
            "observations": lineage,
            "definition": FORMULAS["robust_z"],
        }
        _record(session, row, "published")
    for period, row in existing.items():
        if period in valid or not row.published:
            continue
        row.published = False
        _record(
            session,
            row,
            "held" if reasons else "unavailable",
            reasons or (missing.get(period, "period_absent"),),
        )
    return new, unchanged, replaced
