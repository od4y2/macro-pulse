"""Serve the local React workspace and classic dashboard on one loopback port."""

import argparse
import asyncio
from email.message import Message
from pathlib import Path
from types import SimpleNamespace

import streamlit as st
import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response
from starlette.routing import Mount, Route

from web.server import Store, WorkspaceRequest, review

HOST = "127.0.0.1"
PORT = 5190


class LocalOrigin:
    """Apply the loopback boundary before upload buffering and the classic mount."""

    def __init__(self, app, port):
        self.app = app
        self.host = f"{HOST}:{port}"
        self.origin = "http://" + self.host

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            headers = Headers(scope=scope)
            socket = scope["type"] == "websocket"
            if (
                headers.getlist("host") != [self.host]
                or headers.getlist("origin") not in ([], [self.origin])
                or (socket and "origin" not in headers)
                or headers.get("sec-fetch-site") in ("cross-site", "same-site")
            ):
                if socket:
                    return await send({"type": "websocket.close", "code": 1008})
                return await Response(status_code=403)(scope, receive, send)
        return await self.app(scope, receive, send)


class ASGIRequest(WorkspaceRequest):
    def __init__(self, request, body):
        self.server = request.app.state.workspace
        self.command = request.method
        self.path = request.scope["raw_path"].decode("ascii")
        if request.url.query:
            self.path += "?" + request.url.query
        self.headers = Message()
        for name, value in request.headers.items():
            self.headers[name] = value
        self.body = body

    def read_upload(self, length):
        return self.body

    def respond(self, status, body, headers):
        self.result = Response(body, status_code=status, headers=headers)

    def process(self):
        self.do_GET()
        return self.result


async def workspace(request: Request):
    body = b""
    if request.method == "POST" and request.url.path == "/api/review":
        # Bound both ZIPs before buffering. The shared handler checks the
        # individual limits, origin, split point and expected request type.
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or len(length) > 10:
            return Response(status_code=400)
        if int(length) > 2 * review.LIMIT:
            return Response(status_code=413)
        try:
            async with asyncio.timeout(30):
                body = await request.body()
        except TimeoutError:
            return Response(status_code=408)
    return await run_in_threadpool(ASGIRequest(request, body).process)


def application(port=PORT):
    classic = st.App(Path(__file__).resolve().parents[1] / "app" / "dashboard.py")
    app = Starlette(
        lifespan=classic.lifespan(),
        routes=[
            Route("/classic", lambda request: RedirectResponse("/classic/")),
            Mount("/classic", app=classic),
            Route("/{path:path}", workspace, methods=["GET", "POST"]),
        ],
    )
    app.add_middleware(LocalOrigin, port=port)
    app.state.workspace = SimpleNamespace(server_port=port, store=Store())
    return app


if __name__ == "__main__":
    from web.briefing_ai import BriefingAI

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=PORT)
    port = parser.parse_args().port
    # Only the loopback launcher can opt into the private desktop key.
    app = application(port)
    app.state.workspace.briefing_ai = BriefingAI()
    uvicorn.run(
        app, host=HOST, port=port, access_log=False, proxy_headers=False
    )
