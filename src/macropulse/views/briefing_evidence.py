"""Offline proof for the latest-only briefing service. No provider text is evidence."""

from __future__ import annotations

import math
import re
from datetime import UTC, date, datetime

from macropulse.briefing.claims import FactRef, build_claims
from macropulse.briefing.facts import BriefingFacts
from macropulse.catalog import CATALOG, SEASONAL_ADJUSTMENTS
from macropulse.metrics.transforms import FREQUENCY_STEP_MONTHS
from macropulse.report.case_export import digest
from macropulse.scope import COUNTRIES, EVIDENCE_LABELS
from macropulse.views.naming import SHORT_NAMES

_CATALOG = {i.indicator_id: i for i in CATALOG}
# Catalog metadata describes the primary feed. The normalized FRED fallbacks
# may retain their own time grid. Never combine grids in a single comparison.
_FRED_GRID = {
    "UNRATE": "monthly",
    "CPIAUCSL": "monthly",
    "CLVMNACSCAB1GQDE": "quarterly",
}
_GRADES = ("ungraded", "official", "preliminary", "revised", "estimated", "flagged")
# The service echoes reasons into availability prose. Admit only known codes.
_REASONS = (
    None,
    "wb_missing_value",
    "fred_missing_value",
    "bis_missing_value",
    "ilostat_missing_value",
    "not_observed_at_period",
    "series_gap",
    "gap",
    "source_no_data",
    "synthetic_missing_value",
)


def _date(s: str) -> date:
    parsed = date.fromisoformat(s)
    if parsed.isoformat() != s:
        raise ValueError("Expected a calendar date")
    return parsed


def _release(s: str) -> date:
    if not re.fullmatch(
        r"[0-9-]{10}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})?",
        s,
    ):
        raise ValueError("Invalid release time")
    stamp = datetime.fromisoformat(s)
    return stamp.astimezone(UTC).date() if stamp.tzinfo else stamp.date()


def _entry(row, country, end, indicators):
    key = row["indicator_id"]
    spec = _CATALOG[key]
    source = row["source"]
    system, code = source["system"], source["code"]
    label, grade = row["evidence_label"], row["quality_grade"]
    value, reason = row["value"], row.get("missing_reason")
    if (
        row["country_iso3"] != country
        or label not in EVIDENCE_LABELS
        or grade not in _GRADES
    ):
        raise ValueError("Invalid briefing scope or evidence metadata")
    # The service cannot replay an older cutoff. Never silently trim the panel.
    period = _date(row["period"])
    if max(period, _date(row["vintage"]), _release(row["release_time"])) > end:
        raise ValueError("The latest panel exceeds the briefing cutoff")
    if value is not None and (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or float(value) != value
        or reason is not None
    ):
        raise ValueError("Invalid observation value")
    if reason not in _REASONS or row["seasonal_adjustment"] not in SEASONAL_ADJUSTMENTS:
        raise ValueError("Unsupported observation metadata")
    frequency = row["frequency"]
    if row["unit"] != spec.unit or not (
        frequency == spec.frequency
        or (system == "fred" and code in _FRED_GRID and frequency == _FRED_GRID[code])
    ):
        raise ValueError("Unexpected unit or frequency")
    if period.day != 1 or (period.month - 1) % FREQUENCY_STEP_MONTHS[frequency]:
        raise ValueError("Off-grid observation period")
    name = SHORT_NAMES[key]
    if label == "real":
        meta = indicators[key]
        name = meta["name"]
        if (
            meta.get("indicator_id", key) != key
            or meta["unit"] != spec.unit
            or meta["frequency"] != spec.frequency
            or name not in (spec.name, SHORT_NAMES[key])
        ):
            raise ValueError("Indicator metadata does not match the catalog")
    if not any(
        src
        and (src.system, src.code) == (system, code)
        and (src.countries is None or country in src.countries)
        for src in (spec.primary_source, spec.fallback_source)
    ) and not (label != "real" and (system, code) == ("synthetic", "SYN")):
        raise ValueError("Unsupported observation source")
    ref = FactRef(
        indicator_id=key,
        country_iso3=country,
        period=row["period"],
        vintage=row["vintage"],
        source_system=system,
        source_code=code,
    ).model_dump()
    entry = dict(
        **ref,
        observation_id=digest(ref),
        name=name,
        unit=spec.unit,
        frequency=frequency,
        release_time=row["release_time"],
        seasonal_adjustment=row["seasonal_adjustment"],
        evidence_label=label,
        quality_grade=grade,
        value=float(value) if label == "real" and value is not None else None,
        missing_reason=reason,
    )
    if label == "synthetic" and value is not None:
        entry["audit_hash"] = digest(f"{name} {float(value)!r} ({row['period']}).")
    return entry


def _engine(entries):
    facts = BriefingFacts.from_observations(
        [
            dict(e, source={"system": e["source_system"], "code": e["source_code"]})
            for e in entries
        ],
        {
            e["indicator_id"]: e["name"]
            for e in entries
            if e["evidence_label"] == "real"
        },
    )
    return build_claims(facts)


def _wire(claim):
    return {
        "claim_text": claim.text,
        "validated": True,
        "evidence_refs": [ref.model_dump() for ref in claim.refs],
    }


def build_evidence(
    rows: list[dict],
    country: str,
    cutoff: str,
    revision: str | None,
    indicator_by_id: dict,
) -> dict:
    """Project one country's latest-vintage wire rows onto a closed factual schema."""
    if (
        not isinstance(rows, list)
        or not isinstance(country, str)
        or country not in {c.iso3 for c in COUNTRIES}
        or (
            revision is not None
            and (not isinstance(revision, str) or not revision.strip())
        )
    ):
        raise ValueError("Invalid briefing context")
    try:
        end = _date(cutoff)
        entries = [_entry(r, country, end, indicator_by_id) for r in rows]
    except (KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("Malformed briefing observation") from exc
    entries.sort(key=lambda e: (e["indicator_id"], e["period"]))
    sources = {}
    for e in entries:
        if e["evidence_label"] == "real":
            source = (
                e["source_system"],
                e["source_code"],
                e["seasonal_adjustment"],
                e["frequency"],
            )
            if sources.setdefault(e["indicator_id"], source) != source:
                raise ValueError("Incompatible sources or seasonal adjustments")
    # BriefingFacts rejects duplicate periods, including conflicting vintages.
    claims = [_wire(c) for c in _engine(entries) if c.kind != "availability"]
    data = {
        "country": country,
        "cutoff": cutoff,
        "snapshot": digest(revision) if revision is not None else None,
        "observations": [e for e in entries if e["value"] is not None],
        "audit": [e for e in entries if e["value"] is None],
    }
    return dict(**data, data_hash=digest(data), claims=claims)


def _short(c):
    name = SHORT_NAMES[c.indicator_id]
    text = f"{name} {c.value!r} ({c.period})"
    if c.kind == "change":
        direction = (
            "up"
            if c.value > c.prior_value
            else "down"
            if c.value < c.prior_value
            else "unchanged"
        )
        text += f", {direction} from {c.prior_value!r} ({c.prior_period})"
    return text + "."


def _checked(claims, entries):
    by_id = {e["observation_id"]: e for e in entries}
    expected = {
        tuple(digest(r.model_dump()) for r in c.refs): c for c in _engine(entries)
    }
    checked, seen = [], set()
    for claim in claims:
        if not isinstance(claim, dict) or set(claim) != {
            "claim_text",
            "validated",
            "evidence_refs",
        }:
            raise ValueError("Invalid claim fields")
        text, validated, refs = (
            claim["claim_text"],
            claim["validated"],
            claim["evidence_refs"],
        )
        if (
            type(validated) is not bool
            or not isinstance(text, str)
            or not isinstance(refs, list)
            or len(refs) > 2
            or any(
                not isinstance(r, dict) or r.keys() != FactRef.model_fields.keys()
                for r in refs
            )
        ):
            raise ValueError("Malformed claim")
        ids = tuple(digest(r) for r in refs)
        if len(set(ids)) != len(ids) or (ids and ids in seen):
            raise ValueError("Duplicate claim or citation")
        seen.add(ids)
        cited = [by_id[i] for i in ids]
        candidate = expected.get(ids)
        if validated and candidate and candidate.kind != "availability":
            if text not in (candidate.text, _short(candidate)):
                raise ValueError("Claim text differs from the cited observation")
            checked.append(dict(_wire(candidate), claim_text=text))
            continue
        # Availability and synthetic levels are audit-only, even when the
        # service says validated. Refused free text is never copied through.
        if validated:
            if (
                candidate
                and candidate.kind == "availability"
                and text == candidate.text
            ):
                text = "Recorded missing"
            elif len(cited) == 1 and cited[0].get("audit_hash") == digest(text):
                text = "Excluded synthetic evidence"
            else:
                raise ValueError("Unsupported claim or citation")
        elif len(cited) != 1 or not re.fullmatch(
            re.escape(SHORT_NAMES[cited[0]["indicator_id"]])
            + r" -?[0-9]{1,16}(?:\.[0-9]{1,16})? "
            + re.escape(f"({cited[0]['period']})."),
            text,
        ):
            text = "Rejected claim"
        checked.append(
            {
                "claim_text": text,
                "validated": False,
                "evidence_refs": [dict(r) for r in refs],
            }
        )
    return checked


def checked_claims(claims: list[dict], evidence: dict) -> list[dict]:
    """Recompute the allowed statements independently of every supplied flag and text."""
    try:
        data = {
            k: evidence[k]
            for k in ("country", "cutoff", "snapshot", "observations", "audit")
        }
        if not isinstance(claims, list) or evidence["data_hash"] != digest(data):
            raise ValueError("Invalid claims or changed evidence")
        return _checked(claims, data["observations"] + data["audit"])
    except (KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("Unresolved claim or invalid evidence") from exc
