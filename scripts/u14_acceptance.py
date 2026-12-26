"""U14 real-data acceptance (subagent A writes; MAIN runs post-import).

READ-ONLY against the RUNNING query API. No DB writes, no FRED key usage,
no credentials printed. Fetches every stored vintage for the U14 pilot
indicator gdp_real_level_usa / USA, then verifies the archive view, the
UNCHANGED U10 official replay, the three-point comparison, the release-
evidence marks, same-value annotations and the no-look-ahead guarantee
against the public probe pins (evidence/U14/probe/release-evidence.json):

  2024Q1 first release  2024-04-25 -> 22768.866 (advance estimate)
  2024Q1 second estimate 2024-05-30 -> 22749.846 (DOWNWARD -19.020, verified)
  2024Q1 later revision  2026-09-30 -> 23115.975 (the FIRST vintage carrying the
    revised value). The read-only probe sampled only 4 vintages and saw
    2026-11-25 -> 23115.975; the full 46-vintage import reveals 23115.975 first
    appears 2026-09-30 (2026-10-29 / 2026-11-25 republish it UNCHANGED). The
    genuine day-before-revision boundary is therefore 2026-09-29, with
    23082.119 carried from 2025-09-25 through 2026-08-26. Pins below reflect the
    full chain (actual observed data), not the incomplete probe sample.

Writes evidence/U14/acceptance.json (sanitized PUBLIC values only) and
prints PASS/FAIL per check; exit 0 iff ALL checks pass, else 1.

Run (MAIN, after the real local-DB import, API serving):
  API_URL=http://127.0.0.1:8000 PYTHONPATH=src \
    ~/venvs/mp-dev/bin/python scripts/u14_acceptance.py

The API base URL comes from the API_URL env (contract), default
http://127.0.0.1:8000. --api-url / --output override. This script never
imports the catalog: the indicator id / unit are pinned constants below.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

# Allow `python scripts/u14_acceptance.py` with or without PYTHONPATH=src.
_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from macropulse.views import replay
from macropulse.views import vintage_archive as va
from macropulse.views.client import QueryServiceClient, QueryServiceError

INDICATOR = "gdp_real_level_usa"
COUNTRY = "USA"
UNIT = "billions_chained_2017_usd_saar"
PILOT_PERIOD = "2024-01-01"  # 2024 Q1

# Public probe pins (evidence/U14/probe/release-evidence.json).
FIRST_RELEASE = date(2024, 4, 25)
FIRST_VALUE = 22768.866
SECOND_RELEASE = date(2024, 5, 30)
SECOND_VALUE = 22749.846
# First release carrying the revised 2024Q1 value (full-chain boundary; the
# probe's 2026-11-25 sample republishes it unchanged — see module docstring).
NEW_RELEASE = date(2026, 9, 30)
NEW_VALUE = 23115.975
PRE_REVISION_VALUE = 23082.119  # value carried up to 2026-09-29
EXPECTED_DELTA = -19.02  # 22749.846 - 22768.866, exact

CUTOFFS = (date(2024, 4, 24), FIRST_RELEASE, date(2026, 9, 29), NEW_RELEASE)


def _dec(value: float | None) -> Decimal | None:
    return None if value is None else Decimal(repr(value))


def _pilot_selection(result, period: str = PILOT_PERIOD):
    for sel in result.selections:
        if sel.period == period:
            return sel
    return None


def run_checks(client: QueryServiceClient) -> list[dict]:
    """Fetch once, then evaluate every acceptance check (read-only)."""
    checks: list[dict] = []

    def record(name: str, passed: bool, detail: dict) -> None:
        checks.append({"check": name, "passed": bool(passed), "detail": detail})

    indicators = client.indicators()
    registered = any(i.get("indicator_id") == INDICATOR for i in indicators)
    record("indicator_registered", registered, {"indicator_id": INDICATOR})

    obs = client.observations(indicator_id=INDICATOR, country_iso3=COUNTRY)
    record("rows_served", len(obs) > 0, {"n_rows": len(obs)})

    real = [o for o in obs if o.get("evidence_label") == "real"]
    record(
        "evidence_label_real_every_row",
        len(obs) > 0 and len(real) == len(obs),
        {"n_real": len(real), "n_rows": len(obs)},
    )

    pilot = [o for o in obs if o.get("period") == PILOT_PERIOD]
    distinct = {_dec(o.get("value")) for o in pilot if o.get("value") is not None}
    record(
        "two_genuinely_different_values_2024Q1",
        len(distinct) >= 2,
        {
            "n_distinct_values": len(distinct),
            "values": sorted(str(d) for d in distinct),
        },
    )

    # --- official replay (UNCHANGED U10 engine) at the four cutoffs ---
    replay_results = {c: replay.replay_at_cutoff(obs, c) for c in CUTOFFS}

    sel = _pilot_selection(replay_results[date(2024, 4, 24)])
    record(
        "replay_before_first_release_after_cutoff",
        sel is not None and sel.status == "after_cutoff",
        {"cutoff": "2024-04-24", "status": getattr(sel, "status", None)},
    )

    sel = _pilot_selection(replay_results[FIRST_RELEASE])
    record(
        "replay_first_release_boundary",
        sel is not None
        and sel.status == "ok"
        and _dec(sel.selected_value) == _dec(FIRST_VALUE)
        and sel.selected_vintage == FIRST_RELEASE.isoformat(),
        {
            "cutoff": FIRST_RELEASE.isoformat(),
            "status": getattr(sel, "status", None),
            "value": getattr(sel, "selected_value", None),
            "vintage": getattr(sel, "selected_vintage", None),
        },
    )

    sel = _pilot_selection(replay_results[date(2026, 9, 29)])
    # The selected VINTAGE may be a later same-value vintage; assert VALUE.
    record(
        "replay_day_before_revision_value",
        sel is not None
        and sel.status == "ok"
        and _dec(sel.selected_value) == _dec(PRE_REVISION_VALUE),
        {
            "cutoff": "2026-09-29",
            "status": getattr(sel, "status", None),
            "value": getattr(sel, "selected_value", None),
            "vintage": getattr(sel, "selected_vintage", None),
        },
    )

    sel = _pilot_selection(replay_results[NEW_RELEASE])
    record(
        "replay_new_release_boundary",
        sel is not None
        and sel.status == "ok"
        and _dec(sel.selected_value) == _dec(NEW_VALUE)
        and sel.selected_vintage == NEW_RELEASE.isoformat(),
        {
            "cutoff": NEW_RELEASE.isoformat(),
            "status": getattr(sel, "status", None),
            "value": getattr(sel, "selected_value", None),
            "vintage": getattr(sel, "selected_vintage", None),
        },
    )

    # --- archive view (stored-snapshot visibility) at the same cutoffs ---
    archive_results = {c: va.archive_at_cutoff(obs, c) for c in CUTOFFS}

    sel = _pilot_selection(archive_results[date(2024, 4, 24)])
    record(
        "archive_before_first_vintage_not_yet_visible",
        sel is not None and sel.status == "not_yet_visible",
        {"cutoff": "2024-04-24", "status": getattr(sel, "status", None)},
    )

    sel = _pilot_selection(archive_results[FIRST_RELEASE])
    record(
        "archive_first_release_boundary",
        sel is not None
        and sel.status == "ok"
        and _dec(sel.selected_value) == _dec(FIRST_VALUE)
        and sel.selected_vintage == FIRST_RELEASE.isoformat(),
        {
            "cutoff": FIRST_RELEASE.isoformat(),
            "status": getattr(sel, "status", None),
            "value": getattr(sel, "selected_value", None),
            "vintage": getattr(sel, "selected_vintage", None),
        },
    )

    sel = _pilot_selection(archive_results[date(2026, 9, 29)])
    record(
        "archive_day_before_revision_value",
        sel is not None
        and sel.status == "ok"
        and _dec(sel.selected_value) == _dec(PRE_REVISION_VALUE),
        {
            "cutoff": "2026-09-29",
            "status": getattr(sel, "status", None),
            "value": getattr(sel, "selected_value", None),
            "vintage": getattr(sel, "selected_vintage", None),
        },
    )

    sel = _pilot_selection(archive_results[NEW_RELEASE])
    record(
        "archive_new_release_boundary",
        sel is not None
        and sel.status == "ok"
        and _dec(sel.selected_value) == _dec(NEW_VALUE)
        and sel.selected_vintage == NEW_RELEASE.isoformat(),
        {
            "cutoff": NEW_RELEASE.isoformat(),
            "status": getattr(sel, "status", None),
            "value": getattr(sel, "selected_value", None),
            "vintage": getattr(sel, "selected_vintage", None),
        },
    )

    # --- three-point comparison (verified, exact delta) ---
    comparison = va.three_timepoints(obs, COUNTRY, INDICATOR, UNIT, PILOT_PERIOD)
    delta_ok = comparison.delta is not None and Decimal(
        repr(comparison.delta)
    ) == Decimal("-19.020")
    record(
        "three_point_verified_exact_delta",
        comparison.verified is True
        and comparison.first_release == FIRST_RELEASE
        and _dec(comparison.first_value) == _dec(FIRST_VALUE)
        and comparison.revision_cutoff == SECOND_RELEASE
        and _dec(comparison.revision_value) == _dec(SECOND_VALUE)
        and delta_ok,
        {
            "verified": comparison.verified,
            "before_cutoff": comparison.before_cutoff.isoformat()
            if comparison.before_cutoff
            else None,
            "first_release": comparison.first_release.isoformat()
            if comparison.first_release
            else None,
            "first_value": comparison.first_value,
            "revision_cutoff": comparison.revision_cutoff.isoformat()
            if comparison.revision_cutoff
            else None,
            "revision_value": comparison.revision_value,
            "delta": comparison.delta,
        },
    )

    # --- release-evidence marks + INDEPENDENT transition recount ---
    marks = va.vintage_marks(obs)
    mark = next((m for m in marks if m["period"] == PILOT_PERIOD), None)
    ordered = sorted(pilot, key=lambda o: o.get("vintage") or "")
    values = [o.get("value") for o in ordered]
    changes = same = 0
    for a, b in pairwise(values):
        if a is None or b is None:
            continue
        if Decimal(repr(a)) == Decimal(repr(b)):
            same += 1
        else:
            changes += 1
    marks_ok = (
        mark is not None
        and mark["first_stored"] == FIRST_RELEASE.isoformat()
        and mark["earliest_archive_visible"] == FIRST_RELEASE.isoformat()
        and mark["confirmed_first_release"] == FIRST_RELEASE.isoformat()
        and mark["n_value_changes"] == changes
        and mark["n_same_value_transitions"] == same
    )
    record(
        "marks_distinct_and_independent_recount",
        marks_ok,
        {
            "first_stored": mark["first_stored"] if mark else None,
            "earliest_archive_visible": mark["earliest_archive_visible"]
            if mark
            else None,
            "confirmed_first_release": mark["confirmed_first_release"]
            if mark
            else None,
            "n_vintages": mark["n_vintages"] if mark else None,
            "engine_changes": mark["n_value_changes"] if mark else None,
            "recount_changes": changes,
            "engine_same": mark["n_same_value_transitions"] if mark else None,
            "recount_same": same,
        },
    )

    # --- no look-ahead: replay confirmed_release / archive vintage <= cutoff ---
    replay_ok = True
    archive_ok = True
    for c in CUTOFFS:
        for s in replay_results[c].selections:
            if s.status == "ok" and (s.confirmed_release or "") > c.isoformat():
                replay_ok = False
        for s in archive_results[c].selections:
            if s.status == "ok" and (s.selected_vintage or "") > c.isoformat():
                archive_ok = False
    record(
        "no_lookahead_replay", replay_ok, {"cutoffs": [c.isoformat() for c in CUTOFFS]}
    )
    record(
        "no_lookahead_archive",
        archive_ok,
        {"cutoffs": [c.isoformat() for c in CUTOFFS]},
    )

    # --- release-evidence rows: DATE precision + confirmed==vintage convention ---
    evidence = va.release_evidence_rows(obs)
    pilot_evidence = [r for r in evidence if r["period"] == PILOT_PERIOD]
    precision_ok = len(evidence) > 0 and all(r["precision"] == "date" for r in evidence)
    convention_ok = all(r["confirmed_release"] == r["vintage"] for r in pilot_evidence)
    record(
        "release_evidence_date_precision_and_convention",
        precision_ok and convention_ok,
        {
            "n_evidence_rows": len(evidence),
            "n_pilot_evidence_rows": len(pilot_evidence),
            "all_precision_date": precision_ok,
            "pilot_confirmed_equals_vintage": convention_ok,
        },
    )

    # --- NULL rows carry a missing_reason, never zero-filled ---
    nulls = [o for o in obs if o.get("value") is None]
    nulls_ok = all(o.get("missing_reason") for o in nulls)
    record(
        "null_rows_named_never_zero_filled",
        nulls_ok,
        {"n_null_rows": len(nulls), "all_have_missing_reason": nulls_ok},
    )

    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--api-url",
        default=os.environ.get("API_URL", "http://127.0.0.1:8000"),
        help="query API base URL (default: API_URL env or http://127.0.0.1:8000)",
    )
    parser.add_argument(
        "--output",
        default=str(_REPO_ROOT / "evidence" / "U14" / "acceptance.json"),
        help="path for the sanitized acceptance JSON receipt",
    )
    args = parser.parse_args(argv)

    client = QueryServiceClient(base_url=args.api_url)
    try:
        client.health()
        checks = run_checks(client)
    except QueryServiceError as exc:
        print(f"FAIL setup: query API unreachable at {args.api_url}: {exc}")
        return 1

    all_pass = all(c["passed"] for c in checks)
    for c in checks:
        print(f"{'PASS' if c['passed'] else 'FAIL'} {c['check']}")
    print(f"\n{sum(c['passed'] for c in checks)}/{len(checks)} checks passed")

    receipt = {
        "unit": "U14",
        "indicator_id": INDICATOR,
        "country_iso3": COUNTRY,
        "api_url": args.api_url,
        "all_pass": all_pass,
        "n_checks": len(checks),
        "n_passed": sum(c["passed"] for c in checks),
        "checks": checks,
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"wrote {out}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
