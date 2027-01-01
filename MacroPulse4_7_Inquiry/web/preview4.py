"""Local preview with no upstream API, database or model."""

import os
import sys

from web.dataset import CACHE


def _precompress(batch):
    """Warm the immutable loopback responses in memory before accepting clients.

    Use the build toolchain's Node codec when available. Input is limited to
    compiled resources and one frozen public catalogue. No request, file from
    a user profile, or path from the client is ever passed to the encoder.
    """
    import base64
    import json
    import subprocess
    from web.server import SITE, module_bytes
    from web.dataset import encoded

    items = [p.read_bytes() for p in sorted((SITE / "assets").glob("*.js"))]
    modules = {}
    for path in sorted((SITE / "assets").glob("*.js.br")):
        coded = path.read_bytes()
        modules[module_bytes(coded)] = coded
    if not items and not modules:
        return {}
    items.extend([(SITE / "index.html").read_bytes(), encoded(batch.overview("gdp_real_growth"))])
    script = """
    const {brotliCompress,brotliDecompressSync}=require('node:zlib')
    const compress=require('node:util').promisify(brotliCompress)
    Promise.all(JSON.parse(require('node:fs').readFileSync(0,'utf8')).map(async s=>{
      const input=Buffer.from(s,'base64'),result=await compress(input)
      if(!brotliDecompressSync(result).equals(input))throw Error('Brotli mismatch')
      return result.toString('base64')
    })).then(values=>process.stdout.write(JSON.stringify(values)))
    """
    try:
        result = subprocess.run(
            ["node", "-e", script], check=True, timeout=15, capture_output=True,
            input=json.dumps([base64.b64encode(i).decode("ascii") for i in items]).encode(),
        )
        return modules | {item: base64.b64decode(value, validate=True)
                for item, value in zip(items, json.loads(result.stdout), strict=True)}
    except (OSError, subprocess.SubprocessError, ValueError):
        return modules  # The original gzip / identity path is always available.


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

    if not origin:
        app.state.workspace.brotli = _precompress(app.state.workspace.store.batch)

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
