"""Paired-sample compatibility + display layer (unit U07; engine moved in R05).

The computation core - closed vocabularies, paired structures, catalog
metadata, vintage resolution, transform-before-pairing, the documented
annual-mean aggregation and the preset registry - lives in
``analysis.research`` (the unified research engine, audit A3) and is
re-exported HERE with object identity preserved: every public name keeps
its exact definition, signature and behavior, so existing callers and
pins are unchanged. ``_resolve_latest`` remains accessible here as the
thin delegation to the shared ``analysis.vintage.resolve_latest``
selector (R04/E4).

What STAYS in this view layer is display/export shaping only:
``_PAIR_CSV_HEADER`` / ``pair_export_csv`` (one row per point, full
precision), ``pair_matrix_rows`` and ``exclusion_rows`` (the assembly
``_fmt_value`` / MISSING display shaping). No streamlit/plotly/DB import;
the module stays pure - a deterministic function of the served records.

Governance (unchanged, enforced by the engine): transform BEFORE pairing
on EXACT calendar keys; a pair exists only when BOTH legs are observed;
missing is never zero-filled or interpolated; one max-vintage row per
(country, period); incompatible frequencies pair only through the
DOCUMENTED annual_mean aggregation; units/dates/vintage/evidence/quality
travel untouched; values stay full precision (rounding is display-time).
"""

from __future__ import annotations

import csv
import io

from macropulse.analysis.research import (
    _CATALOG_BY_ID,
    AGGREGATION_ANNUAL_MEAN,
    EXCLUSION_REASONS,
    PAIR_PRESETS,
    PAIR_TRANSFORM_LABELS,
    PAIR_TRANSFORMS,
    SAMPLE_MODE_LABELS,
    SAMPLE_MODES,
    VINTAGE_POLICY,
    CrossCountrySample,
    PairedPoint,
    PairExclusion,
    PairSample,
    _catalog_entry,
    _leg_failure,
    _legs_by_country,
    _observed_year_counts,
    _resolve_latest,
    _transformed_leg,
    aggregate_annual_mean,
    build_pair_sample,
    frequencies_compatible,
    indicator_frequency,
    indicator_unit,
    pair_transform_for_label,
    preset_for_key,
    sample_mode_for_label,
)
from macropulse.views.assembly import MISSING, _fmt_value

# Re-exports (object identity preserved) + the display shaping kept here.
# The private engine helpers stay accessible for compatibility (declared
# in __all__ so they are explicit re-exports, never dead imports).
__all__ = [
    "AGGREGATION_ANNUAL_MEAN",
    "EXCLUSION_REASONS",
    "PAIR_PRESETS",
    "PAIR_TRANSFORMS",
    "PAIR_TRANSFORM_LABELS",
    "SAMPLE_MODES",
    "SAMPLE_MODE_LABELS",
    "VINTAGE_POLICY",
    "_CATALOG_BY_ID",
    "PairExclusion",
    "PairSample",
    "PairedPoint",
    "_catalog_entry",
    "_leg_failure",
    "_legs_by_country",
    "_observed_year_counts",
    "_resolve_latest",
    "_transformed_leg",
    "aggregate_annual_mean",
    "build_pair_sample",
    "exclusion_rows",
    "frequencies_compatible",
    "indicator_frequency",
    "indicator_unit",
    "pair_export_csv",
    "pair_matrix_rows",
    "pair_transform_for_label",
    "preset_for_key",
    "sample_mode_for_label",
]


# --- display/export shaping (one row per point; exclusions stay separate) -------

_PAIR_CSV_HEADER = (
    "country_iso3",
    "x_period",
    "y_period",
    "x_value",
    "y_value",
    "x_unit",
    "y_unit",
    "x_vintage",
    "y_vintage",
    "x_evidence_label",
    "y_evidence_label",
    "x_quality_grade",
    "y_quality_grade",
    "x_transform",
    "y_transform",
    "lag_steps",
    "frequency",
    "mode",
    "aggregation",
    "x_aggregation_n",
    "y_aggregation_n",
)


def pair_export_csv(sample: PairSample) -> str:
    """Long-format pairs CSV: ONE data row PER POINT (visible == exported).

    Exact pinned header; csv writer defaults (\\r\\n terminator,
    QUOTE_MINIMAL); values full-precision repr; aggregation and the
    aggregation counts are the empty string when None. NO exclusion rows
    here - exclusions are displayed separately; the pairs CSV is exactly
    the points.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)
    dual = isinstance(sample, CrossCountrySample)
    header = (
        ("x_country_iso3", "y_country_iso3") + _PAIR_CSV_HEADER[1:]
        if dual
        else _PAIR_CSV_HEADER
    )
    writer.writerow(header)
    for p in sample.points:
        writer.writerow(
            [
                p.country_iso3,
                *([sample.y_country_iso3] if dual else []),
                p.x_period,
                p.y_period,
                repr(p.x_value),
                repr(p.y_value),
                p.x_unit,
                p.y_unit,
                p.x_vintage,
                p.y_vintage,
                p.x_evidence_label,
                p.y_evidence_label,
                p.x_quality_grade,
                p.y_quality_grade,
                p.x_transform,
                p.y_transform,
                p.lag_steps,
                p.frequency,
                p.mode,
                p.aggregation if p.aggregation is not None else "",
                p.x_aggregation_n if p.x_aggregation_n is not None else "",
                p.y_aggregation_n if p.y_aggregation_n is not None else "",
            ]
        )
    return buf.getvalue()


def pair_matrix_rows(sample: PairSample) -> list[dict]:
    """Text-equivalent matched-dates table: one row per point, repr cells."""
    return [
        {
            "country_iso3": p.country_iso3,
            **(
                {"y_country_iso3": sample.y_country_iso3}
                if isinstance(sample, CrossCountrySample)
                else {}
            ),
            "x_period": p.x_period,
            "y_period": p.y_period,
            "x_value": _fmt_value(p.x_value, None),
            "y_value": _fmt_value(p.y_value, None),
            "x_unit": p.x_unit,
            "y_unit": p.y_unit,
            "x_vintage": p.x_vintage,
            "y_vintage": p.y_vintage,
            "x_evidence_label": p.x_evidence_label,
            "y_evidence_label": p.y_evidence_label,
            "x_quality_grade": p.x_quality_grade,
            "y_quality_grade": p.y_quality_grade,
        }
        for p in sample.points
    ]


def exclusion_rows(sample: PairSample) -> list[dict]:
    """One row per exclusion; an unapplicable period renders MISSING."""
    return [
        {
            "country_iso3": e.country_iso3,
            "y_period": e.y_period or MISSING,
            "x_period": e.x_period if e.x_period is not None else MISSING,
            "leg": e.leg,
            "reason": e.reason,
            "detail": e.detail,
        }
        for e in sample.exclusions
    ]
