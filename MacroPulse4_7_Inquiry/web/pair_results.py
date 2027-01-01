"""Project public pair evidence and keep the raw calculation files independent."""

from base64 import b64encode
from dataclasses import asdict

from macropulse.analysis import research as lab
from macropulse.analysis.inference import infer
from macropulse.analysis.lag_comparison import inference_record
from macropulse.analysis.pair_evidence import (
    public_sources,
    sample_views,
    view_evidence,
    visible_fit,
    visible_window,
)
from macropulse.features import stability
from macropulse.views import pairing, regression
from macropulse.views.naming import unit_display


def presentation(run, annual_policy):
    """Use identical labels, exclusions and refits for live and verified runs."""
    sample = run.sample
    fit = visible_fit(run.fit, sample.points)
    views, _ = sample_views(sample, fit)
    return fit, {
        "sources": [public_sources(run.x_sources), public_sources(run.y_sources)],
        "evidence": {
            name: view_evidence(sample, points, estimate, annual_policy)
            for name, (points, estimate) in views.items()
        },
    }


def _downloads(data, run, wf):
    # The ZIP, CSVs and hashes must use the original fit, even when it is
    # unsuitable for interpretation in the UI.
    sample, fit = run.sample, run.fit
    pairs = pairing.pair_export_csv(sample)
    regression_csv = regression.regression_export_csv(sample, fit, wf)
    manifest = regression.research_export_manifest(
        sample,
        fit,
        wf,
        snapshot=data.revision,
        code_sha=getattr(data, "code_sha", None),
        pairs_csv=pairs,
        regression_csv=regression_csv,
        aggregation_facts=run.aggregation_facts,
        annual_policy_facts=run.annual_policy_facts,
        x_sources=run.x_sources,
        y_sources=run.y_sources,
    )
    return {
        "research.zip": b64encode(
            regression.research_archive(pairs, regression_csv, manifest)
        ).decode("ascii"),
        "pairs.csv": pairs,
        "regression.csv": regression_csv,
        "manifest.json": manifest,
    }


def _window(w, points):
    estimate = visible_window(w, points)
    return {
        "window": w.window.label,
        "first": w.actual_start_year,
        "last": w.actual_end_year,
        "n": w.fit.n,
        "slope": estimate.slope,
        "ci_low": estimate.slope_ci_low,
        "ci_high": estimate.slope_ci_high,
        "r_squared": estimate.r_squared,
        "status": estimate.status,
    }


def _axis(transform, unit):
    if transform == "yoy":
        return "YoY %"
    if transform == "pp_change":
        return "change in pp"
    return unit_display(unit)


def project(data, run, windows):
    sample, request = run.sample, run.request
    wf, spans, warning = windows
    fit, evidence = presentation(run, request.annual_policy)
    return {
        "sampleId": lab.sample_identity(sample),
        **evidence,
        "fit": asdict(fit),
        "spans": spans,
        "warning": warning,
        "windows": [_window(w, sample.points) for w in wf],
        "line": lab.fitted_line(fit, [pt.x_value for pt in sample.points]),
        "axes": [
            _axis(request.x_transform, sample.x_unit),
            _axis(request.y_transform, sample.y_unit),
        ],
        "frequency": sample.frequency,
        "request": asdict(request),
        "points": [asdict(pt) for pt in sample.points],
        "excluded": pairing.exclusion_rows(sample),
        "downloads": _downloads(data, run, wf),
    }


def add_stability(data, run, answer):
    sample = run.sample
    if not stability.eligible(sample):
        return
    desc = stability.research_tools().get(stability.FEATURE_ID)
    result = desc.loader(answer["points"], run=run)
    answer["stability"] = {
        "split": result.parameters["split"],
        "windows": result.values,
        "summary": result.text_summary,
        "warnings": result.warnings,
        "exploratory": result.parameters["exploratory"],
    }
    doc = inference_record(
        run,
        infer(sample, covariance="hac", fit=run.fit),
        data.revision,
        getattr(data, "code_sha", None),
    )
    if run.fit.n < 10:
        doc.pop("fit")
        doc.pop("inference")
    answer["downloads"]["stability.json"] = lab.canonical_json(
        {
            "version": "stability-v1",
            "sample": doc,
            "specification": result.parameters,
            "windows": result.values,
            "warnings": result.warnings,
        }
    )
