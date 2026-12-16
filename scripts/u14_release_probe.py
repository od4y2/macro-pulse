"""U14 minimal read-only release-evidence probe (GDPC1 pilot).

Decides, with PUBLIC evidence, whether official GDPC1 release dates can be
mapped to specific ALFRED vintages (confirmed event-to-vintage mapping) or
whether U14 must stay in explicitly labeled archive-only mode:

1. fred/series/release?series_id=GDPC1      -> the release GDPC1 belongs to;
2. fred/release/series?release_id&search    -> GDPC1 is in that release;
3. fred/release/dates?release_id            -> official publication dates;
4. fred/series/vintagedates?series_id       -> ALFRED vintage dates;
5. mapping: vintage dates that ARE official release dates vs those that are
   not (a non-release vintage stays archive-only, never a claimed release);
6. three 2024Q1 snapshots: first-release window (2024-04/05), the U13 old
   vintage 2025-12-23 and the U13 new vintage 2026-11-25 (revision proof);
7. default-realtime behavior: what vintage a plain (non-realtime) fetch
   returns - the scheduled-refresh path's semantics.

Every request is a read-only GET to api.stlouisfed.org ONLY (the existing
approved FRED host). The key is loaded via the audit_sources setdefault
loader and NEVER printed; output URLs are key-free endpoint names. Output
is sanitized public metadata (dates, values, titles, counts, categories).

Run:
    PYTHONPATH=src ~/venvs/mp-dev/bin/python scripts/u14_release_probe.py

Exit 0 = probe COMPLETED (a blocked dependency is a valid, categorized
result); 1 = unexpected tooling error.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from audit_sources import _load_local_env

from macropulse.connectors.fred import FredConnector

FRED_HOST = "https://api.stlouisfed.org"
EVIDENCE_DIR = Path("evidence/U14/probe")
SERIES_ID = "GDPC1"
PILOT_PERIOD = "2024-01-01"  # 2024 Q1 (the U13-measured revised quarter)
WINDOW_START = "2023-01-01"
OLD_VINTAGE = "2025-12-23"
NEW_VINTAGE = "2026-11-25"


def _get(client: httpx.Client, endpoint: str, params: dict) -> tuple[int, dict]:
    """One read-only GET; returns (status, json). The key travels only in
    the request to the approved host - never in output."""
    if not FredConnector().live:
        raise SystemExit("missing_config: FRED_API_KEY not available")
    key = os.environ["FRED_API_KEY"]
    query = {**params, "api_key": key, "file_type": "json"}

    # Bounded retry with backoff for TRANSIENT failures only (transport
    # errors / 429 / 5xx): 3 attempts, sleeps 1s then 2s (the ops.retry
    # DEFAULT_RETRY_POLICY cadence; that helper wraps FetchedSeries, so the
    # raw-JSON probe keeps its own small loop).
    last: tuple[int, dict] = (0, {})
    for attempt in range(3):
        try:
            resp = client.get(f"{FRED_HOST}{endpoint}", params=query, timeout=60.0)
        except httpx.TransportError:
            if attempt == 2:
                raise
            time.sleep(1.0 * (2**attempt))
            continue
        try:
            body = resp.json()
        except ValueError:
            body = {"error_message": "non-JSON response"}
        last = (resp.status_code, body)
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < 2:
            time.sleep(1.0 * (2**attempt))
            continue
        return last
    return last


def main() -> int:
    _load_local_env()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out: dict = {
        "generated_at": datetime.now(UTC).isoformat(),
        "series_id": SERIES_ID,
        "host": FRED_HOST,
        "requests": [],
    }

    def record(name: str, status: int, body: dict) -> dict:
        out["requests"].append({"endpoint": name, "http_status": status})
        if status != 200:
            raise SystemExit(
                f"http_error: {name} -> {status} "
                f"({body.get('error_message', 'no message')})"
            )
        return body

    with httpx.Client() as client:
        # 1. series -> release identity
        status, body = _get(client, "/fred/series/release", {"series_id": SERIES_ID})
        body = record("fred/series/release", status, body)
        releases = body.get("releases", [])
        if not releases:
            raise SystemExit("no_release_evidence: GDPC1 maps to no release")
        release = releases[0]
        release_id = int(release["id"])
        out["release_identity"] = {
            "release_id": release_id,
            "name": release.get("name"),
            "press_release": release.get("press_release"),
            "link": release.get("link"),
            "n_releases_for_series": len(releases),
        }

        # 2. confirm GDPC1 belongs to that release by PAGINATING release/series
        # (search_text proved non-filtering here; never conclude from page 1).
        # Bounded: at most 8 pages of 1000; the series->release endpoint above
        # is already the authoritative membership statement.
        matches: list[dict] = []
        pages = 0
        for offset in range(0, 8000, 1000):
            status, body = _get(
                client,
                "/fred/release/series",
                {"release_id": release_id, "limit": 1000, "offset": offset},
            )
            body = record(f"fred/release/series[offset={offset}]", status, body)
            page = body.get("seriess", body.get("series", []))
            pages += 1
            matches.extend(
                {
                    "id": s["id"],
                    "title": s.get("title"),
                    "units": s.get("units"),
                    "frequency": s.get("frequency"),
                    "seasonal_adjustment": s.get("seasonal_adjustment"),
                }
                for s in page
                if s["id"] == SERIES_ID
            )
            if matches or len(page) < 1000:
                break
        out["release_membership"] = {
            "gdpc1_in_release": bool(matches),
            "gdpc1_record": matches[0] if matches else None,
            "pages_scanned": pages,
        }

        # 3. official publication dates for the release (recent window)
        status, body = _get(
            client,
            "/fred/release/dates",
            {
                "release_id": release_id,
                "realtime_start": WINDOW_START,
                "realtime_end": "2026-12-16",
                "sort_order": "asc",
                "limit": 1000,
            },
        )
        body = record("fred/release/dates", status, body)
        release_dates = sorted({d["date"] for d in body.get("release_dates", [])})
        out["official_release_dates"] = release_dates

        # 4. ALFRED vintage dates for GDPC1 (same window)
        status, body = _get(
            client,
            "/fred/series/vintagedates",
            {
                "series_id": SERIES_ID,
                "realtime_start": WINDOW_START,
                "realtime_end": "2026-12-16",
                "sort_order": "asc",
                "limit": 1000,
            },
        )
        body = record("fred/series/vintagedates", status, body)
        vintage_dates = sorted({str(v) for v in body.get("vintage_dates", [])})
        out["vintage_dates"] = vintage_dates

        # 5. event-to-vintage mapping evidence
        release_set = set(release_dates)
        mapped = [v for v in vintage_dates if v in release_set]
        unmapped = [v for v in vintage_dates if v not in release_set]
        out["mapping"] = {
            "n_vintages": len(vintage_dates),
            "n_release_dates": len(release_dates),
            "n_vintages_on_official_release_dates": len(mapped),
            "mapped_vintages": mapped,
            "n_vintages_not_on_release_dates": len(unmapped),
            "unmapped_vintages_archive_only": unmapped,
            "release_dates_without_gdpc1_vintage": sorted(
                release_set - set(vintage_dates)
            ),
        }

        # 6. three 2024Q1 snapshots (first-release window, old, new)
        snapshots = {}
        for label, rt_start, rt_end in (
            ("first_release_window", "2024-04-01", "2024-05-31"),
            ("old_vintage", OLD_VINTAGE, OLD_VINTAGE),
            ("new_vintage", NEW_VINTAGE, NEW_VINTAGE),
        ):
            status, body = _get(
                client,
                "/fred/series/observations",
                {
                    "series_id": SERIES_ID,
                    "realtime_start": rt_start,
                    "realtime_end": rt_end,
                    "observation_start": PILOT_PERIOD,
                    "observation_end": PILOT_PERIOD,
                },
            )
            body = record(f"fred/series/observations[{label}]", status, body)
            obs = body.get("observations", [])
            snapshots[label] = [
                {
                    "period": o["date"],
                    "vintage": o["realtime_start"],
                    "value": o["value"],
                }
                for o in obs
            ]
        out["pilot_snapshots_2024Q1"] = snapshots

        # 7. default-realtime behavior (the scheduled-refresh path)
        status, body = _get(
            client,
            "/fred/series/observations",
            {
                "series_id": SERIES_ID,
                "observation_start": PILOT_PERIOD,
                "observation_end": PILOT_PERIOD,
            },
        )
        body = record("fred/series/observations[default-realtime]", status, body)
        obs = body.get("observations", [])
        out["default_realtime_behavior"] = {
            "returned_realtime_start": [o["realtime_start"] for o in obs],
            "returned_realtime_end": [o["realtime_end"] for o in obs],
            "value": [o["value"] for o in obs],
        }

    path = EVIDENCE_DIR / "release-evidence.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    # Sanitized console summary (public metadata only).
    print(json.dumps({k: v for k, v in out.items() if k != "requests"}, indent=2))
    print(f"\nPROBE COMPLETE: {len(out['requests'])} read-only GETs; evidence {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
