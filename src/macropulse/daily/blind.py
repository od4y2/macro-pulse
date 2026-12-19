"""Build and score offline Daily ballots. Store key separately from ballot.

prepare returns a randomized ballot and the private key for four arms. The
interpretation trial holds the statistical events fixed and changes only the
text. The nomination trial uses AI scores to rank and displays the base text.
Exact release timestamps and calendar periods have separate rankings. Limit
is the total per arm across both strata. Missing scores mean the rule did not
trigger. Candidate content and scores must already be frozen at the cutoff.

reveal accepts a mapping from ballot_id to a rating. Each rating has a reason,
reading_value (0 through 2), and the boolean fields in RATING_FLAGS. Optional
tuning_minutes and cost are nonnegative. A caller may attach arm-level tuning
and cost, audit output, and a day_type (quiet, policy, revision) to the report
before evaluating multiple independent editions with promotion.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, datetime
from math import isfinite
from random import Random

ARMS = ("recent", "legacy", "statistical", "statistical_ai")
STRATA = ("timestamp", "period")
RATING_FLAGS = (
    "active_recheck",
    "new_verifiable_question",
    "important_omission",
    "duplicate",
    "misleading",
    "followup_support",
    "insufficient_evidence",
)
DAY_TYPES = {"quiet", "policy", "revision"}
MODES = {"interpretation", "nomination"}


def _instant(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("an aware timestamp is required")
    return stamp


def _amount(value):
    return type(value) in (int, float) and isfinite(value) and value >= 0


def _score(row, field):
    value = row.get(field)
    if value is not None and (type(value) not in (int, float) or not isfinite(value)):
        raise ValueError(f"{field} must be a finite number or null")
    return value


def _available(row, cutoff):
    for field in ("first_seen", "version_first_seen"):
        if row.get(field) and _instant(row[field]) > cutoff:
            return False
    value = row.get("published")
    if not value:
        return True
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is not None:
        return stamp <= cutoff
    return stamp.date() < cutoff.date()


def _period(row):
    value = row.get("observation_period") or row.get("published") or ""
    return value[:10]


def _text(row, use_ai=False):
    body = row.get("ai_body") if use_ai else None
    return row["title"].strip(), (body or row["body"]).strip()


def _signature(text):
    return tuple(" ".join(value.split()) for value in text)


def _rank(rows, field):
    scored = [
        (score, row["id"], row)
        for row in rows
        if (score := _score(row, field)) is not None
    ]
    return [row for _, _, row in sorted(scored, key=lambda item: (-item[0], item[1]))]


def _picks(rows, *, use_ai=False, paired=False):
    """A card and event can each consume at most one slot within an arm."""
    events, contents, paired_contents = set(), set(), set()
    picks = []
    for row in rows:
        event = row["event_id"]
        text = _text(row, use_ai)
        signature = _signature(text)
        alternative = _signature(_text(row, True)) if paired else None
        if event in events or signature in contents or alternative in paired_contents:
            continue
        picks.append((row, text))
        events.add(event)
        contents.add(signature)
        if paired:
            paired_contents.add(alternative)
    return picks


def _arms(rows, stratum, mode):
    if stratum == "timestamp":
        newest = sorted(
            rows, key=lambda row: (_instant(row["published"]), row["id"]), reverse=True
        )
    else:
        newest = sorted(rows, key=lambda row: (_period(row), row["id"]), reverse=True)
    stats = _picks(_rank(rows, "score"), paired=mode == "interpretation")
    if mode == "interpretation":
        ai = [(row, _text(row, True)) for row, _ in stats]
    else:
        scored = [
            dict(
                row,
                nomination_score=ai_score
                if ai_score is not None
                else _score(row, "score"),
            )
            for row in rows
            if (ai_score := _score(row, "ai_score")) is not None
            or _score(row, "score") is not None
        ]
        ai = _picks(_rank(scored, "nomination_score"))
    return {
        "recent": _picks(newest),
        "legacy": _picks(_rank(rows, "legacy_score")),
        "statistical": stats,
        "statistical_ai": ai,
    }


def _balanced(arms, limit, mode):
    selected = {stratum: {arm: [] for arm in ARMS} for stratum in STRATA}
    used = {arm: set() for arm in ARMS}

    def available(stratum):
        quota = {}
        for arm in ARMS:
            if mode == "interpretation" and arm in ("statistical", "statistical_ai"):
                continue
            quota[arm] = next(
                (
                    pick
                    for pick in arms[stratum][arm]
                    if _signature(pick[1]) not in used[arm]
                ),
                None,
            )
        if mode == "interpretation":
            stat, ai = "statistical", "statistical_ai"
            quota[stat], quota[ai] = next(
                (
                    (left, right)
                    for left, right in zip(
                        arms[stratum][stat], arms[stratum][ai], strict=True
                    )
                    if _signature(left[1]) not in used[stat]
                    and _signature(right[1]) not in used[ai]
                ),
                (None, None),
            )
        return quota if all(quota.values()) else None

    for _ in range(limit):
        strata = sorted(STRATA, key=lambda name: len(selected[name]["recent"]))
        for stratum in strata:
            choices = available(stratum)
            if choices:
                for arm, pick in choices.items():
                    selected[stratum][arm].append(pick)
                    used[arm].add(_signature(pick[1]))
                break
        else:
            break
    return selected


def prepare(items, cutoff: str, *, limit=3, seed=0, mode="interpretation") -> dict:
    """Make a shareable ballot and a separate key with balanced arm membership."""
    until = _instant(cutoff)
    if mode not in MODES:
        raise ValueError("unknown trial mode")
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")

    catalog = defaultdict(list)
    strata = defaultdict(list)
    seen_ids = set()
    for row in items:
        if not _available(row, until):
            continue
        if row["id"] in seen_ids:
            raise ValueError("duplicate candidate ID")
        seen_ids.add(row["id"])
        if row["precision"] not in ("timestamp", "date", "period"):
            raise ValueError("unknown publication precision")
        record = {
            "id": row["id"],
            "eligible": row["eligible"] is True,
            "triggered": {
                "recent": True,
                "legacy": _score(row, "legacy_score") is not None,
                "statistical": _score(row, "score") is not None,
                "statistical_ai": _score(row, "score") is not None
                or (mode == "nomination" and _score(row, "ai_score") is not None),
            },
        }
        catalog[row["event_id"]].append(record)
        if not record["eligible"]:
            continue
        stratum = (
            "timestamp"
            if row["precision"] == "timestamp" and row.get("published")
            else "period"
        )
        strata[stratum].append(row)

    # Duplicate event versions use the most recently observed eligible version.
    latest = {}
    for row in sorted(
        (row for rows in strata.values() for row in rows),
        key=lambda row: (
            _instant(row.get("version_first_seen") or row["first_seen"]),
            row["id"],
        ),
    ):
        latest[row["event_id"]] = row
    arms = {
        stratum: _arms(
            [row for row in strata[stratum] if latest[row["event_id"]] is row],
            stratum,
            mode,
        )
        for stratum in STRATA
    }
    cards = {}
    selections = {name: {} for name in ARMS}
    for stratum, choices in _balanced(arms, limit, mode).items():
        for arm, picks in choices.items():
            selection = []
            for row, text in picks:
                sig = _signature(text)
                cards.setdefault(sig, text)
                selection.append((row["event_id"], row["id"], sig))
            selections[arm][stratum] = selection
    order = sorted(cards)
    Random(seed).shuffle(order)
    ids = {sig: f"B{i:03d}" for i, sig in enumerate(order, 1)}
    ballot = [
        {"ballot_id": ids[sig], "title": cards[sig][0], "body": cards[sig][1]}
        for sig in order
    ]
    for picks_by_stratum in selections.values():
        for stratum, picks in picks_by_stratum.items():
            picks_by_stratum[stratum] = [
                {"ballot_id": ids[sig], "event_id": event_id, "id": record_id}
                for event_id, record_id, sig in picks
            ]
    return {
        "ballot": {"cutoff": cutoff, "items": ballot},
        "key": {
            "cutoff": cutoff,
            "mode": mode,
            "selections": selections,
            "catalog": {
                event_id: sorted(records, key=lambda row: row["id"])
                for event_id, records in catalog.items()
            },
            "quiet": not any(
                row["eligible"] and row["triggered"]["statistical"]
                for records in catalog.values()
                for row in records
            ),
        },
    }


def _rating(raw):
    reason = raw.get("reason")
    value = raw.get("reading_value")
    if (
        not isinstance(reason, str)
        or not reason.strip()
        or type(value) is not int
        or not 0 <= value <= 2
    ):
        raise ValueError(
            "each rating needs a reason and reading_value from 0 through 2"
        )
    if any(type(raw.get(name)) is not bool for name in RATING_FLAGS):
        raise ValueError("provide every rating flag as a boolean")
    result = {
        "reason": reason.strip(),
        "reading_value": value,
        **{name: raw[name] for name in RATING_FLAGS},
    }
    for name in ("tuning_minutes", "cost"):
        amount = raw.get(name, 0)
        if not _amount(amount):
            raise ValueError(f"{name} must be finite and nonnegative")
        result[name] = amount
    return result


def reveal(trial, ratings) -> dict:
    """Reveal balanced groups only when the complete ballot has been rated."""
    ballot, key = trial["ballot"], trial["key"]
    expected = {card["ballot_id"] for card in ballot["items"]}
    if set(ratings) != expected:
        raise ValueError("ratings must match all ballot IDs")
    ratings = {ident: _rating(raw) for ident, raw in ratings.items()}
    summaries = {}
    all_picks = {
        name: [pick for stratum in STRATA for pick in key["selections"][name][stratum]]
        for name in ARMS
    }
    important = {
        p["event_id"]
        for picks in all_picks.values()
        for p in picks
        if ratings[p["ballot_id"]]["important_omission"]
    }
    for name, picks in all_picks.items():
        marks = [ratings[p["ballot_id"]] for p in picks]
        useful = sum(
            r["reading_value"] > 0
            and not (r["duplicate"] or r["misleading"] or r["insufficient_evidence"])
            for r in marks
        )
        actionable = sum(
            (
                r["active_recheck"]
                or r["new_verifiable_question"]
                or r["followup_support"]
            )
            and not (r["duplicate"] or r["misleading"] or r["insufficient_evidence"])
            for r in marks
        )
        summaries[name] = {
            "count": len(picks),
            "useful": useful,
            "actionable": actionable,
            "important_omissions": sorted(important - {p["event_id"] for p in picks}),
            **{
                field: sum(r[field] for r in marks)
                for field in ("reading_value", *RATING_FLAGS, "tuning_minutes", "cost")
            },
        }
    return {
        "cutoff": key["cutoff"],
        "mode": key["mode"],
        "selections": key["selections"],
        "ratings": ratings,
        "arms": summaries,
        "quiet": key["quiet"],
        "comparable": bool(expected),
    }


def audit(trial, official, *, limit=3, seed=0, arm="statistical") -> dict:
    """Sample missed events from catalog and checklist.

    Official records supply event_id, covered and important, plus optional
    publication and observation timestamps used to exclude future records.
    """
    if arm not in ARMS or type(limit) is not int or limit < 0:
        raise ValueError("invalid audit arm or limit")
    key = trial["key"]
    cutoff = _instant(key["cutoff"])
    selected = {
        p["event_id"] for picks in key["selections"][arm].values() for p in picks
    }
    checklist = {}
    for row in official:
        if row["event_id"] in checklist:
            raise ValueError("duplicate official event ID")
        if _available(row, cutoff):
            checklist[row["event_id"]] = row
    causes = defaultdict(list)
    for event_id in sorted(set(checklist) | set(key["catalog"])):
        if event_id in selected:
            continue
        listed = checklist.get(event_id, {})
        records = key["catalog"].get(event_id, ())
        if listed.get("covered") is False:
            cause = "not_covered"
        elif not records:
            cause = "extraction_omission"
        elif not any(r["eligible"] and r["triggered"][arm] for r in records):
            cause = "rule_not_triggered"
        else:
            cause = "ranked_out"
        causes[cause].append(
            {
                "event_id": event_id,
                "cause": cause,
                "official": event_id in checklist,
                "important": listed.get("important") is True,
            }
        )
    counts = {cause: len(rows) for cause, rows in causes.items()}
    missing = sorted(
        row["event_id"] for rows in causes.values() for row in rows if row["important"]
    )
    rng = Random(seed)
    for rows in causes.values():
        rng.shuffle(rows)
    samples = []
    while len(samples) < limit and any(causes.values()):
        for cause in sorted(causes):
            if causes[cause] and len(samples) < limit:
                samples.append(causes[cause].pop())
    return {
        "cutoff": key["cutoff"],
        "arm": arm,
        "official_count": len(checklist),
        "counts": counts,
        "important_omissions": missing,
        "sample": samples,
    }


def promotion(
    reports,
    *,
    min_issues=3,
    mode="interpretation",
    candidate="statistical_ai",
    baseline="statistical",
) -> dict:
    """Require gains at equal volume across independent, representative editions."""
    if (
        type(min_issues) is not int
        or min_issues < 2
        or mode not in MODES
        or candidate not in ARMS
        or baseline not in ARMS
        or candidate == baseline
    ):
        raise ValueError("invalid promotion comparison")
    dates, kinds = set(), set()
    totals = Counter()
    blockers = set()
    for report in reports:
        if report["mode"] != mode:
            continue
        day = _instant(report["cutoff"]).astimezone(UTC).date()
        if day in dates:
            blockers.add("duplicate_issue_day")
            continue
        dates.add(day)
        day_type = report.get("day_type")
        if day_type != "quiet" or report.get("quiet"):
            kinds.add(day_type)
        new, old = report["arms"][candidate], report["arms"][baseline]
        if new["count"] != old["count"]:
            blockers.add("unequal_reading_volume")
        audited = report.get("audit", {})
        gain = new["useful"] - old["useful"]
        totals["useful_gain"] += gain
        totals["issues_with_gain"] += gain > 0
        totals["actionable_gain"] += new["actionable"] - old["actionable"]
        totals["misleading_delta"] += new["misleading"] - old["misleading"]
        missing = {}
        for arm, metrics in ((candidate, new), (baseline, old)):
            missing[arm] = set(metrics["important_omissions"]) | set(
                audited.get(arm, {}).get("important_omissions", ())
            )
        totals["important_omission_delta"] += len(missing[candidate]) - len(
            missing[baseline]
        )
    if len(dates) < min_issues:
        blockers.add("insufficient_independent_issues")
    if not DAY_TYPES <= kinds:
        blockers.add("missing_day_types")
    if totals["useful_gain"] <= 0:
        blockers.add("no_useful_gain")
    if totals["issues_with_gain"] < 2:
        blockers.add("gain_not_repeated")
    if mode == "interpretation" and totals["actionable_gain"] <= 0:
        blockers.add("no_actionable_interpretation_gain")
    if totals["misleading_delta"] > 0:
        blockers.add("more_misleading")
    if totals["important_omission_delta"] > 0:
        blockers.add("more_important_omissions")
    return {
        "eligible": not blockers,
        "issues": len(dates),
        "blockers": sorted(blockers),
        "useful_gain": totals["useful_gain"],
        "issues_with_gain": totals["issues_with_gain"],
        "actionable_gain": totals["actionable_gain"],
        "misleading_delta": totals["misleading_delta"],
        "important_omission_delta": totals["important_omission_delta"],
    }
