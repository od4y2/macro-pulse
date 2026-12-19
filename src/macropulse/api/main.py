"""MacroPulse FastAPI query service (unit S13).

Exposes typed, paginated, filterable data and methodology endpoints over
the normalized database. Response shapes are the S03-pinned schemas in
``macropulse.api.schemas`` (implemented unchanged); provenance fields
travel with every value.
"""

from __future__ import annotations

from collections.abc import Callable
from threading import Lock

from fastapi import FastAPI, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from macropulse import __version__
from macropulse.api import briefing, methodology, routes
from macropulse.api.deps import DbSession
from macropulse.api.schemas import HealthOut
from macropulse.api.snapshot import revision
from macropulse.api.snapshot import router as snapshot_router
from macropulse.briefing import LlmSource
from macropulse.briefing.guard import OfflinePolicy
from macropulse.db.base import make_engine, make_session_factory


class _DefaultSessionFactory:
    """Initialize once per app and preserve the diagnostic's sessionmaker binding."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._factory = None

    @property
    def kw(self) -> dict:
        # /diagnostics inspects the bind after its request session opens.
        return {} if self._factory is None else self._factory.kw

    def __call__(self) -> Session:
        with self._lock:
            if self._factory is None:
                self._factory = make_session_factory(make_engine())
        return self._factory()


def create_app(
    session_factory: Callable[[], Session] | None = None,
    llm_source_factory: Callable[[], LlmSource] | None = None,
    *,
    offline_policy: OfflinePolicy | None = None,
) -> FastAPI:
    """Assemble the query service.

    The session factory is injectable so tests can bind the service to a
    dedicated database; production reads ``DATABASE_URL`` (engines connect
    lazily, so importing this module never opens a connection). The LLM
    prose-source factory is injectable the same way (tests pass a fake);
    the offline simulator also requires an explicit trusted policy.
    The public app serves free templates only.
    """
    if session_factory is None:
        session_factory = _DefaultSessionFactory()
    app = FastAPI(title="MacroPulse", version=__version__)
    app.state.session_factory = session_factory
    app.state.llm_source_factory = llm_source_factory
    app.state.offline_policy = offline_policy
    app.include_router(routes.router)
    app.include_router(snapshot_router)
    app.include_router(methodology.router)
    app.include_router(briefing.router)

    @app.get("/health", response_model=HealthOut)
    def health(db: DbSession, response: Response) -> HealthOut:
        """Truthful liveness: report the database actually backing the service.

        ``data_mode`` states where data comes from, not what it contains -
        per-row provenance (evidence label, quality grade) is the only
        honest content claim, and it travels on every observation.
        """
        try:
            response.headers["X-Dataset-Revision"] = revision(db)
        except (OSError, SQLAlchemyError):
            return HealthOut(status="degraded", data_mode="database-unreachable")
        return HealthOut(status="ok", data_mode="database")

    return app


app = create_app()
