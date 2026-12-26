"""Local preview with no upstream API, database or model."""

import os
import sys

from web.dataset import CACHE


def preview(port, *, origin=None, daily=None):
    os.environ.update(
        MACROPULSE_API_URL=f"http://127.0.0.1:{port}/frozen",
        MACROPULSE_DAILY_DIRECTORY=str(daily or CACHE.parents[2] / "logs" / "daily"),
        STREAMLIT_BROWSER_GATHER_USAGE_STATS="false",
    )
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    from macropulse.analysis.vintage import latest_by_indicator
    from web.combined import application
    from web.frozen import frozen

    # Classic and the React workspace share the same verified in-memory batch.
    app = application(port, origin=origin, store=frozen())

    def read(request):
        store = app.state.workspace.store
        doc = store.payload
        revision = "frozen-" + store.batch.batch_id + ":1"
        name = request.path_params["name"]
        h = {"X-Dataset-Revision": revision, "Cache-Control": "no-store"}
        if request.headers.get("X-Dataset-Revision-Pin", revision) != revision:
            return JSONResponse({}, 409, headers=h)
        if name == "health":
            return JSONResponse({"status": "ok", "data_mode": "frozen"}, headers=h)
        if name == "dataset-revision":
            return JSONResponse(
                {"revision": revision, "namespace": revision[:-2], "generation": 1},
                headers=h,
            )
        if name not in ("countries", "indicators", "observations"):
            return JSONResponse({}, 404)
        rows = doc["rows" if name == "observations" else name]
        p = dict(request.query_params)
        try:
            offset = int(p.pop("offset", "0"))
            limit = int(p.pop("limit", "500"))
        except ValueError:
            return JSONResponse({}, 400)
        if offset < 0 or not 1 <= limit <= 5000:
            return JSONResponse({}, 400)
        latest = p.pop("latest_vintage", "false")
        for k, v in p.items():
            if k == "period_start":
                rows = [r for r in rows if r.get("period", "") >= v]
            elif k == "period_end":
                rows = [r for r in rows if r.get("period", "") <= v]
            elif k == "missing":
                rows = [r for r in rows if (r.get("value") is None) == (v == "true")]
            elif k in (
                "module",
                "indicator_id",
                "country_iso3",
                "vintage",
                "evidence_label",
                "quality_grade",
            ):
                rows = [r for r in rows if r.get(k) == v]
            else:
                return JSONResponse({}, 400)
        if latest == "true" and name == "observations":
            rows = list(latest_by_indicator(rows))
        h["X-Total-Count"] = str(len(rows))
        return JSONResponse(rows[offset : offset + limit], headers=h)

    app.router.routes.insert(0, Route("/frozen/{name}", read))
    return app


if __name__ == "__main__":
    import uvicorn

    port = int(sys.argv[1])
    uvicorn.run(
        preview(port),
        host="127.0.0.1",
        port=port,
        access_log=False,
        proxy_headers=False,
    )
