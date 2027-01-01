"""Read-only editorial comparison over published editions."""

from collections import Counter
from datetime import datetime

from macropulse.daily import archive, experiment, ledger
from macropulse.daily.china import SH

ARM_LIMIT = 3
AXES = ("novelty", "magnitude", "relevance", "reliability", "divergence", "research")


def _instant(value):
    try:
        result = datetime.fromisoformat(value)
        return result if result.utcoffset() is not None else None
    except (TypeError, ValueError, OverflowError):
        return None


def employment_context(issue, row):
    """Link the original monthly BLS record to its separate annual context."""
    cutoff = _instant(issue.get("cutoff"))
    if (
        cutoff is None
        or not archive.NAME.fullmatch(issue.get("edition", ""))
        or row.get("source") != "bls"
        or row.get("metric") != "jobs"
        or row.get("region") != "美国"
        or not row.get("version")
        or sum(candidate.get("id") == row["id"] for candidate in issue["entries"]) != 1
    ):
        return None
    visibility = _visibility(row, cutoff)
    if visibility not in ("timestamp", "publication_unknown"):
        return None
    return {
        "edition": issue["edition"],
        "record": row["id"],
        "version": row["version"],
        "period": row.get("period") or row["day"],
        "country": "USA",
        "annual_end": min(cutoff.astimezone(SH).year, int(issue["edition"][:4])) - 1,
    }


def briefing_context(folder, country, stamp):
    """Show an archived reference beside, and outside, an applied briefing."""
    if country != "USA":
        return None
    try:
        issue = archive.latest(folder)
        cutoff = _instant(issue.get("cutoff"))
        if cutoff is None or cutoff > stamp:
            return None
        for row in issue["entries"]:
            if context := employment_context(issue, row):
                return context
    except (OSError, TypeError, ValueError, KeyError):
        return None
    return None


def _chain(folder, issue, cutoff):
    files = [row["file"] for row in issue.get("history", [])]
    if not files or files[0] != issue["edition"] + ".html":
        return []
    rows, content, days, seen = [], set(), set(), set()
    for file in reversed(files):
        key = file.removesuffix(".html")
        if not file.endswith(".html") or not archive.NAME.fullmatch(key) or key in seen:
            continue
        seen.add(key)
        try:
            original = issue if key == issue["edition"] else archive.read(folder, key)
            stamp = _instant(original.get("cutoff"))
            if original["edition"] != key or stamp is None or stamp > cutoff:
                continue
            date = stamp.astimezone(SH).date().isoformat()
            entries = original["entries"]
            complete = bool(entries) and all(
                row.get("id") and row.get("version") for row in entries
            )
            fingerprint = (
                frozenset((row["id"], row["version"]) for row in entries)
                if complete
                else None
            )
            status = (
                "unverified"
                if not complete
                else "repeated_evidence"
                if fingerprint in content
                else "same_day"
                if date in days
                else "independent"
            )
            if complete:
                content.add(fingerprint)
            if status == "independent":
                days.add(date)
            rows.append({"edition": key, "date": date, "status": status})
        except (OSError, TypeError, ValueError, KeyError):
            continue
    return rows


def _visibility(row, cutoff):
    seen = row.get("first_seen")
    version_seen = row.get("version_first_seen")
    if any(value and _instant(value) is None for value in (seen, version_seen)):
        return "invalid_availability"
    if any(value and _instant(value) > cutoff for value in (seen, version_seen)):
        return "after_cutoff"
    if not (seen and version_seen):
        # Legacy editions only record the minute of first intake. Keep the
        # original text and do not assign the edition's seconds to that intake.
        try:
            seen_minute = datetime.strptime(row["first"], "%Y-%m-%d %H:%M").replace(
                tzinfo=SH
            )
        except (KeyError, TypeError, ValueError):
            return "availability_unknown"
        if seen_minute > cutoff:
            return "after_cutoff"
    try:
        precision, available = ledger.publication(row)
    except (KeyError, TypeError, ValueError):
        return "publication_unknown"
    if available > cutoff:
        return "after_cutoff"
    return "timestamp" if precision == "timestamp" else "publication_unknown"


def _rows(issue, cutoff, snapshot, shadow):
    entries = issue["entries"]
    counts = Counter(row["id"] for row in entries)
    major, signals_by_rule = set(issue.get("major", [])), set(issue.get("signals", []))
    linked = Counter(
        ref for card in issue.get("links", []) for ref in card.get("evidence", [])
    )
    decisions = {row["id"]: row for row in shadow["decisions"]}
    kinds = {
        candidate["id"]: candidate["kind"]
        for candidate in shadow["analysis"]["candidates"]
    }
    events = {
        row["id"]: event for event in snapshot["events"] for row in event["records"]
    }
    rows, excluded = [], Counter()
    for row in entries:
        ident = row["id"]
        if counts[ident] != 1:
            excluded["ambiguous_record"] += 1
            continue
        event = events.get(ident)
        decision = decisions.get(ident, {})
        signals = [kinds[key] for key in decision.get("matches", []) if key in kinds]
        reasons = []
        if event and event["primary_id"] != ident:
            reasons.append("duplicate_event")
        if not row.get("version") or not row.get("urls"):
            reasons.append("identity_unverified")
        if ledger.source_role(row) not in ledger.EVIDENCE:
            reasons.append("secondary_source")
        if row.get("stale") or row.get("warning") or row.get("provisional"):
            reasons.append("source_limited")
        visibility = _visibility(row, cutoff)
        if visibility != "timestamp":
            reasons.append(visibility)
        if not row.get("badge") in {"新增", "基线", "修订", "补全"}:
            reasons.append("not_fresh_at_cutoff")
        excluded.update(reasons)
        rows.append(
            {
                "id": ident,
                "event": event["id"] if event else ident,
                "source": row["source"],
                "published": row.get("published") or None,
                "first_seen": row.get("first_seen") or row.get("first") or None,
                "version": row.get("version"),
                "version_first_seen": row.get("version_first_seen"),
                "outcome": event["outcome"] if event else None,
                "selection": "major"
                if ident in major
                else "signal"
                if ident in signals_by_rule
                else "unselected",
                "archived_reason": event["selection_reason"]
                if issue.get("ledger") and event and event["primary_id"] == ident
                else None,
                "exclusions": reasons,
                "axes": dict(
                    zip(
                        AXES,
                        (
                            row.get("badge"),
                            signals,
                            linked[ident],
                            visibility,
                            [
                                name
                                for name in signals
                                if name == "component_divergence"
                            ],
                            decision.get("tier"),
                        ),
                        strict=True,
                    )
                ),
            }
        )
    return rows, dict(excluded)


def _arms(issue, rows, shadow):
    pool = {row["id"]: row for row in rows if not row["exclusions"]}

    def unique(ids):
        events, unique_ids = set(), []
        for ident in ids:
            row = pool.get(ident)
            if row and row["event"] not in events:
                events.add(row["event"])
                unique_ids.append(ident)
        return unique_ids

    arms = {
        "recent": unique(
            sorted(
                pool,
                key=lambda ident: (_instant(pool[ident]["published"]), ident),
                reverse=True,
            )
        ),
        "published_rule": unique(issue.get("major", []) + issue.get("signals", [])),
        "quantitative": unique(shadow["daily"]),
    }
    count = min(ARM_LIMIT, *(len(ids) for ids in arms.values()))
    any_picked = set().union(*[set(ids[:count]) for ids in arms.values()])
    return {
        "limit": ARM_LIMIT,
        "comparable_count": count,
        "eligible": len(pool),
        "sources": sorted({row["source"] for row in pool.values()}),
        "arms": {key: ids[:count] for key, ids in arms.items()},
        "available_counts": {key: len(ids) for key, ids in arms.items()},
        "review_omission": next(
            (
                ident
                for ident in arms["recent"]
                if ident not in any_picked and ident not in arms["published_rule"]
            ),
            None,
        ),
    }


def audit_issue(folder, issue):
    cutoff = _instant(issue.get("cutoff"))
    if cutoff is None or type(issue.get("rule_version")) is not int:
        return None
    try:
        snapshot = ledger.replay(issue, cutoff)
        if not snapshot or snapshot["cutoff"] != issue["cutoff"]:
            return None
        shadow = experiment.run(issue, cutoff, limit=len(issue["entries"]))
        rows, excluded = _rows(issue, cutoff, snapshot, shadow)
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    history = _chain(folder, issue, cutoff)
    independent = [row["edition"] for row in history if row["status"] == "independent"]
    return {
        "schema": 1,
        "edition": issue["edition"],
        "cutoff": issue["cutoff"],
        "original_rule": issue["rule_version"],
        "rows": rows,
        "source_exclusions": snapshot["excluded"] if issue.get("ledger") else None,
        "screen_exclusions": excluded,
        "comparison": _arms(issue, rows, shadow),
        "history": history,
        "independent_days": len(independent),
        "holdout_edition": independent[-1] if len(independent) > 1 else None,
    }
