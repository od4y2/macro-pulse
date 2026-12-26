"""Read one database snapshot and reject a stale client before sending rows."""

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from macropulse.api.deps import DbSession
from macropulse.ops.db_sentinel import build_sentinel

router = APIRouter()


def revision(db: DbSession) -> str:
    # Opaque identity changes for new databases and writes. Rotate namespace
    # during restore too, including restores that reuse a database OID.
    return db.execute(
        text("""
        SELECT md5(namespace || ':' || oid::text) || ':' || generation::text
        FROM dataset_generation CROSS JOIN pg_database
        WHERE id=1 AND datname=current_database()
    """)
    ).scalar_one()


def guard(db: DbSession, request: Request, response: Response) -> str:
    # Tests can supply an existing outer transaction with per-request savepoints.
    if not db.connection().in_nested_transaction():
        db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
    current = revision(db)
    headers = {"X-Dataset-Revision": current}
    pin = request.headers.get("X-Dataset-Revision-Pin")
    if pin is not None and pin != current:
        raise HTTPException(
            409, detail={"error_code": "dataset_revision_conflict"}, headers=headers
        )
    response.headers.update(headers)
    return current


@router.get("/dataset-revision")
def dataset_revision(db: DbSession, request: Request, response: Response) -> dict:
    token = guard(db, request, response)
    namespace, generation = token.rsplit(":", 1)
    return {"revision": token, "namespace": namespace, "generation": int(generation)}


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
