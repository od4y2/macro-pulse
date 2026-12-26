"""Read-only F07 projections of the classic research and release engines.

One immutable batch supplies every observation, table, fit and download.
The batch identifier is local provenance, never an upstream revision or release.
"""

from __future__ import annotations

from base64 import b64encode
from dataclasses import asdict, replace
from datetime import date, datetime

from macropulse.analysis import research as lab
from macropulse.analysis.inference import infer
from macropulse.analysis.lag_comparison import (
    compare_lags,
    export_inference,
    inference_record,
)
from macropulse.analysis.pair_evidence import (
    public_sources,
    sample_views,
    view_evidence,
    visible_fit,
    visible_window,
)
from macropulse.analysis.policy import demonstration
from macropulse.analysis.vintage import VintageConflictError, latest_by_indicator
from macropulse.features import TIMELINE_EVENT_TYPES, build_timeline, stability
from macropulse.features.research_cases import build_default_case_registry
from macropulse.report.case_export import build_report
from macropulse.views import pairing, regression, replay, revisions, vintage_archive
from macropulse.views.assembly import provenance_rows
from macropulse.views.naming import unit_display
from macropulse.views.overview import PERCENT_UNITS
from web.admission import CAT, audit_rows
from web.factors import study as factor_study

CASES = build_default_case_registry()
ADMISSION_BLOCK_NOTICE = "Observation admission failed. Calculations and exports are unavailable for this selection."
PUBLICATION_DESCRIPTION_NOTICE = "Observations with unknown publication timing support descriptive analysis by observation period only."
PUBLICATION_DAY_NOTICE = "Replay uses the official publication day and does not establish an intraday release time or local collection."
STORED_VINTAGE_NOTICE = "Stored history is indexed by vintage. Local collection dates are recorded separately."


def _day(params, name):
    if params.get(name):
        value = date.fromisoformat(params[name])
        if value.isoformat() != params[name]:
            raise ValueError("Expected an ISO calendar day")
        return value
    return None


def _int(value, low=0, high=120):
    if not value.isdecimal() or not low <= int(value) <= high:
        raise ValueError("Integer outside the allowed range")
    return int(value)


def _admission(data, rows):
    records = audit_rows(rows, data.batch_id)
    result = {"admission": records}
    if any(not record["admitted"] for record in records):
        result["notice"] = ADMISSION_BLOCK_NOTICE
    elif any(not record["publication_eligible"] for record in records):
        result["publicationNotice"] = PUBLICATION_DESCRIPTION_NOTICE
    return result


def _publication_rows(rows, records):
    return [
        row
        if record["publication_eligible"]
        else {**row, "release_time": row["retrieval_time"]}
        for row, record in zip(rows, records, strict=True)
    ]


def _at_day(records, cutoff):
    for record in records:
        published, collected = record["publication"], record["first_collected"]
        record["published_by_cutoff"] = (
            datetime.fromisoformat(published).date() <= cutoff
            if cutoff and published and record["publication_eligible"]
            else None
        )
        record["collected_by_cutoff"] = (
            datetime.fromisoformat(collected).date() <= cutoff
            if cutoff and collected
            else None
        )


def _provenance(data, p):
    country, key = p["country"], p.get("metric")
    if key not in data.meta or key not in CAT:
        raise ValueError("Unknown indicator")
    obs = [
        r
        for r in data.rows
        if r["indicator_id"] == key and r["country_iso3"] == country
    ]
    admission = _admission(data, obs)
    if "notice" in admission:
        return admission
    obs = [{**r, "release_time": r.get("release_time")} for r in obs]
    full = provenance_rows(obs)
    if not full:
        return {"notice": "No stored observations for this economy and indicator."}
    if any("conflict_reason" in r for r in full):
        return {
            "notice": "Stored rows conflict. Revision and replay exports are unavailable.",
            "full": full,
        }

    cutoff = _day(p, "cutoff")
    _at_day(admission["admission"], cutoff)
    first, last = _day(p, "from"), _day(p, "to")
    event = p.get("event")
    if (first and last and first > last) or (
        event and event not in TIMELINE_EVENT_TYPES
    ):
        raise ValueError("Invalid timeline filter")
    public_obs = _publication_rows(obs, admission["admission"])
    result = replay.replay_at_cutoff(public_obs, cutoff)
    archive = vintage_archive.archive_at_cutoff(obs, cutoff)
    chains = revisions.build_revision_chains(obs)
    timeline = build_timeline(
        public_obs,
        data.meta,
        CAT,
        economy=country,
        indicator_id=key,
        date_from=first,
        date_to=last,
        event_types=[event] if event else None,
    )
    marks = vintage_archive.vintage_marks(obs)
    multi = [m for m in marks if m["n_vintages"] > 1]
    choices = [m["period"] for m in multi]
    comparison = []
    period = None
    if p.get("period") and p["period"] not in choices:
        raise ValueError("Unknown revision period")
    if multi:
        changed = [m for m in multi if m["n_value_changes"]]
        period = p.get("period") or (changed or multi)[0]["period"]
        unit = next(r["unit"] for r in obs if r["period"] == period)
        comparison = vintage_archive.three_timepoints(
            public_obs, country, key, unit, period
        ).rows
    return {
        **admission,
        "full": full,
        "publicationDayNotice": PUBLICATION_DAY_NOTICE,
        "storedVintageNotice": STORED_VINTAGE_NOTICE,
        "state": result.archive_state,
        "groups": result.n_groups,
        "confirmed": result.confirmed_release_count,
        "nReplay": result.n_ok,
        "nStored": archive.n_ok,
        "history": replay.replay_history_rows(result),
        "exclusions": replay.replay_exclusions_rows(result),
        "stored": vintage_archive.archive_history_rows(archive),
        "revisions": revisions.revision_history_rows(chains),
        "changes": revisions.revision_bar_rows(chains),
        "deltaUnit": "pp"
        if chains and chains[0].unit in PERCENT_UNITS
        else unit_display(obs[0]["unit"]),
        "released": [
            {
                "period": s.period,
                "value": s.selected_value if s.status == "ok" else None,
            }
            for s in result.selections
        ],
        "unit": unit_display(obs[0]["unit"]),
        "evidence": vintage_archive.release_evidence_rows(public_obs),
        "marks": marks,
        "periods": choices,
        "period": period,
        "comparison": comparison,
        "timeline": timeline.values,
        "events": TIMELINE_EVENT_TYPES,
        "summary": timeline.text_summary,
        "warnings": timeline.warnings,
        "downloads": {
            "replay.csv": replay.replay_export_csv(result),
            "revisions.csv": revisions.revision_export_csv(chains),
        },
    }


def _case(data, p):
    if not CASES.has(p["case"]):
        raise ValueError("Unknown case")
    descriptor = CASES.get(p["case"])
    params = {}
    if descriptor.id == "policymakers_knew":
        if cutoff := _day(p, "cutoff"):
            params["cutoff"] = cutoff.isoformat()
        if period := _day(p, "period"):
            params["period"] = period.isoformat()
        keys = {"gdp_real_level_usa"}
    else:
        if descriptor.id == "us_china_gdp":
            if base := _day(p, "base"):
                params["base_period"] = base.isoformat()
            keys = {"gdp_real_level"}
        else:
            if p.get("lag"):
                params["lag_steps"] = _int(p["lag"])
            keys = {
                "cpi_inflation",
                "policy_rate"
                if descriptor.id == "rates_inflation"
                else "unemployment_rate",
            }
    countries = descriptor.default_params.get("country_order", ["USA"])
    rows = [
        r
        for r in data.rows
        if r["indicator_id"] in keys and r["country_iso3"] in countries
    ]
    admission = _admission(data, rows)
    if "notice" in admission:
        return admission
    if descriptor.id == "policymakers_knew":
        _at_day(admission["admission"], cutoff)
        admission["publicationDayNotice"] = PUBLICATION_DAY_NOTICE
        admission["storedVintageNotice"] = STORED_VINTAGE_NOTICE
    try:
        obs = (
            _publication_rows(rows, admission["admission"])
            if descriptor.id == "policymakers_knew"
            else latest_by_indicator(rows)
        )
    except VintageConflictError:
        return {**admission, "notice": "Stored observations conflict."}
    result = descriptor.builder(obs, data.meta, params=params)
    report = build_report(
        descriptor,
        result,
        revision=data.revision,
        code_sha=getattr(data, "code_sha", None),
        observations=obs,
    )
    return {
        **admission,
        "id": report.report_id,
        "html": report.html,
        "json": report.sample_json,
    }


def _windows(sample, raw):
    if (
        sample.mode != "time_series"
        or sample.frequency != "annual"
        or not sample.points
    ):
        return (), (), ""
    latest = int(sample.matched_y_periods[-1][:4])
    pairs = [[w.start_year, w.end_year or latest] for w in lab.default_windows()]
    if raw:
        pairs = [
            [_int(s, 1800, 2200) for s in chunk.split("-")] for chunk in raw.split(",")
        ]
        if len(pairs) != 3 or any(len(w) != 2 for w in pairs):
            raise ValueError("Expected three year windows")
    if any(a > b for a, b in pairs):
        return (), pairs, "Set each start year on or before its end year."
    windows = [lab.Window(f"{a}-{b}", a, b) for a, b in pairs]
    return lab.compare_windows(sample, windows), pairs, ""


def _uncertainty(data, p, run, xs, ys, downloads):
    primary, runs = run, [run]
    common = p.get("common") == "1" and bool(p.get("other"))
    if p.get("other"):
        second = replace(run.request, lag_steps=_int(p["other"]))
        if second.lag_steps == run.request.lag_steps:
            return {"notice": "Choose two different lags."}
        pair = compare_lags(
            run, lab.compute_pair_research(second, xs, ys), common=common
        )
        primary, runs = pair.primary, [pair.primary, pair.alternative]
    width = _int(p["bandwidth"], high=1200) if p.get("bandwidth") else None
    if width is not None and any(width >= len(r.sample.points) for r in runs):
        return {
            "notice": "HAC bandwidth must be below the number of pairs in each sample."
        }
    table, residuals, warnings = [], [], []
    for mode in ("classical", "hac"):
        docs = []
        for r in runs:
            estimate = infer(
                r.sample,
                fit=r.fit,
                covariance=mode,
                bandwidth=width if mode == "hac" else None,
            )
            doc = inference_record(
                r, estimate, data.revision, getattr(data, "code_sha", None)
            )
            docs.append(doc)
            warnings.extend(estimate.warnings)
            table.append(
                {
                    "lag": r.sample.lag_steps,
                    "method": mode,
                    "n": estimate.n,
                    "slope": estimate.slope,
                    "slope_se": estimate.slope_se,
                    "ci_low": estimate.ci_low,
                    "ci_high": estimate.ci_high,
                    "df": estimate.df,
                    "bandwidth": estimate.bandwidth if mode == "hac" else None,
                    "status": estimate.status,
                    "sample_id": doc["sample_id"],
                }
            )
            if mode == "hac" and r is primary and estimate.residuals:
                residuals = [
                    {"period": point.y_period, "residual": e}
                    for point, e in zip(
                        r.sample.points, estimate.residuals, strict=True
                    )
                ]
        downloads[f"{mode}.json"] = export_inference(
            docs,
            mode=mode,
            common=common,
            automatic=width is None or mode == "classical",
        )
    return {
        "table": table,
        "residuals": residuals,
        "warnings": list(dict.fromkeys(warnings)),
        "common": common,
    }


def _study(data, p):
    default = lab.request_from_preset("phillips")
    x, y = p.get("x", default.x_indicator), p.get("y", default.y_indicator)
    mode = p.get("mode", default.mode)
    tx, ty = p.get("tx", "level"), p.get("ty", "level")
    if (
        mode not in lab.SAMPLE_MODES
        or tx not in lab.PAIR_TRANSFORMS
        or ty not in lab.PAIR_TRANSFORMS
        or any(i not in data.meta or i not in CAT for i in (x, y))
    ):
        raise ValueError("Unknown research setting")
    if any(
        transform == "pp_change" and CAT[key].unit not in PERCENT_UNITS
        for transform, key in ((tx, x), (ty, y))
    ):
        return {
            "notice": "Percentage-point changes require a percentage series. Choose level or year-over-year change."
        }
    countries = (p["country"],)
    if mode == "cross_section":
        countries = (
            tuple(dict.fromkeys(p["peers"].split(",")))
            if p.get("peers")
            else tuple(data.countries)
        )
        if any(c not in data.countries for c in countries):
            raise ValueError("Unknown economy")
        if "gdp_real_level" in (x, y) and len(countries) > 1:
            return {
                "notice": "Constant local currency levels cannot be pooled across economies. Select a comparable growth series."
            }
    rows = [
        r
        for r in data.rows
        if r["indicator_id"] in (x, y) and r["country_iso3"] in countries
    ]
    admission = _admission(data, rows)
    if "notice" in admission:
        return admission
    xf, yf = lab.indicator_frequency(x), lab.indicator_frequency(y)
    bridge = None
    if not lab.frequencies_compatible(xf, yf):
        if "annual" not in (xf, yf) or p.get("annual") != "1":
            return {
                **admission,
                "notice": f"Cannot pair {xf} and {yf} directly. Use an annual mean when one leg is annual, or select the same frequency.",
            }
        bridge = lab.AGGREGATION_ANNUAL_MEAN
    try:
        latest = latest_by_indicator(rows)
    except VintageConflictError:
        return {**admission, "notice": "Stored observations conflict."}
    xs = [r for r in latest if r["indicator_id"] == x]
    ys = [r for r in latest if r["indicator_id"] == y]
    start, end = _day(p, "start"), _day(p, "end")
    period_range = None
    if start or end:
        grid = sorted({r["period"] for r in ys if r["country_iso3"] in countries})
        if not grid:
            return {"notice": "No Y observations for these economies."}
        period_range = (
            start.isoformat() if start else grid[0],
            end.isoformat() if end else grid[-1],
        )
        if period_range[0] > period_range[1]:
            return {
                "notice": "Check the inclusive Y dates against the available outcome periods."
            }
    request = lab.ResearchRequest(
        x_indicator=x,
        y_indicator=y,
        mode=mode,
        lag_steps=0 if mode == "cross_section" else _int(p.get("lag", "0")),
        x_transform=tx,
        y_transform=ty,
        date_range=period_range,
        aggregation=bridge,
        country_order=countries,
        annual_policy=None,
    )
    run = lab.compute_pair_research(request, xs, ys)
    sample, fit = run.sample, run.fit
    wf, spans, warning = _windows(sample, p.get("windows"))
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
    downloads = {
        "research.zip": b64encode(
            regression.research_archive(pairs, regression_csv, manifest)
        ).decode("ascii"),
        "pairs.csv": pairs,
        "regression.csv": regression_csv,
        "manifest.json": manifest,
    }
    # Leave the original ZIP, CSVs and hashes untouched. Only the values
    # available for interpretation follow the common display rule.
    fit = visible_fit(fit, sample.points)
    views, _ = sample_views(sample, fit)
    answer = {
        **admission,
        "sampleId": lab.sample_identity(sample),
        "sources": [public_sources(run.x_sources), public_sources(run.y_sources)],
        "evidence": {
            name: view_evidence(sample, points, estimate, request.annual_policy)
            for name, (points, estimate) in views.items()
        },
        "fit": asdict(fit),
        "spans": spans,
        "warning": warning,
        "windows": [
            {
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
            for w in wf
            for estimate in (visible_window(w, sample.points),)
        ],
        "line": lab.fitted_line(fit, [pt.x_value for pt in sample.points]),
        "axes": [
            "YoY %"
            if transform == "yoy"
            else "change in pp"
            if transform == "pp_change"
            else unit_display(unit)
            for transform, unit in ((tx, sample.x_unit), (ty, sample.y_unit))
        ],
        "frequency": sample.frequency,
        "request": asdict(request),
        "points": [asdict(pt) for pt in sample.points],
        "excluded": pairing.exclusion_rows(sample),
        "downloads": downloads,
    }
    if mode == "time_series":
        answer["inference"] = _uncertainty(data, p, run, xs, ys, downloads)
    if stability.eligible(sample):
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
        if fit.n < 10:
            doc.pop("fit")
            doc.pop("inference")
        downloads["stability.json"] = lab.canonical_json(
            {
                "version": "stability-v1",
                "sample": doc,
                "specification": result.parameters,
                "windows": result.values,
                "warnings": result.warnings,
            }
        )
    return answer


def _case_catalog():
    return [
        {"id": c.id, "title": c.title, "question": c.question} for c in CASES.ordered()
    ]


def handle(data, params: dict[str, str]) -> dict:
    if "policy" in params:
        if params.get("view") != "research" or set(params) != {"view", "policy"}:
            raise ValueError("Only a named synthetic policy demonstration is allowed")
        return demonstration(params["policy"])
    if not params.get("country") or params["country"] not in data.countries:
        raise ValueError("Unknown country")
    result = {"retrieved": data.retrieved, "revision": data.revision}
    if params["view"] == "provenance":
        return {**result, **_provenance(data, params)}
    if params["view"] != "research":
        raise ValueError("Unknown view")
    if params.get("catalog") == "cases" and set(params) == {
        "view",
        "country",
        "catalog",
    }:
        return {**result, "cases": _case_catalog()}
    if "factors" in params:
        return {**result, **factor_study(data, params)}
    if params.get("case"):
        return {**result, **_case(data, params)}
    return {
        **result,
        **_study(data, params),
        "presets": lab.PAIR_PRESETS,
        "transforms": lab.PAIR_TRANSFORM_LABELS,
        "cases": _case_catalog(),
    }
