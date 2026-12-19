"""Capture one research case for deterministic, offline reuse."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

from macropulse import __version__
from macropulse.analysis.research import canonical_json, sample_identity
from macropulse.report.case_html import render_case

if TYPE_CHECKING:
    from macropulse.features.research_cases import ResearchCaseDescriptor
    from macropulse.features.result import FeatureResult


@dataclass(frozen=True)
class CaseReport:
    html: str
    sample_json: str
    sample_id: str
    report_id: str


def digest(obj) -> str:
    return hashlib.sha256(canonical_json(obj).encode()).hexdigest()


def _paired(result):
    comp = result.computation
    rate = result.feature_id == "rates_inflation"
    out = {
        "kind": "scatter",
        "label_x": "Annual mean policy rate" if rate else "Unemployment",
        "label_y": "Consumer price inflation",
        "unit_x": "%" if not rate else "% per annum",
        "unit_y": "% per year",
        "method": (
            "Only years with twelve observed monthly policy rates enter the mean. "
            if rate
            else ""
        )
        + f"OLS with an intercept. X precedes Y by {result.parameters.get('lag', 0)} calendar years. The classical 95% slope interval assumes independent errors.",
        "rows": [],
    }
    if comp is None:
        return out
    s = comp.sample
    out.update(
        sample_id=sample_identity(s),
        fit=asdict(comp.fit),
        rows=[
            {
                "series": p.country_iso3,
                "period": p.y_period,
                "x": p.x_value,
                "y": p.y_value,
                "x_period": p.x_period,
                "x_vintage": p.x_vintage,
                "y_vintage": p.y_vintage,
                "x_members": p.x_aggregation_n,
                "y_members": p.y_aggregation_n,
                "x_evidence": p.x_evidence_label,
                "y_evidence": p.y_evidence_label,
            }
            for p in s.points
        ],
        exclusions=[asdict(e) for e in s.exclusions] + list(result.exclusions),
        pairing={
            "x": s.x_indicator,
            "y": s.y_indicator,
            "x_unit": s.x_unit,
            "y_unit": s.y_unit,
            "frequency": s.frequency,
            "x_transform": s.x_transform,
            "y_transform": s.y_transform,
            "aggregation": s.aggregation,
            "vintage_policy": s.vintage_policy,
        },
        annual_policy=asdict(comp.annual_policy_facts)
        if comp.annual_policy_facts
        else None,
    )
    return out


def _indexed(head: dict):
    base = head.get("base_period")
    rows = [
        {
            "series": r["country"],
            "period": r["period"],
            "x": None,
            "x_period": None,
            "y": r["index_value"],
        }
        for r in head.get("indexed", [])
    ]
    return {
        "kind": "index",
        "label_x": "Observation year",
        "label_y": "Real GDP index",
        "unit_x": "",
        "unit_y": f"{base[:4]} = 100" if base else "index",
        "method": "Each economy’s real GDP in constant local currency is divided by its own positive value at the shared base and multiplied by 100. Lines stop at gaps.",
        "rows": rows,
        "base_period": base,
    }


def _replay(head: dict):
    rows = []
    for label, key in (("First release", "first_release"), ("Revision", "revision")):
        value = head.get(key + "_value")
        if value is not None and head.get(key + "_date"):
            rows.append(
                {
                    "series": label,
                    "period": head[key + "_date"],
                    "x": None,
                    "x_period": None,
                    "y": value,
                    "observation_period": head["period"],
                    "vintage": head.get(key + "_vintage"),
                }
            )
    return {
        "kind": "replay",
        "label_x": "Confirmed release day",
        "label_y": "US real GDP",
        "unit_x": "UTC",
        "unit_y": "billions of chained 2017 USD, SAAR",
        "rows": rows,
        "delta": head.get("delta"),
        "period": head.get("period") or "Unavailable",
        "method": "Compare the first confirmed public value with the first subsequent changed value available by the inclusive UTC cutoff. Retrieval alone cannot establish publication.",
    }


def _observation_links(data: dict, rows: list[dict]) -> list[dict]:
    """Resolve just the displayed periods, including the twelve monthly inputs.

    IDs use the same six fields as briefing FactRefs. Never include an unseen
    vintage in a replay. Only the identifiers travel in the case download.
    """
    by_date = {}
    for o in rows:
        if o.get("value") is None or not o.get("source"):
            continue
        key = (o["country_iso3"], o["indicator_id"], o["period"][:4])
        by_date.setdefault(key, []).append(o)

    def refs(country, indicator, period, vintage=None, annual=False):
        matches = by_date.get((country, indicator, period[:4]), [])
        return sorted(
            digest(
                {
                    "country_iso3": country,
                    "indicator_id": indicator,
                    "period": o["period"],
                    "vintage": o["vintage"],
                    "source_system": o["source"]["system"],
                    "source_code": o["source"]["code"],
                }
            )
            for o in matches
            if (annual or o["period"] == period)
            and (vintage is None or o["vintage"] == vintage)
        )

    links = []
    for r in data["rows"]:
        c = r["series"]
        if data["kind"] == "scatter":
            x, y = data["pairing"]["x"], data["pairing"]["y"]
            monthly = bool(r["x_members"])
            links.append(
                {
                    "x": refs(
                        c,
                        x,
                        r["x_period"],
                        None if monthly else r["x_vintage"],
                        monthly,
                    ),
                    "y": refs(c, y, r["period"], r["y_vintage"]),
                }
            )
        elif data["kind"] == "index":
            links.append(
                {
                    "base": refs(c, "gdp_real_level", data["base_period"]),
                    "y": refs(c, "gdp_real_level", r["period"])
                    if r["y"] is not None
                    else [],
                }
            )
        else:
            links.append(
                {
                    "y": refs(
                        "USA",
                        "gdp_real_level_usa",
                        r["observation_period"],
                        r["vintage"],
                    )
                    if r.get("vintage")
                    else []
                }
            )
    return links


def build_report(
    descriptor: ResearchCaseDescriptor,
    result: FeatureResult,
    *,
    revision: str | None = None,
    code_sha: str | None = None,
    observations: list[dict] | None = None,
) -> CaseReport:
    """No fetch, refit, HTML from callers, or mutable reference in the returned report."""
    if descriptor.id != result.feature_id:
        raise ValueError("Case and result do not match")
    head = result.values[0] if result.values else {}
    params = result.parameters
    # Do not serialize connection details, raw source records or source URLs.
    src = sorted(
        {
            p["source"]
            for p in result.provenance
            if p.get("n_rows")
            and re.fullmatch(r"[\w .()/+%-]{1,120}", p.get("source") or "")
        }
    )
    data = {
        "version": "case-v1 / " + __version__,
        "case_id": descriptor.id,
        "title": descriptor.title,
        "question": descriptor.question,
        "finding": head.get("finding") or result.text_summary,
        "caveat": head.get("limitation") or "No estimate for the selected inputs.",
        "sources": src,
        "warnings": list(result.warnings),
        "exclusions": list(result.exclusions),
        "fit": None,
        "period": params.get("sample_period") or "Unavailable",
        "cutoff": head.get("cutoff"),
        "parameters": {
            k: params[k]
            for k in ("countries", "lag", "date_range", "aggregation", "variables")
            if k in params
        },
        "snapshot": digest(revision) if revision else None,
        "code_sha": code_sha
        if re.fullmatch("[a-f0-9]{7,64}", code_sha or "")
        else None,
    }
    if descriptor.id == "us_china_gdp":
        data.update(_indexed(head))
        data["parameters"]["base_period"] = data["base_period"]
        data["exclusions"].extend(
            {"country": r["series"], "period": r["period"], "reason": "missing"}
            for r in data["rows"]
            if r["y"] is None
        )
    elif descriptor.id == "policymakers_knew":
        if params.get("cutoff") is not None and not head.get("cutoff"):
            raise ValueError("Invalid historical cutoff")
        data.update(_replay(head))
        # Exclusion messages from the archive can name dates of later releases.
        if data["cutoff"]:
            data["warnings"] = []
            if not data["rows"]:
                data["finding"] = (
                    "No confirmed release for this observation was public by the selected cutoff."
                )
    elif descriptor.id in ("phillips_curve", "rates_inflation"):
        data.update(_paired(result))
    else:
        raise ValueError("Unsupported case report")
    if "sample_id" not in data:
        data["sample_id"] = digest(
            {k: data[k] for k in ("case_id", "parameters", "period", "cutoff", "rows")}
        )
    if observations is not None:
        data["observation_ids"] = _observation_links(data, observations)
    data["report_id"] = digest(data)
    return CaseReport(
        render_case(data), canonical_json(data), data["sample_id"], data["report_id"]
    )
