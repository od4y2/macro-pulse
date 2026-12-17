"""Dataset-revision snapshot guard + service-side diagnostics (R04, A4/E4).

Binds every list read to ONE committed dataset revision: the guard opens a
REPEATABLE READ transaction as the request's FIRST statement, reads the
monotonic ``dataset_generation`` row (bumped by statement triggers inside
each writer transaction), and emits ``X-Dataset-Revision`` on the response.
A client that pins a revision via ``X-Dataset-Revision-Pin`` gets HTTP 409
(``dataset_revision_conflict``) BEFORE any count/rows query when the dataset
has moved — the whole batch is rejected, never silently mixed. Generation,
count and rows then share one repeatable-read snapshot per request.

This is drift DETECTION, not permanent history: old generations are not
retained. Revision strings (``dbname.oid:generation`` on PostgreSQL) are
non-secret database identity, already exposed by the sanitized sentinel
allowlist. Old clients send no pin header, never see 409, and ignore the
extra response header; wire shapes are unchanged.

``/diagnostics`` is the authorized service-side replacement for the
dashboard's former UI-built engine: it reports ONLY the service's own
sanitized identity via the unchanged ``ops.db_sentinel`` allowlist — never a
client-supplied URL/engine/target.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from macropulse.api.deps import DbSession
from macropulse.ops.db_sentinel import build_sentinel

PIN_HEADER = "X-Dataset-Revision-Pin"
REVISION_HEADER = "X-Dataset-Revision"

router = APIRouter(tags=["snapshot"])


def begin_snapshot(db: Session) -> None:
    """Open the request's REPEATABLE READ snapshot BEFORE any query.

    Must be the session's FIRST execute: psycopg3 defers BEGIN to the first
    statement, so ``SET TRANSACTION`` issued first applies to the whole
    request transaction (empirically verified on fresh AND reused pooled
    connections with pool_pre_ping — r04_rr_probe). Non-PostgreSQL dialects
    are a no-op (SQLite reads are snapshot-consistent within one
    connection).
    """
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))


def namespace(db: Session) -> str:
    """Database-instance identity for the revision string.

    PostgreSQL: ``dbname.oid`` from pg_database — a restored copy is a NEW
    database with a new OID, hence a new namespace even at equal generation.
    Other dialects: the dialect name. Computed inside the request
    transaction.
    """
    bind = db.get_bind()
    if bind.dialect.name == "postgresql":
        row = db.execute(
            text(
                "SELECT current_database(), oid FROM pg_database "
                "WHERE datname = current_database()"
            )
        ).one()
        return f"{row[0]}.{row[1]}"
    return bind.dialect.name


def read_revision(db: Session) -> tuple[str, int, str]:
    """(namespace, generation, revision) inside the current transaction.

    A missing seed row (create_all test databases) reads as generation 0.
    """
    ns = namespace(db)
    gen = db.execute(
        text("SELECT generation FROM dataset_generation WHERE id = 1")
    ).scalar()
    generation = int(gen) if gen is not None else 0
    return ns, generation, f"{ns}:{generation}"


def guard(db: Session, request: Request, response: Response) -> str:
    """Snapshot + pin check + revision header; call FIRST in list routes.

    On pin mismatch raises 409 BEFORE any count/rows query; the 409 also
    carries the current X-Dataset-Revision so a client can re-acquire.
    """
    begin_snapshot(db)
    _ns, _generation, revision = read_revision(db)
    response.headers[REVISION_HEADER] = revision
    pin = request.headers.get(PIN_HEADER)
    if pin is not None and pin != revision:
        raise HTTPException(
            status_code=409,
            detail={
                "error_code": "dataset_revision_conflict",
                "pinned_revision": pin,
                "current_revision": revision,
            },
            headers={REVISION_HEADER: revision},
        )
    return revision


@router.get("/dataset-revision")
def dataset_revision(db: DbSession, response: Response) -> dict:
    """Acquire the current committed revision (own RR transaction)."""
    begin_snapshot(db)
    ns, generation, revision = read_revision(db)
    response.headers[REVISION_HEADER] = revision
    return {"revision": revision, "namespace": ns, "generation": generation}


@router.get("/diagnostics")
def diagnostics(db: DbSession, request: Request, response: Response) -> dict:
    """Sanitized service-side diagnostic (allowlist = ops.db_sentinel).

    ``revision`` is this request's snapshot; ``sentinel`` is a live read on
    the service's OWN bound engine (a separate connection), so under
    concurrent writes the two may legitimately differ by one generation.
    No client-supplied target is ever accepted.
    """
    revision = guard(db, request, response)
    out: dict = {"source": "query-service", "revision": revision}
    factory = request.app.state.session_factory
    engine = getattr(factory, "kw", {}).get("bind")
    if engine is None:
        out["note"] = "sentinel unavailable (no bound engine)"
        return out
    try:
        out["sentinel"] = build_sentinel(engine)
    except (OSError, SQLAlchemyError):
        out["note"] = "sentinel unavailable (database unreachable)"
    return out
