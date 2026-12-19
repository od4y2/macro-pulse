"""Database-scoped refresh ownership, independent of pooled connections."""

from contextlib import contextmanager

from sqlalchemy import event, text
from sqlalchemy.orm import Session


class RefreshBusy(RuntimeError):
    """Another manual or scheduled writer still owns this database."""


class OwnershipLost(RuntimeError):
    """A late writer must stop before any more changes can commit."""


# Do not block the scheduler behind an active writer's transaction. The
# token remains valid across commits even when the pool changes backends.
_LOCK = text("SELECT pg_try_advisory_xact_lock(1867811, 1)")
_ACQUIRE = text("""
    INSERT INTO refresh_lease (id, epoch, expires_at)
    VALUES (1, 1, clock_timestamp() + interval '15 minutes')
    ON CONFLICT (id) DO UPDATE SET epoch=refresh_lease.epoch+1,
        expires_at=excluded.expires_at
    WHERE refresh_lease.expires_at <= clock_timestamp()
    RETURNING epoch
""")
_RENEW = text("""
    UPDATE refresh_lease SET expires_at=clock_timestamp()+interval '15 minutes'
    WHERE id=1 AND epoch=:epoch AND expires_at > clock_timestamp()
    RETURNING epoch
""")
_RELEASE = text("""
    UPDATE refresh_lease SET expires_at=clock_timestamp()
    WHERE id=1 AND epoch=:epoch
""")


@contextmanager
def refresh_lease(session: Session):
    """Renew and fence every writing transaction. No open lock during HTTP."""
    epoch = session.scalar(_ACQUIRE) if session.scalar(_LOCK) else None
    if epoch is None:
        session.rollback()
        raise RefreshBusy("Another refresh owns this database")
    session.commit()

    def fence(_session, transaction, connection):
        if transaction.nested:
            return
        connection.execute(text("SELECT pg_advisory_xact_lock(1867811, 1)"))
        if connection.scalar(_RENEW, {"epoch": epoch}) is None:
            raise OwnershipLost("Refresh lease expired or was superseded")

    event.listen(session, "after_begin", fence)
    try:
        yield
    finally:
        event.remove(session, "after_begin", fence)
        session.rollback()
        # A previous owner can never release its successor's lease.
        session.execute(_RELEASE, {"epoch": epoch})
        session.commit()
