"""Read-only, user-initiated briefing preview. No provider, ledger or content writes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from macropulse.analysis.research import canonical_json
from macropulse.analysis.vintage import latest_by_indicator
from macropulse.views.briefing_evidence import build_evidence, checked_claims
from macropulse.views.briefing_output import evidence_export, template
from macropulse.views.briefing_view import briefing_themes, conflicting_signals
from web.daily_audit import briefing_context
from web.daily_reader import DIRECTORY
from web.dataset import TTL


def handle(data, params: dict[str, str]) -> dict:
    """The service checks method and batch identity before dispatch.

    The country is the only selection used for this full-panel template. Neither
    supplied statement text nor client-chosen historical cutoffs are inputs.
    """
    country = params.get("country")
    if params.get("view") != "briefing" or not country or country not in data.countries:
        raise ValueError("Unknown briefing context")
    stamp = datetime.fromisoformat(data.retrieved)
    # Only the isolated store marks an immutable batch. Its dated evidence
    # retains the original cutoff and is never eligible for a provider.
    now = datetime.now(UTC)
    frozen = getattr(data, "frozen", False) is True
    if stamp.tzinfo is None or stamp > now or (
        not frozen and now >= stamp + timedelta(seconds=TTL)
    ):
        raise ValueError("Refresh the local data before previewing")
    rows = latest_by_indicator([r for r in data.rows if r["country_iso3"] == country])
    evidence = build_evidence(
        rows,
        country,
        stamp.astimezone(UTC).date().isoformat(),
        data.revision,
        data.meta,
    )
    if not evidence["observations"]:
        return {"available": False}
    result = template(evidence)
    claims = checked_claims(result["claims"], evidence)
    if not claims or not all(c["validated"] for c in claims):
        raise ValueError("No verified statements")
    audit = evidence_export({**result, "claims": claims}, evidence)
    context = briefing_context(DIRECTORY, country, stamp)
    # Send the original canonical file as a string. Round-tripping through JS
    # numbers would change signed zero, exponents or trailing .0 in that file.
    return {
        "available": True,
        "batch": data.batch_id,
        "country": country,
        "themes": briefing_themes(rows, claims, data.meta),
        "signals": conflicting_signals(rows, claims, data.meta),
        "evidence": canonical_json(audit),
        **({"daily_context": context} if context else {}),
    }
