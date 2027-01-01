"""F09 local acceptance. Each run owns one loopback socket and a temporary cache."""

import argparse
import subprocess
import tempfile
from pathlib import Path
from threading import Thread
from unittest.mock import Mock

import httpx

from web.dataset import ROOT, QueryServiceError, Store
from web.server import Handler, ThreadingHTTPServer
from web.tests.audit_workspace import check

SCENARIOS = {
    "core": "check daily language workspace catalog guide abc recovery",
    "study": "profile comparisons pairs reference definitions",
    "journal": "judgment judgment_daily journey",
    "design": "visual",
    "restored": "navigation daily_index research_navigation",
    "continuity": "guide_continuity comparison_continuity continuity_edges",
    "experience": "navigation_return touch_targets guide_compare page_scope explore_interval selects",
    "series": "daily_series",
    "policy_watch": "policy_watch",
    "mp312": "first_visit study_examples pair_insights comparison_jump daily_shortcut",
    "mp313": "313_years 313_search 313_readings 313_desk",
    "mp314": "batch_recovery study_drafts",
    "mp315": "compare_return first_search daily_delayed lab_tabs",
    "mp32": "pair_evidence briefing_pace",
    "mp34": "briefing_ai",
    "classic": "combined classic",
    "mp3": "story factors policy",
    "mp31": (
        "context daily_return layout31 research_history years daily_preview_b "
        "factor_return candidate"
    ),
}


def cases(groups):
    return list(
        dict.fromkeys(
            "check.cjs" if item == "check" else f"check_{item}.cjs"
            for group in groups
            for item in SCENARIOS[group].split()
        )
    )


def run(groups=("core",)):
    if "classic" in groups:
        raise ValueError("Use --port for classic checks on a combined server.")
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
    ):
        folder = Path(tmp)
        server.store = Store(folder / "batch.json")
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = str(server.server_port)
        base = "http://127.0.0.1:" + port
        try:
            with httpx.Client(base_url=base, trust_env=False, timeout=50) as client:
                assert client.get("/api/health").status_code == 200
                assert client.get("/.cache/batch.json").status_code == 404
                assert client.get("/api/briefing").status_code == 405
                assert client.post("/api/briefing").status_code == 403
                assert client.get("/api/review").status_code == 405
                assert client.post("/api/review").status_code == 403
                headers = {
                    "Origin": base,
                    "X-MacroPulse-Intent": "review",
                    "Content-Type": "application/octet-stream",
                }
                assert (
                    client.post(
                        "/api/review",
                        headers={**headers, "Origin": "https://other.invalid"},
                        content=b"x",
                    ).status_code
                    == 403
                )
                assert (
                    client.post(
                        "/api/review", headers=headers, content=b"x"
                    ).status_code
                    == 422
                )
                assert (
                    client.get(
                        "/api/overview", headers={"Sec-Fetch-Site": "cross-site"}
                    ).status_code
                    == 403
                )
                assert (
                    client.get(
                        "/api/overview", headers={"Host": "unrelated.invalid"}
                    ).status_code
                    == 403
                )
                assert client.get("/api/daily/download?edition=bad").status_code == 400
                assert (
                    client.get("/api/provenance?country=A&country=B").status_code == 400
                )
                initial = client.get("/api/overview").raise_for_status().json()
                assert initial["revision"] or not initial["cached"]
                assert (
                    client.get(
                        "/api/country", headers={"X-MacroPulse-Batch": "old"}
                    ).status_code
                    == 409
                )
                check(folder / "batch.json")
                for name in cases(groups):
                    subprocess.run(
                        ["node", str(ROOT / "tests" / name), port],
                        cwd=ROOT,
                        check=True,
                        timeout=240,
                    )
                offline = Mock()
                offline.health.side_effect = QueryServiceError("offline")
                server.store = Store(folder / "batch.json", offline)
                recovered = client.get("/api/overview").raise_for_status().json()
                assert recovered["cached"] and recovered["warning"]
                assert (
                    client.get(
                        "/api/country?country=USA&metric=gdp_real_growth",
                        headers={
                            "X-MacroPulse-Batch": "saved." + recovered["batch_id"]
                        },
                    ).status_code
                    == 200
                )
                server.store = Store(folder / "empty.json", offline)
                assert client.get("/api/overview").status_code == 503
                assert client.get("/api/daily").status_code == 200
                print(
                    "Recovery with cache, no-cache offline state, independent Daily and local access checks passed"
                )
        finally:
            server.shutdown()
            thread.join(timeout=3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, choices=range(1, 65536), metavar="PORT")
    parser.add_argument("--groups", nargs="+", choices=SCENARIOS, default=["core"])
    args = parser.parse_args()
    if args.port:
        for name in cases(args.groups):
            subprocess.run(
                ["node", str(ROOT / "tests" / name), str(args.port)],
                cwd=ROOT,
                check=True,
                timeout=240,
            )
    else:
        run(args.groups)
