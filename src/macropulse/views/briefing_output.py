"""A narrow boundary between a briefing response and displayable evidence.

The service has a legacy free-text field. Only verified selections of canonical
claims may control this view. Never render arbitrary provider Markdown, exception
text, billing metadata, endpoint names, or values from rejected statements.
"""

from __future__ import annotations

from decimal import Decimal

from macropulse.briefing.prose import title_line
from macropulse.report.case_export import digest
from macropulse.views.briefing_evidence import checked_claims
from macropulse.views.briefing_view import claim_calculation

_SAFE_REASONS = {
    "LLM timed out after 300s",
    "llm_not_configured",
    "llm_transport_error",
    "llm_response_error",
    "banned_phrase",
    "fabricated_number",
    "frame_conflict",
    "empty_llm_prose",
    "no_validated_statements",
}


def template(evidence: dict, reason: str | None = None) -> dict:
    """Construct a free, local view even when the provider is unavailable."""
    return {
        "id": None,
        "country_iso3": evidence["country"],
        "data_hash": evidence["data_hash"],
        "model": "deterministic-template",
        "prompt_version": "local-v1",
        "status": "fallback" if reason else "preview",
        "warning": reason,
        "used_llm": False,
        "claims": evidence["claims"],
    }


def resolve(raw: dict, evidence: dict) -> dict:
    """Check country, evidence selection and bounded provider metadata.

    A future provider can select the order of exact statements with a newline
    between claims. Unstructured narrative is never interpreted as verified.
    """
    try:
        country = evidence["country"]
        if (
            not isinstance(raw, dict)
            or raw.get("country_iso3") != country
            or raw.get("data_hash", evidence["data_hash"]) != evidence["data_hash"]
            or type(raw.get("id")) is not int
            or raw["id"] < 1
            or type(raw.get("used_llm")) is not bool
            or raw.get("status") not in ("completed", "fallback")
            or not isinstance(raw.get("prose"), str)
            or not isinstance(raw.get("claims"), list)
            or not raw["claims"]
            and evidence["claims"]
        ):
            raise ValueError
        claims = checked_claims(raw["claims"], evidence)
        used = raw["used_llm"]
        if used:
            lines = [c["claim_text"] for c in claims if c["validated"]]
            if (
                not lines
                or raw.get("data_hash") != evidence["data_hash"]
                or raw["prose"] != "\n".join(lines)
                or raw["status"] != "completed"
                or raw.get("warning") is not None
            ):
                raise ValueError
        warning = raw.get("warning")
        if raw["status"] == "fallback" or warning:
            warning = warning if warning in _SAFE_REASONS else "provider unavailable"
        return {
            "id": raw["id"],
            "country_iso3": country,
            "data_hash": evidence["data_hash"],
            "model": "verified-selection" if used else "deterministic-template",
            "prompt_version": "selection-v1" if used else "template",
            "status": "fallback" if warning else raw["status"],
            "warning": warning,
            "used_llm": used,
            "claims": claims,
            # Preserve the provider's audit totals separately. Synthetic and
            # unavailable citations never enter the eligible statements.
            "service_validated": sum(c["validated"] for c in raw["claims"]),
        }
    except (TypeError, KeyError, ValueError, ArithmeticError):
        return template(evidence, "response did not match the selected evidence")


def verified_title(country: str) -> str:
    return title_line(country_iso3=country).replace(" — ", " - ", 1)


def evidence_export(result: dict, evidence: dict) -> dict:
    """Project the same validated claims and pinned rows into a portable audit."""
    if (
        result["data_hash"] != evidence["data_hash"]
        or result["country_iso3"] != evidence["country"]
    ):
        raise ValueError("Stale briefing")
    obs = {o["observation_id"]: o for o in evidence["observations"]}
    statements = []
    for claim in result["claims"]:
        if not claim["validated"]:
            continue
        keys = [digest(r) for r in claim["evidence_refs"]]
        row = obs[keys[-1]]
        item = {
            "claim_id": digest(claim),
            "claim": claim["claim_text"],
            "indicator": row["indicator_id"],
            "period": row["period"],
            "unit": row["unit"],
            "observation_ids": keys,
            "transform": "level",
            "value": row["value"],
            "formula": str(row["value"]),
        }
        if len(keys) == 2:
            before = obs[keys[0]]["value"]
            current = row["value"]
            comparison = claim_calculation(before, current, row["unit"])
            item.update(
                transform="consecutive difference",
                formula=f"{current} - {before}",
                difference=str(Decimal(str(current)) - Decimal(str(before))),
                delta_display=comparison["delta_display"],
                direction=comparison["direction"],
            )
        statements.append(item)
    body = {
        "version": "briefing-evidence-v1",
        "country": evidence["country"],
        "cutoff": evidence["cutoff"],
        "snapshot": evidence["snapshot"],
        "vintage_policy": "latest, no historical reconstruction",
        "sample_id": result["data_hash"],
        "status": result["status"],
        "run_id": result["id"],
        "source": result["model"],
        "display": "Levels and changes rounded for display only. Differences of percentages are percentage points.",
        "claims": statements,
        "observations": list(obs.values()),
        "audit": evidence["audit"],
        "service_validated": result.get("service_validated"),
        "excluded_claims": len(result["claims"]) - len(statements),
    }
    return {**body, "report_id": digest(body)}
