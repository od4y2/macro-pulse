"""Read-only comparisons on a frozen edition. Outputs are separate from Daily."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from . import blind, challenge, discovery, hypothesis, ledger

# Whitelist observations rather than treating every numeric field (including
# year labels, source counts and derived thresholds) as a possible indicator.
FIELDS = {
    ("bls", "temp3"): ("monthly", "percent", "total3"),
    ("bls", "total3"): ("monthly", "percent", None),
    ("nyfed", "tail"): ("daily", "bp", None),
    ("nyfed", "rate"): ("daily", "percent", None),
    ("ust", "two"): ("daily", "percent", None),
    ("ust", "ten"): ("daily", "percent", None),
    ("fed", "upper"): ("event", "percent", None),
    ("ecb", "rate"): ("event", "percent", None),
}


def _observations(issue, as_of):
    rows = {}
    # Always key by original observation. Repeated archival appearances
    # must not increase the effective sample size.
    snapshots = issue.get("ledger", {}).get("issues") or [ledger.replay(issue, as_of)]
    for snapshot in snapshots:
        if not snapshot or datetime.fromisoformat(snapshot["cutoff"]) > as_of:
            continue
        for event, r in hypothesis.records(snapshot):
            if r["warning"] or r["stale"] or not r["version"] or not r["urls"]:
                continue
            for (source, field), (freq, unit, parent) in FIELDS.items():
                if r["source"] != source or field not in r["values"]:
                    continue
                period = r["observation_period"]
                rows[event["id"], field] = {
                    "id": r["id"] + "/" + field,
                    "series": source + "." + field,
                    "subject": "USA"
                    if source in {"bls", "nyfed", "fed", "ust"}
                    else source,
                    "value": r["values"][field],
                    "period": period[:7] + "-01" if freq == "monthly" else period,
                    "original_period": period,
                    "frequency": freq,
                    "unit": unit,
                    "version": r["version"],
                    "first_seen": r["version_first_seen"],
                    "published": r["published"]
                    if r["publication_precision"] == "timestamp"
                    else None,
                    "revised": len(event["revision_chain"]) > 1,
                    **(
                        {"parent": source + "." + parent, "component": True}
                        if parent
                        else {}
                    ),
                }
    return list(rows.values())


def citation(row):
    # No copied note, browser state or unrestricted user field enters the adapter.
    return {k: row[k] for k in ("id", "version", "published", "quote")} | {
        "first_seen": row["version_first_seen"],
        "period": row["observation_period"],
        "value": None,
        "unit": "",
    }


def run(issue, as_of, *, replies=None, limit=3, mode="interpretation"):
    snapshot = ledger.replay(issue, as_of)
    if not snapshot:
        raise ValueError("No frozen issue available")
    cutoff = snapshot["cutoff"]
    points = _observations(issue, datetime.fromisoformat(cutoff))
    analysis = discovery.discover(points, cutoff)
    dates = {p["id"]: p["period"] for p in points}
    claim = hypothesis.nominate(snapshot)
    public = [
        (e, r)
        for e, r in hypothesis.records(snapshot)
        if not r["stale"] and not r["warning"] and r["version"] and r["urls"]
    ]
    citations = [
        citation(r)
        for _, r in public
        if r["quote"] and r["publication_precision"] == "timestamp"
    ]
    items, decisions, logs = [], [], []
    for event, row in public:
        ident = row["id"]
        matched = [
            c
            for c in analysis["candidates"]
            if any(
                i.startswith(ident + "/") and dates.get(i) == c["window"][1]
                for i in c["evidence"]
            )
        ]
        reasons = []
        correction = event["outcome"] == "revised"
        fresh = event["outcome"] in {"new", "baseline", "revised"}
        question = bool(claim and claim["event"] == event["id"])
        checkable = bool(row["quote"] or row["values"])
        passed = [
            c
            for c in matched
            if c["tier"] == "eligible" and c["kind"] not in ("pair", "lag")
        ]
        old = event["selection_reason"] is None
        if not fresh:
            reasons.append("no_new_evidence")
        if not checkable:
            reasons.append("no_verifiable_next_step")
        if not (passed or correction):
            reasons.append("no_confirmed_signal")
        if question:
            reasons.append("test_next_month_separately")
        eligible = fresh and checkable and (bool(passed) or correction)
        verdict = challenge.examine(citations, cutoff, (replies or {}).get(ident))
        if verdict["verified"] and not any(
            x["id"] == ident for x in verdict["log"]["references"]
        ):
            verdict = challenge.examine(citations, cutoff, {"findings": []})
        logs.append({"id": ident, **verdict["log"]})
        impact = len({p["kind"] for p in passed})
        # Lexicographic priorities, no fitted editorial weights.
        priority = (correction, fresh, impact, checkable)
        decisions.append(
            {
                "id": ident,
                "event_id": event["id"],
                "priority": priority,
                "research_priority": (
                    question,
                    bool(row["disagreement"]),
                    checkable,
                    impact,
                ),
                "tier": "correct"
                if correction and eligible
                else "review"
                if eligible
                else "research"
                if question
                else "archive",
                "reasons": reasons,
                "matches": [p["id"] for p in matched],
            }
        )
        body = row["fact"] or row["title"]
        items.append(
            {
                "id": ident,
                "event_id": event["id"],
                "published": row["published"],
                "first_seen": row["version_first_seen"],
                "precision": row["publication_precision"],
                "title": row["title"],
                "body": body,
                "legacy_score": 1 if old else None,
                "observation_period": row["observation_period"],
                "eligible": fresh and checkable,
                "ai_body": body + " " + verdict["body"]
                if verdict["verified"]
                else body,
            }
        )
    daily = sorted(decisions, key=lambda x: x["priority"], reverse=True)
    research = sorted(decisions, key=lambda x: x["research_priority"], reverse=True)
    shortlist = [x["id"] for x in daily if x["tier"] in ("correct", "review")]
    for item in items:
        i = item["id"]
        item["score"] = len(shortlist) - shortlist.index(i) if i in shortlist else None
        item["ai_score"] = item["score"]
        if item["body"] != item["ai_body"] and mode == "nomination":
            item["ai_score"] = (item["score"] or 0) + 1
    trial = blind.prepare(items, cutoff, limit=limit, mode=mode)
    return {
        "schema": "shadow-1",
        "cutoff": cutoff,
        "coverage": snapshot["coverage"],
        "excluded": snapshot["excluded"],
        "analysis": analysis,
        "original_periods": {p["id"]: p["original_period"] for p in points},
        "decisions": decisions,
        "research": [r["id"] for r in research if r["tier"] != "archive"],
        "daily": shortlist[:limit],
        "spot_check": [r["id"] for r in reversed(daily) if r["id"] not in shortlist][
            :1
        ],
        "hypothesis": claim,
        "trial": trial,
        "adapter": logs,
        "inputs": items,
        "limits": "Offline descriptive comparison only. No publication or predictive claim.",
    }


def desk(report, follows):
    """Local ordering only. Followed identifiers never enter the blind set or log."""
    return sorted(
        (
            x
            for x in report["decisions"]
            if x["event_id"] in follows or x["id"] in follows
        ),
        key=lambda x: x["priority"],
        reverse=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition", type=Path)
    parser.add_argument(
        "output", type=Path, help="New private directory outside the archive"
    )
    parser.add_argument("--cutoff", type=datetime.fromisoformat)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.edition.resolve().parent):
        parser.error("Use a separate output directory")
    issue = json.loads(args.edition.read_text())
    report = run(issue, args.cutoff or datetime.fromisoformat(issue["cutoff"]))
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    ballot = report["trial"]["ballot"]
    for name, payload in [("ballot", ballot), ("reviewer", report)]:
        with (args.output / (name + ".json")).open("x") as file:
            json.dump(payload, file, ensure_ascii=False, allow_nan=False, indent=2)


if __name__ == "__main__":
    main()
