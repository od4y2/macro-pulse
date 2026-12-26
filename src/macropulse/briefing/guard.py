"""Offline fixed-unit reservation boundary. No provider, secrets or HTTP here."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from macropulse.briefing.generate import BriefingOutcome
from macropulse.db.models import GenerationReservation as Reservation


class ReservationError(RuntimeError):
    """Closed, public reason code. Never forward provider exceptions."""


@dataclass(frozen=True)
class OfflinePolicy:
    """Server-selected identity and limits for one fixed-cost simulator."""

    principal: str
    model: str
    prompt_version: str
    max_concurrent: int
    daily_units: int
    cost: int


def _reserve(db: Session, policy: OfflinePolicy, key: str, digest: str) -> Reservation:
    # Serialize the short check + insert across workers, never the model call.
    db.execute(text("SELECT pg_advisory_xact_lock(1867811, 2)"))
    existing = db.scalar(
        select(Reservation)
        .filter_by(principal=policy.principal, request_key=key)
        .execution_options(populate_existing=True)
    )
    if existing:
        if existing.digest != digest:
            raise ReservationError("request_conflict")
        if existing.result is None:
            raise ReservationError(
                "request_pending"
                if existing.state in ("reserved", "unknown")
                else "request_closed"
            )
        return existing

    pending = Reservation.state.in_(("reserved", "unknown"))
    day = text("date_trunc('day', clock_timestamp(), 'UTC')")
    used, active = db.execute(
        select(
            func.coalesce(func.sum(Reservation.units), 0), func.count().filter(pending)
        ).where((Reservation.started_at >= day) | pending)
    ).one()
    if active >= policy.max_concurrent or used + policy.cost > policy.daily_units:
        raise ReservationError("capacity_exceeded")
    item = Reservation(
        principal=policy.principal,
        request_key=key,
        digest=digest,
        state="reserved",
        units=policy.cost,
    )
    db.add(item)
    db.flush()
    return item


def guarded_generation(
    db: Session,
    policy: OfflinePolicy | None,
    key: str,
    country: str,
    revision: str,
    generate: Callable[[], BriefingOutcome],
) -> BriefingOutcome:
    """Reserve before dispatch. Replays reuse the exact original audit run."""
    if (
        not policy
        or not policy.principal.strip()
        or len(policy.principal) > 128
        or not policy.model
        or not policy.prompt_version
        or policy.cost <= 0
    ):
        raise ReservationError("generation_disabled")
    if not key.strip() or len(key) > 128 or not revision:
        raise ReservationError("invalid_request_identity")
    digest = hashlib.sha256(
        json.dumps(
            [
                policy.principal,
                country,
                revision,
                policy.model,
                policy.prompt_version,
                policy.cost,
            ],
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    with db.begin():
        item = _reserve(db, policy, key, digest)
        reservation_id = item.id
        cached = item.result
    if cached is not None:
        return BriefingOutcome.model_validate(cached)
    try:
        outcome = generate()
    except ReservationError as exc:
        db.rollback()
        if str(exc) == "generation_disabled":
            _finish(db, reservation_id, "released", None)
            raise
        _finish(db, reservation_id, "unknown", None)
        raise ReservationError("provider_outcome_unknown") from None
    except Exception:  # noqa: BLE001 - retain the reservation on any adapter failure
        # A process crash leaves "reserved". Other unclassified failures
        # are also held until a trusted receipt is available.
        db.rollback()
        _finish(db, reservation_id, "unknown", None)
        raise ReservationError("provider_outcome_unknown") from None
    reason = (outcome.warning or "").partition(":")[0]
    state = "completed"
    if reason in {"llm_transport_error", "llm_response_error"}:
        state = "unknown"
    elif reason in {"no_validated_statements", "llm_not_configured"}:
        state = "released"
    _finish(db, reservation_id, state, outcome.model_dump(mode="json"))
    return outcome


def _finish(db, identity, state, result):
    row = db.get(Reservation, identity, populate_existing=True, with_for_update=True)
    if row.state != "reserved":
        db.rollback()
        raise ReservationError("request_closed")
    row.state = state
    row.result = result
    if state == "released":
        row.units = 0
    db.commit()


def reconcile(db: Session, identity: int, digest: str, *, charged: bool) -> bool:
    """Offline operator only. Caller verifies the simulator receipt out of band."""
    with db.begin():
        row = db.get(
            Reservation, identity, with_for_update=True, populate_existing=True
        )
        if not row or row.digest != digest or type(charged) is not bool:
            raise ReservationError("invalid_receipt")
        if row.state == "reserved":
            stale = db.scalar(
                select(Reservation.id).where(
                    Reservation.id == identity,
                    Reservation.started_at < func.now() - text("interval '30 minutes'"),
                )
            )
            if not stale:
                raise ReservationError("request_pending")
        elif row.state != "unknown":
            if (row.state != "released") != charged:
                raise ReservationError("receipt_conflict")
            return False
        row.state = "charged" if charged else "released"
        if not charged:
            row.units = 0
        return True
