"""Regression compatibility + display layer (unit U08; engine moved in R05).

The statistics engine - closed ``FIT_STATUSES`` vocabulary, the pinned
``COVARIANCE_ESTIMATOR`` / ``OLS_ASSUMPTIONS`` / ``SAMPLE_POLICY``
methodology text, the frozen ``RegressionFit`` / ``Window`` / ``WindowFit``
structures, the Student-t inverse (Lentz continued fraction + lgamma, no
scipy), OLS with compensated sums, the fitted line and the historical
window comparison - lives in ``analysis.research`` (the unified research
engine, audit A3) and is re-exported HERE with object identity preserved:
every name keeps its exact definition, signature and behavior (labels.py
imports the four methodology constants from here; charts.py imports
``fitted_line``).

What STAYS in this view layer is display/export shaping only:
``_REGRESSION_CSV_HEADER`` / ``_csv_cell`` / ``_fit_csv_cells`` /
``regression_export_csv`` (byte-identical output, assembly display
shaping) plus the NEW ``research_export_manifest`` wrapper delegating to
the engine's deterministic manifest. No streamlit/plotly/numpy/scipy
import; the module stays pure.

Governance (unchanged, enforced by the engine): undefined estimates are
labeled and suppressed (None), NEVER fabricated; no interval when df < 1;
association is DESCRIPTIVE, never causation.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections.abc import Sequence
from zipfile import ZipFile, ZipInfo

from macropulse.analysis.research import (
    _BETA_EPS,
    _BETA_FPMIN,
    _BETA_MAXIT,
    _PERFECT_FIT_NOTE,
    _STATUS_NOTES,
    CI_LEVEL,
    COVARIANCE_ESTIMATOR,
    FIT_STATUSES,
    OLS_ASSUMPTIONS,
    SAMPLE_POLICY,
    AggregationFact,
    AnnualPolicyFacts,
    CrossCountrySample,
    RegressionFit,
    Window,
    WindowFit,
    _betacf,
    _betai,
    compare_windows,
    default_windows,
    fit_ols,
    fit_sample,
    fitted_line,
    manifest_json,
    research_manifest,
    student_t_ppf_975,
)
from macropulse.views import pairing
from macropulse.views.assembly import MISSING, _fmt_value

# Re-exports (object identity preserved) + the display shaping kept here.
# The private engine helpers stay accessible for compatibility (declared
# in __all__ so they are explicit re-exports, never dead imports).
__all__ = [
    "CI_LEVEL",
    "COVARIANCE_ESTIMATOR",
    "FIT_STATUSES",
    "MISSING",
    "OLS_ASSUMPTIONS",
    "SAMPLE_POLICY",
    "_BETA_EPS",
    "_BETA_FPMIN",
    "_BETA_MAXIT",
    "_PERFECT_FIT_NOTE",
    "_STATUS_NOTES",
    "RegressionFit",
    "Window",
    "WindowFit",
    "_betacf",
    "_betai",
    "compare_windows",
    "default_windows",
    "fit_ols",
    "fit_sample",
    "fitted_line",
    "regression_export_csv",
    "research_archive",
    "research_export_manifest",
    "student_t_ppf_975",
]


# --- auditable export (visible == exported; full precision; None -> empty) ------

_REGRESSION_CSV_HEADER = (
    "scope",
    "label",
    "n",
    "status",
    "slope",
    "intercept",
    "pearson_r",
    "r_squared",
    "slope_std_err",
    "slope_ci_low",
    "slope_ci_high",
    "df",
    "ci_level",
    "actual_start_year",
    "actual_end_year",
)


def _csv_cell(value: float | None) -> str:
    """Full-precision cell text via assembly._fmt_value; None -> empty."""
    return "" if value is None else _fmt_value(value, None)


def _fit_csv_cells(fit: RegressionFit) -> list[str]:
    return [
        str(fit.n),
        fit.status,
        _csv_cell(fit.slope),
        _csv_cell(fit.intercept),
        _csv_cell(fit.pearson_r),
        _csv_cell(fit.r_squared),
        _csv_cell(fit.slope_std_err),
        _csv_cell(fit.slope_ci_low),
        _csv_cell(fit.slope_ci_high),
        str(fit.df),
        _csv_cell(fit.ci_level),
    ]


def regression_export_csv(
    sample: pairing.PairSample,
    fit: RegressionFit,
    window_fits: Sequence[WindowFit],
) -> str:
    """Regression CSV: one "full" row + one row per window (order kept).

    Exact pinned header; csv writer defaults (\\r\\n terminator,
    QUOTE_MINIMAL); values full-precision repr; None -> the empty string.
    The full row's actual years are the sample's matched Y span (empty when
    no pairs). NO causal field - the export is descriptive.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_REGRESSION_CSV_HEADER)
    matched = sample.matched_y_periods
    full_start = int(matched[0][:4]) if matched else None
    full_end = int(matched[-1][:4]) if matched else None
    title = f"{sample.x_indicator}~{sample.y_indicator}"
    if isinstance(sample, CrossCountrySample):
        title = f"{sample.countries[0]} {sample.x_indicator}~{sample.y_country_iso3} {sample.y_indicator}"
    writer.writerow(
        ["full", title]
        + _fit_csv_cells(fit)
        + [_csv_cell(full_start), _csv_cell(full_end)]
    )
    for window_fit in window_fits:
        writer.writerow(
            ["window", window_fit.window.label]
            + _fit_csv_cells(window_fit.fit)
            + [
                _csv_cell(window_fit.actual_start_year),
                _csv_cell(window_fit.actual_end_year),
            ]
        )
    return buf.getvalue()


def research_export_manifest(
    sample: pairing.PairSample,
    fit: RegressionFit,
    window_fits: Sequence[WindowFit],
    *,
    snapshot: str | None = None,
    code_sha: str | None = None,
    pairs_csv: str | None = None,
    regression_csv: str | None = None,
    aggregation_facts: Sequence[AggregationFact] = (),
    annual_policy_facts: AnnualPolicyFacts | None = None,
    x_sources: Sequence[str] = (),
    y_sources: Sequence[str] = (),
) -> str:
    """The canonical research-manifest JSON for one sample + fit (R05).

    Thin delegation to ``analysis.research.research_manifest`` +
    ``manifest_json``: the sha256 of each EXACT legacy CSV text is recorded
    when the text is passed (else null - never fabricated), SEPARATELY
    from code_sha. Deterministic: no clock reads; unknown values are null.
    """
    pairs_sha = (
        hashlib.sha256(pairs_csv.encode("utf-8")).hexdigest()
        if pairs_csv is not None
        else None
    )
    regression_sha = (
        hashlib.sha256(regression_csv.encode("utf-8")).hexdigest()
        if regression_csv is not None
        else None
    )
    manifest = research_manifest(
        sample,
        fit,
        window_fits=window_fits,
        aggregation_facts=aggregation_facts,
        annual_policy_facts=annual_policy_facts,
        x_sources=x_sources,
        y_sources=y_sources,
        snapshot=snapshot,
        code_sha=code_sha,
        pairs_csv_sha256=pairs_sha,
        regression_csv_sha256=regression_sha,
    )
    return manifest_json(manifest)


def research_archive(pairs_csv: str, regression_csv: str, manifest: str) -> bytes:
    """Package the exact legacy downloads together, with deterministic metadata."""
    files = {
        "pairs": pairs_csv.encode("utf-8"),
        "regression": regression_csv.encode("utf-8"),
    }
    expected = {key: hashlib.sha256(data).hexdigest() for key, data in files.items()}
    if json.loads(manifest)["csv_sha256"] != expected:
        raise ValueError("CSV content does not match the research manifest")
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(ZipInfo(name + ".csv"), data)
        archive.writestr(ZipInfo("manifest.json"), manifest.encode("utf-8"))
    return buffer.getvalue()
